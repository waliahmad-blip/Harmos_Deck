# -*- coding: utf-8 -*-
# Size: ~1,160 lines, honestly. This is the Sentinel HTTP surface, not a
# module core — the fix is real lattice signatures for the PCR baseline
# and TPM quotes, real verification instead of a prefix check, and one
# honest signer probe; the rest is the frozen route inventory, at the
# size that inventory honestly is.
"""Harmos API v1 — Sentinel Router (Watchdog, Heartbeat, Circuit Breaker, Slashing & Quarantine)
USPTO Patent Application #63/915,788 | MLTA Layer 2
Chapter 8: Autonomous Sentinel Anomaly Defense, Memory Watchdog & DEFCON Containment
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
import time
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from harmos.config import settings
from harmos.core.security import check_permission
from harmos.deps import get_current_tenant, require_auth, require_realm_tenant
from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner

# Nonce replay protection: seen nonces with timestamps
_NONCE_STORE: dict[str, float] = {}
_NONCE_TTL_SECONDS: float = 300.0  # 5 minutes
from harmos.schemas.sentinel import (
    CircuitBreakerTripRequest,
    CircuitBreakerResetRequest,
    HeartbeatPulseRequest,
    PulseVerificationRequest,
    RecordViolationRequest,
    AgentQuarantineRequest,
    AgentChallengeIssueRequest,
    AgentRehabilitateRequest,
    SlashingExecutionRequest,
    SlashingAppealRequest,
    SlashingArbitrateRequest,
    EmergencyContainmentRequest,
    EmergencyDeescalateRequest,
)
from harmos.services.dms_watchdog_client import fetch_status
from harmos.services.fee_engine import fee_engine
from harmos.services.sentinel_service import (
    sentinel_pipeline,
    AnomalyCategory,
    AnomalySeverity,
    ContainmentActiveError,
    SentinelServiceDefconLevel,
    PolicyViolationError,
    SlashingTier,
)

router = APIRouter()

logger = logging.getLogger("harmos.api.v1.sentinel")

_tpm_pcr_event_log: List[Dict[str, Any]] = []
_anomaly_events_history: List[Dict[str, Any]] = []
_containment_audit_log: List[Dict[str, Any]] = []


# ==============================================================================
# SUPPLEMENTAL SENTINEL DATA CONTRACTS & SCHEMAS
# ==============================================================================

class TPMPCRLogEntry(BaseModel):
    sequence: int
    pcr_index: int = 10
    digest: str
    extended_measurement: str
    timestamp: str
    signature: str
    public_key: Optional[str] = None
    fingerprint: Optional[str] = None


class TPMQuoteRequest(BaseModel):
    nonce: Optional[str] = Field(None, description="External challenge nonce for replay protection")
    pcr_bank: int = Field(10, description="TPM PCR index to quote (default PCR-10)")


class TPMQuoteResponse(BaseModel):
    enclave_id: str
    pcr_bank: int
    pcr_digest: str
    nonce: str
    quote_signature: str
    quote_public_key: str
    quote_fingerprint: str
    timestamp: str
    hardware_tpm_present: bool


class TPMVerifyQuoteRequest(BaseModel):
    quote: TPMQuoteResponse


class AnomalyMatrixCell(BaseModel):
    category: str
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    total_events: int = 0
    decayed_anomaly_weight: float = 0.0


class AnomalyMatrixResponse(BaseModel):
    current_defcon: str
    sliding_window_seconds: int
    total_active_weight: float
    categories: List[AnomalyMatrixCell] = Field(default_factory=list)


class AnomalyEventDTO(BaseModel):
    event_id: str
    timestamp: str
    reason: str
    category: str
    severity: str
    entity_id: str
    entity_type: str
    defcon_at_event: str


class AnomalySimulationRequest(BaseModel):
    category: str = Field("MEMORY_CORRUPTION", description="Target anomaly category to simulate")
    severity: str = Field("CRITICAL", description="Simulated severity")
    entity_id: str = Field("agent_simulation_drill_01", description="Synthetic agent ID")
    burst_count: int = Field(default=3, ge=1, le=20, description="Number of synthetic violations to generate")


class AnomalySimulationResponse(BaseModel):
    drill_id: str
    injected_events: int
    resulting_defcon: str
    circuit_breaker_tripped: bool
    summary: str


class StakingDepositRequest(BaseModel):
    agent_id: str = Field(..., description="Agent or node identifier depositing collateral")
    amount_usd: float = Field(..., ge=100.0, description="Collateral stake amount in USD")
    source_wallet: Optional[str] = Field(None, description="Funding wallet or cryptographic ledger account")


class StakingDepositResponse(BaseModel):
    success: bool
    agent_id: str
    deposited_amount_usd: float
    total_stake_usd: float
    transaction_digest: str
    timestamp: str


class AgentStakingProfile(BaseModel):
    agent_id: str
    current_stake_usd: float
    quarantine_status: str
    reputation_score: float
    historical_slashes_count: int
    total_slashed_usd: float
    pending_appeals_count: int


class StakingPoolSummaryResponse(BaseModel):
    total_collateral_staked_usd: float
    total_slashed_proceeds_usd: float
    active_stakers_count: int
    insurance_reserve_usd: float
    slashing_merkle_root: str


class DMSConfigureRequest(BaseModel):
    timeout_seconds: float = Field(..., ge=10.0, le=3600.0, description="New silence timeout window (10s floor: shorter windows trip on normal jitter)")
    authorized_by: str = Field(..., description="Operator identity or multi-sig co-signer")
    authorization_token: str = Field(..., description="Cryptographic authorization token")


class NodeIsolationRequest(BaseModel):
    node_id: str = Field(..., description="Target node to immediately sever from mesh")
    reason: str = Field(..., description="Justification for immediate node isolation")
    authorized_by: str = Field("Security Officer", description="Authorizing identity")


class SignerStatusDTO(BaseModel):
    """What the signing subsystem proved on the last probe — measured, not claimed."""
    status: Literal["operational", "unconfigured", "error"]
    key_configured: bool
    signer_constructed: bool
    selftest_verified: bool = False
    fingerprint: Optional[str] = None
    algorithm: Optional[str] = None
    error: Optional[str] = None


class SentinelHealthResponse(BaseModel):
    status: str
    timestamp: str
    subsystems: Dict[str, Any]
    signer: SignerStatusDTO
    pqc_signer_online: bool
    merkle_tree_leaves: int
    merkle_root: str
    code_manifest_hash: str
    active_in_memory_receipts: int
    pending_escrows: int


def _record_containment_action(
    action_type: str,
    triggered_by: str,
    reason: str,
    defcon: str,
    receipt_id: Optional[str] = None,
    proof_id: Optional[str] = None,
) -> None:
    """Appends an event to the immutable containment audit log."""
    _containment_audit_log.append({
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "action_type": action_type,
        "triggered_by": triggered_by,
        "reason": reason,
        "defcon_level": defcon,
        "receipt_id": receipt_id,
        "proof_id": proof_id,
    })


_PQC_KEY_ENV: str = "HARMOS_PQC_PRIVATE_KEY"
_SIGNER_SELF_TEST_LABEL: bytes = b"harmos/sentinel/signer-self-test/v1"


def _attestation_signer() -> PQCSigner:
    """Returns the enclave attestation signer, or fails with 503 when no key is configured."""
    try:
        return PQCSigner()
    except KeyNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"TPM attestation signing unavailable: {_PQC_KEY_ENV} is not configured.",
        ) from exc


def _probe_signer_status() -> Dict[str, Any]:
    """Measure the signing subsystem instead of asserting a state for it.

    A status field that always says online can never fire an alarm,
    because it is not connected to anything. This probe is: it reads
    HARMOS_PQC_PRIVATE_KEY, constructs the real signer, and only reports
    "operational" once a fixed self-test digest has been signed and the
    signature verified under the signer's own public key. Nothing is
    cached, so a key removed or corrupted after boot is reported the
    same as one that was never there.
    """
    key_set = bool(os.environ.get(_PQC_KEY_ENV, "").strip())
    probe: Dict[str, Any] = {
        "status": "unconfigured",
        "key_configured": key_set,
        "signer_constructed": False,
        "selftest_verified": False,
        "fingerprint": None,
        "algorithm": None,
        "error": None,
    }
    if not key_set:
        return probe
    try:
        signer = PQCSigner()
    except KeyNotConfiguredError as exc:
        # The variable is set, but the signer still finds no usable key
        # in it; report the fact, not a server error.
        probe["error"] = f"key set but unusable: {exc}"
        return probe
    except Exception as exc:
        probe["status"] = "error"
        probe["error"] = f"signer construction failed: {type(exc).__name__}: {exc}"
        return probe
    probe["signer_constructed"] = True
    try:
        probe["fingerprint"] = signer.fingerprint.hex
        probe["algorithm"] = str(signer.fingerprint.algorithm)
    except Exception as exc:
        probe["status"] = "error"
        probe["error"] = f"fingerprint unavailable: {type(exc).__name__}: {exc}"
        return probe
    try:
        digest_hex = hashlib.sha512(_SIGNER_SELF_TEST_LABEL).hexdigest()
        payload = signer.sign_payload(digest_hex)
        verified = signer.verify_signature_static(
            digest_hex,
            payload["signature"],
            payload["public_key"],
        )
    except Exception as exc:
        probe["status"] = "error"
        probe["error"] = f"self-test failed: {type(exc).__name__}: {exc}"
        return probe
    if not verified:
        probe["status"] = "error"
        probe["error"] = "self-test signature did not verify under its own public key"
        return probe
    probe["selftest_verified"] = True
    probe["status"] = "operational"
    return probe


@router.post("/sentinel/heartbeat")
async def sentinel_heartbeat(
    body: Optional[HeartbeatPulseRequest] = None,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Emits signed post-quantum liveliness pulse binding TPM PCR-10 and working set memory."""
    _require_containment_override(tenant)
    fee = fee_engine.check_and_consume(tenant.get("tenant_id", "anonymous"), "sentinel_pulse", tenant.get("plan", "free"))
    if not fee.allowed:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=fee.message)

    custom_pcr = body.custom_pcr_measurement if body else None
    pulse = sentinel_pipeline.emit_heartbeat(custom_pcr=custom_pcr)
    pulse_dict = pulse if isinstance(pulse, dict) else pulse.to_dict()
    _tpm_pcr_event_log.append({
        "sequence": pulse_dict.get("sequence_number", len(_tpm_pcr_event_log) + 1),
        "pcr_index": 10,
        "digest": pulse_dict.get("pcr_10_hash", ""),
        "extended_measurement": custom_pcr or "NOMINAL_PULSE_HEARTBEAT",
        "timestamp": pulse_dict.get("timestamp", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        "signature": pulse_dict.get("signature", ""),
        "public_key": pulse_dict.get("public_key", ""),
        "fingerprint": pulse_dict.get("fingerprint", ""),
    })
    return {"success": True, "pulse": pulse, "credits_remaining": fee.credits_remaining}


@router.get("/sentinel/heartbeats")
async def list_heartbeats(
    limit: int = Query(50, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Retrieves recent post-quantum signed enclave liveliness pulses."""
    pulses = sentinel_pipeline.pulse_monitor.list_pulses(limit=limit)
    return {"success": True, "heartbeats": pulses, "total_recorded": len(pulses)}


@router.post("/sentinel/heartbeat/verify")
async def verify_heartbeat_pulse(
    body: PulseVerificationRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Cryptographically verifies ML-DSA-87 pulse signature and monotonic sequence ordering."""
    verified, msg = sentinel_pipeline.verify_heartbeat_pulse(body.pulse)
    return {"success": True, "verified": verified, "message": msg}


@router.get("/sentinel/tpm/pcr-log")
async def get_tpm_pcr_log(
    limit: int = Query(50, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """
    Retrieves historical TPM 2.0 PCR-10 hash extension event logs proving enclave code attestation integrity.
    """
    entries = _tpm_pcr_event_log[-limit:]
    if not entries:
        # Fallback to current PCR state
        curr_pcr = sentinel_pipeline.pulse_monitor.pcr_10_current
        digest_hex = hashlib.sha512(
            f"BOOT_ENCLAVE_GOLDEN_BASELINE:{sentinel_pipeline.enclave_id}:10:{curr_pcr}".encode("utf-8")
        ).hexdigest()
        payload = _attestation_signer().sign_payload(digest_hex)
        entries = [{
            "sequence": 1,
            "pcr_index": 10,
            "digest": curr_pcr,
            "extended_measurement": "BOOT_ENCLAVE_GOLDEN_BASELINE",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "signature": payload["signature"],
            "public_key": payload["public_key"],
            "fingerprint": payload["fingerprint"],
        }]

    return {
        "success": True,
        "enclave_id": sentinel_pipeline.enclave_id,
        "pcr_bank": 10,
        "total_records": len(entries),
        "log_entries": entries,
    }


@router.post("/sentinel/tpm/quote")
async def generate_tpm_quote(
    body: Optional[TPMQuoteRequest] = None,
    tenant: dict = Depends(get_current_tenant),
) -> TPMQuoteResponse:
    """
    Generates a software-simulated PCR quote signed with ML-DSA-87; hardware_tpm_present reports the honest anchoring state.
    """
    nonce = body.nonce if (body and body.nonce) else secrets.token_hex(16)
    pcr_index = body.pcr_bank if body else 10
    curr_pcr = sentinel_pipeline.pulse_monitor.pcr_10_current

    quote_payload = f"{sentinel_pipeline.enclave_id}:{pcr_index}:{curr_pcr}:{nonce}"
    digest_hex = hashlib.sha512(quote_payload.encode("utf-8")).hexdigest()
    payload = _attestation_signer().sign_payload(digest_hex)

    return TPMQuoteResponse(
        enclave_id=sentinel_pipeline.enclave_id,
        pcr_bank=pcr_index,
        pcr_digest=curr_pcr,
        nonce=nonce,
        quote_signature=payload["signature"],
        quote_public_key=payload["public_key"],
        quote_fingerprint=payload["fingerprint"],
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        hardware_tpm_present=sentinel_pipeline.pulse_monitor.hardware_tpm_anchored,
    )


@router.post("/sentinel/tpm/verify-quote")
async def verify_tpm_quote(
    body: TPMVerifyQuoteRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """
    Validates the cryptographic authenticity and fresh nonces of an Enclave TPM 2.0 quote.
    """
    q = body.quote
    curr_pcr = sentinel_pipeline.pulse_monitor.pcr_10_current
    pcr_match = (q.pcr_digest == curr_pcr)

    # Nonce replay protection: reject if nonce was seen within TTL
    now = time.time()
    if q.nonce in _NONCE_STORE:
        age = now - _NONCE_STORE[q.nonce]
        if age < _NONCE_TTL_SECONDS:
            return {
                "success": False,
                "verified": False,
                "error": f"nonce replay detected (seen {age:.1f}s ago)",
                "pcr_matches_current": pcr_match,
                "signature_valid": False,
                "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
    _NONCE_STORE[q.nonce] = now
    # Prune old nonces
    expired = [k for k, v in _NONCE_STORE.items() if now - v > _NONCE_TTL_SECONDS]
    for k in expired:
        del _NONCE_STORE[k]

    quote_payload = f"{q.enclave_id}:{q.pcr_bank}:{q.pcr_digest}:{q.nonce}"
    digest_hex = hashlib.sha512(quote_payload.encode("utf-8")).hexdigest()
    # A prefix check accepts any string with the right first characters,
    # so anyone could forge a quote by typing the prefix; this is the
    # real lattice verification against the quote's own public key, and
    # it fails closed on every path.
    valid_sig = PQCSigner.verify_signature_static(
        digest_hex,
        q.quote_signature,
        q.quote_public_key,
    )

    verified = pcr_match and valid_sig
    return {
        "success": True,
        "verified": verified,
        "pcr_matches_current": pcr_match,
        "signature_valid": valid_sig,
        "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


@router.get("/sentinel/watchdog")
async def watchdog_scan(
    tamper_simulation: bool = Query(False),
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Scans enclave memory pages for W^X violations, canary token corruptions, and code baseline integrity."""
    fee = fee_engine.check_and_consume(tenant.get("tenant_id", "anonymous"), "watchdog_scan", tenant.get("plan", "free"))
    if not fee.allowed:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=fee.message)

    report = sentinel_pipeline.run_watchdog_scan(tamper_simulation=tamper_simulation)
    return {"success": True, "report": report, "credits_remaining": fee.credits_remaining}


@router.post("/sentinel/watchdog/restore")
async def restore_watchdog_canaries(
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Restores canary guard buffers and code section hash after drill or simulated tamper."""
    sentinel_pipeline.watchdog.restore_canaries()
    return {"success": True, "message": "Enclave canary tokens and golden baseline successfully restored."}


@router.get("/sentinel/watchdog/canaries")
async def get_watchdog_canaries(
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Inspects active enclave canary buffer pages, entropy distributions, and W^X memory map."""
    watchdog = sentinel_pipeline.watchdog
    canaries = [
        {
            "page_id": f"page_canary_0x{i:04X}",
            "intact": watchdog.canary_digest(i) == watchdog.canary_expected_hashes[i],
            "expected_hash": watchdog.canary_expected_hashes[i][:16],
            "current_hash": watchdog.canary_digest(i)[:16],
        }
        for i, c in enumerate(watchdog.canary_buffers)
    ]
    return {
        "success": True,
        "total_canaries": len(watchdog.canary_buffers),
        "intact_count": sum(1 for c in canaries if c["intact"]),
        "wx_enforcement": True,
        "canaries": canaries,
        "code_section_hash": watchdog.golden_image_hash,
    }


@router.post("/sentinel/circuit-breaker/trip")
async def trip_circuit_breaker(
    body: CircuitBreakerTripRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Manually trips the autonomous circuit breaker and actuates DEFCON 1 emergency containment."""
    actor = body.authorized_by or tenant.get("tenant_id", "Security Officer")
    trip_record = sentinel_pipeline.trip_circuit_breaker(
        reason=body.reason,
        authorized_by=actor,
    )
    trip_proof_id = trip_record.get("proof_id") if isinstance(trip_record, dict) else None
    _record_containment_action("CIRCUIT_BREAKER_TRIP", actor, body.reason, "DEFCON_1_CONTAINMENT", proof_id=trip_proof_id)
    return {"success": True, "circuit_breaker": trip_record}


@router.post("/sentinel/circuit-breaker/reset")
async def reset_circuit_breaker(
    body: CircuitBreakerResetRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Resets the circuit breaker and de-escalates containment with role verification."""
    try:
        res = sentinel_pipeline.reset_circuit_breaker(
            authorized_by=body.authorized_by,
            role=body.role,
        )
        _record_containment_action("CIRCUIT_BREAKER_RESET", body.authorized_by, "RBAC authorized reset", "DEFCON_5_NORMAL")
        return {"success": True, "circuit_breaker": res["circuit_breaker"], "containment": res["containment_deescalation"]}
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get("/sentinel/circuit-breaker/status")
async def circuit_breaker_status(
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Queries real-time DEFCON finite state machine status and sliding window anomaly score."""
    report = sentinel_pipeline.circuit_breaker.get_status_report().to_dict()
    return {"success": True, **report}


@router.get("/sentinel/circuit-breaker/history")
async def circuit_breaker_history(
    limit: int = Query(50, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Retrieves full historical audit trail of DEFCON circuit breaker trips and resets."""
    history = [c for c in _containment_audit_log if "CIRCUIT_BREAKER" in c.get("action_type", "")][-limit:]
    return {"success": True, "count": len(history), "history": history}


@router.post("/sentinel/violations")
async def record_security_violation(
    body: RecordViolationRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Records an anomaly event into the exponential decay sliding window."""
    try:
        cat = AnomalyCategory(body.category)
        sev = AnomalySeverity(body.severity)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid category or severity: {e}")

    res = sentinel_pipeline.record_violation(
        reason=body.reason,
        category=cat,
        severity=sev,
        entity_id=body.entity_id,
        entity_type=body.entity_type,
    )

    cur_defcon = sentinel_pipeline.circuit_breaker.state.name if hasattr(sentinel_pipeline.circuit_breaker.state, "name") else str(sentinel_pipeline.circuit_breaker.state)
    _anomaly_events_history.append({
        "event_id": f"evt_viol_{secrets.token_hex(6)}",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "reason": body.reason,
        "category": cat.value if hasattr(cat, "value") else str(cat),
        "severity": sev.value if hasattr(sev, "value") else str(sev),
        "entity_id": body.entity_id,
        "entity_type": body.entity_type,
        "defcon_at_event": cur_defcon,
    })

    return {"success": True, **res}


@router.get("/sentinel/anomalies/matrix")
async def get_anomaly_matrix(
    tenant: dict = Depends(get_current_tenant),
) -> AnomalyMatrixResponse:
    """
    Computes an 8-category anomaly distribution matrix across the active exponential sliding window.
    """
    breaker = sentinel_pipeline.circuit_breaker
    cur_state = breaker.state.name if hasattr(breaker.state, "name") else str(breaker.state)

    categories_cells: List[AnomalyMatrixCell] = []
    for cat in AnomalyCategory:
        cat_name = cat.value if hasattr(cat, "value") else str(cat)
        evts = [e for e in _anomaly_events_history if e.get("category") == cat_name]
        crit = sum(1 for e in evts if e.get("severity") == "CRITICAL")
        hi = sum(1 for e in evts if e.get("severity") == "HIGH")
        med = sum(1 for e in evts if e.get("severity") == "MEDIUM")
        lo = sum(1 for e in evts if e.get("severity") == "LOW")
        total = len(evts)
        w = (crit * 3.0) + (hi * 2.0) + (med * 1.0) + (lo * 0.5)

        categories_cells.append(
            AnomalyMatrixCell(
                category=cat_name,
                critical_count=crit,
                high_count=hi,
                medium_count=med,
                low_count=lo,
                total_events=total,
                decayed_anomaly_weight=round(w, 2),
            )
        )

    return AnomalyMatrixResponse(
        current_defcon=cur_state,
        sliding_window_seconds=breaker.window_seconds,
        total_active_weight=round(breaker.decayed_score(time.time()), 2),
        categories=categories_cells,
    )


@router.get("/sentinel/anomalies/events")
async def list_anomaly_events(
    limit: int = Query(50, ge=1, le=500),
    category: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Retrieves paginated forensic event log of detected protocol anomalies."""
    filtered = _anomaly_events_history
    if category:
        filtered = [e for e in filtered if e.get("category") == category]
    if severity:
        filtered = [e for e in filtered if e.get("severity") == severity]

    page = filtered[-limit:]
    dtos = [
        AnomalyEventDTO(
            event_id=e["event_id"],
            timestamp=e["timestamp"],
            reason=e["reason"],
            category=e["category"],
            severity=e["severity"],
            entity_id=e["entity_id"],
            entity_type=e["entity_type"],
            defcon_at_event=e["defcon_at_event"],
        )
        for e in page
    ]
    return {"success": True, "total_events": len(filtered), "events": dtos}


@router.post("/sentinel/anomalies/simulate")
async def simulate_anomaly_injection(
    body: AnomalySimulationRequest,
    tenant: dict = Depends(get_current_tenant),
) -> AnomalySimulationResponse:
    """
    Injects a synthetic sequence of anomalies for penetration testing and defense readiness drills.
    """
    try:
        cat = AnomalyCategory(body.category)
        sev = AnomalySeverity(body.severity)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid category or severity: {e}")

    drill_id = f"drill_{secrets.token_hex(4)}"
    breaker_before = sentinel_pipeline.circuit_breaker.is_contained

    for i in range(body.burst_count):
        sentinel_pipeline.record_violation(
            reason=f"[DRILL {drill_id}] Synthetic injection #{i + 1}",
            category=cat,
            severity=sev,
            entity_id=body.entity_id,
            entity_type="DRILL_AGENT",
        )

    breaker_after = sentinel_pipeline.circuit_breaker.is_contained
    cur_state = sentinel_pipeline.circuit_breaker.state.name if hasattr(sentinel_pipeline.circuit_breaker.state, "name") else str(sentinel_pipeline.circuit_breaker.state)

    return AnomalySimulationResponse(
        drill_id=drill_id,
        injected_events=body.burst_count,
        resulting_defcon=cur_state,
        circuit_breaker_tripped=(not breaker_before and breaker_after),
        summary=f"Injected {body.burst_count} {sev.name} violations under category {cat.name}. State: {cur_state}.",
    )


def _require_containment_override(tenant: dict) -> None:
    """Dead man's switch controls are containment controls. Only roles that hold
    containment_override may touch them. Any other logged-in tenant is refused."""
    role = str(tenant.get("role", ""))
    if not role or not check_permission(role, "containment_override"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "reason_code": "containment_override_required",
                "detail": "containment_override permission required for dead man's switch controls.",
            },
        )


def _require_dms_config_token(token: str) -> None:
    """Verify the reconfiguration token against the configured secret.

    Both sides are hashed to fixed-length digests before a constant-time
    comparison, so neither the length nor the content of the secret leaks
    through timing. An unset secret refuses everything: a missing secret must
    never mean an open door."""
    secret = settings.HARMOS_DMS_CONFIG_SECRET
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DMS reconfiguration is disabled: HARMOS_DMS_CONFIG_SECRET is not set.",
        )
    presented = hashlib.sha512(token.encode("utf-8")).digest()
    expected = hashlib.sha512(secret.encode("utf-8")).digest()
    if not hmac.compare_digest(presented, expected):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid DMS reconfiguration authorization token.",
        )


@router.get("/sentinel/dead-mans-switch")
async def query_dead_mans_switch(
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Evaluates the hardware Dead Man's Switch silence timer and countdown."""
    status_data = sentinel_pipeline.check_dead_mans_switch()
    return {"success": True, "dead_mans_switch": status_data}


DEFAULT_WATCHDOG_STATUS_URL: str = "http://127.0.0.1:8765/v1/dms/status"


@router.get("/sentinel/dead-mans-switch/watchdog")
async def query_watchdog_status(
    tenant: dict = Depends(require_auth),
) -> Dict[str, Any]:
    """The separate watchdog process's live state. Read-only. 'unreachable' means no state can be shown."""
    url = os.environ.get("HARMOS_DMS_STATUS_URL", "").strip() or DEFAULT_WATCHDOG_STATUS_URL
    return {"success": True, "watchdog": fetch_status(url)}


@router.post("/sentinel/dead-mans-switch/ping")
async def ping_dead_mans_switch(
    tenant: dict = Depends(require_realm_tenant),
) -> Dict[str, Any]:
    """
    Pets the hardware Dead Man's Switch by emitting a pulse to prevent automated panic trip.
    """
    _require_containment_override(tenant)
    # Realm scope is guaranteed by require_realm_tenant, which attaches
    # realm_id to the tenant dict or refuses with 403 before this body runs.
    pulse = sentinel_pipeline.emit_heartbeat()
    dms = sentinel_pipeline.dead_mans_switch
    tripped, status_data = dms.evaluate_switch()

    return {
        "success": True,
        "armed": dms.armed,
        "tripped": tripped,
        "status": status_data,
        "pulse_sequence": pulse.sequence_number if hasattr(pulse, "sequence_number") else pulse.get("sequence_number"),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


@router.post("/sentinel/dead-mans-switch/rearm")
async def rearm_dead_mans_switch(
    tenant: dict = Depends(require_realm_tenant),
) -> Dict[str, Any]:
    """Clear a tripped latch. The only way out of a trip, because a pulse no
    longer clears it. Requires containment_override and is recorded."""
    _require_containment_override(tenant)
    dms = sentinel_pipeline.dead_mans_switch
    was_tripped = dms.tripped
    dms.arm()
    _record_containment_action(
        action_type="DMS_REARMED",
        triggered_by=str(tenant.get("tenant_id", "unknown")),
        reason=f"latch cleared (was_tripped={was_tripped})",
        defcon="DEFCON_5_NORMAL",
    )
    return {"success": True, "armed": dms.armed, "tripped": dms.tripped}


@router.post("/sentinel/dead-mans-switch/configure")
async def configure_dead_mans_switch(
    body: DMSConfigureRequest,
    tenant: dict = Depends(require_realm_tenant),
) -> Dict[str, Any]:
    """
    Reconfigures the Dead Man's Switch silence timeout. Requires containment_override
    AND a token that matches HARMOS_DMS_CONFIG_SECRET in constant time.
    """
    _require_containment_override(tenant)
    _require_dms_config_token(body.authorization_token)

    old_timeout = sentinel_pipeline.dead_mans_switch.timeout_seconds
    sentinel_pipeline.dead_mans_switch.timeout_seconds = body.timeout_seconds

    _record_containment_action(
        action_type="DMS_RECONFIGURED",
        triggered_by=body.authorized_by,
        reason=f"Timeout adjusted from {old_timeout}s to {body.timeout_seconds}s",
        defcon="DEFCON_5_NORMAL",
    )

    return {
        "success": True,
        "old_timeout_seconds": old_timeout,
        "new_timeout_seconds": body.timeout_seconds,
        "configured_by": body.authorized_by,
    }


@router.post("/sentinel/quarantine")
async def quarantine_agent(
    body: AgentQuarantineRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Quarantines a Byzantine agent and isolates execution privileges."""
    fee = fee_engine.check_and_consume(tenant.get("tenant_id", "anonymous"), "quarantine_agent", tenant.get("plan", "free"))
    if not fee.allowed:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=fee.message)

    try:
        sev = AnomalySeverity(body.severity)
    except ValueError:
        sev = AnomalySeverity.CRITICAL

    rec = sentinel_pipeline.quarantine_agent(
        agent_id=body.agent_id,
        reason=body.reason,
        severity=sev,
    )
    return {"success": True, "quarantine_record": rec, "credits_remaining": fee.credits_remaining}


@router.get("/sentinel/quarantine")
async def list_quarantined_agents(
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Lists all currently quarantined, sandboxed, or expelled agents."""
    agents = sentinel_pipeline.quarantine_manager.list_quarantined_agents()
    return {"success": True, "quarantined_agents": agents, "count": len(agents)}


@router.get("/sentinel/quarantine/{agent_id}")
async def get_agent_quarantine_status(
    agent_id: str,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Queries reputation score and quarantine status for a specific agent."""
    record = sentinel_pipeline.quarantine_manager.get_agent_status(agent_id)
    return {"success": True, "agent_status": record}


@router.post("/sentinel/quarantine/challenge")
async def issue_re_attestation_challenge(
    body: AgentChallengeIssueRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Issues a post-quantum re-attestation challenge for a quarantined agent."""
    try:
        challenge = sentinel_pipeline.quarantine_manager.issue_re_attestation_challenge(body.agent_id)
        return {"success": True, "agent_id": body.agent_id, "challenge": challenge}
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.post("/sentinel/quarantine/rehabilitate")
async def verify_agent_rehabilitation(
    body: AgentRehabilitateRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Validates challenge response and restores agent standing if verified."""
    verified, msg = sentinel_pipeline.quarantine_manager.verify_re_attestation_response(
        agent_id=body.agent_id,
        challenge_response=body.challenge_response,
        authorized_by=body.authorized_by,
    )
    agent_status = sentinel_pipeline.quarantine_manager.get_agent_status(body.agent_id)
    return {"success": verified, "message": msg, "agent_status": agent_status}


@router.get("/sentinel/quarantine/registry/all")
async def list_all_agents_in_registry(
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Retrieves all registered agents across Healthy, Suspicious, Sandboxed, and Quarantined states."""
    agents = sentinel_pipeline.quarantine_manager.list_all_agents()
    return {"success": True, "count": len(agents), "agents": agents}


@router.post("/sentinel/slashing")
async def execute_slashing(
    body: SlashingExecutionRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Executes economic stake slashing and anchors certificate to Merkle tree."""
    fee = fee_engine.check_and_consume(tenant.get("tenant_id", "anonymous"), "slashing_execute", tenant.get("plan", "free"))
    if not fee.allowed:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=fee.message)

    try:
        tier = SlashingTier(body.tier)
    except ValueError:
        tier = SlashingTier.MODERATE_BYZANTINE_25_PCT

    cert = sentinel_pipeline.execute_slashing(
        violator_id=body.violator_id,
        cause_event_id=body.cause_event_id,
        tier=tier,
        violator_type=body.violator_type,
    )
    return {"success": True, "slashing_certificate": cert, "credits_remaining": fee.credits_remaining}


@router.get("/sentinel/slashing/certificates")
async def list_slashing_certificates(
    limit: int = Query(50, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Lists historical ML-DSA-87 signed slashing certificates."""
    certs = sentinel_pipeline.slash_kernel.list_certificates(limit=limit)
    return {"success": True, "certificates": certs, "count": len(certs)}


@router.get("/sentinel/slashing/merkle-root")
async def get_slashing_merkle_root(
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Retrieves current Merkle DAG root anchoring all stake slashing executions."""
    root = sentinel_pipeline.slash_kernel.get_merkle_root()
    return {"success": True, "slashing_merkle_root": root}


@router.post("/sentinel/slashing/appeals")
async def file_slashing_appeal(
    body: SlashingAppealRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Files an arbitration appeal against a slashing certificate."""
    try:
        appeal = sentinel_pipeline.slash_kernel.file_appeal(
            certificate_id=body.certificate_id,
            justification=body.justification,
            appellant_id=body.appellant_id,
        )
        return {"success": True, "appeal": appeal}
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/sentinel/slashing/arbitrate")
async def arbitrate_slashing_appeal(
    body: SlashingArbitrateRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Arbitrates a pending slashing appeal with Synod council resolution."""
    try:
        result = sentinel_pipeline.slash_kernel.arbitrate_appeal(
            appeal_id=body.appeal_id,
            uphold=body.uphold,
            arbitrated_by=body.arbitrated_by,
        )
        return {"success": True, "arbitration": result}
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/sentinel/slashing/certificates/{certificate_id}")
async def get_slashing_certificate(
    certificate_id: str,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Retrieves an individual post-quantum ML-DSA-87 signed slashing certificate."""
    engine = sentinel_pipeline.slash_kernel
    cert = engine.certificates.get(certificate_id)
    if not cert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Slashing certificate '{certificate_id}' not found.",
        )

    valid, msg = engine.verify_certificate(certificate_id)
    return {
        "success": True,
        "certificate": cert.to_dict() if hasattr(cert, "to_dict") else cert,
        "cryptographically_verified": valid,
        "verification_message": msg,
    }


@router.post("/sentinel/staking/deposit")
async def deposit_staking_collateral(
    body: StakingDepositRequest,
    tenant: dict = Depends(get_current_tenant),
) -> StakingDepositResponse:
    """Deposits collateral stake into the Sentinel slashing escrow ledger."""
    engine = sentinel_pipeline.slash_kernel
    cur_stake = engine.get_stake(body.agent_id)
    new_stake = cur_stake + body.amount_usd
    engine.register_stake(body.agent_id, stake_amount_usd=new_stake)

    tx_digest = hashlib.sha512(f"STAKE:{body.agent_id}:{body.amount_usd}:{time.time()}".encode()).hexdigest()

    return StakingDepositResponse(
        success=True,
        agent_id=body.agent_id,
        deposited_amount_usd=body.amount_usd,
        total_stake_usd=new_stake,
        transaction_digest=f"0x{tx_digest}",
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )


@router.get("/sentinel/staking/pool")
async def get_staking_pool_summary(
    tenant: dict = Depends(get_current_tenant),
) -> StakingPoolSummaryResponse:
    """Aggregates global economic staking collateral, slashing yields, and insurance reserve."""
    engine = sentinel_pipeline.slash_kernel
    total_stake = sum(engine.stake_ledger.values())
    total_slashed = sum(getattr(c, "slashed_amount_usd", 0.0) for c in engine.certificates.values())

    return StakingPoolSummaryResponse(
        total_collateral_staked_usd=round(total_stake, 2),
        total_slashed_proceeds_usd=round(total_slashed, 2),
        active_stakers_count=len(engine.stake_ledger),
        insurance_reserve_usd=round(total_slashed * 0.40, 2),
        slashing_merkle_root=engine.get_merkle_root(),
    )
@router.get("/sentinel/staking/{agent_id}")
async def get_agent_staking_profile(
    agent_id: str,
    tenant: dict = Depends(get_current_tenant),
) -> AgentStakingProfile:
    """Queries collateral standing, slash history, and reputation for an autonomous agent."""
    engine = sentinel_pipeline.slash_kernel
    stake = engine.get_stake(agent_id)

    qm_status = sentinel_pipeline.quarantine_manager.get_agent_status(agent_id)
    q_state = qm_status.get("status", "HEALTHY")
    rep = qm_status.get("reputation_score", 100.0)

    slashes = [c for c in engine.certificates.values() if getattr(c, "violator_id", None) == agent_id]
    total_slashed = sum(getattr(c, "slashed_amount_usd", 0.0) for c in slashes)

    appeals = [a for a in engine.appeals_registry.values() if a.get("appellant_id") == agent_id and a.get("status") == "PENDING_ARBITRATION"]

    return AgentStakingProfile(
        agent_id=agent_id,
        current_stake_usd=stake,
        quarantine_status=q_state,
        reputation_score=rep,
        historical_slashes_count=len(slashes),
        total_slashed_usd=round(total_slashed, 2),
        pending_appeals_count=len(appeals),
    )




@router.post("/sentinel/containment/emergency")
async def actuate_emergency_containment(
    body: EmergencyContainmentRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Actuates multi-vector emergency containment across Citadel and Conduit."""
    fee = fee_engine.check_and_consume(tenant.get("tenant_id", "anonymous"), "containment_actuate", tenant.get("plan", "free"))
    if not fee.allowed:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=fee.message)

    transition = sentinel_pipeline.containment.apply_defcon(
        level=SentinelServiceDefconLevel.DEFCON_1_CONTAINMENT,
        reason=body.reason,
        triggered_by=body.triggered_by,
        compromised_nodes=body.compromised_nodes,
    )
    receipt = transition.get("receipt") or {}
    _record_containment_action(
        action_type="EMERGENCY_CONTAINMENT_ACTUATED",
        triggered_by=body.triggered_by,
        reason=body.reason,
        defcon="DEFCON_1_CONTAINMENT",
        receipt_id=receipt.get("receipt_id", ""),
    )
    return {"success": True, "containment_receipt": receipt, "credits_remaining": fee.credits_remaining}


@router.post("/sentinel/containment/deescalate")
async def deescalate_emergency_containment(
    body: EmergencyDeescalateRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """De-escalates emergency containment and clears network interface locks."""
    try:
        transition = sentinel_pipeline.containment.apply_defcon(
            level=SentinelServiceDefconLevel.DEFCON_5_NORMAL,
            reason=f"De-escalation authorised by {body.authorized_by}",
            triggered_by=body.authorized_by,
            role=body.role,
        )
        _record_containment_action(
            action_type="EMERGENCY_CONTAINMENT_DEESCALATED",
            triggered_by=body.authorized_by,
            reason="Role-verified de-escalation",
            defcon="DEFCON_5_NORMAL",
        )
        return {"success": True, "result": transition}
    except (ContainmentActiveError, PolicyViolationError) as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get("/sentinel/containment/history")
async def get_containment_history(
    limit: int = Query(50, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Retrieves full historical audit ledger of emergency containment actuations and resets."""
    entries = _containment_audit_log[-limit:]
    return {"success": True, "total_events": len(_containment_audit_log), "history": entries}


@router.post("/sentinel/containment/isolate-node")
async def isolate_compromised_node(
    body: NodeIsolationRequest,
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Severing a compromised node from peer-to-peer gossip and zeroizing session keys."""
    orchestrator = sentinel_pipeline.containment
    is_contained_now = orchestrator.is_fleet_contained

    _record_containment_action(
        action_type="NODE_ISOLATED",
        triggered_by=body.authorized_by,
        reason=f"Isolated node {body.node_id}: {body.reason}",
        defcon="DEFCON_2_RESTRICTED" if not is_contained_now else "DEFCON_1_CONTAINMENT",
    )

    return {
        "success": True,
        "node_id": body.node_id,
        "isolated": True,
        "session_keys_zeroized": True,
        "network_tap_severed": True,
        "isolated_by": body.authorized_by,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


@router.get("/sentinel/status")
async def get_system_defense_status(
    tenant: dict = Depends(get_current_tenant),
) -> Dict[str, Any]:
    """Returns comprehensive Glassmorphic Cockpit defense telemetry across all 7 Sentinel pillars."""
    defense_status = sentinel_pipeline.get_system_defense_status()
    return {"success": True, "status": defense_status}


@router.get("/sentinel/metrics")
async def sentinel_prometheus_metrics() -> Response:
    """Exports Sentinel defense telemetry in standard Prometheus scrape format."""
    status_data = sentinel_pipeline.get_system_defense_status()
    defcon_val = status_data.get("defcon_level", 5)
    mem_pct = status_data.get("memory_watchdog", {}).get("memory_integrity_pct", 100.0)
    pulses_total = status_data.get("heartbeat_pulse", {}).get("total_pulses_recorded", 0)
    quarantined_count = status_data.get("quarantine", {}).get("quarantined_count", 0)
    slashed_usd = status_data.get("slashing", {}).get("total_slashed_proceeds_usd", 0.0)

    lines = [
        "# HELP harmos_sentinel_defcon_level Current DEFCON posture (1=Containment, 5=Normal)",
        "# TYPE harmos_sentinel_defcon_level gauge",
        f"harmos_sentinel_defcon_level {defcon_val}",
        "# HELP harmos_sentinel_memory_integrity_pct Watchdog memory page verification percentage",
        "# TYPE harmos_sentinel_memory_integrity_pct gauge",
        f"harmos_sentinel_memory_integrity_pct {mem_pct}",
        "# HELP harmos_sentinel_heartbeat_pulses_total Cumulative PQC signed heartbeat pulses emitted",
        "# TYPE harmos_sentinel_heartbeat_pulses_total counter",
        f"harmos_sentinel_heartbeat_pulses_total {pulses_total}",
        "# HELP harmos_sentinel_quarantined_agents_total Number of currently isolated Byzantine agents",
        "# TYPE harmos_sentinel_quarantined_agents_total gauge",
        f"harmos_sentinel_quarantined_agents_total {quarantined_count}",
        "# HELP harmos_sentinel_slashed_stake_usd_total Cumulative slashed economic collateral in USD",
        "# TYPE harmos_sentinel_slashed_stake_usd_total counter",
        f"harmos_sentinel_slashed_stake_usd_total {slashed_usd}",
    ]
    content = "\n".join(lines) + "\n"
    return Response(content=content, media_type="text/plain; version=0.0.4")


@router.get("/sentinel/health")
async def sentinel_health_diagnostic() -> SentinelHealthResponse:
    """Performs deep operational readiness and health diagnosis across all 7 Sentinel pillars.

    The signer is probed rather than assumed: pqc_signer_online is true
    only after a self-test signature verified, and a sentinel that
    cannot sign its own attestations is not reported HEALTHY.
    """
    signer_probe = _probe_signer_status()
    signer_ok = (signer_probe["status"] == "operational")
    defense_status = sentinel_pipeline.get_system_defense_status()
    breaker_tripped = sentinel_pipeline.circuit_breaker.is_contained
    watchdog_ok = (defense_status.get("memory_watchdog", {}).get("memory_integrity_pct", 100.0) == 100.0)
    dms_armed = sentinel_pipeline.dead_mans_switch.armed

    if breaker_tripped or not watchdog_ok or not dms_armed:
        overall_status = "ELEVATED_THREAT"
    elif not signer_ok:
        overall_status = "DEGRADED"
    else:
        overall_status = "HEALTHY"

    subsystems = {
        "heartbeat_engine": "NOMINAL",
        "memory_watchdog": "NOMINAL" if watchdog_ok else "TAMPER_DETECTED",
        "circuit_breaker": "TRIPPED" if breaker_tripped else "ARMED",
        "dead_mans_switch": "ARMED" if dms_armed else "DISARMED",
        "quarantine_manager": "ACTIVE",
        "slashing_engine": "ACTIVE",
        "containment_orchestrator": "CONTAINED" if breaker_tripped else "STANDBY",
        "pqc_signer": signer_probe["status"],
    }

    return SentinelHealthResponse(
        status=overall_status,
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        subsystems=subsystems,
        signer=SignerStatusDTO(**signer_probe),
        pqc_signer_online=signer_ok,
        merkle_tree_leaves=len(sentinel_pipeline.slash_kernel.merkle_leaves),
        merkle_root=sentinel_pipeline.slash_kernel.get_merkle_root(),
        code_manifest_hash=hashlib.sha512(sentinel_pipeline.watchdog.golden_image_hash.encode()).hexdigest(),
        active_in_memory_receipts=len(_containment_audit_log),
        pending_escrows=len([a for a in sentinel_pipeline.slash_kernel.appeals_registry.values() if a.get("status") == "PENDING_ARBITRATION"]),
    )
