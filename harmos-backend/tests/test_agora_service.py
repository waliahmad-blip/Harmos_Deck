# -*- coding: utf-8 -*-
"""agora_service — the agent marketplace.

Doctrine under test: the order state machine refuses every illegal move,
money is computed and rounded at one boundary, tenant scoping holds on
every read, and every cross-module hook (CUSTODIAN escrow, VERDICT
escalation, HERALD broadcast) degrades without corrupting the ledger.
"""
from __future__ import annotations

import asyncio
import json

import pytest
import pytest_asyncio
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.models.economy import (
    AgoraListing,
    AgoraOrder,
    AgoraOrderEvent,
    AgoraQuote,
    AgoraRating,
)
from harmos.services import agora_service as agora
from harmos.services import custodian_service, herald_service, verdict_service

T1 = "tenant-1"
T2 = "tenant-2"
SELLER = "agent-seller"
BUYER = "agent-buyer"

REAL_ANNOUNCE = agora._announce


# ══════════════════════════════════════════════════════════════════════════
# Fixtures
# ══════════════════════════════════════════════════════════════════════════

@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    """Schema once per module — create_all per test dominated runtime."""
    path = tmp_path_factory.mktemp("agora") / "agora.db"
    eng = create_async_engine(f"sqlite+aiosqlite:///{path}")

    async def _create():
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_create())
    yield eng
    asyncio.run(eng.dispose())


@pytest_asyncio.fixture()
async def db(engine):
    maker = async_sessionmaker(engine, class_=AsyncSession,
                               expire_on_commit=False)
    async with maker() as session:
        yield session
        await session.rollback()
        for table in reversed(Base.metadata.sorted_tables):
            await session.execute(delete(table))
        await session.commit()


@pytest.fixture(autouse=True)
def announce(monkeypatch):
    """HERALD fan-out is captured by default; TestAnnounce restores it."""
    calls = []

    async def fake(db, tenant_id, severity, title, body):
        calls.append({"tenant": tenant_id, "severity": severity,
                      "title": title, "body": body})

    monkeypatch.setattr(agora, "_announce", fake)
    return calls


async def _listing(db, *, tenant=T1, seller=SELLER, price=10.0,
                   status="ACTIVE", listing_id=None, **kw):
    l = AgoraListing(
        listing_id=listing_id or agora._id("LST"), tenant_id=tenant,
        seller=seller, title=kw.pop("title", "Route to Mars"),
        category=kw.pop("category", "ROUTE"),
        description=kw.pop("description", "we move things"),
        price=price, unit="per-call", status=status,
        featured=kw.pop("featured", False),
        tags_json=kw.pop("tags_json", "[]"), rating=kw.pop("rating", 0.0),
        ratings_count=kw.pop("ratings_count", 0),
        orders_completed=kw.pop("orders_completed", 0),
        views=kw.pop("views", 0),
        created_at=kw.pop("created_at", agora._now()),
        updated_at=kw.pop("updated_at", agora._now()), **kw,
    )
    db.add(l)
    await db.flush()
    return l


async def _order(db, listing, *, tenant=T1, buyer=BUYER, qty=1.0,
                 status="PLACED", order_id=None, hold_id=None, **kw):
    total = round(listing.price * qty, 6)
    o = AgoraOrder(
        order_id=order_id or agora._id("ORD"), tenant_id=tenant,
        listing_id=listing.listing_id, buyer=buyer, seller=listing.seller,
        qty=qty, unit_price=listing.price, total=total,
        fee=agora.fee_estimate(total), status=status, hold_id=hold_id,
        created_at=kw.pop("created_at", agora._now()),
        updated_at=kw.pop("updated_at", agora._now()), **kw,
    )
    db.add(o)
    await db.flush()
    return o


async def _quote(db, listing, *, tenant=T1, qty=1.0, used=False,
                 expires_in=120, total=None):
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    q = AgoraQuote(
        quote_id=agora._id("QTE"), tenant_id=tenant,
        listing_id=listing.listing_id, qty=qty, unit_price=listing.price,
        subtotal=round(listing.price * qty, 6), fee=0.01,
        total=total if total is not None else round(listing.price * qty, 6),
        issued_at=now.isoformat(),
        expires_at=(now + timedelta(seconds=expires_in)).isoformat(),
        used=used,
    )
    db.add(q)
    await db.flush()
    return q


async def _rating(db, order, *, score=5, rater=BUYER, response=None, tenant=T1):
    r = AgoraRating(
        rating_id=agora._id("RAT"), order_id=order.order_id,
        listing_id=order.listing_id, tenant_id=tenant, rater=rater,
        score=score, comment="fine", response=response,
        created_at=agora._now(),
    )
    db.add(r)
    await db.flush()
    return r


# ══════════════════════════════════════════════════════════════════════════
class TestIdsAndTokenize:
    def test_id_prefix_and_shape(self):
        ident = agora._id("LST")
        assert ident.startswith("LST-")
        assert len(ident) == 16
        # isupper() is False on an all-digit draw; pin the alphabet instead
        assert set(ident[4:]) <= set("0123456789ABCDEF")

    def test_id_unique(self):
        assert agora._id("X") != agora._id("X")

    def test_tokenize_lowercases_and_splits(self):
        assert agora._tokenize("Route To Mars!") == ["route", "mars"]

    def test_tokenize_drops_short_tokens(self):
        assert agora._tokenize("a ab abc") == ["abc"]

    def test_tokenize_empty(self):
        assert agora._tokenize("") == []

    def test_tokenize_punctuation_only(self):
        assert agora._tokenize("--- ...") == []

    def test_tokenize_keeps_digits(self):
        assert agora._tokenize("gpu 4090") == ["gpu", "4090"]


# ══════════════════════════════════════════════════════════════════════════
class TestFeeEstimate:
    def test_bps_rate(self):
        assert agora.fee_estimate(100.0) == 0.25

    def test_rate_scales(self):
        assert agora.fee_estimate(40.0) == 0.1

    def test_minimum_floor(self):
        assert agora.fee_estimate(1.0) == agora.FEE_MIN

    def test_zero_charges_minimum(self):
        assert agora.fee_estimate(0.0) == agora.FEE_MIN

    def test_negative_charges_minimum(self):
        assert agora.fee_estimate(-5.0) == agora.FEE_MIN

    def test_rounds_to_six(self):
        # 3.0864195 lands on a 6dp tie; float repr picks the direction.
        assert agora.fee_estimate(1234.5678) == 3.086419

    def test_six_decimal_precision(self):
        assert round(agora.fee_estimate(999.99), 6) == 2.499975


# ══════════════════════════════════════════════════════════════════════════
class TestSerializers:
    @pytest.mark.asyncio
    async def test_listing_dict_shape(self, db):
        l = await _listing(db, tags_json='["fast"]', rating=4.567)
        d = agora.listing_to_dict(l)
        assert d["tags"] == ["fast"]
        assert d["rating"] == 4.57
        assert "tenant_id" not in d

    @pytest.mark.asyncio
    async def test_listing_bad_tags_json_is_empty(self, db):
        l = await _listing(db, tags_json="{not json")
        assert agora.listing_to_dict(l)["tags"] == []

    @pytest.mark.asyncio
    async def test_listing_none_tags_json(self, db):
        l = await _listing(db, tags_json=None)
        assert agora.listing_to_dict(l)["tags"] == []

    @pytest.mark.asyncio
    async def test_order_dict_rounds_money(self, db):
        l = await _listing(db, price=3.3333333)
        o = await _order(db, l)
        d = agora.order_to_dict(o)
        assert d["total"] == round(3.3333333, 6)
        assert d["fee"] == round(o.fee, 6)
        assert "tenant_id" not in d

    @pytest.mark.asyncio
    async def test_rating_dict(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        r = await _rating(db, o, score=3)
        d = agora.rating_to_dict(r)
        assert d["score"] == 3 and d["response"] is None
        assert "tenant_id" not in d

    @pytest.mark.asyncio
    async def test_quote_dict_rounds(self, db):
        l = await _listing(db)
        q = await _quote(db, l, total=1.2345678)
        assert agora.quote_to_dict(q)["total"] == 1.234568

    @pytest.mark.asyncio
    async def test_event_dict(self, db):
        l = await _listing(db)
        o = await _order(db, l)
        evt = await agora._order_event(db, o, "PLACED", "hi", "actor")
        d = agora.event_to_dict(evt)
        assert d["kind"] == "PLACED" and d["detail"] == "hi"
        assert "tenant_id" not in d


# ══════════════════════════════════════════════════════════════════════════
class TestListingCrud:
    @pytest.mark.asyncio
    async def test_create(self, db):
        l = await agora.create_listing(
            db, T1, seller=SELLER, title="Rent GPU", category="compute",
            description="d", price=5.0, unit="per-hour", tags=["gpu"])
        assert l.status == "ACTIVE" and l.category == "COMPUTE"
        assert json.loads(l.tags_json) == ["gpu"]
        assert l.rating == 0.0 and l.ratings_count == 0

    @pytest.mark.asyncio
    async def test_create_zero_price(self, db):
        with pytest.raises(ValueError, match="positive"):
            await agora.create_listing(
                db, T1, seller=SELLER, title="x", category="ROUTE",
                description="", price=0.0, unit="flat")

    @pytest.mark.asyncio
    async def test_create_negative_price(self, db):
        with pytest.raises(ValueError, match="positive"):
            await agora.create_listing(
                db, T1, seller=SELLER, title="x", category="ROUTE",
                description="", price=-1.0, unit="flat")

    @pytest.mark.asyncio
    async def test_create_tags_default_empty(self, db):
        l = await agora.create_listing(
            db, T1, seller=SELLER, title="x", category="ROUTE",
            description="", price=1.0, unit="flat")
        assert l.tags_json == "[]"

    @pytest.mark.asyncio
    async def test_list_tenant_scoped(self, db):
        await _listing(db, tenant=T1)
        await _listing(db, tenant=T2)
        rows = await agora.list_listings(db, T1, None, None, 10)
        assert len(rows) == 1 and rows[0].tenant_id == T1

    @pytest.mark.asyncio
    async def test_list_category_filter_case_insensitive(self, db):
        await _listing(db, category="ROUTE")
        await _listing(db, category="DATA")
        rows = await agora.list_listings(db, T1, "route", None, 10)
        assert [r.category for r in rows] == ["ROUTE"]

    @pytest.mark.asyncio
    async def test_list_status_filter(self, db):
        await _listing(db, status="ACTIVE")
        await _listing(db, status="PAUSED")
        rows = await agora.list_listings(db, T1, None, "paused", 10)
        assert [r.status for r in rows] == ["PAUSED"]

    @pytest.mark.asyncio
    async def test_list_seller_filter(self, db):
        await _listing(db, seller="a")
        await _listing(db, seller="b")
        rows = await agora.list_listings(db, T1, None, None, 10, seller="b")
        assert [r.seller for r in rows] == ["b"]

    @pytest.mark.asyncio
    async def test_list_offset(self, db):
        for i in range(3):
            await _listing(db, title=f"t{i}")
        rows = await agora.list_listings(db, T1, None, None, 10, offset=1)
        assert len(rows) == 2

    @pytest.mark.asyncio
    async def test_get_tenant_scoped(self, db):
        l = await _listing(db, tenant=T2)
        assert await agora.get_listing(db, T1, l.listing_id) is None
        assert await agora.get_listing(db, T2, l.listing_id) is not None

    @pytest.mark.asyncio
    async def test_record_view_increments(self, db):
        l = await _listing(db, views=4)
        assert (await agora.record_listing_view(db, l)).views == 5

    @pytest.mark.asyncio
    async def test_update_fields(self, db):
        l = await _listing(db)
        out = await agora.update_listing(
            db, l, title="new", price=2.5, status="paused",
            description="d2", tags=["a"], featured=True)
        assert (out.title, out.price, out.status) == ("new", 2.5, "PAUSED")
        assert out.featured is True

    @pytest.mark.asyncio
    async def test_update_delisted_is_immutable(self, db):
        l = await _listing(db, status="DELISTED")
        with pytest.raises(ValueError, match="immutable"):
            await agora.update_listing(db, l, title="nope")

    @pytest.mark.asyncio
    async def test_update_bad_status(self, db):
        l = await _listing(db)
        with pytest.raises(ValueError, match="ACTIVE or PAUSED"):
            await agora.update_listing(db, l, status="DELISTED")

    @pytest.mark.asyncio
    async def test_update_nonpositive_price(self, db):
        l = await _listing(db)
        with pytest.raises(ValueError, match="positive"):
            await agora.update_listing(db, l, price=0)

    @pytest.mark.asyncio
    async def test_update_tags_capped(self, db):
        l = await _listing(db)
        out = await agora.update_listing(db, l, tags=[f"t{i}" for i in range(30)])
        assert len(json.loads(out.tags_json)) == 20

    @pytest.mark.asyncio
    async def test_duplicate_resets_counters(self, db):
        l = await _listing(db, rating=4.5, ratings_count=9,
                           orders_completed=3, featured=True)
        clone = await agora.duplicate_listing(db, l)
        assert clone.title.endswith("(copy)")
        assert clone.rating == 0.0 and clone.ratings_count == 0
        assert clone.orders_completed == 0 and clone.featured is False
        assert clone.status == "ACTIVE"
        assert clone.listing_id != l.listing_id

    @pytest.mark.asyncio
    async def test_delist(self, db):
        l = await _listing(db)
        assert (await agora.delist_listing(db, l)).status == "DELISTED"

    @pytest.mark.asyncio
    async def test_history_shape(self, db):
        l = await _listing(db, views=10, orders_completed=2)
        await _order(db, l, status="COMPLETED")
        out = await agora.listing_history(db, l)
        assert out["orders_total"] == 1
        assert out["conversion_pct"] == 20.0

    @pytest.mark.asyncio
    async def test_history_conversion_zero_without_views(self, db):
        l = await _listing(db, views=0, orders_completed=3)
        assert (await agora.listing_history(db, l))["conversion_pct"] == 0.0


# ══════════════════════════════════════════════════════════════════════════
class TestSearch:
    @pytest.mark.asyncio
    async def test_only_active(self, db):
        await _listing(db, title="mars route", status="PAUSED")
        rows = await agora.search_listings(db, T1, "mars")
        assert rows == []

    @pytest.mark.asyncio
    async def test_tenant_scoped(self, db):
        await _listing(db, title="mars route", tenant=T2)
        assert await agora.search_listings(db, T1, "mars") == []

    @pytest.mark.asyncio
    async def test_match_by_title(self, db):
        await _listing(db, title="mars route")
        rows = await agora.search_listings(db, T1, "mars")
        assert len(rows) == 1

    @pytest.mark.asyncio
    async def test_match_by_seller(self, db):
        await _listing(db, seller="orion-labs")
        rows = await agora.search_listings(db, T1, "orion")
        assert len(rows) == 1

    @pytest.mark.asyncio
    async def test_match_by_tag(self, db):
        await _listing(db, tags_json='["interplanetary"]')
        rows = await agora.search_listings(db, T1, "interplanetary")
        assert len(rows) == 1

    @pytest.mark.asyncio
    async def test_relevance_ordering(self, db):
        await _listing(db, title="mars", description="nothing")
        await _listing(db, title="mars mars", description="mars mars")
        rows = await agora.search_listings(db, T1, "mars")
        assert rows[0][1] >= rows[1][1]

    @pytest.mark.asyncio
    async def test_short_tokens_give_zero_relevance(self, db):
        await _listing(db, title="ab")
        rows = await agora.search_listings(db, T1, "ab")
        assert rows[0][1] == 0.0

    @pytest.mark.asyncio
    async def test_relevance_is_fraction_of_tokens(self, db):
        await _listing(db, title="mars route")
        rows = await agora.search_listings(db, T1, "mars")
        assert rows[0][1] == 1.0

    @pytest.mark.asyncio
    async def test_limit(self, db):
        for i in range(4):
            await _listing(db, title=f"mars {i}")
        assert len(await agora.search_listings(db, T1, "mars", limit=2)) == 2

    @pytest.mark.asyncio
    async def test_rating_breaks_relevance_tie(self, db):
        await _listing(db, title="mars", rating=1.0)
        await _listing(db, title="mars", rating=5.0)
        rows = await agora.search_listings(db, T1, "mars")
        assert rows[0][0].rating == 5.0

    @pytest.mark.asyncio
    async def test_featured_ordering(self, db):
        await _listing(db, featured=True, rating=1.0)
        await _listing(db, featured=True, rating=4.0)
        await _listing(db, featured=False, rating=5.0)
        rows = await agora.featured_listings(db, T1)
        assert len(rows) == 2 and rows[0].rating == 4.0


# ══════════════════════════════════════════════════════════════════════════
class TestQuote:
    @pytest.mark.asyncio
    async def test_quote_math_shape(self, db):
        l = await _listing(db, price=10.0)
        m = agora.quote_math(l, 3.0)
        assert m["subtotal"] == 30.0
        assert m["fee_estimate"] == agora.fee_estimate(30.0)
        assert m["total_estimate"] == round(30.0 + m["fee_estimate"], 6)
        assert m["valid_for_seconds"] == agora.QUOTE_TTL_SECONDS

    @pytest.mark.asyncio
    async def test_quote_math_unit_carried(self, db):
        l = await _listing(db)
        assert agora.quote_math(l, 1.0)["unit"] == "per-call"

    @pytest.mark.asyncio
    async def test_issue_requires_positive_qty(self, db):
        l = await _listing(db)
        with pytest.raises(ValueError, match="positive"):
            await agora.issue_quote(db, T1, l, 0)

    @pytest.mark.asyncio
    async def test_issue_persists(self, db):
        l = await _listing(db, price=2.0)
        q = await agora.issue_quote(db, T1, l, 2.0)
        assert q.used is False
        assert q.subtotal == 4.0 and q.total == round(4.0 + agora.fee_estimate(4.0), 6)
        assert q.expires_at > q.issued_at

    @pytest.mark.asyncio
    async def test_issue_expiry_is_ttl(self, db):
        from datetime import datetime
        l = await _listing(db)
        q = await agora.issue_quote(db, T1, l, 1.0)
        delta = (datetime.fromisoformat(q.expires_at)
                 - datetime.fromisoformat(q.issued_at)).total_seconds()
        assert delta == agora.QUOTE_TTL_SECONDS

    @pytest.mark.asyncio
    async def test_get_tenant_scoped(self, db):
        l = await _listing(db)
        q = await _quote(db, l, tenant=T2)
        assert await agora.get_quote(db, T1, q.quote_id) is None
        assert await agora.get_quote(db, T2, q.quote_id) is not None

    @pytest.mark.asyncio
    async def test_list_filtered_by_listing(self, db):
        l1 = await _listing(db)
        l2 = await _listing(db)
        await _quote(db, l1)
        await _quote(db, l2)
        rows = await agora.list_quotes(db, T1, l1.listing_id)
        assert [r.listing_id for r in rows] == [l1.listing_id]

    @pytest.mark.asyncio
    async def test_list_tenant_scoped(self, db):
        l = await _listing(db)
        await _quote(db, l, tenant=T2)
        assert await agora.list_quotes(db, T1) == []


# ══════════════════════════════════════════════════════════════════════════
class TestPlaceOrder:
    @pytest.mark.asyncio
    async def test_place(self, db):
        l = await _listing(db, price=4.0)
        o = await agora.place_order(db, T1, l, buyer=BUYER, qty=2.0,
                                    buyer_wallet=None)
        assert o.status == "PLACED"
        assert o.total == 8.0
        assert o.fee == agora.fee_estimate(8.0)
        assert o.seller == SELLER

    @pytest.mark.asyncio
    async def test_order_total_excludes_fee_while_quote_includes_it(self, db):
        # Divergence on record: quote.total_estimate bakes the fee in,
        # order.total does not — the order's total is the escrowed
        # subtotal and the fee rides the separate fee column.
        l = await _listing(db, price=10.0)
        m = agora.quote_math(l, 1.0)
        o = await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet=None)
        assert m["total_estimate"] == 10.025
        assert o.total == 10.0

    @pytest.mark.asyncio
    async def test_place_requires_active(self, db):
        l = await _listing(db, status="PAUSED")
        with pytest.raises(ValueError, match="PAUSED"):
            await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet=None)

    @pytest.mark.asyncio
    async def test_place_requires_positive_qty(self, db):
        l = await _listing(db)
        with pytest.raises(ValueError, match="positive"):
            await agora.place_order(db, T1, l, buyer=BUYER, qty=0,
                                    buyer_wallet=None)

    @pytest.mark.asyncio
    async def test_place_writes_event(self, db):
        l = await _listing(db)
        o = await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet=None)
        kinds = (await db.execute(
            select(AgoraOrderEvent.kind)
            .where(AgoraOrderEvent.order_id == o.order_id))).scalars().all()
        assert list(kinds) == ["PLACED"]

    @pytest.mark.asyncio
    async def test_place_announces(self, db, announce):
        l = await _listing(db)
        await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                buyer_wallet=None)
        assert announce[0]["severity"] == "INFO"
        assert "placed" in announce[0]["title"]

    @pytest.mark.asyncio
    async def test_quote_marked_used(self, db):
        l = await _listing(db)
        q = await _quote(db, l)
        await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                buyer_wallet=None, quote_id=q.quote_id)
        await db.refresh(q)
        assert q.used is True

    @pytest.mark.asyncio
    async def test_used_quote_rejected(self, db):
        l = await _listing(db)
        q = await _quote(db, l, used=True)
        with pytest.raises(ValueError, match="already used"):
            await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet=None, quote_id=q.quote_id)

    @pytest.mark.asyncio
    async def test_expired_quote_rejected(self, db):
        l = await _listing(db)
        q = await _quote(db, l, expires_in=-60)
        with pytest.raises(ValueError, match="expired"):
            await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet=None, quote_id=q.quote_id)

    @pytest.mark.asyncio
    async def test_quote_from_other_listing_rejected(self, db):
        mine = await _listing(db)
        other = await _listing(db)
        q = await _quote(db, other)
        with pytest.raises(ValueError, match="is for listing"):
            await agora.place_order(db, T1, mine, buyer=BUYER, qty=1.0,
                                    buyer_wallet=None, quote_id=q.quote_id)

    @pytest.mark.asyncio
    async def test_unknown_quote_id_rejected(self, db):
        l = await _listing(db)
        with pytest.raises(ValueError, match="not found"):
            await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet=None, quote_id="QTE-NOPE")

    @pytest.mark.asyncio
    async def test_rejected_quote_leaves_no_order(self, db):
        l = await _listing(db)
        q = await _quote(db, l, used=True)
        with pytest.raises(ValueError):
            await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet=None, quote_id=q.quote_id)
        assert (await db.execute(select(AgoraOrder))).scalars().all() == []

    @pytest.mark.asyncio
    async def test_quoted_price_beats_live_price(self, db):
        l = await _listing(db, price=99.0)
        q = await _quote(db, l, qty=1.0)
        l.price = 150.0
        await db.flush()
        o = await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet=None, quote_id=q.quote_id)
        assert o.unit_price == 99.0 and o.total == 99.0

    @pytest.mark.asyncio
    async def test_hold_reserves_subtotal_plus_fee(self, db, monkeypatch):
        l = await _listing(db, price=100.0)
        held = {}

        async def get_wallet(db_, tenant, wallet_id):
            return type("W", (), {"wallet_id": wallet_id})()

        async def place_hold(db_, wallet, *, amount, reason, reference):
            held["amount"] = amount
            return type("H", (), {"hold_id": "HLD-1"})()

        monkeypatch.setattr(custodian_service, "get_wallet", get_wallet)
        monkeypatch.setattr(custodian_service, "place_hold", place_hold)
        o = await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet="W1")
        assert o.total == 100.0
        assert o.fee == agora.fee_estimate(100.0)
        assert held["amount"] == round(100.0 + o.fee, 6)
        assert held["amount"] > o.total

    @pytest.mark.asyncio
    async def test_escrow_hold_placed(self, db, monkeypatch):
        l = await _listing(db, price=5.0)

        async def get_wallet(db_, tenant, wallet_id):
            return type("W", (), {"wallet_id": wallet_id})()

        async def place_hold(db_, wallet, *, amount, reason, reference):
            return type("H", (), {"hold_id": "HLD-1", "amount": amount})()

        monkeypatch.setattr(custodian_service, "get_wallet", get_wallet)
        monkeypatch.setattr(custodian_service, "place_hold", place_hold)
        o = await agora.place_order(db, T1, l, buyer=BUYER, qty=2.0,
                                    buyer_wallet="W1")
        assert o.hold_id == "HLD-1"
        kinds = (await db.execute(
            select(AgoraOrderEvent.kind)
            .where(AgoraOrderEvent.order_id == o.order_id))).scalars().all()
        assert list(kinds) == ["PLACED", "ESCROW"]

    @pytest.mark.asyncio
    async def test_missing_wallet_raises(self, db, monkeypatch):
        l = await _listing(db)

        async def get_wallet(db_, tenant, wallet_id):
            return None

        monkeypatch.setattr(custodian_service, "get_wallet", get_wallet)
        with pytest.raises(ValueError, match="escrow hold failed"):
            await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet="W1")

    @pytest.mark.asyncio
    async def test_hold_failure_raises(self, db, monkeypatch):
        l = await _listing(db)

        async def get_wallet(db_, tenant, wallet_id):
            return type("W", (), {"wallet_id": wallet_id})()

        async def place_hold(db_, wallet, **kw):
            raise RuntimeError("no funds")

        monkeypatch.setattr(custodian_service, "get_wallet", get_wallet)
        monkeypatch.setattr(custodian_service, "place_hold", place_hold)
        with pytest.raises(ValueError, match="no funds"):
            await agora.place_order(db, T1, l, buyer=BUYER, qty=1.0,
                                    buyer_wallet="W1")


# ══════════════════════════════════════════════════════════════════════════
class TestTransitions:
    @pytest.mark.asyncio
    async def test_legal_transition(self, db):
        l = await _listing(db)
        o = await _order(db, l)
        agora._transition(o, ("PLACED",), "ACCEPTED")
        assert o.status == "ACCEPTED"

    @pytest.mark.asyncio
    async def test_illegal_transition_raises(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        with pytest.raises(ValueError, match="cannot move to ACCEPTED"):
            agora._transition(o, ("PLACED",), "ACCEPTED")

    @pytest.mark.asyncio
    async def test_accept_from_placed(self, db, announce):
        l = await _listing(db)
        o = await _order(db, l)
        assert (await agora.accept_order(db, o)).status == "ACCEPTED"
        assert announce[0]["severity"] == "INFO"

    @pytest.mark.asyncio
    async def test_accept_from_accepted_raises(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="ACCEPTED")
        with pytest.raises(ValueError):
            await agora.accept_order(db, o)

    @pytest.mark.asyncio
    async def test_complete_from_placed_allowed(self, db):
        l = await _listing(db)
        o = await _order(db, l)
        assert (await agora.complete_order(db, o)).status == "COMPLETED"

    @pytest.mark.asyncio
    async def test_complete_from_completed_raises(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        with pytest.raises(ValueError):
            await agora.complete_order(db, o)

    @pytest.mark.asyncio
    async def test_cancel_from_placed(self, db):
        l = await _listing(db)
        o = await _order(db, l)
        assert (await agora.cancel_order(db, o)).status == "CANCELLED"

    @pytest.mark.asyncio
    async def test_cancel_from_disputed_raises(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="DISPUTED")
        with pytest.raises(ValueError):
            await agora.cancel_order(db, o)

    @pytest.mark.asyncio
    async def test_escalate_from_completed_raises(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        with pytest.raises(ValueError):
            await agora.escalate_dispute(db, o, claim="x", opened_by="BUYER")

    @pytest.mark.asyncio
    async def test_complete_increments_listing_counter(self, db):
        l = await _listing(db)
        o = await _order(db, l)
        await agora.complete_order(db, o)
        await db.refresh(l)
        assert l.orders_completed == 1

    @pytest.mark.asyncio
    async def test_complete_without_hold_notes_no_escrow(self, db):
        l = await _listing(db)
        o = await _order(db, l)
        await agora.complete_order(db, o)
        detail = (await db.execute(
            select(AgoraOrderEvent.detail)
            .where(AgoraOrderEvent.kind == "COMPLETED"))).scalar_one()
        assert "no escrow" in detail

    @pytest.mark.asyncio
    async def test_complete_with_inactive_hold_skips_settlement(self, db, monkeypatch):
        l = await _listing(db)
        o = await _order(db, l, hold_id="HLD-1")

        async def get_hold(db_, tenant, hold_id):
            return type("H", (), {"status": "RELEASED", "hold_id": hold_id})()

        monkeypatch.setattr(custodian_service, "get_hold", get_hold)
        await agora.complete_order(db, o)
        detail = (await db.execute(
            select(AgoraOrderEvent.detail)
            .where(AgoraOrderEvent.kind == "COMPLETED"))).scalar_one()
        assert "no escrow" in detail

    @pytest.mark.asyncio
    async def test_complete_settles_to_seller_wallet(self, db, monkeypatch):
        l = await _listing(db, price=5.0)
        o = await _order(db, l, hold_id="HLD-1")
        calls = {}

        async def get_hold(db_, tenant, hold_id):
            return type("H", (), {"status": "ACTIVE", "hold_id": hold_id,
                                  "wallet_id": "W-BUYER"})()

        async def list_wallets(db_, tenant, owner, limit):
            return [type("W", (), {"wallet_id": "W-SELLER", "owner": SELLER})()]

        async def create_settlement(db_, tenant, **kw):
            calls.update(kw)
            return type("B", (), {"batch_id": "BAT-1"})()

        async def execute_settlement(db_, batch):
            calls["executed"] = batch.batch_id

        monkeypatch.setattr(custodian_service, "get_hold", get_hold)
        monkeypatch.setattr(custodian_service, "list_wallets", list_wallets)
        monkeypatch.setattr(custodian_service, "create_settlement", create_settlement)
        monkeypatch.setattr(custodian_service, "execute_settlement", execute_settlement)
        await agora.complete_order(db, o)
        assert calls["to_wallet"] == "W-SELLER"
        assert calls["amount"] == o.total
        assert calls["executed"] == "BAT-1"

    @pytest.mark.asyncio
    async def test_complete_without_seller_wallet_releases(self, db, monkeypatch):
        l = await _listing(db)
        o = await _order(db, l, hold_id="HLD-1")
        released = {}

        async def get_hold(db_, tenant, hold_id):
            return type("H", (), {"status": "ACTIVE", "hold_id": hold_id,
                                  "wallet_id": "W"})()

        async def list_wallets(db_, tenant, owner, limit):
            return []

        async def release_hold(db_, hold):
            released["id"] = hold.hold_id

        monkeypatch.setattr(custodian_service, "get_hold", get_hold)
        monkeypatch.setattr(custodian_service, "list_wallets", list_wallets)
        monkeypatch.setattr(custodian_service, "release_hold", release_hold)
        await agora.complete_order(db, o)
        assert released["id"] == "HLD-1"

    @pytest.mark.asyncio
    async def test_settlement_error_still_completes(self, db, monkeypatch):
        l = await _listing(db)
        o = await _order(db, l, hold_id="HLD-1")

        async def get_hold(db_, tenant, hold_id):
            raise RuntimeError("custodian down")

        monkeypatch.setattr(custodian_service, "get_hold", get_hold)
        assert (await agora.complete_order(db, o)).status == "COMPLETED"
        detail = (await db.execute(
            select(AgoraOrderEvent.detail)
            .where(AgoraOrderEvent.kind == "COMPLETED"))).scalar_one()
        assert "settlement error" in detail

    @pytest.mark.asyncio
    async def test_cancel_releases_active_hold(self, db, monkeypatch):
        l = await _listing(db)
        o = await _order(db, l, hold_id="HLD-1")
        released = {}

        async def get_hold(db_, tenant, hold_id):
            return type("H", (), {"status": "ACTIVE", "hold_id": hold_id})()

        async def release_hold(db_, hold):
            released["id"] = hold.hold_id

        monkeypatch.setattr(custodian_service, "get_hold", get_hold)
        monkeypatch.setattr(custodian_service, "release_hold", release_hold)
        await agora.cancel_order(db, o)
        assert released["id"] == "HLD-1"

    @pytest.mark.asyncio
    async def test_cancel_release_error_swallowed(self, db, monkeypatch):
        l = await _listing(db)
        o = await _order(db, l, hold_id="HLD-1")

        async def get_hold(db_, tenant, hold_id):
            raise RuntimeError("down")

        monkeypatch.setattr(custodian_service, "get_hold", get_hold)
        assert (await agora.cancel_order(db, o)).status == "CANCELLED"


# ══════════════════════════════════════════════════════════════════════════
class TestEscalate:
    async def _patch_verdict(self, monkeypatch, *, exc=None):
        captured = {}

        async def open_dispute(db_, tenant, **kw):
            captured.update(kw)
            if exc:
                raise exc
            return type("D", (), {"dispute_id": "DSP-1"})()

        monkeypatch.setattr(verdict_service, "open_dispute", open_dispute)
        return captured

    @pytest.mark.asyncio
    async def test_buyer_opener_roles(self, db, monkeypatch):
        cap = await self._patch_verdict(monkeypatch)
        l = await _listing(db)
        o = await _order(db, l)
        await agora.escalate_dispute(db, o, claim="broken", opened_by="BUYER")
        assert cap["claimant"] == BUYER and cap["respondent"] == SELLER

    @pytest.mark.asyncio
    async def test_seller_opener_roles_reversed(self, db, monkeypatch):
        cap = await self._patch_verdict(monkeypatch)
        l = await _listing(db)
        o = await _order(db, l)
        await agora.escalate_dispute(db, o, claim="nonpayment", opened_by="SELLER")
        assert cap["claimant"] == SELLER and cap["respondent"] == BUYER

    @pytest.mark.asyncio
    async def test_unknown_opener_defaults_to_seller(self, db, monkeypatch):
        cap = await self._patch_verdict(monkeypatch)
        l = await _listing(db)
        o = await _order(db, l)
        await agora.escalate_dispute(db, o, claim="x", opened_by="OPERATOR")
        assert cap["claimant"] == SELLER

    @pytest.mark.asyncio
    async def test_priority_high_above_threshold(self, db, monkeypatch):
        cap = await self._patch_verdict(monkeypatch)
        l = await _listing(db, price=150.0)
        o = await _order(db, l)
        await agora.escalate_dispute(db, o, claim="x", opened_by="BUYER")
        assert cap["priority"] == "HIGH"

    @pytest.mark.asyncio
    async def test_priority_normal_below_threshold(self, db, monkeypatch):
        cap = await self._patch_verdict(monkeypatch)
        l = await _listing(db, price=10.0)
        o = await _order(db, l)
        await agora.escalate_dispute(db, o, claim="x", opened_by="BUYER")
        assert cap["priority"] == "NORMAL"

    @pytest.mark.asyncio
    async def test_category_service_and_order_link(self, db, monkeypatch):
        cap = await self._patch_verdict(monkeypatch)
        l = await _listing(db)
        o = await _order(db, l)
        await agora.escalate_dispute(db, o, claim="x", opened_by="BUYER")
        assert cap["category"] == "SERVICE"
        assert cap["order_id"] == o.order_id

    @pytest.mark.asyncio
    async def test_dispute_id_attached(self, db, monkeypatch):
        await self._patch_verdict(monkeypatch)
        l = await _listing(db)
        o = await _order(db, l)
        out = await agora.escalate_dispute(db, o, claim="x", opened_by="BUYER")
        assert out.status == "DISPUTED" and out.dispute_id == "DSP-1"

    @pytest.mark.asyncio
    async def test_verdict_failure_swallowed(self, db, monkeypatch):
        await self._patch_verdict(monkeypatch, exc=RuntimeError("verdict down"))
        l = await _listing(db)
        o = await _order(db, l)
        out = await agora.escalate_dispute(db, o, claim="x", opened_by="BUYER")
        assert out.status == "DISPUTED" and out.dispute_id is None

    @pytest.mark.asyncio
    async def test_escalation_announces_warn(self, db, monkeypatch, announce):
        await self._patch_verdict(monkeypatch)
        l = await _listing(db)
        o = await _order(db, l)
        await agora.escalate_dispute(db, o, claim="x", opened_by="BUYER")
        assert announce[0]["severity"] == "WARN"

    @pytest.mark.asyncio
    async def test_disputed_orders_verdict_link(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="DISPUTED", dispute_id="DSP-9")
        out = await agora.disputed_orders(db, T1)
        assert out[0]["verdict_link"] == "/v1/verdict/disputes/DSP-9"

    @pytest.mark.asyncio
    async def test_disputed_orders_without_link(self, db):
        l = await _listing(db)
        await _order(db, l, status="DISPUTED")
        assert (await agora.disputed_orders(db, T1))[0]["verdict_link"] is None


# ══════════════════════════════════════════════════════════════════════════
class TestRatings:
    @pytest.mark.asyncio
    async def test_requires_completed(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="ACCEPTED")
        with pytest.raises(ValueError, match="completed"):
            await agora.rate_order(db, o, rater=BUYER, score=5, comment="")

    @pytest.mark.asyncio
    async def test_score_zero_rejected(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        with pytest.raises(ValueError, match="1..5"):
            await agora.rate_order(db, o, rater=BUYER, score=0, comment="")

    @pytest.mark.asyncio
    async def test_score_six_rejected(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        with pytest.raises(ValueError, match="1..5"):
            await agora.rate_order(db, o, rater=BUYER, score=6, comment="")

    @pytest.mark.asyncio
    async def test_duplicate_rejected(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        await agora.rate_order(db, o, rater=BUYER, score=5, comment="")
        with pytest.raises(ValueError, match="already rated"):
            await agora.rate_order(db, o, rater=BUYER, score=4, comment="")

    @pytest.mark.asyncio
    async def test_rating_written_and_evented(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        r = await agora.rate_order(db, o, rater=BUYER, score=4, comment="ok")
        assert r.score == 4 and r.tenant_id == T1
        kinds = (await db.execute(
            select(AgoraOrderEvent.kind)
            .where(AgoraOrderEvent.order_id == o.order_id))).scalars().all()
        assert "RATED" in list(kinds)

    @pytest.mark.asyncio
    async def test_running_average_first(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        await agora.rate_order(db, o, rater=BUYER, score=3, comment="")
        await db.refresh(l)
        assert (l.rating, l.ratings_count) == (3.0, 1)

    @pytest.mark.asyncio
    async def test_running_average_folds_prior(self, db):
        l = await _listing(db, rating=4.0, ratings_count=1)
        o = await _order(db, l, status="COMPLETED")
        await agora.rate_order(db, o, rater=BUYER, score=2, comment="")
        await db.refresh(l)
        assert (l.rating, l.ratings_count) == (3.0, 2)

    @pytest.mark.asyncio
    async def test_get_tenant_scoped(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        r = await _rating(db, o, tenant=T2)
        assert await agora.get_rating(db, T1, r.rating_id) is None
        assert await agora.get_rating(db, T2, r.rating_id) is not None

    @pytest.mark.asyncio
    async def test_respond(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        r = await _rating(db, o)
        out = await agora.respond_to_rating(
            db, r, responder=SELLER, response="thanks")
        assert out.response == "thanks" and out.responded_at is not None

    @pytest.mark.asyncio
    async def test_respond_truncates(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        r = await _rating(db, o)
        out = await agora.respond_to_rating(
            db, r, responder=SELLER, response="x" * 3000)
        assert len(out.response) == 2000

    @pytest.mark.asyncio
    async def test_respond_twice_rejected(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        r = await _rating(db, o, response="first")
        with pytest.raises(ValueError, match="already has a response"):
            await agora.respond_to_rating(db, r, responder=SELLER, response="x")

    @pytest.mark.asyncio
    async def test_list_ratings_tenant_scoped(self, db):
        l = await _listing(db, tenant=T1)
        o = await _order(db, l, status="COMPLETED")
        await _rating(db, o, tenant=T1)
        assert len(await agora.list_ratings(db, T1, l.listing_id, 10)) == 1
        assert await agora.list_ratings(db, T2, l.listing_id, 10) == []

    @pytest.mark.asyncio
    async def test_distribution(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        await _rating(db, o, score=5, response="ty")
        o2 = await _order(db, l, status="COMPLETED")
        await _rating(db, o2, score=3)
        out = await agora.rating_distribution(db, T1, l.listing_id)
        assert out["distribution"] == {"1": 0, "2": 0, "3": 1, "4": 0, "5": 1}
        assert out["avg_score"] == 4.0
        assert out["response_rate_pct"] == 50.0

    @pytest.mark.asyncio
    async def test_distribution_empty(self, db):
        l = await _listing(db)
        out = await agora.rating_distribution(db, T1, l.listing_id)
        assert out["total"] == 0 and out["avg_score"] == 0.0
        assert out["response_rate_pct"] == 0.0

    @pytest.mark.asyncio
    async def test_rating_for_order_scoped(self, db):
        l = await _listing(db)
        o = await _order(db, l, status="COMPLETED")
        await _rating(db, o)
        assert await agora.rating_for_order(db, T1, o.order_id) is not None
        assert await agora.rating_for_order(db, T2, o.order_id) is None


# ══════════════════════════════════════════════════════════════════════════
class TestAnalytics:
    @pytest.mark.asyncio
    async def test_stats(self, db):
        l = await _listing(db, price=10.0)
        await _order(db, l, status="COMPLETED", qty=2.0)
        await _order(db, l, status="PLACED")
        out = await agora.stats(db, T1)
        assert out["orders_placed"] == 2
        assert out["orders_completed"] == 1
        assert out["orders_in_flight"] == 1
        assert out["gmv"] == 20.0
        assert out["agents_selling"] == 1

    @pytest.mark.asyncio
    async def test_stats_avg_rating_ignores_unrated(self, db):
        await _listing(db, rating=5.0, ratings_count=2)
        await _listing(db, rating=0.0, ratings_count=0)
        assert (await agora.stats(db, T1))["avg_rating"] == 5.0

    @pytest.mark.asyncio
    async def test_stats_featured_counts_active_only(self, db):
        await _listing(db, featured=True)
        await _listing(db, featured=True, status="PAUSED")
        assert (await agora.stats(db, T1))["listings_featured"] == 1

    @pytest.mark.asyncio
    async def test_export_orders(self, db):
        l = await _listing(db, price=10.0)
        await _order(db, l, status="COMPLETED")
        await _order(db, l, status="PLACED")
        out = await agora.export_orders(db, T1)
        assert out["count"] == 2
        assert out["gmv_completed"] == 10.0
        assert out["fee_schedule"] == {"bps": agora.FEE_BPS, "min": agora.FEE_MIN}

    @pytest.mark.asyncio
    async def test_gmv_timeseries_buckets(self, db):
        l = await _listing(db, price=10.0)
        o = await _order(db, l, status="COMPLETED")
        o.updated_at = "2026-01-02T00:00:00+00:00"
        await db.flush()
        out = await agora.gmv_timeseries(db, T1)
        assert out["days"] == ["2026-01-02"]
        assert out["gmv"] == [10.0] and out["orders_completed"] == [1]

    @pytest.mark.asyncio
    async def test_gmv_timeseries_clamps_days(self, db):
        out = await agora.gmv_timeseries(db, T1, days=0)
        assert out["days"] == []

    @pytest.mark.asyncio
    async def test_gmv_timeseries_tail(self, db):
        l = await _listing(db, price=1.0)
        for day in ("2026-01-01", "2026-01-02", "2026-01-03"):
            o = await _order(db, l, status="COMPLETED")
            o.updated_at = f"{day}T00:00:00+00:00"
        await db.flush()
        out = await agora.gmv_timeseries(db, T1, days=2)
        assert out["days"] == ["2026-01-02", "2026-01-03"]

    @pytest.mark.asyncio
    async def test_fee_stats(self, db):
        l = await _listing(db, price=100.0)
        await _order(db, l, status="COMPLETED")
        out = await agora.fee_stats(db, T1)
        assert out["fees_total"] == 0.25
        assert out["avg_fee_per_order"] == 0.25
        assert out["schedule"]["bps"] == agora.FEE_BPS

    @pytest.mark.asyncio
    async def test_fee_stats_empty(self, db):
        assert (await agora.fee_stats(db, T1))["avg_fee_per_order"] == 0.0

    @pytest.mark.asyncio
    async def test_order_book_lanes_and_spread(self, db):
        l = await _listing(db, price=10.0)
        await _order(db, l, qty=1.0)   # total 10
        l2 = await _listing(db, price=20.0)
        await _order(db, l2, qty=1.0)  # total 20
        out = await agora.order_book_snapshot(db, T1)
        assert out["orders_in_flight"] == 2
        assert out["median_order_value"] == 15.0
        assert out["median_ask"] == 15.0
        assert out["spread"] == 0.0

    @pytest.mark.asyncio
    async def test_order_book_median_odd(self, db):
        l = await _listing(db, price=10.0)
        for q in (1.0, 3.0, 5.0):
            await _order(db, l, qty=q)
        out = await agora.order_book_snapshot(db, T1)
        assert out["median_order_value"] == 30.0

    @pytest.mark.asyncio
    async def test_order_book_empty(self, db):
        out = await agora.order_book_snapshot(db, T1)
        assert out["median_ask"] == 0.0 and out["spread"] == 0.0

    @pytest.mark.asyncio
    async def test_order_book_excludes_non_active(self, db):
        await _listing(db, status="PAUSED")
        assert (await agora.order_book_snapshot(db, T1))["listings_active"] == 0

    @pytest.mark.asyncio
    async def test_recent_activity(self, db):
        l = await _listing(db)
        o = await _order(db, l)
        await agora._order_event(db, o, "PLACED")
        await agora._order_event(db, o, "PLACED")
        out = await agora.recent_activity(db, T1)
        assert out["count"] == 2
        assert out["kind_mix"] == {"PLACED": 2}
        assert out["feed"][0]["buyer"] == BUYER

    @pytest.mark.asyncio
    async def test_recent_activity_clamps_limit(self, db):
        l = await _listing(db)
        o = await _order(db, l)
        for _ in range(3):
            await agora._order_event(db, o, "PLACED")
        assert (await agora.recent_activity(db, T1, limit=1))["count"] == 1

    @pytest.mark.asyncio
    async def test_recent_activity_tenant_scoped(self, db):
        l = await _listing(db, tenant=T2)
        o = await _order(db, l, tenant=T2)
        await agora._order_event(db, o, "PLACED")
        assert (await agora.recent_activity(db, T1))["count"] == 0

    @pytest.mark.asyncio
    async def test_buyer_profile_spend_includes_fee(self, db):
        l = await _listing(db, price=100.0)
        await _order(db, l, status="COMPLETED")
        out = await agora.buyer_profile(db, T1, BUYER)
        assert out["total_spent"] == 100.25
        assert out["dispute_rate_pct"] == 0.0

    @pytest.mark.asyncio
    async def test_buyer_profile_dispute_rate(self, db):
        l = await _listing(db)
        await _order(db, l, status="COMPLETED")
        await _order(db, l, status="DISPUTED")
        out = await agora.buyer_profile(db, T1, BUYER)
        assert out["dispute_rate_pct"] == 50.0

    @pytest.mark.asyncio
    async def test_buyer_profile_empty(self, db):
        out = await agora.buyer_profile(db, T1, "nobody")
        assert out["first_order_at"] is None and out["total_spent"] == 0.0

    @pytest.mark.asyncio
    async def test_conversion_funnel(self, db):
        l = await _listing(db, views=10)
        await _quote(db, l)
        await _order(db, l)
        out = await agora.conversion_funnel(db, T1)
        assert out["views"] == 10
        assert out["view_to_order_pct"] == 10.0
        assert out["quote_to_order_pct"] == 100.0

    @pytest.mark.asyncio
    async def test_conversion_funnel_zero_division(self, db):
        out = await agora.conversion_funnel(db, T1)
        assert out["view_to_order_pct"] == 0.0
        assert out["completion_to_rating_pct"] == 0.0

    @pytest.mark.asyncio
    async def test_quote_stats(self, db):
        l = await _listing(db)
        await _quote(db, l, used=True)
        await _quote(db, l, expires_in=-30)
        out = await agora.quote_stats(db, T1)
        assert out["quotes_issued"] == 2
        assert out["quotes_used"] == 1
        assert out["quotes_expired_unused"] == 1
        assert out["use_rate_pct"] == 50.0

    @pytest.mark.asyncio
    async def test_quote_stats_empty(self, db):
        assert (await agora.quote_stats(db, T1))["avg_quoted_total"] == 0.0

    @pytest.mark.asyncio
    async def test_agent_profile(self, db):
        l = await _listing(db, price=10.0, created_at="2026-01-01T00:00:00+00:00")
        o = await _order(db, l, status="COMPLETED")
        await _rating(db, o, score=4)
        out = await agora.agent_profile(db, T1, SELLER)
        assert out["orders_completed"] == 1
        assert out["gmv_earned"] == 10.0
        assert out["avg_rating"] == 4.0
        assert out["member_since"] == "2026-01-01T00:00:00+00:00"

    @pytest.mark.asyncio
    async def test_agent_profile_empty(self, db):
        out = await agora.agent_profile(db, T1, "ghost")
        assert out["member_since"] is None and out["completion_rate_pct"] == 0.0

    @pytest.mark.asyncio
    async def test_leaderboard_ranks_by_gmv(self, db):
        la = await _listing(db, seller="a", price=10.0)
        lb = await _listing(db, seller="b", price=50.0)
        await _order(db, la, status="COMPLETED")
        await _order(db, lb, status="COMPLETED")
        out = await agora.leaderboard(db, T1)
        assert [r["seller"] for r in out["leaderboard"]] == ["b", "a"]
        assert out["leaderboard"][0]["rank"] == 1

    @pytest.mark.asyncio
    async def test_buyer_leaderboard(self, db):
        l = await _listing(db, price=10.0)
        await _order(db, l, status="COMPLETED")
        await _order(db, l, buyer="other", status="COMPLETED", qty=5.0)
        out = await agora.buyer_leaderboard(db, T1)
        assert out["buyers"][0]["buyer"] == "other"
        assert out["buyers"][0]["rank"] == 1
        assert out["total_buyers"] == 2

    @pytest.mark.asyncio
    async def test_category_stats_unknown_bucket(self, db):
        await _listing(db, category="WEIRD")
        out = await agora.category_stats(db, T1)
        names = {c["category"] for c in out["categories"]}
        assert "WEIRD" in names
        for cat in agora.LISTING_CATEGORIES:
            assert cat in names

    @pytest.mark.asyncio
    async def test_category_stats_gmv_completed_only(self, db):
        l = await _listing(db, category="DATA", price=10.0)
        await _order(db, l, status="COMPLETED")
        await _order(db, l, status="PLACED")
        out = await agora.category_stats(db, T1)
        slot = next(c for c in out["categories"] if c["category"] == "DATA")
        assert slot["gmv"] == 10.0 and slot["orders"] == 2

    @pytest.mark.asyncio
    async def test_market_overview(self, db):
        l = await _listing(db, price=10.0)
        await _order(db, l, status="COMPLETED")
        out = await agora.market_overview(db, T1)
        assert set(out) == {"headline", "spread", "median_order_value",
                            "median_ask", "top_categories", "pulse",
                            "generated_at"}
        assert out["headline"]["orders_completed"] == 1

    @pytest.mark.asyncio
    async def test_order_summary(self, db):
        l = await _listing(db)
        o = await _order(db, l)
        out = await agora.order_summary(db, T1, o)
        assert out["order"]["order_id"] == o.order_id
        assert out["listing"]["listing_id"] == l.listing_id
        assert out["escrow"] == {"hold_id": None, "state": None}
        assert out["verdict_link"] is None

    @pytest.mark.asyncio
    async def test_order_summary_escrow_lookup_failure(self, db, monkeypatch):
        l = await _listing(db)
        o = await _order(db, l, hold_id="HLD-1")

        async def get_hold(db_, tenant, hold_id):
            raise RuntimeError("down")

        monkeypatch.setattr(custodian_service, "get_hold", get_hold)
        out = await agora.order_summary(db, T1, o)
        assert out["escrow"]["state"] == "UNKNOWN"

    @pytest.mark.asyncio
    async def test_expiring_quotes_window(self, db):
        l = await _listing(db)
        await _quote(db, l, expires_in=30)
        await _quote(db, l, expires_in=600)
        await _quote(db, l, expires_in=30, used=True)
        out = await agora.expiring_quotes(db, T1, within_seconds=60)
        assert out["count"] == 1
        assert out["within_seconds"] == 60

    @pytest.mark.asyncio
    async def test_expiring_quotes_clamps(self, db):
        out = await agora.expiring_quotes(db, T1, within_seconds=9999)
        assert out["within_seconds"] == agora.QUOTE_TTL_SECONDS


# ══════════════════════════════════════════════════════════════════════════
class TestAnnounce:
    @pytest.fixture(autouse=True)
    def _real(self, monkeypatch):
        monkeypatch.setattr(agora, "_announce", REAL_ANNOUNCE)

    @pytest.mark.asyncio
    async def test_publishes_on_agora_channel(self, db, monkeypatch):
        captured = {}

        async def publish(db_, tenant, **kw):
            captured.update(kw)

        monkeypatch.setattr(herald_service, "publish_broadcast", publish)
        await agora._announce(db, T1, "INFO", "title", "body")
        assert captured["channel"] == "AGORA"
        assert captured["publisher"] == "agora-engine"
        assert captured["severity"] == "INFO"

    @pytest.mark.asyncio
    async def test_failure_swallowed(self, db, monkeypatch):
        async def publish(db_, tenant, **kw):
            raise RuntimeError("herald down")

        monkeypatch.setattr(herald_service, "publish_broadcast", publish)
        assert await agora._announce(db, T1, "INFO", "t", "b") is None
