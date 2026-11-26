# -*- coding: utf-8 -*-
"""Withdrawal reservation proofs.

A withdrawal request reserves its amount in `held` at request time. Before this
rule, every pending request was checked against the same unreserved balance,
so one balance could back many claims. These controls prove each path:
request reserves, a second claim over available funds is refused, cancel
releases, inline execution consumes the reservation exactly once, and an
execution with no reservation is refused rather than silently debiting.

Every test uses the real ledger path (fund, policy, request, cancel). A gate
that cannot fire is a vacuous pass, so each refusal has its own assertion.
"""
from __future__ import annotations

import secrets

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
import harmos.models  # noqa: F401
from harmos.models.economy import CustodyLedgerEntry, CustodyWallet
from harmos.services import custodian_service as cs
from harmos.services.custody_core import CustodyArithmeticError, to_minor


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/reserve.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _wallet(db: AsyncSession, balance: str, require_cosign: bool) -> CustodyWallet:
    """A wallet whose balance is backed by a real FUND ledger entry."""
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="owner", label="reservation-test", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    await cs.fund_wallet(db, w, float(balance), "opening balance")
    await cs.set_policy(db, w, daily_cap=1000.0, per_tx_cap=1000.0,
                        require_cosign=require_cosign, changed_by="test")
    await db.flush()
    return w


async def _kinds(db: AsyncSession, wallet_id: str) -> list[str]:
    rows = await db.execute(
        select(CustodyLedgerEntry.kind).where(CustodyLedgerEntry.wallet_id == wallet_id))
    return list(rows.scalars().all())


class TestReservation:
    @pytest.mark.asyncio
    async def test_request_reserves_held_without_moving_balance(self, db):
        w = await _wallet(db, "10.000000", require_cosign=True)
        req = await cs.request_withdrawal(
            db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
        await db.flush()
        await db.refresh(w)
        assert req.status == "PENDING_COSIGN"
        assert to_minor(w.held) == to_minor(4.0)
        assert to_minor(w.balance) == to_minor(10.0)
        assert "WD_RESERVE" in await _kinds(db, w.wallet_id)

    @pytest.mark.asyncio
    async def test_second_claim_beyond_available_is_refused(self, db):
        w = await _wallet(db, "10.000000", require_cosign=True)
        await cs.request_withdrawal(
            db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
        await db.flush()
        with pytest.raises(ValueError, match="Insufficient available balance"):
            await cs.request_withdrawal(
                db, w, amount=7.0, destination="dest", reason="r", requested_by="u2")
        await db.refresh(w)
        assert to_minor(w.held) == to_minor(4.0), "refused claim must not reserve"
        assert to_minor(w.balance) == to_minor(10.0)

    @pytest.mark.asyncio
    async def test_cancel_releases_the_reservation(self, db):
        w = await _wallet(db, "10.000000", require_cosign=True)
        req = await cs.request_withdrawal(
            db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
        await db.flush()
        await cs.cancel_withdrawal(db, req, actor="operator")
        await db.flush()
        await db.refresh(w)
        assert req.status == "CANCELLED"
        assert to_minor(w.held) == 0
        assert to_minor(w.balance) == to_minor(10.0)
        assert "WD_RELEASE" in await _kinds(db, w.wallet_id)

    @pytest.mark.asyncio
    async def test_cancelled_request_cannot_be_cancelled_again(self, db):
        w = await _wallet(db, "10.000000", require_cosign=True)
        req = await cs.request_withdrawal(
            db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
        await db.flush()
        await cs.cancel_withdrawal(db, req, actor="operator")
        await db.flush()
        with pytest.raises(ValueError, match="cannot cancel"):
            await cs.cancel_withdrawal(db, req, actor="operator")
        await db.refresh(w)
        assert to_minor(w.held) == 0, "a second cancel must not release twice"

    @pytest.mark.asyncio
    async def test_inline_execution_consumes_the_reservation_once(self, db):
        w = await _wallet(db, "10.000000", require_cosign=False)
        req = await cs.request_withdrawal(
            db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
        await db.flush()
        await db.refresh(w)
        assert req.status == "EXECUTED"
        assert to_minor(w.balance) == to_minor(6.0)
        assert to_minor(w.held) == 0, "execution must consume the reservation exactly"
        kinds = await _kinds(db, w.wallet_id)
        assert kinds.count("WD_RESERVE") == 1
        assert kinds.count("WD_RELEASE") == 1
        assert kinds.count("WITHDRAW") == 1

    @pytest.mark.asyncio
    async def test_execution_without_reservation_is_refused_not_debited(self, db):
        w = await _wallet(db, "10.000000", require_cosign=True)
        req = await cs.request_withdrawal(
            db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
        await db.flush()
        # Simulate accounting drift: the reservation is gone but the request
        # is still pending. Execution must refuse, not debit the balance.
        # The wallet is sealed, so the direct write needs a covering leaf.
        w.held = 0.0
        await cs.SealWriter(db).append(
            w, event_type="WALLET_RELEASED", actor=cs._SEAL_ACTOR,
            payload={"wallet_id": w.wallet_id, "held_minor": 0})
        await db.flush()
        with pytest.raises(CustodyArithmeticError, match="no reservation"):
            await cs._execute_withdrawal(db, w, req)
        await db.refresh(w)
        assert to_minor(w.balance) == to_minor(10.0), "a refused execution must not move money"
        assert req.status == "PENDING_COSIGN"


@pytest.mark.asyncio
async def test_a_claim_exactly_equal_to_available_is_allowed(db):
    w = await _wallet(db, "10.000000", require_cosign=True)
    await cs.request_withdrawal(
        db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
    await db.flush()
    await cs.request_withdrawal(
        db, w, amount=6.0, destination="dest", reason="r", requested_by="u2")
    await db.flush()
    await db.refresh(w)
    assert to_minor(w.held) == to_minor(10.0)


@pytest.mark.asyncio
async def test_a_cancelled_request_cannot_be_cancelled_after_execution(db):
    w = await _wallet(db, "10.000000", require_cosign=False)
    req = await cs.request_withdrawal(
        db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
    await db.flush()
    assert req.status == "EXECUTED"
    with pytest.raises(ValueError, match="cannot cancel"):
        await cs.cancel_withdrawal(db, req, actor="operator")
    await db.refresh(w)
    assert to_minor(w.balance) == to_minor(6.0)


@pytest.mark.asyncio
async def test_the_release_ledger_entry_matches_the_reserved_amount(db):
    w = await _wallet(db, "10.000000", require_cosign=True)
    req = await cs.request_withdrawal(
        db, w, amount=4.0, destination="dest", reason="r", requested_by="u1")
    await db.flush()
    await cs.cancel_withdrawal(db, req, actor="operator")
    await db.flush()
    rows = await db.execute(
        select(CustodyLedgerEntry.amount, CustodyLedgerEntry.kind)
        .where(CustodyLedgerEntry.wallet_id == w.wallet_id))
    amounts = {kind: amount for amount, kind in rows.all()}
    assert to_minor(amounts["WD_RESERVE"]) == to_minor(amounts["WD_RELEASE"])
