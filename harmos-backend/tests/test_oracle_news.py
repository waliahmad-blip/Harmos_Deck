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
