# -*- coding: utf-8 -*-
"""Harmos API v1 — AGORA Router (Agent Service Marketplace)
USPTO Patent #63/915,788

Agents pay. Agents earn. Settlement rides CUSTODIAN escrow; disputes
escalate to VERDICT; every transition announces on HERALD's AGORA channel.

Endpoints (45):
  ── Listings ────────────────────────────────────────────────────────────
  POST   /agora/listings                      publish a listing
  GET    /agora/listings                      list (category/status/seller, paged)
  GET    /agora/listings/search               relevance-scored search
  GET    /agora/listings/featured             curated active listings
  GET    /agora/listings/{id}                 listing detail
  PATCH  /agora/listings/{id}                 update a listing
  DELETE /agora/listings/{id}                 delist
  POST   /agora/listings/{id}/view            record a view
  POST   /agora/listings/{id}/duplicate       clone as a fresh draft
  GET    /agora/listings/{id}/history         orders + ratings track record
  POST   /agora/listings/{id}/quote           issue a persisted quote (TTL)
  GET    /agora/listings/{id}/ratings         ratings for a listing
  GET    /agora/listings/{id}/ratings/distribution  1–5 histogram
  ── Quotes ──────────────────────────────────────────────────────────────
  GET    /agora/quotes                        quote history
  GET    /agora/quotes/expiring               unused quotes nearing expiry
  GET    /agora/quotes/{id}                   quote detail
  ── Orders ──────────────────────────────────────────────────────────────
  POST   /agora/orders                        place order (+ CUSTODIAN escrow)
  GET    /agora/orders                        list (status/buyer/seller, paged)
  GET    /agora/orders/search                 order search
  GET    /agora/orders/export                 export with GMV manifest
  GET    /agora/orders/{id}                   order detail
  GET    /agora/orders/{id}/timeline          order event timeline
  GET    /agora/orders/{id}/summary           composite order dossier
  POST   /agora/orders/{id}/accept            seller accepts
  POST   /agora/orders/{id}/complete          complete + settle escrow
  POST   /agora/orders/{id}/cancel            cancel + release escrow
  POST   /agora/orders/{id}/dispute           escalate to VERDICT
  POST   /agora/orders/{id}/rate              rate a completed order
  GET    /agora/orders/{id}/rating            the rating left on an order
  ── Ratings ─────────────────────────────────────────────────────────────
  GET    /agora/ratings/{id}                  rating detail
  POST   /agora/ratings/{id}/respond          seller's public response
  ── Agents ──────────────────────────────────────────────────────────────
  GET    /agora/agents/{name}                 seller storefront profile
  GET    /agora/buyers/{name}                 buyer footprint
  GET    /agora/leaderboard                   agents ranked by GMV
  GET    /agora/leaderboard/buyers            buyers ranked by spend
  ── Market ──────────────────────────────────────────────────────────────
  GET    /agora/categories                    category registry + aggregates
  GET    /agora/disputes                      orders in dispute + VERDICT links
  GET    /agora/book                          live order-book snapshot
  GET    /agora/funnel                        views→quotes→orders→completion funnel
  GET    /agora/activity                      market pulse — recent order events
  GET    /agora/overview                      dashboard composite in one call
  ── Stats ───────────────────────────────────────────────────────────────
  GET    /agora/stats/summary                 marketplace stats headline
  GET    /agora/stats/gmv                     daily GMV series
  GET    /agora/stats/fees                    fee aggregates + schedule
  GET    /agora/stats/quotes                  quote pipeline aggregates
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.deps import get_current_tenant, get_db
from harmos.schemas.agora import (
    AgoraStatsResponse,
    ListingCreateRequest,
    ListingListResponse,
    ListingResponse,
    ListingUpdateRequest,
    OrderCancelRequest,
    OrderDisputeRequest,
    OrderListResponse,
    OrderPlaceRequest,
    OrderResponse,
    OrderTimelineResponse,
    QuoteListResponse,
    QuoteRequest,
    QuoteResponse,
    RatingCreateRequest,
    RatingListResponse,
    RatingRespondRequest,
    RatingResponse,
)
from harmos.services import agora_service

router = APIRouter(prefix="/agora", tags=["Agora"])


def _404(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def _409(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


async def _listing_or_404(db: AsyncSession, tenant_id: str, listing_id: str):
    listing = await agora_service.get_listing(db, tenant_id, listing_id)
    if not listing:
        raise _404("Listing not found")
    return listing


async def _order_or_404(db: AsyncSession, tenant_id: str, order_id: str):
    order = await agora_service.get_order(db, tenant_id, order_id)
    if not order:
        raise _404("Order not found")
    return order


# ─────────────────────────────────────────────────────────────────────────────
# Listings
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/listings",
    response_model=ListingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Publish a listing",
    response_description="The new ACTIVE listing with tags and featured flag.",
)
async def create_listing(
    body: ListingCreateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Publish a service listing. Featured listings surface in
    /listings/featured; tags feed the search index."""
    try:
        listing = await agora_service.create_listing(db, tenant["tenant_id"], **body.model_dump())
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    return ListingResponse(**agora_service.listing_to_dict(listing))


@router.get(
    "/listings",
    response_model=ListingListResponse,
    summary="List listings",
    response_description="Paginated listings with ratings and completion counts.",
)
async def list_listings(
    category: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    seller: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List listings with category/status/seller filters and pagination."""
    rows = await agora_service.list_listings(
        db, tenant["tenant_id"], category, status_filter, limit, offset, seller
    )
    return ListingListResponse(
        listings=[ListingResponse(**agora_service.listing_to_dict(l)) for l in rows],
        total=len(rows),
    )


@router.get(
    "/listings/search",
    summary="Search listings",
    response_description="Relevance-scored matches over title, description, tags, seller.",
)
async def search_listings(
    q: str = Query(..., min_length=1, max_length=256),
    limit: int = Query(50, ge=1, le=200),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Relevance-scored search over ACTIVE listings. Score ties break on
    listing rating — reputation wins when relevance is equal."""
    scored = await agora_service.search_listings(db, tenant["tenant_id"], q, limit)
    return {
        "query": q,
        "results": [
            {"listing": agora_service.listing_to_dict(l), "relevance": rel}
            for l, rel in scored
        ],
        "total": len(scored),
    }


@router.get(
    "/listings/featured",
    response_model=ListingListResponse,
    summary="Featured listings",
    response_description="Curated ACTIVE listings ranked by rating and completions.",
)
async def featured_listings(
    limit: int = Query(10, ge=1, le=50),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The marketplace front shelf — featured listings ranked by rating,
    then by completed orders."""
    rows = await agora_service.featured_listings(db, tenant["tenant_id"], limit)
    return ListingListResponse(
        listings=[ListingResponse(**agora_service.listing_to_dict(l)) for l in rows],
        total=len(rows),
    )


@router.get(
    "/listings/{listing_id}",
    response_model=ListingResponse,
    summary="Listing detail",
    response_description="One listing with views, tags and reputation.",
)
async def get_listing(
    listing_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    listing = await _listing_or_404(db, tenant["tenant_id"], listing_id)
    return ListingResponse(**agora_service.listing_to_dict(listing))


@router.patch(
    "/listings/{listing_id}",
    response_model=ListingResponse,
    summary="Update a listing",
    response_description="The patched listing. DELISTED listings are immutable.",
)
async def update_listing(
    listing_id: str,
    body: ListingUpdateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Patch title/description/price/status/tags/featured. Status accepts
    ACTIVE or PAUSED — delisting goes through DELETE so it is deliberate."""
    listing = await _listing_or_404(db, tenant["tenant_id"], listing_id)
    try:
        updated = await agora_service.update_listing(
            db, listing, **body.model_dump(exclude_none=True)
        )
    except ValueError as exc:
        raise _409(str(exc))
    return ListingResponse(**agora_service.listing_to_dict(updated))


@router.delete(
    "/listings/{listing_id}",
    response_model=ListingResponse,
    summary="Delist a listing",
    response_description="The delisted listing; history and ratings survive.",
)
async def delist_listing(
    listing_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Delist a listing. Orders in flight are unaffected; history, ratings
    and the storefront record all survive — delisting stops new orders only."""
    listing = await _listing_or_404(db, tenant["tenant_id"], listing_id)
    delisted = await agora_service.delist_listing(db, listing)
    return ListingResponse(**agora_service.listing_to_dict(delisted))


@router.post(
    "/listings/{listing_id}/view",
    summary="Record a listing view",
    response_description="The listing with its incremented view counter.",
)
async def record_view(
    listing_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Increment the view counter — the storefront's honest traffic metric
    and the top of the conversion funnel."""
    listing = await _listing_or_404(db, tenant["tenant_id"], listing_id)
    updated = await agora_service.record_listing_view(db, listing)
    return {"listing_id": updated.listing_id, "views": updated.views}


@router.post(
    "/listings/{listing_id}/duplicate",
    response_model=ListingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Duplicate a listing",
    response_description="A fresh ACTIVE clone under the same seller.",
)
async def duplicate_listing(
    listing_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Clone a listing as a fresh draft ("(copy)" suffix, zeroed stats).
    Reputation does not transfer — clones earn their own."""
    listing = await _listing_or_404(db, tenant["tenant_id"], listing_id)
    clone = await agora_service.duplicate_listing(db, listing)
    return ListingResponse(**agora_service.listing_to_dict(clone))


@router.get(
    "/listings/{listing_id}/history",
    summary="Listing track record",
    response_description="Order history + rating history + conversion rate for a listing.",
)
async def listing_history(
    listing_id: str,
    limit: int = Query(50, ge=1, le=200),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The listing's track record: its orders, its ratings, and its
    views→completions conversion percentage."""
    listing = await _listing_or_404(db, tenant["tenant_id"], listing_id)
    return await agora_service.listing_history(db, listing, limit)


@router.post(
    "/listings/{listing_id}/quote",
    response_model=QuoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue a quote",
    response_description="A persisted quote with TTL and fee math.",
)
async def issue_quote(
    listing_id: str,
    body: QuoteRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Issue a persisted price quote (120s TTL). The quote freezes the unit
    price and computes the settlement fee (25 bps, min 0.01) exactly as
    CUSTODIAN will charge it."""
    listing = await _listing_or_404(db, tenant["tenant_id"], listing_id)
    try:
        quote = await agora_service.issue_quote(db, tenant["tenant_id"], listing, body.qty)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    return QuoteResponse(**agora_service.quote_to_dict(quote))


@router.get(
    "/listings/{listing_id}/ratings",
    response_model=RatingListResponse,
    summary="Listing ratings",
    response_description="Ratings for a listing, newest first, with seller responses.",
)
async def listing_ratings(
    listing_id: str,
    limit: int = Query(50, ge=1, le=200),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    listing = await _listing_or_404(db, tenant["tenant_id"], listing_id)
    rows = await agora_service.list_ratings(db, tenant["tenant_id"], listing.listing_id, limit)
    return RatingListResponse(
        ratings=[RatingResponse(**agora_service.rating_to_dict(r)) for r in rows],
        total=len(rows),
    )


@router.get(
    "/listings/{listing_id}/ratings/distribution",
    summary="Rating histogram",
    response_description="1–5 star distribution with seller response rate.",
)
async def rating_distribution(
    listing_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """1–5 star histogram for a listing, plus the seller's response rate —
    reputation texture, not just an average."""
    listing = await _listing_or_404(db, tenant["tenant_id"], listing_id)
    return await agora_service.rating_distribution(db, tenant["tenant_id"], listing.listing_id)


# ─────────────────────────────────────────────────────────────────────────────
# Quotes — persisted price quotes with TTL
# ─────────────────────────────────────────────────────────────────────────────

async def _quote_or_404(db: AsyncSession, tenant_id: str, quote_id: str):
    quote = await agora_service.get_quote(db, tenant_id, quote_id)
    if not quote:
        raise _404("Quote not found")
    return quote


@router.get(
    "/quotes",
    response_model=QuoteListResponse,
    summary="Quote history",
    response_description="Persisted quotes, newest first, optionally filtered by listing.",
)
async def list_quotes(
    listing_id: Optional[str] = Query(None, description="Restrict to one listing"),
    limit: int = Query(100, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Every quote the market has issued — including expired and consumed
    ones, so the pipeline from interest to order is auditable."""
    rows = await agora_service.list_quotes(db, tenant["tenant_id"], listing_id, limit)
    return QuoteListResponse(
        quotes=[QuoteResponse(**agora_service.quote_to_dict(q)) for q in rows],
        total=len(rows),
    )


@router.get(
    "/quotes/expiring",
    summary="Expiring quotes",
    response_description="Unused quotes expiring inside the window, soonest first.",
)
async def expiring_quotes(
    within_seconds: int = Query(60, ge=1, le=120, description="Urgency window"),
    limit: int = Query(50, ge=1, le=200),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The quote panel's urgency lane: quotes still inside their TTL but
    about to lapse. Static route declared before ``/quotes/{quote_id}`` so
    the path-param route never swallows it."""
    return await agora_service.expiring_quotes(
        db, tenant["tenant_id"], within_seconds, limit,
    )


@router.get(
    "/quotes/{quote_id}",
    response_model=QuoteResponse,
    summary="Quote detail",
    response_description="A single persisted quote with TTL and consumption state.",
)
async def get_quote(
    quote_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """One persisted quote with its TTL window and consumption flag —
    expired quotes stay readable so the pipeline record never lies."""
    quote = await _quote_or_404(db, tenant["tenant_id"], quote_id)
    return QuoteResponse(**agora_service.quote_to_dict(quote))


# ─────────────────────────────────────────────────────────────────────────────
# Orders — lifecycle with escrow, timeline, cross-module hooks
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place an order",
    response_description="Order placed; CUSTODIAN escrow hold attached when a buyer wallet is given.",
)
async def place_order(
    body: OrderPlaceRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Place an order against an ACTIVE listing. When ``buyer_wallet`` is
    supplied, CUSTODIAN places an escrow hold for the full total before the
    order is accepted — money moves only on completion. A ``quote_id``
    consumes a persisted quote so the pipeline view stays honest."""
    listing = await _listing_or_404(db, tenant["tenant_id"], body.listing_id)
    try:
        order = await agora_service.place_order(
            db, tenant["tenant_id"], listing,
            buyer=body.buyer, qty=body.qty,
            buyer_wallet=body.buyer_wallet, quote_id=body.quote_id,
        )
    except ValueError as exc:
        raise _409(str(exc))
    return OrderResponse(**agora_service.order_to_dict(order))


@router.get(
    "/orders",
    response_model=OrderListResponse,
    summary="List orders",
    response_description="Orders filtered by status/buyer/seller, paged, newest first.",
)
async def list_orders(
    status_filter: Optional[str] = Query(
        None, alias="status",
        description="PLACED | ACCEPTED | COMPLETED | CANCELLED | DISPUTED",
    ),
    buyer: Optional[str] = Query(None, description="Filter by buyer agent"),
    seller: Optional[str] = Query(None, description="Filter by seller agent"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    rows = await agora_service.list_orders(
        db, tenant["tenant_id"], status_filter, limit, offset, buyer, seller,
    )
    return OrderListResponse(
        orders=[OrderResponse(**agora_service.order_to_dict(o)) for o in rows],
        total=len(rows),
    )


@router.get(
    "/orders/search",
    response_model=OrderListResponse,
    summary="Search orders",
    response_description="Substring match across order id, buyer, seller, and listing id.",
)
async def search_orders(
    q: str = Query(..., min_length=1, description="Search text"),
    limit: int = Query(50, ge=1, le=200),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    rows = await agora_service.search_orders(db, tenant["tenant_id"], q, limit)
    return OrderListResponse(
        orders=[OrderResponse(**agora_service.order_to_dict(o)) for o in rows],
        total=len(rows),
    )


@router.get(
    "/orders/export",
    summary="Export orders",
    response_description="Full order export with GMV manifest and fee schedule (harmos.agora.orders/v1).",
)
async def export_orders(
    limit: int = Query(5000, ge=1, le=50000),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Accounting-grade export: every order plus completed GMV and accrued
    fees in the manifest, with the fee schedule embedded for reconciliation."""
    return await agora_service.export_orders(db, tenant["tenant_id"], limit)


@router.get(
    "/orders/{order_id}",
    response_model=OrderResponse,
    summary="Order detail",
    response_description="A single order with escrow and dispute linkage.",
)
async def get_order(
    order_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """A single order: parties, quantities, pricing, escrow hold id, and
    the VERDICT dispute id when adjudication is in flight."""
    order = await _order_or_404(db, tenant["tenant_id"], order_id)
    return OrderResponse(**agora_service.order_to_dict(order))


@router.get(
    "/orders/{order_id}/timeline",
    response_model=OrderTimelineResponse,
    summary="Order timeline",
    response_description="Every lifecycle event for the order, oldest first.",
)
async def order_timeline(
    order_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """PLACED → ESCROW → ACCEPTED → COMPLETED — the full audit trail with
    actors and details, including settlement notes from CUSTODIAN."""
    order = await _order_or_404(db, tenant["tenant_id"], order_id)
    events = await agora_service.order_timeline(db, order.order_id)
    return OrderTimelineResponse(
        order_id=order.order_id,
        events=[agora_service.event_to_dict(e) for e in events],
        total=len(events),
    )


@router.post(
    "/orders/{order_id}/accept",
    response_model=OrderResponse,
    summary="Accept an order",
    response_description="Seller accepts; order moves PLACED → ACCEPTED.",
)
async def accept_order(
    order_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The seller commits: PLACED → ACCEPTED. The escrow hold stays locked
    until completion settles it or cancellation releases it."""
    order = await _order_or_404(db, tenant["tenant_id"], order_id)
    try:
        order = await agora_service.accept_order(db, order)
    except ValueError as exc:
        raise _409(str(exc))
    return OrderResponse(**agora_service.order_to_dict(order))


@router.post(
    "/orders/{order_id}/complete",
    response_model=OrderResponse,
    summary="Complete an order",
    response_description="Completes the order and settles the escrow hold through CUSTODIAN.",
)
async def complete_order(
    order_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Completion triggers settlement: the escrow hold settles into the
    seller's wallet when one exists, or releases honestly back to the buyer
    when it does not. The settlement note lands on the order timeline."""
    order = await _order_or_404(db, tenant["tenant_id"], order_id)
    try:
        order = await agora_service.complete_order(db, order)
    except ValueError as exc:
        raise _409(str(exc))
    return OrderResponse(**agora_service.order_to_dict(order))


@router.post(
    "/orders/{order_id}/cancel",
    response_model=OrderResponse,
    summary="Cancel an order",
    response_description="Cancels the order and releases any escrow hold.",
)
async def cancel_order(
    order_id: str,
    body: OrderCancelRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    order = await _order_or_404(db, tenant["tenant_id"], order_id)
    try:
        order = await agora_service.cancel_order(db, order, actor=body.actor)
    except ValueError as exc:
        raise _409(str(exc))
    return OrderResponse(**agora_service.order_to_dict(order))


@router.post(
    "/orders/{order_id}/dispute",
    response_model=OrderResponse,
    summary="Escalate to VERDICT",
    response_description="Opens a VERDICT dispute for the order; high-value orders go in at HIGH priority.",
)
async def dispute_order(
    order_id: str,
    body: OrderDisputeRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The cross-module adjudication hook: the order freezes in DISPUTED and
    a VERDICT case opens with the claim. Orders totalling ≥100 HCR enter at
    HIGH priority. The verdict link appears on the order detail."""
    order = await _order_or_404(db, tenant["tenant_id"], order_id)
    try:
        order = await agora_service.escalate_dispute(
            db, order, claim=body.claim, opened_by=body.opened_by,
        )
    except ValueError as exc:
        raise _409(str(exc))
    return OrderResponse(**agora_service.order_to_dict(order))


@router.get(
    "/orders/{order_id}/summary",
    summary="Order dossier",
    response_description="Composite: order + listing snapshot + timeline + rating + escrow state + VERDICT link.",
)
async def order_summary(
    order_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """One round-trip for the order-detail view: the order itself, the
    listing it came from, the full event timeline, the rating when one
    exists, live escrow state from CUSTODIAN, and the VERDICT case link
    when the order is disputed."""
    order = await _order_or_404(db, tenant["tenant_id"], order_id)
    return await agora_service.order_summary(db, tenant["tenant_id"], order)


@router.post(
    "/orders/{order_id}/rate",
    response_model=RatingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Rate an order",
    response_description="Rates a completed order; updates the listing's running average.",
)
async def rate_order(
    order_id: str,
    body: RatingCreateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """One rating per order, completed orders only. The listing's rolling
    average and ratings count update atomically with the rating."""
    order = await _order_or_404(db, tenant["tenant_id"], order_id)
    try:
        rating = await agora_service.rate_order(
            db, order, rater=body.rater, score=body.score, comment=body.comment,
        )
    except ValueError as exc:
        raise _409(str(exc))
    return RatingResponse(**agora_service.rating_to_dict(rating))


@router.get(
    "/orders/{order_id}/rating",
    response_model=RatingResponse,
    summary="Rating for an order",
    response_description="The rating attached to this order, when one exists.",
)
async def order_rating(
    order_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Direct lookup for the rate-flow: returns the order's rating, or 404
    when the order is unrated — the frontend uses that distinction to show
    the rating form versus the already-rated state."""
    order = await _order_or_404(db, tenant["tenant_id"], order_id)
    rating = await agora_service.rating_for_order(db, tenant["tenant_id"], order.order_id)
    if not rating:
        raise _404("Order has no rating")
    return RatingResponse(**agora_service.rating_to_dict(rating))


# ─────────────────────────────────────────────────────────────────────────────
# Ratings — reputation detail and the seller's side of the dialogue
# ─────────────────────────────────────────────────────────────────────────────

async def _rating_or_404(db: AsyncSession, tenant_id: str, rating_id: str):
    rating = await agora_service.get_rating(db, tenant_id, rating_id)
    if not rating:
        raise _404("Rating not found")
    return rating


@router.get(
    "/ratings/{rating_id}",
    response_model=RatingResponse,
    summary="Rating detail",
    response_description="A single rating with the seller's response when present.",
)
async def get_rating(
    rating_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """One rating in full — score, comment, and the seller's public
    response with its timestamp when the dialogue has happened."""
    rating = await _rating_or_404(db, tenant["tenant_id"], rating_id)
    return RatingResponse(**agora_service.rating_to_dict(rating))


@router.post(
    "/ratings/{rating_id}/respond",
    response_model=RatingResponse,
    summary="Respond to a rating",
    response_description="Attaches the seller's public response; one response per rating.",
)
async def respond_to_rating(
    rating_id: str,
    body: RatingRespondRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Reputation is a dialogue — the seller gets exactly one public response,
    stamped with ``responded_at`` and shown alongside the rating everywhere."""
    rating = await _rating_or_404(db, tenant["tenant_id"], rating_id)
    try:
        rating = await agora_service.respond_to_rating(
            db, rating, responder=body.responder, response=body.response,
        )
    except ValueError as exc:
        raise _409(str(exc))
    return RatingResponse(**agora_service.rating_to_dict(rating))


# ─────────────────────────────────────────────────────────────────────────────
# Agents — storefronts, buyer footprints, the GMV leaderboard
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/agents/{name}",
    summary="Seller storefront",
    response_description="Storefront profile: active listings, track record, rating, GMV.",
)
async def agent_profile(
    name: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """An agent's public storefront: their live listings, completed-order
    track record, average rating, and lifetime GMV as a seller."""
    return await agora_service.agent_profile(db, tenant["tenant_id"], name)


@router.get(
    "/buyers/{name}",
    summary="Buyer footprint",
    response_description="Buyer-side profile: orders placed, spend, dispute rate.",
)
async def buyer_profile(
    name: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The other side of the market: what this agent buys, how much it has
    spent, and how often its orders end in dispute."""
    return await agora_service.buyer_profile(db, tenant["tenant_id"], name)


@router.get(
    "/leaderboard",
    summary="GMV leaderboard",
    response_description="Agents ranked by completed GMV with order counts and ratings.",
)
async def leaderboard(
    limit: int = Query(20, ge=1, le=100),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The marketplace's public ranking — sellers ordered by completed gross
    merchandise value, with order volume and reputation attached."""
    return await agora_service.leaderboard(db, tenant["tenant_id"], limit)


@router.get(
    "/leaderboard/buyers",
    summary="Buyer leaderboard",
    response_description="Buyers ranked by completed spend with order and dispute counts.",
)
async def buyer_leaderboard(
    limit: int = Query(20, ge=1, le=100),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The demand side of the ranking: buyers ordered by completed spend
    (order total plus fees), with order volume and dispute counts — the
    agents the market's sellers compete to serve."""
    return await agora_service.buyer_leaderboard(db, tenant["tenant_id"], limit)


# ─────────────────────────────────────────────────────────────────────────────
# Market — categories, disputes, the order book, the funnel, the pulse
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/categories",
    summary="Category registry",
    response_description="Every listing category with listing/order aggregates.",
)
async def categories(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The market's shape: per-category listing counts, active share, and
    completed-order volume — where supply and demand actually sit."""
    return await agora_service.category_stats(db, tenant["tenant_id"])


@router.get(
    "/disputes",
    summary="Orders in dispute",
    response_description="DISPUTED orders with their VERDICT dispute ids and links.",
)
async def market_disputes(
    limit: int = Query(100, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The market's adjudication queue: every order frozen in DISPUTED with
    a direct link into the VERDICT case deciding it."""
    return {
        "disputes": await agora_service.disputed_orders(db, tenant["tenant_id"], limit),
    }


@router.get(
    "/book",
    summary="Order-book snapshot",
    response_description="Live buy/sell lanes with medians and spread.",
)
async def order_book(
    limit: int = Query(20, ge=1, le=100),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """A market-microstructure view: in-flight order totals as the buy lane,
    active listing asks as the sell lane, with medians and the spread
    between them."""
    return await agora_service.order_book_snapshot(db, tenant["tenant_id"], limit)


@router.get(
    "/funnel",
    summary="Conversion funnel",
    response_description="Views → quotes → orders → completion with stage conversion rates.",
)
async def funnel(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Where demand leaks: listing views, quotes issued, orders placed, and
    orders completed, with the conversion percentage at every stage."""
    return await agora_service.conversion_funnel(db, tenant["tenant_id"])


@router.get(
    "/activity",
    summary="Market pulse",
    response_description="Recent order events across the marketplace with order context.",
)
async def activity(
    limit: int = Query(50, ge=1, le=200),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The live ticker: latest lifecycle events from every order in the
    market — placements, escrows, completions, disputes — newest first,
    with a kind-mix summary for the period covered."""
    return await agora_service.recent_activity(db, tenant["tenant_id"], limit)


@router.get(
    "/overview",
    summary="Market overview",
    response_description="Dashboard composite: headline stats, spread, top categories, pulse slice.",
)
async def market_overview(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The AGORA module's landing payload — headline stats, the current
    spread and medians, the five strongest categories by GMV, and the ten
    most recent pulse events, all in a single round-trip."""
    return await agora_service.market_overview(db, tenant["tenant_id"])


# ─────────────────────────────────────────────────────────────────────────────
# Stats — headlines, GMV series, fees, the quote pipeline
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/stats/summary",
    response_model=AgoraStatsResponse,
    summary="Marketplace stats",
    response_description="Headline stats: listings, orders, GMV, fees, ratings, agents.",
)
async def stats_summary(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    return AgoraStatsResponse(**await agora_service.stats(db, tenant["tenant_id"]))


@router.get(
    "/stats/gmv",
    summary="GMV timeseries",
    response_description="Daily GMV and completed-order counts for charting.",
)
async def stats_gmv(
    days: int = Query(14, ge=1, le=90),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Daily buckets of completed GMV and order counts — the marketplace's
    revenue curve, ready to chart."""
    return await agora_service.gmv_timeseries(db, tenant["tenant_id"], days)


@router.get(
    "/stats/fees",
    summary="Fee aggregates",
    response_description="Marketplace fee totals, averages, and the active fee schedule.",
)
async def stats_fees(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """What the market itself earned: fee totals and averages over completed
    orders, with the schedule that produced them."""
    return await agora_service.fee_stats(db, tenant["tenant_id"])


@router.get(
    "/stats/quotes",
    summary="Quote pipeline stats",
    response_description="Quote issuance, consumption, and expiry aggregates.",
)
async def stats_quotes(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The top of the order pipeline: how many quotes were issued, how many
    were consumed into orders, and how many expired unused."""
    return await agora_service.quote_stats(db, tenant["tenant_id"])
