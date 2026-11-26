# -*- coding: utf-8 -*-
"""Signer rotation: old leaves verify under old key, new under new, chain continuous."""
from __future__ import annotations
import secrets
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.lib.merkle import PQCSigner
from harmos.lib.seal import ActorContext, SealVerifier, SealWriter, VERIFIED
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.models.economy import CustodyWallet
from harmos.services.bazar_deals import ChainWriter

_ACTOR = ActorContext("system", "rotation-test", "0" * 128)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/rot.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


def _add_signer_row(db, signer, sequence):
    now = utc_now()
    db.add(BazarSignerModel(
        key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
        key_class="DEV", realm_scope="*", sequence=sequence,
        valid_from=str(now - 60), valid_until=str(now + 3600),
        delegation_body_json="{}", delegation_signature_hex="0" * 128,
        status="ACTIVE"))


@pytest.mark.asyncio
async def test_rotation_continuous_chain(db, monkeypatch):
    seed_a = secrets.token_hex(32); signer_a = PQCSigner(seed_a)
    seed_b = secrets.token_hex(32); signer_b = PQCSigner(seed_b)
    _add_signer_row(db, signer_a, sequence=1)
    monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed_a)
    await db.flush()

    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="rot", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w); await db.flush()
    e1 = await SealWriter(db).append(w, event_type="EVT_1", actor=_ACTOR, payload={})
    assert e1.key_id == signer_a.fingerprint

    a_row = (await db.execute(select(BazarSignerModel).where(
        BazarSignerModel.key_id == signer_a.fingerprint))).scalars().first()
    a_row.status = "REVOKED"
    _add_signer_row(db, signer_b, sequence=2)
    monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed_b)
    await db.flush()

    e2 = await SealWriter(db).append(w, event_type="EVT_2", actor=_ACTOR, payload={})
    assert e2.key_id == signer_b.fingerprint
    assert e2.prev_leaf_hash == e1.leaf_hash
    assert e2.event_sequence == 1

    result = await SealVerifier(db).verify_stream(
        "custody", "CUSTODY_WALLET", w.wallet_id)
    assert result.status == VERIFIED, f"got {result}"
