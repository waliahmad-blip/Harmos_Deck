# -*- coding: utf-8 -*-
"""S7 phase 1: append_batch — grouping, root computation, BATCH_SEALED event."""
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
from harmos.lib.merkle import MerkleTree, _batch_root as compute_batch_root
from harmos.lib.seal import ActorContext, SealWriter
from harmos.lib.seal.models import SealBatchModel, SealEventModel
from harmos.models.economy import CustodyWallet

_ACTOR = ActorContext("system", "batch-test", "0" * 128)


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/batch.db")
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
        owner="o", label="b", balance=0.0, held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00")
    db.add(w); await db.flush()
    return w


@pytest.mark.asyncio
async def test_append_batch_seals_events_and_root(db):
    wallets = [await _wallet(db) for _ in range(3)]
    batch_id = f"BATCH-{secrets.token_hex(4).upper()}"
    epoch_day = 20000

    result = await SealWriter(db).append_batch(
        items=[
            {"entity": w, "event_type": "EVT", "payload": {"i": i}}
            for i, w in enumerate(wallets)
        ],
        batch_id=batch_id, epoch_day=epoch_day, actor=_ACTOR,
    )
    await db.flush()

    assert result["event_count"] == 3
    assert len(result["batch_root"]) == 128
    int(result["batch_root"], 16)

    q = select(SealEventModel).where(SealEventModel.batch_id == batch_id)
    events = list((await db.execute(q)).scalars().all())
    assert len(events) == 4  # 3 domain + 1 BATCH_SEALED
    batch_sealed = [e for e in events if e.event_type == "BATCH_SEALED"]
    assert len(batch_sealed) == 1

    bq = select(SealBatchModel).where(SealBatchModel.batch_id == batch_id)
    brow = (await db.execute(bq)).scalars().first()
    assert brow is not None
    assert brow.batch_root == result["batch_root"]
    assert brow.event_count == 3


@pytest.mark.asyncio
async def test_append_batch_root_is_reproducible(db):
    wallets = [await _wallet(db) for _ in range(3)]
    batch_id = f"BATCH-{secrets.token_hex(4).upper()}"
    epoch_day = 20000

    result = await SealWriter(db).append_batch(
        items=[
            {"entity": w, "event_type": "EVT", "payload": {"i": i}}
            for i, w in enumerate(wallets)
        ],
        batch_id=batch_id, epoch_day=epoch_day, actor=_ACTOR,
    )
    await db.flush()

    q = select(SealEventModel).where(
        SealEventModel.batch_id == batch_id,
        SealEventModel.event_type == "EVT",
    ).order_by(SealEventModel.event_sequence)
    leaves = [bytes.fromhex(e.leaf_hash) for e in (await db.execute(q)).scalars().all()]
    try:
        tree = MerkleTree(leaves)
    except (TypeError, ValueError):
        tree = MerkleTree([l.hex() for l in leaves])
    tree_root = tree.root
    if isinstance(tree_root, str):
        tree_root = bytes.fromhex(tree_root)
    recomputed = compute_batch_root(batch_id, epoch_day, tree_root).hex()
    assert recomputed == result["batch_root"]


@pytest.mark.asyncio
async def test_append_batch_rejects_mixed_planes(db):
    w = await _wallet(db)
    from harmos.models.bazar import BazarModerationFlagModel
    flag = BazarModerationFlagModel(
        flag_id=f"FLG-{secrets.token_hex(4).upper()}",
        herald_id="h1", realm_id="rlm_bazar_genesis",
        raised_by="engine", category="manual", severity="low",
        status="open", summary="s", evidence=[], dedupe_key="dk",
        raise_count=1, updated_at=1_765_000_000.0,  # BazarModerationFlagModel.updated_at is Float
    )
    db.add(flag); await db.flush()

    with pytest.raises(Exception, match="share plane and object_type"):
        await SealWriter(db).append_batch(
            items=[
                {"entity": w, "event_type": "EVT", "payload": {}},
                {"entity": flag, "event_type": "EVT", "payload": {}},
            ],
            batch_id="B-1", epoch_day=20000, actor=_ACTOR,
        )


@pytest.mark.asyncio
async def test_append_batch_rejects_empty(db):
    with pytest.raises(Exception, match="at least one item"):
        await SealWriter(db).append_batch(
            items=[], batch_id="B-1", epoch_day=20000, actor=_ACTOR,
        )
