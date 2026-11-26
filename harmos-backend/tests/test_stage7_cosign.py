# -*- coding: utf-8 -*-
"""Withdrawal cosign proof suite — real ML-DSA-87, registry, negative controls."""
from __future__ import annotations

import secrets

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
import harmos.models  # noqa: F401
from harmos.lib.merkle import PQCSigner
from harmos.models.economy import CustodyCosigner, CustodyWallet
from harmos.services import custodian_service as cs


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/cosign.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _wallet(db: AsyncSession) -> CustodyWallet:
    w = CustodyWallet(wallet_id=f"WLT-{secrets.token_hex(4).upper()}",
                      tenant_id="T1", owner="o", label="test", balance=0.0,
                      held=0.0, status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    await cs.fund_wallet(db, w, 100.0, "opening")
    # request_withdrawal refuses without caps; these tests are about cosign,
    # so the caps are generous and cosign is the thing under test.
    await cs.set_policy(db, w, daily_cap=1000.0, per_tx_cap=1000.0,
                        require_cosign=True)
    return w


async def _request(db, w, requested_by="requester"):
    return await cs.request_withdrawal(
        db, w, amount=10.0, destination="dest", reason="r",
        requested_by=requested_by)


def _register(db, signer: PQCSigner, signer_id="cosigner", tenant="T1", status="ACTIVE"):
    db.add(CustodyCosigner(signer_id=signer_id, tenant_id=tenant,
                           public_key_hex=signer.public_key_hex,
                           status=status, created_at="2026-11-18T00:00:00+00:00"))


class TestWithdrawalCosign:
    @pytest.mark.asyncio
    async def test_valid_cosign_executes(self, db):
        w = await _wallet(db)
        req = await _request(db, w)
        signer = PQCSigner(secrets.token_hex(32))
        _register(db, signer)
        sig = signer.sign(cs.withdrawal_cosign_message(req, "cosigner"),
                          context=cs.WITHDRAWAL_COSIGN_CONTEXT)
        out = await cs.approve_withdrawal(
            db, req, cosigned_by="cosigner", signature_hex=sig)
        assert out.status == "EXECUTED"
        assert out.cosign_signature_hex == sig
        audit = await cs.audit_wallet(db, w)
        assert audit["audit_valid"] is True, audit["issues"]

    @pytest.mark.asyncio
    async def test_wrong_signer_key_refused(self, db):
        w = await _wallet(db)
        req = await _request(db, w)
        registered = PQCSigner(secrets.token_hex(32))
        attacker = PQCSigner(secrets.token_hex(32))
        _register(db, registered)
        sig = attacker.sign(cs.withdrawal_cosign_message(req, "cosigner"),
                            context=cs.WITHDRAWAL_COSIGN_CONTEXT)
        with pytest.raises(ValueError, match="does not verify"):
            await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex=sig)

    @pytest.mark.asyncio
    async def test_wrong_context_refused(self, db):
        w = await _wallet(db)
        req = await _request(db, w)
        signer = PQCSigner(secrets.token_hex(32))
        _register(db, signer)
        sig = signer.sign(cs.withdrawal_cosign_message(req, "cosigner"),
                          context=b"HARMOS-SIG-V2:receipts:conservation")
        with pytest.raises(ValueError, match="does not verify"):
            await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex=sig)

    @pytest.mark.asyncio
    async def test_tampered_transcript_refused(self, db):
        w = await _wallet(db)
        req = await _request(db, w)
        signer = PQCSigner(secrets.token_hex(32))
        _register(db, signer)
        sig = signer.sign(cs.withdrawal_cosign_message(req, "cosigner"),
                          context=cs.WITHDRAWAL_COSIGN_CONTEXT)
        req.destination = "attacker"
        with pytest.raises(ValueError, match="does not verify"):
            await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex=sig)

    @pytest.mark.asyncio
    async def test_unregistered_signer_refused(self, db):
        w = await _wallet(db)
        req = await _request(db, w)
        signer = PQCSigner(secrets.token_hex(32))
        sig = signer.sign(cs.withdrawal_cosign_message(req, "ghost"),
                          context=cs.WITHDRAWAL_COSIGN_CONTEXT)
        with pytest.raises(ValueError, match="not registered"):
            await cs.approve_withdrawal(db, req, cosigned_by="ghost", signature_hex=sig)

    @pytest.mark.asyncio
    async def test_revoked_signer_refused(self, db):
        w = await _wallet(db)
        req = await _request(db, w)
        signer = PQCSigner(secrets.token_hex(32))
        _register(db, signer, status="REVOKED")
        sig = signer.sign(cs.withdrawal_cosign_message(req, "cosigner"),
                          context=cs.WITHDRAWAL_COSIGN_CONTEXT)
        with pytest.raises(ValueError, match="not registered"):
            await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex=sig)

    @pytest.mark.asyncio
    async def test_four_eyes_rule(self, db):
        w = await _wallet(db)
        req = await _request(db, w, requested_by="cosigner")
        signer = PQCSigner(secrets.token_hex(32))
        _register(db, signer)
        sig = signer.sign(cs.withdrawal_cosign_message(req, "cosigner"),
                          context=cs.WITHDRAWAL_COSIGN_CONTEXT)
        with pytest.raises(ValueError, match="differ"):
            await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex=sig)

    @pytest.mark.asyncio
    async def test_replay_refused(self, db):
        w = await _wallet(db)
        req = await _request(db, w)
        signer = PQCSigner(secrets.token_hex(32))
        _register(db, signer)
        sig = signer.sign(cs.withdrawal_cosign_message(req, "cosigner"),
                          context=cs.WITHDRAWAL_COSIGN_CONTEXT)
        await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex=sig)
        with pytest.raises(ValueError, match="EXECUTED"):
            await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex=sig)

    @pytest.mark.asyncio
    async def test_wrong_tenant_refused(self, db):
        w = await _wallet(db)
        req = await _request(db, w)
        signer = PQCSigner(secrets.token_hex(32))
        _register(db, signer, tenant="T2")
        sig = signer.sign(cs.withdrawal_cosign_message(req, "cosigner"),
                          context=cs.WITHDRAWAL_COSIGN_CONTEXT)
        with pytest.raises(ValueError, match="not registered"):
            await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex=sig)


@pytest.mark.asyncio
async def test_an_empty_signature_is_refused(db):
    w = await _wallet(db)
    req = await _request(db, w)
    _register(db, PQCSigner(secrets.token_hex(32)))
    with pytest.raises(ValueError):
        await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex="")


@pytest.mark.asyncio
async def test_a_non_hex_signature_is_refused(db):
    w = await _wallet(db)
    req = await _request(db, w)
    _register(db, PQCSigner(secrets.token_hex(32)))
    with pytest.raises(ValueError):
        await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex="zz" * 10)


@pytest.mark.asyncio
async def test_a_refused_cosign_leaves_the_request_pending_and_the_reservation(db):
    w = await _wallet(db)
    req = await _request(db, w)
    attacker = PQCSigner(secrets.token_hex(32))
    _register(db, PQCSigner(secrets.token_hex(32)))
    sig = attacker.sign(cs.withdrawal_cosign_message(req, "cosigner"),
                        context=cs.WITHDRAWAL_COSIGN_CONTEXT)
    with pytest.raises(ValueError):
        await cs.approve_withdrawal(db, req, cosigned_by="cosigner", signature_hex=sig)
    await db.refresh(req)
    await db.refresh(w)
    assert req.status == "PENDING_COSIGN"
    assert req.cosign_signature_hex is None
    assert cs.to_minor(w.held) == cs.to_minor(10.0)
