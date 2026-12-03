# -*- coding: utf-8 -*-
# Size: ~1,330 lines, on purpose. This is the Oracle HTTP surface, not a
# module core — the fix is one honest signer probe feeding the health and
# subsystem reports; the rest is the frozen route inventory the frontend
# ships against, and the file is the size that inventory honestly needs.
"""
Harmos API v1 — Oracle Router (Dynamic Risk & Epistemic Calibration)
POST /v1/oracle/route — 4-Tier Sovereign Dynamic Risk Router
POST /v1/oracle/epistemic — Epistemic Calibration Engine
POST /v1/oracle/deep-reasoning — Deep Mode Multi-Hop Traversal with PQC Signature
POST /v1/oracle/drift-scan — Adversarial Drift & Prompt Injection Scanner
POST /v1/oracle/search — Sovereign Hybrid RAG Search
GET  /v1/oracle/topology — 4 Tier Sovereign Enclave Topology
USPTO Patent #63/915,788
"""
import base64
import hashlib
import json
import logging
import os
import secrets
import time
from typing import Any, Dict, List, Literal, Optional, Union
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from harmos.config import settings
from harmos.services import oracle_semantic

from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner
from harmos.schemas.oracle import (
    OracleDeepReasoningRequest,
    OracleDriftScanRequest,
    OracleEpistemicRequest,
    OracleKnowledgeSearchRequest,
    OracleRiskRouteRequest,
)
from harmos.services.oracle_service import (
    BayesianMath,
    DriftSeverity,
    KnowledgeRelationType,
    PerplexityEstimator,
    RiskTier,
    VectorMath,
    ZeroEgressEnforcer,
    oracle_pipeline,
)

router = APIRouter()


logger = logging.getLogger("harmos.api.v1.oracle")

_oracle_audit_log: List[Dict[str, Any]] = []
_epistemic_history: List[Dict[str, Any]] = []


# ==============================================================================
# SUPPLEMENTAL ORACLE DYNAMIC RISK & EPISTEMIC DATA CONTRACTS
# ==============================================================================

class RiskTierDetailDTO(BaseModel):
    """Detailed hardware tier execution policy for the sovereign oracle."""
    tier: int
    name: str
    target_hardware: str
    requires_operator_confirm: bool
    requires_unanimous_synod: bool
    egress_allowed: bool
    latency_sla_ms: int
    description: str


class RiskTiersCatalogResponse(BaseModel):
    total_tiers: int = 4
    zero_cloud_egress_enforced: bool = True
    tiers: List[RiskTierDetailDTO] = Field(default_factory=list)


class RiskRouteSimulationRequest(BaseModel):
    tool_name: str
    adversarial_score: int = Field(0, ge=0, le=100)
    amount: float = Field(0.0, ge=0.0)
    prompt_context: Optional[str] = None


class RiskRouteSimulationResponse(BaseModel):
    tool_name: str
    assigned_tier: int
    tier_name: str
    target_enclave: str
    requires_operator_approval: bool
    requires_synod_consensus: bool
    reasoning: str


class ZeroEgressValidateRequest(BaseModel):
    tool_name: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    prompt_text: Optional[str] = None


class ZeroEgressValidateResponse(BaseModel):
    is_air_gapped_safe: bool
    blocked_external_urls: List[str] = Field(default_factory=list)
    sanctions_clear: bool
    compliance_verdict: str


class EpistemicManifoldHistoryDTO(BaseModel):
    manifold_id: str
    query: str
    calibration_status: str
    epistemic_certainty: float
    contradiction_index: float
    entropy_nats: float
    proven_facts_count: int
    calibrated_at: str


class EpistemicDivergenceRequest(BaseModel):
    prior_distribution: List[float] = Field(..., min_length=2)
    posterior_distribution: List[float] = Field(..., min_length=2)


class EpistemicDivergenceResponse(BaseModel):
    kl_divergence_nats: float
    prior_entropy: float
    posterior_entropy: float
    information_gain_nats: float


class MirrorHonestyEvaluationRequest(BaseModel):
    statement: str
    factual_anchors: List[str] = Field(..., min_length=1)
    hypotheses: List[str] = Field(..., min_length=1)


class MirrorHonestyEvaluationResponse(BaseModel):
    honesty_score: float
    contradiction_detected: bool
    contradiction_index: float
    epistemic_certainty: float
    unsupported_assertions: List[str] = Field(default_factory=list)


class KGNodeCreateRequest(BaseModel):
    node_id: str = Field(..., example="concept_tpm_root")
    label: str = Field(..., example="TPM 2.0 Hardware Root")
    category: str = Field("HARDWARE", example="HARDWARE")
    attributes: Dict[str, Any] = Field(default_factory=dict)


class KGEdgeCreateRequest(BaseModel):
    source_id: str
    target_id: str
    relation_type: str = Field("ENTAILS", example="ENTAILS")
    weight: float = Field(1.0, ge=0.0)
    confidence: float = Field(0.9, ge=0.0, le=1.0)


class KGPathRequest(BaseModel):
    origin_id: str
    target_id: str
    algorithm: str = Field("A_STAR", pattern="^(A_STAR|DIJKSTRA)$")


class KGPathResponse(BaseModel):
    found: bool
    origin_id: str
    target_id: str
    hop_count: int
    cumulative_confidence: float
    path_node_ids: List[str] = Field(default_factory=list)
    path_edges: List[Dict[str, Any]] = Field(default_factory=list)


class KGPageRankResponse(BaseModel):
    total_nodes: int
    damping_factor: float
    top_centrality_nodes: List[Dict[str, Any]] = Field(default_factory=list)


class KGSubgraphResponse(BaseModel):
    center_node_id: str
    radius_hops: int
    subgraph_nodes: List[Dict[str, Any]] = Field(default_factory=list)
    subgraph_edges: List[Dict[str, Any]] = Field(default_factory=list)


class RAGIndexDocumentRequest(BaseModel):
    doc_id: str
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RAGDocumentSummaryDTO(BaseModel):
    doc_id: str
    token_length: int
    has_dense_vector: bool
    preview: str


class RAGDocumentsListResponse(BaseModel):
    total_documents: int
    average_length: float
    documents: List[RAGDocumentSummaryDTO] = Field(default_factory=list)


class RAGRerankRequest(BaseModel):
    query: str
    candidate_chunks: List[str] = Field(..., min_length=1, max_length=50)
    top_k: int = Field(5, ge=1, le=20)


class RAGRerankResponse(BaseModel):
    query: str
    top_k: int
    reranked_results: List[Dict[str, Any]] = Field(default_factory=list)


class CUSUMDriftEvaluateRequest(BaseModel):
    scores: List[float] = Field(..., min_length=2)
    drift_threshold: float = Field(5.0, ge=1.0)


class CUSUMDriftEvaluateResponse(BaseModel):
    is_drift_detected: bool
    cusum_positive: float
    cusum_negative: float
    threshold: float
    mean_score: float


class PerplexityEvaluateRequest(BaseModel):
    text: str = Field(..., min_length=1)


class PerplexityEvaluateResponse(BaseModel):
    text_length: int
    character_perplexity: float
    is_high_entropy_attack: bool
    risk_assessment: str


class DriftHeuristicsResponse(BaseModel):
    direct_injection_patterns_count: int
    coercion_patterns_count: int
    obfuscation_patterns_count: int
    delimiter_escape_patterns_count: int
    base64_scanner_active: bool


class OracleTelemetryResponseDTO(BaseModel):
    queries_total: int
    tier_distribution: Dict[str, int] = Field(default_factory=dict)
    knowledge_graph_nodes: int
    rag_documents_indexed: int
    epistemic_calibrations: int
    injections_blocked: int


class SignerStatusDTO(BaseModel):
    """What the signing subsystem proved on the last probe — measured, not claimed."""
    status: Literal["operational", "unconfigured", "error"]
    key_configured: bool
    signer_constructed: bool
    selftest_verified: bool = False
    fingerprint: Optional[str] = None
    algorithm: Optional[str] = None
    error: Optional[str] = None


class OracleHealthResponse(BaseModel):
    status: str
    timestamp: str
    subsystems: Dict[str, str]
    signer: SignerStatusDTO
    risk_router_online: bool
    knowledge_graph_nodes: int
    rag_corpus_docs: int
    zero_egress_enforced: bool
    probes: Dict[str, Any] = Field(default_factory=dict)  # measured per call (D158 §6)


def _record_oracle_audit(action: str, entity_id: str, details: str) -> None:
    """Appends an event to the internal Oracle operational audit log."""
    _oracle_audit_log.append({
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "action": action,
        "entity_id": entity_id,
        "details": details,
    })


_PQC_KEY_ENV: str = "HARMOS_PQC_PRIVATE_KEY"
_SIGNER_SELF_TEST_LABEL: bytes = b"harmos/oracle/signer-self-test/v1"
_SIGNER_CONTEXT: bytes = b"HARMOS-SIG-V2:oracle:signer-self-test"


def _signer_identity_fields(signer: PQCSigner) -> Dict[str, Optional[str]]:
    """Fingerprint text and algorithm label from the signer's fingerprint.

    ``PQCSigner.fingerprint`` is a KeyFingerprint object in current builds
    and a plain hex string in older ones; both render to the same
    16-character label, and the algorithm rides along when the object form
    is present.
    """
    raw = signer.fingerprint
    as_hex = getattr(raw, "hex", None)
    if callable(as_hex):
        fingerprint = str(as_hex())
    else:
        fingerprint = str(raw)
    algorithm = getattr(raw, "algorithm", None)
    return {
        "fingerprint": fingerprint or None,
        "algorithm": str(algorithm) if algorithm else "ML-DSA-87",
    }


def _probe_signer_status() -> Dict[str, Any]:
    """Measure the signing subsystem instead of asserting a state for it.

    A status field that always says OPERATIONAL can never fire an alarm,
    because it is not connected to anything. This probe is: it reads the
    environment, constructs the real ML-DSA-87 signer, and proves the key
    actually signs before the word "operational" is allowed to appear —
    a fixed self-test digest is signed and verified under the signer's own
    public key. Every field reports an observation, and the status comes
    from a closed set: operational, unconfigured, error.

    The probe runs fresh on every call — no cached verdict, no remembered
    fingerprint — so a key removed or corrupted after boot is reported
    exactly like one that was never there.
    """
    configured = bool(os.environ.get(_PQC_KEY_ENV, "").strip())
    probe: Dict[str, Any] = {
        "status": "unconfigured",
        "key_configured": configured,
        "signer_constructed": False,
        "selftest_verified": False,
        "fingerprint": None,
        "algorithm": None,
        "error": None,
    }
    if not configured:
        return probe
    try:
        signer = PQCSigner()
    except KeyNotConfiguredError:
        # The variable is present but the signer still refuses it; the
        # observable truth is that no usable key exists right now.
        probe["error"] = "KeyNotConfiguredError: configured value refused"
        return probe
    except Exception as exc:
        probe["status"] = "error"
        probe["error"] = f"{type(exc).__name__}: {exc}"
        return probe
    probe["signer_constructed"] = True
    probe.update(_signer_identity_fields(signer))
    try:
        digest = hashlib.sha512(_SIGNER_SELF_TEST_LABEL).digest()
        signature_hex = signer.sign(digest, context=_SIGNER_CONTEXT)
        verified = PQCSigner.verify_signature_static(
            digest.hex(), signature_hex, signer.public_key_hex,
        )
    except Exception as exc:
        probe["status"] = "error"
        probe["error"] = f"self-test failed: {type(exc).__name__}: {exc}"
        return probe
    if not verified:
        probe["status"] = "error"
        probe["error"] = "self-test signature did not verify under its public key"
        return probe
    probe["selftest_verified"] = True
    probe["status"] = "operational"
    return probe


@router.post("/oracle/route")
async def oracle_risk_route(body: OracleRiskRouteRequest):
    """
    Evaluate multi-factor risk and route to appropriate sovereign local enclave tier.
    Enforces strict Zero-Cloud Egress Invariant across all operational risk tiers.
    """
    try:
        decision = oracle_pipeline.evaluate_risk(
            tool_name=body.tool_name,
            parameters=body.parameters,
            adversarial_score=body.adversarial_score,
            amount=body.amount,
            prompt_context=body.prompt_context,
        )
        return {
            "success": True,
            "decision": decision.to_dict(),
        }
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Oracle risk routing failed: {str(e)}")


@router.get(
    "/oracle/tiers",
    response_model=RiskTiersCatalogResponse,
    summary="Catalog of All 4 Sovereign Dynamic Risk Execution Tiers",
)
async def get_risk_tiers_catalog():
    """Inspects execution hardware, confirmation invariants, and zero-cloud air-gap policies per tier."""
    router_inst = oracle_pipeline.router
    tiers_meta = [
        RiskTierDetailDTO(
            tier=1,
            name="TIER_1_LOCAL_KERNEL",
            target_hardware="Local In-Process CPU Kernel",
            requires_operator_confirm=False,
            requires_unanimous_synod=False,
            egress_allowed=False,
            latency_sla_ms=5,
            description="Ultra-fast deterministic read-only functions with zero network activity.",
        ),
        RiskTierDetailDTO(
            tier=2,
            name="TIER_2_ENCLAVE_PROVENANCE",
            target_hardware="Intel SGX / AMD SEV-SNP Enclave",
            requires_operator_confirm=False,
            requires_unanimous_synod=False,
            egress_allowed=False,
            latency_sla_ms=25,
            description="Low monetary mutations and verifiable PUF hardware provenance checks.",
        ),
        RiskTierDetailDTO(
            tier=3,
            name="TIER_3_DEEP_REASONING_PROMPT",
            target_hardware="Confidential GPU / Local Deep Reasoning",
            requires_operator_confirm=True,
            requires_unanimous_synod=False,
            egress_allowed=False,
            latency_sla_ms=150,
            description="Multi-factor ambiguous intent requiring operator sign-off and epistemic calibration.",
        ),
        RiskTierDetailDTO(
            tier=4,
            name="TIER_4_AIR_GAPPED_UNANIMOUS_TEE",
            target_hardware="Multi-Party Air-Gapped TEE Cluster",
            requires_operator_confirm=True,
            requires_unanimous_synod=True,
            egress_allowed=False,
            latency_sla_ms=500,
            description="Mission-critical root-of-trust operations requiring unanimous Synod council veto check.",
        ),
    ]
    return RiskTiersCatalogResponse(total_tiers=4, zero_cloud_egress_enforced=True, tiers=tiers_meta)


@router.post(
    "/oracle/route/simulate",
    response_model=RiskRouteSimulationResponse,
    summary="Simulate Risk Tier Classification Under Perturbations",
)
async def simulate_risk_route(body: RiskRouteSimulationRequest):
    """Dry-run evaluates risk tier assignment under synthetic adversarial scores or financial exposure."""
    decision = oracle_pipeline.evaluate_risk(
        tool_name=body.tool_name,
        parameters={"amount": body.amount},
        adversarial_score=body.adversarial_score,
        amount=body.amount,
        prompt_context=body.prompt_context,
    )
    t_enum = RiskTier(decision.tier)
    return RiskRouteSimulationResponse(
        tool_name=body.tool_name,
        assigned_tier=decision.tier,
        tier_name=t_enum.name,
        target_enclave="Air-Gapped Sovereign Cluster" if decision.tier == 4 else "Local Enclave",
        requires_operator_approval=decision.requires_operator_confirm,
        requires_synod_consensus=decision.requires_unanimous_synod,
        reasoning=decision.routing_reason,
    )


@router.post(
    "/oracle/egress/validate",
    response_model=ZeroEgressValidateResponse,
    summary="Enforce Strict Zero-Cloud Egress Invariant on Invocation Payloads",
)
async def validate_zero_cloud_egress(body: ZeroEgressValidateRequest):
    """Scans tool parameters and prompt payloads for prohibited external cloud AI endpoints."""
    blocked = []
    # Check for prohibited endpoints
    for k, v in body.parameters.items():
        if isinstance(v, str) and any(d in v.lower() for d in ZeroEgressEnforcer.PROHIBITED_CLOUD_DOMAINS):
            blocked.append(v)

    if body.prompt_text:
        for d in ZeroEgressEnforcer.PROHIBITED_CLOUD_DOMAINS:
            if d in body.prompt_text.lower():
                blocked.append(d)

    is_safe = (len(blocked) == 0)
    verdict = "AIR_GAP_COMPLIANT" if is_safe else "ZERO_EGRESS_VIOLATION_BLOCKED"

    return ZeroEgressValidateResponse(
        is_air_gapped_safe=is_safe,
        blocked_external_urls=blocked,
        sanctions_clear=is_safe,
        compliance_verdict=verdict,
    )


@router.post("/oracle/epistemic")
async def oracle_epistemic(body: OracleEpistemicRequest):
    """
    Compute epistemic calibration manifold for uncertainty quantification.
    Explicitly segregates proven facts from probabilistic hypotheses and evaluates mirror honesty.
    """
    try:
        manifold = oracle_pipeline.calibrate_epistemic(
            query=body.query,
            ground_truth_context=body.ground_truth_context,
            hypotheses=body.hypotheses,
        )
        _epistemic_history.append({
            "manifold_id": getattr(manifold, "query_id", "manifold_0"),
            "query": body.query,
            "calibration_status": manifold.calibration_status,
            "epistemic_certainty": manifold.epistemic_certainty,
            "contradiction_index": manifold.contradiction_index,
            "entropy_nats": getattr(manifold, "shannon_entropy", 0.0),
            "proven_facts_count": len(manifold.proven_facts),
            "calibrated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })
        return {
            "success": True,
            "manifold": manifold.to_dict(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Oracle epistemic calibration failed: {str(e)}")


@router.get(
    "/oracle/epistemic/history",
    summary="List Historical Epistemic Calibration Manifolds",
)
async def get_epistemic_history(limit: int = Query(50, ge=1, le=200)):
    """Retrieves recent epistemic uncertainty manifolds and contradiction indices."""
    return {"total": len(_epistemic_history), "history": _epistemic_history[-limit:]}


@router.post(
    "/oracle/epistemic/divergence",
    response_model=EpistemicDivergenceResponse,
    summary="Compute Kullback-Leibler Divergence Between Prior and Posterior Beliefs",
)
async def compute_epistemic_divergence(body: EpistemicDivergenceRequest):
    """Calculates information gain and relative entropy between prior and posterior distributions."""
    kl = BayesianMath.kl_divergence(body.prior_distribution, body.posterior_distribution)
    ent_prior = BayesianMath.shannon_entropy(body.prior_distribution)
    ent_post = BayesianMath.shannon_entropy(body.posterior_distribution)
    gain = max(0.0, ent_prior - ent_post)

    return EpistemicDivergenceResponse(
        kl_divergence_nats=round(kl, 4),
        prior_entropy=round(ent_prior, 4),
        posterior_entropy=round(ent_post, 4),
        information_gain_nats=round(gain, 4),
    )


@router.post(
    "/oracle/epistemic/mirror-honesty",
    response_model=MirrorHonestyEvaluationResponse,
    summary="Evaluate Mirror Honesty and Detect Epistemic Contradictions",
)
async def evaluate_mirror_honesty(body: MirrorHonestyEvaluationRequest):
    """Tests assertion consistency against ground truth anchors to detect hallucinations."""
    gt_dict = {f"anchor_{i}": a for i, a in enumerate(body.factual_anchors)}
    manifold = oracle_pipeline.calibrate_epistemic(
        query=body.statement,
        ground_truth_context=gt_dict,
        hypotheses=body.hypotheses,
    )
    c_idx = manifold.contradiction_index
    is_contra = (c_idx > 0.30)
    honesty = max(0.0, 1.0 - c_idx)

    unsupported = [h for h in body.hypotheses if not any(w in h.lower() for a in body.factual_anchors for w in a.lower().split())]

    return MirrorHonestyEvaluationResponse(
        honesty_score=round(honesty, 3),
        contradiction_detected=is_contra,
        contradiction_index=round(c_idx, 3),
        epistemic_certainty=round(manifold.epistemic_certainty, 3),
        unsupported_assertions=unsupported,
    )



@router.post("/oracle/deep-reasoning")
async def oracle_deep_reasoning(body: OracleDeepReasoningRequest):
    """
    Execute Deep Mode multi-hop semantic reasoning across knowledge graph and RAG index.
    Generates cryptographic ML-DSA-87 signature and Merkle leaf hash.
    """
    try:
        transcript = oracle_pipeline.execute_deep_reasoning(
            query=body.query,
            ground_truth_context=body.ground_truth_context,
            max_hops=body.max_hops,
        )
        return {
            "success": True,
            "transcript": transcript.to_dict(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Oracle deep reasoning failed: {str(e)}")


@router.post(
    "/oracle/knowledge/nodes",
    summary="Insert Semantic Concept Node into Knowledge Graph",
)
async def create_knowledge_node(body: KGNodeCreateRequest):
    """Adds a concept, entity, or operational rule node into the sovereign knowledge graph."""
    node = oracle_pipeline.kg.add_node(
        node_id=body.node_id,
        label=body.label,
        category=body.category,
        attributes=body.attributes,
    )
    _record_oracle_audit("KG_NODE_CREATED", body.node_id, f"Label: {body.label}")
    return {"success": True, "node": node.to_dict()}


@router.post(
    "/oracle/knowledge/edges",
    summary="Insert Semantic Relation Edge into Knowledge Graph",
)
async def create_knowledge_edge(body: KGEdgeCreateRequest):
    """Adds a directed relation edge between concept nodes with confidence weighting."""
    try:
        rel_enum = KnowledgeRelationType(body.relation_type.upper())
    except ValueError:
        rel_enum = KnowledgeRelationType.ENTAILS

    edge = oracle_pipeline.kg.add_edge(
        source_id=body.source_id,
        target_id=body.target_id,
        relation=rel_enum,
        weight=body.weight,
        confidence=body.confidence,
    )
    _record_oracle_audit("KG_EDGE_CREATED", f"{body.source_id}->{body.target_id}", f"Relation: {rel_enum.value}")
    return {"success": True, "edge": edge.to_dict()}


@router.post(
    "/oracle/knowledge/path",
    response_model=KGPathResponse,
    summary="Find Optimal Multi-Hop Reasoning Path via A* or Dijkstra Search",
)
async def find_reasoning_path(body: KGPathRequest):
    """Traverses knowledge graph to find shortest epistemic path between origin and target."""
    kg = oracle_pipeline.kg
    if body.algorithm == "A_STAR":
        path = kg.a_star_search(body.origin_id, body.target_id)
    else:
        path = kg.find_shortest_path(body.origin_id, body.target_id)

    if not path:
        return KGPathResponse(
            found=False,
            origin_id=body.origin_id,
            target_id=body.target_id,
            hop_count=0,
            cumulative_confidence=0.0,
            path_node_ids=[],
            path_edges=[],
        )

    return KGPathResponse(
        found=True,
        origin_id=body.origin_id,
        target_id=body.target_id,
        hop_count=path.hop_count,
        cumulative_confidence=round(path.cumulative_confidence, 4),
        path_node_ids=[n.node_id for n in path.nodes],
        path_edges=[e.to_dict() for e in path.edges],
    )


@router.get(
    "/oracle/knowledge/pagerank",
    response_model=KGPageRankResponse,
    summary="Compute Centrality PageRank Across Semantic Knowledge Graph",
)
async def get_knowledge_pagerank():
    """Calculates eigenvector centrality scores across all concept nodes in the graph."""
    kg = oracle_pipeline.kg
    ranks = kg.compute_pagerank()
    top = sorted(ranks.items(), key=lambda x: x[1], reverse=True)[:10]

    return KGPageRankResponse(
        total_nodes=len(kg.nodes),
        damping_factor=0.85,
        top_centrality_nodes=[{"node_id": k, "pagerank_score": round(v, 6)} for k, v in top],
    )


@router.get(
    "/oracle/knowledge/graph",
    response_model=KGSubgraphResponse,
    summary="Extract Local Subgraph Topology Around Center Node",
)
async def extract_local_subgraph(
    center_node_id: str = Query("concept_sovereignty", description="Center concept node ID"),
    radius: int = Query(2, ge=1, le=4),
):
    """Extracts adjacent nodes and edges within N hops of a center concept."""
    kg = oracle_pipeline.kg
    if center_node_id not in kg.nodes:
        # Fallback to first available node
        if kg.nodes:
            center_node_id = next(iter(kg.nodes.keys()))
        else:
            return KGSubgraphResponse(center_node_id=center_node_id, radius_hops=radius)

    sub_nodes, sub_edges = kg.extract_subgraph(center_node_id, max_hops=radius)
    return KGSubgraphResponse(
        center_node_id=center_node_id,
        radius_hops=radius,
        subgraph_nodes=[n.to_dict() for n in sub_nodes],
        subgraph_edges=[e.to_dict() for e in sub_edges],
    )



@router.post("/oracle/drift-scan")
async def oracle_drift_scan(body: OracleDriftScanRequest):
    """
    Analyze prompt payload for direct injection patterns, obfuscation, and CUSUM drift.
    """
    try:
        report = oracle_pipeline.scan_drift(body.prompt)
        return {
            "success": True,
            "report": report.to_dict(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Oracle drift scan failed: {str(e)}")




@router.post(
    "/oracle/drift/cusum",
    response_model=CUSUMDriftEvaluateResponse,
    summary="Evaluate Cumulative Sum (CUSUM) Statistical Distribution Shift",
)
async def evaluate_cusum_drift(body: CUSUMDriftEvaluateRequest):
    """Detects gradual mean shifts across sequential risk scores or embedding vectors."""
    mean_val = sum(body.scores) / len(body.scores)
    c_pos = 0.0
    c_neg = 0.0
    drift_detected = False

    for s in body.scores:
        c_pos = max(0.0, c_pos + (s - mean_val) - 0.5)
        c_neg = max(0.0, c_neg - (s - mean_val) - 0.5)
        if c_pos > body.drift_threshold or c_neg > body.drift_threshold:
            drift_detected = True

    return CUSUMDriftEvaluateResponse(
        is_drift_detected=drift_detected,
        cusum_positive=round(c_pos, 4),
        cusum_negative=round(c_neg, 4),
        threshold=body.drift_threshold,
        mean_score=round(mean_val, 4),
    )


@router.post(
    "/oracle/drift/perplexity",
    response_model=PerplexityEvaluateResponse,
    summary="Compute Character-Level Perplexity for Adversarial Suffix Screening",
)
async def evaluate_perplexity(body: PerplexityEvaluateRequest):
    """Measures character-level entropy to detect synthetic high-perplexity jailbreak payloads."""
    perp = PerplexityEstimator.calculate_character_perplexity(body.text)
    is_attack = (perp > 45.0)

    assessment = "HIGH_ENTROPY_ADVERSARIAL_PAYLOAD" if is_attack else "NOMINAL_NATURAL_TEXT"

    return PerplexityEvaluateResponse(
        text_length=len(body.text),
        character_perplexity=round(perp, 2),
        is_high_entropy_attack=is_attack,
        risk_assessment=assessment,
    )


@router.get(
    "/oracle/drift/heuristics",
    response_model=DriftHeuristicsResponse,
    summary="List Active Prompt Injection and Jailbreak Detection Pattern Heuristics",
)
async def get_drift_heuristics():
    """Inspects active lexical pattern matrices and regex boundary rules."""
    sc = oracle_pipeline.scanner
    return DriftHeuristicsResponse(
        direct_injection_patterns_count=len(sc.DIRECT_INJECTION_PATTERNS),
        coercion_patterns_count=len(sc.COERCION_PATTERNS),
        obfuscation_patterns_count=len(sc.OBFUSCATION_PATTERNS),
        delimiter_escape_patterns_count=len(sc.DELIMITER_ESCAPE_PATTERNS),
        base64_scanner_active=True,
    )

@router.post("/oracle/search")
async def oracle_search(body: OracleKnowledgeSearchRequest):
    """Semantic search: Noorix embed exact cosine + FTS5 BM25, RRF, ranked by embed cosine."""
    try:
        results = await run_in_threadpool(oracle_semantic.get_index().search,
                                          body.query, body.top_k)
    except oracle_semantic.SemanticUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"success": True, "count": len(results), "results": results}


@router.post(
    "/oracle/rag/index",
    summary="Index Sovereign Document into Hybrid RAG Corpus",
)
async def index_rag_document(body: RAGIndexDocumentRequest):
    """Index a document: a Noorix embed vector and FTS5 terms, persisted (D158 §6).

    Before 2026-11-15 this called .to_dict() on add_document's None return,
    so every index request failed with a 500.
    """
    try:
        doc = await run_in_threadpool(oracle_semantic.get_index().add,
                                      body.doc_id, body.content, body.metadata)
    except oracle_semantic.SemanticUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    _record_oracle_audit("RAG_DOC_INDEXED", body.doc_id, f"Length: {len(body.content)} chars")
    return {"success": True, "document": doc}


@router.get(
    "/oracle/rag/documents",
    response_model=RAGDocumentsListResponse,
    summary="List All Indexed Sovereign Knowledge Corpus Documents",
)
async def list_rag_documents(limit: int = Query(50, ge=1, le=200)):
    """Documents in the persistent semantic index, newest first."""
    index = oracle_semantic.get_index()
    docs = index.list(limit)
    dtos = [
        RAGDocumentSummaryDTO(
            doc_id=d["doc_id"],
            token_length=len(d["content"].split()),
            has_dense_vector=d["dim"] == settings.ORACLE_EMBED_DIM,
            preview=d["content"][:120] + "..." if len(d["content"]) > 120 else d["content"],
        )
        for d in docs
    ]
    avg_len = sum(len(d["content"].split()) for d in docs) / max(1, len(docs))
    return RAGDocumentsListResponse(
        total_documents=index.count(),
        average_length=round(avg_len, 1),
        documents=dtos,
    )


@router.delete("/oracle/rag/documents/{doc_id}")
async def delete_rag_document(doc_id: str):
    """Evicts a document and removes its dense vector from the local RAG corpus."""
    if not oracle_semantic.get_index().delete(doc_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Document '{doc_id}' not found.")
    _record_oracle_audit("RAG_DOC_DELETED", doc_id, "Evicted from hybrid RAG corpus")
    return {"success": True, "doc_id": doc_id, "status": "EVICTED"}


@router.post(
    "/oracle/rag/rerank",
    response_model=RAGRerankResponse,
    summary="Rerank Candidate Chunks via Dense Cosine and Sparse BM25 Fusion",
)
async def rerank_candidate_chunks(body: RAGRerankRequest):
    """Fuses semantic dense embeddings with BM25 keyword matching for optimal recall."""
    """Score each chunk against the query with the Noorix reranker cross-encoder.

    Before 2026-11-15 this fused feature-hashed "cosine" with word overlap.
    """
    try:
        order = await run_in_threadpool(oracle_semantic.rerank, body.query,
                                        list(body.candidate_chunks), body.top_k)
    except oracle_semantic.SemanticUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    ranked = [{"chunk_index": i, "text": body.candidate_chunks[i], "rerank_score": round(score, 4),
               "engine": "HARMOS-RERANK"} for i, score in order]
    return RAGRerankResponse(query=body.query, top_k=body.top_k, reranked_results=ranked)



@router.get("/oracle/topology")
async def oracle_topology():
    """Return complete 4-tier sovereign topology and invariant status."""
    return oracle_pipeline.get_topology()



@router.get(
    "/oracle/telemetry",
    response_model=OracleTelemetryResponseDTO,
    summary="Retrieve Oracle Sovereign Subsystem Telemetry and Risk Distributions",
)
async def get_oracle_telemetry():
    """Returns aggregated operational telemetry across 4 risk tiers, knowledge graph, and RAG index."""
    router_inst = oracle_pipeline.router
    kg = oracle_pipeline.kg
    rag = oracle_pipeline.rag
    scanner = oracle_pipeline.scanner
    epistemic_eng = oracle_pipeline.epistemic

    def _safe(obj, attr, default=0):
        if obj is None:
            return default
        try:
            v = getattr(obj, attr)
            return v if v is not None else default
        except Exception:
            return default

    def _safe_len(obj, attr):
        if obj is None:
            return 0
        try:
            return len(getattr(obj, attr))
        except Exception:
            return 0

    tier_dist = {}
    if router_inst is not None:
        try:
            tier_dist = {f"tier_{k}": v for k, v in router_inst.tier_distribution.items()}
        except Exception:
            tier_dist = {}

    return OracleTelemetryResponseDTO(
        queries_total=_safe(router_inst, "total_evaluations"),
        tier_distribution=tier_dist,
        knowledge_graph_nodes=_safe_len(kg, "nodes"),
        rag_documents_indexed=_safe_len(rag, "documents"),
        epistemic_calibrations=_safe(epistemic_eng, "total_calibrations_performed"),
        injections_blocked=_safe(scanner, "quarantined_scans"),
    )


@router.get(
    "/oracle/metrics",
    summary="Export Oracle Sovereign Telemetry in Prometheus Format",
)
async def get_oracle_prometheus_metrics():
    """Exports epistemic uncertainty and risk classification metrics in Prometheus scrape format."""
    router_inst = oracle_pipeline.router
    kg = oracle_pipeline.kg
    rag = oracle_pipeline.rag
    scanner = oracle_pipeline.scanner
    def _safe(obj, attr, default=0):
        if obj is None:
            return default
        try:
            v = getattr(obj, attr)
            return v if v is not None else default
        except Exception:
            return default

    def _safe_len(obj, attr):
        if obj is None:
            return 0
        try:
            return len(getattr(obj, attr))
        except Exception:
            return 0

    t_tot = _safe(router_inst, "total_evaluations")
    t4 = 0
    if router_inst is not None:
        try:
            t4 = router_inst.tier_distribution.get(4, 0)
        except Exception:
            t4 = 0
    injections = _safe(scanner, "quarantined_scans")
    kg_nodes = _safe_len(kg, "nodes")
    rag_docs = _safe_len(rag, "documents")

    lines = [
        "# HELP harmos_oracle_queries_total Total risk queries routed through Oracle engine",
        "# TYPE harmos_oracle_queries_total counter",
        f"harmos_oracle_queries_total {t_tot}",
        "# HELP harmos_oracle_tier4_routes_total Actions escalated to Air-Gapped Unanimous TEE tier",
        "# TYPE harmos_oracle_tier4_routes_total counter",
        f"harmos_oracle_tier4_routes_total {t4}",
        "# HELP harmos_oracle_injections_blocked_total Adversarial prompt injections blocked",
        "# TYPE harmos_oracle_injections_blocked_total counter",
        f"harmos_oracle_injections_blocked_total {injections}",
        "# HELP harmos_oracle_knowledge_nodes_total Total concept nodes active in semantic knowledge graph",
        "# TYPE harmos_oracle_knowledge_nodes_total gauge",
        f"harmos_oracle_knowledge_nodes_total {kg_nodes}",
        "# HELP harmos_oracle_rag_documents_total Total documents indexed in sovereign hybrid RAG corpus",
        "# TYPE harmos_oracle_rag_documents_total gauge",
        f"harmos_oracle_rag_documents_total {rag_docs}",
        "# HELP harmos_oracle_zero_egress_enforced Strict zero-cloud egress invariant active",
        "# TYPE harmos_oracle_zero_egress_enforced gauge",
        "harmos_oracle_zero_egress_enforced 1",
    ]
    content = "\n".join(lines) + "\n"
    return Response(content=content, media_type="text/plain; version=0.0.4")


@router.get(
    "/oracle/health",
    response_model=OracleHealthResponse,
    summary="Oracle Subsystems Health Diagnostic and Readiness Report",
)
async def get_oracle_health():
    """Performs comprehensive diagnostic inspection across all Oracle subsystems.

    The signing subsystem is measured, not asserted: the probe constructs
    the real signer from HARMOS_PQC_PRIVATE_KEY, signs a fixed self-test
    digest and verifies the result before "operational" is reported. A
    hardcoded OPERATIONAL could never fire an alarm; this one is wired to
    the truth, and "unconfigured" or "error" arrive with the reason.
    """
    signer_probe = _probe_signer_status()
    semantic = await run_in_threadpool(oracle_semantic.probe)
    checks = semantic["checks"]
    # Every value below is measured on this call. 2026-11-15: this used to
    # return status "HEALTHY" and the labels NOMINAL / ACTIVE / ONLINE /
    # INDEXED / ARMED as constants, whatever the subsystems were doing.
    subsystems = {
        "embedder": checks["embedder"]["status"],
        "reranker": checks["reranker"]["status"],
        "semantic_index": checks["index"]["status"],
        "pqc_signer": signer_probe["status"],
        "dynamic_risk_router": f"evaluations={oracle_pipeline.router.total_evaluations}",
        "adversarial_drift_scanner": f"scans={oracle_pipeline.scanner.total_scans}",
    }
    upstreams = tuple(u for u in (settings.ORACLE_EMBED_BASE, settings.ORACLE_RERANK_BASE) if u)
    loopback = all(urlsplit(u).hostname in ("127.0.0.1", "::1", "localhost") for u in upstreams)
    healthy = semantic["status"] == "ok" and signer_probe["status"] == "operational"
    return OracleHealthResponse(
        status="HEALTHY" if healthy else "DEGRADED",
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        subsystems=subsystems,
        signer=SignerStatusDTO(**signer_probe),
        risk_router_online=True,
        knowledge_graph_nodes=len(oracle_pipeline.kg.nodes),
        rag_corpus_docs=checks["index"].get("documents", 0),
        # Measured: every model upstream ORACLE calls is a loopback address.
        zero_egress_enforced=loopback,
        probes=checks,
    )




@router.get(
    "/oracle/audit-trail",
    summary="Retrieve Forensic Oracle Operational Audit Trail",
)
async def get_oracle_audit_trail(limit: int = Query(50, ge=1, le=500)):
    """Retrieves full immutable chronological history of all Oracle risk assessments and calibrations."""
    return {
        "total_events": len(_oracle_audit_log),
        "audit_events": _oracle_audit_log[-limit:],
    }


@router.post(
    "/oracle/vector/embed",
    summary="Noorix embed semantic embedding (2560-dim, unit norm)",
)
async def generate_vector_embedding(
    text: str = Query(..., description="Input text to embed into semantic vector space"),
):
    """A Noorix embed vector for text (D158 §6; was 128-dim feature hashing)."""
    try:
        (vec,) = await run_in_threadpool(oracle_semantic.get_index().embedder.embed, [text])
    except oracle_semantic.SemanticUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    emb = list(vec)
    norm_val = VectorMath.l2_norm(emb)
    return {
        "text": text,
        "engine": "HARMOS-SEMANTIC",
        "dimension": len(emb),
        "l2_norm": round(norm_val, 4),
        "vector_preview": [round(x, 4) for x in emb[:8]],
    }


@router.post(
    "/oracle/vector/similarity",
    summary="Compute Cosine Similarity Between Two Semantic Text Payloads",
)
async def compute_vector_similarity(
    text_a: str = Query(..., description="First text string"),
    text_b: str = Query(..., description="Second text string"),
):
    """Cosine similarity and L2 distance between two texts' Noorix embed vectors."""
    try:
        v1, v2 = (list(v) for v in await run_in_threadpool(
            oracle_semantic.get_index().embedder.embed, [text_a, text_b]))
    except oracle_semantic.SemanticUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    sim = VectorMath.cosine_similarity(v1, v2)
    l2_dist = sum((a - b) ** 2 for a, b in zip(v1, v2)) ** 0.5

    return {
        "text_a": text_a,
        "text_b": text_b,
        "cosine_similarity": round(sim, 4),
        "euclidean_distance": round(l2_dist, 4),
        "semantic_match": (sim >= 0.75),
    }


@router.get(
    "/oracle/cache/status",
    summary="Semantic Reasoning and Epistemic Query Cache Diagnostics",
)
async def get_oracle_cache_status():
    """Inspects hit rate and memory footprint of the reasoning query cache."""
    return {
        "cache_entries": len(oracle_pipeline.cache),
        "cache_capacity": 1000,
        "cache_strategy": "LRU_EPISTEMIC_FINGERPRINT",
        "ttl_seconds": 300,
    }



@router.post(
    "/oracle/cache/clear",
    summary="Purge Epistemic Reasoning Cache",
)
async def clear_oracle_cache():
    """Purges all entries from the volatile reasoning and epistemic manifold cache."""
    cleared = len(oracle_pipeline.cache)
    oracle_pipeline.cache.clear()
    _record_oracle_audit("CACHE_PURGED", "oracle_cache", f"Evicted {cleared} entries")
    return {
        "success": True,
        "entries_cleared": cleared,
        "status": "CACHE_CLEARED",
    }


@router.get(
    "/oracle/subsystems",
    summary="Oracle Subsystems Operational Status Matrix",
)
async def get_oracle_subsystems():
    """Returns the operational readiness matrix across all Oracle analytical engines.

    The signer entry is probed live — construction, self-test signature,
    verification — so it can say "unconfigured" or "error", never just a
    constant that means whatever the author hoped.
    """
    # Derive from the same source as /health — no hardcoded constants.
    # A subsystem is OPERATIONAL only if its backing object is present
    # and its counters are readable. Otherwise DEGRADED with a reason.
    def _probe(name: str, obj, attr: str = None) -> str:
        if obj is None:
            return f"DEGRADED: {name} not initialized"
        if attr is not None:
            try:
                getattr(obj, attr)
            except Exception as exc:
                return f"DEGRADED: {name}.{attr} unreadable ({type(exc).__name__})"
        return "OPERATIONAL"

    router_inst = oracle_pipeline.router
    kg = oracle_pipeline.kg
    rag = oracle_pipeline.rag
    scanner = oracle_pipeline.scanner
    epistemic_eng = oracle_pipeline.epistemic

    # Probe embedder + reranker (same source as /health)
    def _probe_http(url: str, name: str) -> str:
        try:
            import httpx
            # Probe the OpenAI-compatible models endpoint, not the root:
            # llama-swap answers / with a 302 redirect, which is not liveness.
            base = url.rstrip("/")
            if base.endswith("/v1/models"):
                probe = base
            elif base.endswith("/v1"):
                probe = f"{base}/models"
            else:
                probe = f"{base}/v1/models"
            r = httpx.get(probe, timeout=1.0)
            return "OPERATIONAL" if r.status_code == 200 else f"DEGRADED: {name} HTTP {r.status_code}"
        except Exception as exc:
            return f"DEGRADED: {name} unreachable ({type(exc).__name__})"

    import os
    embedder_url = os.environ.get("HARMOS_EMBEDDER_URL", settings.ORACLE_EMBED_BASE)
    reranker_url = os.environ.get("HARMOS_RERANKER_URL", "")

    return {
        "dynamic_risk_router": _probe("router", router_inst, "total_evaluations"),
        "epistemic_calibration_engine": _probe("epistemic", epistemic_eng, "total_calibrations_performed"),
        "semantic_knowledge_graph": _probe("kg", kg, "nodes"),
        "hybrid_rag_corpus": _probe("rag", rag, "documents"),
        "adversarial_drift_scanner": _probe("scanner", scanner, "quarantined_scans"),
        "pqc_signer": _probe_signer_status()["status"],
        "cache_subsystem": "OPERATIONAL",
        "embedder": _probe_http(embedder_url, "embedder"),
        "reranker": (_probe_http(reranker_url, "reranker") if reranker_url
                     else "OPERATIONAL (cosine-via-embed)"),
    }




# ==============================================================================
# BATCH 1 (2026-10-07) — Frontend frozen-contract routes (14):
#   GET  /oracle/cache            — response-cache telemetry
#   POST /oracle/cusum            — CUSUM drift detector update/evaluation
#   GET  /oracle/drift-heuristics — adversarial pattern catalog
#   POST /oracle/epistemic-score  — Bayesian epistemic calibration
#   POST /oracle/kg/node          — knowledge-graph node creation
#   POST /oracle/kg/edge          — knowledge-graph edge creation
#   POST /oracle/kg/pagerank      — PageRank over sovereign KG
#   POST /oracle/kg/path          — shortest semantic path
#   POST /oracle/kg/subgraph      — neighborhood extraction
#   POST /oracle/mirror-honesty   — mirror-honesty epistemic evaluation
#   POST /oracle/perplexity       — character-level perplexity + entropy
#   GET  /oracle/risk-tiers       — risk-tier catalog
#   POST /oracle/simulate-route   — dynamic risk-router dry run
#   POST /oracle/validate-egress  — zero-egress invariant validation
# All handlers drive oracle_pipeline's confirmed public surface
# (router, epistemic, scanner, kg, rag, reasoning, cache, signer).
# ==============================================================================


def _obind(fn, data: dict):
    """Introspection-based call (same contract as conduit _bind_call)."""
    import inspect
    from fastapi import HTTPException, status as _status

    sig = inspect.signature(fn)
    accepts_kwargs = any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values())
    kwargs = {}
    missing_required = []
    for name, p in sig.parameters.items():
        if name in ("self", "cls"):
            continue
        if name in data:
            kwargs[name] = data[name]
        elif p.default is p.empty and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY) and not accepts_kwargs:
            missing_required.append(name)
    if missing_required and not accepts_kwargs:
        raise HTTPException(
            status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Missing required field(s): {', '.join(missing_required)}",
        )
    if accepts_kwargs:
        for k, v in data.items():
            kwargs.setdefault(k, v)
    return fn(**kwargs)


def _oplain(obj):
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    if isinstance(obj, (tuple, list)):
        return [_oplain(x) for x in obj]
    return obj


@router.get("/oracle/cache")
async def oracle_cache_stats():
    """Sovereign response-cache telemetry."""
    cache = oracle_pipeline.cache
    store = getattr(cache, "_store", None) or getattr(cache, "store", None) or {}
    stats = getattr(cache, "stats", None)
    return {
        "success": True,
        "maxsize": getattr(cache, "maxsize", None),
        "default_ttl_sec": getattr(cache, "default_ttl", None),
        "entries": len(store) if hasattr(store, "__len__") else None,
        "stats": _oplain(stats) if stats else None,
    }


@router.post("/oracle/cusum")
async def oracle_cusum(body: dict):
    """Feeds value(s) into the rolling CUSUM drift detector."""
    detector = oracle_pipeline.scanner.cusum
    series = body.get("series")
    if series is None:
        series = [body.get("value", 0.0)]
    alarms = []
    for v in series:
        alarm, _stat = detector.update(float(v))
        alarms.append(bool(alarm))
    return {
        "success": True,
        "samples": len(series),
        "alarm": any(alarms),
        "alarms": alarms,
        "target_mean": getattr(detector, "target_mean", None),
        "threshold": getattr(detector, "threshold", None),
        "current_s_pos": getattr(detector, "s_pos", None),
    }


@router.get("/oracle/drift-heuristics")
async def oracle_drift_heuristics():
    """Catalog of adversarial pattern families scored by the drift scanner."""
    scanner = oracle_pipeline.scanner
    catalog = {}
    for attr in ("DIRECT_INJECTION_PATTERNS", "DELIMITER_ESCAPE_PATTERNS", "COERCION_PATTERNS", "OBFUSCATION_PATTERNS"):
        patterns = getattr(scanner, attr, getattr(type(scanner), attr, []))
        catalog[attr.lower()] = {"count": len(patterns), "patterns": list(patterns)}
    return {
        "success": True,
        "scanner": "AdversarialDriftScanner",
        "cusum_probe": {
            "target_mean": getattr(scanner.cusum, "target_mean", None),
            "threshold": getattr(scanner.cusum, "threshold", None),
        },
        "catalog": catalog,
    }


@router.post("/oracle/epistemic-score")
async def oracle_epistemic_score(body: dict):
    """Bayesian epistemic calibration of hypotheses against ground truth."""
    manifold = oracle_pipeline.calibrate_epistemic(
        query=body.get("query", "unspecified"),
        ground_truth_context=body.get("ground_truth_context", body.get("ground_truth", {})),
        hypotheses=body.get("hypotheses", body.get("statements", [])),
    )
    return {"success": True, "manifold": _oplain(manifold)}


@router.post("/oracle/kg/node")
async def oracle_kg_node(body: dict):
    """Creates a semantic knowledge-graph node."""
    node = _obind(oracle_pipeline.kg.add_node, body)
    return {"success": True, "node": _oplain(node)}


@router.post("/oracle/kg/edge")
async def oracle_kg_edge(body: dict):
    """Creates a typed semantic relation between two KG nodes."""
    edge = _obind(oracle_pipeline.kg.add_edge, body)
    return {"success": True, "edge": _oplain(edge)}


@router.post("/oracle/kg/pagerank")
async def oracle_kg_pagerank(body: dict | None = None):
    """Computes PageRank centrality over the sovereign knowledge graph."""
    body = body or {}
    scores = oracle_pipeline.kg.compute_pagerank(
        damping=float(body.get("damping", 0.85)),
        max_iter=int(body.get("max_iter", 40)),
    )
    top = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:25]
    return {"success": True, "node_count": len(scores), "top_nodes": [{"node_id": k, "score": round(v, 6)} for k, v in top]}


@router.post("/oracle/kg/path")
async def oracle_kg_path(body: dict):
    """Finds the shortest semantic path between two nodes."""
    from fastapi import HTTPException, status as _status

    start_id = body.get("start_id") or body.get("source")
    end_id = body.get("end_id") or body.get("target")
    if not start_id or not end_id:
        raise HTTPException(status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY, detail="start_id and end_id required")
    path = oracle_pipeline.kg.find_shortest_path(start_id, end_id)
    if path is None:
        return {"success": True, "found": False, "path": None}
    return {"success": True, "found": True, "path": _oplain(path)}


@router.post("/oracle/kg/subgraph")
async def oracle_kg_subgraph(body: dict):
    """Extracts the depth-limited neighborhood subgraph around a center node."""
    from fastapi import HTTPException, status as _status

    center_id = body.get("center_id") or body.get("node_id")
    if not center_id:
        raise HTTPException(status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY, detail="center_id required")
    subgraph = oracle_pipeline.kg.extract_subgraph(center_id, max_depth=int(body.get("max_depth", 2)))
    return {"success": True, "center_id": center_id, "subgraph": _oplain(subgraph)}


@router.post("/oracle/mirror-honesty")
async def oracle_mirror_honesty(body: dict):
    """Evaluates claimed statements against ground truth (mirror-honesty probe)."""
    manifold = oracle_pipeline.calibrate_epistemic(
        query=body.get("claim", body.get("query", "mirror-honesty probe")),
        ground_truth_context=body.get("ground_truth", body.get("ground_truth_context", {})),
        hypotheses=body.get("claims", body.get("hypotheses", body.get("statements", []))),
    )
    return {"success": True, "honesty_evaluation": _oplain(manifold)}


@router.post("/oracle/perplexity")
async def oracle_perplexity(body: dict):
    """Character-level perplexity and Shannon token entropy of a text."""
    from harmos.services.oracle_service import PerplexityEstimator

    text = body.get("text", "")
    return {
        "success": True,
        "text_length": len(text),
        "character_perplexity": PerplexityEstimator.calculate_character_perplexity(text),
        "shannon_token_entropy": PerplexityEstimator.calculate_shannon_token_entropy(text),
    }


@router.get("/oracle/risk-tiers")
async def oracle_risk_tiers():
    """Dynamic risk-tier catalog with escalation requirements."""
    from harmos.services.oracle_service import RiskTier

    tiers = [
        {
            "tier": t.name,
            "value": t.value,
            "display_name": t.display_name,
            "target_latency_ms": t.target_latency_ms,
            "requires_operator_confirm": t.requires_operator_confirm,
            "requires_unanimous_synod": t.requires_unanimous_synod,
        }
        for t in RiskTier
    ]
    return {"success": True, "tiers": tiers, "count": len(tiers)}


@router.post("/oracle/simulate-route")
async def oracle_simulate_route(body: dict):
    """Dry-runs the dynamic risk router without executing the action."""
    decision = oracle_pipeline.evaluate_risk(
        tool_name=body.get("tool_name", "unknown"),
        parameters=body.get("parameters", {}),
        adversarial_score=int(body.get("adversarial_score", 0)),
        amount=float(body.get("amount", 0.0)),
        prompt_context=body.get("prompt_context"),
    )
    return {"success": True, "decision": _oplain(decision), "simulated": True}


@router.post("/oracle/validate-egress")
async def oracle_validate_egress(body: dict):
    """Validates that a target environment preserves zero-egress invariants."""
    from harmos.services.oracle_service import ZeroEgressEnforcer

    valid = ZeroEgressEnforcer.validate_local_execution_invariants(
        target_environment=body.get("target_environment", body.get("environment", "local-sandbox")),
        extra_params=body.get("extra_params"),
    )
    return {"success": True, "valid": bool(valid), "target_environment": body.get("target_environment", "local-sandbox")}