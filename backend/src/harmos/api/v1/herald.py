# -*- coding: utf-8 -*-
"""Harmos API v1 — HERALD Router (Announcement & Notification Plane)
USPTO Patent #63/915,788

Egress honesty: webhook deliveries are SIMULATED (no live HTTP in Phase 3).
Every record shape is final so the Phase 4 dispatcher drops in cleanly.

Endpoints (45):
  ── Broadcasts ──────────────────────────────────────────────────────────
  POST   /herald/broadcasts                     publish + fan out
  GET    /herald/broadcasts                     list (channel/severity/status, paged)
  GET    /herald/broadcasts/search              title/body search
  POST   /herald/broadcasts/schedule            persist for later fan-out
  POST   /herald/broadcasts/run-scheduled       fan out everything due
  GET    /herald/broadcasts/{id}                broadcast detail
  GET    /herald/broadcasts/{id}/report         per-broadcast delivery report
  POST   /herald/broadcasts/{id}/cancel         cancel a scheduled broadcast
  POST   /herald/broadcasts/{id}/republish      re-publish a cancelled one
  ── Subscriptions ───────────────────────────────────────────────────────
  POST   /herald/subscriptions                  subscribe (webhook|channel)
  GET    /herald/subscriptions                  list subscriptions
  GET    /herald/subscriptions/{id}             subscription detail
  PATCH  /herald/subscriptions/{id}             update target/channels
  POST   /herald/subscriptions/{id}/pause       pause fan-out to this sub
  POST   /herald/subscriptions/{id}/resume      resume
  DELETE /herald/subscriptions/{id}             deactivate
  GET    /herald/subscriptions/{id}/deliveries  per-sub delivery log
  GET    /herald/subscriptions/{id}/health      health card + failure rate
  ── Webhook registry ────────────────────────────────────────────────────
  POST   /herald/webhooks                       register endpoint (+ secret)
  GET    /herald/webhooks                       list (secrets masked)
  POST   /herald/webhooks/test                  test a subscription target
  POST   /herald/webhooks/{id}/test             signed synthetic test
  POST   /herald/webhooks/{id}/rotate-secret    rotate signing secret
  DELETE /herald/webhooks/{id}                  deactivate endpoint
  ── Deliveries ──────────────────────────────────────────────────────────
  GET    /herald/deliveries                     delivery ledger (status, paged)
  GET    /herald/deliveries/dead-letter         the dead-letter queue
  POST   /herald/deliveries/batch-retry         retry all failed
  POST   /herald/deliveries/purge-dead          purge dead-letter queue
  GET    /herald/deliveries/{id}                delivery detail + context
  POST   /herald/deliveries/{id}/retry          retry one failed delivery
  ── Templates ───────────────────────────────────────────────────────────
  POST   /herald/templates                      create a template
  GET    /herald/templates                      list templates
  POST   /herald/templates/preview              render without publishing
  POST   /herald/templates/{id}/publish         publish from template
  DELETE /herald/templates/{id}                 delete a template
  ── Digests & stats ─────────────────────────────────────────────────────
  GET    /herald/digest                         per-channel digest (windowed)
  GET    /herald/digest/{channel}               single-channel digest
  GET    /herald/critical                       WARN/CRITICAL attention feed
  GET    /herald/channels                       channel registry
  GET    /herald/stats/summary                  herald stats headline
  GET    /herald/stats/channels                 per-channel aggregates
  GET    /herald/stats/latency                  delivery latency percentiles
  GET    /herald/stats/publishers               per-publisher aggregates
  GET    /herald/stats/hourly                   broadcasts per hour
  GET    /herald/stats/severity                 severity mix per day
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.deps import get_current_tenant, get_db
from harmos.schemas.herald import (
    BroadcastListResponse,
    BroadcastPublishRequest,
    BroadcastResponse,
    BroadcastScheduleRequest,
    DeliveryListResponse,
    DeliveryResponse,
    DigestResponse,
    HeraldStatsResponse,
    SubscriptionCreateRequest,
    SubscriptionListResponse,
    SubscriptionResponse,
    SubscriptionUpdateRequest,
    TemplateCreateRequest,
    TemplateListResponse,
    TemplatePreviewRequest,
    TemplatePublishRequest,
    TemplateResponse,
    WebhookListResponse,
    WebhookRegisterRequest,
    WebhookResponse,
)
from harmos.services import herald_service

router = APIRouter(prefix="/herald", tags=["Herald"])


def _404(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def _409(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


async def _sub_or_404(db: AsyncSession, tenant_id: str, sub_id: str):
    sub = await herald_service.get_subscription(db, tenant_id, sub_id)
    if not sub:
        raise _404("Subscription not found")
    return sub


async def _broadcast_or_404(db: AsyncSession, tenant_id: str, broadcast_id: str):
    broadcast = await herald_service.get_broadcast(db, tenant_id, broadcast_id)
    if not broadcast:
        raise _404("Broadcast not found")
    return broadcast


# ─────────────────────────────────────────────────────────────────────────────
# Broadcasts — publish, schedule, cancel, search
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/broadcasts",
    response_model=BroadcastResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Publish a broadcast",
    response_description="The broadcast with fan-out delivery count.",
)
async def publish_broadcast(
    body: BroadcastPublishRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Publish a broadcast and fan out tracked deliveries to every active,
    unpaused subscription whose channel filter matches ("*" is wildcard)."""
    broadcast = await herald_service.publish_broadcast(
        db, tenant["tenant_id"], **body.model_dump()
    )
    return BroadcastResponse(**herald_service.broadcast_to_dict(broadcast))


@router.get(
    "/broadcasts",
    response_model=BroadcastListResponse,
    summary="List broadcasts",
    response_description="Paginated broadcasts filterable by channel, severity, status.",
)
async def list_broadcasts(
    channel: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List broadcasts, newest first.

    Filters stack: channel (SYSTEM/VERDICT/CUSTODY/AGORA/SENTINEL/OPS),
    severity (INFO/WARN/CRITICAL) and status (PUBLISHED/SCHEDULED/CANCELLED).
    The broadcast log panel drives its channel chips from this endpoint.
    """
    rows = await herald_service.list_broadcasts(
        db, tenant["tenant_id"], channel, limit, severity, status_filter, offset
    )
    return BroadcastListResponse(
        broadcasts=[BroadcastResponse(**herald_service.broadcast_to_dict(b)) for b in rows],
        total=len(rows),
    )


@router.get(
    "/broadcasts/search",
    summary="Search broadcasts",
    response_description="Broadcasts matching the query in title, body or id.",
)
async def search_broadcasts(
    q: str = Query(..., min_length=1, max_length=256),
    limit: int = Query(50, ge=1, le=200),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    rows = await herald_service.search_broadcasts(db, tenant["tenant_id"], q, limit)
    return {
        "query": q,
        "broadcasts": [herald_service.broadcast_to_dict(b) for b in rows],
        "total": len(rows),
    }


@router.post(
    "/broadcasts/schedule",
    response_model=BroadcastResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule a broadcast",
    response_description="The persisted SCHEDULED broadcast.",
)
async def schedule_broadcast(
    body: BroadcastScheduleRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Persist a broadcast for future fan-out. Nothing delivers until
    /broadcasts/run-scheduled fires it after its time arrives."""
    data = body.model_dump()
    scheduled_for = data.pop("scheduled_for")
    try:
        broadcast = await herald_service.schedule_broadcast(
            db, tenant["tenant_id"], scheduled_for=scheduled_for, **data
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    return BroadcastResponse(**herald_service.broadcast_to_dict(broadcast))


@router.post(
    "/broadcasts/run-scheduled",
    summary="Run due scheduled broadcasts",
    response_description="Which scheduled broadcasts fanned out in this sweep.",
)
async def run_scheduled(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Fan out every SCHEDULED broadcast whose time has arrived.

    Operator- or cron-triggered in Phase 3; an internal scheduler lands in
    Phase 4. Each fired broadcast transitions SCHEDULED → PUBLISHED and
    runs the full fan-out path, exactly as if published manually.
    """
    return await herald_service.run_scheduled(db, tenant["tenant_id"])


@router.get(
    "/broadcasts/{broadcast_id}",
    response_model=BroadcastResponse,
    summary="Broadcast detail",
    response_description="One broadcast with its delivery count.",
)
async def get_broadcast(
    broadcast_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """One broadcast with its fan-out delivery count and lifecycle status
    (PUBLISHED / SCHEDULED / CANCELLED). For per-subscriber delivery detail,
    use /broadcasts/{id}/report."""
    broadcast = await _broadcast_or_404(db, tenant["tenant_id"], broadcast_id)
    return BroadcastResponse(**herald_service.broadcast_to_dict(broadcast))


@router.get(
    "/broadcasts/{broadcast_id}/report",
    summary="Broadcast delivery report",
    response_description="Every delivery for this broadcast with latency percentiles.",
)
async def broadcast_report(
    broadcast_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Per-broadcast delivery breakdown — who got it, who failed, p50/p99."""
    broadcast = await _broadcast_or_404(db, tenant["tenant_id"], broadcast_id)
    return await herald_service.broadcast_delivery_report(db, broadcast)


@router.post(
    "/broadcasts/{broadcast_id}/cancel",
    response_model=BroadcastResponse,
    summary="Cancel a scheduled broadcast",
    response_description="The cancelled broadcast. Published broadcasts are final.",
)
async def cancel_broadcast(
    broadcast_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    broadcast = await _broadcast_or_404(db, tenant["tenant_id"], broadcast_id)
    try:
        cancelled = await herald_service.cancel_broadcast(db, broadcast)
    except ValueError as exc:
        raise _409(str(exc))
    return BroadcastResponse(**herald_service.broadcast_to_dict(cancelled))


@router.post(
    "/broadcasts/{broadcast_id}/republish",
    response_model=BroadcastResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Republish a cancelled broadcast",
    response_description="A fresh PUBLISHED broadcast with the same content, fanned out now.",
)
async def republish_broadcast(
    broadcast_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Republish a CANCELLED broadcast as a fresh broadcast. Published
    broadcasts refuse — subscribers must never see silent duplicates."""
    broadcast = await _broadcast_or_404(db, tenant["tenant_id"], broadcast_id)
    try:
        fresh = await herald_service.republish_broadcast(db, broadcast)
    except ValueError as exc:
        raise _409(str(exc))
    return BroadcastResponse(**herald_service.broadcast_to_dict(fresh))


# ─────────────────────────────────────────────────────────────────────────────
# Subscriptions — lifecycle
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/subscriptions",
    response_model=SubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a subscription",
    response_description="The new subscription; fan-out starts on the next matching broadcast.",
)
async def create_subscription(
    body: SubscriptionCreateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Subscribe a target to channels. kind=CHANNEL delivers in-process;
    kind=WEBHOOK records simulated egress (no live HTTP in Phase 3).
    channels=["*"] subscribes to everything."""
    sub = await herald_service.create_subscription(db, tenant["tenant_id"], **body.model_dump())
    return SubscriptionResponse(**herald_service.subscription_to_dict(sub))


@router.get(
    "/subscriptions",
    response_model=SubscriptionListResponse,
    summary="List subscriptions",
    response_description="All subscriptions with delivery/failure counters.",
)
async def list_subscriptions(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """All subscriptions with lifetime delivery/failure counters and pause
    state — the dispatch-web hero reads this to place its spoke nodes."""
    subs = await herald_service.list_subscriptions(db, tenant["tenant_id"], limit, offset)
    return SubscriptionListResponse(
        subscriptions=[SubscriptionResponse(**herald_service.subscription_to_dict(s)) for s in subs],
        total=len(subs),
    )


@router.get(
    "/subscriptions/{sub_id}",
    response_model=SubscriptionResponse,
    summary="Subscription detail",
    response_description="One subscription with counters and pause state.",
)
async def get_subscription(
    sub_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """One subscription with its lifetime delivery/failure counters and its
    current pause state — the row the subscription editor binds to.

    deliveries_total counts every fan-out attempt; failures_total counts
    simulated egress failures. failure_rate is derivable from the two.
    """
    sub = await _sub_or_404(db, tenant["tenant_id"], sub_id)
    return SubscriptionResponse(**herald_service.subscription_to_dict(sub))


@router.patch(
    "/subscriptions/{sub_id}",
    response_model=SubscriptionResponse,
    summary="Update a subscription",
    response_description="The subscription with updated target/channels.",
)
async def update_subscription(
    sub_id: str,
    body: SubscriptionUpdateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Update the target and/or channel filter of a subscription."""
    sub = await _sub_or_404(db, tenant["tenant_id"], sub_id)
    updated = await herald_service.update_subscription(
        db, sub, target=body.target, channels=body.channels
    )
    return SubscriptionResponse(**herald_service.subscription_to_dict(updated))


@router.post(
    "/subscriptions/{sub_id}/pause",
    response_model=SubscriptionResponse,
    summary="Pause a subscription",
    response_description="The paused subscription — registered but skipped by fan-out.",
)
async def pause_subscription(
    sub_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Pause a subscription: stays registered, receives nothing, resumable.

    Pausing is the operator circuit-breaker for a noisy or misbehaving
    target — the subscription row and its full delivery history survive,
    and /resume restores fan-out instantly.
    """
    sub = await _sub_or_404(db, tenant["tenant_id"], sub_id)
    return SubscriptionResponse(**herald_service.subscription_to_dict(
        await herald_service.pause_subscription(db, sub)
    ))


@router.post(
    "/subscriptions/{sub_id}/resume",
    response_model=SubscriptionResponse,
    summary="Resume a subscription",
    response_description="The subscription receiving fan-out again.",
)
async def resume_subscription(
    sub_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    sub = await _sub_or_404(db, tenant["tenant_id"], sub_id)
    return SubscriptionResponse(**herald_service.subscription_to_dict(
        await herald_service.resume_subscription(db, sub)
    ))


@router.delete(
    "/subscriptions/{sub_id}",
    response_model=SubscriptionResponse,
    summary="Deactivate a subscription",
    response_description="The deactivated subscription; delivery history is kept.",
)
async def delete_subscription(
    sub_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Deactivate a subscription. Delivery history is kept — deactivation
    stops future fan-out, it does not erase the past."""
    sub = await _sub_or_404(db, tenant["tenant_id"], sub_id)
    return SubscriptionResponse(**herald_service.subscription_to_dict(
        await herald_service.deactivate_subscription(db, sub)
    ))


@router.get(
    "/subscriptions/{sub_id}/deliveries",
    response_model=DeliveryListResponse,
    summary="Subscription delivery log",
    response_description="Recent deliveries for one subscription.",
)
async def subscription_deliveries(
    sub_id: str,
    limit: int = Query(100, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Per-subscription delivery log — the per-target view of the delivery
    ledger, newest first, with attempts and latency per row."""
    sub = await _sub_or_404(db, tenant["tenant_id"], sub_id)
    rows = await herald_service.subscription_deliveries(db, tenant["tenant_id"], sub.sub_id, limit)
    return DeliveryListResponse(
        deliveries=[DeliveryResponse(**herald_service.delivery_to_dict(d)) for d in rows],
        total=len(rows),
    )


@router.get(
    "/subscriptions/{sub_id}/health",
    summary="Subscription health",
    response_description="Health card: failure rate, recent failures, health verdict.",
)
async def subscription_health(
    sub_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """HEALTHY / DEGRADED / PAUSED / INACTIVE from live failure rates.

    DEGRADED triggers above 20% lifetime failure rate — the dispatch-web
    hero paints degraded spokes amber from this verdict.
    """
    sub = await _sub_or_404(db, tenant["tenant_id"], sub_id)
    return await herald_service.subscriber_health(db, sub)


# ─────────────────────────────────────────────────────────────────────────────
# Webhook registry — managed egress endpoints (egress SIMULATED)
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/webhooks",
    status_code=status.HTTP_201_CREATED,
    summary="Register a webhook endpoint",
    response_description="The endpoint with its signing secret — shown in full ONCE here.",
)
async def register_webhook(
    body: WebhookRegisterRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Register an outbound webhook endpoint. The signing secret is returned
    in full only in this response — list views mask it. Egress is SIMULATED
    until Phase 4, but the secret and rotation flow are real today."""
    try:
        hook = await herald_service.register_webhook(db, tenant["tenant_id"], **body.model_dump())
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    return herald_service.webhook_to_dict(hook, reveal_secret=True)


@router.get(
    "/webhooks",
    response_model=WebhookListResponse,
    summary="List webhook endpoints",
    response_description="Registered endpoints with masked secrets.",
)
async def list_webhooks(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """All registered webhook endpoints. Secrets are masked (last 6 chars
    only) — the full secret is shown once at registration and once at
    rotation, never in list views."""
    hooks = await herald_service.list_webhooks(db, tenant["tenant_id"])
    return WebhookListResponse(
        webhooks=[WebhookResponse(**herald_service.webhook_to_dict(h)) for h in hooks],
        total=len(hooks),
    )


@router.post(
    "/webhooks/test",
    summary="Test a subscription target",
    response_description="A synthetic tracked delivery at one subscription.",
)
async def test_webhook(
    sub_id: str = Query(...),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Fire a synthetic test delivery at one subscription (simulated egress).

    The delivery row is real — it lands in the ledger with TEST as its
    broadcast_id, so the retry path and latency stats see it like any
    other delivery.
    """
    sub = await _sub_or_404(db, tenant["tenant_id"], sub_id)
    delivery = await herald_service.test_webhook(db, sub)
    return herald_service.delivery_to_dict(delivery)


@router.post(
    "/webhooks/{webhook_id}/test",
    summary="Signed synthetic test",
    response_description="The exact payload + HMAC signature the Phase 4 dispatcher will send.",
)
async def test_webhook_endpoint(
    webhook_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Compute the real signature (HMAC-SHA256 with the endpoint secret)
    over a synthetic payload. No live HTTP call is made — but the signature
    is genuine, so endpoint owners can verify their receiver logic today."""
    hook = await herald_service.get_webhook(db, tenant["tenant_id"], webhook_id)
    if not hook:
        raise _404("Webhook not found")
    return await herald_service.test_webhook_endpoint(db, hook)


@router.post(
    "/webhooks/{webhook_id}/rotate-secret",
    summary="Rotate a webhook secret",
    response_description="The endpoint with its NEW secret in full — old secret is dead.",
)
async def rotate_webhook_secret(
    webhook_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Rotate the signing secret. The old secret dies immediately; the new
    one is shown in full only in this response."""
    hook = await herald_service.get_webhook(db, tenant["tenant_id"], webhook_id)
    if not hook:
        raise _404("Webhook not found")
    rotated = await herald_service.rotate_webhook_secret(db, hook)
    return herald_service.webhook_to_dict(rotated, reveal_secret=True)


@router.delete(
    "/webhooks/{webhook_id}",
    summary="Deactivate a webhook endpoint",
    response_description="The deactivated endpoint.",
)
async def delete_webhook(
    webhook_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Deactivate a webhook endpoint (soft delete — the row stays for audit,
    active flips false, fan-out ignores it from this point on)."""
    hook = await herald_service.get_webhook(db, tenant["tenant_id"], webhook_id)
    if not hook:
        raise _404("Webhook not found")
    await herald_service.delete_webhook(db, hook)
    return herald_service.webhook_to_dict(hook)


# ─────────────────────────────────────────────────────────────────────────────
# Deliveries — ledger, retry, dead-letter
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/deliveries",
    response_model=DeliveryListResponse,
    summary="Delivery ledger",
    response_description="Every delivery attempt, filterable by status, paginated.",
)
async def list_deliveries(
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The delivery ledger: every attempt across every subscription.

    Status filter takes PENDING / DELIVERED / FAILED. Dead-lettered rows
    carry dead_lettered=true and are also listed by /deliveries/dead-letter.
    """
    rows = await herald_service.list_deliveries(db, tenant["tenant_id"], status_filter, limit, offset)
    return DeliveryListResponse(
        deliveries=[DeliveryResponse(**herald_service.delivery_to_dict(d)) for d in rows],
        total=len(rows),
    )


@router.get(
    "/deliveries/dead-letter",
    response_model=DeliveryListResponse,
    summary="Dead-letter queue",
    response_description="Deliveries that exhausted retries and dead-lettered.",
)
async def dead_letters(
    limit: int = Query(100, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The dead-letter queue: deliveries that failed MAX_ATTEMPTS times.
    Inspectable and purgeable — never silently dropped."""
    rows = await herald_service.dead_letters(db, tenant["tenant_id"], limit)
    return DeliveryListResponse(
        deliveries=[DeliveryResponse(**herald_service.delivery_to_dict(d)) for d in rows],
        total=len(rows),
    )


@router.post(
    "/deliveries/batch-retry",
    summary="Retry all failed deliveries",
    response_description="Retried ids and newly dead-lettered ids.",
)
async def batch_retry(
    limit: int = Query(100, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Sweep-retry every FAILED delivery that hasn't dead-lettered yet.

    Returns both lists: deliveries that landed on retry, and deliveries
    that hit MAX_ATTEMPTS during the sweep and dead-lettered — the two
    outcomes operators actually need to distinguish.
    """
    return await herald_service.batch_retry(db, tenant["tenant_id"], limit)


@router.post(
    "/deliveries/purge-dead",
    summary="Purge the dead-letter queue",
    response_description="How many dead letters were purged, and when.",
)
async def purge_dead_letters(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Purge dead-lettered deliveries. Explicit, logged, and reported —
    this is the only place delivery records are ever deleted."""
    return await herald_service.purge_dead_letters(db, tenant["tenant_id"])


@router.get(
    "/deliveries/{delivery_id}",
    summary="Delivery detail",
    response_description="The delivery joined with its broadcast and subscription context.",
)
async def get_delivery(
    delivery_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    delivery = await herald_service.get_delivery(db, tenant["tenant_id"], delivery_id)
    if not delivery:
        raise _404("Delivery not found")
    return await herald_service.delivery_detail(db, delivery)


@router.post(
    "/deliveries/{delivery_id}/retry",
    response_model=DeliveryResponse,
    summary="Retry a failed delivery",
    response_description="The delivery after retry; dead-letters past MAX_ATTEMPTS.",
)
async def retry_delivery(
    delivery_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Retry one FAILED delivery. If attempts reach MAX_ATTEMPTS it
    dead-letters honestly instead of retrying forever — check the
    dead_lettered flag on the response to tell the two outcomes apart."""
    delivery = await herald_service.get_delivery(db, tenant["tenant_id"], delivery_id)
    if not delivery:
        raise _404("Delivery not found")
    try:
        updated = await herald_service.retry_delivery(db, delivery)
    except ValueError as exc:
        raise _409(str(exc))
    return DeliveryResponse(**herald_service.delivery_to_dict(updated))


# ─────────────────────────────────────────────────────────────────────────────
# Templates — reusable broadcast shapes with {{variable}} substitution
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/templates",
    response_model=TemplateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a template",
    response_description="The template with its declared variable list.",
)
async def create_template(
    body: TemplateCreateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Create a reusable broadcast template. {{variables}} in title/body are
    substituted at publish time; the response lists detected variables.

    Templates keep the platform's voice consistent — VERDICT rulings,
    CUSTODY settlement notices and AGORA order events can all render
    through named templates instead of hand-built strings.
    """
    tpl = await herald_service.create_template(db, tenant["tenant_id"], **body.model_dump())
    return TemplateResponse(**herald_service.template_to_dict(tpl))


@router.get(
    "/templates",
    response_model=TemplateListResponse,
    summary="List templates",
    response_description="All templates with usage counts.",
)
async def list_templates(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """All broadcast templates with detected variables and use counts —
    the composer's template picker binds to this list."""
    rows = await herald_service.list_templates(db, tenant["tenant_id"])
    return TemplateListResponse(
        templates=[TemplateResponse(**herald_service.template_to_dict(t)) for t in rows],
        total=len(rows),
    )


@router.post(
    "/templates/preview",
    summary="Preview a template",
    response_description="Rendered title/body without publishing; unresolved variables listed.",
)
async def preview_template(
    template_id: str = Query(...),
    body: TemplatePreviewRequest = ...,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Render a template with variables and return the result WITHOUT
    publishing. Unresolved {{variables}} stay literal and are named."""
    tpl = await herald_service.get_template(db, tenant["tenant_id"], template_id)
    if not tpl:
        raise _404("Template not found")
    return herald_service.preview_template(tpl, body.variables)


@router.post(
    "/templates/{template_id}/publish",
    response_model=BroadcastResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Publish from a template",
    response_description="The rendered broadcast, fanned out.",
)
async def publish_from_template(
    template_id: str,
    body: TemplatePublishRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Render a template with variables and publish the result immediately.
    The broadcast records template_id for provenance; template use count
    increments."""
    tpl = await herald_service.get_template(db, tenant["tenant_id"], template_id)
    if not tpl:
        raise _404("Template not found")
    broadcast = await herald_service.publish_from_template(
        db, tpl, body.variables, publisher=body.publisher
    )
    return BroadcastResponse(**herald_service.broadcast_to_dict(broadcast))


@router.delete(
    "/templates/{template_id}",
    summary="Delete a template",
    response_description="Confirmation of deletion.",
)
async def delete_template(
    template_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    tpl = await herald_service.get_template(db, tenant["tenant_id"], template_id)
    if not tpl:
        raise _404("Template not found")
    await herald_service.delete_template(db, tpl)
    return {"deleted": template_id}


# ─────────────────────────────────────────────────────────────────────────────
# Digests, registries & statistics
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/digest",
    response_model=DigestResponse,
    summary="Windowed digest",
    response_description="Per-channel rollup with severity escalation over the window.",
)
async def digest(
    hours: int = Query(24, ge=1, le=168),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Per-channel digest over the last N hours. Channel severity escalates
    to the highest seen in the window — a CRITICAL anywhere turns the whole
    channel entry red."""
    return DigestResponse(**await herald_service.digest(db, tenant["tenant_id"], hours))


@router.get(
    "/digest/{channel}",
    summary="Single-channel digest",
    response_description="The channel's broadcasts inside the window with severity counts.",
)
async def channel_digest(
    channel: str,
    hours: int = Query(24, ge=1, le=168),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """One channel's full window: every broadcast in the window, plus
    WARN/CRITICAL counts — the channel drill-down from the digest panel."""
    return await herald_service.channel_digest(db, tenant["tenant_id"], channel, hours)


@router.get(
    "/critical",
    summary="Attention feed",
    response_description="WARN/CRITICAL broadcasts across all channels, newest first.",
)
async def critical_feed(
    limit: int = Query(20, ge=1, le=100),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The ops attention list — channel-agnostic because incidents never
    respect module boundaries. VERDICT rulings, CUSTODY settlement notices
    and SENTINEL breaker trips all surface here side by side."""
    return await herald_service.critical_feed(db, tenant["tenant_id"], limit)


@router.get(
    "/channels",
    summary="Channel registry",
    response_description="All channels with publisher semantics and egress mode.",
)
async def channels_registry(
    tenant: dict = Depends(get_current_tenant),
):
    """The channel registry: which engines publish where, and the egress
    honesty flag (SIMULATED until Phase 4)."""
    return herald_service.channels_registry()


@router.get(
    "/stats/summary",
    response_model=HeraldStatsResponse,
    summary="Herald stats",
    response_description="Broadcasts, subscriptions, delivery outcomes, rate, latency, egress mode.",
)
async def herald_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Headline plane stats for the module header strip. egress_mode is
    always present and always honest — SIMULATED until Phase 4 wires the
    real webhook dispatcher."""
    return HeraldStatsResponse(**await herald_service.stats(db, tenant["tenant_id"]))


@router.get(
    "/stats/channels",
    summary="Per-channel aggregates",
    response_description="Broadcasts, deliveries and average latency per channel.",
)
async def channel_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Broadcast count, delivered count and average latency per channel —
    which channels carry the plane's traffic and how fast they move it."""
    return await herald_service.channel_stats(db, tenant["tenant_id"])


@router.get(
    "/stats/latency",
    summary="Latency percentiles",
    response_description="p50/p90/p99/max delivery latency across the plane.",
)
async def latency_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Delivery latency percentiles (p50/p90/p99/max) over DELIVERED rows.

    Honest by construction: webhook latency is simulated in Phase 3, and
    the response says so in egress_mode — the percentiles exercise the
    dashboard math, not real network conditions.
    """
    return await herald_service.latency_stats(db, tenant["tenant_id"])


@router.get(
    "/stats/publishers",
    summary="Publisher aggregates",
    response_description="Per-publisher broadcast counts, delivery totals, severity mix.",
)
async def publisher_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Which engines are talking and how loud — verdict-engine, custodian-
    engine, agora-engine and operator traffic side by side."""
    return await herald_service.publisher_stats(db, tenant["tenant_id"])


@router.get(
    "/stats/hourly",
    summary="Hourly traffic pulse",
    response_description="Broadcasts per hour over the window.",
)
async def hourly_timeseries(
    hours: int = Query(24, ge=1, le=168),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Broadcasts bucketed per UTC hour over the window — the traffic pulse
    the dispatch-web hero renders behind the spokes."""
    return await herald_service.hourly_timeseries(db, tenant["tenant_id"], hours)


@router.get(
    "/stats/severity",
    summary="Severity mix per day",
    response_description="INFO/WARN/CRITICAL counts per UTC day.",
)
async def severity_timeseries(
    days: int = Query(14, ge=1, le=90),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Severity mix per day — whether the platform is getting louder or
    quieter, and whether CRITICAL days are clustering."""
    return await herald_service.severity_timeseries(db, tenant["tenant_id"], days)
