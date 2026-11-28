# -*- coding: utf-8 -*-
"""Oracle news — sealed, dedup, cluster, ETag."""
from __future__ import annotations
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
from harmos.models.oracle_news import OracleNewsItemModel
from harmos.services.oracle_news_service import oracle_news_service


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/news.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_fetch_and_seal(db):
    result = await oracle_news_service.fetch_and_seal(db, topic="test", limit=3)
    assert result["feed_mode"] in ("live", "seed", "cached")
    assert len(result["items"]) > 0
    for item in result["items"]:
        assert item.item_id.startswith("nws_")
        assert item.receipt_id.startswith("rcp_")
        assert len(item.content_hash) == 128
        assert len(item.leaf_hash) == 128
        assert item.published_at != item.retrieved_at or item.published_at > 0


@pytest.mark.asyncio
async def test_seal_events_fire(db):
    result = await oracle_news_service.fetch_and_seal(db, topic="test", limit=2)
    for item in result["items"]:
        events = (await db.execute(
            select(SealEventModel).where(
                SealEventModel.plane == "oracle",
                SealEventModel.object_type == "ORACLE_NEWS_ITEM",
                SealEventModel.object_id == item.item_id,
            )
        )).scalars().all()
        assert len(events) >= 1, f"no seal for {item.item_id}"
        assert events[0].event_type == "ORACLE_NEWS_ITEM_SEALED"


@pytest.mark.asyncio
async def test_dedup_by_content_hash(db):
    # Fetch twice — same seed items, should dedup
    r1 = await oracle_news_service.fetch_and_seal(db, topic="dedup", limit=3)
    r2 = await oracle_news_service.fetch_and_seal(db, topic="dedup", limit=3)
    # Second fetch: all content_hashes already seen → 0 new items
    assert len(r2["items"]) == 0, f"expected 0 new, got {len(r2['items'])}"


@pytest.mark.asyncio
async def test_cluster_id(db):
    result = await oracle_news_service.fetch_and_seal(db, topic="cluster", limit=5)
    cluster_ids = {item.cluster_id for item in result["items"]}
    # All seed items have different headlines → different clusters
    assert len(cluster_ids) == len(result["items"])


@pytest.mark.asyncio
async def test_list_items(db):
    await oracle_news_service.fetch_and_seal(db, topic="list", limit=3)
    payload = await oracle_news_service.list_items(db, topic="list", limit=10)
    assert "as_of" in payload
    assert "feed_mode" in payload
    assert "items" in payload
    assert len(payload["items"]) > 0
    for item in payload["items"]:
        assert "receipt_id" in item
        assert "published_at" in item
        assert "retrieved_at" in item


@pytest.mark.asyncio
async def test_get_item(db):
    result = await oracle_news_service.fetch_and_seal(db, topic="get", limit=1)
    item_id = result["items"][0].item_id
    item = await oracle_news_service.get_item(db, item_id)
    assert item is not None
    assert item["item_id"] == item_id
    assert "body_excerpt" in item
    assert "corrections" in item
    assert item["corrections"] == []


@pytest.mark.asyncio
async def test_get_item_not_found(db):
    item = await oracle_news_service.get_item(db, "nws_nonexistent")
    assert item is None

@pytest.mark.asyncio
async def test_correct_item_append_only(db):
    """Correction preserves original content_hash, updates item."""
    result = await oracle_news_service.fetch_and_seal(db, topic="corr", limit=1)
    item = result["items"][0]
    original_hash = item.content_hash

    correction = await oracle_news_service.correct_item(
        db, item_id=item.item_id, reason="typo in headline",
        new_headline="Corrected headline")

    assert correction["original_content_hash"] == original_hash
    assert correction["new_content_hash"] != original_hash
    assert correction["reason"] == "typo in headline"

    # Item updated
    updated = await oracle_news_service.get_item(db, item.item_id)
    assert updated["headline"] == "Corrected headline"
    assert updated["content_hash"] == correction["new_content_hash"]
    assert len(updated["corrections"]) == 1
    assert updated["corrections"][0]["original_content_hash"] == original_hash


@pytest.mark.asyncio
async def test_correct_item_not_found(db):
    with pytest.raises(ValueError, match="not found"):
        await oracle_news_service.correct_item(
            db, item_id="nws_nonexistent", reason="test")


@pytest.mark.asyncio
async def test_correct_item_identical_hash_rejected(db):
    """Correction producing identical content_hash is rejected."""
    result = await oracle_news_service.fetch_and_seal(db, topic="corr2", limit=1)
    item = result["items"][0]
    with pytest.raises(ValueError, match="identical content_hash"):
        await oracle_news_service.correct_item(
            db, item_id=item.item_id, reason="no change",
            new_headline=item.headline, new_summary=item.summary)


@pytest.mark.asyncio
async def test_correction_sealed(db):
    """Correction produces ORACLE_NEWS_CORRECTION_SEALED event."""
    result = await oracle_news_service.fetch_and_seal(db, topic="corr3", limit=1)
    item = result["items"][0]
    correction = await oracle_news_service.correct_item(
        db, item_id=item.item_id, reason="test",
        new_headline="New headline")

    events = (await db.execute(
        select(SealEventModel).where(
            SealEventModel.plane == "oracle",
            SealEventModel.object_type == "ORACLE_NEWS_CORRECTION",
            SealEventModel.object_id == correction["correction_id"],
        )
    )).scalars().all()
    assert len(events) >= 1
    assert events[0].event_type == "ORACLE_NEWS_CORRECTION_SEALED"

@pytest.mark.asyncio
async def test_health(db):
    """Health endpoint reports feed_mode, item_count, upstream status."""
    await oracle_news_service.fetch_and_seal(db, topic="health", limit=2)
    h = await oracle_news_service.health(db)
    assert h["feed_mode"] in ("live", "seed", "cached")
    assert h["item_count"] >= 2
    assert h["last_fetch_at"] is not None
    assert h["last_fetch_iso"] is not None
    assert "upstream_configured" in h
    assert "as_of" in h
