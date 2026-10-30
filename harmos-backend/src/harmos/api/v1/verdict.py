# -*- coding: utf-8 -*-
"""Harmos API v1 — VERDICT Router (Dispute Adjudication Layer)
USPTO Patent #63/915,788

Endpoints (33):
  ── Disputes ────────────────────────────────────────────────────────────
  POST   /verdict/disputes                      open a dispute
  GET    /verdict/disputes                      list (status/category/limit/offset)
  GET    /verdict/disputes/search               relevance-scored search
  GET    /verdict/disputes/{id}                 dispute detail + evidence pool
  PATCH  /verdict/disputes/{id}                 update mutable fields
  POST   /verdict/disputes/{id}/assign          assign an arbiter
  GET    /verdict/disputes/{id}/timeline        full audit timeline
  POST   /verdict/disputes/{id}/close           close a ruled dispute
  ── Evidence ────────────────────────────────────────────────────────────
  POST   /verdict/disputes/{id}/evidence        submit evidence packet
  POST   /verdict/disputes/{id}/evidence/batch  submit up to 20 packets at once
  GET    /verdict/disputes/{id}/evidence        list packets (side filter)
  POST   /verdict/disputes/{id}/verify-pool     verify every packet hash in pool
  GET    /verdict/evidence/{eid}                packet detail
  POST   /verdict/evidence/{eid}/verify         recompute content digest
  DELETE /verdict/evidence/{eid}                retract a packet
  ── Composite ───────────────────────────────────────────────────────────
  GET    /verdict/disputes/{id}/summary         dispute + pool + verdict + citations
  GET    /verdict/categories                    category registry with counts
  ── Rulings ─────────────────────────────────────────────────────────────
  POST   /verdict/disputes/{id}/simulate        dry-run the ruling engine
  POST   /verdict/disputes/{id}/rule            commit a ruling to the chain
  POST   /verdict/disputes/batch-rule           rule many disputes at once
  ── Appeals ─────────────────────────────────────────────────────────────
  POST   /verdict/disputes/{id}/appeal          re-open a ruled dispute
  GET    /verdict/appeals                       appeal-ruling history
  POST   /verdict/disputes/{id}/appeal/rule     rule the appeal
  ── Verdict records ─────────────────────────────────────────────────────
  GET    /verdict/verdicts                      verdict history (hash-chained)
  GET    /verdict/verdicts/{id}                 verdict detail
  POST   /verdict/verdicts/{id}/verify          recompute merkle + chain hash
  GET    /verdict/verdicts/{id}/export          full export bundle
  GET    /verdict/verdicts/{id}/provenance      chain validity + zkML status
  GET    /verdict/chain/verify                  walk the whole chain
  ── Precedents & citations ──────────────────────────────────────────────
  GET    /verdict/disputes/{id}/precedents      same-category prior verdicts
  GET    /verdict/precedents/search             relevance-scored search
  POST   /verdict/disputes/{id}/cite            pin a precedent citation
  GET    /verdict/disputes/{id}/citations       list citations on a dispute
  ── zkML (honest stubs) ─────────────────────────────────────────────────
  POST   /verdict/verdicts/{id}/zkml/prove      API placeholder — no prover yet
  POST   /verdict/verdicts/{id}/zkml/verify     API placeholder — no prover yet
  ── Stats ───────────────────────────────────────────────────────────────
  GET    /verdict/stats/summary                 adjudication stats
  GET    /verdict/stats/categories              per-category aggregates
  GET    /verdict/stats/timeseries              daily open/rule buckets
  GET    /verdict/stats/arbiters                arbiter leaderboard
  GET    /verdict/stats/evidence                evidence pool aggregates
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.deps import get_current_tenant, get_db
from harmos.schemas.verdict import (
    AppealRequest,
    AppealRuleRequest,
    ArbiterAssignRequest,
    BatchRuleRequest,
    ChainVerifyResponse,
    CitationListResponse,
    CitationResponse,
    CiteRequest,
    DisputeListResponse,
    DisputeOpenRequest,
    DisputeResponse,
    DisputeUpdateRequest,
    EvidenceListResponse,
    EvidenceResponse,
    EvidenceSubmitRequest,
    EvidenceVerifyResponse,
    PrecedentSearchResponse,
    ProvenanceResponse,
    RuleRequest,
    SimulationResponse,
    TimelineResponse,
    VerdictListResponse,
    VerdictResponse,
    VerdictStatsResponse,
    VerdictVerifyResponse,
    ZkmlProveResponse,
    ZkmlVerifyRequest,
    ZkmlVerifyResponse,
)
from harmos.services import verdict_service

router = APIRouter(prefix="/verdict", tags=["Verdict"])


def _404(detail: str = "Dispute not found") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def _409(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


async def _get_or_404(db: AsyncSession, tenant_id: str, dispute_id: str):
    dispute = await verdict_service.get_dispute(db, tenant_id, dispute_id)
    if not dispute:
        raise _404()
    return dispute


async def _verdict_or_404(db: AsyncSession, verdict_id: str):
    verdict = await verdict_service.get_verdict(db, verdict_id)
    if not verdict:
        raise _404("Verdict not found")
    return verdict


# ─────────────────────────────────────────────────────────────────────────────
# Disputes — lifecycle
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/disputes",
    response_model=DisputeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Open a dispute",
    response_description="The created dispute, status OPEN, with its OPENED timeline event written.",
)
async def open_dispute(
    body: DisputeOpenRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Open a new dispute between a claimant and a respondent.

    The dispute lands in status OPEN; the first evidence packet moves it to
    EVIDENCE. If the dispute escalates from an AGORA order, pass order_id so
    the two planes stay cross-linked. An OPENED timeline event is written
    automatically and marks the start of the dispute's audit trail.
    """
    dispute = await verdict_service.open_dispute(db, tenant["tenant_id"], **body.model_dump())
    return DisputeResponse(**verdict_service.dispute_to_dict(dispute))


@router.get(
    "/disputes",
    response_model=DisputeListResponse,
    summary="List disputes",
    response_description="Paginated dispute rows with live evidence counts.",
)
async def list_disputes(
    status_filter: Optional[str] = Query(None, alias="status"),
    category: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List disputes with status/category filters and pagination.

    `total` is the full filtered count (not just the page size) so the
    frontend can render honest pagination. Evidence counts are computed per
    row — retracted packets are excluded from the count.
    """
    disputes = await verdict_service.list_disputes(
        db, tenant["tenant_id"], status_filter, category, limit, offset
    )
    total = await verdict_service.count_disputes(db, tenant["tenant_id"], status_filter, category)
    rows = []
    for d in disputes:
        evidence = await verdict_service.list_evidence(db, d.dispute_id)
        rows.append(DisputeResponse(**verdict_service.dispute_to_dict(d, len(evidence))))
    return DisputeListResponse(disputes=rows, total=total)


@router.get(
    "/disputes/search",
    summary="Search disputes",
    response_description="Relevance-scored matches over claim text, parties and ids.",
)
async def search_disputes(
    q: str = Query(..., min_length=1, max_length=256),
    limit: int = Query(50, ge=1, le=200),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Relevance-scored search over claim text, parties and dispute ids.

    Tokenizes the query and scores each candidate with a deterministic
    TF-overlap relevance in [0, 1] — no external search dependency, fully
    reproducible results.
    """
    scored = await verdict_service.search_disputes(db, tenant["tenant_id"], q, limit)
    return {
        "query": q,
        "results": [
            {
                "dispute": verdict_service.dispute_to_dict(d),
                "relevance": rel,
            }
            for d, rel in scored
        ],
        "total": len(scored),
    }


@router.get(
    "/disputes/{dispute_id}",
    response_model=DisputeResponse,
    summary="Dispute detail",
    response_description="The dispute row with a live (retraction-aware) evidence count.",
)
async def dispute_detail(
    dispute_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Fetch one dispute by id.

    Returns the dispute row exactly as persisted, plus a live evidence
    count (retracted packets excluded) so clients do not need a second
    call to size the evidence pool.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    evidence = await verdict_service.list_evidence(db, dispute.dispute_id)
    return DisputeResponse(**verdict_service.dispute_to_dict(dispute, len(evidence)))


@router.patch(
    "/disputes/{dispute_id}",
    response_model=DisputeResponse,
    summary="Update a dispute",
    response_description="The patched dispute; an UPDATED timeline event lists changed fields.",
)
async def update_dispute(
    dispute_id: str,
    body: DisputeUpdateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Patch claim/amount/priority/category. CLOSED disputes are immutable.

    Every accepted mutation writes an UPDATED timeline event naming the
    changed fields, so the audit trail always explains how a dispute's
    parameters evolved before the ruling.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    try:
        updated = await verdict_service.update_dispute(
            db, dispute, **body.model_dump(exclude_none=True)
        )
    except ValueError as exc:
        raise _409(str(exc))
    evidence = await verdict_service.list_evidence(db, dispute_id)
    return DisputeResponse(**verdict_service.dispute_to_dict(updated, len(evidence)))


@router.post(
    "/disputes/{dispute_id}/assign",
    response_model=DisputeResponse,
    summary="Assign an arbiter",
    response_description="The dispute with its new arbiter; an ASSIGNED timeline event is written.",
)
async def assign_arbiter(
    dispute_id: str,
    body: ArbiterAssignRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Assign (or reassign) the arbiter responsible for a dispute.

    Arbiters appear on the /stats/arbiters leaderboard with their caseload
    and ruling record. Reassignment is allowed at any point before CLOSED —
    each change is timeline-audited.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    updated = await verdict_service.assign_arbiter(db, dispute, body.arbiter)
    evidence = await verdict_service.list_evidence(db, dispute_id)
    return DisputeResponse(**verdict_service.dispute_to_dict(updated, len(evidence)))


@router.get(
    "/disputes/{dispute_id}/timeline",
    response_model=TimelineResponse,
    summary="Dispute audit timeline",
    response_description="Every state transition on the dispute, oldest first.",
)
async def dispute_timeline(
    dispute_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Full audit timeline for a dispute, oldest first.

    Events: OPENED, UPDATED, EVIDENCE, RETRACT, ASSIGNED, RULED, APPEALED,
    CITED, CLOSED — each with actor and detail. The frontend timeline rail
    renders this verbatim.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    events = await verdict_service.dispute_timeline(db, dispute.dispute_id)
    return TimelineResponse(
        dispute_id=dispute.dispute_id,
        events=[verdict_service.timeline_to_dict(e) for e in events],
        total=len(events),
    )


@router.post(
    "/disputes/{dispute_id}/close",
    response_model=DisputeResponse,
    summary="Close a dispute",
    response_description="The closed dispute with closed_at set; immutable from this point.",
)
async def close_dispute(
    dispute_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Close a ruled dispute. Closed disputes are immutable.

    Only RULED or APPEALED disputes can be closed — an OPEN/EVIDENCE dispute
    must be ruled first, so no dispute can silently vanish without a verdict
    on the chain.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    if dispute.status not in ("RULED", "APPEALED"):
        raise _409("Only a ruled dispute can be closed.")
    closed = await verdict_service.close_dispute(db, dispute)
    evidence = await verdict_service.list_evidence(db, dispute_id)
    return DisputeResponse(**verdict_service.dispute_to_dict(closed, len(evidence)))


# ─────────────────────────────────────────────────────────────────────────────
# Evidence — submission, verification, retraction
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/disputes/{dispute_id}/evidence",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_evidence(
    dispute_id: str,
    body: EvidenceSubmitRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Submit a weighted evidence packet. Moves OPEN → EVIDENCE."""
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    try:
        packet = await verdict_service.submit_evidence(db, dispute, **body.model_dump())
    except ValueError as exc:
        raise _409(str(exc))
    return EvidenceResponse(**verdict_service.evidence_to_dict(packet))


@router.post(
    "/disputes/{dispute_id}/evidence/batch",
    status_code=status.HTTP_201_CREATED,
    summary="Submit a batch of evidence packets",
    response_description="Per-packet results — accepted packets and rejected entries with reasons.",
)
async def submit_evidence_batch(
    dispute_id: str,
    body: List[EvidenceSubmitRequest],
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Submit up to 20 evidence packets in one call.

    Each packet is validated independently: a malformed or overweight packet
    is rejected with a reason and does not abort the rest of the batch.
    Used by the AGORA escalation hook to attach order context in one shot.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    if len(body) > 20:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Batch cap is 20 packets")
    accepted: List[dict] = []
    rejected: List[dict] = []
    for i, item in enumerate(body):
        try:
            packet = await verdict_service.submit_evidence(db, dispute, **item.model_dump())
            accepted.append(verdict_service.evidence_to_dict(packet))
        except ValueError as exc:
            rejected.append({"index": i, "error": str(exc)})
    return {
        "dispute_id": dispute.dispute_id,
        "accepted": accepted,
        "rejected": rejected,
        "accepted_count": len(accepted),
        "rejected_count": len(rejected),
    }


@router.get("/disputes/{dispute_id}/evidence", response_model=EvidenceListResponse)
async def list_evidence(
    dispute_id: str,
    side: Optional[str] = Query(None),
    include_retracted: bool = Query(False),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List evidence packets for a dispute, optionally filtered by side."""
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    packets = await verdict_service.list_evidence(
        db, dispute.dispute_id, side, include_retracted
    )
    active = [p for p in packets if not p.retracted]
    cw = sum(e.weight for e in active if e.side == "CLAIMANT")
    rw = sum(e.weight for e in active if e.side == "RESPONDENT")
    return EvidenceListResponse(
        evidence=[EvidenceResponse(**verdict_service.evidence_to_dict(e)) for e in packets],
        claimant_weight=cw,
        respondent_weight=rw,
    )


@router.post(
    "/disputes/{dispute_id}/verify-pool",
    summary="Verify every evidence hash in a dispute pool",
    response_description="Per-packet digest check plus pool-level merkle recomputation.",
)
async def verify_evidence_pool(
    dispute_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Recompute content digests for all packets and re-fold the pool merkle.

    This is the operator-facing "is the evidence pool intact" check — it
    catches tampering with packet rows and confirms the merkle a ruling
    would commit against right now.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    packets = await verdict_service.list_evidence(db, dispute.dispute_id, include_retracted=True)
    checks = []
    invalid = 0
    for p in packets:
        check = await verdict_service.verify_evidence(db, p)
        if not check["hash_format_valid"]:
            invalid += 1
        checks.append(check)
    active = [p for p in packets if not p.retracted]
    return {
        "dispute_id": dispute.dispute_id,
        "packets_checked": len(checks),
        "packets_invalid": invalid,
        "pool_merkle_now": verdict_service._merkle([p.evidence_hash for p in active]),
        "checks": checks,
    }


@router.get("/evidence/{evidence_id}", response_model=EvidenceResponse)
async def get_evidence(
    evidence_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Single evidence packet detail."""
    packet = await verdict_service.get_evidence(db, evidence_id)
    if not packet:
        raise _404("Evidence not found")
    return EvidenceResponse(**verdict_service.evidence_to_dict(packet))


@router.post("/evidence/{evidence_id}/verify", response_model=EvidenceVerifyResponse)
async def verify_evidence(
    evidence_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Recompute the packet's content digest for external anchoring checks."""
    packet = await verdict_service.get_evidence(db, evidence_id)
    if not packet:
        raise _404("Evidence not found")
    return EvidenceVerifyResponse(**await verdict_service.verify_evidence(db, packet))


@router.delete("/evidence/{evidence_id}", response_model=EvidenceResponse)
async def retract_evidence(
    evidence_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Retract a packet: excluded from ruling weights, kept for audit."""
    packet = await verdict_service.get_evidence(db, evidence_id)
    if not packet:
        raise _404("Evidence not found")
    dispute = await _get_or_404(db, tenant["tenant_id"], packet.dispute_id)
    try:
        updated = await verdict_service.retract_evidence(
            db, dispute, packet, actor=tenant["tenant_id"]
        )
    except ValueError as exc:
        raise _409(str(exc))
    return EvidenceResponse(**verdict_service.evidence_to_dict(updated))


# ─────────────────────────────────────────────────────────────────────────────
# Rulings — simulate, commit, batch
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/disputes/{dispute_id}/simulate",
    response_model=SimulationResponse,
    summary="Dry-run the ruling engine",
    response_description="The ruling the engine WOULD commit right now — nothing is persisted.",
)
async def simulate_ruling(
    dispute_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Dry-run the ruling engine over the current evidence pool.

    Runs the exact same deterministic kernel as /rule — same weights, same
    margin math, same confidence curve — but writes nothing. Operators use
    this to preview the outcome before committing an irreversible verdict
    to the hash chain.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    return SimulationResponse(**await verdict_service.simulate_ruling(db, dispute))


@router.post(
    "/disputes/{dispute_id}/rule",
    response_model=VerdictResponse,
    summary="Commit a ruling",
    response_description="The hash-chained VerdictRecord — irreversible once written.",
)
async def rule_dispute(
    dispute_id: str,
    body: RuleRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Commit a ruling: evidence merkle + hash-chained VerdictRecord.

    The verdict chains onto the previous verdict's chain_hash, making the
    whole history tamper-evident. A RULED timeline event is written and a
    HERALD broadcast on the VERDICT channel announces the ruling. This is
    irreversible — to change the outcome, appeal and rule the appeal.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    if dispute.status in ("RULED", "CLOSED"):
        raise _409("Dispute already ruled — file an appeal instead.")
    try:
        verdict = await verdict_service.rule_dispute(db, dispute, note=body.note)
    except ValueError as exc:
        raise _409(str(exc))
    return VerdictResponse(**verdict_service.verdict_to_dict(verdict))


@router.post(
    "/disputes/batch-rule",
    summary="Rule many disputes at once",
    response_description="Per-dispute outcomes — ruled verdict ids and isolated failures.",
)
async def batch_rule(
    body: BatchRuleRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Rule up to 50 disputes in one call.

    Each dispute is ruled independently through the full engine (merkle,
    chain link, timeline, HERALD fan-out). A dispute that fails — missing,
    already ruled, closed — lands in the `failed` list with its reason and
    does not abort the rest of the batch.
    """
    return await verdict_service.batch_rule(
        db, tenant["tenant_id"], body.dispute_ids, note=body.note
    )


# ─────────────────────────────────────────────────────────────────────────────
# Appeals
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/disputes/{dispute_id}/appeal",
    response_model=DisputeResponse,
    summary="Appeal a ruled dispute",
    response_description="The dispute re-opened in APPEALED status; the original verdict stays chained.",
)
async def appeal_dispute(
    dispute_id: str,
    body: AppealRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Re-open a RULED dispute for appeal.

    The original verdict is never mutated or removed — it stays on the
    chain forever. The appeal moves the dispute to APPEALED, admits fresh
    evidence, and is itself settled by /appeal/rule, which writes a NEW
    verdict linked to the original via appeal_of.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    try:
        updated = await verdict_service.open_appeal(
            db, dispute, grounds=body.grounds, actor=body.appellant
        )
    except ValueError as exc:
        raise _409(str(exc))
    evidence = await verdict_service.list_evidence(db, dispute_id)
    return DisputeResponse(**verdict_service.dispute_to_dict(updated, len(evidence)))


@router.get(
    "/appeals",
    response_model=VerdictListResponse,
    summary="Appeal-ruling history",
    response_description="Every verdict issued as an appeal ruling, newest first.",
)
async def list_appeals(
    limit: int = Query(100, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """All verdicts that were issued as appeal rulings (appeal_of set).

    Each entry links back to the verdict it overturned or upheld, so the
    full appellate trail is reconstructable.
    """
    rows = await verdict_service.list_appeals(db, tenant["tenant_id"], limit)
    return VerdictListResponse(
        verdicts=[VerdictResponse(**verdict_service.verdict_to_dict(v)) for v in rows],
        total=len(rows),
    )


@router.post(
    "/disputes/{dispute_id}/appeal/rule",
    response_model=VerdictResponse,
    summary="Rule an appeal",
    response_description="A new VerdictRecord linked to the original via appeal_of.",
)
async def rule_appeal(
    dispute_id: str,
    body: AppealRuleRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Rule an appealed dispute over the full (possibly grown) evidence pool.

    The appeal ruling runs the same deterministic engine as a first ruling —
    appeals are re-weighings, not overrides. The new verdict's appeal_of
    points at the original verdict id, and the dispute returns to RULED.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    try:
        verdict = await verdict_service.rule_appeal(db, dispute, note=body.note)
    except ValueError as exc:
        raise _409(str(exc))
    return VerdictResponse(**verdict_service.verdict_to_dict(verdict))


# ─────────────────────────────────────────────────────────────────────────────
# Composite views & registries
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/disputes/{dispute_id}/summary",
    summary="Composite dispute dossier",
    response_description="Dispute + evidence pool + latest verdict + citations + timeline tail.",
)
async def dispute_summary(
    dispute_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """One-call dossier for the frontend detail view.

    Aggregates the dispute row, evidence pool weights, the latest verdict
    (if any), pinned citations and the last 10 timeline events — everything
    the ruling chamber panel needs without five round trips.
    """
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    packets = await verdict_service.list_evidence(db, dispute.dispute_id)
    cw = sum(e.weight for e in packets if e.side == "CLAIMANT")
    rw = sum(e.weight for e in packets if e.side == "RESPONDENT")
    latest = await verdict_service.latest_verdict_for_dispute(db, dispute.dispute_id)
    citations = await verdict_service.list_citations(db, dispute.dispute_id)
    timeline = await verdict_service.dispute_timeline(db, dispute.dispute_id)
    return {
        "dispute": verdict_service.dispute_to_dict(dispute, len(packets)),
        "pool": {
            "claimant_weight": cw,
            "respondent_weight": rw,
            "packets": len(packets),
            "evidence_merkle_now": verdict_service._merkle([p.evidence_hash for p in packets]),
        },
        "latest_verdict": verdict_service.verdict_to_dict(latest) if latest else None,
        "citations": [verdict_service.citation_to_dict(c) for c in citations],
        "timeline_tail": [verdict_service.timeline_to_dict(t) for t in timeline[-10:]],
    }


@router.get(
    "/categories",
    summary="Dispute category registry",
    response_description="Valid categories with live dispute counts per category.",
)
async def category_registry(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The dispute category registry with live counts per category."""
    cat_stats = await verdict_service.category_stats(db, tenant["tenant_id"])
    counts = cat_stats["disputes_by_category"]
    registry = []
    for cat in ("ESCROW", "SLA", "SLASHING_APPEAL", "SERVICE", "OTHER"):
        registry.append({
            "category": cat,
            "disputes": counts.get(cat, 0),
            "avg_confidence": cat_stats["avg_confidence_by_category"].get(cat),
            "description": {
                "ESCROW": "Escrow release disagreements — who gets the held funds",
                "SLA": "Service-level breaches — uptime, latency, delivery misses",
                "SLASHING_APPEAL": "Appeals against SENTINEL slashing decisions",
                "SERVICE": "Service quality disputes between agents",
                "OTHER": "Everything else — the long tail",
            }[cat],
        })
    return {"categories": registry, "total": sum(counts.values())}


# ─────────────────────────────────────────────────────────────────────────────
# Verdict records — read, verify, export, chain audit
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/verdicts",
    response_model=VerdictListResponse,
    summary="Verdict history",
    response_description="Hash-chained verdict records, newest first, paginated.",
)
async def list_verdicts(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Hash-chained verdict history, newest first.

    Every record carries prev_chain_hash → chain_hash; walk the list to
    eyeball continuity, or call /chain/verify for a machine-checked audit.
    """
    rows = await verdict_service.list_verdicts(db, tenant["tenant_id"], limit, offset)
    return VerdictListResponse(
        verdicts=[VerdictResponse(**verdict_service.verdict_to_dict(v)) for v in rows],
        total=len(rows),
    )


@router.get("/verdicts/{verdict_id}", response_model=VerdictResponse)
async def get_verdict(
    verdict_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    verdict = await _verdict_or_404(db, verdict_id)
    return VerdictResponse(**verdict_service.verdict_to_dict(verdict))


@router.post("/verdicts/{verdict_id}/verify", response_model=VerdictVerifyResponse)
async def verify_verdict(
    verdict_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Recompute the verdict's evidence merkle root and chain hash."""
    verdict = await _verdict_or_404(db, verdict_id)
    return VerdictVerifyResponse(**await verdict_service.verify_verdict(db, verdict))


@router.get("/verdicts/{verdict_id}/export")
async def export_verdict(
    verdict_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Full export bundle: verdict + dispute + evidence + timeline + provenance."""
    verdict = await _verdict_or_404(db, verdict_id)
    return await verdict_service.export_verdict(db, verdict)


@router.get("/verdicts/{verdict_id}/provenance", response_model=ProvenanceResponse)
async def verdict_provenance(
    verdict_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    verdict = await _verdict_or_404(db, verdict_id)
    return ProvenanceResponse(**await verdict_service.provenance(db, verdict))


@router.get(
    "/chain/verify",
    response_model=ChainVerifyResponse,
    summary="Audit the whole verdict chain",
    response_description="Every link checked: hash continuity, chain hash recomputation, merkle roots.",
)
async def verify_chain(
    limit: int = Query(500, ge=1, le=5000),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Walk the verdict chain oldest→newest checking every link.

    For each verdict: prev_chain_hash must equal the prior verdict's
    chain_hash, the chain_hash must recompute from its canonical fields, and
    the evidence merkle must re-fold to the stored root. Any break is
    reported in broken_links with the failing checks named.
    """
    return ChainVerifyResponse(**await verdict_service.verify_chain(db, tenant["tenant_id"], limit))


# ─────────────────────────────────────────────────────────────────────────────
# Precedents & citations
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/disputes/{dispute_id}/precedents", response_model=VerdictListResponse)
async def dispute_precedents(
    dispute_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Same-category prior verdicts — the precedent shelf for a dispute."""
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    rows = await verdict_service.precedents(db, tenant["tenant_id"], dispute)
    return VerdictListResponse(
        verdicts=[VerdictResponse(**verdict_service.verdict_to_dict(v)) for v in rows],
        total=len(rows),
    )


@router.get("/precedents/search", response_model=PrecedentSearchResponse)
async def search_precedents(
    q: str = Query("", max_length=512),
    category: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=50),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Relevance-scored precedent search across verdict reasoning and claims."""
    results = await verdict_service.search_precedents(db, tenant["tenant_id"], q, category, limit)
    return PrecedentSearchResponse(results=results, total=len(results))


@router.post(
    "/disputes/{dispute_id}/cite",
    response_model=CitationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def cite_precedent(
    dispute_id: str,
    body: CiteRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Pin a prior verdict onto an open dispute as a cited precedent."""
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    verdict = await _verdict_or_404(db, body.verdict_id)
    citation = await verdict_service.cite_precedent(db, dispute, verdict, note=body.note)
    return CitationResponse(**verdict_service.citation_to_dict(citation))


@router.get("/disputes/{dispute_id}/citations", response_model=CitationListResponse)
async def list_citations(
    dispute_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """All precedent citations pinned to a dispute."""
    dispute = await _get_or_404(db, tenant["tenant_id"], dispute_id)
    rows = await verdict_service.list_citations(db, dispute.dispute_id)
    return CitationListResponse(
        citations=[CitationResponse(**verdict_service.citation_to_dict(c)) for c in rows],
        total=len(rows),
    )


# ─────────────────────────────────────────────────────────────────────────────
# zkML — honest API placeholders (Phase 4 wires the real EZKL prover)
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/verdicts/{verdict_id}/zkml/prove",
    response_model=ZkmlProveResponse,
    summary="Request a zkML proof (placeholder)",
    response_description="Honest stub: proof is null, status API_PLACEHOLDER, until Phase 4 wires EZKL.",
)
async def zkml_prove(
    verdict_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """API PLACEHOLDER — no real zkML prover attached.

    The request/response shape is final (this is what the EZKL-backed
    endpoint will return in Phase 4), but `proof` is always null today and
    proof_status is always API_PLACEHOLDER. Hash-chain verification — real
    and working today — is at /verdicts/{id}/verify.
    """
    verdict = await _verdict_or_404(db, verdict_id)
    return ZkmlProveResponse(**await verdict_service.zkml_prove(db, verdict))


@router.post(
    "/verdicts/{verdict_id}/zkml/verify",
    response_model=ZkmlVerifyResponse,
    summary="Verify a zkML proof (placeholder)",
    response_description="Honest stub: verified is false until Phase 4 wires EZKL.",
)
async def zkml_verify(
    verdict_id: str,
    body: ZkmlVerifyRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """API PLACEHOLDER — no real zkML verifier attached.

    Always returns verified=false with proof_status API_PLACEHOLDER. The
    response names the working fallback (hash-chain verification) so callers
    are never misled into trusting an unbacked proof.
    """
    verdict = await _verdict_or_404(db, verdict_id)
    return ZkmlVerifyResponse(**await verdict_service.zkml_verify(db, verdict, body.proof))


# ─────────────────────────────────────────────────────────────────────────────
# Statistics
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/stats/summary",
    response_model=VerdictStatsResponse,
    summary="Adjudication stats",
    response_description="Open/ruled/appealed/closed counts, verdicts, confidence, ruling mix, chain tip.",
)
async def verdict_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Headline adjudication stats for the module header strip.

    Includes the ruling distribution (CLAIMANT_FAVORED / RESPONDENT_FAVORED /
    SPLIT / DISMISSED) and the current chain tip hash so the UI can show the
    chain is advancing.
    """
    return VerdictStatsResponse(**await verdict_service.stats(db, tenant["tenant_id"]))


@router.get(
    "/stats/categories",
    summary="Per-category aggregates",
    response_description="Dispute counts and average ruling confidence per category.",
)
async def category_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Per-category dispute counts and average ruling confidence.

    Feeds the category mix panel — which dispute classes dominate the
    docket and how confidently the engine resolves each class.
    """
    return await verdict_service.category_stats(db, tenant["tenant_id"])


@router.get("/stats/timeseries")
async def stats_timeseries(
    days: int = Query(14, ge=1, le=90),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Daily buckets: disputes opened vs verdicts ruled."""
    return await verdict_service.timeseries(db, tenant["tenant_id"], days)


@router.get("/stats/arbiters")
async def arbiter_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Arbiter leaderboard: caseload, rulings, category mix."""
    return await verdict_service.arbiter_stats(db, tenant["tenant_id"])


@router.get("/stats/evidence")
async def evidence_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Evidence pool aggregates: kind/side distribution, retraction rate."""
    return await verdict_service.evidence_stats(db, tenant["tenant_id"])
