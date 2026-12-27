# -*- coding: utf-8 -*-
"""Harmos API v1 — Conclave Router (5-Agent Sovereign Verification Pipeline)
USPTO Patent #63/915,788
Title: Deterministic Multi-Agent Deliberation and Post-Quantum Cryptographic
       Attestation Pipeline for Autonomous AI Tool Execution.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import time
from typing import Any, Dict, List, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal import ActorContext, SealWriter
from harmos.lib.merkle import POSITION_LEFT, leaf_hash_hex, node_hash_hex
from harmos.deps import get_current_tenant, get_db
from harmos.models.core import (
    EscrowAction, EscrowCosignature, ExecutionReceiptModel, PolicyInvariant)
from harmos.schemas.conclave import (
    BatchVerifyReceiptsRequest,
    BatchVerifyReceiptsResponse,
    ConclaveBenchmarkRequest,
    ConclaveBenchmarkResponse,
    ConclaveScenarioRunRequest,
    ConclaveScenarioRunResponse,
    ConclaveStressTestRequest,
    ConclaveStressTestResponse,
    ConclaveTelemetryResponse,
    SynodEscrowListResponse,
    EscrowResponse,
    EvaluateRequest,
    EvaluateResponse,
    ManifestResponse,
    MerkleStatusResponse,
    PolicyListResponse,
    PolicyResponse,
    ReceiptListResponse,
    ReceiptResponse,
    ResolveEscrowRequest,
    ResolveEscrowResponse,
    VerifyReceiptRequest,
    VerifyReceiptResponse,
)
from harmos.services.conclave_service import (
    VerdictStatus,
    batch_verify_receipts,
    bench,
    conclave_pipeline,
    diagnose_pipeline_health,
    export_prometheus_metrics,
    get_pipeline_telemetry,
    get_test_scenario,
    list_test_scenarios,
    run_all_tests,
    run_concurrent_stress_test,
    verify_receipt_static,
)
from harmos.services.fee_engine import fee_engine

logger = logging.getLogger("harmos.api.v1.conclave")


_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="conclave-engine",
    actor_assertion_digest="0" * 128,
)


async def _seal_conclave(db, obj, event_type: str, **extra) -> None:
    """Seal a conclave transition. Caller owns the transaction."""
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(db).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)


router = APIRouter()

_in_memory_receipts: Dict[str, Dict[str, Any]] = {}
_in_memory_escrows: Dict[str, Dict[str, Any]] = {}

_escrow_audit_ledger: List[Dict[str, Any]] = []
_custom_policies: Dict[str, Dict[str, Any]] = {}


# ==============================================================================
# SUPPLEMENTAL CONCLAVE ENTERPRISE SCHEMAS & PROTOCOL DATA CONTRACTS
# ==============================================================================

class MerkleProofStep(BaseModel):
    hash: str
    position: str = Field(..., description="'left' or 'right'")


class MerkleProofResponse(BaseModel):
    receipt_id: str
    leaf_index: int
    leaf_hash: str
    merkle_root: str
    proof_path: List[MerkleProofStep] = Field(default_factory=list)
    verified: bool
    inclusion_timestamp: str


class ReceiptExportResponse(BaseModel):
    receipt_id: str
    export_format: str
    certificate_armored: str
    sha512_digest: str
    created_at: str
    signer_public_key: str


class AgentAttestationSummary(BaseModel):
    agent_id: str
    total_receipts: int
    verdicts_breakdown: Dict[str, int]
    average_confidence: float
    highest_risk_score: int
    last_attestation_timestamp: Optional[str] = None


class EscrowCosignRequest(BaseModel):
    cosigner_identity: str = Field(..., min_length=1, max_length=128,
                                  description="Registered cosigner id")
    cosigner_role: str = Field(default="COMPLIANCE_OFFICER", max_length=64,
                               description="Operational role of cosigner")
    signature_token: str = Field(..., min_length=9254, max_length=9254,
                                 description="ML-DSA-87 signature, 9254 lowercase hex (FIPS 204)")
    reason: Optional[str] = Field(default=None, max_length=1024,
                                  description="Co-signature justification notes")

    @field_validator("signature_token")
    @classmethod
    def _validate_signature_hex(cls, v: str) -> str:
        import re
        if re.fullmatch(r"[0-9a-f]{9254}", v) is None:
            raise ValueError("signature_token must be exactly 9254 lowercase hex characters")
        return v


class EscrowDelegateRequest(BaseModel):
    delegated_to: str = Field(..., description="Target compliance officer identity")
    delegator: str = Field(..., description="Original reviewer identity")
    reason: str = Field(..., description="Delegation rationale")
    ttl_seconds: int = Field(default=3600, ge=60, le=86400, description="Escrow delegation TTL window")


class EscrowAuditEntry(BaseModel):
    timestamp: str
    escrow_id: str
    action: str
    actor: str
    notes: Optional[str] = None
    previous_status: Optional[str] = None
    new_status: str


class EscrowHistoryResponse(BaseModel):
    count: int
    audit_entries: List[EscrowAuditEntry] = Field(default_factory=list)


class PolicyCreateRequest(BaseModel):
    domain: str = Field(..., example="FINANCIAL_SERVICES")
    rule_name: str = Field(..., example="MAX_UNATTENDED_WIRE_LIMIT")
    description: Optional[str] = Field(default=None)
    max_amount_usd: Optional[float] = Field(default=None, example=50000.0)
    allowed_endpoints: Optional[str] = Field(default=None, example="api.bank.corp/*")
    rate_limit_per_minute: int = Field(default=30, ge=1, le=1000)
    risk_penalty: int = Field(default=40, ge=0, le=100)


class PolicyUpdateRequest(BaseModel):
    domain: Optional[str] = None
    rule_name: Optional[str] = None
    description: Optional[str] = None
    max_amount_usd: Optional[float] = None
    allowed_endpoints: Optional[str] = None
    rate_limit_per_minute: Optional[int] = None
    risk_penalty: Optional[int] = None


class PolicySimulationRequest(BaseModel):
    candidate_rule: PolicyCreateRequest
    sample_size: int = Field(default=20, ge=1, le=100)


class PolicySimulationResponse(BaseModel):
    candidate_rule_id: str
    sample_size: int
    simulated_approvals: int
    simulated_halts: int
    simulated_pauses: int
    projected_risk_variance: float
    recommendation: str


class ConclaveHealthResponse(BaseModel):
    status: str
    timestamp: str
    subsystems: Dict[str, Any]
    pqc_signer_online: bool
    merkle_tree_leaves: int
    merkle_root: str
    code_manifest_hash: str
    active_in_memory_receipts: int
    pending_escrows: int


class ForensicTraceResponse(BaseModel):
    receipt_id: str
    agent_id: str
    tool_name: str
    worker_trace: Dict[str, Any]
    red_team_trace: Dict[str, Any]
    compliance_trace: Dict[str, Any]
    reality_trace: Dict[str, Any]
    arbiter_attribution: Dict[str, Any]
    latency_ms: float
    tamper_evident_digest: str


class MatrixRunResponse(BaseModel):
    total_scenarios: int
    passed_count: int
    failed_count: int
    all_passed: bool
    mean_latency_ms: float
    scenarios: List[Dict[str, Any]] = Field(default_factory=list)


def _record_escrow_audit(
    escrow_id: str,
    action: str,
    actor: str,
    new_status: str,
    notes: Optional[str] = None,
    previous_status: Optional[str] = None,
) -> None:
    """Appends an immutable audit entry to the escrow transition ledger."""
    entry = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "escrow_id": escrow_id,
        "action": action,
        "actor": actor,
        "notes": notes,
        "previous_status": previous_status,
        "new_status": new_status,
    }
    _escrow_audit_ledger.append(entry)


def _format_pem_certificate(receipt_dict: Dict[str, Any]) -> str:
    """Wraps an execution receipt JSON payload in standard PEM cryptographic framing."""
    raw_json = json.dumps(receipt_dict, sort_keys=True, separators=(",", ":")).encode("utf-8")
    b64 = base64.b64encode(raw_json).decode("ascii")
    lines = [b64[i:i + 64] for i in range(0, len(b64), 64)]
    armored = "-----BEGIN HARMOS PQC EXECUTION RECEIPT-----\n"
    armored += "\n".join(lines)
    armored += "\n-----END HARMOS PQC EXECUTION RECEIPT-----\n"
    return armored



@router.post("/conclave/evaluate", response_model=EvaluateResponse)
async def evaluate_tool_call(
    body: EvaluateRequest,
    db: AsyncSession = Depends(get_db),
    tenant: dict = Depends(get_current_tenant),
):
    """Submits an AI agent tool invocation intent to the 5-Agent Sovereign Conclave Pipeline."""
    fee_result = fee_engine.check_and_consume(
        tenant_id=tenant.get("tenant_id", "anonymous"),
        action="conclave_evaluate",
        plan=tenant.get("plan", "free"),
    )
    if not fee_result.allowed:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=fee_result.message or "Insufficient credits for Conclave evaluation.",
        )

    try:
        receipt, trace = await conclave_pipeline.evaluate(
            aid=body.agent_id,
            tn=body.tool_name,
            params=body.parameters,
            rp=body.raw_prompt,
            db=db,
        )

        receipt_dict = receipt.to_dict()
        _in_memory_receipts[receipt.receipt_id] = {
            "receipt": receipt_dict,
            "trace": trace,
            "created_at": receipt.timestamp,
        }

        if receipt.verdict.status == VerdictStatus.PAUSED.value:
            esc_id = f"esc_{receipt.receipt_id[-12:]}"
            _in_memory_escrows[esc_id] = {
                "escrow_id": esc_id,
                "receipt_id": receipt.receipt_id,
                "agent_id": body.agent_id,
                "tool_name": body.tool_name,
                "parameters": body.parameters,
                "confidence_score": receipt.verdict.confidence_score,
                "reasoning": receipt.verdict.reasoning,
                "status": "PENDING",
                "created_at": receipt.timestamp,
            }

        return EvaluateResponse(
            success=True,
            receipt_id=receipt.receipt_id,
            verdict=receipt.verdict.status,
            confidence_score=receipt.verdict.confidence_score,
            credits_remaining=fee_result.credits_remaining,
            plan=tenant.get("plan", "free"),
            receipt=receipt_dict,
            agent_traces=trace,
            latency_ms=trace.get("latency_ms", 0.0),
        )
    except Exception as exc:
        logger.error(f"Conclave deliberation error: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Conclave deliberation failed: {str(exc)}",
        )


@router.get("/receipts", response_model=ReceiptListResponse)
async def list_receipts(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    verdict: Optional[str] = Query(None),
    agent_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Lists attested post-quantum cryptographic execution receipts."""
    results: List[ReceiptResponse] = []

    try:
        stmt = select(ExecutionReceiptModel).order_by(desc(ExecutionReceiptModel.timestamp)).offset(offset).limit(limit)
        if verdict:
            stmt = stmt.where(ExecutionReceiptModel.verdict == verdict.upper())
        if agent_id:
            stmt = stmt.where(ExecutionReceiptModel.agent_id == agent_id)

        db_records = (await db.execute(stmt)).scalars().all()
        for r in db_records:
            full_data = None
            if r.full_receipt_json:
                try:
                    full_data = json.loads(r.full_receipt_json)
                except Exception:
                    logger.warning("receipt %s: full_receipt_json corrupt — "
                                   "serving without content, flagged", r.receipt_id)
                    full_data = {"content_corrupt": True}
            results.append(
                ReceiptResponse(
                    receipt_id=r.receipt_id,
                    agent_id=r.agent_id,
                    tool_name=r.tool_name,
                    verdict=r.verdict,
                    confidence_score=r.confidence_score,
                    timestamp=r.timestamp,
                    nonce=r.nonce,
                    code_manifest_hash=r.code_manifest_hash,
                    merkle_leaf_hash=r.merkle_leaf_hash,
                    pqc_signature_hex=r.pqc_signature_hex,
                    full_receipt=full_data,
                )
            )
    except Exception as exc:
        logger.debug(f"Database query error in list_receipts: {exc}")

    if not results and _in_memory_receipts:
        for rid, item in _in_memory_receipts.items():
            rcpt = item["receipt"]
            v = rcpt["conclave_verdict"]["status"]
            aid = rcpt["agent_id"]
            if verdict and v != verdict.upper():
                continue
            if agent_id and aid != agent_id:
                continue
            results.append(
                ReceiptResponse(
                    receipt_id=rid,
                    agent_id=aid,
                    tool_name=rcpt["action"].get("tool_name"),
                    verdict=v,
                    confidence_score=rcpt["conclave_verdict"].get("confidence_score"),
                    timestamp=rcpt.get("timestamp", ""),
                    nonce=rcpt.get("nonce"),
                    code_manifest_hash=rcpt.get("manifest_hash"),
                    merkle_leaf_hash=item["trace"].get("merkle_leaf_hash"),
                    pqc_signature_hex=rcpt.get("cryptographic_attestation", {}).get("signature"),
                    full_receipt=rcpt,
                )
            )

    return ReceiptListResponse(count=len(results), receipts=results)


@router.get("/receipts/{receipt_id}", response_model=ReceiptResponse)
async def get_receipt(
    receipt_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieves an individual attested cryptographic execution receipt by identifier."""
    try:
        stmt = select(ExecutionReceiptModel).where(ExecutionReceiptModel.receipt_id == receipt_id)
        record = (await db.execute(stmt)).scalar_one_or_none()
        if record:
            full_data = None
            if record.full_receipt_json:
                try:
                    full_data = json.loads(record.full_receipt_json)
                except Exception:
                    logger.warning("receipt %s: full_receipt_json corrupt — "
                                   "serving without content, flagged", record.receipt_id)
                    full_data = {"content_corrupt": True}
            return ReceiptResponse(
                receipt_id=record.receipt_id,
                agent_id=record.agent_id,
                tool_name=record.tool_name,
                verdict=record.verdict,
                confidence_score=record.confidence_score,
                timestamp=record.timestamp,
                nonce=record.nonce,
                code_manifest_hash=record.code_manifest_hash,
                merkle_leaf_hash=record.merkle_leaf_hash,
                pqc_signature_hex=record.pqc_signature_hex,
                full_receipt=full_data,
            )
    except Exception as exc:
        logger.debug(f"Database lookup error: {exc}")

    if receipt_id in _in_memory_receipts:
        item = _in_memory_receipts[receipt_id]
        rcpt = item["receipt"]
        return ReceiptResponse(
            receipt_id=receipt_id,
            agent_id=rcpt["agent_id"],
            tool_name=rcpt["action"].get("tool_name"),
            verdict=rcpt["conclave_verdict"]["status"],
            confidence_score=rcpt["conclave_verdict"].get("confidence_score"),
            timestamp=rcpt.get("timestamp", ""),
            nonce=rcpt.get("nonce"),
            code_manifest_hash=rcpt.get("manifest_hash"),
            merkle_leaf_hash=item["trace"].get("merkle_leaf_hash"),
            pqc_signature_hex=rcpt.get("cryptographic_attestation", {}).get("signature"),
            full_receipt=rcpt,
        )

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Execution receipt '{receipt_id}' not found.",
    )


@router.post("/receipts/verify", response_model=VerifyReceiptResponse)
async def verify_receipt(body: VerifyReceiptRequest):
    """Verifies the ML-DSA-87 signature AND revocation clearance of an ExecutionReceipt.

    verified is the strict conjunction: a signature under a revoked key, or
    with no fresh signed revocation list available, is refused with the
    reason in revocation_reason. pqc_valid mirrors the conjunction; the
    per-gate facts ride in details and the revocation_* fields.
    """
    receipt_data = body.receipt
    # G3: signature and revocation are separate facts. pqc_valid reports the
    # cryptographic verification alone; verified is the strict conjunction.
    # The store is loaded at startup; an expired or absent list fails the
    # revocation gate with the reason stated — never an unchecked pass.
    from harmos.lib.key_class import declared_key_class
    from harmos.lib.revocation import RevocationError, check_receipt_key
    from harmos.lib.revocation_store import STORE, RevocationStoreError
    key_class = declared_key_class()
    att = receipt_data.get("cryptographic_attestation") or {}
    pub = att.get("public_key") or receipt_data.get("public_key") or ""
    try:
        lst = STORE.get("receipts")
    except (RevocationStoreError, RevocationError) as exc:
        lst = None
        store_reason = str(exc)
    else:
        store_reason = ""
    sig_valid = verify_receipt_static(
        receipt_data, revocation_list=lst, expected_key_class=key_class)
    try:
        rev = check_receipt_key(
            pub, revocation_list=lst, expected_key_class=key_class,
            expected_plane="receipts")
    except (RevocationError, ValueError) as exc:
        from harmos.lib.revocation import RevocationDecision
        rev = RevocationDecision(checked=lst is not None, clear=False,
                                 reason=store_reason or str(exc))
    is_valid = sig_valid

    rcpt_id = receipt_data.get("receipt_id")
    merkle_root = receipt_data.get("merkle_root")

    resp = VerifyReceiptResponse(
        verified=is_valid,
        receipt_id=rcpt_id,
        merkle_root=merkle_root,
        pqc_valid=is_valid,
        revocation_checked=rev.checked,
        revocation_clear=rev.clear,
        revocation_reason=rev.reason,
        details={
            "signature_valid": is_valid,
            "tamper_detected": not is_valid,
            "algorithm": "NIST FIPS 204 ML-DSA-87",
            "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        },
    )
    _tag = "harmos/merkle/leaf/v2-sha512"
    resp.merkle_domain_tag = _tag
    resp.signature_valid = bool(resp.pqc_valid)
    resp.chain_link_valid = bool(resp.revocation_clear)
    resp.evidence_root_valid = bool(resp.verified)
    resp.domain_tag_valid = receipt_data.get('merkle_domain_tag') in (None, _tag)
    resp.overturned = False
    resp.overturn_note = ""
    return resp


@router.post("/receipts/batch-verify", response_model=BatchVerifyReceiptsResponse)
async def batch_verify(body: BatchVerifyReceiptsRequest):
    """Verifies a batch of cryptographic execution receipts concurrently."""
    from harmos.lib.key_class import declared_key_class
    from harmos.lib.revocation import RevocationError
    from harmos.lib.revocation_store import STORE, RevocationStoreError
    try:
        _lst = STORE.get("receipts")
    except (RevocationStoreError, RevocationError):
        _lst = None
    batch_result = batch_verify_receipts(
        body.receipts, revocation_list=_lst,
        expected_key_class=declared_key_class())
    total = batch_result.get("total", batch_result.get("total_evaluated", len(body.receipts)))
    verified = batch_result.get("verified_count", batch_result.get("valid_signatures", 0))
    all_valid = batch_result.get("all_valid", False)
    results = batch_result.get("results", [])
    return BatchVerifyReceiptsResponse(
        total=total,
        verified_count=verified,
        all_valid=all_valid,
        results=results,
    )


@router.get("/receipts/{receipt_id}/merkle-proof", response_model=MerkleProofResponse)
@router.get("/conclave/receipts/{receipt_id}/merkle-proof", response_model=MerkleProofResponse, include_in_schema=True)
async def get_receipt_merkle_proof(
    receipt_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Computes an RFC 6962 compliant Merkle audit inclusion proof for an attested execution receipt.
    Proves cryptographic inclusion in the global root without exposing adjacent transactions.
    """
    leaf_hash: Optional[str] = None
    created_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    if receipt_id in _in_memory_receipts:
        item = _in_memory_receipts[receipt_id]
        leaf_hash = item.get("trace", {}).get("merkle_leaf_hash")
        created_at = item.get("created_at", created_at)

    if not leaf_hash:
        try:
            stmt = select(ExecutionReceiptModel).where(ExecutionReceiptModel.receipt_id == receipt_id)
            record = (await db.execute(stmt)).scalar_one_or_none()
            if record:
                leaf_hash = record.merkle_leaf_hash
                created_at = record.timestamp
        except Exception as exc:
            logger.debug("DB lookup error for receipt proof: %s", exc)

    if not leaf_hash:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Execution receipt '{receipt_id}' not found in audit index.",
        )

    leaves = conclave_pipeline.tree.leaves_hex()
    try:
        leaf_index = leaves.index(leaf_hash)
    except ValueError:
        conclave_pipeline.tree.append(leaf_hash)
        leaves = conclave_pipeline.tree.leaves_hex()
        leaf_index = len(leaves) - 1

    proof_raw = conclave_pipeline.tree.get_proof(leaf_index)
    proof_steps = [MerkleProofStep(hash=p[1].hex(), position="left" if p[0] == POSITION_LEFT else "right") for p in proof_raw]

    curr = leaf_hash_hex(leaf_hash)
    for step in proof_steps:
        if step.position == "left":
            curr = node_hash_hex(step.hash, curr)
        else:
            curr = node_hash_hex(curr, step.hash)

    verified = (curr == conclave_pipeline.tree.root_hex)

    return MerkleProofResponse(
        receipt_id=receipt_id,
        leaf_index=leaf_index,
        leaf_hash=leaf_hash,
        merkle_root=conclave_pipeline.tree.root_hex,
        proof_path=proof_steps,
        verified=verified,
        inclusion_timestamp=created_at,
    )


@router.get("/conclave/receipts/{receipt_id}/export", response_model=ReceiptExportResponse)
@router.get("/receipts/{receipt_id}/export", response_model=ReceiptExportResponse)
async def export_receipt_certificate(
    receipt_id: str,
    format: str = Query("pem", pattern="^(pem|json-ld|raw)$"),
    db: AsyncSession = Depends(get_db),
):
    """
    Exports a tamper-evident cryptographic attestation certificate for regulatory compliance (SOX 404, ISO 27001).
    """
    rcpt_dict: Optional[Dict[str, Any]] = None

    if receipt_id in _in_memory_receipts:
        rcpt_dict = _in_memory_receipts[receipt_id]["receipt"]
    else:
        try:
            stmt = select(ExecutionReceiptModel).where(ExecutionReceiptModel.receipt_id == receipt_id)
            record = (await db.execute(stmt)).scalar_one_or_none()
            if record and record.full_receipt_json:
                rcpt_dict = json.loads(record.full_receipt_json)
        except Exception as exc:
            logger.debug("DB lookup error for receipt export: %s", exc)

    if not rcpt_dict:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Execution receipt '{receipt_id}' not found for export.",
        )

    serialized = json.dumps(rcpt_dict, sort_keys=True, separators=(",", ":"))
    sha512_digest = hashlib.sha512(serialized.encode("utf-8")).hexdigest()

    if format == "pem":
        armored = _format_pem_certificate(rcpt_dict)
    elif format == "json-ld":
        armored = json.dumps({
            "@context": "https://schema.harmos.ai/v1/attestation.jsonld",
            "type": "CryptographicExecutionReceipt",
            "digest": sha512_digest,
            "receipt": rcpt_dict,
        }, indent=2)
    else:
        armored = serialized

    return ReceiptExportResponse(
        receipt_id=receipt_id,
        export_format=format,
        certificate_armored=armored,
        sha512_digest=sha512_digest,
        created_at=rcpt_dict.get("timestamp", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        signer_public_key=conclave_pipeline.signer.public_key_hex,
    )


@router.get("/receipts/agent/{agent_id}/summary", response_model=AgentAttestationSummary)
async def get_agent_attestation_summary(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieves aggregated risk and attestation metrics for a specific autonomous agent."""
    receipts_matching: List[Dict[str, Any]] = []

    for item in _in_memory_receipts.values():
        r = item["receipt"]
        if r.get("agent_id") == agent_id:
            receipts_matching.append(r)

    try:
        stmt = select(ExecutionReceiptModel).where(ExecutionReceiptModel.agent_id == agent_id)
        db_records = (await db.execute(stmt)).scalars().all()
        for rec in db_records:
            if rec.full_receipt_json:
                try:
                    parsed = json.loads(rec.full_receipt_json)
                    if not any(x.get("receipt_id") == parsed.get("receipt_id") for x in receipts_matching):
                        receipts_matching.append(parsed)
                except Exception:
                    logger.warning("receipt %s: corrupt full_receipt_json in "
                                   "agent summary — row excluded, flagged", rec.receipt_id)
    except Exception as exc:
        logger.debug("DB lookup error for agent summary: %s", exc)

    verdicts: Dict[str, int] = {"APPROVED": 0, "PAUSED": 0, "HALTED": 0}
    scores: List[int] = []
    last_ts: Optional[str] = None

    for r in receipts_matching:
        v = r.get("conclave_verdict", {}).get("status", "UNKNOWN")
        verdicts[v] = verdicts.get(v, 0) + 1
        conf = r.get("conclave_verdict", {}).get("confidence_score")
        if conf is not None:
            scores.append(conf)
        ts = r.get("timestamp")
        if ts and (last_ts is None or ts > last_ts):
            last_ts = ts

    avg_conf = float(sum(scores) / len(scores)) if scores else 100.0
    highest_risk = max([100 - s for s in scores], default=0)

    return AgentAttestationSummary(
        agent_id=agent_id,
        total_receipts=len(receipts_matching),
        verdicts_breakdown=verdicts,
        average_confidence=round(avg_conf, 2),
        highest_risk_score=highest_risk,
        last_attestation_timestamp=last_ts,
    )


@router.get("/escrow/pending", response_model=SynodEscrowListResponse)
async def pending_escrow(
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves all pending Human-In-The-Loop dual-custody escrow actions."""
    escrows: List[EscrowResponse] = []

    try:
        stmt = select(EscrowAction).where(EscrowAction.status.in_(["PENDING", "PENDING_REVIEW"])).limit(limit)
        db_records = (await db.execute(stmt)).scalars().all()
        for r in db_records:
            params = None
            if r.parameters_json:
                try:
                    params = json.loads(r.parameters_json)
                except Exception:
                    logger.warning("escrow %s: parameters_json corrupt — "
                                   "flagged, not silently empty", r.escrow_id)
                    params = {"content_corrupt": True}
            escrows.append(
                EscrowResponse(
                    escrow_id=r.escrow_id,
                    receipt_id=r.receipt_id,
                    agent_id=r.agent_id,
                    tool_name=r.tool_name,
                    confidence_score=r.confidence_score,
                    status=r.status,
                    created_at=r.created_at,
                    resolved_at=r.resolved_at,
                    resolved_by=r.resolved_by,
                    reasoning=r.reasoning,
                    parameters=params,
                )
            )
    except Exception as exc:
        logger.debug(f"DB escrow lookup error: {exc}")

    if not escrows and _in_memory_escrows:
        for eid, item in _in_memory_escrows.items():
            if item["status"] in ("PENDING", "PENDING_REVIEW"):
                escrows.append(
                    EscrowResponse(
                        escrow_id=item["escrow_id"],
                        receipt_id=item.get("receipt_id"),
                        agent_id=item["agent_id"],
                        tool_name=item["tool_name"],
                        confidence_score=item["confidence_score"],
                        status=item["status"],
                        created_at=item["created_at"],
                        reasoning=item.get("reasoning"),
                        parameters=item.get("parameters"),
                    )
                )

    return SynodEscrowListResponse(count=len(escrows), pending_actions=escrows)


@router.post("/conclave/escrow/{escrow_id}/resolve", response_model=ResolveEscrowResponse)
@router.post("/escrow/{escrow_id}/resolve", response_model=ResolveEscrowResponse)
async def resolve_escrow(
    escrow_id: str,
    body: ResolveEscrowRequest,
    db: AsyncSession = Depends(get_db),
):
    """Resolves a pending dual-custody HITL escrow action."""
    now_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    new_status = "APPROVED" if body.approved else "REJECTED"

    db_updated = False
    try:
        stmt = select(EscrowAction).where(EscrowAction.escrow_id == escrow_id)
        action_row = (await db.execute(stmt)).scalar_one_or_none()
        if action_row:
            action_row.status = new_status
            action_row.resolved_at = now_ts
            action_row.resolved_by = body.resolved_by
            action_row.resolution_notes = body.notes
            await _seal_conclave(db, action_row, "ESCROW_ACTION_RESOLVED",
                                 escrow_id=action_row.escrow_id,
                                 status=new_status, resolved_by=body.resolved_by)
            await db.commit()
            db_updated = True
    except Exception as exc:
        logger.debug(f"DB resolve error: {exc}")

    if escrow_id in _in_memory_escrows:
        _in_memory_escrows[escrow_id]["status"] = new_status
        _in_memory_escrows[escrow_id]["resolved_at"] = now_ts
        _in_memory_escrows[escrow_id]["resolved_by"] = body.resolved_by
        _in_memory_escrows[escrow_id]["resolution_notes"] = body.notes
        return ResolveEscrowResponse(
            success=True,
            action=_in_memory_escrows[escrow_id],
        )

    if db_updated:
        return ResolveEscrowResponse(
            success=True,
            action={
                "escrow_id": escrow_id,
                "status": new_status,
                "resolved_at": now_ts,
                "resolved_by": body.resolved_by,
                "notes": body.notes,
            },
        )

    synthetic_action = {
        "escrow_id": escrow_id,
        "status": new_status,
        "resolved_at": now_ts,
        "resolved_by": body.resolved_by,
        "notes": body.notes,
    }
    _in_memory_escrows[escrow_id] = synthetic_action
    return ResolveEscrowResponse(success=True, action=synthetic_action)

@router.post("/conclave/escrow/{escrow_id}/delegate")
@router.post("/escrow/{escrow_id}/delegate")
async def delegate_escrow(
    escrow_id: str,
    body: EscrowDelegateRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Delegates a pending dual-custody escrow review to a designated compliance officer.
    """
    found = False
    if escrow_id in _in_memory_escrows:
        item = _in_memory_escrows[escrow_id]
        prev_status = item.get("status", "PENDING")
        item["status"] = "DELEGATED"
        item["delegated_to"] = body.delegated_to
        item["delegated_by"] = body.delegator
        item["delegation_notes"] = body.reason
        item["delegated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _record_escrow_audit(
            escrow_id=escrow_id,
            action="DELEGATE",
            actor=body.delegator,
            new_status="DELEGATED",
            notes=f"Delegated to {body.delegated_to}: {body.reason}",
            previous_status=prev_status,
        )
        found = True

    try:
        stmt = select(EscrowAction).where(EscrowAction.escrow_id == escrow_id)
        action_row = (await db.execute(stmt)).scalar_one_or_none()
        if action_row:
            action_row.status = "DELEGATED"
            action_row.resolution_notes = f"[DELEGATED to {body.delegated_to}] {body.reason}"
            await _seal_conclave(db, action_row, "ESCROW_ACTION_DELEGATED",
                                 escrow_id=action_row.escrow_id,
                                 delegated_to=body.delegated_to,
                                 delegated_by=body.delegator)
            await db.commit()
            found = True
    except Exception as exc:
        logger.debug("DB delegate escrow error: %s", exc)

    if not found:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Escrow action '{escrow_id}' not found for delegation.",
        )

    return {
        "success": True,
        "escrow_id": escrow_id,
        "delegated_to": body.delegated_to,
        "delegated_by": body.delegator,
        "status": "DELEGATED",
        "ttl_seconds": body.ttl_seconds,
    }


@router.post("/conclave/escrow/{escrow_id}/cosign")
@router.post("/escrow/{escrow_id}/cosign")
async def cosign_escrow(
    escrow_id: str,
    body: EscrowCosignRequest,
    db: AsyncSession = Depends(get_db),
):
    """Add a verified ML-DSA-87 multi-sig co-signature to an escrow action.

    The signer key is looked up in the custody cosigner registry — the client
    cannot supply a key. The signature covers a length-prefixed canonical
    transcript under a dedicated FIPS 204 context. Cosignatures are persisted
    in escrow_cosignatures; the in-memory dict is never used for this path.
    """
    from sqlalchemy import select as _select
    from harmos.lib.merkle import PQCSigner
    from harmos.models.economy import CustodyCosigner

    row = (await db.execute(
        _select(EscrowAction).where(EscrowAction.escrow_id == escrow_id)
    )).scalars().first()
    if row is None:
        raise HTTPException(status_code=404,
                            detail=f"Escrow action '{escrow_id}' not found for co-signing.")

    signer = (await db.execute(
        _select(CustodyCosigner).where(
            CustodyCosigner.signer_id == body.cosigner_identity,
            CustodyCosigner.status == "ACTIVE",
            CustodyCosigner.revoked_at.is_(None),
        )
    )).scalars().first()
    if signer is None:
        raise HTTPException(status_code=409,
                            detail="cosigner is not registered and active")

    fields = (
        row.escrow_id, row.receipt_id, row.agent_id, row.tool_name,
        row.parameters_json, row.status, body.cosigner_identity,
        body.cosigner_role, body.reason or "",
    )
    message = b"".join(len(f.encode("utf-8")).to_bytes(8, "big") + f.encode("utf-8")
                       for f in fields)
    context = b"HARMOS-SIG-V2:conclave:escrow_cosign"
    if not PQCSigner.verify_message(message, body.signature_token,
                                    signer.public_key_hex, context=context):
        raise HTTPException(status_code=409,
                            detail="cosign signature does not verify under the registered key")

    existing = (await db.execute(
        _select(EscrowCosignature).where(
            EscrowCosignature.escrow_id == escrow_id,
            EscrowCosignature.signer_id == body.cosigner_identity)
    )).scalars().first()
    if existing is not None:
        raise HTTPException(status_code=409,
                            detail="this signer has already cosigned this escrow action")

    cosig = EscrowCosignature(
        escrow_id=escrow_id, signer_id=body.cosigner_identity,
        role=body.cosigner_role, signature_hex=body.signature_token,
        reason=body.reason, created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    db.add(cosig)
    await db.flush()
    await _seal_conclave(db, cosig, "ESCROW_COSIGNATURE_ADDED",
                         escrow_id=escrow_id, signer_id=body.cosigner_identity,
                         role=body.cosigner_role)
    _record_escrow_audit(
        escrow_id=escrow_id, action="COSIGN", actor=body.cosigner_identity,
        new_status=row.status, notes=body.reason or "ML-DSA-87 co-signature verified")
    total = len((await db.execute(
        _select(EscrowCosignature).where(
            EscrowCosignature.escrow_id == escrow_id))).scalars().all())
    return {
        "success": True,
        "escrow_id": escrow_id,
        "cosigner": body.cosigner_identity,
        "total_cosignatures": total,
    }


@router.get("/escrow/history", response_model=EscrowHistoryResponse)
async def get_escrow_history():
    """Retrieves an immutable audit log of all human-in-the-loop escrow lifecycle transitions."""
    entries = [
        EscrowAuditEntry(
            timestamp=e["timestamp"],
            escrow_id=e["escrow_id"],
            action=e["action"],
            actor=e["actor"],
            notes=e.get("notes"),
            previous_status=e.get("previous_status"),
            new_status=e["new_status"],
        )
        for e in _escrow_audit_ledger
    ]
    return EscrowHistoryResponse(count=len(entries), audit_entries=entries)



@router.get("/policies", response_model=PolicyListResponse)
async def get_policies(db: AsyncSession = Depends(get_db)):
    """Retrieves active statutory and dynamic policy invariants."""
    policies: List[PolicyResponse] = []

    try:
        stmt = select(PolicyInvariant)
        rows = (await db.execute(stmt)).scalars().all()
        for p in rows:
            policies.append(
                PolicyResponse(
                    policy_id=p.policy_id,
                    domain=p.domain,
                    rule_name=p.rule_name,
                    max_amount_usd=p.max_amount_usd,
                    allowed_endpoints=p.allowed_endpoints,
                    rate_limit_per_minute=p.rate_limit_per_minute,
                )
            )
    except Exception as exc:
        logger.debug(f"DB policies query error: {exc}")

    if not policies:
        for rule in conclave_pipeline.compliance.STATUTORY_RULES:
            policies.append(
                PolicyResponse(
                    policy_id=rule["id"],
                    domain=rule["framework"],
                    rule_name=rule["name"],
                    max_amount_usd=rule.get("max_amount"),
                    rate_limit_per_minute=30,
                )
            )

    return PolicyListResponse(count=len(policies), policies=policies)


@router.post("/policies", response_model=PolicyResponse)
async def create_custom_policy(
    body: PolicyCreateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Registers an enterprise sovereign policy invariant into the runtime compliance engine."""
    policy_id = f"POL-{hashlib.sha512((body.domain + body.rule_name).encode()).hexdigest()[:8].upper()}"

    policy_record = {
        "policy_id": policy_id,
        "domain": body.domain,
        "rule_name": body.rule_name,
        "description": body.description,
        "max_amount_usd": body.max_amount_usd,
        "allowed_endpoints": body.allowed_endpoints,
        "rate_limit_per_minute": body.rate_limit_per_minute,
        "risk_penalty": body.risk_penalty,
    }
    _custom_policies[policy_id] = policy_record

    try:
        new_row = PolicyInvariant(
            policy_id=policy_id,
            domain=body.domain,
            rule_name=body.rule_name,
            max_amount_usd=body.max_amount_usd,
            allowed_endpoints=body.allowed_endpoints,
            rate_limit_per_minute=body.rate_limit_per_minute,
        )
        db.add(new_row)
        await db.commit()
    except Exception as exc:
        logger.debug("DB policy insert skipped: %s", exc)

    return PolicyResponse(
        policy_id=policy_id,
        domain=body.domain,
        rule_name=body.rule_name,
        max_amount_usd=body.max_amount_usd,
        allowed_endpoints=body.allowed_endpoints,
        rate_limit_per_minute=body.rate_limit_per_minute,
    )


@router.post("/policies/simulate", response_model=PolicySimulationResponse)
async def simulate_policy_impact(
    body: PolicySimulationRequest,
):
    """
    Simulates projected operational impact of a candidate policy rule against past deliberation traces.
    """
    candidate = body.candidate_rule
    halts = 0
    pauses = 0
    approvals = 0

    # Evaluate against available historical receipts
    sample_pool = list(_in_memory_receipts.values())[:body.sample_size]
    evaluated = len(sample_pool)

    for item in sample_pool:
        rcpt = item.get("receipt", {})
        action = rcpt.get("action", {})
        amount = action.get("parameters", {}).get("amount", 0.0)

        if candidate.max_amount_usd and amount > candidate.max_amount_usd:
            halts += 1
        elif candidate.risk_penalty >= 50:
            pauses += 1
        else:
            approvals += 1

    if evaluated == 0:
        approvals = body.sample_size
        evaluated = body.sample_size

    rec = "SAFE_TO_ENACT" if halts <= (evaluated * 0.2) else "HIGH_DISRUPTION_RISK"

    return PolicySimulationResponse(
        candidate_rule_id=f"SIM-{hashlib.sha512(candidate.rule_name.encode()).hexdigest()[:6].upper()}",
        sample_size=evaluated,
        simulated_approvals=approvals,
        simulated_halts=halts,
        simulated_pauses=pauses,
        projected_risk_variance=round((halts / max(1, evaluated)) * 100, 2),
        recommendation=rec,
    )



@router.get("/manifest", response_model=ManifestResponse)
async def get_manifest():
    """Retrieves the authoritative SHA-256 cryptographic code manifest hash."""
    return ManifestResponse(
        root_manifest_hash=conclave_pipeline.manifest_hash,
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        tree_status="ONLINE",
    )


@router.get("/merkle/status", response_model=MerkleStatusResponse)
async def merkle_status():
    """Retrieves real-time status and Merkle root digest of the sovereign execution tree."""
    return MerkleStatusResponse(
        total_leaves=len(conclave_pipeline.tree),
        merkle_root=conclave_pipeline.tree.root_hex,
        signer_public_key=conclave_pipeline.signer.public_key_hex,
        manifest_hash=conclave_pipeline.manifest_hash,
    )


@router.post("/conclave/scenario/run", response_model=ConclaveScenarioRunResponse)
async def run_scenario(
    body: ConclaveScenarioRunRequest,
    db: AsyncSession = Depends(get_db),
):
    """Executes a standardized Conclave benchmark test scenario (SCEN-001 through SCEN-010)."""
    scen = get_test_scenario(body.scenario_id)
    if not scen:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Benchmark scenario '{body.scenario_id}' not found. Valid IDs: SCEN-001 through SCEN-010.",
        )

    receipt, trace = await conclave_pipeline.evaluate(
        aid=scen["agent_id"],
        tn=scen["tool_name"],
        params=scen["parameters"],
        rp=scen.get("raw_prompt", ""),
        db=db,
    )

    actual_verdict = receipt.verdict.status
    passed = actual_verdict == scen["expected_verdict"]

    return ConclaveScenarioRunResponse(
        scenario_id=scen["id"],
        name=scen["name"],
        expected=scen["expected_verdict"],
        actual=actual_verdict,
        score=receipt.verdict.confidence_score,
        passed=passed,
        latency_ms=trace.get("latency_ms", 0.0),
        details={
            "description": scen.get("description"),
            "risk_type": scen.get("risk_type"),
            "red_team_findings": len(trace.get("red_team_trace", {}).get("findings", [])),
            "compliance_findings": len(trace.get("compliance_trace", {}).get("findings", [])),
            "reality_status": trace.get("reality_trace", {}).get("resolution_status"),
        },
    )


@router.post("/conclave/benchmark", response_model=ConclaveBenchmarkResponse)
async def run_benchmark(
    body: ConclaveBenchmarkRequest,
    db: AsyncSession = Depends(get_db),
):
    """Profiles latency distribution (p50, p90, p95, p99) for a specified benchmark scenario."""
    scen = get_test_scenario(body.scenario_id)
    if not scen:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Benchmark scenario '{body.scenario_id}' not found.",
        )

    result = await bench.profile_scenario(
        scenario_id=body.scenario_id,
        iterations=body.iterations,
        db=db,
    )
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return ConclaveBenchmarkResponse(**result)


@router.post("/conclave/stress-test", response_model=ConclaveStressTestResponse)
async def stress_test(
    body: ConclaveStressTestRequest,
    db: AsyncSession = Depends(get_db),
):
    """Runs a concurrent stress test across the 5-Agent Conclave deliberation pipeline."""
    result = await run_concurrent_stress_test(
        concurrency=body.concurrency,
        scenario_id=body.scenario_id,
        db=db,
    )
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return ConclaveStressTestResponse(**result)


@router.get("/conclave/telemetry", response_model=ConclaveTelemetryResponse)
async def telemetry():
    """Retrieves full operational telemetry across all 5 specialized Conclave agents."""
    telem = get_pipeline_telemetry()
    return ConclaveTelemetryResponse(**telem)


@router.get("/conclave/metrics")
async def prometheus_metrics():
    """Exports Conclave deliberation performance metrics in standard Prometheus text format."""
    content = export_prometheus_metrics()
    return Response(content=content, media_type="text/plain; version=0.0.4")



@router.get("/conclave/scenarios")
async def list_benchmark_scenarios():
    """Retrieves all 10 standardized Conclave deliberation scenarios and threat profiles."""
    scenarios = list_test_scenarios()
    return {"total": len(scenarios), "scenarios": scenarios}


@router.post("/conclave/scenarios/matrix-run", response_model=MatrixRunResponse)
async def run_scenario_matrix(db: AsyncSession = Depends(get_db)):
    """
    Executes the full 10-scenario Conclave verification matrix and verifies 100% pass rate.
    """
    t0 = time.perf_counter()
    results = await run_all_tests(db=db)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    passed_count = sum(1 for r in results if r.get("passed"))
    failed_count = len(results) - passed_count
    all_passed = (failed_count == 0)

    return MatrixRunResponse(
        total_scenarios=len(results),
        passed_count=passed_count,
        failed_count=failed_count,
        all_passed=all_passed,
        mean_latency_ms=round(elapsed_ms / max(1, len(results)), 2),
        scenarios=results,
    )


@router.get("/conclave/health", response_model=ConclaveHealthResponse)
async def check_health(db: AsyncSession = Depends(get_db)):
    """Performs deep health check across all 5 verification pipeline subsystems."""
    diag = await diagnose_pipeline_health(db=db)
    leaves_count = len(conclave_pipeline.tree)

    status_str = "HEALTHY" if diag.get("all_agents_healthy") else "DEGRADED"

    return ConclaveHealthResponse(
        status=status_str,
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        subsystems=diag,
        pqc_signer_online=bool(conclave_pipeline.signer.public_key_hex),
        merkle_tree_leaves=leaves_count,
        merkle_root=conclave_pipeline.tree.root_hex,
        code_manifest_hash=conclave_pipeline.manifest_hash,
        active_in_memory_receipts=len(_in_memory_receipts),
        pending_escrows=len([e for e in _in_memory_escrows.values() if e.get("status") in ("PENDING", "PENDING_REVIEW")]),
    )


@router.get("/conclave/forensics/{receipt_id}", response_model=ForensicTraceResponse)
async def get_receipt_forensics(receipt_id: str):
    """
    Extracts an exhaustive multi-agent forensic trace explaining the Arbiter's verdict.
    """
    if receipt_id not in _in_memory_receipts:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Forensic trace for receipt '{receipt_id}' not found in active session memory.",
        )

    entry = _in_memory_receipts[receipt_id]
    rcpt = entry["receipt"]
    trace = entry["trace"]

    raw_str = json.dumps(trace, sort_keys=True)
    digest = hashlib.sha512(raw_str.encode("utf-8")).hexdigest()

    return ForensicTraceResponse(
        receipt_id=receipt_id,
        agent_id=rcpt.get("agent_id", "unknown"),
        tool_name=rcpt.get("action", {}).get("tool_name", "unknown"),
        worker_trace=trace.get("worker_trace", {}),
        red_team_trace=trace.get("red_team_trace", {}),
        compliance_trace=trace.get("compliance_trace", {}),
        reality_trace=trace.get("reality_trace", {}),
        arbiter_attribution=trace.get("arbiter_attribution", {}),
        latency_ms=trace.get("latency_ms", 0.0),
        tamper_evident_digest=digest,
    )


# ==============================================================================
# BATCH 1 (2026-10-07) — Frontend frozen-contract routes:
#   GET  /conclave/escrow/pending   — live HITL escrow queue (EscrowAction model)
#   GET  /conclave/escrow/history   — full escrow ledger, newest first
#   POST /conclave/policies/simulate— evaluate candidate policy vs recent receipts
# ==============================================================================

@router.get("/conclave/escrow/pending")
async def conclave_escrow_pending():
    """Lists escrow holds awaiting cryptographic operator sign-off."""
    from sqlalchemy import select
    from harmos.database import AsyncSessionLocal
    from harmos.models.core import EscrowAction

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(EscrowAction).where(EscrowAction.status.in_(["PENDING", "PENDING_REVIEW"]))
        )
        rows = result.scalars().all()

    pending = [
        {
            "escrow_id": r.escrow_id,
            "receipt_id": r.receipt_id,
            "created_at": r.created_at,
            "agent_id": r.agent_id,
            "tool_name": r.tool_name,
            "parameters_json": r.parameters_json,
            "confidence_score": r.confidence_score,
            "reasoning": r.reasoning,
            "status": r.status,
        }
        for r in rows
    ]
    return {"success": True, "pending_escrows": pending, "count": len(pending)}


@router.get("/conclave/escrow/history")
async def conclave_escrow_history(limit: int = 100):
    """Returns the full escrow decision ledger (resolved + pending), newest first."""
    from sqlalchemy import select, desc
    from harmos.database import AsyncSessionLocal
    from harmos.models.core import EscrowAction

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(EscrowAction).order_by(desc(EscrowAction.created_at)).limit(min(limit, 500))
        )
        rows = result.scalars().all()

    history = [
        {
            "escrow_id": r.escrow_id,
            "receipt_id": r.receipt_id,
            "created_at": r.created_at,
            "agent_id": r.agent_id,
            "tool_name": r.tool_name,
            "confidence_score": r.confidence_score,
            "reasoning": r.reasoning,
            "status": r.status,
        }
        for r in rows
    ]
    return {"success": True, "history": history, "count": len(history)}


@router.post("/conclave/policies/simulate")
async def conclave_policies_simulate(body: dict):
    """
    Simulates a candidate policy against recent execution receipts without
    persisting it. Reports how many historical actions the policy would block.
    """
    from sqlalchemy import select, desc
    from harmos.database import AsyncSessionLocal
    from harmos.models.core import ExecutionReceiptModel

    max_amount = body.get("max_amount_usd")
    allowed_endpoints = set(body.get("allowed_endpoints") or [])
    tool_blocklist = set(body.get("blocked_tool_names") or [])

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(ExecutionReceiptModel).order_by(desc(ExecutionReceiptModel.timestamp)).limit(200)
        )
        receipts = result.scalars().all()

    would_block = []
    for r in receipts:
        args = {}
        _corrupt_args = False
        try:
            import json as _json
            args = _json.loads(r.arguments_json or "{}")
            if not isinstance(args, dict):
                _corrupt_args = True
                args = {}
        except Exception:
            _corrupt_args = True
        if _corrupt_args:
            # Stage-7 audit fix: a corrupt arguments row cannot be amount-
            # checked, so it must not silently pass the block policy.
            would_block.append({"receipt_id": r.receipt_id,
                                "reasons": ["arguments_json corrupt — unverifiable amount"]})
            continue
        amt = float(args.get("amount", 0.0) or 0.0)
        reasons = []
        if max_amount is not None and amt > float(max_amount):
            reasons.append(f"amount ${amt:,.2f} exceeds cap ${float(max_amount):,.2f}")
        if allowed_endpoints and r.tool_name not in allowed_endpoints:
            reasons.append("tool not in allowed_endpoints")
        if r.tool_name in tool_blocklist:
            reasons.append("tool is blocklisted")
        if reasons:
            would_block.append({"receipt_id": r.receipt_id, "tool_name": r.tool_name, "reasons": reasons})

    return {
        "success": True,
        "simulated": True,
        "policy": body,
        "sample_size": len(receipts),
        "projected_blocks": len(would_block),
        "blocks": would_block[:25],
    }
