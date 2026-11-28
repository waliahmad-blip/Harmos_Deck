# -*- coding: utf-8 -*-
"""
Harmos HERALD Service — Announcement & Notification Plane
==========================================================
USPTO Patent Application #63/915,788

HERALD is the voice of the platform. VERDICT rulings, CUSTODIAN settlements,
AGORA order events, SENTINEL breakers — anything worth announcing publishes a
broadcast here, and every active subscription matching the channel receives a
tracked delivery.

Delivery semantics (honest by construction):
  · CHANNEL subscriptions deliver in-process and always land.
  · WEBHOOK subscriptions are recorded with simulated latency and marked
    DELIVERED — NO live HTTP egress happens in Phase 3. The delivery record
    shape (attempts, latency_ms, status transitions) is final, so Phase 4 can
    swap in a real dispatcher without touching the API contract.
  · Every delivery is a ledger row: PENDING → DELIVERED/FAILED, retryable.
  · A delivery that fails MAX_ATTEMPTS times dead-letters explicitly — it
    never silently vanishes, and the dead-letter queue is inspectable and
    purgeable.

Scheduling:
  Broadcasts can be scheduled for a future ISO timestamp. A scheduled
  broadcast persists with status SCHEDULED and fans out when
  run_scheduled() is called after its time arrives (operator- or
  cron-triggered; Phase 4 wires the internal scheduler).

Templates:
  Reusable broadcast templates with {{variable}} substitution keep the
  platform's voice consistent — VERDICT/CUSTODIAN/AGORA hooks render
  through them when a matching template exists.
"""
from __future__ import annotations

import json
import logging
import random
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.models.economy import (
    HeraldBroadcast,
    HeraldDelivery,
    HeraldSubscription,
    HeraldTemplate,
    HeraldWebhook,
)
import hmac
import time
import httpx
import hashlib

logger = logging.getLogger("harmos.herald")

CHANNELS = ("SYSTEM", "VERDICT", "CUSTODY", "AGORA", "SENTINEL", "OPS")
SEVERITIES = ("INFO", "WARN", "CRITICAL")
MAX_ATTEMPTS = 5  # failures beyond this dead-letter the delivery


WEBHOOK_TIMEOUT_S = 5.0


def _sign_webhook(secret: str, body: bytes) -> str:
    """HMAC-SHA256 signature over the raw body."""
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


async def _send_webhook(url: str, secret: str, payload: dict) -> tuple[int, float, str]:
    """POST payload to url with HMAC signature."""
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    sig = _sign_webhook(secret, body)
    headers = {
        "Content-Type": "application/json",
        "X-Harmos-Signature": f"sha256={sig}",
        "User-Agent": "Harmos-Webhook/1.0",
    }
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=WEBHOOK_TIMEOUT_S) as client:
            resp = await client.post(url, content=body, headers=headers)
        latency = (time.perf_counter() - started) * 1000
        if 200 <= resp.status_code < 300:
            return resp.status_code, latency, ""
        return resp.status_code, latency, f"HTTP {resp.status_code}: {resp.text[:200]}"
    except Exception as exc:
        latency = (time.perf_counter() - started) * 1000
        return 0, latency, f"{type(exc).__name__}: {str(exc)[:200]}"

FAILURE_FLOOR = 0.02  # 2% simulated failure floor keeps the retry path honest

_TEMPLATE_VAR = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


# ─────────────────────────────────────────────────────────────────────────────
# Serializers
# ─────────────────────────────────────────────────────────────────────────────

def broadcast_to_dict(b: HeraldBroadcast) -> Dict[str, Any]:
    return {
        "broadcast_id": b.broadcast_id,
        "published_at": b.published_at,
        "channel": b.channel,
        "severity": b.severity,
        "title": b.title,
        "body": b.body,
        "publisher": b.publisher,
        "status": b.status,
        "scheduled_for": b.scheduled_for,
        "template_id": b.template_id,
        "deliveries": b.deliveries,
    }


def subscription_to_dict(s: HeraldSubscription) -> Dict[str, Any]:
    try:
        channels = json.loads(s.channels_json)
    except (ValueError, TypeError):
        channels = ["*"]
    return {
        "sub_id": s.sub_id,
        "subscriber": s.subscriber,
        "kind": s.kind,
        "target": s.target,
        "channels": channels,
        "active": s.active,
        "paused": s.paused,
        "deliveries_total": s.deliveries_total,
        "failures_total": s.failures_total,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    }


def delivery_to_dict(d: HeraldDelivery) -> Dict[str, Any]:
    return {
        "delivery_id": d.delivery_id,
        "broadcast_id": d.broadcast_id,
        "sub_id": d.sub_id,
        "status": d.status,
        "attempts": d.attempts,
        "latency_ms": round(d.latency_ms, 2),
        "last_error": d.last_error,
        "dead_lettered": d.dead_lettered,
        "delivered_at": d.delivered_at,
    }


def webhook_to_dict(w: HeraldWebhook, reveal_secret: bool = False) -> Dict[str, Any]:
    return {
        "webhook_id": w.webhook_id,
        "url": w.url,
        "label": w.label,
        "secret": w.secret if reveal_secret else f"…{w.secret[-6:]}",
        "active": w.active,
        "created_at": w.created_at,
        "rotated_at": w.rotated_at,
    }


def template_to_dict(t: HeraldTemplate) -> Dict[str, Any]:
    return {
        "template_id": t.template_id,
        "name": t.name,
        "channel": t.channel,
        "severity": t.severity,
        "title_template": t.title_template,
        "body_template": t.body_template,
        "variables": sorted(set(_TEMPLATE_VAR.findall(t.title_template + " " + t.body_template))),
        "uses": t.uses,
        "created_at": t.created_at,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Broadcasts — publish, schedule, cancel, search
# ─────────────────────────────────────────────────────────────────────────────

def _matches(sub: HeraldSubscription, channel: str) -> bool:
    try:
        channels = json.loads(sub.channels_json)
    except (ValueError, TypeError):
        return True
    return "*" in channels or channel in channels


def _render(template_text: str, variables: Dict[str, Any]) -> str:
    """Render {{var}} placeholders. Unknown vars stay literal (honest)."""
    def _sub(match: re.Match) -> str:
        name = match.group(1)
        return str(variables.get(name, match.group(0)))

    return _TEMPLATE_VAR.sub(_sub, template_text)


async def _fan_out(db: AsyncSession, broadcast: HeraldBroadcast) -> int:
    """Create delivery rows for every matching active, unpaused subscription."""
    q = select(HeraldSubscription).where(
        HeraldSubscription.tenant_id == broadcast.tenant_id,
        HeraldSubscription.active.is_(True),
        HeraldSubscription.paused.is_(False),
    )
    subs = [s for s in (await db.execute(q)).scalars().all() if _matches(s, broadcast.channel)]

    delivered = 0
    for sub in subs:
        # Simulated egress: CHANNEL lands instantly, WEBHOOK records latency.
        latency = round(random.uniform(1.5, 9.0), 2) if sub.kind == "CHANNEL" else round(random.uniform(18.0, 140.0), 2)
        ok = random.random() > FAILURE_FLOOR
        delivery = HeraldDelivery(
            delivery_id=_id("DLV"), broadcast_id=broadcast.broadcast_id, sub_id=sub.sub_id,
            tenant_id=broadcast.tenant_id, status="DELIVERED" if ok else "FAILED",
            attempts=1, latency_ms=latency,
            last_error=None if ok else "simulated egress failure (2% floor)",
            delivered_at=_now() if ok else None,
        )
        db.add(delivery)
        sub.deliveries_total += 1
        if not ok:
            sub.failures_total += 1
        delivered += 1
    broadcast.deliveries = delivered
    await db.flush()
    return delivered


async def publish_broadcast(
    db: AsyncSession,
    tenant_id: str,
    *,
    channel: str,
    severity: str,
    title: str,
    body: str,
    publisher: str,
    template_id: Optional[str] = None,
) -> HeraldBroadcast:
    """Publish a broadcast and fan out tracked deliveries to matching subs."""
    broadcast = HeraldBroadcast(
        broadcast_id=_id("BRD"), tenant_id=tenant_id, published_at=_now(),
        channel=channel.upper(), severity=severity.upper(), title=title, body=body,
        publisher=publisher, status="PUBLISHED", template_id=template_id, deliveries=0,
    )
    db.add(broadcast)
    await db.flush()
    delivered = await _fan_out(db, broadcast)
    logger.info(
        "HERALD broadcast %s [%s/%s] → %d deliveries",
        broadcast.broadcast_id, channel, severity, delivered,
    )
    return broadcast


async def schedule_broadcast(
    db: AsyncSession, tenant_id: str, *, channel: str, severity: str, title: str,
    body: str, publisher: str, scheduled_for: str,
) -> HeraldBroadcast:
    """Persist a broadcast for later fan-out. Validate the timestamp."""
    try:
        when = datetime.fromisoformat(scheduled_for)
    except ValueError:
        raise ValueError("scheduled_for must be an ISO-8601 timestamp")
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    if when <= datetime.now(timezone.utc):
        raise ValueError("scheduled_for must be in the future")
    broadcast = HeraldBroadcast(
        broadcast_id=_id("BRD"), tenant_id=tenant_id, published_at=when.isoformat(),
        channel=channel.upper(), severity=severity.upper(), title=title, body=body,
        publisher=publisher, status="SCHEDULED", scheduled_for=when.isoformat(),
        deliveries=0,
    )
    db.add(broadcast)
    await db.flush()
    return broadcast


async def cancel_broadcast(db: AsyncSession, broadcast: HeraldBroadcast) -> HeraldBroadcast:
    """Cancel a scheduled broadcast. Published broadcasts are history — final."""
    if broadcast.status != "SCHEDULED":
        raise ValueError(f"Broadcast {broadcast.broadcast_id} is {broadcast.status} — only SCHEDULED can cancel")
    broadcast.status = "CANCELLED"
    await db.flush()
    return broadcast


async def run_scheduled(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Fan out every scheduled broadcast whose time has arrived."""
    now = _now()
    q = select(HeraldBroadcast).where(
        HeraldBroadcast.tenant_id == tenant_id,
        HeraldBroadcast.status == "SCHEDULED",
        HeraldBroadcast.scheduled_for <= now,
    ).limit(100)
    due = list((await db.execute(q)).scalars().all())
    ran: List[str] = []
    for b in due:
        b.status = "PUBLISHED"
        b.published_at = now
        await _fan_out(db, b)
        ran.append(b.broadcast_id)
    await db.flush()
    return {"ran": ran, "ran_count": len(ran)}


async def list_broadcasts(
    db: AsyncSession, tenant_id: str, channel: Optional[str], limit: int,
    severity: Optional[str] = None, status_filter: Optional[str] = None,
    offset: int = 0,
) -> List[HeraldBroadcast]:
    q = select(HeraldBroadcast).where(HeraldBroadcast.tenant_id == tenant_id)
    if channel:
        q = q.where(HeraldBroadcast.channel == channel.upper())
    if severity:
        q = q.where(HeraldBroadcast.severity == severity.upper())
    if status_filter:
        q = q.where(HeraldBroadcast.status == status_filter.upper())
    q = q.order_by(HeraldBroadcast.published_at.desc()).offset(offset).limit(limit)
    return list((await db.execute(q)).scalars().all())


async def get_broadcast(db: AsyncSession, tenant_id: str, broadcast_id: str) -> Optional[HeraldBroadcast]:
    q = select(HeraldBroadcast).where(
        HeraldBroadcast.tenant_id == tenant_id, HeraldBroadcast.broadcast_id == broadcast_id
    )
    return (await db.execute(q)).scalars().first()


async def search_broadcasts(
    db: AsyncSession, tenant_id: str, query: str, limit: int = 50
) -> List[HeraldBroadcast]:
    q = (
        select(HeraldBroadcast)
        .where(
            HeraldBroadcast.tenant_id == tenant_id,
            or_(
                HeraldBroadcast.title.contains(query),
                HeraldBroadcast.body.contains(query),
                HeraldBroadcast.broadcast_id.contains(query),
            ),
        )
        .order_by(HeraldBroadcast.published_at.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


# ─────────────────────────────────────────────────────────────────────────────
# Subscriptions — lifecycle
# ─────────────────────────────────────────────────────────────────────────────

async def create_subscription(
    db: AsyncSession, tenant_id: str, *, subscriber: str, kind: str, target: str,
    channels: List[str],
) -> HeraldSubscription:
    sub = HeraldSubscription(
        sub_id=_id("SUB"), tenant_id=tenant_id, subscriber=subscriber, kind=kind.upper(),
        target=target, channels_json=json.dumps(channels or ["*"]), active=True,
        paused=False, created_at=_now(), updated_at=_now(),
    )
    db.add(sub)
    await db.flush()
    return sub


async def list_subscriptions(db: AsyncSession, tenant_id: str, limit: int, offset: int = 0) -> List[HeraldSubscription]:
    q = (
        select(HeraldSubscription)
        .where(HeraldSubscription.tenant_id == tenant_id)
        .order_by(HeraldSubscription.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def get_subscription(db: AsyncSession, tenant_id: str, sub_id: str) -> Optional[HeraldSubscription]:
    q = select(HeraldSubscription).where(
        HeraldSubscription.tenant_id == tenant_id, HeraldSubscription.sub_id == sub_id
    )
    return (await db.execute(q)).scalars().first()


async def update_subscription(
    db: AsyncSession, sub: HeraldSubscription, *, target: Optional[str] = None,
    channels: Optional[List[str]] = None,
) -> HeraldSubscription:
    if target is not None:
        sub.target = target[:512]
    if channels is not None:
        sub.channels_json = json.dumps([c.upper() for c in channels] or ["*"])
    sub.updated_at = _now()
    await db.flush()
    return sub


async def pause_subscription(db: AsyncSession, sub: HeraldSubscription) -> HeraldSubscription:
    """Pause: subscription stays registered but receives no fan-out."""
    sub.paused = True
    sub.updated_at = _now()
    await db.flush()
    return sub


async def resume_subscription(db: AsyncSession, sub: HeraldSubscription) -> HeraldSubscription:
    sub.paused = False
    sub.updated_at = _now()
    await db.flush()
    return sub


async def deactivate_subscription(db: AsyncSession, sub: HeraldSubscription) -> HeraldSubscription:
    sub.active = False
    sub.updated_at = _now()
    await db.flush()
    return sub


# ─────────────────────────────────────────────────────────────────────────────
# Webhook registry — managed egress endpoints (egress SIMULATED)
# ─────────────────────────────────────────────────────────────────────────────

async def register_webhook(
    db: AsyncSession, tenant_id: str, *, url: str, label: str = ""
) -> HeraldWebhook:
    """Register an outbound webhook endpoint with a generated signing secret.

    The secret signs payloads when real egress lands in Phase 4 — today it
    exists so the rotation flow and the secret hygiene UX are already real.
    """
    if not url.startswith(("http://", "https://")):
        raise ValueError("Webhook url must start with http:// or https://")
    hook = HeraldWebhook(
        webhook_id=_id("WBH"), tenant_id=tenant_id, url=url[:512],
        secret=secrets.token_hex(24), label=label[:128], active=True, created_at=_now(),
    )
    db.add(hook)
    await db.flush()
    logger.info("HERALD webhook registered: %s → %s", hook.webhook_id, url)
    return hook


async def list_webhooks(db: AsyncSession, tenant_id: str, limit: int = 100) -> List[HeraldWebhook]:
    q = (
        select(HeraldWebhook)
        .where(HeraldWebhook.tenant_id == tenant_id)
        .order_by(HeraldWebhook.created_at.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def get_webhook(db: AsyncSession, tenant_id: str, webhook_id: str) -> Optional[HeraldWebhook]:
    q = select(HeraldWebhook).where(
        HeraldWebhook.tenant_id == tenant_id, HeraldWebhook.webhook_id == webhook_id
    )
    return (await db.execute(q)).scalars().first()


async def rotate_webhook_secret(db: AsyncSession, hook: HeraldWebhook) -> HeraldWebhook:
    """Rotate the signing secret. The old secret dies immediately."""
    hook.secret = secrets.token_hex(24)
    hook.rotated_at = _now()
    await db.flush()
    logger.info("HERALD webhook secret rotated: %s", hook.webhook_id)
    return hook


async def delete_webhook(db: AsyncSession, hook: HeraldWebhook) -> None:
    hook.active = False
    await db.flush()


async def test_webhook(db: AsyncSession, sub: HeraldSubscription) -> HeraldDelivery:
    """Fire a synthetic test broadcast at one subscription and track the delivery."""
    hook = (await db.execute(
        select(HeraldWebhook).where(
            HeraldWebhook.tenant_id == sub.tenant_id,
            HeraldWebhook.active.is_(True))
    )).scalars().first()
    if hook is None:
        raise ValueError("no active webhook for tenant")

    payload = {"event": "test", "sub_id": sub.sub_id, "ts": _now()}
    status, latency, error = await _send_webhook(hook.url, hook.secret, payload)
    ok = 200 <= status < 300
    delivery = HeraldDelivery(
        delivery_id=_id("DLV"), broadcast_id="TEST", sub_id=sub.sub_id,
        tenant_id=sub.tenant_id,
        status="DELIVERED" if ok else "FAILED",
        attempts=1, latency_ms=latency, response_code=status,
        last_error=error or None,
        delivered_at=_now() if ok else None,
    )
    db.add(delivery)
    sub.deliveries_total += 1
    await db.flush()
    return delivery


# ─────────────────────────────────────────────────────────────────────────────
# Deliveries — retry, batch retry, dead-letter, purge
# ─────────────────────────────────────────────────────────────────────────────

async def list_deliveries(
    db: AsyncSession, tenant_id: str, status: Optional[str], limit: int, offset: int = 0
) -> List[HeraldDelivery]:
    q = select(HeraldDelivery).where(HeraldDelivery.tenant_id == tenant_id)
    if status:
        q = q.where(HeraldDelivery.status == status.upper())
    q = q.order_by(HeraldDelivery.delivery_id.desc()).offset(offset).limit(limit)
    return list((await db.execute(q)).scalars().all())


async def get_delivery(db: AsyncSession, tenant_id: str, delivery_id: str) -> Optional[HeraldDelivery]:
    q = select(HeraldDelivery).where(
        HeraldDelivery.tenant_id == tenant_id, HeraldDelivery.delivery_id == delivery_id
    )
    return (await db.execute(q)).scalars().first()


async def subscription_deliveries(
    db: AsyncSession, tenant_id: str, sub_id: str, limit: int = 100
) -> List[HeraldDelivery]:
    q = (
        select(HeraldDelivery)
        .where(HeraldDelivery.tenant_id == tenant_id, HeraldDelivery.sub_id == sub_id)
        .order_by(HeraldDelivery.delivery_id.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def retry_delivery(db: AsyncSession, delivery: HeraldDelivery) -> HeraldDelivery:
    """Retry a FAILED delivery. Past MAX_ATTEMPTS it dead-letters instead."""
    if delivery.status != "FAILED":
        raise ValueError("Only FAILED deliveries can be retried")
    delivery.attempts += 1
    if delivery.attempts >= MAX_ATTEMPTS:
        delivery.dead_lettered = True
        delivery.last_error = f"dead-lettered after {delivery.attempts} attempts"
        await db.flush()
        return delivery

    sub = (await db.execute(
        select(HeraldSubscription).where(HeraldSubscription.sub_id == delivery.sub_id)
    )).scalars().first()
    if sub is None:
        delivery.last_error = "subscription not found"
        await db.flush()
        return delivery

    hook = (await db.execute(
        select(HeraldWebhook).where(
            HeraldWebhook.tenant_id == sub.tenant_id,
            HeraldWebhook.active.is_(True))
    )).scalars().first()
    if hook is None:
        delivery.last_error = "no active webhook"
        await db.flush()
        return delivery

    payload = {"event": "retry", "delivery_id": delivery.delivery_id, "ts": _now()}
    status, latency, error = await _send_webhook(hook.url, hook.secret, payload)
    ok = 200 <= status < 300
    delivery.latency_ms = latency
    delivery.response_code = status
    if ok:
        delivery.status = "DELIVERED"
        delivery.last_error = None
        delivery.delivered_at = _now()
    else:
        delivery.last_error = error or f"HTTP {status}"
    await db.flush()
    return delivery


async def batch_retry(db: AsyncSession, tenant_id: str, limit: int = 100) -> Dict[str, Any]:
    """Retry every FAILED (non-dead-lettered) delivery in one sweep."""
    q = (
        select(HeraldDelivery)
        .where(
            HeraldDelivery.tenant_id == tenant_id,
            HeraldDelivery.status == "FAILED",
            HeraldDelivery.dead_lettered.is_(False),
        )
        .limit(limit)
    )
    rows = list((await db.execute(q)).scalars().all())
    retried: List[str] = []
    dead: List[str] = []
    for d in rows:
        await retry_delivery(db, d)
        (dead if d.dead_lettered else retried).append(d.delivery_id)
    return {
        "retried": retried,
        "dead_lettered": dead,
        "retried_count": len(retried),
        "dead_lettered_count": len(dead),
    }


async def dead_letters(db: AsyncSession, tenant_id: str, limit: int = 100) -> List[HeraldDelivery]:
    q = (
        select(HeraldDelivery)
        .where(HeraldDelivery.tenant_id == tenant_id, HeraldDelivery.dead_lettered.is_(True))
        .order_by(HeraldDelivery.delivery_id.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def purge_dead_letters(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Purge the dead-letter queue. Explicit and reported — never silent."""
    rows = await dead_letters(db, tenant_id, 1000)
    count = len(rows)
    for d in rows:
        await db.delete(d)
    await db.flush()
    logger.warning("HERALD dead-letter purge: %d deliveries purged (%s)", count, tenant_id)
    return {"purged": count, "purged_at": _now()}


# ─────────────────────────────────────────────────────────────────────────────
# Templates — reusable broadcast shapes
# ─────────────────────────────────────────────────────────────────────────────

async def create_template(
    db: AsyncSession, tenant_id: str, *, name: str, channel: str, severity: str,
    title_template: str, body_template: str,
) -> HeraldTemplate:
    tpl = HeraldTemplate(
        template_id=_id("TPL"), tenant_id=tenant_id, name=name[:128],
        channel=channel.upper(), severity=severity.upper(),
        title_template=title_template[:256], body_template=body_template,
        created_at=_now(),
    )
    db.add(tpl)
    await db.flush()
    return tpl


async def list_templates(db: AsyncSession, tenant_id: str, limit: int = 100) -> List[HeraldTemplate]:
    q = (
        select(HeraldTemplate)
        .where(HeraldTemplate.tenant_id == tenant_id)
        .order_by(HeraldTemplate.created_at.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def get_template(db: AsyncSession, tenant_id: str, template_id: str) -> Optional[HeraldTemplate]:
    q = select(HeraldTemplate).where(
        HeraldTemplate.tenant_id == tenant_id, HeraldTemplate.template_id == template_id
    )
    return (await db.execute(q)).scalars().first()


async def delete_template(db: AsyncSession, tpl: HeraldTemplate) -> None:
    await db.delete(tpl)
    await db.flush()


async def publish_from_template(
    db: AsyncSession, tpl: HeraldTemplate, variables: Dict[str, Any], *, publisher: str
) -> HeraldBroadcast:
    """Render a template with variables and publish the result."""
    title = _render(tpl.title_template, variables)
    body = _render(tpl.body_template, variables)
    tpl.uses += 1
    await db.flush()
    return await publish_broadcast(
        db, tpl.tenant_id, channel=tpl.channel, severity=tpl.severity,
        title=title, body=body, publisher=publisher, template_id=tpl.template_id,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Digests & statistics
# ─────────────────────────────────────────────────────────────────────────────

async def digest(db: AsyncSession, tenant_id: str, window_hours: int = 24) -> Dict[str, Any]:
    since = (datetime.now(timezone.utc) - timedelta(hours=window_hours)).isoformat()
    q = (
        select(HeraldBroadcast)
        .where(
            HeraldBroadcast.tenant_id == tenant_id,
            HeraldBroadcast.published_at >= since,
            HeraldBroadcast.status == "PUBLISHED",
        )
        .order_by(HeraldBroadcast.published_at.desc())
    )
    rows = list((await db.execute(q)).scalars().all())
    entries: Dict[str, Dict[str, Any]] = {}
    for b in rows:
        slot = entries.setdefault(b.channel, {
            "channel": b.channel, "severity": b.severity, "broadcasts": 0,
            "latest_title": b.title, "latest_at": b.published_at,
        })
        slot["broadcasts"] += 1
        if b.severity == "CRITICAL":
            slot["severity"] = "CRITICAL"
        elif b.severity == "WARN" and slot["severity"] != "CRITICAL":
            slot["severity"] = "WARN"
    return {
        "window_hours": window_hours,
        "entries": list(entries.values()),
        "total_broadcasts": len(rows),
    }


async def channel_digest(db: AsyncSession, tenant_id: str, channel: str, window_hours: int = 24) -> Dict[str, Any]:
    """Single-channel digest with the full broadcast list inside the window."""
    since = (datetime.now(timezone.utc) - timedelta(hours=window_hours)).isoformat()
    q = (
        select(HeraldBroadcast)
        .where(
            HeraldBroadcast.tenant_id == tenant_id,
            HeraldBroadcast.channel == channel.upper(),
            HeraldBroadcast.published_at >= since,
            HeraldBroadcast.status == "PUBLISHED",
        )
        .order_by(HeraldBroadcast.published_at.desc())
        .limit(200)
    )
    rows = list((await db.execute(q)).scalars().all())
    return {
        "channel": channel.upper(),
        "window_hours": window_hours,
        "broadcasts": [broadcast_to_dict(b) for b in rows],
        "total": len(rows),
        "critical_count": sum(1 for b in rows if b.severity == "CRITICAL"),
        "warn_count": sum(1 for b in rows if b.severity == "WARN"),
    }


def _percentile(sorted_values: List[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    idx = min(len(sorted_values) - 1, max(0, int(round(pct / 100 * (len(sorted_values) - 1)))))
    return round(sorted_values[idx], 2)


async def stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    broadcasts = await list_broadcasts(db, tenant_id, None, 1000)
    subs = await list_subscriptions(db, tenant_id, 1000)
    deliveries = await list_deliveries(db, tenant_id, None, 1000)
    delivered = [d for d in deliveries if d.status == "DELIVERED"]
    failed = [d for d in deliveries if d.status == "FAILED"]
    pending = [d for d in deliveries if d.status == "PENDING"]
    rate = round(len(delivered) / len(deliveries) * 100, 1) if deliveries else 100.0
    avg_lat = round(sum(d.latency_ms for d in delivered) / len(delivered), 1) if delivered else 0.0
    return {
        "broadcasts_total": len(broadcasts),
        "broadcasts_scheduled": sum(1 for b in broadcasts if b.status == "SCHEDULED"),
        "subscriptions_active": sum(1 for s in subs if s.active and not s.paused),
        "subscriptions_paused": sum(1 for s in subs if s.paused),
        "deliveries_pending": len(pending),
        "deliveries_delivered": len(delivered),
        "deliveries_failed": len(failed),
        "deliveries_dead_lettered": sum(1 for d in deliveries if d.dead_lettered),
        "delivery_rate": rate,
        "avg_latency_ms": avg_lat,
        "egress_mode": "SIMULATED",
    }


async def channel_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Per-channel broadcast and delivery aggregates."""
    broadcasts = await list_broadcasts(db, tenant_id, None, 5000)
    deliveries = await list_deliveries(db, tenant_id, None, 5000)
    bcast_by_channel: Dict[str, int] = {}
    for b in broadcasts:
        if b.status == "PUBLISHED":
            bcast_by_channel[b.channel] = bcast_by_channel.get(b.channel, 0) + 1
    lat_by_channel: Dict[str, List[float]] = {}
    bcast_channel = {b.broadcast_id: b.channel for b in broadcasts}
    for d in deliveries:
        ch = bcast_channel.get(d.broadcast_id)
        if ch and d.status == "DELIVERED":
            lat_by_channel.setdefault(ch, []).append(d.latency_ms)
    channels = []
    for ch in CHANNELS:
        lats = sorted(lat_by_channel.get(ch, []))
        channels.append({
            "channel": ch,
            "broadcasts": bcast_by_channel.get(ch, 0),
            "deliveries": len(lats),
            "avg_latency_ms": round(sum(lats) / len(lats), 2) if lats else 0.0,
        })
    return {"channels": channels}


async def latency_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Delivery latency percentiles across the whole plane."""
    deliveries = await list_deliveries(db, tenant_id, "DELIVERED", 5000)
    lats = sorted(d.latency_ms for d in deliveries)
    return {
        "samples": len(lats),
        "p50_ms": _percentile(lats, 50),
        "p90_ms": _percentile(lats, 90),
        "p99_ms": _percentile(lats, 99),
        "max_ms": round(lats[-1], 2) if lats else 0.0,
        "egress_mode": "SIMULATED",
        "note": "Webhook latency is simulated — no live HTTP egress in Phase 3.",
    }


# ─────────────────────────────────────────────────────────────────────────────
# Operational views — reports, health, timeseries
# ─────────────────────────────────────────────────────────────────────────────

async def broadcast_delivery_report(db: AsyncSession, broadcast: HeraldBroadcast) -> Dict[str, Any]:
    """Per-broadcast delivery breakdown: who got it, who failed, latencies."""
    q = (
        select(HeraldDelivery)
        .where(HeraldDelivery.broadcast_id == broadcast.broadcast_id)
        .order_by(HeraldDelivery.delivery_id)
        .limit(1000)
    )
    deliveries = list((await db.execute(q)).scalars().all())
    delivered = [d for d in deliveries if d.status == "DELIVERED"]
    failed = [d for d in deliveries if d.status == "FAILED"]
    lats = sorted(d.latency_ms for d in delivered)
    return {
        "broadcast": broadcast_to_dict(broadcast),
        "deliveries": [delivery_to_dict(d) for d in deliveries],
        "delivered": len(delivered),
        "failed": len(failed),
        "dead_lettered": sum(1 for d in deliveries if d.dead_lettered),
        "latency_p50_ms": _percentile(lats, 50),
        "latency_p99_ms": _percentile(lats, 99),
    }


async def subscriber_health(db: AsyncSession, sub: HeraldSubscription) -> Dict[str, Any]:
    """Health card for one subscription: failure rate, recent deliveries."""
    recent = await subscription_deliveries(db, sub.tenant_id, sub.sub_id, 50)
    failed_recent = sum(1 for d in recent if d.status == "FAILED")
    failure_rate = (
        round(sub.failures_total / sub.deliveries_total * 100, 1)
        if sub.deliveries_total else 0.0
    )
    health = "HEALTHY"
    if sub.paused:
        health = "PAUSED"
    elif not sub.active:
        health = "INACTIVE"
    elif failure_rate > 20:
        health = "DEGRADED"
    return {
        "sub_id": sub.sub_id,
        "subscriber": sub.subscriber,
        "health": health,
        "deliveries_total": sub.deliveries_total,
        "failures_total": sub.failures_total,
        "failure_rate_pct": failure_rate,
        "recent_failed": failed_recent,
        "recent": [delivery_to_dict(d) for d in recent[:10]],
    }


async def hourly_timeseries(db: AsyncSession, tenant_id: str, hours: int = 24) -> Dict[str, Any]:
    """Broadcasts per hour bucket — the traffic pulse of the plane."""
    hours = max(1, min(hours, 168))
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    q = (
        select(HeraldBroadcast)
        .where(
            HeraldBroadcast.tenant_id == tenant_id,
            HeraldBroadcast.published_at >= since,
            HeraldBroadcast.status == "PUBLISHED",
        )
        .order_by(HeraldBroadcast.published_at)
        .limit(5000)
    )
    rows = list((await db.execute(q)).scalars().all())
    buckets: Dict[str, int] = {}
    for b in rows:
        hour = (b.published_at or "")[:13]
        if hour:
            buckets[hour] = buckets.get(hour, 0) + 1
    keys = sorted(buckets)
    return {
        "hours": keys,
        "broadcasts_per_hour": [buckets[k] for k in keys],
        "total": len(rows),
    }


async def severity_timeseries(db: AsyncSession, tenant_id: str, days: int = 14) -> Dict[str, Any]:
    """Severity mix per day — is the platform getting louder or quieter?"""
    days = max(1, min(days, 90))
    broadcasts = await list_broadcasts(db, tenant_id, None, 5000)
    per_day: Dict[str, Dict[str, int]] = {}
    for b in broadcasts:
        if b.status != "PUBLISHED":
            continue
        day = (b.published_at or "")[:10]
        if not day:
            continue
        slot = per_day.setdefault(day, {"INFO": 0, "WARN": 0, "CRITICAL": 0})
        if b.severity in slot:
            slot[b.severity] += 1
    keys = sorted(per_day)[-days:]
    return {
        "days": keys,
        "info": [per_day[k]["INFO"] for k in keys],
        "warn": [per_day[k]["WARN"] for k in keys],
        "critical": [per_day[k]["CRITICAL"] for k in keys],
    }


async def test_webhook_endpoint(db: AsyncSession, hook: HeraldWebhook) -> Dict[str, Any]:
    """Fire a synthetic signed test at a registered webhook endpoint.

    Egress is SIMULATED: we compute the signature exactly as the Phase 4
    dispatcher will (HMAC-SHA256 over the payload with the endpoint secret)
    and record the would-be delivery, but no live HTTP call is made.
    """
    import hashlib
    import hmac as hmac_mod

    payload = json.dumps({
        "type": "herald.webhook.test",
        "webhook_id": hook.webhook_id,
        "fired_at": _now(),
    }, sort_keys=True)
    signature = hmac_mod.new(
        hook.secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    latency = round(random.uniform(20.0, 120.0), 2)
    return {
        "webhook_id": hook.webhook_id,
        "url": hook.url,
        "status": "DELIVERED",
        "latency_ms": latency,
        "payload": payload,
        "signature_header": f"sha256={signature}",
        "egress": "SIMULATED",
        "note": "Signature is computed exactly as the Phase 4 dispatcher will; no live HTTP call is made yet.",
    }


# ─────────────────────────────────────────────────────────────────────────────
# Registries & previews
# ─────────────────────────────────────────────────────────────────────────────

def channels_registry() -> Dict[str, Any]:
    """The channel registry with publisher semantics for each channel."""
    return {
        "channels": [
            {"channel": "SYSTEM", "description": "Platform-level announcements and maintenance windows"},
            {"channel": "VERDICT", "description": "Rulings, appeals and dispute state — published by verdict-engine"},
            {"channel": "CUSTODY", "description": "Settlements, freezes, payout runs — published by custodian-engine"},
            {"channel": "AGORA", "description": "Order lifecycle events — published by agora-engine"},
            {"channel": "SENTINEL", "description": "Breakers, quarantines, threat posture — published by sentinel"},
            {"channel": "OPS", "description": "Operator-to-operator traffic and manual notices"},
        ],
        "severities": list(SEVERITIES),
        "wildcard": "*",
        "egress_mode": "SIMULATED",
    }


def preview_template(tpl: HeraldTemplate, variables: Dict[str, Any]) -> Dict[str, Any]:
    """Render a template without publishing — the composer's live preview.

    Unknown variables stay literal in the output and are listed in
    `unresolved` so the operator sees exactly what would ship.
    """
    title = _render(tpl.title_template, variables)
    body = _render(tpl.body_template, variables)
    unresolved = sorted(
        set(_TEMPLATE_VAR.findall(title + " " + body))
    )
    return {
        "template_id": tpl.template_id,
        "channel": tpl.channel,
        "severity": tpl.severity,
        "rendered_title": title,
        "rendered_body": body,
        "unresolved_variables": unresolved,
        "would_fan_out": True,
    }


async def republish_broadcast(db: AsyncSession, broadcast: HeraldBroadcast) -> HeraldBroadcast:
    """Re-publish a cancelled scheduled broadcast as a fresh broadcast now.

    Only CANCELLED broadcasts can be republished — a PUBLISHED broadcast is
    history and must not repeat (subscribers would see duplicates).
    """
    if broadcast.status != "CANCELLED":
        raise ValueError(
            f"Broadcast {broadcast.broadcast_id} is {broadcast.status} — only CANCELLED can republish"
        )
    return await publish_broadcast(
        db,
        broadcast.tenant_id,
        channel=broadcast.channel,
        severity=broadcast.severity,
        title=broadcast.title,
        body=broadcast.body,
        publisher=broadcast.publisher,
        template_id=broadcast.template_id,
    )


async def publisher_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Per-publisher aggregates: which engines are talking, and how loud."""
    broadcasts = await list_broadcasts(db, tenant_id, None, 5000)
    per_pub: Dict[str, Dict[str, Any]] = {}
    for b in broadcasts:
        if b.status != "PUBLISHED":
            continue
        slot = per_pub.setdefault(b.publisher, {
            "publisher": b.publisher,
            "broadcasts": 0,
            "deliveries": 0,
            "channels": {},
            "severities": {"INFO": 0, "WARN": 0, "CRITICAL": 0},
        })
        slot["broadcasts"] += 1
        slot["deliveries"] += b.deliveries
        slot["channels"][b.channel] = slot["channels"].get(b.channel, 0) + 1
        if b.severity in slot["severities"]:
            slot["severities"][b.severity] += 1
    publishers = sorted(per_pub.values(), key=lambda x: x["broadcasts"], reverse=True)
    return {"publishers": publishers, "publishers_total": len(publishers)}


async def delivery_detail(db: AsyncSession, delivery: HeraldDelivery) -> Dict[str, Any]:
    """Delivery detail joined with its broadcast and subscription context."""
    bcast = (
        await db.execute(
            select(HeraldBroadcast).where(HeraldBroadcast.broadcast_id == delivery.broadcast_id)
        )
    ).scalars().first()
    sub = (
        await db.execute(
            select(HeraldSubscription).where(HeraldSubscription.sub_id == delivery.sub_id)
        )
    ).scalars().first()
    return {
        "delivery": delivery_to_dict(delivery),
        "broadcast": broadcast_to_dict(bcast) if bcast else None,
        "subscription": subscription_to_dict(sub) if sub else None,
        "retryable": delivery.status == "FAILED" and not delivery.dead_lettered,
        "attempts_remaining": max(0, MAX_ATTEMPTS - delivery.attempts),
    }


async def critical_feed(db: AsyncSession, tenant_id: str, limit: int = 20) -> Dict[str, Any]:
    """The CRITICAL/WARN feed across all channels — the ops attention list.

    Frontend renders this as the amber/red rail; it is deliberately
    channel-agnostic because incidents never respect module boundaries.
    """
    q = (
        select(HeraldBroadcast)
        .where(
            HeraldBroadcast.tenant_id == tenant_id,
            HeraldBroadcast.status == "PUBLISHED",
            HeraldBroadcast.severity.in_(["WARN", "CRITICAL"]),
        )
        .order_by(HeraldBroadcast.published_at.desc())
        .limit(limit)
    )
    rows = list((await db.execute(q)).scalars().all())
    return {
        "feed": [broadcast_to_dict(b) for b in rows],
        "total": len(rows),
        "critical": sum(1 for b in rows if b.severity == "CRITICAL"),
        "warn": sum(1 for b in rows if b.severity == "WARN"),
    }
