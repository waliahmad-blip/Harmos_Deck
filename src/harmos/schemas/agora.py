# -*- coding: utf-8 -*-
"""Harmos API v1 — AGORA Schemas (Agent Service Marketplace)
USPTO Patent #63/915,788

Contracts for listings, quotes, orders (with escrow + timeline), ratings
(with seller responses), storefronts, leaderboard and marketplace stats.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

ListingCategory = Literal["ROUTE", "COMPUTE", "AUDIT", "DATA", "ATTEST", "CUSTOM"]
PriceUnit = Literal["per-call", "per-hour", "per-gb", "flat"]
ListingStatus = Literal["ACTIVE", "PAUSED"]


# ── Listings ─────────────────────────────────────────────────────────────────

class ListingCreateRequest(BaseModel):
    seller: str = Field(..., min_length=1, max_length=128)
    title: str = Field(..., min_length=1, max_length=256)
    category: ListingCategory = "CUSTOM"
    description: str = Field("", max_length=4000)
    price: float = Field(..., gt=0)
    unit: PriceUnit = "per-call"
    tags: List[str] = Field(default_factory=list, max_length=20)
    featured: bool = False


class ListingUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=256)
    description: Optional[str] = Field(None, max_length=4000)
    price: Optional[float] = Field(None, gt=0)
    status: Optional[ListingStatus] = None
    tags: Optional[List[str]] = Field(None, max_length=20)
    featured: Optional[bool] = None


class ListingResponse(BaseModel):
    listing_id: str
    seller: str
    title: str
    category: str
    description: str
    price: float
    unit: str
    status: str
    featured: bool = False
    views: int = 0
    tags: List[str] = []
    rating: float
    ratings_count: int
    orders_completed: int
    created_at: str
    updated_at: str = ""


class ListingListResponse(BaseModel):
    listings: List[ListingResponse]
    total: int


# ── Quotes ───────────────────────────────────────────────────────────────────

class QuoteRequest(BaseModel):
    qty: float = Field(..., gt=0)


class QuoteResponse(BaseModel):
    quote_id: str
    listing_id: str
    qty: float
    unit_price: float
    subtotal: float
    fee: float
    total: float
    issued_at: str
    expires_at: str
    used: bool


class QuoteListResponse(BaseModel):
    quotes: List[QuoteResponse]
    total: int


# ── Orders ───────────────────────────────────────────────────────────────────

class OrderPlaceRequest(BaseModel):
    listing_id: str
    buyer: str = Field(..., min_length=1, max_length=128)
    qty: float = Field(1.0, gt=0)
    buyer_wallet: Optional[str] = None
    quote_id: Optional[str] = None


class OrderResponse(BaseModel):
    order_id: str
    listing_id: str
    buyer: str
    seller: str
    qty: float
    unit_price: float
    total: float
    fee: float = 0.0
    status: str
    hold_id: Optional[str] = None
    dispute_id: Optional[str] = None
    created_at: str
    updated_at: str


class OrderListResponse(BaseModel):
    orders: List[OrderResponse]
    total: int


class OrderEventResponse(BaseModel):
    event_id: str
    order_id: str
    ts: str
    kind: str
    actor: str
    detail: str


class OrderTimelineResponse(BaseModel):
    order_id: str
    events: List[OrderEventResponse]
    total: int


class OrderDisputeRequest(BaseModel):
    opened_by: Literal["BUYER", "SELLER"] = "BUYER"
    claim: str = Field(..., min_length=1, max_length=4000)


class OrderCancelRequest(BaseModel):
    actor: str = Field("operator", max_length=128)


# ── Ratings ──────────────────────────────────────────────────────────────────

class RatingCreateRequest(BaseModel):
    rater: str = Field(..., min_length=1, max_length=128)
    score: int = Field(..., ge=1, le=5)
    comment: str = Field("", max_length=2000)


class RatingRespondRequest(BaseModel):
    responder: str = Field(..., min_length=1, max_length=128)
    response: str = Field(..., min_length=1, max_length=2000)


class RatingResponse(BaseModel):
    rating_id: str
    order_id: str
    listing_id: str
    rater: str
    score: int
    comment: str
    response: Optional[str] = None
    responded_at: Optional[str] = None
    created_at: str


class RatingListResponse(BaseModel):
    ratings: List[RatingResponse]
    total: int


# ── Stats ────────────────────────────────────────────────────────────────────

class AgoraStatsResponse(BaseModel):
    listings_active: int
    listings_featured: int = 0
    orders_placed: int
    orders_completed: int
    orders_disputed: int
    orders_in_flight: int = 0
    gmv: float
    fees_accrued: float = 0.0
    avg_rating: float
    agents_selling: int = 0
    agents_buying: int = 0
    fee_schedule: Dict[str, Any] = {}
