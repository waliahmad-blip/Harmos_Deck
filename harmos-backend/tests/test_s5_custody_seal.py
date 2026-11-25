# -*- coding: utf-8 -*-
"""S5 — the custody settlement fee is inside the sealed payload.

Positive: create → execute on isolated SQLite. The stored seal event's
payload digest must bind the exact fee, and the FEE ledger row, the
settlement row, and the wallet deltas must agree in minor units.

Negative controls:
  A. A reconstructed payload with the fee shifted by one minor unit must
     not reproduce the stored payload digest.
  B. A settlement whose stored fee drifts from the rule must refuse
     execution and leave no ledger rows.
  C. Tampering the executed settlement's fee must make verify_stream
     report TAMPERED against the live row.
"""
from __future__ import annotations

import os
import secrets

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST, BAZAR_EVENT_VERSION,
    sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.lib.seal import SealEventModel, SealVerifier, TAMPERED, VERIFIED
import harmos.lib.seal.envelope as _env
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.models.economy import CustodyLedgerEntry, CustodyWallet
from harmos.services import custodian_service as cs
from harmos.services.bazar_deals import ChainWriter
from harmos.services.custody_core import from_minor, to_minor

_payload_digest = getattr(_env, "payload_digest", None) or getattr(
    _env, "event_payload_digest", None)
assert _payload_digest is not None, "seal envelope payload digest function missing"


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/t.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        seed = secrets.token_hex(32)
        signer = PQCSigner(seed)
        monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed)
        now = utc_now()
        key_class = declared_key_class()
        lst = RevocationList.issue(
            g3_genesis, key_class=key_class, plane="bazar", sequence=1,
            issued_at=int(now), expires_at=int(now) + 3600, entries=[])
        existing = {}
        for plane in ("receipts", "ask"):
            try:
                existing[plane] = STORE.get(plane)
            except Exception:
                pass
        STORE.reset_for_tests()
        existing["bazar"] = lst
        STORE.install(existing, genesis_public_key_hex=g3_genesis.public_key_hex)
        body = {
            "envelope_version": BAZAR_EVENT_VERSION,
            "algorithm_id": BAZAR_EVENT_ALGORITHM,
            "digest_algorithm": BAZAR_EVENT_DIGEST,
            "key_class": key_class,
            "key_id": signer.fingerprint,
            "public_key_hex": signer.public_key_hex,
            "plane": "bazar",
            "realm_scope": "*",
            "sequence": 1,
            "valid_from": str(now - 60),
            "valid_until": str(now + 3600),
        }
        signed = sign_delegation(g3_genesis, body)
        session.add(BazarSignerModel(
            key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
            key_class=key_class, realm_scope="*", sequence=1,
            valid_from=str(now - 60), valid_until=str(now + 3600),
            delegation_body_json=__import__("json").dumps(
                signed.body, sort_keys=True),
            delegation_signature_hex=signed.signature_hex, status="ACTIVE"))
        await session.flush()
        yield session
    await engine.dispose()
    STORE.reset_for_tests()
    STORE.install(dict(g3_bundle),
                  genesis_public_key_hex=g3_genesis.public_key_hex)


async def _wallet(db: AsyncSession, balance: str = "100.000000") -> CustodyWallet:
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}",
        tenant_id="T1", owner="owner", label="test",
        balance=0.0, held=0.0, status="ACTIVE",
        created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    if to_minor(balance) > 0:
        await cs.fund_wallet(db, w, float(balance), "opening balance")
    return w


def _executed_payload(batch, src, dst):
    return {
        "batch_id": batch.batch_id,
        "amount_minor": to_minor(batch.amount),
        "fee_minor": to_minor(batch.fee),
        "net_minor": to_minor(batch.amount),
        "total_debit_minor": to_minor(batch.amount) + to_minor(batch.fee),
        "fee_bps": cs.SETTLEMENT_FEE_BPS,
        "fee_min_minor": to_minor(cs.SETTLEMENT_FEE_MIN),
        "from_wallet": batch.from_wallet,
        "to_wallet": batch.to_wallet,
        "hold_id": batch.hold_id,
        "src_balance_minor": to_minor(src.balance),
        "src_held_minor": to_minor(src.held),
        "dst_balance_minor": to_minor(dst.balance),
        "status": batch.status,
    }


async def _executed_event(db, batch):
    rows = (await db.execute(select(SealEventModel).where(
        SealEventModel.object_type == "custody_settlement",
        SealEventModel.object_id == batch.batch_id,
        SealEventModel.event_type == "SETTLEMENT_EXECUTED"))).scalars().all()
    assert len(rows) == 1, f"expected one executed leaf, found {len(rows)}"
    return rows[0]


class TestFeeInsidePayload:
    @pytest.mark.asyncio
    async def test_fee_is_bound_in_the_sealed_payload(self, db):
        src = await _wallet(db, "100.000000")
        dst = await _wallet(db, "0.000000")
        batch = await cs.create_settlement(
            db, src.tenant_id, from_wallet=src.wallet_id,
            to_wallet=dst.wallet_id, amount=10.0,
            reference=None, hold_id=None, memo="")
        await db.flush()
        fee_minor = to_minor(batch.fee)
        assert fee_minor == to_minor(cs._settlement_fee(10.0))

        await cs.execute_settlement(db, batch)
        await db.flush()

        event = await _executed_event(db, batch)
        payload = _executed_payload(batch, src, dst)
        assert _payload_digest(payload) == event.payload_digest, (
            "reconstructed payload does not reproduce the sealed digest")

        fee_rows = (await db.execute(select(CustodyLedgerEntry).where(
            CustodyLedgerEntry.wallet_id == src.wallet_id,
            CustodyLedgerEntry.kind == "FEE"))).scalars().all()
        assert len(fee_rows) == 1
        assert fee_rows[0].amount_minor == fee_minor

        result = await SealVerifier(db).verify_stream(
            "custody", "custody_settlement", batch.batch_id, live_entity=batch)
        assert result.status == VERIFIED

    @pytest.mark.asyncio
    async def test_payload_digest_moves_with_the_fee(self, db):
        src = await _wallet(db, "100.000000")
        dst = await _wallet(db, "0.000000")
        batch = await cs.create_settlement(
            db, src.tenant_id, from_wallet=src.wallet_id,
            to_wallet=dst.wallet_id, amount=10.0,
            reference=None, hold_id=None, memo="")
        await db.flush()
        await cs.execute_settlement(db, batch)
        await db.flush()

        event = await _executed_event(db, batch)
        payload = _executed_payload(batch, src, dst)
        shifted = dict(payload)
        shifted["fee_minor"] = payload["fee_minor"] + 1
        shifted["net_minor"] = payload["net_minor"] - 1
        assert _payload_digest(shifted) != event.payload_digest, (
            "fee shift did not change the payload digest")

    @pytest.mark.asyncio
    async def test_fee_drift_tamper_refuses_execution(self, db, monkeypatch):
        src = await _wallet(db, "100.000000")
        dst = await _wallet(db, "0.000000")
        batch = await cs.create_settlement(
            db, src.tenant_id, from_wallet=src.wallet_id,
            to_wallet=dst.wallet_id, amount=10.0,
            reference=None, hold_id=None, memo="")
        await db.flush()

        prev_guard = os.environ.get("HARMOS_SEAL_GUARD")
        monkeypatch.setenv("HARMOS_SEAL_GUARD", "off")
        batch.fee = float(from_minor(to_minor(batch.fee) + 1))
        await db.flush()
        if prev_guard is None:
            monkeypatch.delenv("HARMOS_SEAL_GUARD", raising=False)
        else:
            monkeypatch.setenv("HARMOS_SEAL_GUARD", prev_guard)

        with pytest.raises(ValueError, match="fee drift"):
            await cs.execute_settlement(db, batch)
        assert batch.status == "FAILED"

        rows = (await db.execute(select(CustodyLedgerEntry).where(
            CustodyLedgerEntry.reference == batch.batch_id))).scalars().all()
        assert rows == [], "fee drift left ledger rows behind"

    @pytest.mark.asyncio
    async def test_post_execution_fee_tamper_is_tampered(self, db, monkeypatch):
        src = await _wallet(db, "100.000000")
        dst = await _wallet(db, "0.000000")
        batch = await cs.create_settlement(
            db, src.tenant_id, from_wallet=src.wallet_id,
            to_wallet=dst.wallet_id, amount=10.0,
            reference=None, hold_id=None, memo="")
        await db.flush()
        await cs.execute_settlement(db, batch)
        await db.flush()

        prev_guard = os.environ.get("HARMOS_SEAL_GUARD")
        monkeypatch.setenv("HARMOS_SEAL_GUARD", "off")
        batch.fee = float(from_minor(to_minor(batch.fee) + 1))
        await db.flush()
        if prev_guard is None:
            monkeypatch.delenv("HARMOS_SEAL_GUARD", raising=False)
        else:
            monkeypatch.setenv("HARMOS_SEAL_GUARD", prev_guard)

        result = await SealVerifier(db).verify_stream(
            "custody", "custody_settlement", batch.batch_id, live_entity=batch)
        assert result.status == TAMPERED
