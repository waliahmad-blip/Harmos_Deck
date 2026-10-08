# -*- coding: utf-8 -*-
"""Harmos API v1 — HERALD Schemas (Announcement & Notification Plane)
USPTO Patent #63/915,788

Contracts for broadcasts, subscriptions, the webhook registry, delivery
tracking with dead-lettering, templates, digests and stats.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

HeraldChannel = Literal["SYSTEM", "VERDICT", "CUSTODY", "AGORA", "SENTINEL", "OPS"]
HeraldSeverity = Literal["INFO", "WARN", "CRITICAL"]
SubscriptionKind = Literal["WEBHOOK", "CHANNEL"]


# ── Broadcasts ───────────────────────────────────────────────────────────────

class BroadcastPublishRequest(BaseModel):
    channel: HeraldChannel = "SYSTEM"
    severity: HeraldSeverity = "INFO"
    title: str = Field(..., min_length=1, max_length=256)
    body: str = Field(..., min_length=1, max_length=8000)
    publisher: str = Field("operator", max_length=128)


class BroadcastScheduleRequest(BroadcastPublishRequest):
    scheduled_for: str = Field(..., min_length=10, max_length=40)


class BroadcastResponse(BaseModel):
    broadcast_id: str
    published_at: str
    channel: str
    severity: str
    title: str
    body: str
    publisher: str
    status: str = "PUBLISHED"
    scheduled_for: Optional[str] = None
    template_id: Optional[str] = None
    deliveries: int


class BroadcastListResponse(BaseModel):
    broadcasts: List[BroadcastResponse]
    total: int


# ── Subscriptions ────────────────────────────────────────────────────────────

class SubscriptionCreateRequest(BaseModel):
    subscriber: str = Field(..., min_length=1, max_length=128)
    kind: SubscriptionKind = "CHANNEL"
    target: str = Field(..., min_length=1, max_length=512)
    channels: List[str] = Field(default_factory=lambda: ["*"])


class SubscriptionUpdateRequest(BaseModel):
    target: Optional[str] = Field(None, min_length=1, max_length=512)
    channels: Optional[List[str]] = None


class SubscriptionResponse(BaseModel):
    sub_id: str
    subscriber: str
    kind: str
    target: str
    channels: List[str]
    active: bool
    paused: bool = False
    deliveries_total: int = 0
    failures_total: int = 0
    created_at: str
    updated_at: str = ""


class SubscriptionListResponse(BaseModel):
    subscriptions: List[SubscriptionResponse]
    total: int


# ── Webhook registry ─────────────────────────────────────────────────────────

class WebhookRegisterRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=512)
    label: str = Field("", max_length=128)


class WebhookResponse(BaseModel):
    webhook_id: str
    url: str
    label: str
    secret: str
    active: bool
    created_at: str
    rotated_at: Optional[str] = None


class WebhookListResponse(BaseModel):
    webhooks: List[WebhookResponse]
    total: int


# ── Deliveries ───────────────────────────────────────────────────────────────

class DeliveryResponse(BaseModel):
    delivery_id: str
    broadcast_id: str
    sub_id: str
    status: str
    attempts: int
    latency_ms: float
    last_error: Optional[str] = None
    dead_lettered: bool = False
    delivered_at: Optional[str] = None


class DeliveryListResponse(BaseModel):
    deliveries: List[DeliveryResponse]
    total: int


# ── Templates ────────────────────────────────────────────────────────────────

class TemplateCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    channel: HeraldChannel = "SYSTEM"
    severity: HeraldSeverity = "INFO"
    title_template: str = Field(..., min_length=1, max_length=256)
    body_template: str = Field(..., min_length=1, max_length=8000)


class TemplatePublishRequest(BaseModel):
    variables: Dict[str, Any] = {}
    publisher: str = Field("operator", max_length=128)


class TemplatePreviewRequest(BaseModel):
    variables: Dict[str, Any] = {}


class TemplateResponse(BaseModel):
    template_id: str
    name: str
    channel: str
    severity: str
    title_template: str
    body_template: str
    variables: List[str] = []
    uses: int
    created_at: str


class TemplateListResponse(BaseModel):
    templates: List[TemplateResponse]
    total: int


# ── Digest & stats ───────────────────────────────────────────────────────────

class DigestEntry(BaseModel):
    channel: str
    severity: str
    broadcasts: int
    latest_title: str
    latest_at: str


class DigestResponse(BaseModel):
    window_hours: int
    entries: List[DigestEntry]
    total_broadcasts: int


class HeraldStatsResponse(BaseModel):
    broadcasts_total: int
    broadcasts_scheduled: int = 0
    subscriptions_active: int
    subscriptions_paused: int = 0
    deliveries_pending: int
    deliveries_delivered: int
    deliveries_failed: int
    deliveries_dead_lettered: int = 0
    delivery_rate: float
    avg_latency_ms: float
    egress_mode: str = "SIMULATED"
