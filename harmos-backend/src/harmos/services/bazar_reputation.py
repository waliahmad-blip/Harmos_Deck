# -*- coding: utf-8 -*-
"""
Harmos BAZAR Reputation Service — Verdicts, Vouches, Realm Scores
==================================================================
USPTO Patent Application #63/915,788

The reputation plane. Reputation in Harmos Bazar is not a rating — nobody
stars anybody. It is a ledger of sealed outcomes read through three
lenses:

    VERDICT (0-100, per Herald, global)
        Starts at 50 (unproven). Moves ONLY via apply_verdict_delta,
        which is called only from sealed events: completed deals (+1),
        disputes won (+2) / lost (-8), contested marks (-2), vouch
        outcomes (+1 / -3). Nothing and nobody edits a Verdict directly —
        not support, not the realm owner, not the platform.

    VOUCH (one Herald stakes their Verdict on a newcomer's word)
        Vouchee's first 3 deals stay clean → voucher +1.
        Vouchee loses a dispute inside the window → voucher -3.
        The asymmetry is the Phase-0 lock: vouching must feel expensive,
        or it inflates into noise. One stake per pair EVER (re-vouching
        after a break would launder the history), no self-vouching, no
        vouching someone who vouches you (rings).

    REALM SCORE (0-100, per realm)
        The aggregate health of a market: member-weighted Verdict average
        discounted by dispute rate. Recomputable from the chain at any
        moment — the cached column is a rendering convenience, never the
        source of truth.

This module also owns the growth surfaces that READ reputation: widget
badges (o21), leaderboards (m14), and the passport projection (m03).
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal import ActorContext, SealWriter
from harmos.database import AsyncSessionLocal
from harmos.models.bazar import (
    BazarDealEventModel,
    BazarDealModel,
    BazarDisputeModel,
    BazarHeraldModel,
    BazarListingModel,
    BazarModerationFlagModel,
    BazarRealmMemberModel,
    BazarRealmModel,
    BazarVouchModel,
    BazarWidgetModel,
    DealState,
    DisputeState,
    HeraldStatus,
    ListingStatus,
    RealmStatus,
    VouchStatus,
    sha512_hex,
    utc_now,
)
from harmos.services.bazar_deals import (
    DEAL_COMPLETED_DELTA,
    register_deal_observer,
)
# Phase 22 — the shared trust vocabulary (leaf module: no cycle risk;
# this file's bazar_deals import above is the only service edge).
from harmos.services.bazar_trust import herald_trust, herald_trust_map



_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="bazar-reputation",
    actor_assertion_digest="0" * 128,
)


async def _seal_bazar(session, obj, event_type: str, **extra) -> None:
    """Seal a bazar transition. Caller owns the transaction.

    Arms obj explicitly + every dirty sealed entity before flushing.
    """
    from harmos.lib.seal.guard import TARGETS_KEY
    from harmos.lib.seal.mixin import SealedEntityMixin
    session.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())
    for instance in list(session.dirty):
        if isinstance(instance, SealedEntityMixin):
            session.info.setdefault(TARGETS_KEY, set()).add(instance.seal_key())
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(session).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)


def _arm(db, obj) -> None:
    """Register a target for the guard without flushing."""
    from harmos.lib.seal.guard import TARGETS_KEY
    db.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())
logger = logging.getLogger("harmos.bazar.reputation")

# ==============================================================================
# SECTION 0: CONSTANTS — the reputation economy's numbers
# ==============================================================================

VOUCH_WINDOW_DEALS = 3            # observation window (Phase-0 lock)
VOUCH_HONORED_DELTA = 1           # voucher's reward for a clean vouchee
VOUCH_BROKEN_DELTA = -3           # voucher's cost when the vouchee falls
VOUCH_MIN_VERDICT = 55            # below this you may not stake on others
VOUCH_MAX_ACTIVE_PER_VOUCHER = 3  # one voice, few stakes — scarcity
DISPUTE_WON_DELTA = 2             # mirrored from court for recompute
DISPUTE_LOST_DELTA = -8
CONTESTED_MARK_DELTA = -2
STARTING_VERDICT = 50
VERDICT_FLOOR = 0
VERDICT_CEILING = 100
LEADERBOARD_MIN_DEALS = 1         # below this you are unranked, not shamed
WIDGET_VIEW_THROTTLE_S = 300      # one impression per 5 min per viewer
GENESIS_REALM_ID = "rlm_bazar_genesis"


# ==============================================================================
# SECTION 1: EXCEPTIONS
# ==============================================================================

class BazarReputationError(Exception):
    code = "reputation_error"
    http_status = 400

    def __init__(self, message: str, **context: Any) -> None:
        super().__init__(message)
        self.message = message
        self.context = context

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": False, "error": self.code, "message": self.message,
                "context": self.context}


class VouchNotAllowedError(BazarReputationError):
    code = "vouch_not_allowed"
    http_status = 409


class VouchNotFoundError(BazarReputationError):
    code = "vouch_not_found"
    http_status = 404


class WidgetNotFoundError(BazarReputationError):
    code = "widget_not_found"
    http_status = 404


class HeraldNotFoundError(BazarReputationError):
    code = "herald_not_found"
    http_status = 404


# ==============================================================================
# SECTION 2: SESSION HELPER (shared contract)
# ==============================================================================

class _OwnedSession:
    """Yields the injected session (caller commits) or opens and commits
    its own. Same contract as the other bazar services."""

    def __init__(self, db: Optional[AsyncSession]) -> None:
        self._injected = db
        self._owned: Optional[AsyncSession] = None

    async def __aenter__(self) -> Tuple[AsyncSession, bool]:
        if self._injected is not None:
            return self._injected, False
        self._owned = AsyncSessionLocal()
        return self._owned, True

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._owned is None:
            return
        try:
            if exc_type is None:
                await self._owned.commit()
            else:
                await self._owned.rollback()
        finally:
            await self._owned.close()


# ==============================================================================
# SECTION 3: VOUCH ECONOMICS — the expensive word
# ==============================================================================

class VouchService:
    """Vouching: staking your Verdict on someone else's word.

    Lifecycle: STAKED → HONORED (window survived) | BROKEN (dispute lost
    in window) | RELEASED (vouchee suspended/burned or manual release).
    Observation arrives via the deal-observer bus — vouches watch sealed
    outcomes, not promises.
    """

    async def vouch(self, voucher: BazarHeraldModel,
                    vouchee_herald_id: str,
                    realm_id: str = GENESIS_REALM_ID,
                    note: Optional[str] = None,
                    db: Optional[AsyncSession] = None
                    ) -> BazarVouchModel:
        """Stake a vouch. Every guard below exists because vouches are the
        attack surface for reputation inflation — a farm of fake accounts
        vouching each other up must be structurally pointless."""
        if voucher.herald_id == vouchee_herald_id:
            raise VouchNotAllowedError("you cannot vouch for yourself")
        if int(voucher.verdict) < VOUCH_MIN_VERDICT:
            raise VouchNotAllowedError(
                f"vouching requires a Verdict of {VOUCH_MIN_VERDICT}+",
                current=voucher.verdict)

        async with _OwnedSession(db) as (s, owned):
            vouchee = await s.get(BazarHeraldModel, vouchee_herald_id)
            if vouchee is None or vouchee.status != HeraldStatus.ACTIVE:
                raise VouchNotAllowedError("that Herald cannot be vouched")

            # One stake per pair, EVER (enforced at the DB by the unique
            # pair index — this check exists to fail gracefully first).
            # Re-vouching after a break would let vouchers launder a
            # broken stake into a fresh one; the history is permanent.
            prior = (await s.execute(
                select(BazarVouchModel).where(
                    BazarVouchModel.voucher_herald_id == voucher.herald_id,
                    BazarVouchModel.vouchee_herald_id == vouchee_herald_id)
            )).scalar_one_or_none()
            if prior is not None:
                raise VouchNotAllowedError(
                    "you have already staked a vouch on this Herald — "
                    "one stake per pair, ever",
                    prior_vouch_id=prior.vouch_id, prior_status=prior.status)

            # Ring guard: A vouching B while B vouches A is a ring of two.
            reverse = (await s.execute(
                select(BazarVouchModel).where(
                    BazarVouchModel.voucher_herald_id == vouchee_herald_id,
                    BazarVouchModel.vouchee_herald_id == voucher.herald_id,
                    BazarVouchModel.status == VouchStatus.STAKED)
            )).scalar_one_or_none()
            if reverse is not None:
                raise VouchNotAllowedError(
                    "mutual vouches are rings — not allowed")

            active = int((await s.execute(
                select(func.count(BazarVouchModel.id)).where(
                    BazarVouchModel.voucher_herald_id == voucher.herald_id,
                    BazarVouchModel.status == VouchStatus.STAKED)
            )).scalar_one())
            if active >= VOUCH_MAX_ACTIVE_PER_VOUCHER:
                raise VouchNotAllowedError(
                    f"max {VOUCH_MAX_ACTIVE_PER_VOUCHER} active vouches")

            row = BazarVouchModel(
                realm_id=realm_id,
                voucher_herald_id=voucher.herald_id,
                vouchee_herald_id=vouchee_herald_id,
                note=(note or "").strip()[:500] or None,
                note_sha256=(sha512_hex(note.strip().encode("utf-8"))
                             if note and note.strip() else None),
                status=VouchStatus.STAKED,
                window_deals=VOUCH_WINDOW_DEALS,
            )
            s.add(row)
            await s.flush()
            await _seal_bazar(s, row, "BAZAR_VOUCH_STAKED",
                              voucher_herald_id=row.voucher_herald_id,
                              vouchee_herald_id=row.vouchee_herald_id,
                              window_deals=row.window_deals,
                              note_sha256=row.note_sha256 or "")

            voucher.vouches_given = int(voucher.vouches_given or 0) + 1
            vouchee.vouches_received = int(vouchee.vouches_received or 0) + 1
            await _seal_bazar(s, voucher, "BAZAR_HERALD_VOUCH_GIVEN",
                              vouches_given=voucher.vouches_given,
                              vouchee_herald_id=vouchee_herald_id,
                              vouch_id=row.vouch_id)
            await _seal_bazar(s, vouchee, "BAZAR_HERALD_VOUCH_RECEIVED",
                              vouches_received=vouchee.vouches_received,
                              voucher_herald_id=voucher.herald_id,
                              vouch_id=row.vouch_id)
            if owned:
                await s.flush()
            logger.info("vouch staked: %s → %s (%s)",
                        voucher.herald_id, vouchee_herald_id, row.vouch_id)
            return row

    async def observe_deal_completed(self, s: AsyncSession,
                                     deal: BazarDealModel) -> int:
        """A sealed completion inside a vouchee's window counts. Returns
        how many vouches this completion advanced."""
        advanced = 0
        for party in (deal.buyer_herald_id, deal.seller_herald_id):
            vouches = (await s.execute(
                select(BazarVouchModel).where(
                    BazarVouchModel.vouchee_herald_id == party,
                    BazarVouchModel.status == VouchStatus.STAKED)
            )).scalars().all()
            for vouch in vouches:
                vouch.deals_observed = int(vouch.deals_observed or 0) + 1
                advanced += 1
                if vouch.deals_observed >= int(vouch.window_deals):
                    await self._resolve(s, vouch, VouchStatus.HONORED,
                                        VOUCH_HONORED_DELTA)
        return advanced

    async def observe_dispute_lost(self, s: AsyncSession,
                                   loser_herald_id: str) -> int:
        """A vouchee who loses a dispute inside the window breaks every
        active vouch staked on them. The voucher pays −3 — the asymmetry
        that keeps vouching honest."""
        broken = 0
        vouches = (await s.execute(
            select(BazarVouchModel).where(
                BazarVouchModel.vouchee_herald_id == loser_herald_id,
                BazarVouchModel.status == VouchStatus.STAKED)
        )).scalars().all()
        for vouch in vouches:
            await self._resolve(s, vouch, VouchStatus.BROKEN,
                                VOUCH_BROKEN_DELTA)
            broken += 1
        return broken

    async def _resolve(self, s: AsyncSession, vouch: BazarVouchModel,
                       status: str, delta: int) -> None:
        """Resolve a vouch and move the VOUCHER's Verdict — the stake was
        theirs, so the consequence is theirs."""
        vouch.status = status
        vouch.resolved_at = utc_now()
        vouch.outcome_delta = delta
        voucher = await s.get(BazarHeraldModel, vouch.voucher_herald_id)
        if voucher is not None:
            voucher.apply_verdict_delta(delta)
        logger.info("vouch %s resolved %s (voucher %s %+d)",
                    vouch.vouch_id, status, vouch.voucher_herald_id, delta)

    async def release(self, vouch_id: str, voucher: BazarHeraldModel,
                      db: Optional[AsyncSession] = None
                      ) -> BazarVouchModel:
        """The voucher withdraws an unresolving stake. No penalty either
        way — but the gesture is recorded: release patterns are visible
        on the passport ('vouched, then quietly withdrew')."""
        async with _OwnedSession(db) as (s, owned):
            vouch = (await s.execute(
                select(BazarVouchModel).where(
                    BazarVouchModel.vouch_id == vouch_id)
            )).scalar_one_or_none()
            if vouch is None:
                raise VouchNotFoundError("vouch not found")
            if vouch.voucher_herald_id != voucher.herald_id:
                raise VouchNotAllowedError("only the voucher can release")
            if vouch.status != VouchStatus.STAKED:
                raise VouchNotAllowedError("vouch already resolved")
            vouch.status = VouchStatus.RELEASED
            vouch.resolved_at = utc_now()
            vouch.outcome_delta = 0
            if owned:
                await s.flush()
            return vouch

    async def vouches_for(self, herald_id: str,
                          db: Optional[AsyncSession] = None
                          ) -> List[Dict[str, Any]]:
        async with _OwnedSession(db) as (s, _):
            rows = (await s.execute(
                select(BazarVouchModel).where(
                    BazarVouchModel.vouchee_herald_id == herald_id)
                .order_by(desc(BazarVouchModel.staked_at))
            )).scalars().all()
            return [r.to_dict() for r in rows]

    async def vouches_by(self, herald_id: str,
                         db: Optional[AsyncSession] = None
                         ) -> List[Dict[str, Any]]:
        async with _OwnedSession(db) as (s, _):
            rows = (await s.execute(
                select(BazarVouchModel).where(
                    BazarVouchModel.voucher_herald_id == herald_id)
                .order_by(desc(BazarVouchModel.staked_at))
            )).scalars().all()
            return [r.to_dict() for r in rows]


# ==============================================================================
# SECTION 4: THE VERDICT ENGINE — chain-derived truth
# ==============================================================================

class VerdictEngine:
    """The Verdict is a cache of the chain. This engine can rebuild any
    Herald's Verdict from the sealed event history at any moment — the
    audit that proves the number was earned, not written."""

    @classmethod
    async def recompute_from_chains(cls, herald_id: str,
                                    db: Optional[AsyncSession] = None
                                    ) -> Dict[str, Any]:
        """Walk every deal this herald touched and recompute what the
        Verdict SHOULD be. Returns the recomputed value, the stored value,
        and whether they agree. A disagreement is a five-alarm integrity
        finding — the chain is the truth and the projection must be
        rebuilt (this method returns both and lets the caller decide)."""
        async with _OwnedSession(db) as (s, _):
            herald = await s.get(BazarHeraldModel, herald_id)
            if herald is None:
                raise HeraldNotFoundError("herald not found")

            verdict = STARTING_VERDICT
            sealed_deals = 0
            disputes_won = 0
            disputes_lost = 0

            completions = int((await s.execute(
                select(func.count(BazarDealEventModel.id)).where(
                    BazarDealEventModel.event_type.in_(
                        ["completed", "auto_completed"]),
                    BazarDealEventModel.deal_id.in_(
                        select(BazarDealModel.deal_id).where(
                            (BazarDealModel.buyer_herald_id == herald_id)
                            | (BazarDealModel.seller_herald_id == herald_id))))
            )).scalar_one())
            sealed_deals = completions
            verdict += completions * DEAL_COMPLETED_DELTA

            ruled = (await s.execute(
                select(BazarDealEventModel).where(
                    BazarDealEventModel.event_type == "ruled",
                    BazarDealEventModel.deal_id.in_(
                        select(BazarDealModel.deal_id).where(
                            (BazarDealModel.buyer_herald_id == herald_id)
                            | (BazarDealModel.seller_herald_id == herald_id))))
            )).scalars().all()
            contested = 0
            for event in ruled:
                payload = event.payload or {}
                tier = int(payload.get("tier", 1))
                outcome = payload.get("outcome", "")
                deal = (await s.execute(
                    select(BazarDealModel).where(
                        BazarDealModel.deal_id == event.deal_id)
                )).scalar_one_or_none()
                if deal is None:
                    continue
                i_am_buyer = deal.buyer_herald_id == herald_id
                if tier == 3:
                    verdict += CONTESTED_MARK_DELTA
                    contested += 1
                elif outcome in ("buyer_favored", "seller_favored"):
                    # Only a winner/loser ruling moves the Verdict.
                    # cancel_deal moves nobody — gate BEFORE comparing
                    # sides, or False == False frames a cancel as a win.
                    if (outcome == "buyer_favored") == i_am_buyer:
                        verdict += DISPUTE_WON_DELTA
                        disputes_won += 1
                    else:
                        verdict += DISPUTE_LOST_DELTA
                        disputes_lost += 1

            vouches = (await s.execute(
                select(BazarVouchModel).where(
                    BazarVouchModel.voucher_herald_id == herald_id,
                    BazarVouchModel.outcome_delta.isnot(None))
            )).scalars().all()
            vouch_delta = sum(int(v.outcome_delta or 0) for v in vouches)
            verdict += vouch_delta

            verdict = max(VERDICT_FLOOR, min(VERDICT_CEILING, verdict))
            return {
                "herald_id": herald_id,
                "stored_verdict": herald.verdict,
                "recomputed_verdict": verdict,
                "agrees": verdict == herald.verdict,
                "components": {
                    "starting": STARTING_VERDICT,
                    "sealed_deals": sealed_deals,
                    "deal_delta": sealed_deals * DEAL_COMPLETED_DELTA,
                    "disputes_won": disputes_won,
                    "disputes_lost": disputes_lost,
                    "contested_marks": contested,
                    "vouch_delta": vouch_delta,
                },
                "recomputed_at": utc_now(),
            }

    @classmethod
    async def rebuild_projection(cls, herald_id: str,
                                 db: Optional[AsyncSession] = None
                                 ) -> Dict[str, Any]:
        """The repair path: recompute, then WRITE the chain-derived value
        over the cache. Logged loudly — a rebuild means something drifted.
        """
        result = await cls.recompute_from_chains(herald_id, db=db)
        if result["agrees"]:
            return {**result, "rebuilt": False}
        async with _OwnedSession(db) as (s, owned):
            herald = await s.get(BazarHeraldModel, herald_id)
            if herald is None:
                raise HeraldNotFoundError("herald not found")
            herald.verdict = int(result["recomputed_verdict"])
            herald.updated_at = utc_now()
            await _seal_bazar(s, herald, "BAZAR_HERALD_VERDICT_REBUILT",
                              verdict=herald.verdict,
                              previous_verdict=int(result["stored_verdict"]))
            if owned:
                await s.flush()
        logger.warning("verdict rebuilt for %s: %d → %d",
                       herald_id, result["stored_verdict"],
                       result["recomputed_verdict"])
        return {**result, "rebuilt": True}


# ==============================================================================
# SECTION 5: REALM SCORES — the market's aggregate health
# ==============================================================================

class RealmScoreService:
    """Realm score = member-weighted average Verdict, discounted by the
    dispute rate. A realm of fifty Heralds at 90 with zero disputes is a
    healthier market than one at 95 with a dispute every third deal."""

    @classmethod
    async def recompute(cls, realm_id: str = GENESIS_REALM_ID,
                        db: Optional[AsyncSession] = None
                        ) -> Dict[str, Any]:
        async with _OwnedSession(db) as (s, owned):
            realm = await s.get(BazarRealmModel, realm_id)
            if realm is None:
                raise HeraldNotFoundError("realm not found")

            member_rows = (await s.execute(
                select(BazarRealmMemberModel).where(
                    BazarRealmMemberModel.realm_id == realm_id,
                    BazarRealmMemberModel.is_active.is_(True))
            )).scalars().all()
            member_ids = [m.herald_id for m in member_rows]

            avg_verdict = STARTING_VERDICT
            if member_ids:
                avg_verdict = float((await s.execute(
                    select(func.avg(BazarHeraldModel.verdict)).where(
                        BazarHeraldModel.herald_id.in_(member_ids))
                )).scalar_one() or STARTING_VERDICT)

            total_deals = int((await s.execute(
                select(func.count(BazarDealModel.deal_id)).where(
                    BazarDealModel.realm_id == realm_id,
                    BazarDealModel.state.in_([
                        DealState.COMPLETED, DealState.RESOLVED,
                        DealState.CANCELLED]))
            )).scalar_one())
            disputed = int((await s.execute(
                select(func.count(BazarDealModel.deal_id)).where(
                    BazarDealModel.realm_id == realm_id,
                    BazarDealModel.state == DealState.RESOLVED)
            )).scalar_one())
            dispute_rate_bps = (int(10000 * disputed / total_deals)
                                if total_deals else 0)

            # Dispute discount: every 100bps of dispute rate costs 2 points,
            # capped at 20 points. A high dispute rate should not crush a
            # realm to 0 — the cap keeps the score meaningful.
            discount = min(20.0, (dispute_rate_bps / 100.0) * 2.0)
            score = avg_verdict - discount
            score = max(0.0, min(100.0, score))

            realm.realm_score = int(round(score))
            realm.member_count = len(member_ids)
            realm.dispute_rate_bps = dispute_rate_bps
            realm.updated_at = utc_now()
            await _seal_bazar(s, realm, "BAZAR_REALM_AGGREGATES_RECOMPUTED",
                              realm_score=realm.realm_score,
                              member_count=realm.member_count,
                              dispute_rate_bps=realm.dispute_rate_bps)
            if owned:
                await s.flush()
            return {
                "realm_id": realm_id,
                "realm_score": realm.realm_score,
                "member_count": realm.member_count,
                "avg_verdict": round(avg_verdict, 1),
                "dispute_rate_bps": dispute_rate_bps,
                "recomputed_at": utc_now(),
            }


# ==============================================================================
# SECTION 6: WIDGETS — trust, exported (o21)
# ==============================================================================

class WidgetService:
    """Embeddable Verdict badges. Every badge read is a public projection
    — masked, minimal, and rate-throttled so badge views can't be used as
    an oracle for scraping the whole member list."""

    async def create_widget(self, herald: BazarHeraldModel,
                            realm_id: str = GENESIS_REALM_ID,
                            kind: str = "verdict",
                            theme: str = "dark",
                            size: str = "compact",
                            herald_badge: bool = True,
                            db: Optional[AsyncSession] = None
                            ) -> Dict[str, Any]:
        if kind not in ("verdict", "seal", "realm"):
            raise BazarReputationError("kind must be verdict|seal|realm")
        if theme not in ("dark", "light"):
            raise BazarReputationError("theme must be dark|light")
        if size not in ("compact", "full"):
            raise BazarReputationError("size must be compact|full")
        async with _OwnedSession(db) as (s, owned):
            widget = BazarWidgetModel(
                realm_id=realm_id,
                herald_id=herald.herald_id if herald_badge else None,
                kind=kind, theme=theme, size=size,
            )
            s.add(widget)
            await s.flush()
            if owned:
                await s.flush()
            return widget.to_dict()

    async def badge_payload(self, embed_key: str,
                            db: Optional[AsyncSession] = None
                            ) -> Dict[str, Any]:
        """The public badge read — what verdict.js renders. Deliberately
        minimal: a number, a name, a seal count. No phone, no deals list,
        no dispute history."""
        async with _OwnedSession(db) as (s, _):
            widget = (await s.execute(
                select(BazarWidgetModel).where(
                    BazarWidgetModel.embed_key == embed_key,
                    BazarWidgetModel.is_active.is_(True))
            )).scalar_one_or_none()
            if widget is None:
                raise WidgetNotFoundError("badge not found")

            payload: Dict[str, Any] = {
                "kind": widget.kind, "theme": widget.theme,
                "size": widget.size,
            }
            if widget.herald_id:
                herald = await s.get(BazarHeraldModel, widget.herald_id)
                if herald is None or herald.status != HeraldStatus.ACTIVE:
                    raise WidgetNotFoundError("badge owner unavailable")
                payload.update({
                    "display_name": herald.display_name,
                    "verdict": herald.verdict,
                    "sealed_deals": herald.sealed_deals,
                    "kept_word_pct": herald.kept_word_pct,
                    "herald_id": herald.herald_id,
                })
            else:
                realm = await s.get(BazarRealmModel, widget.realm_id)
                if realm is None:
                    raise WidgetNotFoundError("realm unavailable")
                payload.update({
                    "realm_name": realm.name,
                    "realm_slug": realm.slug,
                    "realm_score": realm.realm_score,
                    "member_count": realm.member_count,
                    "sealed_deal_count": realm.sealed_deal_count,
                })
            return payload

    async def record_view(self, embed_key: str,
                          db: Optional[AsyncSession] = None) -> None:
        """Impression telemetry. Fire-and-forget by design — telemetry
        never blocks a badge render."""
        try:
            async with _OwnedSession(db) as (s, owned):
                widget = (await s.execute(
                    select(BazarWidgetModel).where(
                        BazarWidgetModel.embed_key == embed_key)
                )).scalar_one_or_none()
                if widget is not None:
                    widget.view_count = int(widget.view_count or 0) + 1
                    if owned:
                        await s.flush()
        except Exception:  # noqa: BLE001 — telemetry must never break UX
            logger.exception("widget view telemetry failed")

    async def record_click(self, embed_key: str,
                           db: Optional[AsyncSession] = None) -> None:
        """Click telemetry — the growth loop's top of funnel."""
        try:
            async with _OwnedSession(db) as (s, owned):
                widget = (await s.execute(
                    select(BazarWidgetModel).where(
                        BazarWidgetModel.embed_key == embed_key)
                )).scalar_one_or_none()
                if widget is not None:
                    widget.click_count = int(widget.click_count or 0) + 1
                    if owned:
                        await s.flush()
        except Exception:  # noqa: BLE001
            logger.exception("widget click telemetry failed")

    async def my_widgets(self, herald: BazarHeraldModel,
                         db: Optional[AsyncSession] = None
                         ) -> List[Dict[str, Any]]:
        async with _OwnedSession(db) as (s, _):
            rows = (await s.execute(
                select(BazarWidgetModel).where(
                    BazarWidgetModel.herald_id == herald.herald_id,
                    BazarWidgetModel.is_active.is_(True))
                .order_by(desc(BazarWidgetModel.created_at))
            )).scalars().all()
            return [r.to_dict() for r in rows]

    async def revoke_widget(self, widget_id: str,
                            herald: BazarHeraldModel,
                            db: Optional[AsyncSession] = None) -> bool:
        async with _OwnedSession(db) as (s, owned):
            widget = (await s.execute(
                select(BazarWidgetModel).where(
                    BazarWidgetModel.widget_id == widget_id)
            )).scalar_one_or_none()
            if widget is None or widget.herald_id != herald.herald_id:
                raise WidgetNotFoundError("badge not found")
            widget.is_active = False
            if owned:
                await s.flush()
            return True


# ==============================================================================
# SECTION 7: LEADERBOARDS + PASSPORT PROJECTIONS
# ==============================================================================

class LeaderboardService:
    """The m14 surfaces. Ranking is by Verdict among ACTIVE heralds with
    at least one sealed deal — you cannot rank on potential, only on
    record. Unranked is a neutral state, not a punishment."""

    async def top_heralds(self, realm_id: Optional[str] = None,
                          limit: int = 20,
                          db: Optional[AsyncSession] = None
                          ) -> List[Dict[str, Any]]:
        async with _OwnedSession(db) as (s, _):
            conds = [BazarHeraldModel.status == HeraldStatus.ACTIVE,
                     BazarHeraldModel.sealed_deals >= LEADERBOARD_MIN_DEALS]
            if realm_id:
                member_ids = select(BazarRealmMemberModel.herald_id).where(
                    BazarRealmMemberModel.realm_id == realm_id,
                    BazarRealmMemberModel.is_active.is_(True))
                conds.append(BazarHeraldModel.herald_id.in_(member_ids))
            rows = (await s.execute(
                select(BazarHeraldModel).where(*conds)
                .order_by(desc(BazarHeraldModel.verdict),
                          desc(BazarHeraldModel.sealed_deals))
                .limit(max(1, min(int(limit), 100)))
            )).scalars().all()
            # Phase 22 — one flag query for the whole board; each row
            # carries its trust block next to the rank.
            trust_by_id = await herald_trust_map(rows, db=s)
            return [{
                "rank": i + 1,
                "herald_id": h.herald_id,
                "display_name": h.display_name,
                "verdict": h.verdict,
                "sealed_deals": h.sealed_deals,
                "kept_word_pct": h.kept_word_pct,
                "country_hint": h.country_hint,
                "trust": trust_by_id.get(h.herald_id),
            } for i, h in enumerate(rows)]

    async def passport(self, herald_id: str,
                       db: Optional[AsyncSession] = None
                       ) -> Dict[str, Any]:
        """The m03 public passport — what a counterparty sees before they
        open a room. Masked, sealed-numbers-only, no PII."""
        async with _OwnedSession(db) as (s, _):
            herald = await s.get(BazarHeraldModel, herald_id)
            if herald is None or herald.status == HeraldStatus.BURNED:
                raise HeraldNotFoundError("passport not found")
            data = herald.to_dict(masked=True)
            data["vouch_stakes_active"] = int((await s.execute(
                select(func.count(BazarVouchModel.id)).where(
                    BazarVouchModel.voucher_herald_id == herald_id,
                    BazarVouchModel.status == VouchStatus.STAKED)
            )).scalar_one())
            data["contested_marks"] = herald.contested_marks
            if herald.home_realm_id:
                realm_row = await s.get(BazarRealmModel, herald.home_realm_id)
                data["realm_url"] = (
                    f"https://harmos.ai/r/{realm_row.slug}"
                    if realm_row else None)
            else:
                data["realm_url"] = None
            # Phase 22 — the trust block rides every public passport:
            # SCAM ALERT / HARMOS VERIFIED / VERIFY BEFORE PAY, derived
            # from the ledger fields + open flags at read time.
            data["trust"] = await herald_trust(herald, db=s)
            return data


# ==============================================================================
# SECTION 8: MODERATION — access, never Verdict
# ==============================================================================

class ModerationError(BazarReputationError):
    code = "moderation_error"
    http_status = 409


class ModerationService:
    """The moderation hammer — deliberately small and deliberately dull.

    Doctrine (Phase-0 lock): moderation controls ACCESS, never outcomes.
    It can suspend a passport (no new deals; deals in flight continue) and
    remove a member from a realm roster. It CANNOT move a Verdict, delete
    a deal, edit a message, or reverse a ruling. Every action is a row
    with a reason — auditable, reversible, and narrow.
    """

    async def suspend_herald(self, herald_id: str, reason: str,
                             db: Optional[AsyncSession] = None
                             ) -> Dict[str, Any]:
        """Suspend a passport. Effects: no new logins for trading, active
        sessions revoked, vouches RECEIVED are released (a suspended
        vouchee shouldn't hold voucher stakes hostage), roster rows stay
        (history). The Verdict, the seals, the chains: untouched."""
        reason = (reason or "").strip()[:256]
        if not reason:
            raise ModerationError("a public reason is required")
        async with _OwnedSession(db) as (s, owned):
            herald = await s.get(BazarHeraldModel, herald_id)
            if herald is None:
                raise HeraldNotFoundError("herald not found")
            if herald.status == HeraldStatus.BURNED:
                raise ModerationError("a burned passport cannot be suspended")
            if herald.status == HeraldStatus.SUSPENDED:
                return {"ok": True, "already": True,
                        "herald_id": herald_id}

            herald.status = HeraldStatus.SUSPENDED
            herald.updated_at = utc_now()

            # Revoke every live session — access ends now.
            from harmos.models.bazar import BazarSessionModel
            sessions = (await s.execute(
                select(BazarSessionModel).where(
                    BazarSessionModel.herald_id == herald_id,
                    BazarSessionModel.revoked_at.is_(None))
            )).scalars().all()
            for sess in sessions:
                sess.revoke("moderation_suspension")

            # Release vouches staked ON this herald — vouchers get their
            # stake back unresolved; holding it would punish them for a
            # moderation action they had no part in.
            received = (await s.execute(
                select(BazarVouchModel).where(
                    BazarVouchModel.vouchee_herald_id == herald_id,
                    BazarVouchModel.status == VouchStatus.STAKED)
            )).scalars().all()
            for vouch in received:
                _arm(s, vouch)
                vouch.status = VouchStatus.RELEASED
                vouch.resolved_at = utc_now()
                vouch.outcome_delta = 0
                await _seal_bazar(s, vouch, "BAZAR_VOUCH_RELEASED",
                                  status=str(vouch.status),
                                  reason="vouchee_suspended")

            await _seal_bazar(s, herald, "BAZAR_HERALD_SUSPENDED",
                              status=herald.status,
                              sessions_revoked=len(sessions),
                              vouches_released=len(received),
                              reason=reason)
            if owned:
                await s.flush()
            logger.warning("herald suspended: %s (%s)", herald_id, reason)
            return {"ok": True, "herald_id": herald_id,
                    "sessions_revoked": len(sessions),
                    "vouches_released": len(received), "reason": reason}

    async def reinstate_herald(self, herald_id: str, reason: str,
                               db: Optional[AsyncSession] = None
                               ) -> Dict[str, Any]:
        """Lift a suspension. Reinstatement is also on the record."""
        reason = (reason or "").strip()[:256]
        if not reason:
            raise ModerationError("a public reason is required")
        async with _OwnedSession(db) as (s, owned):
            herald = await s.get(BazarHeraldModel, herald_id)
            if herald is None:
                raise HeraldNotFoundError("herald not found")
            if herald.status != HeraldStatus.SUSPENDED:
                raise ModerationError("herald is not suspended")
            herald.status = HeraldStatus.ACTIVE
            herald.updated_at = utc_now()
            await _seal_bazar(s, herald, "BAZAR_HERALD_REINSTATED",
                              status=herald.status, reason=reason)
            if owned:
                await s.flush()
            logger.info("herald reinstated: %s (%s)", herald_id, reason)
            return {"ok": True, "herald_id": herald_id, "reason": reason}

    async def remove_realm_member(self, realm_id: str, herald_id: str,
                                  removed_by: str, reason: str,
                                  db: Optional[AsyncSession] = None
                                  ) -> Dict[str, Any]:
        """Realm owner removes a member. The passport is NEVER touched —
        removal is a realm-scoped access decision; the Verdict, seals,
        and vouches follow the Herald to every other realm."""
        reason = (reason or "").strip()[:256]
        if not reason:
            raise ModerationError("a public reason is required")
        async with _OwnedSession(db) as (s, owned):
            realm = await s.get(BazarRealmModel, realm_id)
            if realm is None:
                raise ModerationError("realm not found")
            actor_member = (await s.execute(
                select(BazarRealmMemberModel).where(
                    BazarRealmMemberModel.realm_id == realm_id,
                    BazarRealmMemberModel.herald_id == removed_by,
                    BazarRealmMemberModel.is_active.is_(True))
            )).scalar_one_or_none()
            actor_role = actor_member.role if actor_member else None
            if removed_by != realm.owner_herald_id and actor_role not in (
                    "owner", "moderator"):
                raise ModerationError(
                    "only the realm owner or a moderator can remove members")
            if herald_id == realm.owner_herald_id:
                raise ModerationError("the realm owner cannot be removed")

            member = (await s.execute(
                select(BazarRealmMemberModel).where(
                    BazarRealmMemberModel.realm_id == realm_id,
                    BazarRealmMemberModel.herald_id == herald_id,
                    BazarRealmMemberModel.is_active.is_(True))
            )).scalar_one_or_none()
            if member is None:
                raise ModerationError("no active membership found")
            member.is_active = False
            member.removed_at = utc_now()
            member.removed_reason = reason
            await _seal_bazar(s, member, "BAZAR_REALM_MEMBER_REMOVED",
                              removed_reason=reason,
                              removed_by=removed_by)
            realm.member_count = max(0, int(realm.member_count or 0) - 1)
            await _seal_bazar(s, realm, "BAZAR_REALM_MEMBER_REMOVED",
                              member_count=realm.member_count,
                              removed_herald_id=herald_id)
            if owned:
                await s.flush()
            logger.info("member %s removed from %s by %s (%s)",
                        herald_id, realm_id, removed_by, reason)
            return {"ok": True, "realm_id": realm_id,
                    "herald_id": herald_id, "reason": reason}


# ==============================================================================
# SECTION 9: ROSTER + QUOTA READS — the owner console's eyes
# ==============================================================================

class RosterService:
    """Realm roster reads (o17) and member-facing quota reads (m05/m15).
    Read-only by construction — every mutation path lives in a service
    with a narrower name and a louder audit trail."""

    async def roster(self, realm_id: str = GENESIS_REALM_ID,
                     role: Optional[str] = None,
                     active_only: bool = True,
                     page: int = 1, per_page: int = 25,
                     db: Optional[AsyncSession] = None
                     ) -> Dict[str, Any]:
        per_page = max(1, min(int(per_page), 100))
        page = max(1, int(page))
        async with _OwnedSession(db) as (s, _):
            conds = [BazarRealmMemberModel.realm_id == realm_id]
            if active_only:
                conds.append(BazarRealmMemberModel.is_active.is_(True))
            if role:
                conds.append(BazarRealmMemberModel.role == role)
            total = int((await s.execute(
                select(func.count(BazarRealmMemberModel.id)).where(*conds)
            )).scalar_one())
            members = (await s.execute(
                select(BazarRealmMemberModel).where(*conds)
                .order_by(desc(BazarRealmMemberModel.joined_at))
                .offset((page - 1) * per_page).limit(per_page)
            )).scalars().all()
            items = []
            for member in members:
                herald = await s.get(BazarHeraldModel, member.herald_id)
                row = member.to_dict()
                row["herald"] = (herald.to_dict(masked=True)
                                 if herald else None)
                items.append(row)
            return {"items": items, "total": total, "page": page,
                    "per_page": per_page,
                    "has_more": page * per_page < total}

    async def seal_quota(self, herald_id: str,
                         realm_id: str = GENESIS_REALM_ID,
                         db: Optional[AsyncSession] = None
                         ) -> Dict[str, Any]:
        """'3 of 5 free seals left this month' — the m05/m15 read."""
        async with _OwnedSession(db) as (s, _):
            herald = await s.get(BazarHeraldModel, herald_id)
            if herald is None:
                raise HeraldNotFoundError("herald not found")
            realm = await s.get(BazarRealmModel, realm_id)
            allowance = int(realm.free_seals_per_month) if realm else 5
            month_key = time.strftime("%Y-%m", time.gmtime())
            used = (int(herald.seals_used_this_month or 0)
                    if herald.seals_month_key == month_key else 0)
            return {
                "herald_id": herald_id,
                "month_key": month_key,
                "used": used,
                "allowance": allowance,
                "remaining": max(0, allowance - used),
                "fees_enabled": bool(realm.fees_enabled) if realm else False,
                "fee_beyond_allowance_usd": (float(realm.fee_seal_usd)
                                             if realm else 0.10),
            }

    async def verdict_history(self, herald_id: str,
                              limit: int = 50,
                              db: Optional[AsyncSession] = None
                              ) -> List[Dict[str, Any]]:
        """The m03 passport graph: every Verdict-moving sealed event,
        newest first. Rebuilt from the chain on every read — history is
        evidence, so we never cache it."""
        async with _OwnedSession(db) as (s, _):
            deal_ids = select(BazarDealModel.deal_id).where(
                (BazarDealModel.buyer_herald_id == herald_id)
                | (BazarDealModel.seller_herald_id == herald_id))
            events = (await s.execute(
                select(BazarDealEventModel).where(
                    BazarDealEventModel.deal_id.in_(deal_ids),
                    BazarDealEventModel.event_type.in_(
                        ["completed", "auto_completed", "ruled"]))
                .order_by(desc(BazarDealEventModel.created_at))
                .limit(max(1, min(int(limit), 200)))
            )).scalars().all()
            history = []
            for event in events:
                if event.event_type in ("completed", "auto_completed"):
                    delta = DEAL_COMPLETED_DELTA
                    kind = "deal_completed"
                else:
                    payload = event.payload or {}
                    outcome = payload.get("outcome", "")
                    tier = int(payload.get("tier", 1))
                    deal = (await s.execute(
                        select(BazarDealModel).where(
                            BazarDealModel.deal_id == event.deal_id)
                    )).scalar_one_or_none()
                    i_am_buyer = (deal is not None
                                  and deal.buyer_herald_id == herald_id)
                    if tier == 3:
                        delta, kind = CONTESTED_MARK_DELTA, "contested_mark"
                    elif outcome in ("buyer_favored", "seller_favored"):
                        if (outcome == "buyer_favored") == i_am_buyer:
                            delta, kind = DISPUTE_WON_DELTA, "dispute_won"
                        else:
                            delta, kind = DISPUTE_LOST_DELTA, "dispute_lost"
                    else:
                        # cancel_deal ruling: no Verdict movement, so it
                        # does not belong in a Verdict history.
                        continue
                history.append({
                    "at": event.created_at,
                    "kind": kind,
                    "delta": delta,
                    "deal_id": event.deal_id,
                    "leaf_hash": event.leaf_hash,
                })
            return history


# ==============================================================================
# SECTION 10: THE OBSERVER WIRING — deals → reputation
# ==============================================================================

async def _on_deal_event(event: str, deal: BazarDealModel,
                         ctx: Dict[str, Any],
                         db: Optional[AsyncSession] = None) -> None:
    """The bus handler registered with bazar_deals. Translates sealed deal
    outcomes into vouch-window observations. When the caller passes its
    live session, vouch resolutions join that transaction — atomic with
    the ruling that caused them, and safe on single-writer databases.
    With no session (engine sweeps), we open and commit our own."""
    try:
        if event == "completed":
            async with _OwnedSession(db) as (s, _):
                await vouch_service.observe_deal_completed(s, deal)
        elif event == "dispute_lost":
            loser = ctx.get("loser_herald_id")
            if loser:
                async with _OwnedSession(db) as (s, _):
                    await vouch_service.observe_dispute_lost(s, loser)
    except Exception:  # noqa: BLE001 — observer isolation (see bus doc)
        logger.exception("reputation observer failed on %s for %s",
                         event, deal.deal_id)


register_deal_observer(_on_deal_event)


# ==============================================================================
# SECTION 12: SQUARE STATS — the public floor counters (Phase 21)
# ==============================================================================
#
# The deck's Square Tape (Q-Deck center column) and the public
# ``GET /v1/bazar/stats/public`` endpoint read the same counters from
# this one service. Doctrine, same as every surface in this module:
#
#   * Every number is a COUNT over real rows — no estimates, no
#     projections, no cached lies. An empty square reads 0, and 0 is
#     the truth at pilot scale ("crypto honesty": the UI renders
#     EMPTY SHELF, never a padded number).
#   * Read-only. This service never writes; it is a lens, not a pen.
#   * Public by design — trust precedes signup. Nothing here is PII:
#     counters and one timestamp, no herald rows, no phone fragments.
#
# The counters deliberately mirror the tape's vocabulary:
#   listings_active  — live shelf depth (status = active)
#   heralds_total    — passports minted and not burned
#   deals_sealed     — terminal-good deals (completed + resolved)
#   disputes_open    — court files still moving (not final)
#   flags_open       — sentinel file cabinet, unresolved
#   realms_total     — founded realms open for business
#   newest_listing_at — freshness proof for the shelf counter

class StatsService:
    """Public, read-only counters for the square — Phase 21.

    One method, one round-trip of COUNT queries, zero side effects.
    Called by the bazar router's public stats route; safe to call on
    every 15s deck cycle (each query is an indexed COUNT — cheap at
    pilot scale, and the honest-empty contract means results are
    rendered exactly as counted)."""

    async def public_square(self, realm_id: Optional[str] = None,
                            db: Optional[AsyncSession] = None
                            ) -> Dict[str, Any]:
        """The floor counters. ``realm_id=None`` counts the whole bazar
        (all realms) — the deck tape shows the planet, not one stall."""
        async with _OwnedSession(db) as (s, _):

            listing_conds = [BazarListingModel.status == ListingStatus.ACTIVE]
            if realm_id:
                listing_conds.append(BazarListingModel.realm_id == realm_id)
            listings_active = int((await s.execute(
                select(func.count(BazarListingModel.listing_id))
                .where(*listing_conds))).scalar_one())

            newest_listing_at = (await s.execute(
                select(func.max(BazarListingModel.published_at))
                .where(*listing_conds))).scalar_one()

            heralds_total = int((await s.execute(
                select(func.count(BazarHeraldModel.herald_id))
                .where(BazarHeraldModel.status != HeraldStatus.BURNED)
            )).scalar_one())

            deals_sealed = int((await s.execute(
                select(func.count(BazarDealModel.deal_id))
                .where(BazarDealModel.state.in_(
                    [DealState.COMPLETED, DealState.RESOLVED]))
            )).scalar_one())

            disputes_open = int((await s.execute(
                select(func.count(BazarDisputeModel.dispute_id))
                .where(BazarDisputeModel.state.in_([
                    DisputeState.OPEN,
                    DisputeState.RULES_REVIEW,
                    DisputeState.SYNOD_DELIBERATION,
                    DisputeState.APPEALED,
                ]))
            )).scalar_one())

            flags_open = int((await s.execute(
                select(func.count(BazarModerationFlagModel.flag_id))
                .where(BazarModerationFlagModel.status == "open")
            )).scalar_one())

            realms_total = int((await s.execute(
                select(func.count(BazarRealmModel.realm_id))
                .where(BazarRealmModel.status == RealmStatus.ACTIVE)
            )).scalar_one())

            return {
                "ok": True,
                "scope": realm_id or "all",
                "listings_active": listings_active,
                "heralds_total": heralds_total,
                "deals_sealed": deals_sealed,
                "disputes_open": disputes_open,
                "flags_open": flags_open,
                "realms_total": realms_total,
                "newest_listing_at": newest_listing_at,
                "generated_at": utc_now(),
            }


# ==============================================================================
# SECTION 11: SINGLETONS
# ==============================================================================

vouch_service = VouchService()
verdict_engine = VerdictEngine()
realm_score_service = RealmScoreService()
widget_service = WidgetService()
leaderboard_service = LeaderboardService()
moderation_service = ModerationService()
roster_service = RosterService()
stats_service = StatsService()


__all__ = [
    # Exceptions
    "BazarReputationError", "VouchNotAllowedError", "VouchNotFoundError",
    "WidgetNotFoundError", "HeraldNotFoundError", "ModerationError",
    # Machinery
    "VouchService", "VerdictEngine", "RealmScoreService",
    "WidgetService", "LeaderboardService", "ModerationService",
    "RosterService", "StatsService",
    # Constants other planes legitimately read
    "VOUCH_WINDOW_DEALS", "VOUCH_HONORED_DELTA", "VOUCH_BROKEN_DELTA",
    "VOUCH_MIN_VERDICT", "STARTING_VERDICT",
    # Singletons
    "vouch_service", "verdict_engine", "realm_score_service",
    "widget_service", "leaderboard_service", "moderation_service",
    "roster_service", "stats_service",
]
