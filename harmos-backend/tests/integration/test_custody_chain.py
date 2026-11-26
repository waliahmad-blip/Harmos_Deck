# -*- coding: utf-8 -*-
"""Integration: full custody lifecycle, every leaf in order.

Each transition is tested alone elsewhere. This proves they compose.
"""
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
from harmos.services import custodian_service as cs


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/chain.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _events(db, object_type, object_id):
    q = select(SealEventModel).where(
        SealEventModel.plane == "custody",
        SealEventModel.object_type == object_type,
        SealEventModel.object_id == object_id,
    ).order_by(SealEventModel.event_sequence)
    return [e.event_type for e in (await db.execute(q)).scalars().all()]


@pytest.mark.asyncio
async def test_full_custody_lifecycle(db):
    w = await cs.create_wallet(db, "T1", owner="o", label="l", currency="HCR")
    await db.flush()
    await cs.fund_wallet(db, w, 100.0, "seed")
    await db.flush()
    hold = await cs.place_hold(db, w, amount=10.0, reason="r", reference="ref")
    await db.flush()
    await cs.release_hold(db, hold)
    await db.flush()
    req = await cs.request_withdrawal(
        db, w, amount=5.0, destination="d", reason="r", requested_by="a")
    await db.flush()
    await cs.cancel_withdrawal(db, req, actor="a")
    await db.flush()

    wallet_events = await _events(db, "CUSTODY_WALLET", w.wallet_id)
    assert wallet_events == [
        "WALLET_CREATED", "WALLET_FUNDED", "WALLET_RESERVED",
        "WALLET_RELEASED", "WALLET_RESERVED", "WALLET_RELEASED",
    ], f"unexpected wallet sequence: {wallet_events}"

    hold_events = await _events(db, "custody_hold", hold.hold_id)
    assert hold_events == ["HOLD_PLACED", "HOLD_RELEASED"]

    req_events = await _events(db, "WITHDRAWAL_REQUEST", req.withdrawal_id)
    assert req_events == ["WITHDRAWAL_REQUESTED", "WITHDRAWAL_CANCELLED"]
