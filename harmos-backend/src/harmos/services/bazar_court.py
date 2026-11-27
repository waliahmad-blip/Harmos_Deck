# -*- coding: utf-8 -*-
"""
Harmos BAZAR Court Service — The Automated Dispute Court
=========================================================
USPTO Patent Application #63/915,788

Three tiers, zero human arbiters (Phase-0 lock):

    Tier 1 — RULES. A deterministic state-machine reads the sealed leaves
             and rules instantly. ~60-80% of disputes die here in seconds,
             for free, with reasons the parties can verify themselves.
    Tier 2 — SYNOD. The existing 8-ward AI jury deliberates on the sealed
             evidence manifest — nothing else exists to it. Quorum + per-
             ward votes with leaf citations, sealed transcript hash.
             (Drop 4 wires the live wards; this module defines the seam.)
    Tier 3 — FALLBACK. A deterministic, publicly documented algorithm any
             third party can re-run. Marks BOTH parties with a contested
             mark — a fallback ruling is proof the system could not see
             clearly, and nobody gets a clean win from fog.

Doctrine:
    - The court reads ONLY sealed leaves. Unsealed claims do not exist.
    - Every ruling is itself sealed (ruling_hash) and appended to the
      deal's merkle chain. The court is evidence, not exception.
    - Bonds: each side stakes the realm's bond (default $5) at open. In
      the pilot fees are disabled — bonds are recorded as pilot-waived,
      never charged, and the disposition field says so honestly.
    - Moderation can suspend access; moderation can NEVER rule. The only
      pen that writes outcomes is this machine.
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Callable, Dict, List, Optional, Protocol, Tuple, runtime_checkable

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal import ActorContext, SealWriter
from harmos.database import AsyncSessionLocal
from harmos.models.bazar import (
    BazarDealEventModel,
    BazarDealMessageModel,
    BazarDealModel,
    BazarDigitalDeliveryModel,
    BazarDisputeModel,
    BazarDisputeRulingModel,
    BazarHeraldModel,
    BazarListingModel,
    BazarPaymentProofModel,
    BazarRealmModel,
    BazarShipmentModel,
    DealState,
    DisputeState,
    DisputeTier,
    ListingStatus,
    sha512_hex,
    utc_now,
)
from harmos.services.bazar_deals import (
    ChainWriter,
    NotPartyError,
    _OwnedSession,
    _emit,
    register_deal_observer,
)



def _arm(db, obj) -> None:
    """Register a target for the guard without flushing."""
    from harmos.lib.seal.guard import TARGETS_KEY
    db.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())
logger = logging.getLogger("harmos.bazar.court")

# ==============================================================================
# SECTION 0: CONSTANTS — the court's numbers, in one place
# ==============================================================================

SHIP_GRACE_HOURS = 24              # deadline + grace before rules bite
PROOF_GRACE_HOURS = 48             # agreed but no proof → seller may cancel
DISPUTE_LOST_DELTA = -8            # Verdict cost of losing a dispute
DISPUTE_WON_DELTA = 2              # Verdict gain for the prevailing party
CONTESTED_MARK_DELTA = -2          # both parties, Tier-3 fog tax
APPEAL_WINDOW_HOURS = 72           # rulings are appealable for 72h
MAX_APPEALS_PER_DISPUTE = 1        # one fresh draw, then final
SYNOD_WARD_COUNT = 8               # the jury size (Drop 4 wires live wards)
SYNOD_QUORUM = 5                   # minimum agreeing wards for a ruling
GENESIS_REALM_ID = "rlm_bazar_genesis"

# Dispute reasons the m12 screen offers. Each maps to a rules context.
DISPUTE_REASONS = (
    "not_received",        # buyer: nothing arrived
    "not_as_described",    # buyer: item wrong/fake/damaged
    "payment_missing",     # seller: proof never came / payment bounced
    "dead_payload",        # buyer: digital delivery dead/empty/wrong
    "seller_silent",       # buyer: seller ghosted after payment
    "buyer_silent",        # seller: buyer ghosted after delivery
    "other",
)

# Outcomes the court can speak.
OUTCOME_BUYER = "buyer_favored"
OUTCOME_SELLER = "seller_favored"
OUTCOME_CANCEL = "cancel_deal"
OUTCOME_CONTESTED = "contested"    # Tier-3 only — fog, not victory


# ==============================================================================
# SECTION 1: EXCEPTIONS
# ==============================================================================

_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="bazar-court",
    actor_assertion_digest="0" * 128,
)


async def _seal_bazar(session, obj, event_type: str, **extra) -> None:
    """Seal a bazar transition. Caller owns the transaction.

    Arms every dirty sealed entity before flushing, so a seal for one
    object doesn't trip the guard on another pending (dirty but not yet
    sealed) object. Necessary when multiple sealed entities are dirty in
    the same transaction (dispute + deal + listing).
    """
    from harmos.lib.seal.guard import TARGETS_KEY
    from harmos.lib.seal.mixin import SealedEntityMixin
    for instance in list(session.dirty):
        if isinstance(instance, SealedEntityMixin):
            session.info.setdefault(TARGETS_KEY, set()).add(instance.seal_key())
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(session).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)


class BazarCourtError(Exception):
    code = "court_error"
    http_status = 400

    def __init__(self, message: str, **context: Any) -> None:
        super().__init__(message)
        self.message = message
        self.context = context

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": False, "error": self.code, "message": self.message,
                "context": self.context}


class DisputeNotFoundError(BazarCourtError):
    code = "dispute_not_found"
    http_status = 404


class DisputeAlreadyOpenError(BazarCourtError):
    code = "dispute_already_open"
    http_status = 409


class InvalidDisputeReasonError(BazarCourtError):
    code = "invalid_dispute_reason"
    http_status = 422


class DisputeNotAllowedError(BazarCourtError):
    code = "dispute_not_allowed"
    http_status = 409


class AppealWindowClosedError(BazarCourtError):
    code = "appeal_window_closed"
    http_status = 410


class SynodNotWiredError(BazarCourtError):
    """Tier-2 seam has no live jury attached yet (Drop 4). The court
    degrades to the deterministic Tier-3 fallback — honestly, on record."""
    code = "synod_not_wired"
    http_status = 503


# ==============================================================================
# SECTION 2: THE TIER-2 SEAM — what a jury must look like
# ==============================================================================

@runtime_checkable
class SynodDeliberator(Protocol):
    """The Tier-2 contract. Drop 4's live wiring implements this against
    the existing 8-ward Synod. The court calls exactly one method and
    seals whatever comes back — the court trusts the seam's answer but
    records every vote so the answer itself is auditable."""

    async def deliberate(
            self, dispute: BazarDisputeModel,
            evidence: List[Dict[str, Any]],
            seed: str) -> Dict[str, Any]:
        """Return {"outcome": str, "confidence": float,
        "ward_votes": [{"ward": "W1", "vote": str, "cites": [...]}],
        "transcript_hash": str}. Raise SynodNotWiredError if no jury."""
        ...


class UnwiredSynod:
    """The pilot default: no live jury. Refuses honestly so the court
    falls to Tier-3 ON THE RECORD rather than pretending to deliberate.

    Kept after Drop 4 for two reasons: tests pin it explicitly to
    exercise the fallback path, and it is the safety default if the
    synod module itself fails to import (a broken ward layer must
    degrade the court, never break it)."""

    async def deliberate(self, dispute, evidence, seed) -> Dict[str, Any]:
        raise SynodNotWiredError(
            "Synod court wiring lands in Drop 4 — degrading to Tier-3",
            dispute_id=dispute.dispute_id)


def _default_synod() -> SynodDeliberator:
    """Drop 4: the live default jury.

    The Bazar Synod (bazar_synod.py) deliberates through the local
    model server. Its own enable-check lives inside deliberate(): with
    BAZAR_SYNOD_ENABLED=false — or ollama down, or quorum unreached —
    it raises SynodNotWiredError and the court degrades to Tier-3 on
    the record, exactly as the pilot did. The lazy import keeps this
    module loadable even if the synod module is absent or broken: a
    court that cannot import its jury still rules, in fog, honestly.
    """
    try:
        from harmos.services.bazar_synod import bazar_synod
        return bazar_synod
    except Exception:  # noqa: BLE001 — degrade, never break the court
        logger.warning("bazar_synod import failed — court defaults to "
                       "the unwired seam (Tier-3 on the record)",
                       exc_info=True)
        return UnwiredSynod()


# ==============================================================================
# SECTION 3: EVIDENCE — the collector that builds the manifest
# ==============================================================================

class EvidenceCollector:
    """Builds the sealed-evidence manifest for a dispute. The manifest
    lists leaf hashes + kinds; the court, the Synod, and the public
    verifier all read the SAME manifest. Nothing unsealed enters."""

    KIND_BY_EVENT = {
        "proof_sealed": "proof",
        "proof_acknowledged": "proof",
        "tracking_added": "tracking",
        "delivered": "tracking",
        "message": "message",
        "agreed": "terms",
        "terms_updated": "terms",
        "opened": "terms",
        "payload_accessed": "delivery",
    }

    @classmethod
    async def build(cls, s: AsyncSession,
                    dispute: BazarDisputeModel) -> List[Dict[str, Any]]:
        rows = (await s.execute(
            select(BazarDealEventModel)
            .where(BazarDealEventModel.deal_id == dispute.deal_id)
            .order_by(BazarDealEventModel.seq)
        )).scalars().all()
        manifest = []
        for row in rows:
            kind = cls.KIND_BY_EVENT.get(row.event_type)
            if kind is None:
                continue
            manifest.append({
                "leaf_hash": row.leaf_hash,
                "seq": row.seq,
                "kind": kind,
                "event_type": row.event_type,
                "actor_kind": row.actor_kind,
                "ts": row.created_at,
            })
        return manifest

    @classmethod
    async def case_file(cls, s: AsyncSession, deal: BazarDealModel
                        ) -> Dict[str, Any]:
        """The facts Tier-1 rules read. Every field traces to a sealed
        leaf or a first-class row — the rules never read vibes."""
        proof = (await s.execute(
            select(BazarPaymentProofModel)
            .where(BazarPaymentProofModel.deal_id == deal.deal_id)
            .order_by(desc(BazarPaymentProofModel.created_at)).limit(1)
        )).scalar_one_or_none()
        shipment = (await s.execute(
            select(BazarShipmentModel)
            .where(BazarShipmentModel.deal_id == deal.deal_id)
            .order_by(desc(BazarShipmentModel.created_at)).limit(1)
        )).scalar_one_or_none()
        delivery = (await s.execute(
            select(BazarDigitalDeliveryModel)
            .where(BazarDigitalDeliveryModel.deal_id == deal.deal_id)
        )).scalar_one_or_none()
        message_count = int((await s.execute(
            select(func.count(BazarDealMessageModel.id))
            .where(BazarDealMessageModel.deal_id == deal.deal_id)
        )).scalar_one())
        return {
            "deal": deal,
            "proof": proof,
            "shipment": shipment,
            "delivery": delivery,
            "message_count": message_count,
            "now": utc_now(),
        }


# ==============================================================================
# SECTION 4: TIER-1 — THE RULES ENGINE
# ==============================================================================

class RuleHit:
    """A decisive rule firing: outcome + human-readable rationale + the
    leaf citations that prove it. If no rule fires decisively, the engine
    returns None and the dispute escalates — guessing is forbidden."""

    def __init__(self, outcome: str, rule: str, rationale: str,
                 cites: Optional[List[str]] = None,
                 confidence: float = 1.0) -> None:
        self.outcome = outcome
        self.rule = rule
        self.rationale = rationale
        self.cites = cites or []
        self.confidence = confidence

    def to_dict(self) -> Dict[str, Any]:
        return {"outcome": self.outcome, "rule": self.rule,
                "rationale": self.rationale, "cites": self.cites,
                "confidence": self.confidence}


class TierOneRules:
    """Deterministic rules over the case file. Each rule is small, pure,
    and named — R-CODES are stable public identifiers the UI shows and
    the docs explain. A rule either decides with citations or abstains.
    """

    @classmethod
    def evaluate(cls, dispute: BazarDisputeModel,
                 case: Dict[str, Any]) -> Optional[RuleHit]:
        """Run the rules in precedence order; first decisive hit wins."""
        for rule_fn in (cls._r_ship_01, cls._r_pay_01, cls._r_dlv_01,
                        cls._r_dig_01, cls._r_sil_01, cls._r_dlv_02):
            hit = rule_fn(dispute, case)
            if hit is not None:
                return hit
        return None

    # ── R-SHIP-01: paid, never shipped ──────────────────────────────────
    @staticmethod
    def _r_ship_01(dispute: BazarDisputeModel,
                   case: Dict[str, Any]) -> Optional[RuleHit]:
        """Proof sealed, ship deadline + grace missed, no tracking → buyer.
        The classic take-the-money-ghost. The leaf proves the deadline."""
        deal = case["deal"]
        if dispute.reason not in ("not_received", "seller_silent"):
            return None
        if deal.listing_type != "physical":
            return None
        if case["shipment"] is not None:
            return None
        if deal.proof_sealed_at is None or deal.ship_deadline_at is None:
            return None
        if case["now"] <= deal.ship_deadline_at + SHIP_GRACE_HOURS * 3600:
            return None
        return RuleHit(
            OUTCOME_BUYER, "R-SHIP-01",
            "Payment proof sealed and the ship deadline plus grace elapsed "
            "with no tracking ever added. The seller took the money and "
            "never shipped.",
            confidence=1.0)

    # ── R-PAY-01: agreed, never paid ────────────────────────────────────
    @staticmethod
    def _r_pay_01(dispute: BazarDisputeModel,
                  case: Dict[str, Any]) -> Optional[RuleHit]:
        """Seller opens payment_missing, no proof sealed, grace elapsed →
        cancel the deal. Nobody is 'at fault' enough to burn a Verdict;
        the room just closes."""
        deal = case["deal"]
        if dispute.reason != "payment_missing":
            return None
        if case["proof"] is not None:
            return None
        if deal.agreed_at is None:
            return None
        if case["now"] <= deal.agreed_at + PROOF_GRACE_HOURS * 3600:
            return None
        return RuleHit(
            OUTCOME_CANCEL, "R-PAY-01",
            "Deal agreed but no payment proof was sealed within the grace "
            "window. The deal cancels; no Verdict moves.",
            confidence=1.0)

    # ── R-DLV-01: claimed delivery, label never moved ───────────────────
    @staticmethod
    def _r_ship_label_only(shipment: Optional[BazarShipmentModel]) -> bool:
        return (shipment is not None and shipment.status == "label_created")

    @classmethod
    def _r_dlv_01(cls, dispute: BazarDisputeModel,
                  case: Dict[str, Any]) -> Optional[RuleHit]:
        """Buyer says not_received; tracking exists but shows only a label
        created (never picked up) well past the deadline → buyer. The
        seller printed a label to stop the clock — the checkpoint log
        betrays it."""
        deal = case["deal"]
        shipment = case["shipment"]
        if dispute.reason != "not_received":
            return None
        if deal.listing_type != "physical":
            return None
        if not cls._r_ship_label_only(shipment):
            return None
        if deal.ship_deadline_at is None:
            return None
        if case["now"] <= deal.ship_deadline_at + SHIP_GRACE_HOURS * 3600:
            return None
        return RuleHit(
            OUTCOME_BUYER, "R-DLV-01",
            "Tracking shows a label was created but the carrier never "
            "reported pickup, and the deadline plus grace has passed. A "
            "printed label is not a shipment.",
            confidence=0.95)

    # ── R-DLV-02: carrier says delivered, window elapsed ────────────────
    @staticmethod
    def _r_dlv_02(dispute: BazarDisputeModel,
                  case: Dict[str, Any]) -> Optional[RuleHit]:
        """Buyer disputes not_received, but a CARRIER source marked it
        delivered and the inspection window already elapsed without the
        dispute being opened in time → seller. The window is the deal's
        own terms; silence past it is consent."""
        deal = case["deal"]
        shipment = case["shipment"]
        if dispute.reason != "not_received":
            return None
        if shipment is None or shipment.delivered_source != "carrier":
            return None
        if deal.inspection_ends_at is None:
            return None
        # Dispute opened AFTER the window closed → buyer slept.
        if dispute.opened_at <= deal.inspection_ends_at:
            return None
        return RuleHit(
            OUTCOME_SELLER, "R-DLV-02",
            "The carrier confirmed delivery and the inspection window "
            "elapsed before this dispute was opened. The window is part "
            "of the agreed terms.",
            confidence=0.9)

    # ── R-DIG-01: dead payload, never accessed, window elapsed ──────────
    @staticmethod
    def _r_dig_01(dispute: BazarDisputeModel,
                  case: Dict[str, Any]) -> Optional[RuleHit]:
        """Digital: buyer says dead_payload, the payload was NEVER accessed
        and the window elapsed → buyer. A payload nobody could open is
        not a delivery. (If it WAS accessed, this rule abstains — that
        case needs judgment, and judgment belongs to Tier 2.)"""
        deal = case["deal"]
        delivery = case["delivery"]
        if dispute.reason != "dead_payload":
            return None
        if deal.listing_type != "digital":
            return None
        if delivery is None:
            return RuleHit(
                OUTCOME_BUYER, "R-DIG-01",
                "No sealed delivery exists for this digital deal at all.",
                confidence=1.0)
        if delivery.first_accessed_at is not None:
            return None  # accessed → judgment call → Tier 2
        if case["now"] <= (delivery.delivered_at or case["now"]):
            return None
        return RuleHit(
            OUTCOME_BUYER, "R-DIG-01",
            "The sealed payload was never accessed — a delivery nobody "
            "can open is not a delivery.",
            confidence=0.9)

    # ── R-SIL-01: buyer_silent after delivery + window ──────────────────
    @staticmethod
    def _r_sil_01(dispute: BazarDisputeModel,
                  case: Dict[str, Any]) -> Optional[RuleHit]:
        """Seller opens buyer_silent: delivery confirmed, window elapsed,
        buyer never confirmed → seller. This is the sweep's manual twin:
        the engine normally auto-completes these, so reaching court means
        the deal was disputed first and the facts still favor the seller."""
        deal = case["deal"]
        if dispute.reason != "buyer_silent":
            return None
        if deal.delivered_at is None or deal.inspection_ends_at is None:
            return None
        if case["now"] <= deal.inspection_ends_at:
            return None
        return RuleHit(
            OUTCOME_SELLER, "R-SIL-01",
            "Delivery is sealed and the inspection window elapsed with no "
            "buyer response. Silence inside the window is consent.",
            confidence=0.9)


# ==============================================================================
# SECTION 5: TIER-3 — THE DETERMINISTIC PUBLIC FALLBACK
# ==============================================================================

class TierThreeFallback:
    """When rules abstain and no jury is wired: a deterministic, publicly
    documented algorithm. Anyone can re-run it from the same inputs and
    get the same answer — that reproducibility is the entire point.

    Algorithm (public, frozen):
        1. evidence_weight = sha512_int(dispute_id | sorted leaf hashes)
        2. reliability     = (buyer kept_word_pct + seller kept_word_pct),
           tie-broken by sealed_deals, then by herald_id lexical order
        3. outcome         = side with higher reliability IF evidence
           weight is even, else the other side — the weight coin-flip
           exists so neither party can game reliability into a guarantee
        4. BOTH parties take a contested mark: fog is nobody's clean win
    """

    @staticmethod
    def _reliability(herald: Optional[BazarHeraldModel]
                     ) -> Tuple[float, int, str]:
        """Reliability key for one side. A missing herald row is not an
        error on the fog path — the court must rule with whatever survives
        the deal, so an absent party sorts as least reliable instead of
        raising and taking the whole fallback down with it."""
        if herald is None:
            return (0.0, 0, "")
        return (herald.kept_word_pct, herald.sealed_deals, herald.herald_id)

    @classmethod
    def rule(cls, dispute: BazarDisputeModel,
             buyer: BazarHeraldModel, seller: BazarHeraldModel,
             evidence: List[Dict[str, Any]]) -> RuleHit:
        leaf_hashes = sorted(str(e.get("leaf_hash", "")) for e in evidence)
        digest = hashlib.sha512(
            (dispute.dispute_id + "|" + "|".join(leaf_hashes)).encode()
        ).hexdigest()
        weight_even = int(digest, 16) % 2 == 0

        buyer_key = cls._reliability(buyer)
        seller_key = cls._reliability(seller)
        reliable_side = OUTCOME_BUYER if buyer_key >= seller_key else OUTCOME_SELLER
        outcome = reliable_side if weight_even else (
            OUTCOME_SELLER if reliable_side == OUTCOME_BUYER else OUTCOME_BUYER)

        return RuleHit(
            outcome, "T3-FALLBACK",
            "Tier-3 deterministic fallback: no rule decided and no jury is "
            "wired. The outcome is reproducible from public inputs; both "
            "parties carry a contested mark because the system could not "
            "see clearly.",
            cites=leaf_hashes[:8], confidence=0.5)


# ==============================================================================
# SECTION 6: THE COURT — dispute lifecycle and ruling application
# ==============================================================================

class CourtService:
    """Disputes: open → Tier-1 → (Tier-2 seam) → Tier-3 → sealed ruling.

    The service is deliberately small around the machinery above: it
    orchestrates, seals, and applies. It never invents facts.
    """

    def __init__(self, synod: Optional[SynodDeliberator] = None) -> None:
        # Drop 4: the live Bazar Synod is the default jury. Tests may
        # still pin UnwiredSynod() (or a stub) explicitly.
        self.synod: SynodDeliberator = synod or _default_synod()

    # ── Opening ─────────────────────────────────────────────────────────

    async def open_dispute(self, deal_id: str, opener: BazarHeraldModel,
                           reason: str, statement: Optional[str] = None,
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        """Open a dispute. The deal freezes (state → DISPUTED), bonds are
        recorded (pilot-waived), the evidence manifest is built, and
        Tier-1 runs immediately — most disputes get their ruling in the
        same request that opened them."""
        if reason not in DISPUTE_REASONS:
            raise InvalidDisputeReasonError(
                "unknown dispute reason", allowed=list(DISPUTE_REASONS))

        async with _OwnedSession(db) as (s, owned):
            deal = (await s.execute(
                select(BazarDealModel).where(
                    BazarDealModel.deal_id == deal_id)
            )).scalar_one_or_none()
            if deal is None:
                raise DisputeNotFoundError("deal not found")
            if opener.herald_id not in (deal.buyer_herald_id,
                                        deal.seller_herald_id):
                raise NotPartyError("only a party can open a dispute")
            if deal.open_dispute_id:
                raise DisputeAlreadyOpenError(
                    "this deal already has an open dispute",
                    dispute_id=deal.open_dispute_id)
            if deal.state not in (DealState.AGREED, DealState.PROOF_SEALED,
                                  DealState.SHIPPED, DealState.DELIVERED):
                raise DisputeNotAllowedError(
                    f"a deal in state '{deal.state}' cannot be disputed")

            realm = await s.get(BazarRealmModel, deal.realm_id)
            bond = float(realm.dispute_bond_usd) if realm else 5.0
            fees_on = bool(realm.fees_enabled) if realm else False

            dispute = BazarDisputeModel(
                deal_id=deal.deal_id,
                realm_id=deal.realm_id,
                opened_by_herald_id=opener.herald_id,
                reason=reason,
                statement=(statement or "").strip()[:4000] or None,
                tier=DisputeTier.RULES,
                state=DisputeState.RULES_REVIEW,
                bond_amount=bond,
                bond_buyer_staked=not fees_on,   # pilot: waived, recorded
                bond_seller_staked=not fees_on,
                deal_value_usd_ref=deal.price_usd_ref,
                within_auto_cap=True,
            )
            s.add(dispute)
            await s.flush()

            manifest = await EvidenceCollector.build(s, dispute)
            dispute.evidence_leaves = manifest
            _arm(s, dispute)
            await _seal_bazar(s, dispute, "BAZAR_DISPUTE_OPENED",
                              dispute_id=dispute.dispute_id,
                              deal_id=deal.deal_id,
                              reason=reason,
                              opened_by=opener.herald_id,
                              evidence_count=len(manifest),
                              bond=bond)

            _disp_ts = utc_now()
            _arm(s, deal)
            await ChainWriter.seal(
                s, deal, "dispute_opened",
                payload={"dispute_id": dispute.dispute_id,
                         "reason": reason,
                         "opened_by": opener.herald_id,
                         "evidence_count": len(manifest),
                         "bond": bond, "bond_mode": ("pilot_waived"
                                                     if not fees_on
                                                     else "staged")},
                actor_herald_id=opener.herald_id,
                post_state={"state": DealState.DISPUTED, "disputed_at": _disp_ts,
                            "open_dispute_id": dispute.dispute_id})
            deal.state = DealState.DISPUTED
            deal.disputed_at = _disp_ts
            deal.open_dispute_id = dispute.dispute_id
            await _seal_bazar(s, deal, "BAZAR_DEAL_DISPUTED",
                              state=deal.state,
                              dispute_id=dispute.dispute_id)

            result = await self._run_tier1(s, dispute, deal)
            if owned:
                await s.flush()
            return {"dispute": dispute.to_dict(), "tier1": result}

    # ── Tier-1 ──────────────────────────────────────────────────────────

    async def _run_tier1(self, s: AsyncSession, dispute: BazarDisputeModel,
                         deal: BazarDealModel) -> Dict[str, Any]:
        """Run the rules. Decisive → seal + apply. Indecisive → escalate
        honestly. Either way the outcome is on the chain."""
        case = await EvidenceCollector.case_file(s, deal)
        hit = TierOneRules.evaluate(dispute, case)
        if hit is None:
            return await self._escalate(s, dispute, deal)
        dispute.rules_outcome = ("buyer" if hit.outcome == OUTCOME_BUYER
                                 else "seller" if hit.outcome == OUTCOME_SELLER
                                 else "cancel")
        _arm(s, dispute)
        await _seal_bazar(s, dispute, "BAZAR_DISPUTE_TIER1_RULED",
                          dispute_id=dispute.dispute_id,
                          rules_outcome=dispute.rules_outcome)
        ruling = await self._seal_ruling(
            s, dispute, deal, tier=DisputeTier.RULES,
            outcome=hit.outcome, confidence=hit.confidence,
            rationale=hit.rule + ": " + hit.rationale, cites=hit.cites)
        await self._apply_ruling(s, dispute, deal, ruling)
        await self._observe_flags(s, dispute, deal, ruling)
        return {"decisive": True, "hit": hit.to_dict(),
                "ruling": ruling.to_dict()}

    # ── Escalation: Tier-2 seam, Tier-3 fallback ────────────────────────

    async def _escalate(self, s: AsyncSession, dispute: BazarDisputeModel,
                        deal: BazarDealModel) -> Dict[str, Any]:
        """Rules abstained. Try the Synod seam; if no jury is wired (the
        pilot state until Drop 4), degrade to Tier-3 ON THE RECORD."""
        dispute.tier = DisputeTier.SYNOD
        dispute.state = DisputeState.SYNOD_DELIBERATION
        _arm(s, dispute)
        await _seal_bazar(s, dispute, "BAZAR_DISPUTE_ESCALATED_SYNOD",
                          dispute_id=dispute.dispute_id,
                          tier=dispute.tier, state=dispute.state)
        seed = sha512_hex(
            f"{dispute.dispute_id}|{deal.chain_head}".encode())

        try:
            verdict = await self.synod.deliberate(
                dispute, dispute.evidence_leaves or [], seed)
        except SynodNotWiredError as exc:
            logger.info("synod unwired for %s — tier-3 fallback",
                        dispute.dispute_id)
            return await self._tier3(s, dispute, deal, reason=str(exc))

        outcome = str(verdict.get("outcome", ""))
        if outcome not in (OUTCOME_BUYER, OUTCOME_SELLER, OUTCOME_CANCEL):
            return await self._tier3(s, dispute, deal,
                                     reason="synod returned no outcome")
        ruling = await self._seal_ruling(
            s, dispute, deal, tier=DisputeTier.SYNOD,
            outcome=outcome,
            confidence=float(verdict.get("confidence", 0.5)),
            rationale="Synod deliberation (8-ward jury)",
            ward_votes=verdict.get("ward_votes") or [],
            transcript_hash=verdict.get("transcript_hash"),
            quorum_size=len(verdict.get("ward_votes") or []))
        await self._apply_ruling(s, dispute, deal, ruling)
        await self._observe_flags(s, dispute, deal, ruling)
        return {"decisive": True, "tier": DisputeTier.SYNOD,
                "ruling": ruling.to_dict()}

    async def _tier3(self, s: AsyncSession, dispute: BazarDisputeModel,
                     deal: BazarDealModel, reason: str) -> Dict[str, Any]:
        """The fog path. Deterministic, public, and it marks BOTH parties
        contested — a fallback ruling is a scar, not a trophy."""
        dispute.tier = DisputeTier.FALLBACK
        _arm(s, dispute)
        await _seal_bazar(s, dispute, "BAZAR_DISPUTE_FALLBACK",
                          dispute_id=dispute.dispute_id,
                          tier=dispute.tier, reason=reason)
        buyer = await s.get(BazarHeraldModel, deal.buyer_herald_id)
        seller = await s.get(BazarHeraldModel, deal.seller_herald_id)
        hit = TierThreeFallback.rule(dispute, buyer, seller,
                                     dispute.evidence_leaves or [])
        ruling = await self._seal_ruling(
            s, dispute, deal, tier=DisputeTier.FALLBACK,
            outcome=hit.outcome, confidence=hit.confidence,
            rationale=hit.rule + ": " + hit.rationale + f" ({reason})",
            cites=hit.cites)
        await self._apply_ruling(s, dispute, deal, ruling)
        await self._observe_flags(s, dispute, deal, ruling)
        return {"decisive": True, "tier": DisputeTier.FALLBACK,
                "fallback_reason": reason, "ruling": ruling.to_dict()}

    # ── Ruling sealing ──────────────────────────────────────────────────

    async def _seal_ruling(self, s: AsyncSession,
                           dispute: BazarDisputeModel,
                           deal: BazarDealModel,
                           tier: int, outcome: str,
                           confidence: float, rationale: str,
                           cites: Optional[List[str]] = None,
                           ward_votes: Optional[List[Dict[str, Any]]] = None,
                           transcript_hash: Optional[str] = None,
                           quorum_size: Optional[int] = None,
                           appeal_of: Optional[str] = None
                           ) -> BazarDisputeRulingModel:
        """Write the ruling row, seal its hash, seal the deal leaf. The
        Verdict deltas ride the ruling row — auditable forever."""
        deltas = self._compute_deltas(tier, outcome)
        ruling = BazarDisputeRulingModel(
            dispute_id=dispute.dispute_id,
            deal_id=deal.deal_id,
            realm_id=deal.realm_id,
            tier=tier,
            outcome=outcome,
            confidence=confidence,
            quorum_size=quorum_size,
            ward_votes=ward_votes,
            transcript_hash=transcript_hash,
            verdict_deltas=deltas,
            bond_disposition=self._bond_disposition(outcome),
            appeal_of=appeal_of,
            is_final=True,
        )
        s.add(ruling)
        await s.flush()
        ruling.ruling_hash = ruling.compute_ruling_hash()
        await _seal_bazar(s, ruling, "BAZAR_DISPUTE_RULING_SEALED",
                          ruling_id=ruling.ruling_id, outcome=outcome,
                          tier=tier, ruling_hash=ruling.ruling_hash)

        _arm(s, deal)
        await ChainWriter.seal(
            s, deal, "ruled",
            payload={"dispute_id": dispute.dispute_id,
                     "ruling_id": ruling.ruling_id,
                     "tier": tier, "outcome": outcome,
                     "confidence": confidence,
                     "ruling_hash": ruling.ruling_hash,
                     "rationale": rationale[:500],
                     "cites": (cites or [])[:8]},
            actor_herald_id=None,
            actor_kind=("synod" if tier == DisputeTier.SYNOD else "engine"),
            post_state={})
        return ruling

    @staticmethod
    def _compute_deltas(tier: int, outcome: str) -> Dict[str, int]:
        """Who moves, by how much. Tier-3 marks BOTH — fog tax."""
        if tier == DisputeTier.FALLBACK:
            return {"buyer": CONTESTED_MARK_DELTA,
                    "seller": CONTESTED_MARK_DELTA}
        if outcome == OUTCOME_BUYER:
            return {"buyer": DISPUTE_WON_DELTA, "seller": DISPUTE_LOST_DELTA}
        if outcome == OUTCOME_SELLER:
            return {"buyer": DISPUTE_LOST_DELTA, "seller": DISPUTE_WON_DELTA}
        return {"buyer": 0, "seller": 0}  # cancel: nobody bleeds

    @staticmethod
    def _bond_disposition(outcome: str) -> str:
        if outcome == OUTCOME_BUYER:
            return "buyer_keeps"
        if outcome == OUTCOME_SELLER:
            return "seller_keeps"
        return "split"

    # ── Ruling application ──────────────────────────────────────────────

    async def _apply_ruling(self, s: AsyncSession,
                            dispute: BazarDisputeModel,
                            deal: BazarDealModel,
                            ruling: BazarDisputeRulingModel) -> None:
        """Move the world to match the ruling: deal state, Verdicts,
        listing state, dispute state, observer events. All inside the
        same transaction as the ruling seal — the court's word and its
        effects are atomic."""
        now = utc_now()
        _arm(s, dispute)
        _arm(s, deal)
        dispute.state = DisputeState.FINAL
        dispute.ruled_at = now
        dispute.final_at = now
        deal.resolved_at = now
        deal.open_dispute_id = None

        deltas = ruling.verdict_deltas or {}
        buyer = await s.get(BazarHeraldModel, deal.buyer_herald_id)
        seller = await s.get(BazarHeraldModel, deal.seller_herald_id)

        listing = (await s.execute(
            select(BazarListingModel).where(
                BazarListingModel.listing_id == deal.listing_id)
        )).scalar_one_or_none()
        if ruling.outcome == OUTCOME_CANCEL:
            # Cancelled: the item was never sold — back on the shelf.
            deal.state = DealState.CANCELLED
            deal.cancelled_at = now
            if listing is not None and listing.status == ListingStatus.RESERVED:
                listing.status = ListingStatus.ACTIVE
        elif ruling.outcome == OUTCOME_BUYER:
            # Buyer favored: the deal failed for the seller — the item was
            # NOT legitimately sold, so it returns to the shelf.
            deal.state = DealState.RESOLVED
            if listing is not None and listing.status == ListingStatus.RESERVED:
                listing.status = ListingStatus.ACTIVE
        else:
            # Seller favored: delivery stood — the sale stands.
            deal.state = DealState.RESOLVED
            if listing is not None and listing.status == ListingStatus.RESERVED:
                listing.status = ListingStatus.SOLD

        if buyer is not None:
            _arm(s, buyer)
            buyer.apply_verdict_delta(int(deltas.get("buyer", 0)))
            if ruling.tier == DisputeTier.FALLBACK:
                buyer.contested_marks = int(buyer.contested_marks or 0) + 1
            elif ruling.outcome == OUTCOME_BUYER:
                buyer.disputes_won = int(buyer.disputes_won or 0) + 1
            elif ruling.outcome == OUTCOME_SELLER:
                buyer.disputes_lost = int(buyer.disputes_lost or 0) + 1
            await _seal_bazar(s, buyer, "BAZAR_HERALD_RULING_APPLIED",
                              verdict=buyer.verdict, role="buyer",
                              outcome=ruling.outcome, tier=ruling.tier,
                              dispute_id=dispute.dispute_id)
        if seller is not None:
            _arm(s, seller)
            seller.apply_verdict_delta(int(deltas.get("seller", 0)))
            if ruling.tier == DisputeTier.FALLBACK:
                seller.contested_marks = int(seller.contested_marks or 0) + 1
            elif ruling.outcome == OUTCOME_SELLER:
                seller.disputes_won = int(seller.disputes_won or 0) + 1
            elif ruling.outcome == OUTCOME_BUYER:
                seller.disputes_lost = int(seller.disputes_lost or 0) + 1
            await _seal_bazar(s, seller, "BAZAR_HERALD_RULING_APPLIED",
                              verdict=seller.verdict, role="seller",
                              outcome=ruling.outcome, tier=ruling.tier,
                              dispute_id=dispute.dispute_id)

        # Seal the dispute, deal, and (if reserved) listing after all mutations
        await _seal_bazar(s, dispute, "BAZAR_DISPUTE_FINAL",
                          dispute_id=dispute.dispute_id,
                          deal_id=deal.deal_id,
                          outcome=ruling.outcome,
                          tier=ruling.tier,
                          ruled_at=now)
        await _seal_bazar(s, deal, "BAZAR_DEAL_RULED",
                          state=deal.state,
                          dispute_id=dispute.dispute_id,
                          ruling_id=ruling.ruling_id,
                          outcome=ruling.outcome,
                          tier=ruling.tier)
        if listing is not None:
            _arm(s, listing)
            await _seal_bazar(s, listing, "BAZAR_LISTING_RULING_APPLIED",
                              status=listing.status,
                              deal_id=deal.deal_id,
                              outcome=ruling.outcome)
        await s.flush()
        loser_id, winner_id = self._loser_winner(deal, ruling.outcome)
        if loser_id:
            await _emit("dispute_lost", deal,
                        {"loser_herald_id": loser_id,
                         "winner_herald_id": winner_id,
                         "ruling_id": ruling.ruling_id,
                         "tier": ruling.tier}, db=s)
        if winner_id:
            await _emit("dispute_won", deal,
                        {"winner_herald_id": winner_id,
                         "loser_herald_id": loser_id,
                         "ruling_id": ruling.ruling_id,
                         "tier": ruling.tier}, db=s)
        logger.info("dispute %s ruled %s (tier %d)",
                    dispute.dispute_id, ruling.outcome, ruling.tier)

    @staticmethod
    def _loser_winner(deal: BazarDealModel,
                      outcome: str) -> Tuple[Optional[str], Optional[str]]:
        if outcome == OUTCOME_BUYER:
            return deal.seller_herald_id, deal.buyer_herald_id
        if outcome == OUTCOME_SELLER:
            return deal.buyer_herald_id, deal.seller_herald_id
        return None, None

    async def _observe_flags(self, s: AsyncSession,
                             dispute: BazarDisputeModel,
                             deal: BazarDealModel,
                             ruling: BazarDisputeRulingModel) -> None:
        """Drop 4: let the flag plane watch every sealed ruling.

        Runs INSIDE the ruling transaction, after _apply_ruling moved
        the counters, so patterns evaluate the world as it will commit.
        The contract with bazar_flags.observe_ruling: it rides this
        session, computes before it stages, and never does I/O. This
        wrapper is the final net: flags NEVER sink a ruling — any
        failure here is logged and the ruling stands."""
        try:
            from harmos.services.bazar_flags import flag_service
            await flag_service.observe_ruling(s, dispute, deal, ruling)
        except Exception:  # noqa: BLE001 — observation, not a veto
            logger.exception("flag observation failed for ruling %s",
                             ruling.ruling_id)

    # ── Appeals ─────────────────────────────────────────────────────────

    async def appeal(self, dispute_id: str, appellant: BazarHeraldModel,
                     statement: Optional[str] = None,
                     db: Optional[AsyncSession] = None
                     ) -> Dict[str, Any]:
        """One fresh draw (Phase-0 lock): a ruling may be appealed once
        within 72h, producing a NEW ruling row chained via appeal_of with
        a freshly seeded deliberation. Rulings are never edited in place.
        """
        async with _OwnedSession(db) as (s, owned):
            dispute = (await s.execute(
                select(BazarDisputeModel).where(
                    BazarDisputeModel.dispute_id == dispute_id)
            )).scalar_one_or_none()
            if dispute is None:
                raise DisputeNotFoundError("dispute not found")

            deal = (await s.execute(
                select(BazarDealModel).where(
                    BazarDealModel.deal_id == dispute.deal_id)
            )).scalar_one_or_none()
            if deal is None:
                raise DisputeNotFoundError("deal not found")
            if appellant.herald_id not in (deal.buyer_herald_id,
                                           deal.seller_herald_id):
                raise NotPartyError("only a party can appeal")

            prior = (await s.execute(
                select(BazarDisputeRulingModel)
                .where(BazarDisputeRulingModel.dispute_id == dispute_id)
                .order_by(desc(BazarDisputeRulingModel.created_at))
            )).scalars().all()
            if not prior:
                raise DisputeNotAllowedError("nothing to appeal yet")
            if len(prior) > MAX_APPEALS_PER_DISPUTE:
                raise DisputeNotAllowedError(
                    "this dispute has already used its one appeal")
            last = prior[0]
            if utc_now() > float(last.created_at) + APPEAL_WINDOW_HOURS * 3600:
                raise AppealWindowClosedError(
                    "the 72h appeal window has closed",
                    ruled_at=last.created_at)

            # The deal re-freezes while the fresh draw deliberates.
            _arm(s, deal)
            _arm(s, dispute)
            deal.state = DealState.DISPUTED
            deal.open_dispute_id = dispute.dispute_id
            dispute.state = DisputeState.APPEALED
            dispute.tier = DisputeTier.SYNOD
            last.is_final = False
            await _seal_bazar(s, dispute, "BAZAR_DISPUTE_APPEALED",
                              dispute_id=dispute.dispute_id,
                              appeal_of=last.ruling_id,
                              by=appellant.herald_id)
            await _seal_bazar(s, deal, "BAZAR_DEAL_APPEAL_REOPENED",
                              state=deal.state,
                              dispute_id=dispute.dispute_id,
                              appeal_of=last.ruling_id)

            await ChainWriter.seal(
                s, deal, "appeal_opened",
                payload={"dispute_id": dispute.dispute_id,
                         "appeal_of": last.ruling_id,
                         "by": appellant.herald_id,
                         "statement": (statement or "")[:500]},
                actor_herald_id=appellant.herald_id,
                post_state={"state": DealState.DISPUTED,
                            "open_dispute_id": dispute.dispute_id})

            seed = sha512_hex(
                f"appeal|{dispute.dispute_id}|{last.ruling_hash}".encode())
            try:
                verdict = await self.synod.deliberate(
                    dispute, dispute.evidence_leaves or [], seed)
                outcome = str(verdict.get("outcome", ""))
                if outcome not in (OUTCOME_BUYER, OUTCOME_SELLER,
                                   OUTCOME_CANCEL):
                    raise SynodNotWiredError("no outcome")
                ruling = await self._seal_ruling(
                    s, dispute, deal, tier=DisputeTier.SYNOD,
                    outcome=outcome,
                    confidence=float(verdict.get("confidence", 0.5)),
                    rationale="Appeal — fresh Synod draw",
                    ward_votes=verdict.get("ward_votes") or [],
                    transcript_hash=verdict.get("transcript_hash"),
                    quorum_size=len(verdict.get("ward_votes") or []),
                    appeal_of=last.ruling_id)
            except SynodNotWiredError:
                buyer = await s.get(BazarHeraldModel, deal.buyer_herald_id)
                seller = await s.get(BazarHeraldModel, deal.seller_herald_id)
                hit = TierThreeFallback.rule(
                    dispute, buyer, seller, dispute.evidence_leaves or [])
                ruling = await self._seal_ruling(
                    s, dispute, deal, tier=DisputeTier.FALLBACK,
                    outcome=hit.outcome, confidence=hit.confidence,
                    rationale="Appeal — " + hit.rule + ": " + hit.rationale,
                    cites=hit.cites, appeal_of=last.ruling_id)

            await self._apply_ruling(s, dispute, deal, ruling)
            await self._observe_flags(s, dispute, deal, ruling)
            if owned:
                await s.flush()
            await _seal_bazar(s, last, "BAZAR_DISPUTE_RULING_SUPERSEDED",
                              ruling_id=last.ruling_id, appeal_of=last.ruling_id)
            return {"ok": True, "appeal_of": last.ruling_id,
                    "ruling": ruling.to_dict()}

    # ── Reads ───────────────────────────────────────────────────────────

    async def get_dispute(self, dispute_id: str,
                          viewer: Optional[BazarHeraldModel] = None,
                          db: Optional[AsyncSession] = None
                          ) -> Dict[str, Any]:
        """The m12/m13 dispute room. Party check when a viewer is given;
        platform sentinel reads pass viewer=None."""
        async with _OwnedSession(db) as (s, _):
            dispute = (await s.execute(
                select(BazarDisputeModel).where(
                    BazarDisputeModel.dispute_id == dispute_id)
            )).scalar_one_or_none()
            if dispute is None:
                raise DisputeNotFoundError("dispute not found")
            deal = (await s.execute(
                select(BazarDealModel).where(
                    BazarDealModel.deal_id == dispute.deal_id)
            )).scalar_one_or_none()
            if viewer is not None and deal is not None:
                if viewer.herald_id not in (deal.buyer_herald_id,
                                            deal.seller_herald_id):
                    raise NotPartyError("you are not a party to this dispute")
            rulings = (await s.execute(
                select(BazarDisputeRulingModel)
                .where(BazarDisputeRulingModel.dispute_id == dispute_id)
                .order_by(BazarDisputeRulingModel.created_at)
            )).scalars().all()
            return {
                "dispute": dispute.to_dict(),
                "deal": deal.to_dict() if deal else None,
                "rulings": [r.to_dict() for r in rulings],
                "evidence": dispute.evidence_leaves or [],
                "appeal_window_open": self._appeal_window_open(rulings),
            }

    @staticmethod
    def _appeal_window_open(rulings: List[BazarDisputeRulingModel]) -> bool:
        if not rulings:
            return False
        if len(rulings) > MAX_APPEALS_PER_DISPUTE:
            return False
        return utc_now() <= float(
            rulings[-1].created_at) + APPEAL_WINDOW_HOURS * 3600

    async def realm_disputes(self, realm_id: str = GENESIS_REALM_ID,
                             state: Optional[str] = None,
                             page: int = 1, per_page: int = 20,
                             db: Optional[AsyncSession] = None
                             ) -> Dict[str, Any]:
        """The o19/p24 dispute monitor — rows + counts."""
        per_page = max(1, min(int(per_page), 50))
        async with _OwnedSession(db) as (s, _):
            conds = [BazarDisputeModel.realm_id == realm_id]
            if state:
                conds.append(BazarDisputeModel.state == state)
            total = int((await s.execute(
                select(func.count(BazarDisputeModel.id)).where(*conds)
            )).scalar_one())
            rows = (await s.execute(
                select(BazarDisputeModel).where(*conds)
                .order_by(desc(BazarDisputeModel.opened_at))
                .offset((max(1, page) - 1) * per_page).limit(per_page)
            )).scalars().all()
            out = []
            for d in rows:
                deal = (await s.execute(
                    select(BazarDealModel).where(
                        BazarDealModel.deal_id == d.deal_id)
                )).scalar_one_or_none()
                out.append({
                    "dispute_id": d.dispute_id,
                    "deal_no": deal.deal_no if deal else None,
                    "reason": d.reason,
                    "tier": d.tier,
                    "state": d.state,
                    "opened_at": d.opened_at,
                    "value_usd_ref": d.deal_value_usd_ref,
                })
            return {"items": out, "total": total, "page": page,
                    "per_page": per_page,
                    "has_more": page * per_page < total}


# ==============================================================================
# SECTION 7: SINGLETONS
# ==============================================================================

court_service = CourtService()


__all__ = [
    # Exceptions
    "BazarCourtError", "DisputeNotFoundError", "DisputeAlreadyOpenError",
    "InvalidDisputeReasonError", "DisputeNotAllowedError",
    "AppealWindowClosedError", "SynodNotWiredError",
    # Machinery
    "SynodDeliberator", "UnwiredSynod", "EvidenceCollector",
    "RuleHit", "TierOneRules", "TierThreeFallback", "CourtService",
    # Vocabulary
    "DISPUTE_REASONS", "OUTCOME_BUYER", "OUTCOME_SELLER",
    "OUTCOME_CANCEL", "OUTCOME_CONTESTED",
    # Constants other planes legitimately read
    "DISPUTE_LOST_DELTA", "DISPUTE_WON_DELTA", "CONTESTED_MARK_DELTA",
    "APPEAL_WINDOW_HOURS", "SYNOD_WARD_COUNT", "SYNOD_QUORUM",
    # Singleton
    "court_service",
]
