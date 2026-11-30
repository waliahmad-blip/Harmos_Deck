# -*- coding: utf-8 -*-
"""HERALD plane proof suite — fan-out, retry/dead-letter, templates, stats.

Egress is simulated by design, so the suite pins the simulation exactly:
`random.random` decides success against a 2% failure floor and
`random.uniform` supplies latency. Both are patched so a delivery's fate is
never a coin toss inside a test.

The ledger discipline is the real subject: a failure is a FAILED row that
retries, dead-letters at the cap, and stays inspectable and purgeable —
never a silent drop. The negative controls are the subs that must NOT
receive: paused, inactive, other tenant, non-matching channel.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.models.economy import (
    HeraldBroadcast, HeraldDelivery, HeraldSubscription, HeraldTemplate,
    HeraldWebhook)
from harmos.services import herald_service
from harmos.services.herald_service import (
    CHANNELS, FAILURE_FLOOR, MAX_ATTEMPTS, SEVERITIES, _matches, _percentile,
    _render, batch_retry, broadcast_delivery_report, broadcast_to_dict,
    cancel_broadcast, channel_digest, channel_stats, channels_registry,
    create_subscription, create_template, critical_feed, dead_letters,
    deactivate_subscription, delete_template, delete_webhook, delivery_detail,
    digest, get_broadcast, get_delivery, get_subscription, get_template,
    get_webhook, hourly_timeseries, latency_stats, list_broadcasts,
    list_deliveries, list_subscriptions, list_templates, list_webhooks,
    pause_subscription, preview_template, publish_broadcast,
    publish_from_template, publisher_stats, purge_dead_letters,
    register_webhook, republish_broadcast, resume_subscription,
    retry_delivery, rotate_webhook_secret, run_scheduled, schedule_broadcast,
    search_broadcasts, severity_timeseries, stats, subscriber_health,
    subscription_deliveries, subscription_to_dict, template_to_dict,
    test_webhook as _run_test_webhook,
    test_webhook_endpoint as _run_test_webhook_endpoint,
    update_subscription,
    webhook_to_dict)

TENANT = "tenant_a"
OTHER_TENANT = "tenant_b"


# ══════════════════════════════════════════════════════════════════════════
# Fixtures and helpers
# ══════════════════════════════════════════════════════════════════════════

@pytest_asyncio.fixture()
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/herald.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession,
                               expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


@pytest.fixture()
def egress_ok(monkeypatch):
    """A successful egress. _send_webhook does a real HTTP POST to
    https://example.test/hook, which fails without network. Mocking it is
    what makes 'DELIVERED' mean 'the dispatcher succeeded', not 'the
    internet was up'."""
    monkeypatch.setattr(herald_service.random, "random", lambda: 1.0)
    monkeypatch.setattr(herald_service.random, "uniform", lambda a, b: 5.0)

    async def _fake_send(url, secret, payload):
        return (200, 5.0, "")

    monkeypatch.setattr(herald_service, "_send_webhook", _fake_send)


@pytest.fixture()
def egress_fail(monkeypatch):
    monkeypatch.setattr(herald_service.random, "random", lambda: 0.0)
    monkeypatch.setattr(herald_service.random, "uniform", lambda a, b: 5.0)


@pytest_asyncio.fixture()
async def sub(db):
    """Named fixture: the imported ``test_webhook`` collects as a test."""
    return await _sub(db, "SUB-1")


@pytest_asyncio.fixture()
async def hook(db):
    """Named fixture: the imported ``test_webhook_endpoint`` collects."""
    return await _hook(db, "WBH-1")


def _iso(offset_hours: float = 0.0) -> str:
    return (datetime.now(timezone.utc)
            + timedelta(hours=offset_hours)).isoformat()


async def _sub(db, sub_id="SUB-1", *, tenant=TENANT, kind="CHANNEL",
               channels=("*",), active=True, paused=False,
               deliveries=0, failures=0):
    s = HeraldSubscription(
        sub_id=sub_id, tenant_id=tenant, subscriber="listener", kind=kind,
        target="chan" if kind == "CHANNEL" else "https://example.test/hook",
        channels_json=json.dumps(list(channels)), active=active,
        paused=paused, deliveries_total=deliveries, failures_total=failures,
        created_at=_iso(), updated_at=_iso())
    db.add(s)
    await db.flush()
    return s


async def _broadcast(db, broadcast_id="BRD-1", *, tenant=TENANT,
                     channel="SYSTEM", severity="INFO", status="PUBLISHED",
                     published_at=None, title="Title", body="Body",
                     publisher="engine", deliveries=0, scheduled_for=None):
    b = HeraldBroadcast(
        broadcast_id=broadcast_id, tenant_id=tenant,
        published_at=published_at or _iso(), channel=channel,
        severity=severity, title=title, body=body, publisher=publisher,
        status=status, scheduled_for=scheduled_for, deliveries=deliveries)
    db.add(b)
    await db.flush()
    return b


async def _delivery(db, delivery_id="DLV-1", *, status="FAILED", attempts=1,
                    dead=False, latency=25.0, broadcast_id="BRD-1",
                    sub_id="SUB-1", tenant=TENANT):
    d = HeraldDelivery(
        delivery_id=delivery_id, broadcast_id=broadcast_id, sub_id=sub_id,
        tenant_id=tenant, status=status, attempts=attempts,
        latency_ms=latency, dead_lettered=dead)
    db.add(d)
    await db.flush()
    return d


async def _hook(db, webhook_id="WBH-1", *, tenant=TENANT, secret="s" * 48):
    h = HeraldWebhook(webhook_id=webhook_id, tenant_id=tenant,
                      url="https://example.test/hook", secret=secret,
                      label="hook", active=True, created_at=_iso())
    db.add(h)
    await db.flush()
    return h


async def _tpl(db, template_id="TPL-1", *, title="{{name}} done",
               body="body {{name}} {{extra}}", uses=0):
    t = HeraldTemplate(template_id=template_id, tenant_id=TENANT,
                       name="tpl", channel="VERDICT", severity="WARN",
                       title_template=title, body_template=body, uses=uses,
                       created_at=_iso())
    db.add(t)
    await db.flush()
    return t


# ══════════════════════════════════════════════════════════════════════════
# Matching and rendering
# ══════════════════════════════════════════════════════════════════════════

class TestMatches:
    def test_wildcard_matches_everything(self):
        sub = HeraldSubscription(channels_json='["*"]')
        assert _matches(sub, "VERDICT") is True

    def test_exact_channel_matches(self):
        sub = HeraldSubscription(channels_json='["VERDICT","OPS"]')
        assert _matches(sub, "OPS") is True

    def test_other_channel_does_not(self):
        sub = HeraldSubscription(channels_json='["VERDICT"]')
        assert _matches(sub, "OPS") is False

    def test_malformed_json_fails_open(self):
        sub = HeraldSubscription(channels_json="{not json")
        assert _matches(sub, "ANYTHING") is True

    def test_null_channels_fails_open(self):
        sub = HeraldSubscription(channels_json=None)
        assert _matches(sub, "OPS") is True

    def test_channel_match_is_case_sensitive(self):
        sub = HeraldSubscription(channels_json='["verdict"]')
        assert _matches(sub, "VERDICT") is False


class TestRender:
    def test_substitutes(self):
        assert _render("hi {{name}}", {"name": "A"}) == "hi A"

    def test_tolerates_inner_space(self):
        assert _render("hi {{ name }}", {"name": "A"}) == "hi A"

    def test_unknown_stays_literal(self):
        assert _render("hi {{who}}", {"name": "A"}) == "hi {{who}}"

    def test_repeats(self):
        assert _render("{{a}}-{{a}}", {"a": "x"}) == "x-x"

    def test_no_placeholders(self):
        assert _render("plain", {}) == "plain"

    def test_non_string_value(self):
        assert _render("{{n}}", {"n": 7}) == "7"


# ══════════════════════════════════════════════════════════════════════════
# Fan-out
# ══════════════════════════════════════════════════════════════════════════

class TestFanOut:
    @pytest.mark.asyncio
    async def test_delivers_to_matching_subs_only(self, db, egress_ok):
        await _sub(db, "SUB-1", channels=("SYSTEM",))
        await _sub(db, "SUB-2", channels=("OPS",))
        await _sub(db, "SUB-3", channels=("*",))
        b = await publish_broadcast(db, TENANT, channel="system",
                                    severity="info", title="t", body="b",
                                    publisher="engine")
        rows = (await db.execute(select(HeraldDelivery))).scalars().all()
        assert {r.sub_id for r in rows} == {"SUB-1", "SUB-3"}
        assert b.deliveries == 2

    @pytest.mark.asyncio
    async def test_paused_sub_excluded(self, db, egress_ok):
        await _sub(db, "SUB-1", paused=True)
        await publish_broadcast(db, TENANT, channel="SYSTEM",
                                severity="INFO", title="t", body="b",
                                publisher="engine")
        assert (await db.execute(select(HeraldDelivery))).scalars().all() == []

    @pytest.mark.asyncio
    async def test_inactive_sub_excluded(self, db, egress_ok):
        await _sub(db, "SUB-1", active=False)
        await publish_broadcast(db, TENANT, channel="SYSTEM",
                                severity="INFO", title="t", body="b",
                                publisher="engine")
        assert (await db.execute(select(HeraldDelivery))).scalars().all() == []

    @pytest.mark.asyncio
    async def test_other_tenant_excluded(self, db, egress_ok):
        await _sub(db, "SUB-1", tenant=OTHER_TENANT)
        await publish_broadcast(db, TENANT, channel="SYSTEM",
                                severity="INFO", title="t", body="b",
                                publisher="engine")
        assert (await db.execute(select(HeraldDelivery))).scalars().all() == []

    @pytest.mark.asyncio
    async def test_delivery_row_shape(self, db, egress_ok):
        sub = await _sub(db, "SUB-1")
        await publish_broadcast(db, TENANT, channel="SYSTEM",
                                severity="INFO", title="t", body="b",
                                publisher="engine")
        d = (await db.execute(select(HeraldDelivery))).scalars().one()
        assert d.status == "DELIVERED"
        assert d.attempts == 1
        assert d.latency_ms == 5.0
        assert d.last_error is None
        assert d.delivered_at is not None
        assert d.dead_lettered is False
        assert sub.deliveries_total == 1
        assert sub.failures_total == 0

    @pytest.mark.asyncio
    async def test_failure_records_ledger_row(self, db, egress_fail):
        sub = await _sub(db, "SUB-1")
        b = await publish_broadcast(db, TENANT, channel="SYSTEM",
                                    severity="INFO", title="t", body="b",
                                    publisher="engine")
        d = (await db.execute(select(HeraldDelivery))).scalars().one()
        assert d.status == "FAILED"
        assert d.last_error == "simulated egress failure (2% floor)"
        assert d.delivered_at is None
        assert sub.failures_total == 1
        assert b.deliveries == 1

    @pytest.mark.asyncio
    async def test_no_subs_still_publishes(self, db, egress_ok):
        b = await publish_broadcast(db, TENANT, channel="SYSTEM",
                                    severity="INFO", title="t", body="b",
                                    publisher="engine")
        assert b.deliveries == 0
        assert b.status == "PUBLISHED"

    @pytest.mark.asyncio
    async def test_channel_and_severity_upper_cased(self, db, egress_ok):
        b = await publish_broadcast(db, TENANT, channel="verdict",
                                    severity="warn", title="t", body="b",
                                    publisher="engine")
        assert b.channel == "VERDICT"
        assert b.severity == "WARN"

    @pytest.mark.asyncio
    async def test_unknown_channel_is_accepted(self, db, egress_ok):
        b = await publish_broadcast(db, TENANT, channel="NONSENSE",
                                    severity="INFO", title="t", body="b",
                                    publisher="engine")
        assert b.channel == "NONSENSE"

    @pytest.mark.asyncio
    async def test_template_id_carried(self, db, egress_ok):
        b = await publish_broadcast(db, TENANT, channel="SYSTEM",
                                    severity="INFO", title="t", body="b",
                                    publisher="engine", template_id="TPL-9")
        assert b.template_id == "TPL-9"


# ══════════════════════════════════════════════════════════════════════════
# Scheduling
# ══════════════════════════════════════════════════════════════════════════

class TestScheduling:
    @pytest.mark.asyncio
    async def test_future_scheduled(self, db):
        b = await schedule_broadcast(db, TENANT, channel="SYSTEM",
                                     severity="INFO", title="t", body="b",
                                     publisher="engine",
                                     scheduled_for=_iso(2))
        assert b.status == "SCHEDULED"
        assert b.scheduled_for is not None

    @pytest.mark.asyncio
    async def test_naive_timestamp_assumed_utc(self, db):
        naive = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(
            tzinfo=None).isoformat()
        b = await schedule_broadcast(db, TENANT, channel="SYSTEM",
                                     severity="INFO", title="t", body="b",
                                     publisher="engine", scheduled_for=naive)
        assert b.scheduled_for.endswith("+00:00")

    @pytest.mark.asyncio
    async def test_past_refused(self, db):
        with pytest.raises(ValueError, match="must be in the future"):
            await schedule_broadcast(db, TENANT, channel="SYSTEM",
                                     severity="INFO", title="t", body="b",
                                     publisher="engine",
                                     scheduled_for=_iso(-1))

    @pytest.mark.asyncio
    async def test_garbage_refused(self, db):
        with pytest.raises(ValueError, match="ISO-8601"):
            await schedule_broadcast(db, TENANT, channel="SYSTEM",
                                     severity="INFO", title="t", body="b",
                                     publisher="engine",
                                     scheduled_for="tomorrow")

    @pytest.mark.asyncio
    async def test_cancel_scheduled(self, db):
        b = await _broadcast(db, status="SCHEDULED", scheduled_for=_iso(2))
        assert (await cancel_broadcast(db, b)).status == "CANCELLED"

    @pytest.mark.asyncio
    async def test_cancel_published_refused(self, db):
        b = await _broadcast(db, status="PUBLISHED")
        with pytest.raises(ValueError, match="only SCHEDULED can cancel"):
            await cancel_broadcast(db, b)

    @pytest.mark.asyncio
    async def test_cancel_cancelled_refused(self, db):
        b = await _broadcast(db, status="CANCELLED")
        with pytest.raises(ValueError):
            await cancel_broadcast(db, b)

    @pytest.mark.asyncio
    async def test_run_scheduled_fires_due_only(self, db, egress_ok):
        await _sub(db, "SUB-1")
        due = await _broadcast(db, "BRD-DUE", status="SCHEDULED",
                               scheduled_for=_iso(-1))
        later = await _broadcast(db, "BRD-LATER", status="SCHEDULED",
                                 scheduled_for=_iso(5))
        other = await _broadcast(db, "BRD-OTHER", tenant=OTHER_TENANT,
                                 status="SCHEDULED", scheduled_for=_iso(-1))
        out = await run_scheduled(db, TENANT)
        assert out == {"ran": ["BRD-DUE"], "ran_count": 1}
        assert due.status == "PUBLISHED"
        assert later.status == "SCHEDULED"
        assert other.status == "SCHEDULED"

    @pytest.mark.asyncio
    async def test_run_scheduled_fans_out(self, db, egress_ok):
        await _sub(db, "SUB-1")
        await _broadcast(db, "BRD-DUE", status="SCHEDULED",
                         scheduled_for=_iso(-1))
        await run_scheduled(db, TENANT)
        assert len((await db.execute(
            select(HeraldDelivery))).scalars().all()) == 1

    @pytest.mark.asyncio
    async def test_republish_requires_cancelled(self, db, egress_ok):
        b = await _broadcast(db, status="PUBLISHED")
        with pytest.raises(ValueError, match="only CANCELLED can republish"):
            await republish_broadcast(db, b)

    @pytest.mark.asyncio
    async def test_republish_creates_fresh_row(self, db, egress_ok):
        old = await _broadcast(db, "BRD-OLD", status="CANCELLED")
        fresh = await republish_broadcast(db, old)
        assert fresh.broadcast_id != old.broadcast_id
        assert fresh.status == "PUBLISHED"
        assert old.status == "CANCELLED"


# ══════════════════════════════════════════════════════════════════════════
# Reads and search
# ══════════════════════════════════════════════════════════════════════════

class TestBroadcastReads:
    @pytest.mark.asyncio
    async def test_get_scoped_by_tenant(self, db):
        await _broadcast(db, "BRD-1")
        assert await get_broadcast(db, TENANT, "BRD-1") is not None
        assert await get_broadcast(db, OTHER_TENANT, "BRD-1") is None

    @pytest.mark.asyncio
    async def test_list_filters(self, db):
        await _broadcast(db, "BRD-1", channel="OPS", severity="WARN")
        await _broadcast(db, "BRD-2", channel="VERDICT", severity="INFO")
        assert [b.broadcast_id for b in await list_broadcasts(
            db, TENANT, "ops", 10)] == ["BRD-1"]
        assert [b.broadcast_id for b in await list_broadcasts(
            db, TENANT, None, 10, severity="warn")] == ["BRD-1"]

    @pytest.mark.asyncio
    async def test_list_offset_and_status(self, db):
        await _broadcast(db, "BRD-1")
        await _broadcast(db, "BRD-2", status="SCHEDULED")
        rows = await list_broadcasts(db, TENANT, None, 10,
                                     status_filter="scheduled")
        assert [b.broadcast_id for b in rows] == ["BRD-2"]
        assert await list_broadcasts(db, TENANT, None, 10, offset=5) == []

    @pytest.mark.asyncio
    async def test_search_title_body_and_id(self, db):
        await _broadcast(db, "BRD-1", title="alpha", body="zzz")
        await _broadcast(db, "BRD-2", title="beta", body="alpha")
        await _broadcast(db, "BRD-ALPHA-3", title="gamma", body="zzz")
        await _broadcast(db, "BRD-9", tenant=OTHER_TENANT, title="alpha")
        found = {b.broadcast_id for b in await search_broadcasts(
            db, TENANT, "alpha")}
        assert found == {"BRD-1", "BRD-2", "BRD-ALPHA-3"}


# ══════════════════════════════════════════════════════════════════════════
# Subscriptions
# ══════════════════════════════════════════════════════════════════════════

class TestSubscriptions:
    @pytest.mark.asyncio
    async def test_create_defaults(self, db):
        s = await create_subscription(db, TENANT, subscriber="x",
                                      kind="channel", target="t", channels=[])
        assert s.kind == "CHANNEL"
        assert s.active is True and s.paused is False
        assert json.loads(s.channels_json) == ["*"]

    @pytest.mark.asyncio
    async def test_update_uppercases_and_truncates(self, db):
        s = await _sub(db, "SUB-1")
        await update_subscription(db, s, target="t" * 600,
                                  channels=["verdict", "ops"])
        assert len(s.target) == 512
        assert json.loads(s.channels_json) == ["VERDICT", "OPS"]

    @pytest.mark.asyncio
    async def test_update_empty_channels_is_wildcard(self, db):
        s = await _sub(db, "SUB-1")
        await update_subscription(db, s, channels=[])
        assert json.loads(s.channels_json) == ["*"]

    @pytest.mark.asyncio
    async def test_pause_resume_deactivate(self, db):
        s = await _sub(db, "SUB-1")
        assert (await pause_subscription(db, s)).paused is True
        assert (await resume_subscription(db, s)).paused is False
        assert (await deactivate_subscription(db, s)).active is False

    @pytest.mark.asyncio
    async def test_get_and_list_scoped(self, db):
        await _sub(db, "SUB-1")
        await _sub(db, "SUB-2", tenant=OTHER_TENANT)
        assert await get_subscription(db, TENANT, "SUB-1") is not None
        assert await get_subscription(db, TENANT, "SUB-2") is None
        assert len(await list_subscriptions(db, TENANT, 10)) == 1

    @pytest.mark.asyncio
    async def test_serializer_defaults_on_bad_json(self):
        s = HeraldSubscription(sub_id="S", subscriber="x", kind="CHANNEL",
                               target="t", channels_json="bad", active=True,
                               paused=False, deliveries_total=0,
                               failures_total=0, created_at="c", updated_at="u")
        assert subscription_to_dict(s)["channels"] == ["*"]


# ══════════════════════════════════════════════════════════════════════════
# Webhooks
# ══════════════════════════════════════════════════════════════════════════

class TestWebhooks:
    @pytest.mark.asyncio
    async def test_register_generates_secret(self, db):
        h = await register_webhook(db, TENANT, url="https://x.test/h",
                                   label="l" * 200)
        assert len(h.secret) == 48
        assert len(h.label) == 128
        assert h.active is True

    @pytest.mark.asyncio
    async def test_scheme_required(self, db):
        with pytest.raises(ValueError, match="must start with http"):
            await register_webhook(db, TENANT, url="ftp://x.test")

    @pytest.mark.asyncio
    async def test_rotate_changes_secret(self, db):
        h = await _hook(db, secret="a" * 48)
        await rotate_webhook_secret(db, h)
        assert h.secret != "a" * 48
        assert h.rotated_at is not None

    @pytest.mark.asyncio
    async def test_delete_soft(self, db):
        h = await _hook(db)
        await delete_webhook(db, h)
        assert h.active is False

    @pytest.mark.asyncio
    async def test_get_and_list_scoped(self, db):
        await _hook(db, "WBH-1")
        await _hook(db, "WBH-2", tenant=OTHER_TENANT)
        assert await get_webhook(db, TENANT, "WBH-1") is not None
        assert await get_webhook(db, TENANT, "WBH-2") is None
        assert len(await list_webhooks(db, TENANT)) == 1

    def test_secret_masked_by_default(self):
        h = HeraldWebhook(webhook_id="W", url="u", secret="0123456789abcdef",
                          label="l", active=True, created_at="c")
        assert webhook_to_dict(h)["secret"] == "…abcdef"
        assert webhook_to_dict(h, reveal_secret=True)["secret"] == \
            "0123456789abcdef"


# ══════════════════════════════════════════════════════════════════════════
# Deliveries, retry, dead letters
# ══════════════════════════════════════════════════════════════════════════

class TestDeliveries:
    @pytest.mark.asyncio
    async def test_retry_only_failed(self, db, egress_ok):
        d = await _delivery(db, status="DELIVERED")
        with pytest.raises(ValueError, match="Only FAILED"):
            await retry_delivery(db, d)

    @pytest.mark.asyncio
    async def test_retry_succeeds_below_cap(self, db, egress_ok, sub, hook):
        d = await _delivery(db, attempts=1)
        out = await retry_delivery(db, d)
        assert out.attempts == 2
        assert out.status == "DELIVERED"
        assert out.last_error is None
        assert out.delivered_at is not None
        assert out.dead_lettered is False

    @pytest.mark.asyncio
    async def test_retry_dead_letters_at_cap(self, db, egress_ok):
        d = await _delivery(db, attempts=MAX_ATTEMPTS - 1)
        out = await retry_delivery(db, d)
        assert out.attempts == MAX_ATTEMPTS
        assert out.dead_lettered is True
        assert out.status == "FAILED"
        assert "dead-lettered after" in out.last_error

    @pytest.mark.asyncio
    async def test_batch_retry_splits(self, db, egress_ok):
        await _delivery(db, "DLV-1", attempts=1)
        await _delivery(db, "DLV-2", attempts=MAX_ATTEMPTS - 1)
        await _delivery(db, "DLV-3", status="DELIVERED")
        await _delivery(db, "DLV-4", dead=True)
        out = await batch_retry(db, TENANT)
        assert out["retried"] == ["DLV-1"]
        assert out["dead_lettered"] == ["DLV-2"]
        assert out["retried_count"] == 1
        assert out["dead_lettered_count"] == 1

    @pytest.mark.asyncio
    async def test_dead_letters_listing_and_purge(self, db):
        await _delivery(db, "DLV-1", dead=True)
        await _delivery(db, "DLV-2", dead=False)
        assert [d.delivery_id for d in await dead_letters(db, TENANT)] == [
            "DLV-1"]
        out = await purge_dead_letters(db, TENANT)
        assert out["purged"] == 1
        assert await dead_letters(db, TENANT) == []

    @pytest.mark.asyncio
    async def test_list_status_filter_and_scope(self, db):
        await _delivery(db, "DLV-1", status="FAILED")
        await _delivery(db, "DLV-2", status="DELIVERED")
        await _delivery(db, "DLV-3", tenant=OTHER_TENANT, status="FAILED")
        assert [d.delivery_id for d in await list_deliveries(
            db, TENANT, "failed", 10)] == ["DLV-1"]

    @pytest.mark.asyncio
    async def test_get_and_subscription_deliveries(self, db):
        await _delivery(db, "DLV-1")
        await _delivery(db, "DLV-2", sub_id="SUB-2")
        assert await get_delivery(db, TENANT, "DLV-1") is not None
        assert await get_delivery(db, OTHER_TENANT, "DLV-1") is None
        rows = await subscription_deliveries(db, TENANT, "SUB-2")
        assert [d.delivery_id for d in rows] == ["DLV-2"]

    @pytest.mark.asyncio
    async def test_delivery_detail_flags(self, db):
        d = await _delivery(db, attempts=2)
        out = await delivery_detail(db, d)
        assert out["retryable"] is True
        assert out["attempts_remaining"] == MAX_ATTEMPTS - 2
        d.dead_lettered = True
        assert (await delivery_detail(db, d))["retryable"] is False

    @pytest.mark.asyncio
    async def test_test_webhook_records_delivery(self, db, egress_ok, hook):
        s = await _sub(db, "SUB-1")
        d = await _run_test_webhook(db, s)
        assert d.status == "DELIVERED"
        assert d.broadcast_id == "TEST"
        assert s.deliveries_total == 1


# ══════════════════════════════════════════════════════════════════════════
# Templates
# ══════════════════════════════════════════════════════════════════════════

class TestTemplates:
    @pytest.mark.asyncio
    async def test_create_truncates(self, db):
        t = await create_template(db, TENANT, name="n" * 200, channel="verdict",
                                  severity="warn", title_template="t" * 300,
                                  body_template="b")
        assert len(t.name) == 128
        assert len(t.title_template) == 256
        assert t.channel == "VERDICT"

    def test_variables_extracted_sorted(self):
        t = HeraldTemplate(template_id="T", name="n", channel="C",
                           severity="INFO", title_template="{{b}} {{a}}",
                           body_template="{{a}}", uses=0, created_at="c")
        assert template_to_dict(t)["variables"] == ["a", "b"]

    def test_preview_lists_unresolved(self):
        t = HeraldTemplate(template_id="T", name="n", channel="C",
                           severity="INFO", title_template="{{a}}",
                           body_template="{{b}}", uses=0, created_at="c")
        out = preview_template(t, {"a": "1"})
        assert out["rendered_title"] == "1"
        assert out["rendered_body"] == "{{b}}"
        assert out["unresolved_variables"] == ["b"]

    @pytest.mark.asyncio
    async def test_publish_from_template_renders_and_counts(self, db,
                                                            egress_ok):
        t = await _tpl(db, uses=0)
        b = await publish_from_template(db, t, {"name": "Z", "extra": "E"},
                                        publisher="engine")
        assert b.title == "Z done"
        assert b.body == "body Z E"
        assert b.template_id == "TPL-1"
        assert t.uses == 1

    @pytest.mark.asyncio
    async def test_get_list_delete(self, db):
        t = await _tpl(db)
        assert await get_template(db, TENANT, "TPL-1") is not None
        assert await get_template(db, OTHER_TENANT, "TPL-1") is None
        assert len(await list_templates(db, TENANT)) == 1
        await delete_template(db, t)
        assert await get_template(db, TENANT, "TPL-1") is None


# ══════════════════════════════════════════════════════════════════════════
# Digests and statistics
# ══════════════════════════════════════════════════════════════════════════

class TestDigests:
    @pytest.mark.asyncio
    async def test_digest_window_and_critical_escalation(self, db):
        await _broadcast(db, "BRD-1", channel="OPS", severity="WARN")
        await _broadcast(db, "BRD-2", channel="OPS", severity="CRITICAL")
        await _broadcast(db, "BRD-OLD", channel="OPS", published_at=_iso(-48))
        out = await digest(db, TENANT, 24)
        assert out["total_broadcasts"] == 2
        assert len(out["entries"]) == 1
        assert out["entries"][0]["severity"] == "CRITICAL"
        assert out["entries"][0]["broadcasts"] == 2

    @pytest.mark.asyncio
    async def test_digest_ignores_unpublished(self, db):
        await _broadcast(db, "BRD-1", status="SCHEDULED")
        assert (await digest(db, TENANT))["total_broadcasts"] == 0

    @pytest.mark.asyncio
    async def test_channel_digest_counts(self, db):
        await _broadcast(db, "BRD-1", channel="OPS", severity="WARN")
        await _broadcast(db, "BRD-2", channel="OPS", severity="CRITICAL")
        await _broadcast(db, "BRD-3", channel="SYSTEM", severity="CRITICAL")
        out = await channel_digest(db, TENANT, "ops")
        assert out["total"] == 2
        assert out["critical_count"] == 1
        assert out["warn_count"] == 1

    def test_percentile_edges(self):
        assert _percentile([], 50) == 0.0
        assert _percentile([7.0], 99) == 7.0
        assert _percentile([1.0, 2.0, 3.0], 0) == 1.0
        assert _percentile([1.0, 2.0, 3.0], 100) == 3.0


class TestStats:
    @pytest.mark.asyncio
    async def test_stats_counters(self, db):
        await _broadcast(db, "BRD-1")
        await _broadcast(db, "BRD-2", status="SCHEDULED")
        await _sub(db, "SUB-1")
        await _sub(db, "SUB-2", paused=True)
        await _sub(db, "SUB-3", active=False)
        await _delivery(db, "DLV-1", status="DELIVERED", latency=10.0)
        await _delivery(db, "DLV-2", status="FAILED")
        await _delivery(db, "DLV-3", status="PENDING", dead=True)
        out = await stats(db, TENANT)
        assert out["broadcasts_total"] == 2
        assert out["broadcasts_scheduled"] == 1
        assert out["subscriptions_active"] == 1
        assert out["subscriptions_paused"] == 1
        assert out["deliveries_delivered"] == 1
        assert out["deliveries_failed"] == 1
        assert out["deliveries_pending"] == 1
        assert out["deliveries_dead_lettered"] == 1
        assert out["avg_latency_ms"] == 10.0
        assert out["egress_mode"] == "SIMULATED"

    @pytest.mark.asyncio
    async def test_stats_empty_rate_is_100(self, db):
        assert (await stats(db, TENANT))["delivery_rate"] == 100.0

    @pytest.mark.asyncio
    async def test_channel_stats_covers_every_channel(self, db):
        await _broadcast(db, "BRD-1", channel="OPS")
        await _delivery(db, "DLV-1", status="DELIVERED", broadcast_id="BRD-1")
        out = await channel_stats(db, TENANT)
        assert [c["channel"] for c in out["channels"]] == list(CHANNELS)
        ops = next(c for c in out["channels"] if c["channel"] == "OPS")
        assert ops["broadcasts"] == 1
        assert ops["deliveries"] == 1

    @pytest.mark.asyncio
    async def test_latency_stats(self, db):
        for i, lat in enumerate([10.0, 20.0, 30.0]):
            await _delivery(db, f"DLV-{i}", status="DELIVERED", latency=lat)
        out = await latency_stats(db, TENANT)
        assert out["samples"] == 3
        assert out["max_ms"] == 30.0
        assert out["p50_ms"] <= out["p99_ms"]

    @pytest.mark.asyncio
    async def test_broadcast_report(self, db):
        b = await _broadcast(db, "BRD-1")
        await _delivery(db, "DLV-1", status="DELIVERED", latency=10.0)
        await _delivery(db, "DLV-2", status="FAILED")
        out = await broadcast_delivery_report(db, b)
        assert out["delivered"] == 1
        assert out["failed"] == 1
        assert out["broadcast"]["broadcast_id"] == "BRD-1"

    @pytest.mark.asyncio
    async def test_subscriber_health_ladder(self, db):
        s = await _sub(db, "SUB-1")
        assert (await subscriber_health(db, s))["health"] == "HEALTHY"
        s.failures_total = 9
        s.deliveries_total = 10
        assert (await subscriber_health(db, s))["health"] == "DEGRADED"
        s.active = False
        assert (await subscriber_health(db, s))["health"] == "INACTIVE"
        s.paused = True
        assert (await subscriber_health(db, s))["health"] == "PAUSED"

    @pytest.mark.asyncio
    async def test_hourly_timeseries_buckets(self, db):
        stamp = _iso(-1)
        await _broadcast(db, "BRD-1", published_at=stamp)
        await _broadcast(db, "BRD-2", published_at=stamp)
        out = await hourly_timeseries(db, TENANT, 24)
        assert out["total"] == 2
        assert out["broadcasts_per_hour"] == [2]
        assert out["hours"] == [stamp[:13]]

    @pytest.mark.asyncio
    async def test_hourly_clamped(self, db):
        assert (await hourly_timeseries(db, TENANT, 9999))["total"] == 0

    @pytest.mark.asyncio
    async def test_severity_timeseries(self, db):
        day = _iso(-24)
        await _broadcast(db, "BRD-1", severity="WARN", published_at=day)
        await _broadcast(db, "BRD-2", severity="CRITICAL", published_at=day)
        out = await severity_timeseries(db, TENANT, 14)
        assert out["days"] == [day[:10]]
        assert out["warn"] == [1]
        assert out["critical"] == [1]

    @pytest.mark.asyncio
    async def test_publisher_stats_sorted(self, db):
        await _broadcast(db, "BRD-1", publisher="a")
        await _broadcast(db, "BRD-2", publisher="b")
        await _broadcast(db, "BRD-3", publisher="b")
        out = await publisher_stats(db, TENANT)
        assert out["publishers"][0]["publisher"] == "b"
        assert out["publishers"][0]["broadcasts"] == 2

    @pytest.mark.asyncio
    async def test_critical_feed(self, db):
        await _broadcast(db, "BRD-1", severity="INFO")
        await _broadcast(db, "BRD-2", severity="WARN")
        await _broadcast(db, "BRD-3", severity="CRITICAL")
        out = await critical_feed(db, TENANT)
        assert out["total"] == 2
        assert out["critical"] == 1
        assert out["warn"] == 1


# ══════════════════════════════════════════════════════════════════════════
# Registry, signed test, serializers
# ══════════════════════════════════════════════════════════════════════════

class TestRegistry:
    def test_channels_and_severities(self):
        out = channels_registry()
        assert [c["channel"] for c in out["channels"]] == list(CHANNELS)
        assert out["severities"] == list(SEVERITIES)
        assert out["wildcard"] == "*"
        assert out["egress_mode"] == "SIMULATED"

    @pytest.mark.asyncio
    async def test_signed_webhook_test_verifies(self, db, egress_ok):
        h = await _hook(db, secret="k" * 48)
        out = await _run_test_webhook_endpoint(db, h)
        expected = hmac.new(
            h.secret.encode(), out["payload"].encode(), hashlib.sha256
        ).hexdigest()
        assert out["signature_header"] == f"sha256={expected}"
        assert out["egress"] == "SIMULATED"
        assert out["status"] == "DELIVERED"

    @pytest.mark.asyncio
    async def test_signature_differs_per_secret(self, db, egress_ok):
        h1 = await _hook(db, "WBH-1", secret="a" * 48)
        h2 = await _hook(db, "WBH-2", secret="b" * 48)
        o1 = await _run_test_webhook_endpoint(db, h1)
        o2 = await _run_test_webhook_endpoint(db, h2)
        assert o1["signature_header"] != o2["signature_header"]

    def test_broadcast_serializer_keys(self):
        b = HeraldBroadcast(broadcast_id="B", tenant_id="t",
                            published_at="p", channel="C", severity="INFO",
                            title="t", body="b", publisher="x",
                            status="PUBLISHED", deliveries=0)
        assert set(broadcast_to_dict(b)) == {
            "broadcast_id", "published_at", "channel", "severity", "title",
            "body", "publisher", "status", "scheduled_for", "template_id",
            "deliveries"}

    def test_failure_floor_is_two_percent(self):
        assert FAILURE_FLOOR == 0.02
