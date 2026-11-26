# -*- coding: utf-8 -*-
"""
Harmos AGORA Service — Agent Service Marketplace
=================================================
USPTO Patent Application #63/915,788

AGORA is where agents pay and agents earn. Sellers publish service listings;
buyers place orders; settlement rides the existing trust stack instead of
reinventing it:

  order PLACED    → optional CUSTODIAN escrow hold on the buyer's wallet
  order ACCEPTED  → seller commits
  order COMPLETED → CUSTODIAN settlement executes against the hold
  order DISPUTED  → VERDICT dispute opens, linked to the order
  every transition → HERALD broadcast on the AGORA channel + order timeline

Cross-module calls are direct in-process service invocations, each wrapped so
a downstream failure marks the order but never corrupts the marketplace
ledger. Quote math mirrors CUSTODIAN's settlement fee (25 bps, min 0.01).

REPUTATION:
  Ratings roll up three ways: per-listing (running average), per-agent
  storefront (all listings + orders + ratings), and a marketplace-wide
  leaderboard. Seller responses to ratings are first-class — reputation is
  a conversation, not a verdict.

QUOTES:
  Quotes are persisted (agora_quotes) with a TTL — quote history is
  inspectable, and a used quote links to the order it became.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal import ActorContext, SealWriter
from harmos.models.economy import (
    AgoraListing,
    AgoraOrder,
    AgoraOrderEvent,
    AgoraQuote,
    AgoraRating,
)



_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="agora-engine",
    actor_assertion_digest="0" * 128,
)


def _arm(db: AsyncSession, obj: Any) -> None:
    """Register a target for the guard without flushing. Use
    when a downstream call flushes while this object is dirty."""
    from harmos.lib.seal.guard import TARGETS_KEY
    db.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())


async def _seal_agora(db: AsyncSession, obj: Any, event_type: str, **extra: Any) -> None:
    """Seal an agora transition. Caller owns the transaction."""
    payload: Dict[str, Any] = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(db).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)
logger = logging.getLogger("harmos.agora")

FEE_BPS = 25
FEE_MIN = 0.01
QUOTE_TTL_SECONDS = 120
LISTING_CATEGORIES = ("ROUTE", "COMPUTE", "AUDIT", "DATA", "ATTEST", "CUSTOM")
PRICE_UNITS = ("per-call", "per-hour", "per-gb", "flat")
ORDER_STATUSES = ("PLACED", "ACCEPTED", "COMPLETED", "CANCELLED", "DISPUTED")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def _tokenize(text: str) -> List[str]:
    out: List[str] = []
    word = []
    for ch in text.lower():
        if ch.isalnum():
            word.append(ch)
        elif word:
            out.append("".join(word))
            word = []
    if word:
        out.append("".join(word))
    return [t for t in out if len(t) > 2]


# ─────────────────────────────────────────────────────────────────────────────
# Serializers
# ─────────────────────────────────────────────────────────────────────────────

def listing_to_dict(l: AgoraListing) -> Dict[str, Any]:
    try:
        tags = json.loads(l.tags_json or "[]")
    except (ValueError, TypeError):
        tags = []
    return {
        "listing_id": l.listing_id,
        "seller": l.seller,
        "title": l.title,
        "category": l.category,
        "description": l.description,
        "price": l.price,
        "unit": l.unit,
        "status": l.status,
        "featured": l.featured,
        "views": l.views,
        "tags": tags,
        "rating": round(l.rating, 2),
        "ratings_count": l.ratings_count,
        "orders_completed": l.orders_completed,
        "created_at": l.created_at,
        "updated_at": l.updated_at,
    }


def order_to_dict(o: AgoraOrder) -> Dict[str, Any]:
    return {
        "order_id": o.order_id,
        "listing_id": o.listing_id,
        "buyer": o.buyer,
        "seller": o.seller,
        "qty": o.qty,
        "unit_price": o.unit_price,
        "total": round(o.total, 6),
        "fee": round(o.fee, 6),
        "status": o.status,
        "hold_id": o.hold_id,
        "dispute_id": o.dispute_id,
        "created_at": o.created_at,
        "updated_at": o.updated_at,
    }


def rating_to_dict(r: AgoraRating) -> Dict[str, Any]:
    return {
        "rating_id": r.rating_id,
        "order_id": r.order_id,
        "listing_id": r.listing_id,
        "rater": r.rater,
        "score": r.score,
        "comment": r.comment,
        "response": r.response,
        "responded_at": r.responded_at,
        "created_at": r.created_at,
    }


def quote_to_dict(q: AgoraQuote) -> Dict[str, Any]:
    return {
        "quote_id": q.quote_id,
        "listing_id": q.listing_id,
        "qty": q.qty,
        "unit_price": q.unit_price,
        "subtotal": round(q.subtotal, 6),
        "fee": round(q.fee, 6),
        "total": round(q.total, 6),
        "issued_at": q.issued_at,
        "expires_at": q.expires_at,
        "used": q.used,
    }


def event_to_dict(e: AgoraOrderEvent) -> Dict[str, Any]:
    return {
        "event_id": e.event_id,
        "order_id": e.order_id,
        "ts": e.ts,
        "kind": e.kind,
        "actor": e.actor,
        "detail": e.detail,
    }


def fee_estimate(amount: float) -> float:
    return round(max(FEE_MIN, amount * FEE_BPS / 10_000), 6)


async def _order_event(
    db: AsyncSession, order: AgoraOrder, kind: str, detail: str = "", actor: str = "system"
) -> AgoraOrderEvent:
    evt = AgoraOrderEvent(
        event_id=_id("OEV"), order_id=order.order_id, tenant_id=order.tenant_id,
        ts=_now(), kind=kind, actor=actor, detail=detail[:2000],
    )
    db.add(evt)
    await db.flush()
    return evt


# ─────────────────────────────────────────────────────────────────────────────
# Listings — CRUD, search, featured, views, history
# ─────────────────────────────────────────────────────────────────────────────

async def create_listing(
    db: AsyncSession, tenant_id: str, *, seller: str, title: str, category: str,
    description: str, price: float, unit: str, tags: Optional[List[str]] = None,
    featured: bool = False,
) -> AgoraListing:
    if price <= 0:
        raise ValueError("Price must be positive")
    listing = AgoraListing(
        listing_id=_id("LST"), tenant_id=tenant_id, seller=seller, title=title,
        category=category.upper(), description=description, price=price, unit=unit,
        status="ACTIVE", featured=featured, tags_json=json.dumps(tags or []),
        rating=0.0, ratings_count=0, orders_completed=0,
        created_at=_now(), updated_at=_now(),
    )
    db.add(listing)
    await db.flush()
    await _seal_agora(db, listing, "AGORA_LISTING_CREATED",
                      seller=seller, category=category.upper(),
                      price=price, unit=unit)
    logger.info("AGORA listing created: %s (%s · %s)", listing.listing_id, seller, title)
    return listing


async def list_listings(
    db: AsyncSession, tenant_id: str, category: Optional[str], status: Optional[str],
    limit: int, offset: int = 0, seller: Optional[str] = None,
) -> List[AgoraListing]:
    q = select(AgoraListing).where(AgoraListing.tenant_id == tenant_id)
    if category:
        q = q.where(AgoraListing.category == category.upper())
    if status:
        q = q.where(AgoraListing.status == status.upper())
    if seller:
        q = q.where(AgoraListing.seller == seller)
    q = q.order_by(AgoraListing.created_at.desc()).offset(offset).limit(limit)
    return list((await db.execute(q)).scalars().all())


async def search_listings(
    db: AsyncSession, tenant_id: str, query: str, limit: int = 50
) -> List[Tuple[AgoraListing, float]]:
    """Search title/description/tags/seller with deterministic relevance."""
    q = select(AgoraListing).where(
        AgoraListing.tenant_id == tenant_id,
        AgoraListing.status == "ACTIVE",
        or_(
            AgoraListing.title.contains(query),
            AgoraListing.description.contains(query),
            AgoraListing.seller.contains(query),
            AgoraListing.tags_json.contains(query),
        ),
    ).limit(500)
    rows = list((await db.execute(q)).scalars().all())
    tokens = set(_tokenize(query))
    scored: List[Tuple[AgoraListing, float]] = []
    for l in rows:
        doc = set(_tokenize(f"{l.title} {l.description} {l.seller} {l.tags_json} {l.category}"))
        hits = len(tokens & doc)
        rel = round(hits / len(tokens), 4) if tokens else 0.0
        scored.append((l, rel))
    scored.sort(key=lambda x: (x[1], x[0].rating), reverse=True)
    return scored[:limit]


async def featured_listings(db: AsyncSession, tenant_id: str, limit: int = 10) -> List[AgoraListing]:
    """Featured active listings, ordered by rating then completed orders."""
    q = (
        select(AgoraListing)
        .where(
            AgoraListing.tenant_id == tenant_id,
            AgoraListing.status == "ACTIVE",
            AgoraListing.featured.is_(True),
        )
        .order_by(AgoraListing.rating.desc(), AgoraListing.orders_completed.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def get_listing(db: AsyncSession, tenant_id: str, listing_id: str) -> Optional[AgoraListing]:
    q = select(AgoraListing).where(
        AgoraListing.tenant_id == tenant_id, AgoraListing.listing_id == listing_id
    )
    return (await db.execute(q)).scalars().first()


async def record_listing_view(db: AsyncSession, listing: AgoraListing) -> AgoraListing:
    """Increment the view counter — the storefront's honest traffic metric."""
    listing.views += 1
    await db.flush()
    return listing


async def update_listing(
    db: AsyncSession, listing: AgoraListing, *,
    title: Optional[str] = None, description: Optional[str] = None,
    price: Optional[float] = None, status: Optional[str] = None,
    tags: Optional[List[str]] = None, featured: Optional[bool] = None,
) -> AgoraListing:
    if listing.status == "DELISTED":
        raise ValueError("Listing is DELISTED and immutable")
    if title is not None:
        listing.title = title
    if description is not None:
        listing.description = description
    if price is not None:
        if price <= 0:
            raise ValueError("Price must be positive")
        listing.price = price
    if status is not None:
        if status.upper() not in ("ACTIVE", "PAUSED"):
            raise ValueError("Status must be ACTIVE or PAUSED (use DELETE to delist)")
        listing.status = status.upper()
    if tags is not None:
        listing.tags_json = json.dumps(tags[:20])
    if featured is not None:
        listing.featured = featured
    listing.updated_at = _now()
    await _seal_agora(db, listing, "AGORA_LISTING_UPDATED",
                      status=listing.status, price=listing.price)
    await db.flush()
    return listing


async def duplicate_listing(db: AsyncSession, listing: AgoraListing) -> AgoraListing:
    """Clone a listing as a fresh ACTIVE draft under the same seller."""
    clone = AgoraListing(
        listing_id=_id("LST"), tenant_id=listing.tenant_id, seller=listing.seller,
        title=f"{listing.title} (copy)", category=listing.category,
        description=listing.description, price=listing.price, unit=listing.unit,
        status="ACTIVE", featured=False, tags_json=listing.tags_json,
        rating=0.0, ratings_count=0, orders_completed=0,
        created_at=_now(), updated_at=_now(),
    )
    db.add(clone)
    await db.flush()
    await _seal_agora(db, clone, "AGORA_LISTING_CREATED",
                      seller=listing.seller, title=clone.title)
    return clone


async def delist_listing(db: AsyncSession, listing: AgoraListing) -> AgoraListing:
    listing.status = "DELISTED"
    listing.updated_at = _now()
    await _seal_agora(db, listing, "AGORA_LISTING_DELISTED",
                      status="DELISTED")
    await db.flush()
    return listing


async def listing_history(db: AsyncSession, listing: AgoraListing, limit: int = 50) -> Dict[str, Any]:
    """A listing's order history + rating history — its track record."""
    q = (
        select(AgoraOrder)
        .where(AgoraOrder.listing_id == listing.listing_id)
        .order_by(AgoraOrder.created_at.desc())
        .limit(limit)
    )
    orders = list((await db.execute(q)).scalars().all())
    ratings = await list_ratings(db, listing.tenant_id, listing.listing_id, limit)
    return {
        "listing": listing_to_dict(listing),
        "orders": [order_to_dict(o) for o in orders],
        "ratings": [rating_to_dict(r) for r in ratings],
        "orders_total": len(orders),
        "conversion_pct": round(
            listing.orders_completed / listing.views * 100, 1
        ) if listing.views else 0.0,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Quotes — persisted with TTL
# ─────────────────────────────────────────────────────────────────────────────

def quote_math(listing: AgoraListing, qty: float) -> Dict[str, Any]:
    subtotal = round(listing.price * qty, 6)
    fee = fee_estimate(subtotal)
    return {
        "listing_id": listing.listing_id,
        "qty": qty,
        "unit_price": listing.price,
        "subtotal": subtotal,
        "fee_estimate": fee,
        "total_estimate": round(subtotal + fee, 6),
        "unit": listing.unit,
        "valid_for_seconds": QUOTE_TTL_SECONDS,
    }


async def issue_quote(db: AsyncSession, tenant_id: str, listing: AgoraListing, qty: float) -> AgoraQuote:
    """Persist a quote with a TTL. Quote history is inspectable."""
    if qty <= 0:
        raise ValueError("Quantity must be positive")
    m = quote_math(listing, qty)
    now = datetime.now(timezone.utc)
    quote = AgoraQuote(
        quote_id=_id("QTE"), tenant_id=tenant_id, listing_id=listing.listing_id,
        qty=qty, unit_price=listing.price, subtotal=m["subtotal"], fee=m["fee_estimate"],
        total=m["total_estimate"], issued_at=now.isoformat(),
        expires_at=(now + timedelta(seconds=QUOTE_TTL_SECONDS)).isoformat(),
    )
    db.add(quote)
    await db.flush()
    await _seal_agora(db, quote, "AGORA_QUOTE_ISSUED",
                      listing_id=listing.listing_id, qty=qty,
                      total=quote.total)
    return quote


async def get_quote(db: AsyncSession, tenant_id: str, quote_id: str) -> Optional[AgoraQuote]:
    q = select(AgoraQuote).where(
        AgoraQuote.tenant_id == tenant_id, AgoraQuote.quote_id == quote_id
    )
    return (await db.execute(q)).scalars().first()


async def list_quotes(
    db: AsyncSession, tenant_id: str, listing_id: Optional[str] = None, limit: int = 100
) -> List[AgoraQuote]:
    q = select(AgoraQuote).where(AgoraQuote.tenant_id == tenant_id)
    if listing_id:
        q = q.where(AgoraQuote.listing_id == listing_id)
    q = q.order_by(AgoraQuote.issued_at.desc()).limit(limit)
    return list((await db.execute(q)).scalars().all())


# ─────────────────────────────────────────────────────────────────────────────
# Orders — lifecycle with escrow, timeline, cross-module hooks
# ─────────────────────────────────────────────────────────────────────────────

async def place_order(
    db: AsyncSession, tenant_id: str, listing: AgoraListing, *,
    buyer: str, qty: float, buyer_wallet: Optional[str], quote_id: Optional[str] = None,
) -> AgoraOrder:
    if listing.status != "ACTIVE":
        raise ValueError(f"Listing {listing.listing_id} is {listing.status}")
    if qty <= 0:
        raise ValueError("Quantity must be positive")

    # A quote is a price commitment: it must exist, be unused, belong to
    # this listing, and still be inside its TTL. Its price wins over the
    # listing's live price — otherwise the buyer is charged something
    # they were never quoted.
    unit_price = listing.price
    quote: Optional[AgoraQuote] = None
    if quote_id:
        quote = await get_quote(db, tenant_id, quote_id)
        if quote is None:
            raise ValueError(f"Quote {quote_id} not found")
        if quote.used:
            raise ValueError(f"Quote {quote_id} already used")
        if quote.listing_id != listing.listing_id:
            raise ValueError(
                f"Quote {quote_id} is for listing {quote.listing_id}")
        if quote.expires_at < _now():
            raise ValueError(f"Quote {quote_id} expired")
        unit_price = quote.unit_price

    total = round(unit_price * qty, 6)
    fee = fee_estimate(total)
    order = AgoraOrder(
        order_id=_id("ORD"), tenant_id=tenant_id, listing_id=listing.listing_id,
        buyer=buyer, seller=listing.seller, qty=qty, unit_price=unit_price,
        total=total, fee=fee, status="PLACED",
        created_at=_now(), updated_at=_now(),
    )
    db.add(order)
    await db.flush()
    await _order_event(db, order, "PLACED", f"{buyer} ordered {qty}× {listing.title} ({total} HCR)", buyer)
    await _seal_agora(db, order, "AGORA_ORDER_PLACED",
                      buyer=buyer, seller=listing.seller, qty=qty,
                      total=total, status=order.status)

    if quote is not None:
        quote.used = True
        await _seal_agora(db, quote, "AGORA_QUOTE_USED",
                          order_id=order.order_id)
        await db.flush()

    # CUSTODIAN hook — the hold reserves the subtotal PLUS CUSTODIAN's own
    # settlement fee, or execution comes up short by exactly that fee.
    if buyer_wallet:
        try:
            from harmos.services import custodian_service

            wallet = await custodian_service.get_wallet(db, tenant_id, buyer_wallet)
            if wallet is None:
                raise ValueError("buyer wallet not found")
            hold = await custodian_service.place_hold(
                db, wallet, amount=round(total + fee, 6),
                reason=f"AGORA order {order.order_id} escrow", reference=order.order_id,
            )
            order.hold_id = hold.hold_id
            await _seal_agora(db, order, "AGORA_ORDER_ESCROWED",
                              hold_id=hold.hold_id, total=total)
            await db.flush()
            await _order_event(db, order, "ESCROW", f"Escrow hold {hold.hold_id} ({total} HCR)")
        except Exception as exc:
            logger.warning("CUSTODIAN escrow hold failed for %s: %s", order.order_id, exc)
            raise ValueError(f"escrow hold failed: {exc}")

    await _announce(db, tenant_id, "INFO",
                    f"Order {order.order_id} placed",
                    f"{buyer} ordered {qty}× {listing.title} from {listing.seller} ({total} HCR).")
    return order


async def list_orders(
    db: AsyncSession, tenant_id: str, status: Optional[str], limit: int,
    offset: int = 0, buyer: Optional[str] = None, seller: Optional[str] = None,
) -> List[AgoraOrder]:
    q = select(AgoraOrder).where(AgoraOrder.tenant_id == tenant_id)
    if status:
        q = q.where(AgoraOrder.status == status.upper())
    if buyer:
        q = q.where(AgoraOrder.buyer == buyer)
    if seller:
        q = q.where(AgoraOrder.seller == seller)
    q = q.order_by(AgoraOrder.created_at.desc()).offset(offset).limit(limit)
    return list((await db.execute(q)).scalars().all())


async def search_orders(
    db: AsyncSession, tenant_id: str, query: str, limit: int = 50
) -> List[AgoraOrder]:
    q = (
        select(AgoraOrder)
        .where(
            AgoraOrder.tenant_id == tenant_id,
            or_(
                AgoraOrder.order_id.contains(query),
                AgoraOrder.buyer.contains(query),
                AgoraOrder.seller.contains(query),
                AgoraOrder.listing_id.contains(query),
            ),
        )
        .order_by(AgoraOrder.created_at.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def get_order(db: AsyncSession, tenant_id: str, order_id: str) -> Optional[AgoraOrder]:
    q = select(AgoraOrder).where(AgoraOrder.tenant_id == tenant_id, AgoraOrder.order_id == order_id)
    return (await db.execute(q)).scalars().first()


async def order_timeline(db: AsyncSession, order_id: str) -> List[AgoraOrderEvent]:
    q = (
        select(AgoraOrderEvent)
        .where(AgoraOrderEvent.order_id == order_id)
        .order_by(AgoraOrderEvent.ts)
    )
    return list((await db.execute(q)).scalars().all())


async def export_orders(db: AsyncSession, tenant_id: str, limit: int = 5000) -> Dict[str, Any]:
    """Full order export with GMV manifest — for accounting/handoff."""
    orders = await list_orders(db, tenant_id, None, limit)
    payload = [order_to_dict(o) for o in orders]
    completed = [o for o in orders if o.status == "COMPLETED"]
    return {
        "export_format": "harmos.agora.orders/v1",
        "exported_at": _now(),
        "orders": payload,
        "count": len(payload),
        "gmv_completed": round(sum(o.total for o in completed), 6),
        "fees_accrued": round(sum(o.fee for o in completed), 6),
        "fee_schedule": {"bps": FEE_BPS, "min": FEE_MIN},
    }


def _transition(order: AgoraOrder, allowed: tuple, target: str) -> None:
    if order.status not in allowed:
        raise ValueError(f"Order {order.order_id} is {order.status} — cannot move to {target}")
    order.status = target
    order.updated_at = _now()


async def accept_order(db: AsyncSession, order: AgoraOrder) -> AgoraOrder:
    _transition(order, ("PLACED",), "ACCEPTED")
    await db.flush()
    await _order_event(db, order, "ACCEPTED", f"{order.seller} accepted", order.seller)
    await _announce(db, order.tenant_id, "INFO", f"Order {order.order_id} accepted",
                    f"{order.seller} accepted order {order.order_id}.")
    return order


async def complete_order(db: AsyncSession, order: AgoraOrder) -> AgoraOrder:
    """Complete an order: settle the escrow hold through CUSTODIAN."""
    _transition(order, ("ACCEPTED", "PLACED"), "COMPLETED")
    settlement_note = "no escrow"

    if order.hold_id:
        try:
            from harmos.services import custodian_service

            hold = await custodian_service.get_hold(db, order.tenant_id, order.hold_id)
            if hold and hold.status == "ACTIVE":
                # Seller wallet resolution: seller's first wallet, else honest release.
                wallets = await custodian_service.list_wallets(db, order.tenant_id, None, 500)
                seller_wallet = next((w for w in wallets if w.owner == order.seller), None)
                if seller_wallet:
                    batch = await custodian_service.create_settlement(
                        db, order.tenant_id, from_wallet=hold.wallet_id,
                        to_wallet=seller_wallet.wallet_id, amount=order.total,
                        reference=order.order_id, hold_id=hold.hold_id,
                        memo=f"AGORA order {order.order_id}",
                    )
                    await custodian_service.execute_settlement(db, batch)
                    settlement_note = f"settled via {batch.batch_id}"
                else:
                    # No seller wallet on file — release the hold back honestly.
                    await custodian_service.release_hold(db, hold)
                    settlement_note = "released (no seller wallet)"
        except Exception as exc:
            logger.warning("CUSTODIAN settlement for %s failed: %s", order.order_id, exc)
            settlement_note = f"settlement error: {exc}"

    listing = (await db.execute(
        select(AgoraListing).where(AgoraListing.listing_id == order.listing_id)
    )).scalars().first()
    if listing:
        listing.orders_completed += 1
    await db.flush()
    await _order_event(db, order, "COMPLETED", f"{order.total} HCR — {settlement_note}", order.seller)
    await _announce(db, order.tenant_id, "INFO", f"Order {order.order_id} completed",
                    f"{order.buyer} ⇄ {order.seller}: {order.total} HCR settled.")
    return order


async def cancel_order(db: AsyncSession, order: AgoraOrder, *, actor: str = "operator") -> AgoraOrder:
    _transition(order, ("PLACED", "ACCEPTED"), "CANCELLED")
    if order.hold_id:
        try:
            from harmos.services import custodian_service

            hold = await custodian_service.get_hold(db, order.tenant_id, order.hold_id)
            if hold and hold.status == "ACTIVE":
                await custodian_service.release_hold(db, hold)
        except Exception as exc:
            logger.warning("CUSTODIAN hold release for %s failed: %s", order.order_id, exc)
    await db.flush()
    await _order_event(db, order, "CANCELLED", "Escrow released", actor)
    await _announce(db, order.tenant_id, "INFO", f"Order {order.order_id} cancelled",
                    f"Order {order.order_id} cancelled; escrow released.")
    return order


async def escalate_dispute(
    db: AsyncSession, order: AgoraOrder, *, claim: str, opened_by: str
) -> AgoraOrder:
    """Escalate an order to VERDICT — the cross-module adjudication hook."""
    _transition(order, ("PLACED", "ACCEPTED"), "DISPUTED")
    _arm(db, order)
    try:
        from harmos.services import verdict_service

        claimant = order.buyer if opened_by == "BUYER" else order.seller
        respondent = order.seller if opened_by == "BUYER" else order.buyer
        dispute = await verdict_service.open_dispute(
            db, order.tenant_id, claimant=claimant, respondent=respondent,
            category="SERVICE", claim=claim, amount=order.total, order_id=order.order_id,
            priority="HIGH" if order.total >= 100 else "NORMAL",
        )
        order.dispute_id = dispute.dispute_id
    except Exception as exc:
        logger.warning("VERDICT escalation for %s failed: %s", order.order_id, exc)
    await db.flush()
    await _seal_agora(db, order, "AGORA_ORDER_DISPUTED",
                      dispute_id=order.dispute_id or "",
                      status=order.status, opened_by=opened_by)
    await _order_event(db, order, "DISPUTED", f"Dispute {order.dispute_id}: {claim[:200]}", opened_by)
    await _announce(db, order.tenant_id, "WARN", f"Order {order.order_id} disputed",
                    f"{opened_by} opened dispute on order {order.order_id}: {claim[:120]}")
    return order


async def disputed_orders(db: AsyncSession, tenant_id: str, limit: int = 100) -> List[Dict[str, Any]]:
    """Orders in DISPUTED state with their linked VERDICT dispute ids."""
    orders = await list_orders(db, tenant_id, "DISPUTED", limit)
    return [
        {
            "order": order_to_dict(o),
            "dispute_id": o.dispute_id,
            "verdict_link": f"/v1/verdict/disputes/{o.dispute_id}" if o.dispute_id else None,
        }
        for o in orders
    ]


# ─────────────────────────────────────────────────────────────────────────────
# Ratings — reputation with seller responses
# ─────────────────────────────────────────────────────────────────────────────

async def rate_order(
    db: AsyncSession, order: AgoraOrder, *, rater: str, score: int, comment: str
) -> AgoraRating:
    if order.status != "COMPLETED":
        raise ValueError("Only completed orders can be rated")
    if not 1 <= score <= 5:
        raise ValueError("Score must be 1..5")
    q = select(AgoraRating).where(AgoraRating.order_id == order.order_id)
    if (await db.execute(q)).scalars().first():
        raise ValueError("Order already rated")
    rating = AgoraRating(
        rating_id=_id("RAT"), order_id=order.order_id, listing_id=order.listing_id,
        tenant_id=order.tenant_id, rater=rater, score=score, comment=comment,
        created_at=_now(),
    )
    db.add(rating)
    listing = (await db.execute(
        select(AgoraListing).where(AgoraListing.listing_id == order.listing_id)
    )).scalars().first()
    if listing:
        total_score = listing.rating * listing.ratings_count + score
        listing.ratings_count += 1
        listing.rating = total_score / listing.ratings_count
        await _seal_agora(db, listing, "AGORA_LISTING_RATED",
                          score=score, rater=rater,
                          new_rating=listing.rating)
    await _seal_agora(db, rating, "AGORA_RATING_CREATED",
                      order_id=order.order_id, score=score)
    await db.flush()
    await _order_event(db, order, "RATED", f"{score}★ by {rater}", rater)
    return rating


async def get_rating(db: AsyncSession, tenant_id: str, rating_id: str) -> Optional[AgoraRating]:
    q = select(AgoraRating).where(
        AgoraRating.tenant_id == tenant_id, AgoraRating.rating_id == rating_id
    )
    return (await db.execute(q)).scalars().first()


async def respond_to_rating(
    db: AsyncSession, rating: AgoraRating, *, responder: str, response: str
) -> AgoraRating:
    """The seller's public response to a rating — reputation is a dialogue."""
    if rating.response is not None:
        raise ValueError("Rating already has a response")
    rating.response = response[:2000]
    rating.responded_at = _now()
    await _seal_agora(db, rating, "AGORA_RATING_RESPONDED",
                      responder=responder)
    await db.flush()
    return rating


async def list_ratings(db: AsyncSession, tenant_id: str, listing_id: str, limit: int) -> List[AgoraRating]:
    q = (
        select(AgoraRating)
        .join(AgoraListing, AgoraListing.listing_id == AgoraRating.listing_id)
        .where(AgoraListing.tenant_id == tenant_id, AgoraRating.listing_id == listing_id)
        .order_by(AgoraRating.created_at.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def rating_distribution(db: AsyncSession, tenant_id: str, listing_id: str) -> Dict[str, Any]:
    """1–5 star histogram for a listing, with response rate."""
    ratings = await list_ratings(db, tenant_id, listing_id, 1000)
    dist = {str(i): 0 for i in range(1, 6)}
    responded = 0
    for r in ratings:
        dist[str(r.score)] = dist.get(str(r.score), 0) + 1
        if r.response:
            responded += 1
    total = len(ratings)
    avg = round(sum(r.score for r in ratings) / total, 2) if total else 0.0
    return {
        "listing_id": listing_id,
        "distribution": dist,
        "total": total,
        "avg_score": avg,
        "response_rate_pct": round(responded / total * 100, 1) if total else 0.0,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Agent storefronts & leaderboard
# ─────────────────────────────────────────────────────────────────────────────

async def agent_profile(db: AsyncSession, tenant_id: str, seller: str) -> Dict[str, Any]:
    """An agent's storefront: listings, track record, reputation, earnings."""
    listings = await list_listings(db, tenant_id, None, None, 500, seller=seller)
    orders = await list_orders(db, tenant_id, None, 1000, seller=seller)
    completed = [o for o in orders if o.status == "COMPLETED"]
    disputed = [o for o in orders if o.status == "DISPUTED"]
    q = (
        select(AgoraRating)
        .join(AgoraListing, AgoraListing.listing_id == AgoraRating.listing_id)
        .where(AgoraListing.tenant_id == tenant_id, AgoraListing.seller == seller)
    )
    ratings = list((await db.execute(q)).scalars().all())
    avg = round(sum(r.score for r in ratings) / len(ratings), 2) if ratings else 0.0
    gmv = round(sum(o.total for o in completed), 6)
    dist = {str(i): 0 for i in range(1, 6)}
    for r in ratings:
        dist[str(r.score)] += 1
    return {
        "seller": seller,
        "listings": [listing_to_dict(l) for l in listings],
        "listings_active": sum(1 for l in listings if l.status == "ACTIVE"),
        "orders_total": len(orders),
        "orders_completed": len(completed),
        "orders_disputed": len(disputed),
        "completion_rate_pct": round(len(completed) / len(orders) * 100, 1) if orders else 0.0,
        "gmv_earned": gmv,
        "avg_rating": avg,
        "ratings_total": len(ratings),
        "rating_distribution": dist,
        "member_since": min((l.created_at for l in listings), default=None),
    }


async def leaderboard(db: AsyncSession, tenant_id: str, limit: int = 20) -> Dict[str, Any]:
    """Marketplace leaderboard: agents ranked by GMV with reputation attached."""
    q = (
        select(AgoraOrder.seller, func.count(AgoraOrder.order_id), func.sum(AgoraOrder.total))
        .where(AgoraOrder.tenant_id == tenant_id, AgoraOrder.status == "COMPLETED")
        .group_by(AgoraOrder.seller)
        .order_by(func.sum(AgoraOrder.total).desc())
        .limit(limit)
    )
    rows = (await db.execute(q)).all()
    board = []
    for rank, (seller, completed_n, gmv) in enumerate(rows, start=1):
        q2 = (
            select(func.avg(AgoraRating.score), func.count(AgoraRating.rating_id))
            .join(AgoraListing, AgoraListing.listing_id == AgoraRating.listing_id)
            .where(AgoraListing.tenant_id == tenant_id, AgoraListing.seller == seller)
        )
        avg_score, ratings_n = (await db.execute(q2)).first() or (None, 0)
        board.append({
            "rank": rank,
            "seller": seller,
            "orders_completed": int(completed_n),
            "gmv": round(float(gmv or 0.0), 6),
            "avg_rating": round(float(avg_score), 2) if avg_score else 0.0,
            "ratings_total": int(ratings_n or 0),
        })
    return {"leaderboard": board, "agents_ranked": len(board)}


async def category_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Per-category marketplace aggregates: listings, orders, GMV."""
    listings = await list_listings(db, tenant_id, None, None, 5000)
    orders = await list_orders(db, tenant_id, None, 5000)
    listing_cat = {l.listing_id: l.category for l in listings}
    cats: Dict[str, Dict[str, Any]] = {}
    for cat in LISTING_CATEGORIES:
        cats[cat] = {"category": cat, "listings": 0, "listings_active": 0, "orders": 0, "gmv": 0.0}
    for l in listings:
        slot = cats.setdefault(l.category, {"category": l.category, "listings": 0, "listings_active": 0, "orders": 0, "gmv": 0.0})
        slot["listings"] += 1
        if l.status == "ACTIVE":
            slot["listings_active"] += 1
    for o in orders:
        cat = listing_cat.get(o.listing_id, "CUSTOM")
        slot = cats.setdefault(cat, {"category": cat, "listings": 0, "listings_active": 0, "orders": 0, "gmv": 0.0})
        slot["orders"] += 1
        if o.status == "COMPLETED":
            slot["gmv"] += o.total
    for slot in cats.values():
        slot["gmv"] = round(slot["gmv"], 6)
    return {"categories": list(cats.values()), "categories_used": sum(1 for c in cats.values() if c["listings"] > 0)}


# ─────────────────────────────────────────────────────────────────────────────
# Statistics
# ─────────────────────────────────────────────────────────────────────────────

async def stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    listings = await list_listings(db, tenant_id, None, None, 1000)
    orders = await list_orders(db, tenant_id, None, 1000)
    completed = [o for o in orders if o.status == "COMPLETED"]
    rated = [l for l in listings if l.ratings_count > 0]
    sellers = {o.seller for o in orders}
    buyers = {o.buyer for o in orders}
    return {
        "listings_active": sum(1 for l in listings if l.status == "ACTIVE"),
        "listings_featured": sum(1 for l in listings if l.featured and l.status == "ACTIVE"),
        "orders_placed": len(orders),
        "orders_completed": len(completed),
        "orders_disputed": sum(1 for o in orders if o.status == "DISPUTED"),
        "orders_in_flight": sum(1 for o in orders if o.status in ("PLACED", "ACCEPTED")),
        "gmv": round(sum(o.total for o in completed), 6),
        "fees_accrued": round(sum(o.fee for o in completed), 6),
        "avg_rating": round(sum(l.rating for l in rated) / len(rated), 2) if rated else 0.0,
        "agents_selling": len(sellers),
        "agents_buying": len(buyers),
        "fee_schedule": {"bps": FEE_BPS, "min": FEE_MIN},
    }


async def gmv_timeseries(db: AsyncSession, tenant_id: str, days: int = 14) -> Dict[str, Any]:
    """Daily GMV + order-count buckets from completed orders (UTC dates)."""
    days = max(1, min(days, 90))
    orders = await list_orders(db, tenant_id, "COMPLETED", 10000)
    gmv: Dict[str, float] = {}
    counts: Dict[str, int] = {}
    for o in orders:
        day = (o.updated_at or "")[:10]
        if not day:
            continue
        gmv[day] = gmv.get(day, 0.0) + o.total
        counts[day] = counts.get(day, 0) + 1
    all_days = sorted(set(gmv) | set(counts))[-days:]
    return {
        "days": all_days,
        "gmv": [round(gmv.get(d, 0.0), 6) for d in all_days],
        "orders_completed": [counts.get(d, 0) for d in all_days],
    }


async def fee_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Marketplace fee aggregates over completed orders."""
    orders = await list_orders(db, tenant_id, "COMPLETED", 10000)
    total_fees = sum(o.fee for o in orders)
    per_day: Dict[str, float] = {}
    for o in orders:
        day = (o.updated_at or "")[:10]
        if day:
            per_day[day] = per_day.get(day, 0.0) + o.fee
    days_sorted = sorted(per_day)
    return {
        "fees_total": round(total_fees, 6),
        "orders_completed": len(orders),
        "avg_fee_per_order": round(total_fees / len(orders), 6) if orders else 0.0,
        "days": days_sorted,
        "fees_per_day": [round(per_day[d], 6) for d in days_sorted],
        "schedule": {"bps": FEE_BPS, "min": FEE_MIN},
    }


# ─────────────────────────────────────────────────────────────────────────────
# Internal — HERALD announcements
# ─────────────────────────────────────────────────────────────────────────────

async def _announce(db: AsyncSession, tenant_id: str, severity: str, title: str, body: str) -> None:
    try:
        from harmos.services import herald_service

        await herald_service.publish_broadcast(
            db, tenant_id, channel="AGORA", severity=severity,
            title=title, body=body, publisher="agora-engine",
        )
    except Exception as exc:  # pragma: no cover
        logger.warning("HERALD fan-out for AGORA event failed: %s", exc)


# ─────────────────────────────────────────────────────────────────────────────
# Buyer view & funnel analytics
# ─────────────────────────────────────────────────────────────────────────────

async def buyer_profile(db: AsyncSession, tenant_id: str, buyer: str) -> Dict[str, Any]:
    """A buyer's marketplace footprint: spend, orders, disputes, ratings given."""
    orders = await list_orders(db, tenant_id, None, 1000, buyer=buyer)
    completed = [o for o in orders if o.status == "COMPLETED"]
    disputed = [o for o in orders if o.status == "DISPUTED"]
    q = select(AgoraRating).where(
        AgoraRating.tenant_id == tenant_id, AgoraRating.rater == buyer
    )
    ratings_given = list((await db.execute(q)).scalars().all())
    spend = round(sum(o.total + o.fee for o in completed), 6)
    return {
        "buyer": buyer,
        "orders_total": len(orders),
        "orders_completed": len(completed),
        "orders_disputed": len(disputed),
        "orders_in_flight": sum(1 for o in orders if o.status in ("PLACED", "ACCEPTED")),
        "total_spent": spend,
        "ratings_given": len(ratings_given),
        "avg_score_given": round(
            sum(r.score for r in ratings_given) / len(ratings_given), 2
        ) if ratings_given else 0.0,
        "dispute_rate_pct": round(len(disputed) / len(orders) * 100, 1) if orders else 0.0,
        "first_order_at": min((o.created_at for o in orders), default=None),
    }


async def conversion_funnel(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Marketplace funnel: views → quotes → orders → completions → ratings.

    Every stage is computed from live rows, so the funnel is honest even
    when the marketplace is young and the percentages are lumpy.
    """
    listings = await list_listings(db, tenant_id, None, None, 5000)
    quotes = await list_quotes(db, tenant_id, None, 5000)
    orders = await list_orders(db, tenant_id, None, 5000)
    completed = [o for o in orders if o.status == "COMPLETED"]
    q = select(func.count(AgoraRating.rating_id)).where(AgoraRating.tenant_id == tenant_id)
    ratings_n = int((await db.execute(q)).scalar() or 0)
    views = sum(l.views for l in listings)
    orders_n = len(orders)

    def _pct(numerator: float, denominator: float) -> float:
        return round(numerator / denominator * 100, 1) if denominator else 0.0

    return {
        "views": views,
        "quotes_issued": len(quotes),
        "orders_placed": orders_n,
        "orders_completed": len(completed),
        "ratings_left": ratings_n,
        "view_to_order_pct": _pct(orders_n, views),
        "quote_to_order_pct": _pct(orders_n, len(quotes)),
        "order_to_completion_pct": _pct(len(completed), orders_n),
        "completion_to_rating_pct": _pct(ratings_n, len(completed)),
    }


async def quote_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Quote pipeline aggregates: issued vs used, expiry honesty."""
    quotes = await list_quotes(db, tenant_id, None, 5000)
    now = _now()
    used = [q for q in quotes if q.used]
    expired_unused = [q for q in quotes if not q.used and q.expires_at < now]
    return {
        "quotes_issued": len(quotes),
        "quotes_used": len(used),
        "quotes_expired_unused": len(expired_unused),
        "use_rate_pct": round(len(used) / len(quotes) * 100, 1) if quotes else 0.0,
        "avg_quoted_total": round(sum(q.total for q in quotes) / len(quotes), 6) if quotes else 0.0,
        "ttl_seconds": QUOTE_TTL_SECONDS,
    }


async def order_book_snapshot(db: AsyncSession, tenant_id: str, limit: int = 20) -> Dict[str, Any]:
    """Live order-book snapshot: open buy pressure vs active sell supply.

    The frontend order-flow hero renders this directly: recent in-flight
    orders form the buy lane, active listings ranked by price form the
    sell lane, and the spread between median ask and median order value
    feeds the match meter.
    """
    in_flight = await list_orders(db, tenant_id, None, 500)
    in_flight = [o for o in in_flight if o.status in ("PLACED", "ACCEPTED")]
    listings = await list_listings(db, tenant_id, None, "ACTIVE", 500)
    buys = sorted((o.total for o in in_flight), reverse=True)[:limit]
    asks = sorted((l.price for l in listings))[:limit]

    def _median(values: List[float]) -> float:
        if not values:
            return 0.0
        mid = len(values) // 2
        if len(values) % 2:
            return round(values[mid], 6)
        return round((values[mid - 1] + values[mid]) / 2, 6)

    return {
        "buy_lane": [{"total": t} for t in buys],
        "sell_lane": [{"price": p} for p in asks],
        "median_order_value": _median(buys),
        "median_ask": _median(asks),
        "spread": round(_median(asks) - _median(buys), 6),
        "orders_in_flight": len(in_flight),
        "listings_active": len(listings),
        "snapshot_at": _now(),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Market pulse — cross-order event feed
# ─────────────────────────────────────────────────────────────────────────────

async def recent_activity(db: AsyncSession, tenant_id: str, limit: int = 50) -> Dict[str, Any]:
    """Latest order events across the whole marketplace — the pulse feed.

    Joins events to their orders so the feed carries buyer/seller/total
    context, not just bare event rows. Ordered newest-first; capped at 200.
    """
    limit = max(1, min(limit, 200))
    q = (
        select(AgoraOrderEvent, AgoraOrder)
        .join(AgoraOrder, AgoraOrder.order_id == AgoraOrderEvent.order_id)
        .where(AgoraOrder.tenant_id == tenant_id)
        .order_by(AgoraOrderEvent.ts.desc())
        .limit(limit)
    )
    rows = (await db.execute(q)).all()
    feed = [
        {
            **event_to_dict(event),
            "buyer": order.buyer,
            "seller": order.seller,
            "listing_id": order.listing_id,
            "total": order.total,
            "order_status": order.status,
        }
        for event, order in rows
    ]
    kinds: Dict[str, int] = {}
    for item in feed:
        kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
    return {
        "feed": feed,
        "count": len(feed),
        "kind_mix": kinds,
        "generated_at": _now(),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Composites — single-call dossiers for the frontend detail views
# ─────────────────────────────────────────────────────────────────────────────

async def order_summary(db: AsyncSession, tenant_id: str, order: AgoraOrder) -> Dict[str, Any]:
    """Everything the order-detail view needs in one call: the order, its
    listing snapshot, full timeline, rating (if any), escrow state, and the
    VERDICT link when disputed."""
    listing = (await db.execute(
        select(AgoraListing).where(AgoraListing.listing_id == order.listing_id)
    )).scalars().first()
    events = await order_timeline(db, order.order_id)
    rating = (await db.execute(
        select(AgoraRating).where(AgoraRating.order_id == order.order_id)
    )).scalars().first()
    escrow: Dict[str, Any] = {"hold_id": order.hold_id, "state": None}
    if order.hold_id:
        try:
            from harmos.services import custodian_service

            hold = await custodian_service.get_hold(db, tenant_id, order.hold_id)
            if hold:
                escrow = {
                    "hold_id": hold.hold_id,
                    "state": hold.status,
                    "amount": hold.amount,
                    "released_amount": hold.released_amount,
                    "wallet_id": hold.wallet_id,
                }
        except Exception as exc:  # CUSTODIAN unreachable — report, don't fail
            logger.warning("escrow lookup failed for %s: %s", order.order_id, exc)
            escrow["state"] = "UNKNOWN"
    return {
        "order": order_to_dict(order),
        "listing": listing_to_dict(listing) if listing else None,
        "timeline": [event_to_dict(e) for e in events],
        "rating": rating_to_dict(rating) if rating else None,
        "escrow": escrow,
        "dispute_id": order.dispute_id,
        "verdict_link": f"/v1/verdict/disputes/{order.dispute_id}" if order.dispute_id else None,
        "generated_at": _now(),
    }


async def market_overview(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """The module dashboard's headline payload: stats, spread, top categories,
    and a slice of the pulse — one round-trip instead of four."""
    headline = await stats(db, tenant_id)
    book = await order_book_snapshot(db, tenant_id, 10)
    cats = await category_stats(db, tenant_id)
    pulse = await recent_activity(db, tenant_id, 10)
    top_categories = sorted(
        cats.get("categories", []),
        key=lambda c: c.get("gmv", 0.0), reverse=True,
    )[:5]
    return {
        "headline": headline,
        "spread": book.get("spread", 0.0),
        "median_order_value": book.get("median_order_value", 0.0),
        "median_ask": book.get("median_ask", 0.0),
        "top_categories": top_categories,
        "pulse": pulse.get("feed", []),
        "generated_at": _now(),
    }


async def expiring_quotes(
    db: AsyncSession, tenant_id: str, within_seconds: int = 60, limit: int = 50
) -> Dict[str, Any]:
    """Unused quotes expiring within the window — the quote panel's urgency
    lane. ISO timestamps compare lexicographically because `_now` always
    emits UTC isoformat with a fixed offset."""
    within_seconds = max(1, min(within_seconds, QUOTE_TTL_SECONDS))
    horizon = (datetime.now(timezone.utc) + timedelta(seconds=within_seconds)).isoformat()
    now = _now()
    q = (
        select(AgoraQuote)
        .where(
            AgoraQuote.tenant_id == tenant_id,
            AgoraQuote.used.is_(False),
            AgoraQuote.expires_at >= now,
            AgoraQuote.expires_at <= horizon,
        )
        .order_by(AgoraQuote.expires_at)
        .limit(max(1, min(limit, 200)))
    )
    rows = list((await db.execute(q)).scalars().all())
    return {
        "quotes": [quote_to_dict(r) for r in rows],
        "count": len(rows),
        "within_seconds": within_seconds,
        "ttl_seconds": QUOTE_TTL_SECONDS,
    }


async def buyer_leaderboard(db: AsyncSession, tenant_id: str, limit: int = 20) -> Dict[str, Any]:
    """Buyers ranked by completed spend (total + fee) — the demand side of
    the leaderboard pair."""
    orders = await list_orders(db, tenant_id, None, 10000)
    per_buyer: Dict[str, Dict[str, Any]] = {}
    for o in orders:
        slot = per_buyer.setdefault(o.buyer, {
            "buyer": o.buyer, "orders": 0, "completed": 0,
            "disputed": 0, "spend": 0.0,
        })
        slot["orders"] += 1
        if o.status == "COMPLETED":
            slot["completed"] += 1
            slot["spend"] += o.total + o.fee
        elif o.status == "DISPUTED":
            slot["disputed"] += 1
    ranked = sorted(per_buyer.values(), key=lambda s: s["spend"], reverse=True)[:limit]
    for rank, slot in enumerate(ranked, start=1):
        slot["rank"] = rank
        slot["spend"] = round(slot["spend"], 6)
    return {
        "buyers": ranked,
        "count": len(ranked),
        "total_buyers": len(per_buyer),
        "generated_at": _now(),
    }


async def rating_for_order(db: AsyncSession, tenant_id: str, order_id: str) -> Optional[AgoraRating]:
    """The single rating attached to an order, if one exists — the rate-flow
    uses it to decide between the form and the already-rated state."""
    q = (
        select(AgoraRating)
        .join(AgoraOrder, AgoraOrder.order_id == AgoraRating.order_id)
        .where(AgoraOrder.tenant_id == tenant_id, AgoraRating.order_id == order_id)
    )
    return (await db.execute(q)).scalars().first()
