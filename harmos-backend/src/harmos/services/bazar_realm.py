# -*- coding: utf-8 -*-
"""Harmos Bazar — Realm & Console Services (Drop 3, service half)
USPTO Patent Pending #63/915,788

Drop 2 built the transactional heart: auth, deals, court, reputation.
This module is everything the SCHEMA_REGISTRY promises that Drop 2 did
not own — the realm lifecycle, the owner console's aggregates, the
platform sentinel's projections, settings, telemetry, and the public
deal-link preview that powers the m00 growth funnel.

    RealmService      — create / rules / branding / the sealed fee flip
    DashboardService  — o16 command-deck aggregates (owner console)
    PrefsService      — m15 notification preferences
    TelemetryService  — m00/o21 funnel events, routed to real sinks
    SentinelService   — p22-p25 platform projections (sovereign-only)
    LinkPreviewService— the public, unauthenticated deal invite card

DOCTRINE CARRIED FORWARD FROM DROP 2
────────────────────────────────────
· _OwnedSession everywhere: injected session = caller commits; none = own.
· Nothing here mutates a Verdict, a seal, or a ruling. Console writes are
  ACCESS and CONFIG writes only — the Phase-0 lock, restated as code.
· Pilot honesty: where a metric has no store yet (moderation flags, OFAC
  block counters), we return an explicit zero and a code comment — never
  a fabricated number.
"""
from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal import ActorContext, SealWriter
from harmos.database import AsyncSessionLocal
from harmos.models.bazar import (
    BazarDealModel,
    BazarDisputeModel,
    BazarDisputeRulingModel,
    BazarHeraldModel,
    BazarListingModel,
    BazarNotificationPrefModel,
    BazarRealmMemberModel,
    BazarRealmModel,
    BazarVouchModel,
    BazarWidgetModel,
    DealState,
    DisputeState,
    HeraldStatus,
    MemberRole,
    RealmStatus,
    VouchStatus,
    utc_now,
)
from harmos.services.bazar_auth import _OwnedSession, herald_service



_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="bazar-realm",
    actor_assertion_digest="0" * 128,
)


async def _seal_bazar(session, obj, event_type: str, **extra) -> None:
    """Seal a bazar transition. Caller owns the transaction."""
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(session).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)
logger = logging.getLogger("harmos.bazar.realm")

GENESIS_REALM_ID = "rlm_bazar_genesis"
SECONDS_30D = 30 * 24 * 3600
SECONDS_7D = 7 * 24 * 3600
FEE_NOTICE_PERIOD_S = 30 * 24 * 3600   # the Covenant's 30 days, mechanical

_VALID_RULE_FIELDS = ("inspection_hours", "ship_within_hours",
                      "tier2_escalation_usd", "dispute_bond_usd",
                      "digital_auto_complete")
_VALID_BRAND_FIELDS = ("name", "tagline", "accent", "banner_r2_key")


# ==============================================================================
# EXCEPTIONS — same shape as Drop 2: .code / .http_status / .to_dict()
# ==============================================================================

class BazarRealmError(Exception):
    code = "realm_error"
    http_status = 400

    def __init__(self, detail: str, **context: Any):
        self.detail = detail
        self.context = context
        super().__init__(detail)

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": False, "error": self.code,
                "detail": self.detail, **self.context}


class RealmNotFoundError(BazarRealmError):
    code = "realm_not_found"
    http_status = 404


class RealmSlugTakenError(BazarRealmError):
    code = "realm_slug_taken"
    http_status = 409


class NotRealmOwnerError(BazarRealmError):
    code = "not_realm_owner"
    http_status = 403


class FeeFlipError(BazarRealmError):
    code = "fee_flip_error"
    http_status = 409


class NotSentinelError(BazarRealmError):
    code = "not_sentinel"
    http_status = 403


class FlagNotFoundError(BazarRealmError):
    code = "flag_not_found"
    http_status = 404


# ==============================================================================
# SECTION 1: REALM LIFECYCLE — creation, rules, branding, the fee flip
# ==============================================================================

class RealmService:
    """Realm writes are owner-only and deliberately narrow. A realm owner
    can shape their square — its rules, its look, its pricing future —
    and can never touch what the chain owns: Verdicts, seals, rulings."""

    async def _get_realm(self, s: AsyncSession, slug: str) -> BazarRealmModel:
        realm = (await s.execute(
            select(BazarRealmModel).where(BazarRealmModel.slug == slug)
        )).scalar_one_or_none()
        if realm is None:
            raise RealmNotFoundError(f"no realm at slug '{slug}'")
        return realm

    @staticmethod
    def _assert_owner(realm: BazarRealmModel, herald: BazarHeraldModel) -> None:
        if realm.owner_herald_id != herald.herald_id:
            raise NotRealmOwnerError("only the realm owner can do that")

    async def get_public(self, slug: str,
                         db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """The realm's public card — what harmos.ai/r/<slug> renders."""
        async with _OwnedSession(db) as (s, _):
            realm = await self._get_realm(s, slug)
            return realm.to_dict()

    async def create_realm(self, owner: BazarHeraldModel, slug: str,
                           name: str, tagline: Optional[str],
                           realm_type: str, accent: str,
                           owner_tenant_id: Optional[str] = None,
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        """Spin up a realm. The creator becomes owner (role=owner member
        row) and the realm starts ACTIVE — a square you just built should
        open for business. Genesis stays 'draft' because it is the demo
        square; new realms are real ones."""
        slug = slug.strip().lower()
        await herald_service.assert_trading_allowed(owner)
        async with _OwnedSession(db) as (s, owned):
            clash = (await s.execute(
                select(func.count(BazarRealmModel.realm_id)).where(
                    BazarRealmModel.slug == slug)
            )).scalar_one()
            if clash:
                raise RealmSlugTakenError(f"'{slug}' is already a realm")

            realm = BazarRealmModel(
                slug=slug, name=name.strip(), tagline=(tagline or None),
                realm_type=realm_type, status=RealmStatus.ACTIVE,
                owner_herald_id=owner.herald_id,
                # The login account that owns this realm. Distinct from the
                # trading identity above: a herald is a phone, a tenant is an
                # email, and realm-scoped routes resolve through this column.
                owner_tenant_id=owner_tenant_id,
                accent=accent,
                member_count=1, activated_at=utc_now(),
            )
            s.add(realm)
            await s.flush()

            member = BazarRealmMemberModel(
                realm_id=realm.realm_id, herald_id=owner.herald_id,
                role=MemberRole.OWNER)
            s.add(member)
            await s.flush()
            await _seal_bazar(s, member, "BAZAR_REALM_MEMBER_JOINED",
                              role=str(member.role),
                              herald_id=member.herald_id)

            # A new realm owner's home square defaults to the one they made.
            if not owner.home_realm_id:
                owner.home_realm_id = realm.realm_id
                owner.updated_at = utc_now()
                await _seal_bazar(s, owner, "BAZAR_HERALD_HOME_REALM_SET",
                                  home_realm_id=realm.realm_id,
                                  realm_id=realm.realm_id)

            await _seal_bazar(s, realm, "BAZAR_REALM_CREATED",
                              slug=slug, name=realm.name,
                              realm_type=realm.realm_type,
                              owner_tenant_id=owner_tenant_id or "")
            if owned:
                await s.flush()
            logger.info("realm created: %s (%s) by %s",
                        realm.realm_id, slug, owner.herald_id)
            if owner_tenant_id:
                invalidate_realm_owner_cache(owner_tenant_id)
            return realm.to_dict()

    async def update_rules(self, slug: str, owner: BazarHeraldModel,
                           fields: Dict[str, Any],
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        """o17 rule-engine config. The Tier-1 court reads these per realm,
        so a rule change here changes future rulings — never past ones.
        The sealed rulings of yesterday keep the rules of yesterday."""
        async with _OwnedSession(db) as (s, owned):
            realm = await self._get_realm(s, slug)
            self._assert_owner(realm, owner)
            changed = {}
            for key in _VALID_RULE_FIELDS:
                value = fields.get(key)
                if value is not None:
                    setattr(realm, key, value)
                    changed[key] = value
            realm.updated_at = utc_now()
            await _seal_bazar(s, realm, "BAZAR_REALM_RULES_UPDATED",
                              inspection_hours=realm.inspection_hours,
                              ship_within_hours=realm.ship_within_hours)
            if owned:
                await s.flush()
            logger.info("realm %s rules updated by %s: %s",
                        realm.realm_id, owner.herald_id, sorted(changed))
            return realm.to_dict()

    async def update_branding(self, slug: str, owner: BazarHeraldModel,
                              fields: Dict[str, Any],
                              db: Optional[AsyncSession] = None
                              ) -> Dict[str, Any]:
        """o20 branding. Accent is free choice; protocol glyphs stay cyan —
        that rule lives in the frontend, not here."""
        async with _OwnedSession(db) as (s, owned):
            realm = await self._get_realm(s, slug)
            self._assert_owner(realm, owner)
            for key in _VALID_BRAND_FIELDS:
                value = fields.get(key)
                if value is not None:
                    setattr(realm, key, value)
            realm.updated_at = utc_now()
            await _seal_bazar(s, realm, "BAZAR_REALM_BRANDING_UPDATED",
                              accent=realm.accent)
            if owned:
                await s.flush()
            return realm.to_dict()

    async def arm_fee_flip(self, slug: str, owner: BazarHeraldModel,
                           fee_seal_usd: float, free_seals_per_month: int,
                           fee_escrow_pct: float,
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        """The Covenant, made mechanical. Two phases on one endpoint:

        PHASE A (notice not yet published): records the proposed fee table
        and seals the 30-day notice timestamp. Fees remain disabled.

        PHASE B (notice published, 30 days elapsed): applies the pending
        table and flips fees_enabled. Before 30 days the endpoint reports
        the countdown and changes nothing — no admin, owner, or platform
        process can shorten the wait.
        """
        async with _OwnedSession(db) as (s, owned):
            realm = await self._get_realm(s, slug)
            self._assert_owner(realm, owner)
            now = utc_now()

            if realm.fees_enabled:
                raise FeeFlipError("fees are already enabled on this realm")

            if realm.fee_flip_notice_at is None:
                pending = {
                    "fee_seal_usd": fee_seal_usd,
                    "free_seals_per_month": free_seals_per_month,
                    "fee_escrow_pct": fee_escrow_pct,
                    "proposed_at": now,
                    "proposed_by": owner.herald_id,
                }
                settings = dict(realm.settings or {})
                settings["pending_fees"] = pending
                realm.settings = settings
                realm.fee_flip_notice_at = now
                realm.updated_at = now
                await _seal_bazar(s, realm, "BAZAR_REALM_FEE_FLIP_ARMED",
                                  fee_seal_usd=fee_seal_usd,
                                  free_seals_per_month=free_seals_per_month,
                                  fee_escrow_pct=fee_escrow_pct)
                if owned:
                    await s.flush()
                logger.warning(
                    "fee flip ARMED on %s by %s — enables at %s",
                    realm.realm_id, owner.herald_id,
                    time.strftime("%Y-%m-%d",
                                  time.gmtime(now + FEE_NOTICE_PERIOD_S)))
                return {"ok": True, "armed": True, "enabled": False,
                        "notice_at": now,
                        "enables_at": now + FEE_NOTICE_PERIOD_S,
                        "pending_fees": pending}

            enables_at = realm.fee_flip_notice_at + FEE_NOTICE_PERIOD_S
            if now < enables_at:
                return {"ok": True, "armed": True, "enabled": False,
                        "notice_at": realm.fee_flip_notice_at,
                        "enables_at": enables_at,
                        "seconds_remaining": int(enables_at - now),
                        "pending_fees": (realm.settings or {})
                        .get("pending_fees")}

            pending = (realm.settings or {}).get("pending_fees") or {}
            realm.fee_seal_usd = float(pending.get("fee_seal_usd", 0.10))
            realm.free_seals_per_month = int(
                pending.get("free_seals_per_month", 5))
            realm.fee_escrow_pct = float(pending.get("fee_escrow_pct", 1.5))
            realm.fees_enabled = True
            realm.updated_at = now
            await _seal_bazar(s, realm, "BAZAR_REALM_FEES_ENABLED",
                              fee_seal_usd=realm.fee_seal_usd,
                              free_seals_per_month=realm.free_seals_per_month,
                              fee_escrow_pct=realm.fee_escrow_pct)
            if owned:
                await s.flush()
            logger.warning("fees ENABLED on realm %s (covenant notice served)",
                           realm.realm_id)
            return {"ok": True, "armed": True, "enabled": True,
                    "notice_at": realm.fee_flip_notice_at,
                    "enabled_at": now,
                    "fees": {"fee_seal_usd": realm.fee_seal_usd,
                             "free_seals_per_month":
                                 realm.free_seals_per_month,
                             "fee_escrow_pct": realm.fee_escrow_pct}}


# ==============================================================================
# SECTION 2: OWNER DASHBOARD — the o16 aggregates
# ==============================================================================

class DashboardService:
    """Every number here is a query over rows the chain already owns.
    The dashboard is a lens, never a ledger — if an aggregate looks wrong,
    the rows are the truth and the aggregate is recomputed."""

    async def _require_console_access(
            self, s: AsyncSession, realm: BazarRealmModel,
            herald: BazarHeraldModel) -> None:
        if realm.owner_herald_id == herald.herald_id:
            return
        member = (await s.execute(
            select(BazarRealmMemberModel).where(
                BazarRealmMemberModel.realm_id == realm.realm_id,
                BazarRealmMemberModel.herald_id == herald.herald_id,
                BazarRealmMemberModel.is_active.is_(True),
                BazarRealmMemberModel.role.in_(
                    [MemberRole.OWNER, MemberRole.MODERATOR]))
        )).scalar_one_or_none()
        if member is None:
            raise NotRealmOwnerError(
                "the console is for the realm owner and moderators")

    @staticmethod
    def _state_label(deal: BazarDealModel, now: float) -> str:
        """Human state for the live tape — mirrors the frontend's chips."""
        if deal.state == DealState.DRAFT:
            return "DRAFT"
        if deal.state == DealState.AGREED:
            if deal.ship_deadline_at and deal.ship_deadline_at > now:
                hours = int((deal.ship_deadline_at - now) / 3600)
                return f"AWAITING SHIPMENT · {hours}H LEFT"
            return "AWAITING SHIPMENT"
        if deal.state == DealState.PROOF_SEALED:
            return "PAYMENT SEALED"
        if deal.state == DealState.SHIPPED:
            return "IN TRANSIT"
        if deal.state == DealState.DELIVERED:
            if deal.inspection_ends_at and deal.inspection_ends_at > now:
                hours = int((deal.inspection_ends_at - now) / 3600)
                return f"IN INSPECTION · {hours}H LEFT"
            return "DELIVERED"
        if deal.state == DealState.COMPLETED:
            return "SEALED"
        if deal.state == DealState.DISPUTED:
            return "IN COURT"
        if deal.state == DealState.RESOLVED:
            return "RULED"
        if deal.state == DealState.CANCELLED:
            return "CANCELLED"
        return str(deal.state).upper()

    async def require_console(self, slug: str, herald: BazarHeraldModel,
                              db: Optional[AsyncSession] = None
                              ) -> Dict[str, Any]:
        """The router's gate for every owner-console route (roster, dispute
        monitor, member actions, widget minting). Returns the realm's
        identity projection; raises NotRealmOwnerError (403) or
        RealmNotFoundError (404) before the route touches anything else."""
        async with _OwnedSession(db) as (s, _):
            realm = (await s.execute(
                select(BazarRealmModel).where(BazarRealmModel.slug == slug)
            )).scalar_one_or_none()
            if realm is None:
                raise RealmNotFoundError(f"no realm named '{slug}'")
            await self._require_console_access(s, realm, herald)
            return {"realm_id": realm.realm_id, "slug": realm.slug,
                    "name": realm.name,
                    "owner_herald_id": realm.owner_herald_id}

    async def dashboard(self, slug: str, viewer: BazarHeraldModel,
                        db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        async with _OwnedSession(db) as (s, _):
            realm = (await s.execute(
                select(BazarRealmModel).where(BazarRealmModel.slug == slug)
            )).scalar_one_or_none()
            if realm is None:
                raise RealmNotFoundError(f"no realm at slug '{slug}'")
            await self._require_console_access(s, realm, viewer)

            now = utc_now()
            ago_30d = now - SECONDS_30D
            ago_7d = now - SECONDS_7D
            terminal = [DealState.COMPLETED, DealState.RESOLVED,
                        DealState.CANCELLED]

            sealed_30d = int((await s.execute(
                select(func.count(BazarDealModel.deal_id)).where(
                    BazarDealModel.realm_id == realm.realm_id,
                    BazarDealModel.state.in_([DealState.COMPLETED,
                                              DealState.RESOLVED]),
                    BazarDealModel.created_at >= ago_30d)
            )).scalar_one())

            volume_30d = float((await s.execute(
                select(func.coalesce(func.sum(BazarDealModel.price_usd_ref),
                                     0.0)).where(
                    BazarDealModel.realm_id == realm.realm_id,
                    BazarDealModel.state.in_([DealState.COMPLETED,
                                              DealState.RESOLVED]),
                    BazarDealModel.created_at >= ago_30d)
            )).scalar_one())

            active_members = int((await s.execute(
                select(func.count(BazarRealmMemberModel.id)).where(
                    BazarRealmMemberModel.realm_id == realm.realm_id,
                    BazarRealmMemberModel.is_active.is_(True))
            )).scalar_one())

            member_ids_sq = select(BazarRealmMemberModel.herald_id).where(
                BazarRealmMemberModel.realm_id == realm.realm_id,
                BazarRealmMemberModel.is_active.is_(True))

            herald_90_plus = int((await s.execute(
                select(func.count(BazarHeraldModel.herald_id)).where(
                    BazarHeraldModel.herald_id.in_(member_ids_sq),
                    BazarHeraldModel.verdict >= 90)
            )).scalar_one())

            median_verdict = 0.0
            verdicts = (await s.execute(
                select(BazarHeraldModel.verdict).where(
                    BazarHeraldModel.herald_id.in_(member_ids_sq))
            )).scalars().all()
            if verdicts:
                ordered = sorted(int(v) for v in verdicts)
                mid = len(ordered) // 2
                median_verdict = float(
                    ordered[mid] if len(ordered) % 2
                    else (ordered[mid - 1] + ordered[mid]) / 2)

            new_heralds_7d = int((await s.execute(
                select(func.count(BazarRealmMemberModel.id)).where(
                    BazarRealmMemberModel.realm_id == realm.realm_id,
                    BazarRealmMemberModel.joined_at >= ago_7d)
            )).scalar_one())

            vouches_staked = int((await s.execute(
                select(func.count(BazarVouchModel.id)).where(
                    BazarVouchModel.voucher_herald_id.in_(member_ids_sq),
                    BazarVouchModel.status == VouchStatus.STAKED)
            )).scalar_one())

            tape = (await s.execute(
                select(BazarDealModel).where(
                    BazarDealModel.realm_id == realm.realm_id,
                    BazarDealModel.state.notin_([DealState.CANCELLED]))
                .order_by(desc(BazarDealModel.updated_at)).limit(12)
            )).scalars().all()
            deal_flow = []
            for deal in tape:
                listing = (await s.execute(
                    select(BazarListingModel).where(
                        BazarListingModel.listing_id == deal.listing_id)
                )).scalar_one_or_none()
                counterparty = (await s.execute(
                    select(BazarHeraldModel).where(
                        BazarHeraldModel.herald_id == deal.seller_herald_id)
                )).scalar_one_or_none()
                deal_flow.append({
                    "deal_id": deal.deal_id,
                    "deal_no": deal.deal_no,
                    "title": listing.title if listing else "deal",
                    "price": deal.price,
                    "currency": deal.currency,
                    "state": deal.state,
                    "state_label": self._state_label(deal, now),
                    "counterparty_name": (counterparty.display_name
                                          if counterparty else "—"),
                    "counterparty_verdict": (counterparty.verdict
                                             if counterparty else 0),
                    "my_role": "seller",
                    "updated_at": deal.updated_at,
                })

            return {
                "realm": realm.to_dict(),
                "sealed_deals_30d": sealed_30d,
                "volume_sealed_usd_30d": round(volume_30d, 2),
                "dispute_rate_bps": realm.dispute_rate_bps,
                "active_members": active_members,
                "herald_90_plus": herald_90_plus,
                "median_verdict": median_verdict,
                "new_heralds_7d": new_heralds_7d,
                "vouches_staked": vouches_staked,
                # OFAC blocks are refused before any row exists (Drop 2
                # doctrine) — there is deliberately nothing to count yet.
                "ofac_blocks_30d": 0,
                "deal_flow": deal_flow,
            }


# ==============================================================================
# SECTION 3: NOTIFICATION PREFS — the m15 settings page
# ==============================================================================

class PrefsService:
    """One row per herald, created lazily with the pilot defaults:
    WhatsApp, deal events only, marketing permanently off by design."""

    async def get_prefs(self, herald_id: str,
                        db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        async with _OwnedSession(db) as (s, owned):
            prefs = await s.get(BazarNotificationPrefModel, herald_id)
            if prefs is None:
                prefs = BazarNotificationPrefModel(herald_id=herald_id)
                s.add(prefs)
                # The projection below reads column defaults, which only
                # exist after an INSERT. A flush is not a commit.
                await s.flush()
            return prefs.to_dict()

    async def update_prefs(self, herald_id: str, fields: Dict[str, Any],
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        async with _OwnedSession(db) as (s, owned):
            prefs = await s.get(BazarNotificationPrefModel, herald_id)
            if prefs is None:
                prefs = BazarNotificationPrefModel(herald_id=herald_id)
                s.add(prefs)
                await s.flush()
            if fields.get("channel") is not None:
                prefs.channel = fields["channel"]
            if fields.get("events") is not None:
                merged = dict(BazarNotificationPrefModel.DEFAULT_EVENTS)
                merged.update(prefs.events or {})
                merged.update(fields["events"])
                merged["marketing"] = False  # not a setting; a promise
                prefs.events = merged
            if fields.get("quiet_hours") is not None:
                prefs.quiet_hours = fields["quiet_hours"]
            if fields.get("display_currency") is not None:
                prefs.display_currency = fields["display_currency"]
            if fields.get("locale") is not None:
                prefs.locale = fields["locale"]
            prefs.updated_at = utc_now()
            if owned:
                await s.flush()
            return prefs.to_dict()


# ==============================================================================
# SECTION 4: FUNNEL TELEMETRY — events routed to real sinks
# ==============================================================================

class TelemetryService:
    """The growth loop in numbers. Where a durable sink exists, the event
    lands in it (badge views/clicks are columns on the widget row — they
    power o21 directly). Where none exists yet, the event is a structured
    log line: queryable from the gateway log, zero schema churn in pilot.
    No PII is accepted — props are whitelisted and truncated."""

    _PROP_ALLOWLIST = {"deal_id", "embed_key", "listing_id", "realm_slug",
                       "ref", "source"}
    _MAX_PROP_LEN = 128

    async def record(self, event: str, props: Dict[str, Any],
                     db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        clean = {k: str(v)[: self._MAX_PROP_LEN]
                 for k, v in (props or {}).items()
                 if k in self._PROP_ALLOWLIST}
        if event == "badge_view" and clean.get("embed_key"):
            from harmos.services.bazar_reputation import widget_service
            await widget_service.record_view(clean["embed_key"], db=db)
        elif event == "badge_click" and clean.get("embed_key"):
            from harmos.services.bazar_reputation import widget_service
            await widget_service.record_click(clean["embed_key"], db=db)
        logger.info("funnel %s %s", event, clean)
        return {"ok": True}


# ==============================================================================
# SECTION 5: PLATFORM SENTINEL — p22-p25 sovereign-only projections
# ==============================================================================
#
# Pilot access rule: the sentinel console answers to the genesis realm owner
# (the first human — the operator). When the operator plane lands, this
# gate is replaced by its auth, and this comment comes down.

class SentinelService:

    async def _require_sentinel(self, herald: BazarHeraldModel) -> None:
        genesis_owner = os.getenv("BAZAR_SENTINEL_HERALD", "").strip()
        if genesis_owner and herald.herald_id == genesis_owner:
            return
        async with _OwnedSession(None) as (s, _):
            realm = await s.get(BazarRealmModel, GENESIS_REALM_ID)
        if realm is None or realm.owner_herald_id != herald.herald_id:
            raise NotSentinelError(
                "the sentinel console is the operator's surface")

    async def realm_summaries(self, herald: BazarHeraldModel,
                              db: Optional[AsyncSession] = None
                              ) -> List[Dict[str, Any]]:
        await self._require_sentinel(herald)
        async with _OwnedSession(db) as (s, _):
            realms = (await s.execute(
                select(BazarRealmModel).order_by(BazarRealmModel.created_at)
            )).scalars().all()
            ago_30d = utc_now() - SECONDS_30D
            out = []
            for realm in realms:
                sealed_30d = int((await s.execute(
                    select(func.count(BazarDealModel.deal_id)).where(
                        BazarDealModel.realm_id == realm.realm_id,
                        BazarDealModel.state.in_([DealState.COMPLETED,
                                                  DealState.RESOLVED]),
                        BazarDealModel.created_at >= ago_30d)
                )).scalar_one())
                healthy = (realm.status == RealmStatus.ACTIVE
                           and realm.dispute_rate_bps < 1000)
                out.append({
                    "realm_id": realm.realm_id,
                    "slug": realm.slug,
                    "name": realm.name,
                    "realm_type": realm.realm_type,
                    "member_count": realm.member_count,
                    "sealed_deals_30d": sealed_30d,
                    "dispute_rate_bps": realm.dispute_rate_bps,
                    "healthy": healthy,
                })
            return out

    async def treasury(self, herald: BazarHeraldModel,
                       db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """p24 — fee projection while fees are disabled. The figures are
        arithmetic over sealed volume: a clearly labelled projection,
        never booked revenue."""
        await self._require_sentinel(herald)
        async with _OwnedSession(db) as (s, _):
            ago_30d = utc_now() - SECONDS_30D
            volume = float((await s.execute(
                select(func.coalesce(func.sum(BazarDealModel.price_usd_ref),
                                     0.0)).where(
                    BazarDealModel.state.in_([DealState.COMPLETED,
                                              DealState.RESOLVED]),
                    BazarDealModel.created_at >= ago_30d)
            )).scalar_one())
            realms = (await s.execute(
                select(BazarRealmModel).where(
                    BazarRealmModel.fees_enabled.is_(True))
            )).scalars().all()
            fees_enabled = bool(realms)
            return {
                "fees_enabled": fees_enabled,
                "monthly_sealed_volume_usd": round(volume, 2),
            }

    async def ward_health(self, herald: BazarHeraldModel,
                          db: Optional[AsyncSession] = None
                          ) -> Dict[str, Any]:
        """p25 — court heartbeat. Drop 4: the ward cards are REAL —
        per-seat health, p50 latency, and last vote come from the
        Synod's measured call history, and the chamber counters
        (quorums, deadlocks, fog rate) from its deliberation log. If
        the synod module cannot answer, the cards fall back to the
        pilot's honest 'unwired' — never a flattering fake uptime."""
        await self._require_sentinel(herald)
        async with _OwnedSession(db) as (s, _):
            ago_30d = utc_now() - SECONDS_30D

            rulings = (await s.execute(
                select(BazarDisputeRulingModel).where(
                    BazarDisputeRulingModel.created_at >= ago_30d)
            )).scalars().all()
            rulings_30d = len(rulings)

            durations: List[float] = []
            flips = 0
            appeals = 0
            for ruling in rulings:
                dispute = (await s.execute(
                    select(BazarDisputeModel).where(
                        BazarDisputeModel.dispute_id == ruling.dispute_id)
                )).scalar_one_or_none()
                if dispute is not None and dispute.opened_at:
                    durations.append(
                        max(0.0, ruling.created_at - dispute.opened_at)
                        / 3600.0)
                if ruling.appeal_of:
                    appeals += 1
                    prior = next(
                        (r for r in rulings
                         if r.ruling_id == ruling.appeal_of), None)
                    if prior and prior.outcome != ruling.outcome:
                        flips += 1
            durations.sort()
            median_hours = (durations[len(durations) // 2]
                            if len(durations) % 2 and durations else
                            (sum(durations[-2:]) / 2 if durations else 0.0))
            flip_rate = (100.0 * flips / appeals) if appeals else 0.0

        # ── The live Synod card (Drop 4) ────────────────────────────
        try:
            from harmos.services.bazar_synod import synod_health
            synod = await synod_health()
            wards = synod["wards"]
            uplink = synod["uplink"]
            quorum_failures = int(synod.get("quorum_failures") or 0)
            chamber = {
                "enabled": synod.get("enabled", True),
                "quorum_required": synod.get("quorum_required"),
                "deliberations": synod.get("deliberations", 0),
                "quorums_reached": synod.get("quorums_reached", 0),
                "deadlocks": synod.get("deadlocks", 0),
                "fog_rate_pct": synod.get("fog_rate_pct", 0.0),
                "last_deliberation_at": synod.get(
                    "last_deliberation_at"),
                "uplink_latency_ms": synod.get("uplink_latency_ms"),
                "models_available": synod.get("models_available", 0),
                "ollama_base": synod.get("ollama_base"),
            }
        except Exception:  # noqa: BLE001 — the honest pilot fallback
            logger.exception("synod_health unavailable — reporting "
                             "wards as unwired")
            wards = [
                {"ward": f"ward-{i + 1}", "specialty": "synod",
                 "status": "unwired", "p50_ms": None}
                for i in range(8)
            ]
            uplink = "offline"
            quorum_failures = 0
            chamber = {}

        return {
            "wards": wards,
            "rulings_30d": rulings_30d,
            "median_ruling_hours": round(median_hours, 2),
            "appeal_flip_rate_pct": round(flip_rate, 1),
            "quorum_failures_30d": quorum_failures,
            "model_drift_flags": 0,
            "noorix_model": os.getenv("NOORIX_MODEL", "noorix:latest"),
            "uplink": uplink,
            "chamber": chamber,
        }

    async def moderation_action(self, flag_id: str, herald: BazarHeraldModel,
                                action: str, reason: str,
                                db: Optional[AsyncSession] = None
                                ) -> Dict[str, Any]:
        """p23 — the one human hammer. Drop 4: the flags plane is real.
        This routes to it; the service re-checks the sentinel gate,
        validates the action vocabulary, and applies the mechanic
        (suspend passport / close roster row / record) atomically with
        the resolution record. 404 only when the flag genuinely does
        not exist."""
        await self._require_sentinel(herald)
        from harmos.services.bazar_flags import flag_service
        return await flag_service.act_on_flag(
            flag_id, herald, action, reason, db=db)


# ==============================================================================
# SECTION 6: DEAL LINK PREVIEW — the m00 funnel card
# ==============================================================================

class LinkPreviewService:
    """What a stranger sees when a deal link is pasted into a chat. Public,
    unauthenticated, deliberately minimal: enough to trust the invite,
    nothing that leaks PII. Only draft/agreed deals are joinable — a
    preview of a finished deal is a receipt, not an invitation."""

    async def deal_preview(self, deal_id: str,
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        async with _OwnedSession(db) as (s, _):
            deal = (await s.execute(
                select(BazarDealModel).where(
                    BazarDealModel.deal_id == deal_id)
            )).scalar_one_or_none()
            if deal is None:
                raise RealmNotFoundError("deal not found")

            listing = (await s.execute(
                select(BazarListingModel).where(
                    BazarListingModel.listing_id == deal.listing_id)
            )).scalar_one_or_none()
            realm = await s.get(BazarRealmModel, deal.realm_id)
            seller = (await s.execute(
                select(BazarHeraldModel).where(
                    BazarHeraldModel.herald_id == deal.seller_herald_id)
            )).scalar_one_or_none()

            return {
                "deal_id": deal.deal_id,
                "title": listing.title if listing else "sealed deal",
                "price": deal.price,
                "currency": deal.currency,
                "listing_type": deal.listing_type,
                "realm_name": realm.name if realm else "Harmos Bazar",
                "realm_slug": realm.slug if realm else "bazar",
                "seller_display_name": (seller.display_name
                                        if seller else "—"),
                "seller_verdict": seller.verdict if seller else 0,
                "seller_sealed_deals": seller.sealed_deals if seller else 0,
                "seller_disputes_lost": (seller.disputes_lost
                                         if seller else 0),
                "state": deal.state,
            }


# ==============================================================================
# SECTION 7: SINGLETONS
# ==============================================================================

realm_service = RealmService()
dashboard_service = DashboardService()
prefs_service = PrefsService()
telemetry_service = TelemetryService()
sentinel_service = SentinelService()
link_preview_service = LinkPreviewService()


__all__ = [
    "BazarRealmError", "RealmNotFoundError", "RealmSlugTakenError",
    "NotRealmOwnerError", "FeeFlipError", "NotSentinelError",
    "FlagNotFoundError",
    "RealmService", "DashboardService", "PrefsService",
    "TelemetryService", "SentinelService", "LinkPreviewService",
    "realm_service", "dashboard_service", "prefs_service",
    "telemetry_service", "sentinel_service", "link_preview_service",
]

# ==============================================================================
# REALM OWNERSHIP RESOLUTION
# ==============================================================================
# A login account (identity_users.tenant_id, an email) may own a realm
# (bazar_realms.owner_tenant_id). The two identity systems — email for login,
# phone for trading — share no column, so ownership is the explicit edge.
#
# Cached for 60 seconds because every realm-scoped request asks. Invalidated
# explicitly whenever a realm is created or its owner changes; a stale cache
# would grant or deny access on a fact that is no longer true.
#
# Fail-closed: a database error resolves to None, which the dependency turns
# into 403. An unreadable ownership table must never mean "allow".

_REALM_OWNER_TTL_SECONDS: float = 60.0
_realm_owner_cache: dict[str, tuple[float, Optional[str]]] = {}


def invalidate_realm_owner_cache(tenant_id: Optional[str] = None) -> None:
    """Drop one tenant's cached realm, or the whole cache."""
    if tenant_id is None:
        _realm_owner_cache.clear()
    else:
        _realm_owner_cache.pop(tenant_id, None)


async def primary_realm_for_tenant(
    tenant_id: str, db: Optional[AsyncSession] = None
) -> Optional[str]:
    """The realm this login account owns, or None.

    One indexed query, bounded staleness. Returns the oldest realm when a
    tenant owns several, so the answer is deterministic rather than whichever
    row the planner happened to return first.
    """
    if not tenant_id:
        return None

    now = time.monotonic()
    cached = _realm_owner_cache.get(tenant_id)
    if cached is not None and (now - cached[0]) < _REALM_OWNER_TTL_SECONDS:
        return cached[1]

    try:
        async with _OwnedSession(db) as (s, _):
            realm_id = (await s.execute(
                select(BazarRealmModel.realm_id)
                .where(BazarRealmModel.owner_tenant_id == tenant_id)
                .order_by(BazarRealmModel.created_at.asc())
                .limit(1)
            )).scalar_one_or_none()
    except Exception as exc:  # noqa: BLE001 — fail closed, never 500
        logger.warning("realm owner lookup failed for %s: %s", tenant_id, exc)
        return None

    _realm_owner_cache[tenant_id] = (now, realm_id)
    return realm_id

