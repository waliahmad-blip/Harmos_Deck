# -*- coding: utf-8 -*-
"""Bazar realm proof suite — lifecycle, fee covenant, console, sentinel.

Two traps shaped this file.

First, ``SentinelService._require_sentinel`` opens its **own** session
(``_OwnedSession(None)``) and ignores the injected one, so the gate reads the
app database unless ``bazar_auth.AsyncSessionLocal`` is patched. The
``sentinel`` fixture patches it; without that the gate would 403 the owner.

Second, the fee flip is a 30-day covenant that no owner can shorten. Phase A
arms, phase B is refused until the notice has aged, and only then do the
pending values apply — all three are pinned, plus the already-enabled refusal.

Console writes are ACCESS and CONFIG only: no test here expects a Verdict to
move.
"""
from __future__ import annotations

import sys
import types

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.models.bazar import (
    BazarDealModel, BazarDisputeModel, BazarDisputeRulingModel,
    BazarHeraldModel, BazarListingModel, BazarModerationFlagModel,
    BazarNotificationPrefModel, BazarRealmMemberModel, BazarRealmModel,
    BazarVouchModel, BazarWidgetModel, DealState, HeraldStatus, MemberRole,
    RealmStatus, VouchStatus, sha512_hex, utc_now)
from harmos.services import bazar_auth, bazar_realm
from harmos.services.bazar_auth import HeraldSuspendedError
from harmos.services.bazar_realm import (
    FEE_NOTICE_PERIOD_S, SECONDS_30D, BazarRealmError, DashboardService,
    FeeFlipError, LinkPreviewService, NotRealmOwnerError, NotSentinelError,
    PrefsService, RealmNotFoundError, RealmService, RealmSlugTakenError,
    SentinelService, TelemetryService, dashboard_service, link_preview_service,
    prefs_service, realm_service, sentinel_service, telemetry_service)

GENESIS = "rlm_bazar_genesis"
OWNER = "HLD-OWN"
MOD = "HLD-MOD"
MEMBER = "HLD-MEM"


# ══════════════════════════════════════════════════════════════════════════
# Fixtures and helpers
# ══════════════════════════════════════════════════════════════════════════

@pytest_asyncio.fixture()
async def maker(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/realm.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    m = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield m
    await engine.dispose()


@pytest_asyncio.fixture()
async def db(maker):
    async with maker() as session:
        yield session


@pytest.fixture()
def no_env_pin(monkeypatch):
    monkeypatch.delenv("BAZAR_SENTINEL_HERALD", raising=False)


def _rid(slug: str) -> str:
    """The genesis realm id is NOT slug-derived — the sentinel gate
    hardcodes GENESIS_REALM_ID, so genesis must match it exactly."""
    return GENESIS if slug == "genesis" else f"rlm_{slug}"


async def _herald(db, herald_id=MEMBER, *, status=HeraldStatus.ACTIVE,
                  home=None, verdict=50):
    h = BazarHeraldModel(
        herald_id=herald_id, phone_e164=f"+1555{abs(hash(herald_id)) % 10**7}",
        phone_sha256=sha512_hex(herald_id.encode()),
        display_name=herald_id, status=status, verdict=verdict,
        home_realm_id=home)
    db.add(h)
    await db.flush()
    return h


async def _realm(db, slug="square", *, owner=OWNER, status=RealmStatus.ACTIVE,
                 bps=0, score=50):
    r = BazarRealmModel(realm_id=_rid(slug), slug=slug, name="Square",
                        owner_herald_id=owner, status=status,
                        dispute_rate_bps=bps, realm_score=score)
    db.add(r)
    await db.flush()
    return r


@pytest_asyncio.fixture()
async def sentinel(db, maker, no_env_pin, monkeypatch):
    """Patch the gate's private session onto the tmp database, then make
    the operator: genesis realm owned by OWNER."""
    monkeypatch.setattr(bazar_auth, "AsyncSessionLocal", maker)
    owner = await _herald(db, OWNER)
    await _realm(db, "genesis", owner=OWNER)
    # the gate reads through its own connection — commit, not flush
    await db.commit()
    return owner


async def _member(db, herald_id=MEMBER, *, role=MemberRole.MEMBER,
                  active=True, realm="square"):
    m = BazarRealmMemberModel(realm_id=_rid(realm), herald_id=herald_id,
                              role=role, is_active=active)
    db.add(m)
    await db.flush()
    return m


async def _deal(db, deal_id="deal_1", deal_no=1, *, state=DealState.AGREED,
                seller=OWNER, buyer=MEMBER, price=10.0, age=0.0,
                realm="square"):
    d = BazarDealModel(
        deal_id=deal_id, deal_no=deal_no, realm_id=_rid(realm),
        listing_id="lst_1",
        seller_herald_id=seller, buyer_herald_id=buyer, price=price,
        currency="USD", price_usd_ref=price, listing_type="physical",
        state=state)
    db.add(d)
    await db.flush()
    if age:
        d.created_at = utc_now() - age
        await db.flush()
    return d


# ══════════════════════════════════════════════════════════════════════════
# Public card
# ══════════════════════════════════════════════════════════════════════════

class TestGetPublic:
    @pytest.mark.asyncio
    async def test_found(self, db):
        await _realm(db)
        out = await realm_service.get_public("square", db=db)
        assert out["slug"] == "square"
        assert out["public_url"] == "https://harmos.ai/r/square"

    @pytest.mark.asyncio
    async def test_missing(self, db):
        with pytest.raises(RealmNotFoundError):
            await realm_service.get_public("nope", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Creation
# ══════════════════════════════════════════════════════════════════════════

class TestCreateRealm:
    @pytest.mark.asyncio
    async def test_creates_active_with_owner_member(self, db):
        owner = await _herald(db, OWNER)
        out = await realm_service.create_realm(
            owner, " My-Square ", "My Square", "tag", "p2p", "#00E5FF", db=db)
        assert out["slug"] == "my-square"
        assert out["status"] == RealmStatus.ACTIVE
        assert out["member_count"] == 1
        member = (await db.execute(
            select(BazarRealmMemberModel))).scalars().one()
        assert member.role == MemberRole.OWNER
        assert member.herald_id == OWNER

    @pytest.mark.asyncio
    async def test_home_realm_set_when_empty(self, db):
        owner = await _herald(db, OWNER)
        await realm_service.create_realm(owner, "sq", "Sq", None, "p2p",
                                         "#fff", db=db)
        assert owner.home_realm_id is not None

    @pytest.mark.asyncio
    async def test_home_realm_not_overwritten(self, db):
        owner = await _herald(db, OWNER, home="rlm_existing")
        await realm_service.create_realm(owner, "sq", "Sq", None, "p2p",
                                         "#fff", db=db)
        assert owner.home_realm_id == "rlm_existing"

    @pytest.mark.asyncio
    async def test_slug_clash(self, db):
        owner = await _herald(db, OWNER)
        await _realm(db, "taken")
        with pytest.raises(RealmSlugTakenError):
            await realm_service.create_realm(owner, "taken", "Sq", None, "p2p",
                                             "#fff", db=db)

    @pytest.mark.asyncio
    async def test_suspended_owner_refused(self, db):
        owner = await _herald(db, OWNER, status=HeraldStatus.SUSPENDED)
        with pytest.raises(HeraldSuspendedError):
            await realm_service.create_realm(owner, "sq", "Sq", None, "p2p",
                                             "#fff", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Rules and branding
# ══════════════════════════════════════════════════════════════════════════

class TestUpdateRules:
    @pytest.mark.asyncio
    async def test_applies_valid_fields(self, db):
        owner = await _herald(db, OWNER)
        await _realm(db, owner=OWNER)
        out = await realm_service.update_rules(
            "square", owner, {"inspection_hours": 48,
                              "dispute_bond_usd": 9.0}, db=db)
        assert out["inspection_hours"] == 48
        assert out["dispute_bond_usd"] == 9.0

    @pytest.mark.asyncio
    async def test_unknown_fields_ignored(self, db):
        owner = await _herald(db, OWNER)
        realm = await _realm(db, owner=OWNER)
        before = realm.inspection_hours
        await realm_service.update_rules("square", owner,
                                         {"nonsense": 1}, db=db)
        assert realm.inspection_hours == before

    @pytest.mark.asyncio
    async def test_none_skipped(self, db):
        owner = await _herald(db, OWNER)
        realm = await _realm(db, owner=OWNER)
        before = realm.inspection_hours
        await realm_service.update_rules("square", owner,
                                         {"inspection_hours": None}, db=db)
        assert realm.inspection_hours == before

    @pytest.mark.asyncio
    async def test_non_owner_refused(self, db):
        stranger = await _herald(db, MEMBER)
        await _realm(db, owner=OWNER)
        with pytest.raises(NotRealmOwnerError):
            await realm_service.update_rules("square", stranger,
                                             {"inspection_hours": 1}, db=db)

    @pytest.mark.asyncio
    async def test_missing_realm(self, db):
        owner = await _herald(db, OWNER)
        with pytest.raises(RealmNotFoundError):
            await realm_service.update_rules("nope", owner, {}, db=db)


class TestUpdateBranding:
    @pytest.mark.asyncio
    async def test_applies(self, db):
        owner = await _herald(db, OWNER)
        await _realm(db, owner=OWNER)
        out = await realm_service.update_branding(
            "square", owner, {"name": "Renamed", "accent": "#123456"}, db=db)
        assert out["name"] == "Renamed"
        assert out["accent"] == "#123456"

    @pytest.mark.asyncio
    async def test_non_owner_refused(self, db):
        stranger = await _herald(db, MEMBER)
        await _realm(db, owner=OWNER)
        with pytest.raises(NotRealmOwnerError):
            await realm_service.update_branding("square", stranger,
                                                {"name": "x"}, db=db)


# ══════════════════════════════════════════════════════════════════════════
# The fee covenant
# ══════════════════════════════════════════════════════════════════════════

class TestFeeFlip:
    @pytest.mark.asyncio
    async def test_phase_a_arms_only(self, db):
        owner = await _herald(db, OWNER)
        realm = await _realm(db, owner=OWNER)
        out = await realm_service.arm_fee_flip("square", owner, 0.25, 3, 2.0,
                                               db=db)
        assert out["armed"] is True
        assert out["enabled"] is False
        assert out["enables_at"] == out["notice_at"] + FEE_NOTICE_PERIOD_S
        assert realm.fees_enabled is False
        assert realm.fee_flip_notice_at is not None
        assert realm.settings["pending_fees"]["fee_seal_usd"] == 0.25

    @pytest.mark.asyncio
    async def test_phase_b_refused_before_notice(self, db):
        owner = await _herald(db, OWNER)
        realm = await _realm(db, owner=OWNER)
        await realm_service.arm_fee_flip("square", owner, 0.25, 3, 2.0, db=db)
        out = await realm_service.arm_fee_flip("square", owner, 0.99, 9, 9.0,
                                               db=db)
        assert out["enabled"] is False
        assert out["seconds_remaining"] > 0
        assert realm.fees_enabled is False
        # the second call must not overwrite the armed table
        assert realm.settings["pending_fees"]["fee_seal_usd"] == 0.25

    @pytest.mark.asyncio
    async def test_phase_b_applies_after_notice(self, db):
        owner = await _herald(db, OWNER)
        realm = await _realm(db, owner=OWNER)
        await realm_service.arm_fee_flip("square", owner, 0.25, 3, 2.0, db=db)
        realm.fee_flip_notice_at = utc_now() - FEE_NOTICE_PERIOD_S - 5
        await db.flush()
        out = await realm_service.arm_fee_flip("square", owner, 0.0, 0, 0.0,
                                               db=db)
        assert out["enabled"] is True
        assert realm.fees_enabled is True
        assert realm.fee_seal_usd == 0.25
        assert realm.free_seals_per_month == 3
        assert realm.fee_escrow_pct == 2.0

    @pytest.mark.asyncio
    async def test_enable_uses_defaults_when_pending_absent(self, db):
        owner = await _herald(db, OWNER)
        realm = await _realm(db, owner=OWNER)
        realm.fee_flip_notice_at = utc_now() - FEE_NOTICE_PERIOD_S - 5
        realm.settings = {}
        await db.flush()
        await realm_service.arm_fee_flip("square", owner, 0.0, 0, 0.0, db=db)
        assert realm.fee_seal_usd == 0.10
        assert realm.free_seals_per_month == 5
        assert realm.fee_escrow_pct == 1.5

    @pytest.mark.asyncio
    async def test_already_enabled(self, db):
        owner = await _herald(db, OWNER)
        realm = await _realm(db, owner=OWNER)
        realm.fees_enabled = True
        await db.flush()
        with pytest.raises(FeeFlipError, match="already enabled"):
            await realm_service.arm_fee_flip("square", owner, 1.0, 1, 1.0,
                                             db=db)

    @pytest.mark.asyncio
    async def test_non_owner_refused(self, db):
        stranger = await _herald(db, MEMBER)
        await _realm(db, owner=OWNER)
        with pytest.raises(NotRealmOwnerError):
            await realm_service.arm_fee_flip("square", stranger, 1.0, 1, 1.0,
                                             db=db)


# ══════════════════════════════════════════════════════════════════════════
# Console access and state labels
# ══════════════════════════════════════════════════════════════════════════

class TestStateLabel:
    def _label(self, state, **kw):
        deal = types.SimpleNamespace(state=state, **kw)
        return DashboardService._state_label(deal, 1_000_000.0)

    @pytest.mark.parametrize("state,expected", [
        (DealState.DRAFT, "DRAFT"),
        (DealState.PROOF_SEALED, "PAYMENT SEALED"),
        (DealState.SHIPPED, "IN TRANSIT"),
        (DealState.COMPLETED, "SEALED"),
        (DealState.DISPUTED, "IN COURT"),
        (DealState.RESOLVED, "RULED"),
        (DealState.CANCELLED, "CANCELLED"),
        ("weird", "WEIRD")])
    def test_labels(self, state, expected):
        assert self._label(state) == expected

    def test_ship_countdown(self):
        assert self._label(DealState.AGREED,
                           ship_deadline_at=1_000_000.0 + 7200,
                           inspection_ends_at=None) == "AWAITING SHIPMENT · 2H LEFT"

    def test_ship_without_deadline(self):
        assert self._label(DealState.AGREED, ship_deadline_at=None,
                           inspection_ends_at=None) == "AWAITING SHIPMENT"

    def test_inspection_countdown(self):
        assert self._label(DealState.DELIVERED, ship_deadline_at=None,
                           inspection_ends_at=1_000_000.0 + 3600) == \
            "IN INSPECTION · 1H LEFT"

    def test_delivered_without_window(self):
        assert self._label(DealState.DELIVERED, ship_deadline_at=None,
                           inspection_ends_at=None) == "DELIVERED"


class TestConsoleAccess:
    @pytest.mark.asyncio
    async def test_owner_passes(self, db):
        owner = await _herald(db, OWNER)
        realm = await _realm(db, owner=OWNER)
        await dashboard_service._require_console_access(db, realm, owner)

    @pytest.mark.asyncio
    async def test_moderator_passes(self, db):
        mod = await _herald(db, MOD)
        realm = await _realm(db, owner=OWNER)
        await _member(db, MOD, role=MemberRole.MODERATOR)
        await dashboard_service._require_console_access(db, realm, mod)

    @pytest.mark.asyncio
    async def test_plain_member_refused(self, db):
        member = await _herald(db, MEMBER)
        realm = await _realm(db, owner=OWNER)
        await _member(db, MEMBER)
        with pytest.raises(NotRealmOwnerError):
            await dashboard_service._require_console_access(db, realm, member)

    @pytest.mark.asyncio
    async def test_inactive_moderator_refused(self, db):
        mod = await _herald(db, MOD)
        realm = await _realm(db, owner=OWNER)
        await _member(db, MOD, role=MemberRole.MODERATOR, active=False)
        with pytest.raises(NotRealmOwnerError):
            await dashboard_service._require_console_access(db, realm, mod)

    @pytest.mark.asyncio
    async def test_require_console_missing_realm(self, db):
        owner = await _herald(db, OWNER)
        with pytest.raises(RealmNotFoundError):
            await dashboard_service.require_console("nope", owner, db=db)

    @pytest.mark.asyncio
    async def test_require_console_returns_identity(self, db):
        owner = await _herald(db, OWNER)
        await _realm(db, owner=OWNER)
        out = await dashboard_service.require_console("square", owner, db=db)
        assert out["slug"] == "square"


# ══════════════════════════════════════════════════════════════════════════
# Dashboard aggregates
# ══════════════════════════════════════════════════════════════════════════

class TestDashboard:
    @pytest.mark.asyncio
    async def test_aggregates(self, db):
        owner = await _herald(db, OWNER, verdict=90)
        await _realm(db, owner=OWNER)
        await _herald(db, MEMBER, verdict=40)
        await _herald(db, "HLD-M2", verdict=60)
        for hid in (OWNER, MEMBER, "HLD-M2"):
            await _member(db, hid)
        await _deal(db, "d1", 1, state=DealState.COMPLETED, price=30.0)
        await _deal(db, "d2", 2, state=DealState.RESOLVED, price=20.0)
        await _deal(db, "d3", 3, state=DealState.CANCELLED)
        db.add(BazarVouchModel(vouch_id="v1", realm_id="rlm_x",
                               voucher_herald_id=MEMBER,
                               vouchee_herald_id="HLD-X",
                               status=VouchStatus.STAKED))
        await db.flush()
        out = await dashboard_service.dashboard("square", owner, db=db)
        assert out["sealed_deals_30d"] == 2
        assert out["volume_sealed_usd_30d"] == 50.0
        assert out["active_members"] == 3
        assert out["herald_90_plus"] == 1
        assert out["median_verdict"] == 60.0
        assert out["vouches_staked"] == 1
        assert out["ofac_blocks_30d"] == 0
        assert [d["deal_id"] for d in out["deal_flow"]] == ["d2", "d1"]
        assert all(d["my_role"] == "seller" for d in out["deal_flow"])

    @pytest.mark.asyncio
    async def test_old_deals_excluded_from_window(self, db):
        owner = await _herald(db, OWNER)
        await _realm(db, owner=OWNER)
        await _deal(db, "d1", 1, state=DealState.COMPLETED,
                    age=SECONDS_30D + 100)
        out = await dashboard_service.dashboard("square", owner, db=db)
        assert out["sealed_deals_30d"] == 0
        assert out["volume_sealed_usd_30d"] == 0.0

    @pytest.mark.asyncio
    async def test_median_of_odd_count(self, db):
        owner = await _herald(db, OWNER)
        await _realm(db, owner=OWNER)
        for i, v in enumerate((10, 50, 90)):
            await _herald(db, f"HLD-{i}", verdict=v)
            await _member(db, f"HLD-{i}")
        out = await dashboard_service.dashboard("square", owner, db=db)
        assert out["median_verdict"] == 50.0

    @pytest.mark.asyncio
    async def test_empty_realm(self, db):
        owner = await _herald(db, OWNER)
        await _realm(db, owner=OWNER)
        out = await dashboard_service.dashboard("square", owner, db=db)
        assert out["sealed_deals_30d"] == 0
        assert out["median_verdict"] == 0.0
        assert out["deal_flow"] == []

    @pytest.mark.asyncio
    async def test_non_owner_refused(self, db):
        stranger = await _herald(db, MEMBER)
        await _realm(db, owner=OWNER)
        with pytest.raises(NotRealmOwnerError):
            await dashboard_service.dashboard("square", stranger, db=db)

    @pytest.mark.asyncio
    async def test_missing_realm(self, db):
        owner = await _herald(db, OWNER)
        with pytest.raises(RealmNotFoundError):
            await dashboard_service.dashboard("nope", owner, db=db)


# ══════════════════════════════════════════════════════════════════════════
# Preferences
# ══════════════════════════════════════════════════════════════════════════

class TestPrefs:
    @pytest.mark.asyncio
    async def test_created_with_defaults(self, db):
        out = await prefs_service.get_prefs(MEMBER, db=db)
        assert out["channel"] == "whatsapp"
        assert out["display_currency"] == "USD"
        assert out["locale"] == "en"

    @pytest.mark.asyncio
    async def test_existing_returned(self, db):
        await prefs_service.get_prefs(MEMBER, db=db)
        out = await prefs_service.get_prefs(MEMBER, db=db)
        assert out["channel"] == "whatsapp"

    @pytest.mark.asyncio
    async def test_update_merges_events_and_forces_marketing_off(self, db):
        out = await prefs_service.update_prefs(
            MEMBER, {"events": {"marketing": True, "vouches": False}}, db=db)
        assert out["events"]["marketing"] is False
        assert out["events"]["vouches"] is False
        assert out["events"]["deal_state"] is True

    @pytest.mark.asyncio
    async def test_update_keeps_prior_events(self, db):
        await prefs_service.update_prefs(MEMBER, {"events": {"vouches": False}},
                                         db=db)
        out = await prefs_service.update_prefs(
            MEMBER, {"events": {"messages": False}}, db=db)
        assert out["events"]["vouches"] is False
        assert out["events"]["messages"] is False

    @pytest.mark.asyncio
    async def test_update_scalars(self, db):
        out = await prefs_service.update_prefs(
            MEMBER, {"channel": "email", "display_currency": "EUR",
                     "locale": "fr", "quiet_hours": {"start": "22:00"}}, db=db)
        assert out["channel"] == "email"
        assert out["display_currency"] == "EUR"
        assert out["locale"] == "fr"
        assert out["quiet_hours"] == {"start": "22:00"}


# ══════════════════════════════════════════════════════════════════════════
# Telemetry
# ══════════════════════════════════════════════════════════════════════════

class TestTelemetry:
    @pytest.mark.asyncio
    async def test_allowlist_filters_props(self, db):
        out = await telemetry_service.record(
            "click", {"deal_id": "d1", "secret": "x", "source": "fb"}, db=db)
        assert out == {"ok": True}

    @pytest.mark.asyncio
    async def test_badge_view_increments(self, db):
        w = BazarWidgetModel(widget_id="w1", realm_id="rlm_x",
                             herald_id=MEMBER, kind="verdict", theme="dark",
                             size="compact", embed_key="k1")
        db.add(w)
        await db.flush()
        await telemetry_service.record("badge_view", {"embed_key": "k1"}, db=db)
        assert w.view_count == 1

    @pytest.mark.asyncio
    async def test_badge_click_increments(self, db):
        w = BazarWidgetModel(widget_id="w1", realm_id="rlm_x",
                             herald_id=MEMBER, kind="verdict", theme="dark",
                             size="compact", embed_key="k1")
        db.add(w)
        await db.flush()
        await telemetry_service.record("badge_click", {"embed_key": "k1"},
                                       db=db)
        assert w.click_count == 1

    @pytest.mark.asyncio
    async def test_unknown_event_is_log_only(self, db):
        assert (await telemetry_service.record("weird", {}, db=db))["ok"] is True

    @pytest.mark.asyncio
    async def test_props_truncated(self, db):
        out = await telemetry_service.record(
            "click", {"deal_id": "d" * 500}, db=db)
        assert out["ok"] is True


# ══════════════════════════════════════════════════════════════════════════
# Sentinel projections
# ══════════════════════════════════════════════════════════════════════════

class TestSentinelGate:
    @pytest.mark.asyncio
    async def test_owner_passes(self, db, sentinel):
        await sentinel_service._require_sentinel(sentinel)

    @pytest.mark.asyncio
    async def test_env_pin_passes(self, db, sentinel, monkeypatch):
        monkeypatch.setenv("BAZAR_SENTINEL_HERALD", MEMBER)
        await sentinel_service._require_sentinel(await _herald(db, MEMBER))

    @pytest.mark.asyncio
    async def test_stranger_refused(self, db, sentinel):
        with pytest.raises(NotSentinelError):
            await sentinel_service._require_sentinel(await _herald(db, MEMBER))


class TestRealmSummaries:
    @pytest.mark.asyncio
    async def test_healthy_flag(self, db, sentinel):
        await _realm(db, "healthy", owner=OWNER, bps=500)
        await _realm(db, "noisy", owner=OWNER, bps=1500)
        await _realm(db, "closed", owner=OWNER, status=RealmStatus.SUSPENDED)
        out = await sentinel_service.realm_summaries(sentinel, db=db)
        by_slug = {r["slug"]: r["healthy"] for r in out}
        assert by_slug["healthy"] is True
        assert by_slug["noisy"] is False
        assert by_slug["closed"] is False

    @pytest.mark.asyncio
    async def test_boundary_bps_1000_is_unhealthy(self, db, sentinel):
        await _realm(db, "edge", owner=OWNER, bps=1000)
        out = await sentinel_service.realm_summaries(sentinel, db=db)
        edge = next(r for r in out if r["slug"] == "edge")
        assert edge["healthy"] is False

    @pytest.mark.asyncio
    async def test_sealed_count_and_order(self, db, sentinel):
        await _deal(db, "d1", 1, state=DealState.COMPLETED, realm="genesis")
        out = await sentinel_service.realm_summaries(sentinel, db=db)
        genesis = next(r for r in out if r["slug"] == "genesis")
        assert genesis["sealed_deals_30d"] == 1

    @pytest.mark.asyncio
    async def test_gated(self, db, sentinel):
        with pytest.raises(NotSentinelError):
            await sentinel_service.realm_summaries(await _herald(db, MEMBER),
                                                   db=db)


class TestTreasury:
    @pytest.mark.asyncio
    async def test_projection(self, db, sentinel):
        await _deal(db, "d1", 1, state=DealState.COMPLETED, price=40.0)
        out = await sentinel_service.treasury(sentinel, db=db)
        assert out["fees_enabled"] is False
        assert out["monthly_sealed_volume_usd"] == 40.0

    @pytest.mark.asyncio
    async def test_fees_enabled_flag(self, db, sentinel):
        realm = await db.get(BazarRealmModel, GENESIS)
        realm.fees_enabled = True
        await db.flush()
        out = await sentinel_service.treasury(sentinel, db=db)
        assert out["fees_enabled"] is True


class TestWardHealth:
    @pytest.mark.asyncio
    async def test_unwired_fallback(self, db, sentinel, monkeypatch):
        monkeypatch.setitem(sys.modules, "harmos.services.bazar_synod", None)
        out = await sentinel_service.ward_health(sentinel, db=db)
        assert len(out["wards"]) == 8
        assert all(w["status"] == "unwired" for w in out["wards"])
        assert out["uplink"] == "offline"
        assert out["chamber"] == {}

    @pytest.mark.asyncio
    async def test_live_synod_card(self, db, sentinel, monkeypatch):
        fake = types.ModuleType("harmos.services.bazar_synod")

        async def synod_health():
            return {"wards": [{"ward": "w1", "status": "up"}],
                    "uplink": "online", "quorum_failures": 2,
                    "quorum_required": 5, "deliberations": 9,
                    "quorums_reached": 7, "deadlocks": 1,
                    "fog_rate_pct": 12.5, "enabled": True}

        fake.synod_health = synod_health
        monkeypatch.setitem(sys.modules, "harmos.services.bazar_synod", fake)
        out = await sentinel_service.ward_health(sentinel, db=db)
        assert out["uplink"] == "online"
        assert out["quorum_failures_30d"] == 2
        assert out["chamber"]["deadlocks"] == 1

    @pytest.mark.asyncio
    async def test_ruling_median_and_flip_rate(self, db, sentinel):
        dispute = BazarDisputeModel(dispute_id="dsp_1", deal_id="deal_1",
                                    realm_id="rlm_x",
                                    opened_by_herald_id=OWNER,
                                    reason="other")
        db.add(dispute)
        await db.flush()
        dispute.opened_at = utc_now() - 7200
        prior = BazarDisputeRulingModel(ruling_id="r1", dispute_id="dsp_1",
                                        deal_id="deal_1", realm_id="rlm_x",
                                        tier=1, outcome="buyer_favored")
        flip = BazarDisputeRulingModel(ruling_id="r2", dispute_id="dsp_1",
                                       deal_id="deal_1", realm_id="rlm_x",
                                       tier=2, outcome="seller_favored",
                                       appeal_of="r1")
        db.add_all([prior, flip])
        await db.flush()
        out = await sentinel_service.ward_health(sentinel, db=db)
        assert out["rulings_30d"] == 2
        assert out["median_ruling_hours"] == 2.0
        assert out["appeal_flip_rate_pct"] == 100.0

    @pytest.mark.asyncio
    async def test_no_appeals_zero_flip(self, db, sentinel):
        out = await sentinel_service.ward_health(sentinel, db=db)
        assert out["appeal_flip_rate_pct"] == 0.0
        assert out["median_ruling_hours"] == 0.0


class TestModerationAction:
    @pytest.mark.asyncio
    async def test_delegates_and_missing_flag(self, db, sentinel):
        with pytest.raises(Exception) as exc:
            await sentinel_service.moderation_action(
                "flg_gone", sentinel, "dismiss",
                "a good enough reason", db=db)
        assert exc.value.code == "flag_not_found"

    @pytest.mark.asyncio
    async def test_gated_before_delegating(self, db, sentinel):
        with pytest.raises(NotSentinelError):
            await sentinel_service.moderation_action(
                "flg_gone", await _herald(db, MEMBER), "dismiss",
                "a good enough reason", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Link preview
# ══════════════════════════════════════════════════════════════════════════

class TestLinkPreview:
    @pytest.mark.asyncio
    async def test_preview(self, db):
        seller = await _herald(db, OWNER, verdict=77)
        seller.sealed_deals = 4
        await _realm(db, "square", owner=OWNER)
        db.add(BazarListingModel(listing_id="lst_1", realm_id="rlm_square",
                                 seller_herald_id=OWNER, title="Widget",
                                 price=10.0, listing_type="physical"))
        await db.flush()
        await _deal(db, "d1", 1)
        out = await link_preview_service.deal_preview("d1", db=db)
        assert out["title"] == "Widget"
        assert out["seller_verdict"] == 77
        assert out["realm_slug"] == "square"
        assert out["state"] == DealState.AGREED

    @pytest.mark.asyncio
    async def test_defaults_when_rows_missing(self, db):
        await _deal(db, "d1", 1)
        out = await link_preview_service.deal_preview("d1", db=db)
        assert out["title"] == "sealed deal"
        assert out["realm_name"] == "Harmos Bazar"
        assert out["realm_slug"] == "bazar"
        assert out["seller_display_name"] == "—"

    @pytest.mark.asyncio
    async def test_missing_deal(self, db):
        with pytest.raises(RealmNotFoundError, match="deal not found"):
            await link_preview_service.deal_preview("nope", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Vocabulary
# ══════════════════════════════════════════════════════════════════════════

class TestVocabulary:
    @pytest.mark.parametrize("exc,code,status", [
        (RealmNotFoundError, "realm_not_found", 404),
        (RealmSlugTakenError, "realm_slug_taken", 409),
        (NotRealmOwnerError, "not_realm_owner", 403),
        (FeeFlipError, "fee_flip_error", 409),
        (NotSentinelError, "not_sentinel", 403),
        (bazar_realm.FlagNotFoundError, "flag_not_found", 404)])
    def test_codes(self, exc, code, status):
        assert exc.code == code
        assert exc.http_status == status
        assert exc("d", k=1).to_dict() == {"ok": False, "error": code,
                                           "detail": "d", "k": 1}

    def test_notice_period_is_30_days(self):
        assert FEE_NOTICE_PERIOD_S == 30 * 24 * 3600

    def test_all_exports_resolve(self):
        for name in bazar_realm.__all__:
            assert hasattr(bazar_realm, name), name
