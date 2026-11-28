# -*- coding: utf-8 -*-
"""
Harmos BAZAR Deals Service — The Sealed State Machine
======================================================
USPTO Patent Application #63/915,788

A deal is a room where two Heralds trade. Every meaningful moment inside
that room — opening, agreement, payment proof, tracking, delivery,
confirmation, completion, cancellation, dispute — is written as a merkle
leaf in bazar_deal_events BEFORE the fast-read projection (bazar_deals)
moves. The chain is the truth; the projection is a cache. If they ever
disagree, the chain wins and the projection is rebuilt.

Money doctrine (Phase-0 lock): no funds ever sit in Harmos. The state
machine only ever tracks PROOF of payment and PROOF of delivery — the
counterparty risk is bounded by the inspection window and the court, not
by custody. A "payment proof" is a sealed file hash plus masked metadata;
HARMOS never sees account numbers, never touches the rail.

State machine:
    DRAFT → AGREED → PROOF_SEALED → SHIPPED → DELIVERED → COMPLETED
                                   ↘ CANCELLED
                                   ↘ DISPUTED → (ruling) → RESOLVED
    Digital goods skip SHIPPED: PROOF_SEALED → DELIVERED via sealed
    payload delivery (hash + timestamp), buyer access confirmation or
    inspection-window silence completes the deal.

The observer seam: reputation effects (Verdict deltas, vouch observation)
are delivered through a registered-observer bus so this module never
imports bazar_reputation — the dependency arrow points one way.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Callable, Dict, Final, List, Optional, Tuple

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal import ActorContext, SealWriter
from harmos.database import AsyncSessionLocal
from harmos.models.bazar import (
    BazarDealEventModel,
    BazarDealMessageModel,
    BazarDealModel,
    BazarDigitalDeliveryModel,
    BazarHeraldModel,
    BazarListingModel,
    BazarListingPhotoModel,
    BazarPaymentProofModel,
    BazarRealmModel,
    BazarShipmentModel,
    DealState,
    ListingStatus,
    ListingType,
    merkle_leaf,
    sha512_hex,
    utc_now,
)
# Phase 22 — the trust vocabulary. Leaf module (models + auth session
# helper only): deals may import it without cycling reputation.
from harmos.services.bazar_trust import (
    herald_trust,
    herald_trust_map,
)



def _arm(db, obj) -> None:
    """Register a target for the guard without flushing.

    Use before a downstream call (ChainWriter.seal) flushes while
    the object is dirty. The seal-layer seal is registered later
    by SealWriter.append itself."""
    from harmos.lib.seal.guard import TARGETS_KEY
    db.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())
logger = logging.getLogger("harmos.bazar.deals")

# ==============================================================================
# SECTION 0: CONSTANTS — the deal plane's numbers, in one place
# ==============================================================================

DEAL_COMPLETED_DELTA = 1          # Verdict +1 to both parties (capped 0-100)
SHIP_GRACE_HOURS = 24             # court reads deadline+grace, not deadline
MAX_PHOTOS_PER_LISTING = 10
MAX_MESSAGE_BYTES = 4000
MAX_TITLE_LEN = 200
MAX_DESCRIPTION_BYTES = 8000
FX_SNAPSHOT_TTL_S = 3600          # fx_ref freshness at publish time
GENESIS_REALM_ID = "rlm_bazar_genesis"

# Observer bus — bazar_reputation registers here at import time. Observers
# receive (event_name, deal, context, db) AFTER the deal leaf is sealed.
_deal_observers: List[Callable[..., Any]] = []


def register_deal_observer(fn: Callable[..., Any]) -> None:
    """Reputation hooks subscribe here. Signature:
    async fn(event: str, deal: BazarDealModel, ctx: Dict[str, Any],
             db: Optional[AsyncSession]) -> None
    Events: "completed", "cancelled", "dispute_lost", "dispute_won".

    Transaction contract: when the caller passes its live session as ``db``
    (the normal in-request path), observer writes JOIN that transaction —
    atomic with the ruling/completion that caused them, and safe on
    single-writer databases. When ``db`` is None (engine sweeps), the
    observer opens and commits its own session."""
    _deal_observers.append(fn)


_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="bazar-deals",
    actor_assertion_digest="0" * 128,
)


async def _seal_bazar(session, obj, event_type: str, **extra) -> None:
    """Seal a bazar transition. Caller owns the transaction.

    Arms obj EXPLICITLY (even if clean) plus every dirty sealed entity.
    The explicit arm matters when the same entity is sealed twice in one
    transaction (add_tracking -> mark_delivered, cancel_deal deal + listing
    reactivate): the second seal's entity may be clean from the prior
    flush, but SealWriter.append will dirty it again when writing the
    stream. Without the explicit arm, the guard fires "0 leaf/leaves
    staged" on the second seal.
    """
    from harmos.lib.seal.guard import TARGETS_KEY
    from harmos.lib.seal.mixin import SealedEntityMixin
    # Arm obj explicitly first (covers clean-entity-sealed-twice)
    session.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())
    # Then arm every other dirty sealed entity (multi-entity transactions)
    for instance in list(session.dirty):
        if isinstance(instance, SealedEntityMixin):
            session.info.setdefault(TARGETS_KEY, set()).add(instance.seal_key())
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(session).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)


async def _emit(event: str, deal: BazarDealModel,
                ctx: Optional[Dict[str, Any]] = None,
                db: Optional[AsyncSession] = None) -> None:
    """Notify observers. A broken observer is logged, never fatal — the
    sealed deal must never be hostage to a reputation hiccup."""
    for fn in _deal_observers:
        try:
            await fn(event, deal, ctx or {}, db)
        except Exception:  # noqa: BLE001 — observer isolation is deliberate
            logger.exception("deal observer failed for %s on %s",
                             event, deal.deal_id)


# Chain-listener bus — Drop 6 (the notification dispatcher) registers here.
# Where the observer bus fires on four REPUTATION events, chain listeners
# hear EVERY leaf the ChainWriter seals, immediately after the flush.
# Same isolation law: a broken listener is logged, never fatal.
_chain_listeners: List[Callable[..., Any]] = []


def register_chain_listener(fn: Callable[..., Any]) -> None:
    """Signature:
    async fn(event_type: str, deal: BazarDealModel, payload: Dict[str, Any],
             actor_herald_id: Optional[str], db: Optional[AsyncSession])
    Idempotent: the same function registers once, however many imports ask."""
    if fn not in _chain_listeners:
        _chain_listeners.append(fn)


async def _emit_leaf(event_type: str, deal: BazarDealModel,
                     payload: Optional[Dict[str, Any]],
                     actor_herald_id: Optional[str],
                     db: Optional[AsyncSession]) -> None:
    """Fan one sealed leaf out to the listeners."""
    for fn in _chain_listeners:
        try:
            await fn(event_type, deal, payload or {}, actor_herald_id, db)
        except Exception:  # noqa: BLE001 — listener isolation is deliberate
            logger.exception("chain listener failed for %s on %s",
                             event_type, deal.deal_id)


# ==============================================================================
# SECTION 1: EXCEPTIONS — the deal plane's failure vocabulary
# ==============================================================================

class BazarDealError(Exception):
    code = "deal_error"
    http_status = 400

    def __init__(self, message: str, **context: Any) -> None:
        super().__init__(message)
        self.message = message
        self.context = context

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": False, "error": self.code, "message": self.message,
                "context": self.context}


class ListingNotFoundError(BazarDealError):
    code = "listing_not_found"
    http_status = 404


class ListingNotAvailableError(BazarDealError):
    code = "listing_not_available"
    http_status = 409


class DealNotFoundError(BazarDealError):
    code = "deal_not_found"
    http_status = 404


class NotPartyError(BazarDealError):
    code = "not_a_party"
    http_status = 403


class InvalidTransitionError(BazarDealError):
    code = "invalid_transition"
    http_status = 409


class SealQuotaError(BazarDealError):
    code = "seal_quota_exceeded"
    http_status = 402


class SelfTradeError(BazarDealError):
    code = "self_trade"
    http_status = 422


class ChainIntegrityError(BazarDealError):
    code = "chain_integrity"
    http_status = 500


class TermsViolationError(BazarDealError):
    code = "terms_violation"
    http_status = 422


# ==============================================================================
# SECTION 2: THE CHAIN WRITER — one door through which every leaf passes
# ==============================================================================

class ChainWriter:
    """Seals a deal event as a merkle leaf and advances the deal head.

    leaf_hash = SHA-512(prev_leaf | event_type | canonical(payload) | ts)

    The writer is the ONLY code that inserts into bazar_deal_events and the
    only code that mutates chain_head / chain_length. Every service method
    that changes a deal must seal its leaf first — a state change without
    a leaf is a lie the schema refuses to tell.
    """

    GENESIS_PREV = ""  # empty string — the chain's agreed starting point

    # ── Stage 7c: signed-event machinery ─────────────────────────────

    SIGNER_SEED_ENV: Final[str] = "HARMOS_BAZAR_SIGNER_SEED"

    @classmethod
    def _normalize_terms(cls, terms: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Recursively normalize terms for signed bytes: floats become
        exact 6-decimal strings (cosmetic preferences, not money), ints and
        strings pass, anything else refuses the seal."""
        from harmos.lib.bazar_event_seal import BazarEventSealError, normalize_timestamp
        if terms is None:
            return {}
        out: Dict[str, Any] = {}
        for key, value in terms.items():
            if isinstance(value, bool):
                raise BazarEventSealError(
                    f"terms[{key!r}]: booleans are outside the signed vocabulary")
            if value is None:
                out[key] = "null"
            elif isinstance(value, int):
                out[key] = value
            elif isinstance(value, str):
                out[key] = value
            elif isinstance(value, float):
                out[key] = normalize_timestamp(value)
            elif isinstance(value, dict):
                out[key] = cls._normalize_terms(value)
            else:
                raise BazarEventSealError(
                    f"terms[{key!r}]: {type(value).__name__} has no signed encoding")
        return out

    @classmethod
    def _normalize_snapshot(cls, deal: BazarDealModel,
                            overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Full deal-row snapshot, normalized for signed bytes: money as
        integer minor units, timestamps as fixed 6-decimal strings,
        nullables explicit, terms recursively normalized. `overrides`
        carries the caller's post-mutation values (state, agreed_at, ...).
        Floats/bools never enter the transcript."""
        from harmos.lib.bazar_event_seal import (
            BazarEventSealError, normalize_money, normalize_timestamp)
        def _ts(value):
            return normalize_timestamp(value) if value is not None else "null"
        def _money(value):
            return normalize_money(value) if value is not None else "null"
        def _get(field):
            if overrides and field in overrides:
                return overrides[field]
            return getattr(deal, field)
        try:
            return {
                "deal_id": deal.deal_id, "deal_no": int(deal.deal_no),
                "realm_id": deal.realm_id, "listing_id": deal.listing_id,
                "seller_herald_id": deal.seller_herald_id,
                "buyer_herald_id": deal.buyer_herald_id,
                "price_minor": _money(_get("price")),
                "currency": deal.currency,
                "price_usd_ref_minor": _money(_get("price_usd_ref")),
                "listing_type": deal.listing_type,
                "inspection_hours": int(deal.inspection_hours),
                "ship_within_hours": int(deal.ship_within_hours),
                "payment_method": _get("payment_method") or "null",
                "terms": cls._normalize_terms(_get("terms")),
                "state": _get("state"),
                "chain_head": deal.chain_head or cls.GENESIS_PREV,
                "chain_length": int(deal.chain_length or 0),
                "agreed_at": _ts(_get("agreed_at")),
                "proof_sealed_at": _ts(_get("proof_sealed_at")),
                "shipped_at": _ts(_get("shipped_at")),
                "delivered_at": _ts(_get("delivered_at")),
                "inspection_ends_at": _ts(_get("inspection_ends_at")),
                "completed_at": _ts(_get("completed_at")),
                "cancelled_at": _ts(_get("cancelled_at")),
                "disputed_at": _ts(_get("disputed_at")),
                "resolved_at": _ts(_get("resolved_at")),
                "ship_deadline_at": _ts(_get("ship_deadline_at")),
                "open_dispute_id": _get("open_dispute_id") or "null",
                "state_schema_version": 1,
            }
        except BazarEventSealError:
            raise
        except Exception as exc:
            raise BazarEventSealError(
                f"deal snapshot normalization failed: {type(exc).__name__}") from exc

    @classmethod
    async def _resolve_signer(cls, db: AsyncSession, realm_id: str):
        """Load the ACTIVE delegated signer covering this realm AND the
        live signer object derived from the env seed.

        Trust: the registry row (Genesis-signed delegation, G3-revocable).
        Capability: HARMOS_BAZAR_SIGNER_SEED. The derived public key MUST
        equal the registered row's public key — a mismatched seed refuses.
        Fail closed on: no signer, expired window, wrong class, G3
        revocation, missing/mismatched seed. The gateway refuses to write
        unsigned events once signing is enabled."""
        import os as _os
        from harmos.lib.bazar_event_seal import BazarEventSealError
        from harmos.lib.key_class import declared_key_class
        from harmos.lib.merkle import PQCSigner
        from harmos.lib.revocation import RevocationError
        from harmos.lib.revocation_store import STORE, RevocationStoreError
        from harmos.models.bazar import BazarSignerModel
        now = utc_now()
        rows = (await db.execute(
            select(BazarSignerModel)
            .where(BazarSignerModel.status == "ACTIVE")
            .order_by(BazarSignerModel.sequence.desc())
        )).scalars().all()
        expected_class = declared_key_class()
        seed_hex = _os.environ.get(cls.SIGNER_SEED_ENV, "").strip()
        if not seed_hex:
            raise BazarEventSealError(
                f"{cls.SIGNER_SEED_ENV} is not set — refusing to seal unsigned")
        signer = PQCSigner(seed_hex)
        for row in rows:
            if row.realm_scope != "*" and row.realm_scope != realm_id:
                continue
            if float(row.valid_from) > now or now > float(row.valid_until):
                continue
            if row.key_class != expected_class:
                continue
            if row.public_key_hex != signer.public_key_hex:
                continue  # seed belongs to a different registered key
            try:
                rev = STORE.get("bazar")
                if rev.is_revoked(row.public_key_hex):
                    continue
            except (RevocationStoreError, RevocationError):
                raise BazarEventSealError(
                    "bazar revocation list unavailable — refusing to seal")
            return row, signer
        raise BazarEventSealError(
            "no active delegated bazar signer matching the configured seed — "
            "refusing to seal")

    @classmethod
    async def seal(cls, db: AsyncSession, deal: BazarDealModel,
                   event_type: str,
                   payload: Optional[Dict[str, Any]] = None,
                   actor_herald_id: Optional[str] = None,
                   actor_kind: str = "herald",
                   post_state: Optional[Dict[str, Any]] = None) -> BazarDealEventModel:
        """Append one signed leaf. Returns the sealed event row (flushed).

        Stage 7c — single phase, fail closed end to end:
        1. Lock the deal row (FOR UPDATE) — concurrent sealers serialize.
        2. Read back (deal_id, seq): an existing row is returned as-is —
           NEVER re-signed (randomized ML-DSA would fork the evidence).
        3. Normalize the BEFORE snapshot from the live row; the AFTER
           snapshot from `post_state` (the caller's explicit mutation).
        4. Sign INSIDE the transaction; write the envelope onto the row.
           Sign failure raises — the caller's transaction rolls back, so
           no unsigned row survives.
        Legacy chains (pre-7c events) verify as unsigned hash-chains;
        new events carry the signed envelope. `post_state` carries the
        caller's post-mutation fields, e.g. {"state": "AGREED",
        "agreed_at": now, "ship_deadline_at": deadline}.
        """
        from harmos.lib.bazar_event_seal import (
            BAZAR_EVENT_VERSION, BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST,
            STATE_SCHEMA_VERSION, BazarEventSealError, event_payload_digest,
            normalize_timestamp, sign_event, state_snapshot_digest)

        # 1. Lock the deal row.
        locked = (await db.execute(
            select(BazarDealModel).where(BazarDealModel.deal_id == deal.deal_id)
            .with_for_update()
        )).scalars().first()
        if locked is not None:
            deal = locked

        seq = int(deal.chain_length or 0) + 1

        # 2. Idempotent read-back — never re-sign an existing sequence.
        existing = (await db.execute(
            select(BazarDealEventModel).where(
                BazarDealEventModel.deal_id == deal.deal_id,
                BazarDealEventModel.seq == seq)
        )).scalars().first()
        if existing is not None:
            return existing

        ts = utc_now()
        canonical = json.dumps(payload or {}, sort_keys=True,
                               separators=(",", ":"))
        prev = deal.chain_head or cls.GENESIS_PREV
        leaf = merkle_leaf(prev, event_type, canonical, ts)

        # 3. Snapshots: before from the live row, after from post_state.
        old_snapshot = cls._normalize_snapshot(deal)
        old_state_hash = state_snapshot_digest(old_snapshot)
        new_snapshot = cls._normalize_snapshot(deal, overrides=post_state)
        new_state_hash = state_snapshot_digest(new_snapshot)
        payload_digest = event_payload_digest(payload or {})
        actor_type = {"herald": "tenant", "engine": "system",
                      "synod": "court"}.get(actor_kind, "platform")

        signer_row, signer = await cls._resolve_signer(db, deal.realm_id)
        body = {
            "envelope_version": BAZAR_EVENT_VERSION,
            "algorithm_id": BAZAR_EVENT_ALGORITHM,
            "digest_algorithm": BAZAR_EVENT_DIGEST,
            "key_class": signer_row.key_class,
            "key_id": signer_row.key_id,
            "plane": "bazar",
            "object_type": "deal-event",
            "realm_id": deal.realm_id,
            "deal_id": deal.deal_id,
            "event_sequence": seq,
            "chain_length": seq,
            "event_type": event_type,
            "actor_type": actor_type,
            "actor_id": actor_herald_id or "platform",
            "actor_assertion_digest": "NONE",
            "occurred_at": normalize_timestamp(ts),
            "recorded_at": normalize_timestamp(ts),
            "payload_digest": payload_digest,
            "prev_leaf_hash": prev,
            "state_schema_version": STATE_SCHEMA_VERSION,
            "old_state_hash": old_state_hash,
            "new_state_hash": new_state_hash,
        }
        signed = sign_event(signer, body)

        event = BazarDealEventModel(
            deal_id=deal.deal_id,
            realm_id=deal.realm_id,
            seq=seq,
            event_type=event_type,
            actor_herald_id=actor_herald_id,
            actor_kind=actor_kind,
            payload=payload or {},
            prev_leaf_hash=prev,
            leaf_hash=leaf,
            created_at=ts,
            envelope_version=body["envelope_version"],
            algorithm_id=body["algorithm_id"],
            digest_algorithm=body["digest_algorithm"],
            key_class=body["key_class"],
            key_id=body["key_id"],
            actor_type=body["actor_type"],
            actor_assertion_digest=body["actor_assertion_digest"],
            occurred_at=body["occurred_at"],
            recorded_at=body["recorded_at"],
            payload_digest=body["payload_digest"],
            state_schema_version=body["state_schema_version"],
            old_state_hash=body["old_state_hash"],
            new_state_hash=body["new_state_hash"],
            signature_hex=signed.signature_hex,
        )
        db.add(event)
        deal.chain_head = leaf
        deal.chain_length = seq
        deal.updated_at = ts
        await db.flush()
        logger.debug("sealed %s signed leaf #%d (%s)", deal.deal_id, seq, event_type)
        await _emit_leaf(event_type, deal, payload, actor_herald_id, db)
        return event

    @classmethod
    async def verify_chain(cls, db: AsyncSession, deal_id: str
                           ) -> Dict[str, Any]:
        """Walk the whole chain: recompute every leaf AND verify every
        signed envelope against its registered, G3-checked signer.

        Stage 7c: legacy events (NULL envelope) verify as unsigned
        hash-chains — evidence_label NONE, never MLDSA87. Signed events
        verify signature + payload digest + state hashes + delegation +
        revocation. A same-sequence fork in the presented set refuses the
        whole chain. Freshness is NOT claimed: a valid prefix can be
        truncated; only a trusted checkpoint establishes freshness.
        """
        from harmos.lib.bazar_event_seal import (
            BazarEventSealError, event_payload_digest, verify_delegation,
            verify_event_signature)
        from harmos.lib.key_class import declared_key_class
        from harmos.lib.revocation import RevocationError
        from harmos.lib.revocation_store import STORE, RevocationStoreError
        from harmos.models.bazar import BazarSignerModel

        rows = (await db.execute(
            select(BazarDealEventModel)
            .where(BazarDealEventModel.deal_id == deal_id)
            .order_by(BazarDealEventModel.seq)
        )).scalars().all()

        prev = cls.GENESIS_PREV
        broken_at: Optional[int] = None
        signed_count = 0
        legacy_count = 0
        seen_seqs: Dict[int, str] = {}
        expected_class = declared_key_class()
        now = utc_now()

        # Load signers + revocation once for the whole walk.
        signers = {r.key_id: r for r in (await db.execute(
            select(BazarSignerModel))).scalars().all()}
        try:
            rev = STORE.get("bazar")
        except (RevocationStoreError, RevocationError):
            rev = None  # signed events will refuse; legacy still verifies

        # The Genesis root is pinned OUT OF BAND: it comes from the revocation
        # store's own verified bundle, never from the signer row. A row that
        # carries its own root is self-attestation and proves nothing.
        genesis_root = ""
        try:
            genesis_root = str(
                STORE.bundle_document().get("genesis_public_key_hex") or "")
        except (RevocationStoreError, RevocationError, AttributeError):
            genesis_root = ""

        for row in rows:
            # Fork detection: same sequence, different leaf.
            if row.seq in seen_seqs:
                if seen_seqs[row.seq] != row.leaf_hash:
                    broken_at = row.seq
                    break
            seen_seqs[row.seq] = row.leaf_hash

            canonical = json.dumps(row.payload or {}, sort_keys=True,
                                   separators=(",", ":"))
            expected = merkle_leaf(prev, row.event_type, canonical,
                                   row.created_at)
            if row.prev_leaf_hash != prev or row.leaf_hash != expected:
                broken_at = row.seq
                break

            if row.signature_hex is None:
                legacy_count += 1
            else:
                signed_count += 1
                signer_row = signers.get(row.key_id)
                if signer_row is None or signer_row.status != "ACTIVE":
                    broken_at = row.seq
                    break
                if signer_row.key_class != expected_class:
                    broken_at = row.seq
                    break
                if float(signer_row.valid_from) > now or now > float(signer_row.valid_until):
                    broken_at = row.seq
                    break
                if rev is None or rev.is_revoked(signer_row.public_key_hex):
                    broken_at = row.seq
                    break
                # The delegation cert must verify against the pinned Genesis
                # root. Without this the row is trusted merely because it is
                # in our database, which is not evidence.
                if not genesis_root:
                    broken_at = row.seq
                    break
                try:
                    delegation_body = json.loads(signer_row.delegation_body_json)
                except (TypeError, ValueError):
                    broken_at = row.seq
                    break
                if delegation_body.get("key_id") != signer_row.key_id:
                    broken_at = row.seq
                    break
                if delegation_body.get("public_key_hex") != signer_row.public_key_hex:
                    broken_at = row.seq
                    break
                if not verify_delegation(
                        {"body": delegation_body,
                         "signature": signer_row.delegation_signature_hex},
                        genesis_public_key_hex=genesis_root):
                    broken_at = row.seq
                    break
                body = {
                    "envelope_version": row.envelope_version,
                    "algorithm_id": row.algorithm_id,
                    "digest_algorithm": row.digest_algorithm,
                    "key_class": row.key_class,
                    "key_id": row.key_id,
                    "plane": "bazar",
                    "object_type": "deal-event",
                    "realm_id": row.realm_id,
                    "deal_id": row.deal_id,
                    "event_sequence": row.seq,
                    "chain_length": row.seq,
                    "event_type": row.event_type,
                    "actor_type": row.actor_type,
                    "actor_id": row.actor_herald_id or "platform",
                    "actor_assertion_digest": row.actor_assertion_digest,
                    "occurred_at": row.occurred_at,
                    "recorded_at": row.recorded_at,
                    "payload_digest": row.payload_digest,
                    "prev_leaf_hash": row.prev_leaf_hash,
                    "state_schema_version": row.state_schema_version,
                    "old_state_hash": row.old_state_hash,
                    "new_state_hash": row.new_state_hash,
                }
                if not verify_event_signature(
                        {"body": body, "signature": row.signature_hex},
                        signer_public_key_hex=signer_row.public_key_hex):
                    broken_at = row.seq
                    break
                if row.payload_digest != event_payload_digest(row.payload or {}):
                    broken_at = row.seq
                    break
            prev = row.leaf_hash

        deal = (await db.execute(
            select(BazarDealModel).where(BazarDealModel.deal_id == deal_id)
        )).scalar_one_or_none()
        head_matches = (deal is not None and broken_at is None
                        and (deal.chain_head or cls.GENESIS_PREV) == prev
                        and int(deal.chain_length) == len(rows))
        return {
            "deal_id": deal_id,
            "chain_length": len(rows),
            "verified": broken_at is None and head_matches,
            "broken_at_seq": broken_at,
            "head_matches_projection": head_matches,
            "computed_head": prev if rows else None,
            "signed_events": signed_count,
            "legacy_unsigned_events": legacy_count,
            "evidence_label": ("MLDSA87" if signed_count > 0 and legacy_count == 0
                               and broken_at is None and head_matches else "NONE"),
            "freshness": "unestablished",
            "verified_at": utc_now(),
        }


# ==============================================================================
# SECTION 3: LISTING SERVICE — what's for sale
# ==============================================================================

class FxProvider:
    """FX reference seam. Pilot default: static table refreshed at deploy;
    post-pilot wires Frankfurter. The snapshot is a REFERENCE for value
    caps and Tier-2 thresholds — never a price promise."""

    STATIC_USD_RATES: Dict[str, float] = {
        # Static pilot table — labelled "static-pilot" in every snapshot and
        # rendered as REFERENCE-only in the UI. Covers all 20 supported fiat;
        # crypto tickers stay absent on purpose (no static rate is honest
        # for a volatile token) and snapshot() returns USD=None for them.
        "USD": 1.0, "EUR": 0.92, "GBP": 0.79, "PKR": 278.0, "AED": 3.67,
        "INR": 83.2, "SAR": 3.75, "TRY": 34.1, "BDT": 119.5, "NGN": 1540.0,
        "BRL": 5.4, "JPY": 150.0, "KRW": 1380.0, "CAD": 1.36, "AUD": 1.52,
        "CHF": 0.88, "CNY": 7.2, "EGP": 48.5, "MYR": 4.5, "IDR": 16000.0,
    }

    def snapshot(self, price: float, currency: str) -> Dict[str, Any]:
        rate = self.STATIC_USD_RATES.get(currency.upper())
        usd = round(price / rate, 2) if rate else None
        return {"USD": usd, "currency": currency.upper(),
                "rates_at": utc_now(), "source": "static-pilot"}


class ListingService:
    """Listing lifecycle: draft → published → reserved → sold/removed.

    Edits after publish bump ``version`` and re-seal the manifest hash —
    a seller cannot quietly rewrite terms after a buyer engaged, because
    the deal snapshots the terms it was opened against and the manifest
    hash is evidence.
    """

    def __init__(self, fx: Optional[FxProvider] = None) -> None:
        self.fx = fx or FxProvider()

    # ── Create / edit ───────────────────────────────────────────────────

    async def create_listing(self, seller: BazarHeraldModel,
                             title: str, price: float, currency: str,
                             realm_id: str = GENESIS_REALM_ID,
                             description: Optional[str] = None,
                             category: Optional[str] = None,
                             listing_type: str = ListingType.PHYSICAL,
                             country: Optional[str] = None,
                             city: Optional[str] = None,
                             ships_worldwide: bool = True,
                             inspection_hours: Optional[int] = None,
                             accepted_methods: Optional[List[str]] = None,
                             db: Optional[AsyncSession] = None
                             ) -> BazarListingModel:
        """Create a draft listing. Validation is hard at the boundary —
        a malformed listing becomes a malformed deal later."""
        title = (title or "").strip()
        if not title or len(title) > MAX_TITLE_LEN:
            raise TermsViolationError("title required (max 200 chars)")
        if description and len(description.encode("utf-8")) > MAX_DESCRIPTION_BYTES:
            raise TermsViolationError("description too long (8KB max)")
        if price is None or float(price) <= 0:
            raise TermsViolationError("price must be positive")
        currency = (currency or "USD").strip().upper()
        if len(currency) < 3 or len(currency) > 8:
            raise TermsViolationError("invalid currency code")
        if listing_type not in (ListingType.PHYSICAL, ListingType.DIGITAL,
                                ListingType.SERVICE):
            raise TermsViolationError(
                "listing_type must be physical|digital|service")

        async with _OwnedSession(db) as (s, owned):
            realm = await s.get(BazarRealmModel, realm_id)
            if realm is None:
                raise ListingNotFoundError("realm not found")
            if inspection_hours is not None and (
                    inspection_hours < 1 or inspection_hours > 24 * 30):
                raise TermsViolationError(
                    "inspection window must be 1h – 30d")

            listing = BazarListingModel(
                realm_id=realm_id,
                seller_herald_id=seller.herald_id,
                title=title,
                description=(description or "").strip() or None,
                category=(category or "").strip()[:64] or None,
                listing_type=listing_type,
                price=float(price),
                currency=currency,
                fx_ref=self.fx.snapshot(float(price), currency),
                country=(country or seller.country_hint or "XX").upper()[:2],
                city=(city or "").strip()[:128] or None,
                ships_worldwide=bool(ships_worldwide),
                inspection_hours=inspection_hours,
                accepted_methods=accepted_methods,
                status=ListingStatus.DRAFT,
                version=1,
            )
            s.add(listing)
            await s.flush()
            listing.manifest_hash = listing.compute_manifest_hash([])
            await _seal_bazar(s, listing, "BAZAR_LISTING_CREATED",
                              title=title, price=listing.price,
                              currency=currency, status=listing.status)
            if owned:
                await s.flush()
            logger.info("listing drafted: %s by %s",
                        listing.listing_id, seller.herald_id)
            return listing

    async def update_listing(self, listing_id: str,
                             seller: BazarHeraldModel,
                             db: Optional[AsyncSession] = None,
                             **fields: Any) -> BazarListingModel:
        """Edit a listing. Any content change bumps version and re-seals
        the manifest. A RESERVED listing (deal room open) refuses content
        edits — the buyer engaged against specific terms."""
        async with _OwnedSession(db) as (s, owned):
            listing = await self._get_owned(s, listing_id, seller.herald_id)
            if listing.status == ListingStatus.RESERVED:
                raise ListingNotAvailableError(
                    "a deal room is open against this listing — content is "
                    "sealed until the deal closes")
            if listing.status in (ListingStatus.SOLD, ListingStatus.REMOVED):
                raise ListingNotAvailableError("listing is closed")

            content_changed = False
            for key, val in fields.items():
                if val is None:
                    continue
                if key == "title":
                    val = str(val).strip()[:MAX_TITLE_LEN]
                    if not val:
                        raise TermsViolationError("title cannot be empty")
                    content_changed = True
                elif key == "description":
                    val = str(val).strip()[:MAX_DESCRIPTION_BYTES] or None
                    content_changed = True
                elif key == "price":
                    val = float(val)
                    if val <= 0:
                        raise TermsViolationError("price must be positive")
                    content_changed = True
                elif key == "currency":
                    val = str(val).strip().upper()[:8]
                    content_changed = True
                elif key in ("category", "city"):
                    val = str(val).strip()[:128] or None
                    content_changed = True
                elif key in ("ships_worldwide",):
                    val = bool(val)
                    content_changed = True
                elif key == "inspection_hours":
                    val = int(val) if val else None
                    content_changed = True
                elif key == "accepted_methods":
                    val = list(val) if val else None
                    content_changed = True
                else:
                    continue  # unknown fields are ignored, never guessed
                setattr(listing, key, val)

            if content_changed:
                listing.version = int(listing.version or 1) + 1
                photo_hashes = await self._photo_hashes(s, listing.listing_id)
                listing.manifest_hash = listing.compute_manifest_hash(
                    photo_hashes)
                if listing.status == ListingStatus.ACTIVE:
                    listing.fx_ref = self.fx.snapshot(
                        listing.price, listing.currency)
            listing.updated_at = utc_now()
            await _seal_bazar(s, listing, "BAZAR_LISTING_UPDATED",
                              version=listing.version, price=listing.price)
            if owned:
                await s.flush()
            return listing

    async def attach_photo(self, listing_id: str,
                           seller: BazarHeraldModel,
                           r2_key: str, content_sha256: str,
                           byte_size: int, mime: str,
                           width: Optional[int] = None,
                           height: Optional[int] = None,
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        """Attach an uploaded photo. The R2 bytes landed via signed PUT
        (Drop 3); here we record the hash and re-seal the manifest."""
        async with _OwnedSession(db) as (s, owned):
            listing = await self._get_owned(s, listing_id, seller.herald_id)
            count = int((await s.execute(
                select(func.count(BazarListingPhotoModel.id)).where(
                    BazarListingPhotoModel.listing_id == listing_id)
            )).scalar_one())
            if count >= MAX_PHOTOS_PER_LISTING:
                raise TermsViolationError(
                    f"max {MAX_PHOTOS_PER_LISTING} photos per listing")
            photo = BazarListingPhotoModel(
                listing_id=listing.listing_id,
                realm_id=listing.realm_id,
                r2_key=r2_key[:256],
                content_sha256=content_sha256,
                byte_size=int(byte_size or 0),
                mime=(mime or "image/jpeg")[:64],
                width=width, height=height, position=count,
            )
            s.add(photo)
            await s.flush()
            await _seal_bazar(s, photo, "BAZAR_LISTING_PHOTO_ATTACHED",
                              content_sha256=photo.content_sha256,
                              position=photo.position,
                              byte_size=photo.byte_size)
            _arm(s, listing)
            listing.version = int(listing.version or 1) + 1
            listing.manifest_hash = listing.compute_manifest_hash(
                await self._photo_hashes(s, listing_id))
            listing.updated_at = utc_now()
            await _seal_bazar(s, listing, "BAZAR_LISTING_PHOTO_ATTACHED",
                              version=listing.version,
                              manifest_hash=listing.manifest_hash)
            if owned:
                await s.flush()
            return photo.to_dict()

    async def publish(self, listing_id: str, seller: BazarHeraldModel,
                      db: Optional[AsyncSession] = None
                      ) -> BazarListingModel:
        async with _OwnedSession(db) as (s, owned):
            listing = await self._get_owned(s, listing_id, seller.herald_id)
            if listing.status == ListingStatus.ACTIVE:
                return listing
            if listing.status != ListingStatus.DRAFT:
                raise ListingNotAvailableError(
                    f"cannot publish from state {listing.status}")
            listing.status = ListingStatus.ACTIVE
            listing.published_at = utc_now()
            listing.fx_ref = self.fx.snapshot(listing.price, listing.currency)
            listing.updated_at = utc_now()
            await _seal_bazar(s, listing, "BAZAR_LISTING_PUBLISHED",
                              status=listing.status, version=listing.version)
            if owned:
                await s.flush()
            logger.info("listing published: %s", listing_id)
            return listing

    async def remove(self, listing_id: str, seller: BazarHeraldModel,
                     reason: str = "seller_removed",
                     db: Optional[AsyncSession] = None) -> BazarListingModel:
        """Soft-remove. Evidence is preserved — the row stays, sealed."""
        async with _OwnedSession(db) as (s, owned):
            listing = await self._get_owned(s, listing_id, seller.herald_id)
            if listing.status == ListingStatus.RESERVED:
                raise ListingNotAvailableError(
                    "a live deal holds this listing — close the deal first")
            listing.status = ListingStatus.REMOVED
            listing.removed_at = utc_now()
            listing.removed_reason = reason[:256]
            listing.updated_at = utc_now()
            await _seal_bazar(s, listing, "BAZAR_LISTING_REMOVED",
                              status=listing.status,
                              removed_reason=listing.removed_reason or "")
            if owned:
                await s.flush()
            return listing

    # ── Reads ───────────────────────────────────────────────────────────

    async def get_listing(self, listing_id: str,
                          db: Optional[AsyncSession] = None
                          ) -> Optional[BazarListingModel]:
        async with _OwnedSession(db) as (s, _):
            return (await s.execute(
                select(BazarListingModel).where(
                    BazarListingModel.listing_id == listing_id)
            )).scalar_one_or_none()

    async def get_public_card(self, listing_id: str,
                              viewer: Optional[BazarHeraldModel] = None,
                              db: Optional[AsyncSession] = None
                              ) -> Dict[str, Any]:
        """The m04 listing card. View count increments for non-owners."""
        async with _OwnedSession(db) as (s, owned):
            listing = await self.get_listing(listing_id, db=s)
            if listing is None or listing.status in (
                    ListingStatus.DRAFT, ListingStatus.REMOVED):
                raise ListingNotFoundError("listing not found")
            if viewer is None or viewer.herald_id != listing.seller_herald_id:
                listing.view_count = int(listing.view_count or 0) + 1
                await _seal_bazar(s, listing, "BAZAR_LISTING_VIEWED",
                                  view_count=listing.view_count)
                if owned:
                    await s.flush()
            photos = await self._photos(s, listing_id)
            card = listing.to_dict(include_photos=photos)
            seller = await s.get(BazarHeraldModel, listing.seller_herald_id)
            if seller is not None:
                card["seller"] = seller.to_dict(masked=True)
                # Phase 22 — the seller's trust block rides the card:
                # derived at read time from the ledger fields + the open
                # flag count, so the card can never drift from the chain.
                card["seller"]["trust"] = await herald_trust(seller, db=s)
            else:
                card["seller"] = None
            return card

    async def search(self, realm_id: str = GENESIS_REALM_ID,
                     query: Optional[str] = None,
                     category: Optional[str] = None,
                     listing_type: Optional[str] = None,
                     country: Optional[str] = None,
                     min_price: Optional[float] = None,
                     max_price: Optional[float] = None,
                     currency: Optional[str] = None,
                     page: int = 1, per_page: int = 20,
                     db: Optional[AsyncSession] = None
                     ) -> Dict[str, Any]:
        """Pilot search: ILIKE over title/description (PG tsvector arrives
        with migration 0003 at cloud graduation; FTS5 on SQLite is the
        migration's job, this service stays dialect-neutral)."""
        per_page = max(1, min(int(per_page), 50))
        page = max(1, int(page))
        async with _OwnedSession(db) as (s, _):
            conds = [BazarListingModel.realm_id == realm_id,
                     BazarListingModel.status == ListingStatus.ACTIVE]
            if query:
                like = f"%{query.strip()[:100]}%"
                conds.append(or_(BazarListingModel.title.ilike(like),
                                 BazarListingModel.description.ilike(like)))
            if category:
                conds.append(BazarListingModel.category == category[:64])
            if listing_type:
                conds.append(BazarListingModel.listing_type == listing_type)
            if country:
                conds.append(BazarListingModel.country == country.upper()[:2])
            if currency:
                conds.append(BazarListingModel.currency == currency.upper()[:8])
            if min_price is not None:
                conds.append(BazarListingModel.price >= float(min_price))
            if max_price is not None:
                conds.append(BazarListingModel.price <= float(max_price))

            total = int((await s.execute(
                select(func.count(BazarListingModel.listing_id))
                .where(*conds))).scalar_one())
            rows = (await s.execute(
                select(BazarListingModel).where(*conds)
                .order_by(desc(BazarListingModel.published_at))
                .offset((page - 1) * per_page).limit(per_page)
            )).scalars().all()

            items = []
            # Phase 22 — seller trust, batched: ONE herald query + ONE
            # flag-count query + ONE photo query for the whole page. The
            # previous loop ran a photo query per listing (N+1); this is the
            # fix. Cards gain seller_verdict / seller_deal_count /
            # seller_trust; the square renders the badge and the tags.
            seller_ids = [r.seller_herald_id for r in rows]
            herald_rows = []
            if seller_ids:
                herald_rows = (await s.execute(
                    select(BazarHeraldModel).where(
                        BazarHeraldModel.herald_id.in_(seller_ids))
                )).scalars().all()
            heralds_by_id = {h.herald_id: h for h in herald_rows}
            trust_by_id = await herald_trust_map(herald_rows, db=s)

            # One photo query for every listing on the page, grouped by id.
            listing_ids = [r.listing_id for r in rows]
            photo_rows = []
            if listing_ids:
                photo_rows = (await s.execute(
                    select(BazarListingPhotoModel)
                    .where(BazarListingPhotoModel.listing_id.in_(listing_ids))
                    .order_by(BazarListingPhotoModel.listing_id,
                              BazarListingPhotoModel.position)
                )).scalars().all()
            photos_by_listing: dict[str, list] = {}
            for photo in photo_rows:
                photos_by_listing.setdefault(photo.listing_id, []).append(photo.to_dict())

            for row in rows:
                photos = photos_by_listing.get(row.listing_id, [])
                card = row.to_dict(include_photos=photos[:1])
                card["photo_count"] = len(photos)
                seller = heralds_by_id.get(row.seller_herald_id)
                if seller is not None:
                    card["seller_verdict"] = seller.verdict
                    card["seller_deal_count"] = seller.sealed_deals
                    card["seller_trust"] = trust_by_id.get(seller.herald_id)
                items.append(card)
            return {"items": items, "total": total, "page": page,
                    "per_page": per_page,
                    "has_more": page * per_page < total}

    async def seller_listings(self, seller_herald_id: str,
                              include_closed: bool = False,
                              db: Optional[AsyncSession] = None
                              ) -> List[Dict[str, Any]]:
        async with _OwnedSession(db) as (s, _):
            conds = [BazarListingModel.seller_herald_id == seller_herald_id]
            if not include_closed:
                conds.append(BazarListingModel.status.in_(
                    [ListingStatus.DRAFT, ListingStatus.ACTIVE,
                     ListingStatus.RESERVED]))
            rows = (await s.execute(
                select(BazarListingModel).where(*conds)
                .order_by(desc(BazarListingModel.created_at))
            )).scalars().all()
            out = []
            row_photo_ids = [row.listing_id for row in rows]
            row_photo_rows = []
            if row_photo_ids:
                row_photo_rows = (await s.execute(
                    select(BazarListingPhotoModel)
                    .where(BazarListingPhotoModel.listing_id.in_(row_photo_ids))
                    .order_by(BazarListingPhotoModel.listing_id,
                              BazarListingPhotoModel.position)
                )).scalars().all()
            row_photos_by_id: dict[str, list] = {}
            for photo in row_photo_rows:
                row_photos_by_id.setdefault(photo.listing_id, []).append(photo.to_dict())
            for row in rows:
                photos = row_photos_by_id.get(row.listing_id, [])
                out.append(row.to_dict(include_photos=photos[:1]))
            return out

    # ── Internals ───────────────────────────────────────────────────────

    async def _get_owned(self, s: AsyncSession, listing_id: str,
                         seller_herald_id: str) -> BazarListingModel:
        listing = (await s.execute(
            select(BazarListingModel).where(
                BazarListingModel.listing_id == listing_id)
        )).scalar_one_or_none()
        if listing is None:
            raise ListingNotFoundError("listing not found")
        if listing.seller_herald_id != seller_herald_id:
            raise NotPartyError("only the seller can modify this listing")
        return listing

    async def _photos(self, s: AsyncSession,
                      listing_id: str) -> List[Dict[str, Any]]:
        rows = (await s.execute(
            select(BazarListingPhotoModel)
            .where(BazarListingPhotoModel.listing_id == listing_id)
            .order_by(BazarListingPhotoModel.position)
        )).scalars().all()
        return [r.to_dict() for r in rows]

    async def _photo_hashes(self, s: AsyncSession,
                            listing_id: str) -> List[str]:
        rows = (await s.execute(
            select(BazarListingPhotoModel.content_sha256)
            .where(BazarListingPhotoModel.listing_id == listing_id)
        )).scalars().all()
        return [str(r) for r in rows]


# ==============================================================================
# SECTION 4: SESSION HELPERS (shared shape with bazar_auth)
# ==============================================================================

class _OwnedSession:
    """Yields the injected session (caller commits) or opens and commits
    its own. Identical contract to bazar_auth._OwnedSession."""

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
# SECTION 5: DEAL SERVICE — the sealed state machine
# ==============================================================================

# The transition table. Every public method asserts against this map; an
# event the table doesn't bless is an InvalidTransitionError, full stop.
DEAL_TRANSITIONS: Dict[str, Dict[str, str]] = {
    # method           from_state        → to_state
    "agree":           {DealState.DRAFT: DealState.AGREED},
    "terms_updated":   {DealState.DRAFT: DealState.DRAFT},
    "seal_proof":      {DealState.AGREED: DealState.PROOF_SEALED},
    "add_tracking":    {DealState.PROOF_SEALED: DealState.SHIPPED},
    "mark_delivered":  {DealState.SHIPPED: DealState.DELIVERED},
    "deliver_digital": {DealState.PROOF_SEALED: DealState.DELIVERED},
    "confirm_receipt": {DealState.DELIVERED: DealState.COMPLETED},
    "auto_complete":   {DealState.DELIVERED: DealState.COMPLETED},
    "cancel":          {DealState.DRAFT: DealState.CANCELLED,
                        DealState.AGREED: DealState.CANCELLED},
    "open_dispute":    {DealState.AGREED: DealState.DISPUTED,
                        DealState.PROOF_SEALED: DealState.DISPUTED,
                        DealState.SHIPPED: DealState.DISPUTED,
                        DealState.DELIVERED: DealState.DISPUTED},
    "resolve":         {DealState.DISPUTED: DealState.RESOLVED},
}


class DealService:
    """Deal lifecycle. Every mutating method follows the same discipline:
    load → assert party → assert transition → seal leaf → move projection →
    notify observers. The order is law: the leaf lands BEFORE the
    projection moves, inside the same transaction."""

    # ── Opening ─────────────────────────────────────────────────────────

    async def open_deal(self, listing_id: str, buyer: BazarHeraldModel,
                        notes: Optional[str] = None,
                        db: Optional[AsyncSession] = None
                        ) -> BazarDealModel:
        """Open a deal room against an ACTIVE listing."""
        async with _OwnedSession(db) as (s, owned):
            listing = (await s.execute(
                select(BazarListingModel).where(
                    BazarListingModel.listing_id == listing_id)
                .with_for_update()
            )).scalar_one_or_none()
            if listing is None or listing.status == ListingStatus.REMOVED:
                raise ListingNotFoundError("listing not found")
            if listing.seller_herald_id == buyer.herald_id:
                raise SelfTradeError("you cannot buy your own listing")
            if listing.status != ListingStatus.ACTIVE:
                raise ListingNotAvailableError(
                    "listing is not available (already reserved or sold)")

            realm = await s.get(BazarRealmModel, listing.realm_id)
            if realm is None:
                raise ListingNotFoundError("realm not found")
            quota = await self._check_seal_quota(s, realm, buyer)

            deal_no = await self._next_deal_no(s, listing.realm_id)
            deal = BazarDealModel(
                deal_no=deal_no,
                realm_id=listing.realm_id,
                listing_id=listing.listing_id,
                seller_herald_id=listing.seller_herald_id,
                buyer_herald_id=buyer.herald_id,
                price=listing.price,
                currency=listing.currency,
                price_usd_ref=(listing.fx_ref or {}).get("USD"),
                listing_type=listing.listing_type,
                inspection_hours=(listing.inspection_hours
                                  or realm.inspection_hours),
                ship_within_hours=realm.ship_within_hours,
                terms={"notes": (notes or "")[:500]} if notes else None,
                state=DealState.DRAFT,
            )
            s.add(deal)
            await s.flush()

            _arm(s, deal)
            await ChainWriter.seal(
                s, deal, "opened",
                payload={"listing_manifest": listing.manifest_hash,
                         "listing_version": listing.version,
                         "price": listing.price, "currency": listing.currency,
                         "over_free_quota": "true" if quota["over_free_quota"] else "false"},
                actor_herald_id=buyer.herald_id,
                post_state={"state": DealState.DRAFT})
            await _seal_bazar(s, deal, "BAZAR_DEAL_OPENED",
                              state=deal.state, deal_no=deal.deal_no,
                              listing_id=listing.listing_id,
                              seller_herald_id=deal.seller_herald_id,
                              buyer_herald_id=deal.buyer_herald_id,
                              price=deal.price, currency=deal.currency)

            _arm(s, listing)
            listing.status = ListingStatus.RESERVED
            listing.deal_link_count = int(listing.deal_link_count or 0) + 1
            listing.updated_at = utc_now()
            await _seal_bazar(s, listing, "BAZAR_LISTING_DEAL_OPENED",
                              deal_link_count=listing.deal_link_count,
                              deal_id=deal.deal_id)
            await self._consume_seal_quota(s, realm, buyer)
            if owned:
                await s.flush()
            logger.info("deal opened: %s (#%d) on listing %s",
                        deal.deal_id, deal_no, listing_id)
            return deal

    # ── Agreement ───────────────────────────────────────────────────────

    async def agree_terms(self, deal_id: str, seller: BazarHeraldModel,
                          db: Optional[AsyncSession] = None
                          ) -> BazarDealModel:
        """Seller accepts the room. agreed_at anchors every downstream deadline."""
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_party(s, deal_id, seller.herald_id)
            self._assert_transition("agree", deal)
            if seller.herald_id != deal.seller_herald_id:
                raise NotPartyError("only the seller can agree terms")

            now = utc_now()
            _arm(s, deal)
            await ChainWriter.seal(
                s, deal, "agreed",
                payload={"terms": deal.terms or {},
                         "inspection_hours": deal.inspection_hours,
                         "ship_within_hours": deal.ship_within_hours},
                actor_herald_id=seller.herald_id,
                post_state={"state": DealState.AGREED, "agreed_at": now,
                            "ship_deadline_at": now + deal.ship_within_hours * 3600})
            deal.state = DealState.AGREED
            deal.agreed_at = now
            deal.ship_deadline_at = now + deal.ship_within_hours * 3600
            await _seal_bazar(s, deal, "BAZAR_DEAL_AGREED",
                              state=deal.state, agreed_at=deal.agreed_at,
                              actor_herald_id=seller.herald_id)
            if owned:
                await s.flush()
            return deal

    async def update_terms(self, deal_id: str, actor: BazarHeraldModel,
                           terms: Dict[str, Any],
                           db: Optional[AsyncSession] = None
                           ) -> BazarDealModel:
        """Negotiation inside DRAFT. Terms edits re-seal."""
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_party(s, deal_id, actor.herald_id)
            self._assert_transition("terms_updated", deal)
            old = dict(deal.terms or {})
            allowed = {"courier_preference", "notes", "digital_license",
                       "meetup_hint", "packaging"}
            new_terms = {k: str(v)[:500] for k, v in terms.items()
                         if k in allowed and v is not None}
            merged = {**old, **new_terms}
            _arm(s, deal)
            await ChainWriter.seal(
                s, deal, "terms_updated",
                payload={"before": old, "after": merged},
                actor_herald_id=actor.herald_id,
                post_state={"terms": merged})
            deal.terms = merged
            await _seal_bazar(s, deal, "BAZAR_DEAL_TERMS_UPDATED",
                              actor_herald_id=actor.herald_id)
            if owned:
                await s.flush()
            return deal

    # ── Payment proof (Option A — proofs sealed, money never touched) ───

    async def seal_payment_proof(self, deal_id: str,
                                 buyer: BazarHeraldModel,
                                 method: str, r2_key: str,
                                 content_sha256: str,
                                 amount: Optional[float] = None,
                                 currency: Optional[str] = None,
                                 masked_meta: Optional[Dict[str, Any]] = None,
                                 db: Optional[AsyncSession] = None
                                 ) -> Dict[str, Any]:
        """Buyer seals proof of payment."""
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_party(s, deal_id, buyer.herald_id)
            self._assert_transition("seal_proof", deal)
            if buyer.herald_id != deal.buyer_herald_id:
                raise NotPartyError("only the buyer seals payment proof")
            if amount is not None and float(amount) <= 0:
                raise TermsViolationError("proof amount must be positive")

            proof = BazarPaymentProofModel(
                deal_id=deal.deal_id,
                realm_id=deal.realm_id,
                uploader_herald_id=buyer.herald_id,
                method=str(method)[:16],
                amount=float(amount) if amount is not None else None,
                currency=(currency or deal.currency)[:8],
                r2_key=r2_key[:256],
                content_sha256=content_sha256,
                masked_meta=self._mask_meta(masked_meta or {}),
            )
            s.add(proof)
            await s.flush()

            _proof_ts = utc_now()
            _arm(s, deal)
            leaf = await ChainWriter.seal(
                s, deal, "proof_sealed",
                payload={"proof_id": proof.proof_id,
                         "content_sha256": content_sha256,
                         "method": proof.method,
                         "amount": proof.amount,
                         "currency": proof.currency},
                actor_herald_id=buyer.herald_id,
                post_state={"state": DealState.PROOF_SEALED,
                            "proof_sealed_at": _proof_ts})
            proof.leaf_hash = leaf.leaf_hash
            deal.state = DealState.PROOF_SEALED
            deal.proof_sealed_at = _proof_ts
            await _seal_bazar(s, proof, "BAZAR_PAYMENT_PROOF_SEALED",
                              proof_id=proof.proof_id, leaf_hash=proof.leaf_hash)
            await _seal_bazar(s, deal, "BAZAR_DEAL_PROOF_SEALED",
                              state=deal.state, proof_sealed_at=_proof_ts,
                              actor_herald_id=buyer.herald_id)
            if owned:
                await s.flush()
            return {"deal": deal.to_dict(), "proof": proof.to_dict()}

    async def acknowledge_proof(self, deal_id: str,
                                seller: BazarHeraldModel,
                                db: Optional[AsyncSession] = None
                                ) -> Dict[str, Any]:
        """Seller confirms the payment landed. Acknowledgement is a sealed
        event — a seller who acknowledges and then claims non-payment has
        already lost the dispute on the leaves."""
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_party(s, deal_id, seller.herald_id)
            if seller.herald_id != deal.seller_herald_id:
                raise NotPartyError("only the seller acknowledges proof")
            proof = (await s.execute(
                select(BazarPaymentProofModel)
                .where(BazarPaymentProofModel.deal_id == deal_id)
                .order_by(desc(BazarPaymentProofModel.created_at)).limit(1)
            )).scalar_one_or_none()
            if proof is None:
                raise DealNotFoundError("no payment proof sealed yet")
            proof.verified_at = utc_now()
            await ChainWriter.seal(
                s, deal, "proof_acknowledged",
                payload={"proof_id": proof.proof_id},
                actor_herald_id=seller.herald_id,
                post_state={})
            if owned:
                await s.flush()
            return {"ok": True, "verified_at": proof.verified_at}
        await _seal_bazar(s, proof, "BAZAR_PAYMENT_PROOF_ACKNOWLEDGED",
                          proof_id=proof.proof_id)

    # ── Physical fulfilment ─────────────────────────────────────────────

    async def add_tracking(self, deal_id: str, seller: BazarHeraldModel,
                           courier: str, tracking_no: str,
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        """Seller ships. Tracking anchors the inspection window."""
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_party(s, deal_id, seller.herald_id)
            self._assert_transition("add_tracking", deal)
            if seller.herald_id != deal.seller_herald_id:
                raise NotPartyError("only the seller adds tracking")
            if deal.listing_type != ListingType.PHYSICAL:
                raise InvalidTransitionError(
                    "non-physical listings deliver via payload, not tracking")
            courier = (courier or "").strip().lower()[:64]
            tracking_no = (tracking_no or "").strip()[:128]
            if not courier or not tracking_no:
                raise TermsViolationError("courier and tracking number required")

            shipment = BazarShipmentModel(
                deal_id=deal.deal_id, realm_id=deal.realm_id,
                courier=courier, tracking_no=tracking_no,
                status="label_created",
                checkpoints=[{"at": utc_now(), "where": "origin",
                              "status": "label_created", "source": "seller"}],
            )
            s.add(shipment)
            await s.flush()
            await _seal_bazar(s, shipment, "BAZAR_SHIPMENT_CREATED",
                              courier=shipment.courier,
                              tracking_no=shipment.tracking_no,
                              deal_id=shipment.deal_id)
            on_time = (deal.ship_deadline_at is None
                       or utc_now() <= deal.ship_deadline_at)
            _ship_ts = utc_now()
            _arm(s, deal)
            await ChainWriter.seal(
                s, deal, "tracking_added",
                payload={"shipment_id": shipment.shipment_id,
                         "courier": courier, "tracking_no": tracking_no,
                         "within_deadline": "true" if on_time else "false"},
                actor_herald_id=seller.herald_id,
                post_state={"state": DealState.SHIPPED, "shipped_at": _ship_ts})
            deal.state = DealState.SHIPPED
            deal.shipped_at = _ship_ts
            await _seal_bazar(s, deal, "BAZAR_DEAL_SHIPPED",
                              state=deal.state, shipped_at=_ship_ts,
                              courier=courier, tracking_no=tracking_no,
                              actor_herald_id=seller.herald_id)
            if owned:
                await s.flush()
            return {"deal": deal.to_dict(), "shipment": shipment.to_dict()}

    async def mark_delivered(self, deal_id: str,
                             source: str = "carrier",
                             actor: Optional[BazarHeraldModel] = None,
                             db: Optional[AsyncSession] = None
                             ) -> BazarDealModel:
        """Delivery lands."""
        if source not in ("carrier", "seller_claim", "buyer_confirm"):
            raise TermsViolationError(
                "source must be carrier|seller_claim|buyer_confirm")
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_by_id(s, deal_id)
            self._assert_transition("mark_delivered", deal)
            if source == "seller_claim":
                if actor is None or actor.herald_id != deal.seller_herald_id:
                    raise NotPartyError("only the seller can claim delivery")
            if source == "buyer_confirm":
                if actor is None or actor.herald_id != deal.buyer_herald_id:
                    raise NotPartyError(
                        "only the buyer can confirm delivery")

            now = utc_now()
            shipment = (await s.execute(
                select(BazarShipmentModel)
                .where(BazarShipmentModel.deal_id == deal_id)
                .order_by(desc(BazarShipmentModel.created_at)).limit(1)
            )).scalar_one_or_none()
            if shipment is not None:
                _arm(s, shipment)
                shipment.add_checkpoint("destination", "delivered",
                                        source=source)
                shipment.delivered_at = now
                shipment.delivered_source = source
                await _seal_bazar(s, shipment, "BAZAR_SHIPMENT_DELIVERED",
                                  delivered_source=source,
                                  delivered_at=now)

            _arm(s, deal)
            await ChainWriter.seal(
                s, deal, "delivered",
                payload={"source": source,
                         "shipment_id": (shipment.shipment_id
                                         if shipment else None)},
                actor_herald_id=(actor.herald_id if actor else None),
                actor_kind=("herald" if source == "seller_claim"
                            else "engine"),
                post_state={"state": DealState.DELIVERED, "delivered_at": now,
                            "inspection_ends_at": now + deal.inspection_hours * 3600})
            deal.state = DealState.DELIVERED
            deal.delivered_at = now
            deal.inspection_ends_at = now + deal.inspection_hours * 3600
            await _seal_bazar(s, deal, "BAZAR_DEAL_DELIVERED",
                              state=deal.state, delivered_at=now, source=source)
            if owned:
                await s.flush()
            return deal

    # ── Digital fulfilment (the m10 violet panel) ───────────────────────

    async def deliver_digital(self, deal_id: str, seller: BazarHeraldModel,
                              payload_sha256: str,
                              payload_kind: str = "file",
                              payload_r2_key: Optional[str] = None,
                              payload_label: Optional[str] = None,
                              payload_bytes: Optional[int] = None,
                              db: Optional[AsyncSession] = None
                              ) -> Dict[str, Any]:
        """Seller delivers the sealed payload."""
        if payload_kind not in ("file", "link"):
            raise TermsViolationError("payload_kind must be file|link")
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_party(s, deal_id, seller.herald_id)
            self._assert_transition("deliver_digital", deal)
            if seller.herald_id != deal.seller_herald_id:
                raise NotPartyError("only the seller delivers the payload")
            if deal.listing_type not in (ListingType.DIGITAL,
                                         ListingType.SERVICE):
                raise InvalidTransitionError(
                    "physical listings deliver via tracking")

            delivery = BazarDigitalDeliveryModel(
                deal_id=deal.deal_id, realm_id=deal.realm_id,
                payload_kind=payload_kind,
                payload_r2_key=(payload_r2_key or "")[:256] or None,
                payload_sha256=payload_sha256,
                payload_label=(payload_label or "")[:200] or None,
                payload_bytes=payload_bytes,
                delivered_at=utc_now(),
            )
            s.add(delivery)
            await s.flush()
            await _seal_bazar(s, delivery, "BAZAR_DIGITAL_DELIVERY_CREATED",
                              payload_kind=delivery.payload_kind,
                              payload_sha256=delivery.payload_sha256,
                              deal_id=delivery.deal_id)

            now = utc_now()
            _arm(s, deal)
            leaf = await ChainWriter.seal(
                s, deal, "delivered",
                payload={"source": "sealed_digital",
                         "delivery_id": delivery.delivery_id,
                         "payload_sha256": payload_sha256,
                         "payload_kind": payload_kind},
                actor_herald_id=seller.herald_id,
                post_state={"state": DealState.DELIVERED, "delivered_at": now,
                            "inspection_ends_at": now + deal.inspection_hours * 3600})
            delivery.delivered_leaf_hash = leaf.leaf_hash
            deal.state = DealState.DELIVERED
            deal.delivered_at = now
            deal.inspection_ends_at = now + deal.inspection_hours * 3600
            await _seal_bazar(s, deal, "BAZAR_DEAL_DELIVERED",
                              state=deal.state, delivered_at=now,
                              source="sealed_digital",
                              delivery_id=delivery.delivery_id)
            if owned:
                await s.flush()
            return {"deal": deal.to_dict(), "delivery": delivery.to_dict()}

    async def record_payload_access(self, deal_id: str,
                                    buyer: BazarHeraldModel,
                                    db: Optional[AsyncSession] = None
                                    ) -> None:
        """First access timestamp — court-relevant: 'dead link' disputes
        read very differently when the payload was accessed 14 times."""
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_party(s, deal_id, buyer.herald_id)
            delivery = (await s.execute(
                select(BazarDigitalDeliveryModel)
                .where(BazarDigitalDeliveryModel.deal_id == deal_id)
            )).scalar_one_or_none()
            if delivery is not None and delivery.first_accessed_at is None:
                delivery.first_accessed_at = utc_now()
                await ChainWriter.seal(
                    s, deal, "payload_accessed",
                    payload={"delivery_id": delivery.delivery_id},
                    actor_herald_id=buyer.herald_id,
                    post_state={})
                if owned:
                    await s.flush()

    # ── Completion ──────────────────────────────────────────────────────

    async def confirm_receipt(self, deal_id: str, buyer: BazarHeraldModel,
                              db: Optional[AsyncSession] = None
                              ) -> BazarDealModel:
        """The buyer's tap: 'I have it / I have access — complete deal.'
        This is the happy path's last mile."""
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_party(s, deal_id, buyer.herald_id)
            self._assert_transition("confirm_receipt", deal)
            if buyer.herald_id != deal.buyer_herald_id:
                raise NotPartyError("only the buyer confirms receipt")
            await self._complete(s, deal, trigger="buyer_confirmed",
                                 actor_herald_id=buyer.herald_id,
                                 actor_kind="herald")
            if owned:
                await s.flush()
            return deal

    async def _complete(self, s: AsyncSession, deal: BazarDealModel,
                        trigger: str,
                        actor_herald_id: Optional[str],
                        actor_kind: str) -> None:
        """The completion ritual."""
        now = utc_now()
        deal = (await s.execute(
            select(BazarDealModel).where(BazarDealModel.deal_id == deal.deal_id)
            .with_for_update()
        )).scalars().first() or deal
        if deal.state == DealState.COMPLETED:
            return
        _arm(s, deal)
        await ChainWriter.seal(
            s, deal, "completed" if actor_kind == "herald" else "auto_completed",
            payload={"trigger": trigger,
                     "inspection_ends_at": deal.inspection_ends_at},
            actor_herald_id=actor_herald_id, actor_kind=actor_kind,
            post_state={"state": DealState.COMPLETED, "completed_at": now})
        deal.state = DealState.COMPLETED
        deal.completed_at = now
        await _seal_bazar(s, deal, "BAZAR_DEAL_COMPLETED",
                          state=deal.state, completed_at=now,
                          trigger=trigger, actor_kind=actor_kind)

        if deal.listing_type in (ListingType.DIGITAL, ListingType.SERVICE):
            delivery = (await s.execute(
                select(BazarDigitalDeliveryModel)
                .where(BazarDigitalDeliveryModel.deal_id == deal.deal_id)
            )).scalar_one_or_none()
            if delivery is not None:
                _arm(s, delivery)
                if actor_kind == "engine":
                    delivery.auto_completed = True
                if actor_kind == "herald":
                    delivery.confirmed_at = now
                await _seal_bazar(s, delivery, "BAZAR_DIGITAL_DELIVERY_COMPLETED",
                                  actor_kind=actor_kind,
                                  auto_completed=bool(delivery.auto_completed),
                                  confirmed_at=delivery.confirmed_at or 0.0)

        listing = (await s.execute(
            select(BazarListingModel).where(
                BazarListingModel.listing_id == deal.listing_id)
            .with_for_update()
        )).scalar_one_or_none()
        if listing is not None:
            _arm(s, listing)
            listing.status = ListingStatus.SOLD
            listing.updated_at = now
            await _seal_bazar(s, listing, "BAZAR_LISTING_SOLD",
                              status=listing.status, deal_id=deal.deal_id)

        realm = await s.get(BazarRealmModel, deal.realm_id)
        if realm is not None:
            _arm(s, realm)
            realm.sealed_deal_count = int(realm.sealed_deal_count or 0) + 1
            await _seal_bazar(s, realm, "BAZAR_REALM_DEAL_SEALED",
                              sealed_deal_count=realm.sealed_deal_count)

        for herald_id in (deal.seller_herald_id, deal.buyer_herald_id):
            herald = await s.get(BazarHeraldModel, herald_id)
            if herald is not None:
                _arm(s, herald)
                herald.apply_verdict_delta(DEAL_COMPLETED_DELTA)
                herald.sealed_deals = int(herald.sealed_deals or 0) + 1
                await _seal_bazar(s, herald, "BAZAR_HERALD_DEAL_COMPLETED",
                                  verdict=herald.verdict,
                                  sealed_deals=herald.sealed_deals,
                                  deal_id=deal.deal_id,
                                  role=("seller" if herald_id == deal.seller_herald_id else "buyer"))

        await s.flush()
        await _emit("completed", deal, {"trigger": trigger}, db=s)
        logger.info("deal completed: %s (%s)", deal.deal_id, trigger)

    # ── Cancellation ────────────────────────────────────────────────────

    async def cancel_deal(self, deal_id: str, actor: BazarHeraldModel,
                          reason: str = "withdrew",
                          db: Optional[AsyncSession] = None
                          ) -> BazarDealModel:
        """Either party may walk away BEFORE proof is sealed."""
        async with _OwnedSession(db) as (s, owned):
            deal = (await s.execute(
                select(BazarDealModel).where(BazarDealModel.deal_id == deal_id)
                .with_for_update()
            )).scalars().first()
            if deal is None:
                raise DealNotFoundError(f"deal '{deal_id}' not found")
            if actor.herald_id not in (deal.buyer_herald_id, deal.seller_herald_id):
                raise NotPartyError("you are not a party to this deal")
            self._assert_transition("cancel", deal)
            _cancel_ts = utc_now()
            _arm(s, deal)
            await ChainWriter.seal(
                s, deal, "cancelled",
                payload={"reason": str(reason)[:256],
                         "by": ("buyer" if actor.herald_id
                                == deal.buyer_herald_id else "seller")},
                actor_herald_id=actor.herald_id,
                post_state={"state": DealState.CANCELLED, "cancelled_at": _cancel_ts})
            deal.state = DealState.CANCELLED
            deal.cancelled_at = _cancel_ts
            await _seal_bazar(s, deal, "BAZAR_DEAL_CANCELLED",
                              state=deal.state, cancelled_at=_cancel_ts,
                              actor_herald_id=actor.herald_id,
                              reason=str(reason)[:256])

            listing = (await s.execute(
                select(BazarListingModel).where(
                    BazarListingModel.listing_id == deal.listing_id)
            )).scalar_one_or_none()
            if listing is not None and listing.status == ListingStatus.RESERVED:
                _arm(s, listing)
                listing.status = ListingStatus.ACTIVE
                listing.updated_at = utc_now()
                await _seal_bazar(s, listing, "BAZAR_LISTING_REACTIVATED",
                                  status=listing.status,
                                  reason="deal_cancelled",
                                  deal_id=deal.deal_id)

            if owned:
                await s.flush()
            await _emit("cancelled", deal, {"reason": reason}, db=s)
            return deal

    # ── In-deal chat (sealed on write) ──────────────────────────────────

    async def post_message(self, deal_id: str, sender: BazarHeraldModel,
                           body: str, db: Optional[AsyncSession] = None
                           ) -> Dict[str, Any]:
        """Every message is sealed as evidence on write. Moderation can
        append notes, never edit or delete — the court reads what was
        actually said."""
        body = (body or "").strip()
        if not body or len(body.encode("utf-8")) > MAX_MESSAGE_BYTES:
            raise TermsViolationError("message must be 1–4000 bytes")
        async with _OwnedSession(db) as (s, owned):
            deal = await self._load_party(s, deal_id, sender.herald_id)
            if deal.is_terminal:
                raise InvalidTransitionError("this deal room is closed")
            msg = BazarDealMessageModel(
                deal_id=deal.deal_id,
                realm_id=deal.realm_id,
                sender_herald_id=sender.herald_id,
                body=body,
                body_sha256=sha512_hex(body.encode("utf-8")),
            )
            s.add(msg)
            await s.flush()
            leaf = await ChainWriter.seal(
                s, deal, "message",
                payload={"message_id": msg.message_id,
                         "body_sha256": msg.body_sha256},
                actor_herald_id=sender.herald_id,
                post_state={})
            msg.leaf_hash = leaf.leaf_hash
            if owned:
                await s.flush()
            return msg.to_dict()

    async def get_messages(self, deal_id: str, viewer: BazarHeraldModel,
                           limit: int = 100,
                           db: Optional[AsyncSession] = None
                           ) -> List[Dict[str, Any]]:
        async with _OwnedSession(db) as (s, _):
            await self._load_party(s, deal_id, viewer.herald_id)
            rows = (await s.execute(
                select(BazarDealMessageModel)
                .where(BazarDealMessageModel.deal_id == deal_id)
                .order_by(desc(BazarDealMessageModel.created_at))
                .limit(max(1, min(int(limit), 200)))
            )).scalars().all()
            return [r.to_dict() for r in reversed(rows)]

    # ── Engine sweeps (called by the scheduler — Drop 3 wires the cron) ──

    async def sweep_auto_complete(self, realm_id: Optional[str] = None,
                                  db: Optional[AsyncSession] = None
                                  ) -> Dict[str, Any]:
        """Inspection silence = consent. Every DELIVERED deal whose window
        has elapsed completes automatically — the engine speaks with
        actor_kind='engine' so the leaves show no human touched it."""
        async with _OwnedSession(db) as (s, owned):
            now = utc_now()
            conds = [BazarDealModel.state == DealState.DELIVERED,
                     BazarDealModel.inspection_ends_at.isnot(None),
                     BazarDealModel.inspection_ends_at <= now]
            if realm_id:
                conds.append(BazarDealModel.realm_id == realm_id)
            deals = (await s.execute(
                select(BazarDealModel).where(*conds)
            )).scalars().all()
            completed = 0
            for deal in deals:
                if deal.listing_type in (ListingType.DIGITAL,
                                         ListingType.SERVICE):
                    realm = await s.get(BazarRealmModel, deal.realm_id)
                    if realm is not None and not realm.digital_auto_complete:
                        continue
                await self._complete(s, deal, trigger="inspection_elapsed",
                                     actor_herald_id=None,
                                     actor_kind="engine")
                completed += 1
            if owned:
                await s.flush()
            if completed:
                logger.info("auto-completed %d deal(s)", completed)
            return {"ok": True, "auto_completed": completed, "swept_at": now}

    async def sweep_deadline_report(self, realm_id: Optional[str] = None,
                                    db: Optional[AsyncSession] = None
                                    ) -> Dict[str, Any]:
        """Read-only breach report — the Tier-1 court's input. Deals past
        ship_deadline + grace without tracking are buyer-tilted."""
        async with _OwnedSession(db) as (s, _):
            cutoff = utc_now() - SHIP_GRACE_HOURS * 3600
            conds = [BazarDealModel.state == DealState.PROOF_SEALED,
                     BazarDealModel.ship_deadline_at.isnot(None),
                     BazarDealModel.ship_deadline_at < cutoff]
            if realm_id:
                conds.append(BazarDealModel.realm_id == realm_id)
            rows = (await s.execute(
                select(BazarDealModel).where(*conds)
            )).scalars().all()
            return {"ok": True,
                    "breached": [r.deal_id for r in rows],
                    "count": len(rows)}

    # ── Reads for the deal room (m08/m09/m10) ───────────────────────────

    async def get_deal_room(self, deal_id: str, viewer: BazarHeraldModel,
                            db: Optional[AsyncSession] = None
                            ) -> Dict[str, Any]:
        """Everything m08 renders in one call: deal, parties (masked),
        latest proof/shipment/delivery, timeline from the chain."""
        async with _OwnedSession(db) as (s, _):
            deal = await self._load_party(s, deal_id, viewer.herald_id)
            seller = await s.get(BazarHeraldModel, deal.seller_herald_id)
            buyer = await s.get(BazarHeraldModel, deal.buyer_herald_id)
            listing = (await s.execute(
                select(BazarListingModel).where(
                    BazarListingModel.listing_id == deal.listing_id)
            )).scalar_one_or_none()
            proof = (await s.execute(
                select(BazarPaymentProofModel)
                .where(BazarPaymentProofModel.deal_id == deal_id)
                .order_by(desc(BazarPaymentProofModel.created_at)).limit(1)
            )).scalar_one_or_none()
            shipment = (await s.execute(
                select(BazarShipmentModel)
                .where(BazarShipmentModel.deal_id == deal_id)
                .order_by(desc(BazarShipmentModel.created_at)).limit(1)
            )).scalar_one_or_none()
            delivery = (await s.execute(
                select(BazarDigitalDeliveryModel)
                .where(BazarDigitalDeliveryModel.deal_id == deal_id)
            )).scalar_one_or_none()
            events = (await s.execute(
                select(BazarDealEventModel)
                .where(BazarDealEventModel.deal_id == deal_id)
                .order_by(BazarDealEventModel.seq)
            )).scalars().all()

            return {
                "deal": deal.to_dict(),
                "you_are": ("buyer" if viewer.herald_id == deal.buyer_herald_id
                            else "seller"),
                "seller": seller.to_dict(masked=True) if seller else None,
                "buyer": buyer.to_dict(masked=True) if buyer else None,
                "listing": (listing.to_dict() if listing else None),
                "proof": proof.to_dict() if proof else None,
                "shipment": shipment.to_dict() if shipment else None,
                "digital_delivery": delivery.to_dict() if delivery else None,
                "timeline": [e.to_dict() for e in events],
                "inspection_remaining_s": deal.inspection_remaining_s(),
                "public_link": deal.public_link,
            }

    async def my_deals(self, herald: BazarHeraldModel,
                       state: Optional[str] = None,
                       db: Optional[AsyncSession] = None
                       ) -> List[Dict[str, Any]]:
        """The m06 deal list — buying and selling in one feed."""
        async with _OwnedSession(db) as (s, _):
            conds = [or_(BazarDealModel.buyer_herald_id == herald.herald_id,
                         BazarDealModel.seller_herald_id == herald.herald_id)]
            if state:
                conds.append(BazarDealModel.state == state)
            rows = (await s.execute(
                select(BazarDealModel).where(*conds)
                .order_by(desc(BazarDealModel.updated_at)).limit(100)
            )).scalars().all()
            out = []
            for deal in rows:
                listing = (await s.execute(
                    select(BazarListingModel).where(
                        BazarListingModel.listing_id == deal.listing_id)
                )).scalar_one_or_none()
                out.append({
                    "deal_id": deal.deal_id,
                    "deal_no": deal.deal_no,
                    "state": deal.state,
                    "price": deal.price,
                    "currency": deal.currency,
                    "listing_title": listing.title if listing else None,
                    "role": ("buyer" if deal.buyer_herald_id
                             == herald.herald_id else "seller"),
                    "updated_at": deal.updated_at,
                    "inspection_remaining_s": deal.inspection_remaining_s(),
                })
            return out

    async def verify_deal_chain(self, deal_id: str,
                                viewer: BazarHeraldModel,
                                db: Optional[AsyncSession] = None
                                ) -> Dict[str, Any]:
        async with _OwnedSession(db) as (s, _):
            await self._load_party(s, deal_id, viewer.herald_id)
            return await ChainWriter.verify_chain(s, deal_id)

    # ── Internals ───────────────────────────────────────────────────────

    async def _load_by_id(self, s: AsyncSession,
                          deal_id: str) -> BazarDealModel:
        deal = (await s.execute(
            select(BazarDealModel).where(BazarDealModel.deal_id == deal_id)
        )).scalar_one_or_none()
        if deal is None:
            raise DealNotFoundError("deal not found")
        return deal

    async def _load_party(self, s: AsyncSession, deal_id: str,
                          herald_id: str) -> BazarDealModel:
        deal = await self._load_by_id(s, deal_id)
        if herald_id not in (deal.buyer_herald_id, deal.seller_herald_id):
            raise NotPartyError("you are not a party to this deal")
        return deal

    @staticmethod
    def _assert_transition(method: str, deal: BazarDealModel) -> None:
        allowed = DEAL_TRANSITIONS.get(method, {})
        if deal.state not in allowed:
            raise InvalidTransitionError(
                f"cannot {method} from state '{deal.state}'",
                current_state=deal.state, allowed_from=sorted(allowed))

    async def _next_deal_no(self, s: AsyncSession, realm_id: str) -> int:
        """Human sequence per realm (#4471). Gaps are acceptable; dupes
        are not — the unique index (realm_id, deal_no) is the backstop."""
        q = select(func.max(BazarDealModel.deal_no)).where(
            BazarDealModel.realm_id == realm_id)
        current = (await s.execute(q)).scalar_one_or_none()
        return int(current or 0) + 1

    async def _check_seal_quota(self, s: AsyncSession,
                                realm: BazarRealmModel,
                                herald: BazarHeraldModel) -> Dict[str, Any]:
        """Free-tier accounting (Phase-0 lock: 5 free seals/month, fees
        armed but DISABLED in pilot). Over quota in pilot = allowed, but
        the leaf records it so the flip can be priced from real data."""
        month_key = self._month_key()
        used = int(herald.seals_used_this_month or 0)
        if herald.seals_month_key != month_key:
            used = 0  # rollover happens at consume time
        over = used >= int(realm.free_seals_per_month or 5)
        if over and realm.fees_enabled:
            raise SealQuotaError(
                "free seals exhausted for this month",
                fee_usd=realm.fee_seal_usd,
                free_allowance=realm.free_seals_per_month)
        return {"over_free_quota": over, "used": used,
                "allowance": realm.free_seals_per_month}

    async def _consume_seal_quota(self, s: AsyncSession,
                                  realm: BazarRealmModel,
                                  herald: BazarHeraldModel) -> None:
        month_key = self._month_key()
        db_herald = await s.get(BazarHeraldModel, herald.herald_id)
        if db_herald is None:
            return
        if db_herald.seals_month_key != month_key:
            db_herald.seals_month_key = month_key
            db_herald.seals_used_this_month = 0
            await _seal_bazar(s, db_herald, "BAZAR_HERALD_SEAL_QUOTA_CONSUMED",
                              seals_used_this_month=db_herald.seals_used_this_month,
                              seals_month_key=db_herald.seals_month_key or "")
        db_herald.seals_used_this_month = int(
            db_herald.seals_used_this_month or 0) + 1
        await _seal_bazar(s, db_herald, "BAZAR_HERALD_SEAL_QUOTA_CONSUMED",
                          seals_used_this_month=db_herald.seals_used_this_month,
                          seals_month_key=db_herald.seals_month_key or "")

    @staticmethod
    def _month_key() -> str:
        import time as _time
        return _time.strftime("%Y-%m", _time.gmtime())

    @staticmethod
    def _mask_meta(meta: Dict[str, Any]) -> Dict[str, Any]:
        """PII masking at the boundary (Phase-0 lock). Only whitelisted
        hint fields survive; anything resembling an account number is
        refused wholesale — we'd rather lose metadata than leak PII."""
        allowed = {"sender_hint", "ref_last4", "tx_network", "rail_ref_hint"}
        out: Dict[str, Any] = {}
        for key, val in meta.items():
            if key not in allowed or val is None:
                continue
            text = str(val)
            digits = sum(c.isdigit() for c in text)
            if digits > 4 and key != "ref_last4":
                continue  # looks like an account number — drop it
            out[key] = text[:64]
        return out


# ==============================================================================
# SECTION 6: SINGLETONS
# ==============================================================================

listing_service = ListingService()
deal_service = DealService()


__all__ = [
    # Exceptions
    "BazarDealError", "ListingNotFoundError", "ListingNotAvailableError",
    "DealNotFoundError", "NotPartyError", "InvalidTransitionError",
    "SealQuotaError", "SelfTradeError", "ChainIntegrityError",
    "TermsViolationError",
    # Machinery
    "ChainWriter", "FxProvider", "ListingService", "DealService",
    "register_deal_observer", "register_chain_listener", "DEAL_TRANSITIONS",
    # Constants
    "DEAL_COMPLETED_DELTA", "SHIP_GRACE_HOURS", "GENESIS_REALM_ID",
    # Singletons
    "listing_service", "deal_service",
]
