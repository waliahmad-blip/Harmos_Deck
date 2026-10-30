# -*- coding: utf-8 -*-
"""Harmos API v1 — VERDICT Schemas (Dispute Adjudication Layer)
USPTO Patent #63/915,788

Request/response contracts for the adjudication plane: disputes, evidence,
rulings, appeals, precedents, citations, provenance, zkML stubs and stats.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

DisputeCategory = Literal["ESCROW", "SLA", "SLASHING_APPEAL", "SERVICE", "OTHER"]
EvidenceKind = Literal["RECEIPT", "LOG", "ATTESTATION", "TESTIMONY", "METRIC"]
EvidenceSide = Literal["CLAIMANT", "RESPONDENT"]
DisputePriority = Literal["LOW", "NORMAL", "HIGH", "CRITICAL"]


# ── Disputes ─────────────────────────────────────────────────────────────────

class DisputeOpenRequest(BaseModel):
    claimant: str = Field(..., min_length=1, max_length=128)
    respondent: str = Field(..., min_length=1, max_length=128)
    category: DisputeCategory = "OTHER"
    claim: str = Field(..., min_length=1, max_length=4000)
    amount: float = Field(0.0, ge=0.0)
    priority: DisputePriority = "NORMAL"
    order_id: Optional[str] = None


class DisputeUpdateRequest(BaseModel):
    claim: Optional[str] = Field(None, min_length=1, max_length=4000)
    amount: Optional[float] = Field(None, ge=0.0)
    priority: Optional[DisputePriority] = None
    category: Optional[DisputeCategory] = None


class ArbiterAssignRequest(BaseModel):
    arbiter: str = Field(..., min_length=1, max_length=128)


class DisputeResponse(BaseModel):
    dispute_id: str
    opened_at: str
    updated_at: str = ""
    claimant: str
    respondent: str
    category: str
    claim: str
    amount: float
    priority: str = "NORMAL"
    arbiter: Optional[str] = None
    status: str
    order_id: Optional[str] = None
    ruling: Optional[str] = None
    confidence: Optional[float] = None
    closed_at: Optional[str] = None
    evidence_count: int = 0


class DisputeListResponse(BaseModel):
    disputes: List[DisputeResponse]
    total: int


class DisputeSearchResult(BaseModel):
    dispute: DisputeResponse
    relevance: float


class TimelineEventResponse(BaseModel):
    event_id: str
    dispute_id: str
    ts: str
    kind: str
    actor: str
    detail: str


class TimelineResponse(BaseModel):
    dispute_id: str
    events: List[TimelineEventResponse]
    total: int


# ── Evidence ─────────────────────────────────────────────────────────────────

class EvidenceSubmitRequest(BaseModel):
    submitted_by: str = Field(..., min_length=1, max_length=128)
    side: EvidenceSide
    kind: EvidenceKind = "TESTIMONY"
    content: str = Field(..., min_length=1, max_length=8000)
    weight: float = Field(1.0, ge=0.0, le=10.0)


class EvidenceResponse(BaseModel):
    evidence_id: str
    dispute_id: str
    submitted_by: str
    side: str
    kind: str
    content: str = ""
    weight: float
    evidence_hash: str
    submitted_at: str
    retracted: bool = False


class EvidenceListResponse(BaseModel):
    evidence: List[EvidenceResponse]
    claimant_weight: float
    respondent_weight: float


class EvidenceVerifyResponse(BaseModel):
    evidence_id: str
    stored_hash: str
    content_digest: str
    hash_format_valid: bool
    retracted: bool
    anchored: bool


# ── Rulings ──────────────────────────────────────────────────────────────────

class RuleRequest(BaseModel):
    note: str = Field("", max_length=2000)


class BatchRuleRequest(BaseModel):
    dispute_ids: List[str] = Field(..., min_length=1, max_length=50)
    note: str = Field("", max_length=2000)


class AppealRequest(BaseModel):
    appellant: str = Field(..., min_length=1, max_length=128)
    grounds: str = Field(..., min_length=1, max_length=4000)


class AppealRuleRequest(BaseModel):
    note: str = Field("", max_length=2000)


class VerdictResponse(BaseModel):
    verdict_id: str
    dispute_id: str
    ruled_at: str
    ruling: str
    confidence: float
    reasoning: str
    claimant_weight: float
    respondent_weight: float
    evidence_merkle: str
    prev_chain_hash: str
    chain_hash: str
    zkml_status: str
    appeal_of: Optional[str] = None


class VerdictListResponse(BaseModel):
    verdicts: List[VerdictResponse]
    total: int


class SimulationResponse(BaseModel):
    dispute_id: str
    simulated: bool
    would_ruling: str
    would_confidence: float
    margin: float
    split_margin_threshold: float
    claimant_weight: float
    respondent_weight: float
    evidence_count: int
    evidence_merkle: str
    note: str


# ── Verification & provenance ────────────────────────────────────────────────

class ProvenanceResponse(BaseModel):
    verdict_id: str
    chain_hash: str
    prev_chain_hash: str
    evidence_merkle: str
    chain_valid: bool
    zkml_status: str
    zkml_detail: str


class VerdictVerifyResponse(BaseModel):
    verdict_id: str
    merkle_valid: bool
    chain_hash_valid: bool
    valid: bool
    evidence_merkle: str
    chain_hash: str
    prev_chain_hash: str
    zkml_status: str


class ChainVerifyResponse(BaseModel):
    chain_length: int
    checked: int
    chain_valid: bool
    broken_links: List[Dict[str, Any]]
    tip: Optional[str] = None


# ── Precedents & citations ───────────────────────────────────────────────────

class PrecedentSearchResult(BaseModel):
    verdict: VerdictResponse
    dispute_id: str
    category: str
    relevance: float


class PrecedentSearchResponse(BaseModel):
    results: List[PrecedentSearchResult]
    total: int


class CiteRequest(BaseModel):
    verdict_id: str = Field(..., min_length=1)
    note: str = Field("", max_length=2000)


class CitationResponse(BaseModel):
    citation_id: str
    dispute_id: str
    verdict_id: str
    relevance: float
    note: str
    cited_at: str


class CitationListResponse(BaseModel):
    citations: List[CitationResponse]
    total: int


# ── zkML stubs ───────────────────────────────────────────────────────────────

class ZkmlProveResponse(BaseModel):
    verdict_id: str
    proof_status: str
    proof: Optional[str] = None
    circuit: str
    detail: str
    requested_at: str


class ZkmlVerifyRequest(BaseModel):
    proof: Optional[str] = None


class ZkmlVerifyResponse(BaseModel):
    verdict_id: str
    verified: bool
    proof_status: str
    detail: str
    fallback: str


# ── Stats ────────────────────────────────────────────────────────────────────

class VerdictStatsResponse(BaseModel):
    disputes_open: int
    disputes_ruled: int
    disputes_appealed: int
    disputes_closed: int = 0
    verdicts_total: int
    avg_confidence: float
    ruling_distribution: Dict[str, int] = {}
    chain_tip: Optional[str] = None
