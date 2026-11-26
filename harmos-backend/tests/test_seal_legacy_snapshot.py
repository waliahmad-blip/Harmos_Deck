# -*- coding: utf-8 -*-
"""S5-A4 — LEGACY_SNAPSHOT seq 0 capability.

A LEGACY_SNAPSHOT stream starts with a synthetic seq-0 event that captures
the entity's pre-cutover state. Subsequent events are real domain mutations.
The genesis prev hash is the same GENESIS_PREV; the difference is the
stream's genesis_mode field and the seq-0 event's event_type.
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
from harmos.lib.seal import ActorContext, SealWriter
from harmos.lib.seal.envelope import GENESIS_PREV
from harmos.lib.seal.exceptions import SealPayloadError
from harmos.lib.seal.models import SealStreamModel
from harmos.models.economy import CustodyWallet


_ACTOR = ActorContext("system", "test-backfill", "0" * 128)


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


def _wallet() -> CustodyWallet:
    return CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="legacy", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")


async def _stream(db, wallet_id):
    q = select(SealStreamModel).where(
        SealStreamModel.plane == "custody",
        SealStreamModel.object_type == "CUSTODY_WALLET",
        SealStreamModel.object_id == wallet_id,
    )
    return (await db.execute(q)).scalars().first()


@pytest.mark.asyncio
async def test_legacy_snapshot_seq_0_creates_legacy_stream(db):
    w = _wallet()
    db.add(w)
    await db.flush()
    event = await SealWriter(db).append(
        w, event_type="LEGACY_SNAPSHOT", actor=_ACTOR,
        payload={"reason": "cutover backfill"},
        genesis_mode="LEGACY_SNAPSHOT",
    )
    assert event.event_sequence == 0
    assert event.event_type == "LEGACY_SNAPSHOT"
    assert event.prev_leaf_hash == GENESIS_PREV
    stream = await _stream(db, w.wallet_id)
    assert stream is not None
    assert stream.genesis_mode == "LEGACY_SNAPSHOT"
    assert stream.chain_length == 1


@pytest.mark.asyncio
async def test_legacy_snapshot_then_native_event(db):
    w = _wallet()
    db.add(w)
    await db.flush()
    e0 = await SealWriter(db).append(
        w, event_type="LEGACY_SNAPSHOT", actor=_ACTOR,
        payload={"reason": "cutover backfill"},
        genesis_mode="LEGACY_SNAPSHOT",
    )
    w.balance = 10.0
    e1 = await SealWriter(db).append(
        w, event_type="WALLET_FUNDED", actor=_ACTOR,
        payload={"amount_minor": 10_000_000},
    )
    assert e1.event_sequence == 1
    assert e1.prev_leaf_hash == e0.leaf_hash
    stream = await _stream(db, w.wallet_id)
    assert stream.chain_length == 2
    assert stream.genesis_mode == "LEGACY_SNAPSHOT"


@pytest.mark.asyncio
async def test_legacy_snapshot_rejects_mismatched_event_type(db):
    w = _wallet()
    db.add(w)
    await db.flush()
    with pytest.raises(SealPayloadError, match="LEGACY_SNAPSHOT genesis requires"):
        await SealWriter(db).append(
            w, event_type="WALLET_CREATED", actor=_ACTOR,
            payload={}, genesis_mode="LEGACY_SNAPSHOT",
        )


@pytest.mark.asyncio
async def test_legacy_snapshot_rejects_at_seq_1(db):
    w = _wallet()
    db.add(w)
    await db.flush()
    await SealWriter(db).append(
        w, event_type="WALLET_CREATED", actor=_ACTOR, payload={})
    with pytest.raises(SealPayloadError, match="only valid at event_sequence 0"):
        await SealWriter(db).append(
            w, event_type="LEGACY_SNAPSHOT", actor=_ACTOR, payload={})


@pytest.mark.asyncio
async def test_unknown_genesis_mode_rejected(db):
    w = _wallet()
    db.add(w)
    await db.flush()
    with pytest.raises(SealPayloadError, match="unknown genesis_mode"):
        await SealWriter(db).append(
            w, event_type="WALLET_CREATED", actor=_ACTOR,
            payload={}, genesis_mode="BOGUS",
        )
