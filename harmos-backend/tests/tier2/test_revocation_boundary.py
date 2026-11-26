# -*- coding: utf-8 -*-
"""Signer window boundaries via the ORIGINAL resolver."""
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
from harmos.lib.bazar_event_seal import BazarEventSealError
from harmos.lib.merkle import PQCSigner
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.services.bazar_deals import ChainWriter


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/rev.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _setup(db, monkeypatch, vf, vu):
    seed = secrets.token_hex(32); signer = PQCSigner(seed)
    monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed)
    existing = (await db.execute(select(BazarSignerModel).where(
        BazarSignerModel.status == "ACTIVE"))).scalars().all()
    for row in existing: row.status = "REVOKED"
    db.add(BazarSignerModel(
        key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
        key_class="DEV", realm_scope="*", sequence=99,
        valid_from=str(vf), valid_until=str(vu),
        delegation_body_json="{}", delegation_signature_hex="0" * 128,
        status="ACTIVE"))
    await db.flush()
    return signer


@pytest.mark.asyncio
async def test_valid_window_accepted(db, monkeypatch):
    now = utc_now()
    signer = await _setup(db, monkeypatch, now - 60, now + 3600)
    row, _ = await ChainWriter._original_resolve_signer(db, "T1")
    assert row.key_id == signer.fingerprint


@pytest.mark.asyncio
async def test_before_window_rejected(db, monkeypatch):
    now = utc_now()
    await _setup(db, monkeypatch, now + 100, now + 3600)
    with pytest.raises(BazarEventSealError):
        await ChainWriter._original_resolve_signer(db, "T1")


@pytest.mark.asyncio
async def test_after_window_rejected(db, monkeypatch):
    now = utc_now()
    await _setup(db, monkeypatch, now - 3600, now - 100)
    with pytest.raises(BazarEventSealError):
        await ChainWriter._original_resolve_signer(db, "T1")
