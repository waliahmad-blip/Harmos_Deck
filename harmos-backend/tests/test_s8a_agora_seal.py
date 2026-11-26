# -*- coding: utf-8 -*-
"""S8a — agora listing/order/quote/rating seals via real service paths."""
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
from harmos.services import agora_service as ag


@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/agora.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        await provision_seal_signer(session, g3_genesis, monkeypatch)
        yield session
    await engine.dispose()


async def _events(db, object_type, object_id):
    q = select(SealEventModel).where(
        SealEventModel.plane == "agora",
        SealEventModel.object_type == object_type,
        SealEventModel.object_id == object_id,
    ).order_by(SealEventModel.event_sequence)
    return [e.event_type for e in (await db.execute(q)).scalars().all()]


async def _listing(db):
    return await ag.create_listing(
        db, "T1", seller="s1", title="t", category="ROUTE",
        description="d", price=10.0, unit="flat")


@pytest.mark.asyncio
async def test_create_listing_sealed(db):
    lst = await _listing(db)
    events = await _events(db, "AGORA_LISTING", lst.listing_id)
    assert "AGORA_LISTING_CREATED" in events, f"got {events}"


@pytest.mark.asyncio
async def test_update_listing_sealed(db):
    lst = await _listing(db)
    await ag.update_listing(db, lst, title="new title")
    events = await _events(db, "AGORA_LISTING", lst.listing_id)
    assert "AGORA_LISTING_UPDATED" in events


@pytest.mark.asyncio
async def test_delist_listing_sealed(db):
    lst = await _listing(db)
    await ag.delist_listing(db, lst)
    events = await _events(db, "AGORA_LISTING", lst.listing_id)
    assert "AGORA_LISTING_DELISTED" in events


@pytest.mark.asyncio
async def test_duplicate_listing_sealed(db):
    lst = await _listing(db)
    clone = await ag.duplicate_listing(db, lst)
    events = await _events(db, "AGORA_LISTING", clone.listing_id)
    assert "AGORA_LISTING_CREATED" in events


@pytest.mark.asyncio
async def test_issue_quote_sealed(db):
    lst = await _listing(db)
    quote = await ag.issue_quote(db, "T1", lst, qty=2.0)
    events = await _events(db, "AGORA_QUOTE", quote.quote_id)
    assert "AGORA_QUOTE_ISSUED" in events


@pytest.mark.asyncio
async def test_place_order_sealed(db):
    lst = await _listing(db)
    order = await ag.place_order(
        db, "T1", lst, buyer="b1", qty=1.0, buyer_wallet=None)
    events = await _events(db, "AGORA_ORDER", order.order_id)
    assert "AGORA_ORDER_PLACED" in events


@pytest.mark.asyncio
async def test_place_order_with_quote_sealed(db):
    lst = await _listing(db)
    quote = await ag.issue_quote(db, "T1", lst, qty=1.0)
    order = await ag.place_order(
        db, "T1", lst, buyer="b1", qty=1.0, buyer_wallet=None,
        quote_id=quote.quote_id)
    order_events = await _events(db, "AGORA_ORDER", order.order_id)
    quote_events = await _events(db, "AGORA_QUOTE", quote.quote_id)
    assert "AGORA_ORDER_PLACED" in order_events
    assert "AGORA_QUOTE_USED" in quote_events


@pytest.mark.asyncio
async def test_place_order_with_escrow_sealed(db):
    from harmos.services import custodian_service as cs
    wallet = await cs.create_wallet(db, "T1", owner="b1", label="w", currency="HCR")
    await cs.fund_wallet(db, wallet, 100.0, "seed")
    lst = await _listing(db)
    order = await ag.place_order(
        db, "T1", lst, buyer="b1", qty=1.0, buyer_wallet=wallet.wallet_id)
    events = await _events(db, "AGORA_ORDER", order.order_id)
    assert "AGORA_ORDER_PLACED" in events
    assert "AGORA_ORDER_ESCROWED" in events


@pytest.mark.asyncio
async def test_escalate_dispute_sealed(db):
    lst = await _listing(db)
    order = await ag.place_order(
        db, "T1", lst, buyer="b1", qty=1.0, buyer_wallet=None)
    await ag.escalate_dispute(db, order, claim="bad", opened_by="BUYER")
    events = await _events(db, "AGORA_ORDER", order.order_id)
    assert "AGORA_ORDER_DISPUTED" in events


@pytest.mark.asyncio
async def test_rate_order_sealed(db):
    lst = await _listing(db)
    order = await ag.place_order(
        db, "T1", lst, buyer="b1", qty=1.0, buyer_wallet=None)
    order.status = "COMPLETED"
    await ag._seal_agora(db, order, "AGORA_ORDER_COMPLETED", status="COMPLETED")
    rating = await ag.rate_order(
        db, order, rater="b1", score=5, comment="great")
    rating_events = await _events(db, "AGORA_RATING", rating.rating_id)
    listing_events = await _events(db, "AGORA_LISTING", lst.listing_id)
    assert "AGORA_RATING_CREATED" in rating_events
    assert "AGORA_LISTING_RATED" in listing_events


@pytest.mark.asyncio
async def test_respond_to_rating_sealed(db):
    lst = await _listing(db)
    order = await ag.place_order(
        db, "T1", lst, buyer="b1", qty=1.0, buyer_wallet=None)
    order.status = "COMPLETED"
    await ag._seal_agora(db, order, "AGORA_ORDER_COMPLETED", status="COMPLETED")
    rating = await ag.rate_order(
        db, order, rater="b1", score=5, comment="great")
    await ag.respond_to_rating(db, rating, responder="s1", response="thanks")
    events = await _events(db, "AGORA_RATING", rating.rating_id)
    assert "AGORA_RATING_RESPONDED" in events
