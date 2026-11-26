# -*- coding: utf-8 -*-
"""S5-A2.2b — wallet lifecycle + ledger entry seals."""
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
from harmos.lib.seal.models import SealEventModel
from harmos.models.economy import CustodyWallet
from harmos.services import custodian_service as cs


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/lifecycle.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _wallet(db: AsyncSession, balance: str = "10.0", fund: bool = True) -> CustodyWallet:
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="owner", label="lifecycle", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    if fund:
        await cs.fund_wallet(db, w, float(balance), "opening")
        await db.flush()
    return w


async def _wallet_events(db: AsyncSession, wallet_id: str) -> list[str]:
    q = select(SealEventModel).where(
        SealEventModel.plane == "custody",
        SealEventModel.object_type == "CUSTODY_WALLET",
        SealEventModel.object_id == wallet_id,
    ).order_by(SealEventModel.event_sequence)
    return [e.event_type for e in (await db.execute(q)).scalars().all()]


@pytest.mark.asyncio
async def test_update_wallet_emits_leaf(db):
    w = await _wallet(db)
    await cs.update_wallet(db, w, label="new-label")
    assert "WALLET_UPDATED" in await _wallet_events(db, w.wallet_id)


@pytest.mark.asyncio
async def test_freeze_wallet_emits_leaf(db):
    w = await _wallet(db)
    await cs.freeze_wallet(db, w, reason="test")
    assert "WALLET_FROZEN" in await _wallet_events(db, w.wallet_id)


@pytest.mark.asyncio
async def test_unfreeze_wallet_emits_leaf(db):
    w = await _wallet(db)
    await cs.freeze_wallet(db, w, reason="test")
    await cs.unfreeze_wallet(db, w)
    assert "WALLET_UNFROZEN" in await _wallet_events(db, w.wallet_id)


@pytest.mark.asyncio
async def test_close_wallet_emits_leaf(db):
    w = await _wallet(db, fund=False)
    await cs.close_wallet(db, w)
    assert "WALLET_CLOSED" in await _wallet_events(db, w.wallet_id)


@pytest.mark.asyncio
async def test_ledger_entry_emits_leaf(db):
    w = await _wallet(db, "10.0")
    q = select(SealEventModel).where(
        SealEventModel.plane == "custody",
        SealEventModel.object_type == "CUSTODY_LEDGER_ENTRY",
    )
    events = list((await db.execute(q)).scalars().all())
    assert len(events) >= 1
    assert all(e.event_type.startswith("LEDGER_") for e in events)
