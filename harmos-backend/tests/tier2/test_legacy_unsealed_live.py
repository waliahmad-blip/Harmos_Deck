# -*- coding: utf-8 -*-
"""Live LEGACY_UNSEALED verification against real DB state."""
from __future__ import annotations
import secrets
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from harmos.database import Base
import harmos.models  # noqa: F401
try:
    from _seal_helpers import provision_seal_signer
except ImportError:
    from tests._seal_helpers import provision_seal_signer
from harmos.lib.seal import SealVerifier, LEGACY_UNSEALED, TAMPERED
from harmos.lib.seal.models import PlaneCutoverModel
from harmos.models.economy import CustodyWallet


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/legacy.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


def _bare_wallet():
    return CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="legacy", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")


@pytest.mark.asyncio
async def test_no_stream_no_cutover_is_legacy(db):
    w = _bare_wallet(); db.add(w); await db.flush()
    result = await SealVerifier(db).verify_stream(
        "custody", "CUSTODY_WALLET", w.wallet_id)
    assert result.status == LEGACY_UNSEALED, f"got {result}"


@pytest.mark.asyncio
async def test_no_stream_cutover_not_sealed_is_legacy(db):
    w = _bare_wallet(); db.add(w); await db.flush()
    db.add(PlaneCutoverModel(
        plane="custody", cutover_at="2026-11-26T00:00:00+00:00",
        legacy_bounds_json="{}", sealed_enabled=False, seal_event_id=None))
    await db.flush()
    result = await SealVerifier(db).verify_stream(
        "custody", "CUSTODY_WALLET", w.wallet_id)
    assert result.status == LEGACY_UNSEALED, f"got {result}"


@pytest.mark.asyncio
async def test_no_stream_after_cutover_is_tampered(db):
    w = _bare_wallet(); db.add(w); await db.flush()
    db.add(PlaneCutoverModel(
        plane="custody", cutover_at="2026-11-26T00:00:00+00:00",
        legacy_bounds_json="{}", sealed_enabled=True,
        seal_event_id="EVT-FAKE"))
    await db.flush()
    result = await SealVerifier(db).verify_stream(
        "custody", "CUSTODY_WALLET", w.wallet_id)
    assert result.status == TAMPERED, f"got {result}"
