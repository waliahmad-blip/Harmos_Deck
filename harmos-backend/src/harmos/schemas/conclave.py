# -*- coding: utf-8 -*-
"""Pydantic Schemas — Conclave (5-Agent Sovereign Verification Pipeline)
USPTO Patent #63/915,788
"""
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class EvaluateRequest(BaseModel):
    agent_id: str = Field(..., example="agent_finance_01", description="Identifier of the agent requesting action")
    tool_name: str = Field(..., example="process_refund", description="Tool or function targeted")
    parameters: Dict[str, Any] = Field(default_factory=dict, example={"order_id": "8812", "amount": 24.0})
    raw_prompt: str = Field(default="", example="Customer received defective item")


class FindingDetailDTO(BaseModel):
    category: str
    code: str
    description: str
    severity: str
    confidence_penalty: int
    context: Dict[str, Any] = Field(default_factory=dict)


class EvaluateResponse(BaseModel):
    success: bool
    receipt_id: str
    verdict: str
    confidence_score: int
    credits_remaining: Union[int, float, str]
    plan: str
    receipt: Optional[Dict[str, Any]] = None
    agent_traces: Optional[Dict[str, Any]] = None
    latency_ms: Optional[float] = None


class VerifyReceiptRequest(BaseModel):
    receipt: Dict[str, Any] = Field(..., description="Full receipt dictionary or attestation envelope")


class VerifyReceiptResponse(BaseModel):
    verified: bool
    receipt_id: Optional[str] = None
    merkle_root: Optional[str] = None
    pqc_valid: bool = True
    revocation_checked: bool = False
    revocation_clear: bool = False
    revocation_reason: str = "revocation not checked: no revocation list was supplied"
    details: Dict[str, Any] = Field(default_factory=dict)

    merkle_domain_tag: str = "harmos/merkle/leaf/v2-sha512"
    signature_valid: bool = False
    chain_link_valid: bool = False
    evidence_root_valid: bool = False
    domain_tag_valid: bool = False
    overturned: bool = False
    overturn_note: str = ""

class BatchVerifyReceiptsRequest(BaseModel):
    receipts: List[Dict[str, Any]] = Field(..., min_length=1, description="List of receipts to verify in batch")


class BatchVerifyReceiptsResponse(BaseModel):
    total: int
    verified_count: int
    all_valid: bool
    results: List[Dict[str, Any]] = Field(default_factory=list)


class ResolveEscrowRequest(BaseModel):
    approved: bool = Field(..., description="Whether to approve or reject the paused action")
    resolved_by: str = Field(default="human_operator", description="Operator identity or public key")
    notes: str = Field(default="", description="Operator resolution rationale")


class ResolveEscrowResponse(BaseModel):
    success: bool
    action: Dict[str, Any]


class ReceiptResponse(BaseModel):
    receipt_id: str
    agent_id: Optional[str] = None
    tool_name: Optional[str] = None
    verdict: str
    confidence_score: Optional[int] = None
    timestamp: str
    nonce: Optional[str] = None
    code_manifest_hash: Optional[str] = None
    merkle_leaf_hash: Optional[str] = None
    pqc_signature_hex: Optional[str] = None
    full_receipt: Optional[Dict[str, Any]] = None


class ReceiptListResponse(BaseModel):
    count: int
    receipts: List[ReceiptResponse] = Field(default_factory=list)


class EscrowResponse(BaseModel):
    escrow_id: str
    receipt_id: Optional[str] = None
    agent_id: Optional[str] = None
    tool_name: Optional[str] = None
    confidence_score: Optional[int] = None
    status: str
    created_at: Optional[str] = None
    resolved_at: Optional[str] = None
    resolved_by: Optional[str] = None
    reasoning: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None


class SynodEscrowListResponse(BaseModel):
    count: int
    pending_actions: List[EscrowResponse] = Field(default_factory=list)


class PolicyResponse(BaseModel):
    policy_id: str
    domain: str
    rule_name: str
    max_amount_usd: Optional[float] = None
    allowed_endpoints: Optional[str] = None
    rate_limit_per_minute: int = 30


class PolicyListResponse(BaseModel):
    count: int
    policies: List[PolicyResponse] = Field(default_factory=list)


class ManifestResponse(BaseModel):
    root_manifest_hash: str
    timestamp: str
    tree_status: str


class MerkleStatusResponse(BaseModel):
    total_leaves: int
    merkle_root: str
    signer_public_key: str
    manifest_hash: str


class ConclaveBenchmarkRequest(BaseModel):
    scenario_id: str = Field(default="SCEN-001", description="Benchmark scenario to profile")
    iterations: int = Field(default=20, ge=1, le=200, description="Number of evaluation iterations")


class ConclaveBenchmarkResponse(BaseModel):
    scenario_id: str
    iterations: int
    mean_ms: float
    median_p50_ms: float
    p90_ms: float
    p95_ms: float
    p99_ms: float
    min_ms: float
    max_ms: float


class ConclaveStressTestRequest(BaseModel):
    concurrency: int = Field(default=10, ge=1, le=50, description="Parallel concurrent executions")
    scenario_id: str = Field(default="SCEN-001", description="Target scenario")


class ConclaveStressTestResponse(BaseModel):
    concurrency_level: int
    total_requests: int
    successful_requests: int
    failed_requests: int
    total_duration_seconds: float
    throughput_req_per_sec: float
    success_rate_pct: float


class ConclaveScenarioRunRequest(BaseModel):
    scenario_id: str = Field(default="SCEN-001", description="Scenario ID from SCEN-001 to SCEN-010")


class ConclaveScenarioRunResponse(BaseModel):
    scenario_id: str
    name: str
    expected: str
    actual: str
    score: int
    passed: bool
    latency_ms: float
    details: Dict[str, Any] = Field(default_factory=dict)


class ConclaveTelemetryResponse(BaseModel):
    service: str
    version: str
    patent: str
    evaluations_total: int
    approval_rate_pct: float
    merkle_root: str
    manifest_hash: str
    agents: Dict[str, Any]
    signatures_loaded: int
    test_scenarios_available: int
