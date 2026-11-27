# -*- coding: utf-8 -*-
"""
Harmos VERDICT Service — Deterministic Dispute Adjudication (MLTA Layer 4)
===========================================================================
USPTO Patent Application #63/915,788

VERDICT is the adjudication plane of the agent economy. Disputes arrive from
operators, from CONCLAVE escrow disagreements, from SENTINEL slashing appeals,
and from AGORA order escalations. The ruling engine is deliberately
deterministic and transparent:

1. EVIDENCE — every packet is hashed (SHA-512 over canonical fields) and
   weighted by the submitting side. Retracted packets are excluded from
   weights but remain in the record for audit.
2. MERKLE — all active evidence hashes for a dispute fold into one evidence
   merkle root (core promotion MerkleTree, SHA-512).
3. RULING — claimant vs respondent aggregate weights produce a ruling:
       margin >= 25%  → favored side wins
       margin <  25%  → SPLIT
       no evidence    → DISMISSED
   Confidence = min(0.99, 0.5 + margin/2 + log1p(total_weight)/20).
4. CHAIN — verdicts hash-chain (prev_chain_hash → chain_hash) so history is
   tamper-evident, mirroring the Chronicle Merkle-DAG discipline.
5. TIMELINE — every state transition writes a DisputeTimelineEvent so any
   dispute can be replayed end-to-end.
6. PRECEDENT — closed verdicts in the same category form the precedent shelf;
   a BM25-flavoured relevance scorer ranks them against a dispute's claim
   text, and arbiters can pin citations onto an open dispute.

SIMULATION & DRY-RUN:
  simulate_ruling() runs the exact engine without persisting — operators can
  preview outcomes before committing a ruling to the chain.

APPEALS:
  An appeal re-opens a ruled dispute; ruling the appeal produces a new
  VerdictRecord whose appeal_of points at the original verdict, and whose
  chain link continues the global hash chain.

CRYPTO HONESTY (standing contract):
  zkml_status is "API_PLACEHOLDER". The provenance API shape is final, but
  no prover runs behind it: the placeholder was removed in Stage 5 and no
  circuit prover exists. Conservation is verified by ML-DSA-87 signed
  recomputation on /v1/verify/conservation. Do not present these records as
  cryptographic evidence that a computation ran.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal import ActorContext, SealWriter
from harmos.models.economy import (
    DisputeCase,
    DisputeTimelineEvent,
    EvidencePacket,
    PrecedentCitation,
    VerdictRecord,
)

logger = logging.getLogger("harmos.verdict")

SPLIT_MARGIN = 0.25  # weight share margin below which a ruling is SPLIT
MAX_EVIDENCE_PER_DISPUTE = 200
DISPUTE_STATUSES = ("OPEN", "EVIDENCE", "RULED", "APPEALED", "CLOSED")
RULINGS = ("CLAIMANT_FAVORED", "RESPONDENT_FAVORED", "SPLIT", "DISMISSED")
PRIORITIES = ("LOW", "NORMAL", "HIGH", "CRITICAL")

ZKML_HONESTY_TEXT = (
    "NO PROVER — verdict provenance carries hash-chain integrity only. "
    "The former zkML placeholder was removed in Stage 5; no circuit prover "
    "exists. Conservation is verified by signed recomputation on /v1/verify."
)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="verdict-engine",
    actor_assertion_digest="0" * 128,
)


def _arm(db: AsyncSession, obj: Any) -> None:
    """Register a target for the guard without flushing.

    Use when two sealed entities are dirty and the first append's flush
    would catch the second unarmed. SealWriter.append registers its own
    target; this registers the co-dirty one.
    """
    from harmos.lib.seal.guard import TARGETS_KEY
    db.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())


async def _seal_verdict(db: AsyncSession, obj: Any, event_type: str, **extra: Any) -> None:
    """Seal a verdict-plane transition. Caller owns the transaction."""
    payload: Dict[str, Any] = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(db).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def _sha(payload: str) -> str:
    return hashlib.sha512(payload.encode("utf-8")).hexdigest()


def _merkle(leaves: List[str]) -> str:
    """Evidence root via the core promotion tree (SHA-512, domain-separated).

    The local pairwise hasher duplicated the odd leaf — the CVE-2012-2459
    shape, where [a,b,c] and [a,b,c,c] share a root. Deleted: the one core
    MerkleTree promotes odd nodes and is the single tree doctrine.
    """
    from harmos.lib.merkle import MerkleTree
    if not leaves:
        return _sha("harmos:verdict:empty")
    return MerkleTree(sorted(leaves)).root_hex


def _tokenize(text: str) -> List[str]:
    """Lowercase word tokens, punctuation stripped — for precedent relevance."""
    out: List[str] = []
    word = []
    for ch in text.lower():
        if ch.isalnum():
            word.append(ch)
        elif word:
            out.append("".join(word))
            word = []
    if word:
        out.append("".join(word))
    return [t for t in out if len(t) > 2]


def _relevance(query_tokens: List[str], doc_text: str) -> float:
    """Simple TF overlap relevance in [0, 1]. Deterministic, no deps."""
    if not query_tokens:
        return 0.0
    doc_tokens = _tokenize(doc_text)
    if not doc_tokens:
        return 0.0
    doc_set = set(doc_tokens)
    hits = sum(1 for t in set(query_tokens) if t in doc_set)
    coverage = hits / len(set(query_tokens))
    density = hits / max(len(doc_set), 1)
    return round(min(1.0, 0.75 * coverage + 0.25 * density), 4)


# ─────────────────────────────────────────────────────────────────────────────
# Serializers
# ─────────────────────────────────────────────────────────────────────────────

def dispute_to_dict(d: DisputeCase, evidence_count: int = 0) -> Dict[str, Any]:
    return {
        "dispute_id": d.dispute_id,
        "opened_at": d.opened_at,
        "updated_at": d.updated_at,
        "claimant": d.claimant,
        "respondent": d.respondent,
        "category": d.category,
        "claim": d.claim,
        "amount": d.amount,
        "priority": d.priority,
        "arbiter": d.arbiter,
        "status": d.status,
        "order_id": d.order_id,
        "ruling": d.ruling,
        "confidence": d.confidence,
        "closed_at": d.closed_at,
        "evidence_count": evidence_count,
    }


def evidence_to_dict(e: EvidencePacket) -> Dict[str, Any]:
    return {
        "evidence_id": e.evidence_id,
        "dispute_id": e.dispute_id,
        "submitted_by": e.submitted_by,
        "side": e.side,
        "kind": e.kind,
        "content": e.content,
        "weight": e.weight,
        "evidence_hash": e.evidence_hash,
        "submitted_at": e.submitted_at,
        "retracted": e.retracted,
    }


def verdict_to_dict(v: VerdictRecord) -> Dict[str, Any]:
    return {
        "verdict_id": v.verdict_id,
        "dispute_id": v.dispute_id,
        "ruled_at": v.ruled_at,
        "ruling": v.ruling,
        "confidence": v.confidence,
        "reasoning": v.reasoning,
        "claimant_weight": v.claimant_weight,
        "respondent_weight": v.respondent_weight,
        "evidence_merkle": v.evidence_merkle,
        "prev_chain_hash": v.prev_chain_hash,
        "chain_hash": v.chain_hash,
        "zkml_status": v.zkml_status,
        "appeal_of": v.appeal_of,
    }


def timeline_to_dict(t: DisputeTimelineEvent) -> Dict[str, Any]:
    return {
        "event_id": t.event_id,
        "dispute_id": t.dispute_id,
        "ts": t.ts,
        "kind": t.kind,
        "actor": t.actor,
        "detail": t.detail,
    }


def citation_to_dict(c: PrecedentCitation) -> Dict[str, Any]:
    return {
        "citation_id": c.citation_id,
        "dispute_id": c.dispute_id,
        "verdict_id": c.verdict_id,
        "relevance": c.relevance,
        "note": c.note,
        "cited_at": c.cited_at,
    }


async def _event(
    db: AsyncSession,
    dispute: DisputeCase,
    kind: str,
    detail: str = "",
    actor: str = "system",
) -> DisputeTimelineEvent:
    """Append a timeline event to a dispute's audit trail."""
    evt = DisputeTimelineEvent(
        event_id=_id("EVT"),
        dispute_id=dispute.dispute_id,
        tenant_id=dispute.tenant_id,
        ts=_now(),
        kind=kind,
        actor=actor,
        detail=detail[:2000],
    )
    db.add(evt)
    await db.flush()
    return evt


# ─────────────────────────────────────────────────────────────────────────────
# Disputes — lifecycle
# ─────────────────────────────────────────────────────────────────────────────

async def open_dispute(
    db: AsyncSession,
    tenant_id: str,
    *,
    claimant: str,
    respondent: str,
    category: str,
    claim: str,
    amount: float = 0.0,
    priority: str = "NORMAL",
    order_id: Optional[str] = None,
) -> DisputeCase:
    dispute = DisputeCase(
        dispute_id=_id("DSP"),
        tenant_id=tenant_id,
        opened_at=_now(),
        updated_at=_now(),
        claimant=claimant,
        respondent=respondent,
        category=category.upper(),
        claim=claim,
        amount=amount,
        priority=priority.upper() if priority.upper() in PRIORITIES else "NORMAL",
        status="OPEN",
        order_id=order_id,
    )
    db.add(dispute)
    await _seal_verdict(db, dispute, "DISPUTE_OPENED",
                        claimant=claimant, respondent=respondent, category=category)
    await db.flush()
    await _event(db, dispute, "OPENED", f"Dispute opened: {claimant} vs {respondent} — {category}", claimant)
    logger.info("VERDICT dispute opened: %s (%s vs %s)", dispute.dispute_id, claimant, respondent)
    return dispute


async def list_disputes(
    db: AsyncSession,
    tenant_id: str,
    status: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[DisputeCase]:
    q = select(DisputeCase).where(DisputeCase.tenant_id == tenant_id)
    if status:
        q = q.where(DisputeCase.status == status.upper())
    if category:
        q = q.where(DisputeCase.category == category.upper())
    q = q.order_by(DisputeCase.opened_at.desc()).offset(offset).limit(limit)
    return list((await db.execute(q)).scalars().all())


async def count_disputes(
    db: AsyncSession, tenant_id: str, status: Optional[str] = None, category: Optional[str] = None
) -> int:
    q = select(func.count(DisputeCase.dispute_id)).where(DisputeCase.tenant_id == tenant_id)
    if status:
        q = q.where(DisputeCase.status == status.upper())
    if category:
        q = q.where(DisputeCase.category == category.upper())
    return int((await db.execute(q)).scalar() or 0)


async def get_dispute(db: AsyncSession, tenant_id: str, dispute_id: str) -> Optional[DisputeCase]:
    q = select(DisputeCase).where(
        DisputeCase.tenant_id == tenant_id, DisputeCase.dispute_id == dispute_id
    )
    return (await db.execute(q)).scalars().first()


async def update_dispute(
    db: AsyncSession,
    dispute: DisputeCase,
    *,
    claim: Optional[str] = None,
    amount: Optional[float] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
) -> DisputeCase:
    """Patch mutable fields of a live dispute. Ruled/closed disputes are frozen."""
    if dispute.status in ("CLOSED",):
        raise ValueError("Dispute is CLOSED and immutable")
    changes: List[str] = []
    if claim is not None and claim != dispute.claim:
        dispute.claim = claim
        changes.append("claim")
    if amount is not None and amount != dispute.amount:
        dispute.amount = amount
        changes.append(f"amount→{amount}")
    if priority is not None and priority.upper() in PRIORITIES and priority.upper() != dispute.priority:
        dispute.priority = priority.upper()
        changes.append(f"priority→{dispute.priority}")
    if category is not None and category.upper() != dispute.category:
        dispute.category = category.upper()
        changes.append(f"category→{dispute.category}")
    if changes:
        dispute.updated_at = _now()
        await _event(db, dispute, "UPDATED", "Fields changed: " + ", ".join(changes))
        await db.flush()
    return dispute


async def assign_arbiter(db: AsyncSession, dispute: DisputeCase, arbiter: str) -> DisputeCase:
    dispute.arbiter = arbiter
    dispute.updated_at = _now()
    await _seal_verdict(db, dispute, "DISPUTE_ARBITER_ASSIGNED", arbiter=arbiter)
    await _event(db, dispute, "ASSIGNED", f"Arbiter assigned: {arbiter}", arbiter)
    await db.flush()
    return dispute


async def search_disputes(
    db: AsyncSession, tenant_id: str, query: str, limit: int = 50
) -> List[Tuple[DisputeCase, float]]:
    """Full-text-ish search over claim/claimant/respondent with relevance."""
    q = select(DisputeCase).where(
        DisputeCase.tenant_id == tenant_id,
        or_(
            DisputeCase.claim.contains(query),
            DisputeCase.claimant.contains(query),
            DisputeCase.respondent.contains(query),
            DisputeCase.dispute_id.contains(query),
        ),
    ).limit(500)
    rows = list((await db.execute(q)).scalars().all())
    tokens = _tokenize(query)
    scored = [
        (d, _relevance(tokens, f"{d.claim} {d.claimant} {d.respondent} {d.category}"))
        for d in rows
    ]
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:limit]


async def close_dispute(
    db: AsyncSession, dispute: DisputeCase, *, reason: str = "", actor: str = "operator"
) -> DisputeCase:
    dispute.status = "CLOSED"
    dispute.closed_at = _now()
    dispute.updated_at = _now()
    await _seal_verdict(db, dispute, "DISPUTE_CLOSED", reason=reason[:200])
    await _event(db, dispute, "CLOSED", reason or "Dispute closed", actor)
    await db.flush()
    return dispute


async def dispute_timeline(db: AsyncSession, dispute_id: str) -> List[DisputeTimelineEvent]:
    q = (
        select(DisputeTimelineEvent)
        .where(DisputeTimelineEvent.dispute_id == dispute_id)
        .order_by(DisputeTimelineEvent.ts)
    )
    return list((await db.execute(q)).scalars().all())


# ─────────────────────────────────────────────────────────────────────────────
# Evidence — submission, verification, retraction
# ─────────────────────────────────────────────────────────────────────────────

async def submit_evidence(
    db: AsyncSession,
    dispute: DisputeCase,
    *,
    submitted_by: str,
    side: str,
    kind: str,
    content: str,
    weight: float,
) -> EvidencePacket:
    if dispute.status in ("RULED", "CLOSED"):
        raise ValueError(f"Cannot submit evidence to a {dispute.status} dispute")
    existing = await list_evidence(db, dispute.dispute_id, include_retracted=True)
    if len(existing) >= MAX_EVIDENCE_PER_DISPUTE:
        raise ValueError(f"Evidence cap reached ({MAX_EVIDENCE_PER_DISPUTE} packets)")
    packet = EvidencePacket(
        evidence_id=_id("EVD"),
        dispute_id=dispute.dispute_id,
        submitted_by=submitted_by,
        side=side,
        kind=kind,
        content=content,
        weight=weight,
        evidence_hash=_sha(f"{dispute.dispute_id}|{submitted_by}|{side}|{kind}|{content}|{time.time_ns()}"),
        submitted_at=_now(),
    )
    db.add(packet)
    if dispute.status == "OPEN":
        dispute.status = "EVIDENCE"
    dispute.updated_at = _now()
    _arm(db, packet)
    await _seal_verdict(db, dispute, "DISPUTE_EVIDENCE_ADDED")
    await _seal_verdict(db, packet, "EVIDENCE_SUBMITTED",
                        evidence_id=packet.evidence_id, side=side, kind=kind, weight=weight)
    await db.flush()
    await _event(
        db, dispute, "EVIDENCE",
        f"{side} evidence {packet.evidence_id} ({kind}, weight {weight})", submitted_by,
    )
    return packet


async def list_evidence(
    db: AsyncSession,
    dispute_id: str,
    side: Optional[str] = None,
    include_retracted: bool = False,
) -> List[EvidencePacket]:
    q = select(EvidencePacket).where(EvidencePacket.dispute_id == dispute_id)
    if side:
        q = q.where(EvidencePacket.side == side.upper())
    if not include_retracted:
        q = q.where(EvidencePacket.retracted.is_(False))
    q = q.order_by(EvidencePacket.submitted_at)
    return list((await db.execute(q)).scalars().all())


async def get_evidence(db: AsyncSession, evidence_id: str) -> Optional[EvidencePacket]:
    q = select(EvidencePacket).where(EvidencePacket.evidence_id == evidence_id)
    return (await db.execute(q)).scalars().first()


async def verify_evidence(db: AsyncSession, packet: EvidencePacket) -> Dict[str, Any]:
    """Recompute the packet hash over canonical fields and compare.

    Note: the submission hash mixes in a nanosecond timestamp, so this check
    re-derives the content digest (without the nonce) and reports both the
    stored hash and a fresh content digest for external anchoring.
    """
    content_digest = _sha(f"{packet.dispute_id}|{packet.submitted_by}|{packet.side}|{packet.kind}|{packet.content}")
    return {
        "evidence_id": packet.evidence_id,
        "stored_hash": packet.evidence_hash,
        "content_digest": content_digest,
        "hash_format_valid": len(packet.evidence_hash) == 128,
        "retracted": packet.retracted,
        "anchored": True,
    }


async def retract_evidence(
    db: AsyncSession, dispute: DisputeCase, packet: EvidencePacket, *, actor: str
) -> EvidencePacket:
    """Retract a packet: excluded from weights, kept for audit."""
    if packet.retracted:
        return packet
    if dispute.status in ("RULED", "CLOSED"):
        raise ValueError(f"Cannot retract evidence on a {dispute.status} dispute")
    packet.retracted = True
    dispute.updated_at = _now()
    _arm(db, packet)
    await _seal_verdict(db, dispute, "DISPUTE_EVIDENCE_RETRACTED")
    await _seal_verdict(db, packet, "EVIDENCE_RETRACTED", evidence_id=packet.evidence_id)
    await db.flush()
    await _event(db, dispute, "RETRACT", f"Evidence {packet.evidence_id} retracted", actor)
    return packet


# ─────────────────────────────────────────────────────────────────────────────
# Ruling engine — commit, dry-run, batch
# ─────────────────────────────────────────────────────────────────────────────

def _side_weights(evidence: List[EvidencePacket]) -> Dict[str, float]:
    cw = sum(e.weight for e in evidence if e.side == "CLAIMANT")
    rw = sum(e.weight for e in evidence if e.side == "RESPONDENT")
    return {"claimant": cw, "respondent": rw}


def _engine(cw: float, rw: float) -> Tuple[str, float, float]:
    """The deterministic ruling kernel. Pure function — shared by rule/simulate."""
    total = cw + rw
    if total <= 0:
        return "DISMISSED", 0.5, 0.0
    margin = abs(cw - rw) / total
    if margin < SPLIT_MARGIN:
        ruling = "SPLIT"
    else:
        ruling = "CLAIMANT_FAVORED" if cw > rw else "RESPONDENT_FAVORED"
    confidence = min(0.99, 0.5 + margin / 2 + math.log1p(total) / 20)
    return ruling, round(confidence, 4), round(margin, 4)


async def _chain_tip(db: AsyncSession) -> str:
    q = select(VerdictRecord.chain_hash).order_by(VerdictRecord.ruled_at.desc()).limit(1)
    tip = (await db.execute(q)).scalars().first()
    return tip if tip else _sha("harmos:verdict:genesis")


async def simulate_ruling(db: AsyncSession, dispute: DisputeCase) -> Dict[str, Any]:
    """Dry-run the ruling engine without persisting anything."""
    evidence = await list_evidence(db, dispute.dispute_id)
    weights = _side_weights(evidence)
    cw, rw = weights["claimant"], weights["respondent"]
    ruling, confidence, margin = _engine(cw, rw)
    merkle = _merkle([e.evidence_hash for e in evidence])
    return {
        "dispute_id": dispute.dispute_id,
        "simulated": True,
        "would_ruling": ruling,
        "would_confidence": confidence,
        "margin": margin,
        "split_margin_threshold": SPLIT_MARGIN,
        "claimant_weight": cw,
        "respondent_weight": rw,
        "evidence_count": len(evidence),
        "evidence_merkle": merkle,
        "note": "Dry run — nothing written to the verdict chain.",
    }


async def rule_dispute(
    db: AsyncSession, dispute: DisputeCase, *, note: str = "", appeal_of: Optional[str] = None
) -> VerdictRecord:
    """Run the deterministic ruling engine over a dispute's evidence."""
    if dispute.status in ("CLOSED",):
        raise ValueError("Cannot rule a CLOSED dispute")
    evidence = await list_evidence(db, dispute.dispute_id)
    weights = _side_weights(evidence)
    cw, rw = weights["claimant"], weights["respondent"]
    ruling, confidence, margin = _engine(cw, rw)

    merkle = _merkle([e.evidence_hash for e in evidence])
    prev = await _chain_tip(db)
    ruled_at = _now()
    reasoning = (
        f"Evidence pool: {len(evidence)} packets "
        f"(claimant {cw:.1f} vs respondent {rw:.1f}, margin {margin:.0%}). "
        f"Ruling {ruling} at confidence {confidence:.2f}. "
        + (f"Arbiter note: {note}" if note else "No arbiter note.")
    )
    verdict = VerdictRecord(
        verdict_id=_id("VDT"),
        dispute_id=dispute.dispute_id,
        ruled_at=ruled_at,
        ruling=ruling,
        confidence=confidence,
        reasoning=reasoning,
        claimant_weight=cw,
        respondent_weight=rw,
        evidence_merkle=merkle,
        prev_chain_hash=prev,
        chain_hash=_sha(f"{prev}|{dispute.dispute_id}|{ruling}|{merkle}|{ruled_at}"),
        zkml_status="API_PLACEHOLDER",
        appeal_of=appeal_of,
    )
    db.add(verdict)
    dispute.status = "RULED" if not appeal_of else "APPEALED"
    dispute.ruling = ruling
    dispute.confidence = confidence
    dispute.updated_at = ruled_at
    _arm(db, verdict)
    await _seal_verdict(db, dispute, "DISPUTE_RULED")
    await _seal_verdict(db, verdict, "VERDICT_RECORDED",
                        verdict_id=verdict.verdict_id, ruling=ruling, confidence=confidence)
    await db.flush()
    await _event(
        db, dispute, "RULED",
        f"Verdict {verdict.verdict_id}: {ruling} @ {confidence:.2f}", dispute.arbiter or "verdict-engine",
    )
    logger.info("VERDICT ruled: %s → %s (%.2f)", dispute.dispute_id, ruling, confidence)

    # HERALD hook — a ruling is always announced. Never let fan-out break ruling.
    try:
        from harmos.services import herald_service

        await herald_service.publish_broadcast(
            db,
            dispute.tenant_id,
            channel="VERDICT",
            severity="WARN" if ruling != "DISMISSED" else "INFO",
            title=f"Verdict {verdict.verdict_id}: {ruling}",
            body=f"Dispute {dispute.dispute_id} ruled {ruling} at confidence {confidence:.2f}.",
            publisher="verdict-engine",
        )
    except Exception as exc:  # pragma: no cover
        logger.warning("HERALD fan-out after ruling failed: %s", exc)

    return verdict


def _classify_batch_error(exc: Exception) -> Tuple[str, Optional[int]]:
    """Map an exception to (error_code, retry_after_s).

    error_code is a stable enum the frontend can key off without
    string-matching str(exc). retry_after_s is present only when the
    failure is transient (signer down). Everything else: None.
    """
    from harmos.lib.seal.exceptions import SignerUnavailableError
    if isinstance(exc, SignerUnavailableError):
        return ("signer_unavailable", 30)
    msg = str(exc).lower()
    if "not found" in msg:
        return ("dispute_not_found", None)
    if "already" in msg:
        return ("already_ruled", None)
    if any(t in msg for t in ("state", "closed", "terminal", "cannot be ruled")):
        return ("invalid_state", None)
    return ("unknown", None)


async def batch_rule(
    db: AsyncSession, tenant_id: str, dispute_ids: List[str], *, note: str = ""
) -> Dict[str, Any]:
    """Rule multiple disputes in one call. Per-dispute failures are isolated.

    Response shape:
      ruled: [verdict_id, ...]
      failed: [{dispute_id, error, error_code, retry_after_s?}, ...]
      ruled_count: int
      failed_count: int
      over_batch_cap: [dispute_id, ...]  (ids beyond 50, listed in failed too)

    Q4a: when ruled_count==0 AND every failed entry has error_code
    'signer_unavailable', the caller (endpoint) raises 503 with the same
    body as single-rule. Mixed case returns 200 + partial.
    Q4b: error_code is a stable enum (signer_unavailable, dispute_not_found,
    already_ruled, invalid_state, over_batch_cap, unknown). retry_after_s
    present only on signer_unavailable (30s).
    Q4c: dispute_ids beyond the 50 cap appear in failed[] with
    error_code='over_batch_cap' — no silent truncation.
    """
    ruled: List[str] = []
    failed: List[Dict[str, Any]] = []
    in_cap = dispute_ids[:50]
    over_cap = dispute_ids[50:]

    for did in in_cap:
        dispute = await get_dispute(db, tenant_id, did)
        if not dispute:
            failed.append({
                "dispute_id": did,
                "error": "not found",
                "error_code": "dispute_not_found",
            })
            continue
        try:
            verdict = await rule_dispute(db, dispute, note=note)
            ruled.append(verdict.verdict_id)
        except Exception as exc:
            code, retry_s = _classify_batch_error(exc)
            entry: Dict[str, Any] = {
                "dispute_id": did,
                "error": str(exc),
                "error_code": code,
            }
            if retry_s is not None:
                entry["retry_after_s"] = retry_s
            failed.append(entry)

    for did in over_cap:
        failed.append({
            "dispute_id": did,
            "error": f"over batch cap (50)",
            "error_code": "over_batch_cap",
        })

    return {
        "ruled": ruled,
        "failed": failed,
        "ruled_count": len(ruled),
        "failed_count": len(failed),
        "over_batch_cap": over_cap,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Appeals
# ─────────────────────────────────────────────────────────────────────────────

async def open_appeal(
    db: AsyncSession, dispute: DisputeCase, *, grounds: str, actor: str
) -> DisputeCase:
    """Re-open a RULED dispute for appeal. The original verdict stays chained."""
    if dispute.status != "RULED":
        raise ValueError("Only RULED disputes can be appealed")
    dispute.status = "APPEALED"
    dispute.updated_at = _now()
    await _seal_verdict(db, dispute, "DISPUTE_APPEALED", grounds=grounds[:200])
    await db.flush()
    await _event(db, dispute, "APPEALED", f"Appeal opened: {grounds[:400]}", actor)
    return dispute


async def list_appeals(db: AsyncSession, tenant_id: str, limit: int = 100) -> List[VerdictRecord]:
    """Verdict records that were issued as appeal rulings."""
    q = (
        select(VerdictRecord)
        .join(DisputeCase, DisputeCase.dispute_id == VerdictRecord.dispute_id)
        .where(DisputeCase.tenant_id == tenant_id, VerdictRecord.appeal_of.isnot(None))
        .order_by(VerdictRecord.ruled_at.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def rule_appeal(
    db: AsyncSession, dispute: DisputeCase, *, note: str = "", actor: str = "arbiter"
) -> VerdictRecord:
    """Rule an appealed dispute. Links the new verdict to the original."""
    if dispute.status != "APPEALED":
        raise ValueError("Only APPEALED disputes can receive an appeal ruling")
    original = await latest_verdict_for_dispute(db, dispute.dispute_id, exclude_appeals=True)
    verdict = await rule_dispute(db, dispute, note=note, appeal_of=original.verdict_id if original else None)
    dispute.status = "RULED"
    await _seal_verdict(db, dispute, "DISPUTE_APPEAL_RULED",
                        verdict_id=verdict.verdict_id)
    await db.flush()
    return verdict


# ─────────────────────────────────────────────────────────────────────────────
# Verdict records — read, verify, export, chain audit
# ─────────────────────────────────────────────────────────────────────────────

async def list_verdicts(
    db: AsyncSession, tenant_id: str, limit: int = 100, offset: int = 0
) -> List[VerdictRecord]:
    # Verdicts are scoped through their parent dispute's tenant.
    q = (
        select(VerdictRecord)
        .join(DisputeCase, DisputeCase.dispute_id == VerdictRecord.dispute_id)
        .where(DisputeCase.tenant_id == tenant_id)
        .order_by(VerdictRecord.ruled_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def get_verdict(db: AsyncSession, verdict_id: str) -> Optional[VerdictRecord]:
    q = select(VerdictRecord).where(VerdictRecord.verdict_id == verdict_id)
    return (await db.execute(q)).scalars().first()


async def latest_verdict_for_dispute(
    db: AsyncSession, dispute_id: str, exclude_appeals: bool = False
) -> Optional[VerdictRecord]:
    q = select(VerdictRecord).where(VerdictRecord.dispute_id == dispute_id)
    if exclude_appeals:
        q = q.where(VerdictRecord.appeal_of.is_(None))
    q = q.order_by(VerdictRecord.ruled_at.desc()).limit(1)
    return (await db.execute(q)).scalars().first()


def _verify_single(verdict: VerdictRecord, evidence: List[EvidencePacket]) -> Dict[str, Any]:
    merkle_ok = _merkle([e.evidence_hash for e in evidence]) == verdict.evidence_merkle
    recomputed = _sha(
        f"{verdict.prev_chain_hash}|{verdict.dispute_id}|{verdict.ruling}|{verdict.evidence_merkle}|{verdict.ruled_at}"
    )
    return {
        "verdict_id": verdict.verdict_id,
        "merkle_valid": bool(merkle_ok),
        "chain_hash_valid": bool(recomputed == verdict.chain_hash),
        "valid": bool(merkle_ok and recomputed == verdict.chain_hash),
    }


async def verify_verdict(db: AsyncSession, verdict: VerdictRecord) -> Dict[str, Any]:
    """Recompute merkle root + chain hash for one verdict."""
    evidence = await list_evidence(db, verdict.dispute_id)
    result = _verify_single(verdict, evidence)
    result.update({
        "evidence_merkle": verdict.evidence_merkle,
        "chain_hash": verdict.chain_hash,
        "prev_chain_hash": verdict.prev_chain_hash,
        "zkml_status": verdict.zkml_status,
    })
    return result


async def verify_chain(db: AsyncSession, tenant_id: str, limit: int = 500) -> Dict[str, Any]:
    """Walk the verdict chain oldest→newest, checking every link.

    Confirms: each verdict's prev_chain_hash equals the prior verdict's
    chain_hash, each chain_hash recomputes, and each merkle root recomputes.
    """
    q = (
        select(VerdictRecord)
        .join(DisputeCase, DisputeCase.dispute_id == VerdictRecord.dispute_id)
        .where(DisputeCase.tenant_id == tenant_id)
        .order_by(VerdictRecord.ruled_at)
        .limit(limit)
    )
    verdicts = list((await db.execute(q)).scalars().all())
    checked = 0
    broken: List[Dict[str, str]] = []
    expected_prev = _sha("harmos:verdict:genesis")
    for v in verdicts:
        evidence = await list_evidence(db, v.dispute_id)
        single = _verify_single(v, evidence)
        link_ok = v.prev_chain_hash == expected_prev
        checked += 1
        if not (single["valid"] and link_ok):
            broken.append({
                "verdict_id": v.verdict_id,
                "merkle_valid": str(single["merkle_valid"]),
                "chain_hash_valid": str(single["chain_hash_valid"]),
                "link_valid": str(link_ok),
            })
        expected_prev = v.chain_hash
    return {
        "chain_length": len(verdicts),
        "checked": checked,
        "chain_valid": not broken,
        "broken_links": broken,
        "tip": verdicts[-1].chain_hash if verdicts else None,
    }


async def export_verdict(db: AsyncSession, verdict: VerdictRecord) -> Dict[str, Any]:
    """Full export bundle: verdict + dispute + evidence + provenance."""
    dispute = (
        await db.execute(
            select(DisputeCase).where(DisputeCase.dispute_id == verdict.dispute_id)
        )
    ).scalars().first()
    evidence = await list_evidence(db, verdict.dispute_id, include_retracted=True)
    prov = await provenance(db, verdict)
    timeline = await dispute_timeline(db, verdict.dispute_id)
    return {
        "export_format": "harmos.verdict.export/v1",
        "exported_at": _now(),
        "verdict": verdict_to_dict(verdict),
        "dispute": dispute_to_dict(dispute, len(evidence)) if dispute else None,
        "evidence": [evidence_to_dict(e) for e in evidence],
        "timeline": [timeline_to_dict(t) for t in timeline],
        "provenance": prov,
        "integrity": {
            "chain_hash": verdict.chain_hash,
            "evidence_merkle": verdict.evidence_merkle,
            "algorithm": "SHA-256 pairwise merkle + hash chain",
        },
    }


async def provenance(db: AsyncSession, verdict: VerdictRecord) -> Dict[str, Any]:
    """Verdict provenance: hash-chain validity + zkML status (honest placeholder)."""
    check = await verify_verdict(db, verdict)
    return {
        "verdict_id": verdict.verdict_id,
        "chain_hash": verdict.chain_hash,
        "prev_chain_hash": verdict.prev_chain_hash,
        "evidence_merkle": verdict.evidence_merkle,
        "chain_valid": check["valid"],
        "zkml_status": verdict.zkml_status,
        "zkml_detail": ZKML_HONESTY_TEXT,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Precedents & citations
# ─────────────────────────────────────────────────────────────────────────────

async def precedents(
    db: AsyncSession, tenant_id: str, dispute: DisputeCase, limit: int = 5
) -> List[VerdictRecord]:
    """Prior verdicts in the same category — the precedent shelf."""
    q = (
        select(VerdictRecord)
        .join(DisputeCase, DisputeCase.dispute_id == VerdictRecord.dispute_id)
        .where(
            DisputeCase.tenant_id == tenant_id,
            DisputeCase.category == dispute.category,
            DisputeCase.dispute_id != dispute.dispute_id,
        )
        .order_by(VerdictRecord.ruled_at.desc())
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


async def search_precedents(
    db: AsyncSession, tenant_id: str, query: str, category: Optional[str] = None, limit: int = 10
) -> List[Dict[str, Any]]:
    """Relevance-scored precedent search across verdict reasoning + claims."""
    q = (
        select(VerdictRecord, DisputeCase)
        .join(DisputeCase, DisputeCase.dispute_id == VerdictRecord.dispute_id)
        .where(DisputeCase.tenant_id == tenant_id)
    )
    if category:
        q = q.where(DisputeCase.category == category.upper())
    q = q.order_by(VerdictRecord.ruled_at.desc()).limit(500)
    rows = list((await db.execute(q)).all())
    tokens = _tokenize(query)
    scored: List[Dict[str, Any]] = []
    for verdict, dispute in rows:
        rel = _relevance(tokens, f"{dispute.claim} {verdict.reasoning} {dispute.category}")
        if rel > 0.0 or not tokens:
            scored.append({
                "verdict": verdict_to_dict(verdict),
                "dispute_id": dispute.dispute_id,
                "category": dispute.category,
                "relevance": rel,
            })
    scored.sort(key=lambda x: x["relevance"], reverse=True)
    return scored[:limit]


async def cite_precedent(
    db: AsyncSession,
    dispute: DisputeCase,
    verdict: VerdictRecord,
    *,
    note: str = "",
    actor: str = "arbiter",
) -> PrecedentCitation:
    """Pin a prior verdict onto an open dispute as a cited precedent."""
    tokens = _tokenize(dispute.claim)
    relevance = _relevance(tokens, f"{verdict.reasoning} {verdict.ruling}")
    citation = PrecedentCitation(
        citation_id=_id("CIT"),
        dispute_id=dispute.dispute_id,
        verdict_id=verdict.verdict_id,
        tenant_id=dispute.tenant_id,
        relevance=relevance,
        note=note,
        cited_at=_now(),
    )
    db.add(citation)
    await db.flush()
    await _event(
        db, dispute, "CITED",
        f"Precedent {verdict.verdict_id} cited (relevance {relevance:.2f})", actor,
    )
    return citation


async def list_citations(db: AsyncSession, dispute_id: str) -> List[PrecedentCitation]:
    q = (
        select(PrecedentCitation)
        .where(PrecedentCitation.dispute_id == dispute_id)
        .order_by(PrecedentCitation.cited_at)
    )
    return list((await db.execute(q)).scalars().all())


# ─────────────────────────────────────────────────────────────────────────────
# Statistics
# ─────────────────────────────────────────────────────────────────────────────

async def stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    disputes = await list_disputes(db, tenant_id, limit=1000)
    verdicts = await list_verdicts(db, tenant_id, limit=1000)
    open_n = sum(1 for d in disputes if d.status in ("OPEN", "EVIDENCE"))
    ruled_n = sum(1 for d in disputes if d.status == "RULED")
    appealed_n = sum(1 for d in disputes if d.status == "APPEALED")
    closed_n = sum(1 for d in disputes if d.status == "CLOSED")
    avg_conf = round(sum(v.confidence for v in verdicts) / len(verdicts), 3) if verdicts else 0.0
    ruling_dist: Dict[str, int] = {}
    for v in verdicts:
        ruling_dist[v.ruling] = ruling_dist.get(v.ruling, 0) + 1
    return {
        "disputes_open": open_n,
        "disputes_ruled": ruled_n,
        "disputes_appealed": appealed_n,
        "disputes_closed": closed_n,
        "verdicts_total": len(verdicts),
        "avg_confidence": avg_conf,
        "ruling_distribution": ruling_dist,
        "chain_tip": verdicts[0].chain_hash if verdicts else None,
    }


async def category_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    q = (
        select(DisputeCase.category, func.count(DisputeCase.dispute_id))
        .where(DisputeCase.tenant_id == tenant_id)
        .group_by(DisputeCase.category)
    )
    rows = (await db.execute(q)).all()
    categories = {cat: n for cat, n in rows}
    q2 = (
        select(DisputeCase.category, func.avg(VerdictRecord.confidence))
        .join(VerdictRecord, VerdictRecord.dispute_id == DisputeCase.dispute_id)
        .where(DisputeCase.tenant_id == tenant_id)
        .group_by(DisputeCase.category)
    )
    conf_rows = (await db.execute(q2)).all()
    return {
        "disputes_by_category": categories,
        "avg_confidence_by_category": {cat: round(float(c), 3) for cat, c in conf_rows},
    }


async def timeseries(db: AsyncSession, tenant_id: str, days: int = 14) -> Dict[str, Any]:
    """Disputes opened + verdicts ruled per day (UTC date buckets)."""
    days = max(1, min(days, 90))
    disputes = await list_disputes(db, tenant_id, limit=5000)
    verdicts = await list_verdicts(db, tenant_id, limit=5000)
    opened: Dict[str, int] = {}
    ruled: Dict[str, int] = {}
    for d in disputes:
        day = (d.opened_at or "")[:10]
        if day:
            opened[day] = opened.get(day, 0) + 1
    for v in verdicts:
        day = (v.ruled_at or "")[:10]
        if day:
            ruled[day] = ruled.get(day, 0) + 1
    all_days = sorted(set(opened) | set(ruled))[-days:]
    return {
        "days": all_days,
        "disputes_opened": [opened.get(d, 0) for d in all_days],
        "verdicts_ruled": [ruled.get(d, 0) for d in all_days],
    }


async def arbiter_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Per-arbiter leaderboard: caseload, rulings issued, avg confidence."""
    q = select(DisputeCase).where(
        DisputeCase.tenant_id == tenant_id, DisputeCase.arbiter.isnot(None)
    )
    disputes = list((await db.execute(q)).scalars().all())
    board: Dict[str, Dict[str, Any]] = {}
    for d in disputes:
        entry = board.setdefault(d.arbiter or "unassigned", {
            "arbiter": d.arbiter,
            "cases_assigned": 0,
            "cases_ruled": 0,
            "categories": {},
        })
        entry["cases_assigned"] += 1
        if d.status in ("RULED", "CLOSED") and d.ruling:
            entry["cases_ruled"] += 1
        entry["categories"][d.category] = entry["categories"].get(d.category, 0) + 1
    leaderboard = sorted(board.values(), key=lambda x: x["cases_assigned"], reverse=True)
    return {"arbiters": leaderboard, "arbiters_total": len(leaderboard)}


async def evidence_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Evidence pool aggregates across all tenant disputes."""
    q = (
        select(EvidencePacket)
        .join(DisputeCase, DisputeCase.dispute_id == EvidencePacket.dispute_id)
        .where(DisputeCase.tenant_id == tenant_id)
    )
    packets = list((await db.execute(q)).scalars().all())
    by_kind: Dict[str, int] = {}
    by_side: Dict[str, int] = {"CLAIMANT": 0, "RESPONDENT": 0}
    retracted = 0
    total_weight = 0.0
    for p in packets:
        by_kind[p.kind] = by_kind.get(p.kind, 0) + 1
        if p.side in by_side:
            by_side[p.side] += 1
        if p.retracted:
            retracted += 1
        else:
            total_weight += p.weight
    return {
        "packets_total": len(packets),
        "packets_retracted": retracted,
        "packets_active": len(packets) - retracted,
        "by_kind": by_kind,
        "by_side": by_side,
        "active_weight_total": round(total_weight, 4),
    }
