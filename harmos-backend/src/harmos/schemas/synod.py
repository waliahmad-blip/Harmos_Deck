# -*- coding: utf-8 -*-
"""Pydantic Schemas — Synod (Tri-Agent Deliberation Chamber)
USPTO Patent #63/915,788 | MLTA Layer 3
"""
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class SynodDeliberateRequest(BaseModel):
    """Request payload to deliberate an action through the Tri-Agent council."""
    agent_id: str = Field(..., example="agent_financial_01", description="ID of proposing or calling agent")
    tool_name: str = Field(..., example="process_payment", description="Target sovereign tool or API")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Execution parameters for the tool")
    raw_prompt: str = Field("", description="Raw input prompt or human instruction for semantic auditing")
    operator_role: str = Field("Operator Tier", description="Authorization role or access tier")
    proposal_id: Optional[str] = Field(None, description="Optional caller-defined proposal identifier")
    reality_context: Optional[Dict[str, Any]] = Field(None, description="External ground-truth verification facts")
    dialectic_rounds: int = Field(1, ge=1, le=5, description="Initial debate rounds limit")


class SynodDeliberateResponse(BaseModel):
    """Response containing full cryptographic deliberation transcript."""
    success: bool
    transcript: Dict[str, Any]
    pqc_verification: Dict[str, Any]
    credits_remaining: Optional[Union[int, str]] = None


class ConstitutionalAuditRequest(BaseModel):
    """Request payload to formally audit an action against 8 constitutional invariants."""
    proposal_id: str = Field(..., example="prop_audit_01")
    proposer_agent: str = Field("Operator Tier", example="Operator Tier")
    tool_name: str = Field(..., example="drop_database")
    parameters: Dict[str, Any] = Field(default_factory=dict)
    raw_prompt: str = ""
    harmos_vote: str = "APPROVE"
    noorix_vote: str = "APPROVE"
    aegis_vote: str = "APPROVE"
    aegis_reason: str = ""
    reality_context: Optional[Dict[str, Any]] = None


class ConstitutionalAuditResponse(BaseModel):
    """Response containing formal invariant audit report."""
    success: bool
    report: Dict[str, Any]


class ChamberDebateRequest(BaseModel):
    """Request payload to initiate multi-round dialectic debate chamber."""
    proposal_id: str = Field(..., example="prop_debate_01")
    initial_action: str = Field(..., example="issue_refund")
    initial_params: Dict[str, Any] = Field(default_factory=dict)
    raw_prompt: str = ""
    reality_context: Optional[Dict[str, Any]] = None


class ChamberDebateResponse(BaseModel):
    """Response containing multi-round debate transcript and convergence entropy."""
    success: bool
    debate_transcript: Dict[str, Any]


class SynodScenarioRunRequest(BaseModel):
    """Request payload to execute a standardized benchmark deliberation scenario."""
    scenario_id: str = Field(..., example="SYN-001", description="Scenario ID (SYN-001 through SYN-012)")
    custom_params: Optional[Dict[str, Any]] = Field(None, description="Optional parameter overrides")


class SynodScenarioRunResponse(BaseModel):
    """Response containing scenario transcript and PQC verification status."""
    success: bool
    scenario_id: str
    transcript: Dict[str, Any]
    pqc_verified: bool


class SynodTranscriptSummary(BaseModel):
    """Summary item for deliberation transcript ledger listing."""
    transcript_id: str
    proposal_id: str
    timestamp: str
    agent_id: str
    tool_name: str
    harmos_vote: str
    noorix_vote: str
    aegis_vote: str
    quorum_verdict: str
    quorum_score: int
    aegis_veto_engaged: bool
    merkle_leaf_hash: str


class SynodTranscriptListResponse(BaseModel):
    """Paginated list of immutable deliberation transcripts."""
    total: int
    limit: int
    offset: int
    transcripts: List[Dict[str, Any]]


class SynodVerifySignatureRequest(BaseModel):
    """Request payload to verify cryptographic attestation of a transcript."""
    transcript_id: str = Field(..., example="synod-abc123def456")


class SynodVerifySignatureResponse(BaseModel):
    """Response containing cryptographic verification status."""
    transcript_id: str
    leaf_match: bool
    sig_valid: bool
    merkle_root: str
    verified: bool


class SynodTelemetryResponse(BaseModel):
    """Operational telemetry and consensus metrics for the Synod Deliberation Chamber."""
    evaluations_total: int
    quorum_approved: int
    quorum_rejected: int
    vetoes_engaged: int
    escrow_held: int
    average_latency_ms: float
    merkle_tree_leaves: int
    merkle_root: str
    harmos_stats: Dict[str, Any]
    noorix_stats: Dict[str, Any]
    aegis_stats: Dict[str, Any]
    debate_stats: Dict[str, Any]
    invariants_stats: Dict[str, Any]
