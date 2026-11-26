# -*- coding: utf-8 -*-
"""S7 phase 2: batch stream chain continuity across multiple batches.

Every batch on the same (plane, object_type, epoch_day) shares one
batch stream. Each BATCH_SEALED event must chain to the previous one.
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
from harmos.lib.seal import ActorContext, SealWriter, GENESIS_PREV
from harmos.lib.seal.models import SealEventModel, SealStreamModel
from harmos.models.economy import CustodyWallet

_ACTOR = ActorContext("system", "chain-test", "0" * 128)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/bc.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _wallet(db):
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}", tenant_id="T1",
        owner="o", label="c", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w); await db.flush()
    return w


@pytest.mark.asyncio
async def test_multiple_batches_share_one_stream_and_chain(db):
    """Three batches on the same epoch_day -> one batch stream, three
    BATCH_SEALED events, chained by prev_leaf_hash."""
    epoch_day = 20000
    batch_ids = []
    for _ in range(3):
        w = await _wallet(db)
        bid = f"BATCH-{secrets.token_hex(4).upper()}"
        await SealWriter(db).append_batch(
            items=[{"entity": w, "event_type": "EVT", "payload": {}}],
            batch_id=bid, epoch_day=epoch_day, actor=_ACTOR,
        )
        batch_ids.append(bid)
    await db.flush()

    # Find the batch stream for (custody, CUSTODY_WALLET, 20000)
    import hashlib
    stream_id = hashlib.sha512(
        f"batch|custody|CUSTODY_WALLET|{epoch_day}".encode()
    ).hexdigest()[:32].upper()

    streams = (await db.execute(
        select(SealStreamModel).where(
            SealStreamModel.stream_id == stream_id)
    )).scalars().all()
    assert len(streams) == 1, f"expected 1 stream, got {len(streams)}"
    stream = streams[0]
    assert stream.chain_length == 3, f"expected 3 leaves, got {stream.chain_length}"

    # All three BATCH_SEALED events chained
    events = list((await db.execute(
        select(SealEventModel).where(
            SealEventModel.stream_id == stream_id,
            SealEventModel.event_type == "BATCH_SEALED",
        ).order_by(SealEventModel.event_sequence)
    )).scalars().all())
    assert len(events) == 3
    assert events[0].prev_leaf_hash == GENESIS_PREV
    assert events[1].prev_leaf_hash == events[0].leaf_hash
    assert events[2].prev_leaf_hash == events[1].leaf_hash
    assert stream.chain_head == events[2].leaf_hash


@pytest.mark.asyncio
async def test_different_epoch_days_use_different_streams(db):
    """Same plane+type, different epoch_day -> two separate streams."""
    w1 = await _wallet(db)
    w2 = await _wallet(db)
    await SealWriter(db).append_batch(
        items=[{"entity": w1, "event_type": "EVT", "payload": {}}],
        batch_id="B1", epoch_day=20000, actor=_ACTOR,
    )
    await SealWriter(db).append_batch(
        items=[{"entity": w2, "event_type": "EVT", "payload": {}}],
        batch_id="B2", epoch_day=20001, actor=_ACTOR,
    )
    await db.flush()

    import hashlib
    sid_20000 = hashlib.sha512(
        b"batch|custody|CUSTODY_WALLET|20000").hexdigest()[:32].upper()
    sid_20001 = hashlib.sha512(
        b"batch|custody|CUSTODY_WALLET|20001").hexdigest()[:32].upper()
    assert sid_20000 != sid_20001

    streams = (await db.execute(
        select(SealStreamModel).where(
            SealStreamModel.stream_id.in_([sid_20000, sid_20001]))
    )).scalars().all()
    assert len(streams) == 2
    for s in streams:
        assert s.chain_length == 1
