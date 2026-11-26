# -*- coding: utf-8 -*-
"""S5-A2 — every wallet balance movement emits a wallet leaf, in order."""
from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.seal import SealEventModel, UnsealedMutationError
from harmos.services import custodian_service as svc
from tests._seal_helpers import provision_seal_signer

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/moves.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


def _oid():
    cols = {c.key for c in SealEventModel.__mapper__.columns}
    for cand in ("object_id", "seal_object_id", "object_key"):
        if cand in cols:
            return getattr(SealEventModel, cand)
    raise AssertionError(f"no object-id column among {sorted(cols)}")


async def _types(session, object_id):
    col = _oid()
    rows = (await session.execute(
        select(SealEventModel).where(col == object_id)
        .order_by(SealEventModel.event_sequence)
    )).scalars().all()
    return [r.event_type for r in rows]


async def _wallet(db, tenant="t1", fund=100.0):
    w = await svc.create_wallet(db, tenant, owner="ops", label="treasury", currency="HCR")
    if fund:
        await svc.fund_wallet(db, w, fund, "seed")
    return w


class TestReservations:
    async def test_withdrawal_request_seals_the_reservation(self, db):
        w = await _wallet(db)
        await svc.request_withdrawal(db, w, amount=10.0, destination="ext",
                                     reason="r", requested_by="alice")
        assert "WALLET_RESERVED" in await _types(db, w.wallet_id)

    async def test_cancel_seals_the_release(self, db):
        w = await _wallet(db)
        req = await svc.request_withdrawal(db, w, amount=10.0, destination="ext",
                                           reason="r", requested_by="alice")
        await svc.cancel_withdrawal(db, req, actor="alice")
        assert "WALLET_RELEASED" in await _types(db, w.wallet_id)

    async def test_place_hold_seals_the_reservation(self, db):
        w = await _wallet(db)
        await svc.place_hold(db, w, amount=25.0, reason="escrow",
                             reference="ref", expires_in_hours=None)
        assert "WALLET_RESERVED" in await _types(db, w.wallet_id)

    async def test_release_hold_seals_the_release(self, db):
        w = await _wallet(db)
        h = await svc.place_hold(db, w, amount=25.0, reason="escrow",
                                 reference="ref", expires_in_hours=None)
        await svc.release_hold(db, h)
        assert "WALLET_RELEASED" in await _types(db, w.wallet_id)

    async def test_partial_release_seals_the_release(self, db):
        w = await _wallet(db)
        h = await svc.place_hold(db, w, amount=25.0, reason="escrow",
                                 reference="ref", expires_in_hours=None)
        await svc.partial_release_hold(db, h, 5.0)
        assert "WALLET_RELEASED" in await _types(db, w.wallet_id)


class TestDebits:
    async def test_execution_seals_release_then_debit(self, db):
        w = await _wallet(db)
        await svc.set_policy(db, w, daily_cap=1000.0, per_tx_cap=500.0,
                             require_cosign=False)
        await svc.request_withdrawal(db, w, amount=10.0, destination="ext",
                                     reason="r", requested_by="alice")
        types = await _types(db, w.wallet_id)
        assert types.index("WALLET_RELEASED") < types.index("WALLET_DEBITED")

    async def test_settlement_seals_both_wallets(self, db):
        src = await _wallet(db, "t1")
        dst = await _wallet(db, "t2")
        b = await svc.create_settlement(db, "t1", from_wallet=src.wallet_id,
                                        to_wallet=dst.wallet_id, amount=10.0,
                                        reference="r", hold_id=None)
        await svc.execute_settlement(db, b)
        assert "WALLET_DEBITED" in await _types(db, src.wallet_id)
        assert "WALLET_CREDITED" in await _types(db, dst.wallet_id)

    async def test_settlement_against_hold_seals_the_hold(self, db):
        src = await _wallet(db, "t1")
        dst = await _wallet(db, "t2")
        h = await svc.place_hold(db, src, amount=20.0, reason="escrow",
                                 reference="r", expires_in_hours=None)
        b = await svc.create_settlement(db, "t1", from_wallet=src.wallet_id,
                                        to_wallet=dst.wallet_id, amount=10.0,
                                        reference="r", hold_id=h.hold_id)
        await svc.execute_settlement(db, b)
        assert "HOLD_SETTLED" in await _types(db, h.hold_id)

    async def test_payout_run_seals_the_debit(self, db):
        w = await _wallet(db)
        p = await svc.schedule_payout(db, w, amount=10.0, destination="ext",
                                      interval="WEEKLY")
        p.next_run = "2000-01-01T00:00:00+00:00"
        from harmos.lib.seal import SealWriter
        await SealWriter(db).append(p, event_type="PAYOUT_RESCHEDULED",
                                    actor=svc._SEAL_ACTOR,
                                    payload={"payout_id": p.payout_id})
        res = await svc.process_due_payouts(db, "t1")
        assert res["ran_count"] == 1
        assert "WALLET_DEBITED" in await _types(db, w.wallet_id)


class TestPolicy:
    async def test_wallet_creation_seals_the_default_policy(self, db):
        w = await svc.create_wallet(db, "t1", owner="ops", label="l", currency="HCR")
        pol = await svc.get_policy(db, w.wallet_id)
        assert "POLICY_SET" in await _types(db, pol.policy_id)

    async def test_policy_change_emits_a_leaf(self, db):
        w = await _wallet(db)
        pol = await svc.get_policy(db, w.wallet_id)
        before = len(await _types(db, pol.policy_id))
        await svc.set_policy(db, w, daily_cap=500.0, per_tx_cap=100.0,
                             require_cosign=False)
        assert len(await _types(db, pol.policy_id)) == before + 1


class TestChain:
    async def test_mixed_operations_keep_the_wallet_chain_unbroken(self, db):
        w = await _wallet(db)
        await svc.place_hold(db, w, amount=20.0, reason="e", reference="r",
                             expires_in_hours=None)
        await svc.fund_wallet(db, w, 5.0, "top")
        col = _oid()
        rows = (await db.execute(
            select(SealEventModel).where(col == w.wallet_id)
            .order_by(SealEventModel.event_sequence))).scalars().all()
        for prev, cur in zip(rows, rows[1:]):
            assert cur.prev_leaf_hash == prev.leaf_hash
        assert len({r.old_state_hash for r in rows}) == 1


class TestNegative:
    async def test_direct_held_mutation_without_leaf_raises(self, db):
        w = await _wallet(db)
        w.held = 3.0
        with pytest.raises(UnsealedMutationError):
            await db.commit()
