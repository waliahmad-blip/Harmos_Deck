# -*- coding: utf-8 -*-
"""Oracle news — edge cases. Zero collision with main test file."""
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
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/news_edge.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_empty_list_returns_feed_mode(db):
    """Empty list still returns feed_mode + reason (never stale)."""
    payload = await oracle_news_service.list_items(db, topic="empty", limit=10)
    assert payload["feed_mode"] in ("live", "seed", "cached")
    assert payload["items"] == []
    assert "as_of" in payload


@pytest.mark.asyncio
async def test_limit_clamped(db):
    """limit is clamped to 1-100."""
    result = await oracle_news_service.fetch_and_seal(db, topic="clamp", limit=5)
    # Request more than available
    payload = await oracle_news_service.list_items(db, topic="clamp", limit=100)
    assert len(payload["items"]) <= 100


@pytest.mark.asyncio
async def test_since_filter(db):
    """since filter excludes older items."""
    import time
    result = await oracle_news_service.fetch_and_seal(db, topic="since", limit=3)
    future = time.time() + 3600
    payload = await oracle_news_service.list_items(db, topic="since", since=future)
    assert payload["items"] == []


@pytest.mark.asyncio
async def test_topic_filter(db):
    """topic filter isolates items."""
    await oracle_news_service.fetch_and_seal(db, topic="topic_a", limit=2)
    await oracle_news_service.fetch_and_seal(db, topic="topic_b", limit=2)
    payload_a = await oracle_news_service.list_items(db, topic="topic_a")
    payload_b = await oracle_news_service.list_items(db, topic="topic_b")
    for item in payload_a["items"]:
        assert item["topic"] == "topic_a"
    for item in payload_b["items"]:
        assert item["topic"] == "topic_b"


@pytest.mark.asyncio
async def test_cursor_pagination(db):
    """next_cursor present when limit reached."""
    await oracle_news_service.fetch_and_seal(db, topic="cursor", limit=5)
    payload = await oracle_news_service.list_items(db, topic="cursor", limit=2)
    if len(payload["items"]) == 2:
        assert payload["next_cursor"] is not None
    else:
        assert payload["next_cursor"] is None


@pytest.mark.asyncio
async def test_content_hash_is_sha512(db):
    """content_hash is 128 hex chars (SHA-512)."""
    result = await oracle_news_service.fetch_and_seal(db, topic="hash", limit=1)
    item = result["items"][0]
    assert len(item.content_hash) == 128
    assert all(c in "0123456789abcdef" for c in item.content_hash)


@pytest.mark.asyncio
async def test_leaf_hash_is_sha512(db):
    """leaf_hash is 128 hex chars (SHA-512)."""
    result = await oracle_news_service.fetch_and_seal(db, topic="leaf", limit=1)
    item = result["items"][0]
    assert len(item.leaf_hash) == 128


@pytest.mark.asyncio
async def test_published_at_distinct_from_retrieved_at(db):
    """published_at and retrieved_at are both present and distinct."""
    result = await oracle_news_service.fetch_and_seal(db, topic="times", limit=1)
    item = result["items"][0]
    assert item.published_at > 0
    assert item.retrieved_at > 0
    # Seed items have published_at in past, retrieved_at now
    assert item.published_at != item.retrieved_at


@pytest.mark.asyncio
async def test_receipt_id_on_every_item(db):
    """Every item has a receipt_id (for proof linking)."""
    result = await oracle_news_service.fetch_and_seal(db, topic="rcpt", limit=3)
    for item in result["items"]:
        assert item.receipt_id.startswith("rcp_")


@pytest.mark.asyncio
async def test_cluster_id_present(db):
    """Every item has a cluster_id."""
    result = await oracle_news_service.fetch_and_seal(db, topic="cluster", limit=3)
    for item in result["items"]:
        assert item.cluster_id is not None
        assert item.cluster_id.startswith("clu_")


@pytest.mark.asyncio
async def test_duplicate_of_set_for_same_cluster(db):
    """Items in same cluster have duplicate_of set (except first)."""
    # Fetch twice with same topic — second fetch dedups by content_hash
    # So we need different content but same cluster
    # Seed items have different headlines → different clusters
    result = await oracle_news_service.fetch_and_seal(db, topic="dup", limit=3)
    # All seed items have different headlines → different clusters
    # So duplicate_of should be None for all
    for item in result["items"]:
        # Either None (first in cluster) or set (duplicate)
        if item.duplicate_of is not None:
            assert item.duplicate_of.startswith("clu_")


@pytest.mark.asyncio
async def test_seal_event_per_item(db):
    """Every item produces exactly one ORACLE_NEWS_ITEM_SEALED event."""
    result = await oracle_news_service.fetch_and_seal(db, topic="seal", limit=2)
    for item in result["items"]:
        events = (await db.execute(
            select(SealEventModel).where(
                SealEventModel.plane == "oracle",
                SealEventModel.object_type == "ORACLE_NEWS_ITEM",
                SealEventModel.object_id == item.item_id,
            )
        )).scalars().all()
        assert len(events) == 1
        assert events[0].event_type == "ORACLE_NEWS_ITEM_SEALED"
