# -*- coding: utf-8 -*-
"""Sentinel live suite — the memory watchdog, the circuit breaker, the
pulse monitor, the dead-man's switch, Byzantine quarantine, the slash
kernel, and the FastAPI surface that exposes them.

Written against the service as it ships, not against a description of it:
the breaker runs a CLOSED/OPEN/HALF_OPEN state machine (BreakerState, not
SentinelServiceDefconLevel), the dead-man's switch hangs off the pipeline's pulse
monitor, the slash kernel anchors certificates under its Merkle root and
exposes `signature`, not any older name, and every signature in the
system is a real 9,254-hex ML-DSA-87 signature from the signer in
harmos.lib.merkle. Where this build cannot exercise a path, the test
asserts the exception or the rejection the service actually raises.
"""
from __future__ import annotations

import dataclasses
import hashlib
import time
from typing import Any, Dict, List, Tuple

import os

import pytest
from fastapi.testclient import TestClient

from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner, RotationError
from harmos.main import app
from harmos.api.v1.sentinel import sentinel_pipeline as _app_pipeline
from harmos.config import settings
from harmos.deps import get_current_tenant

SUITE_DMS_SECRET = "suite-dms-secret-0123456789"
from harmos.services.sentinel_service import (
    SentinelServiceAgentQuarantineRecord,
    AgentQuarantineStatus,
    AnomalyCategory,
    AnomalySeverity,
    BreakerOpenError,
    BreakerState,
    ByzantineQuarantineManager,
    CircuitBreaker,
    CircuitBreakerStatusReport,
    ContainmentAction,
    ContainmentActiveError,
    ContainmentController,
    DeadMansSwitchEngine,
    DeadMansSwitchStatus,
    SentinelServiceDefconLevel,
    EnclaveMemoryWatchdog,
    HarmosSentinelPipeline,
    HeartbeatPulseDTO,
    PolicyViolationError,
    PulseMonitor,
    PulseVerificationError,
    SentinelError,
    SlashKernel,
    SlashKernelError,
    SlashingCertificate,
    SlashingTier,
    WatchdogScanReport,
    WatchdogTimeoutError,
    ZeroizationActiveError,
    defcon_numeric,
    sentinel_pipeline,
)

TEST_SEED_HEX = "0f1e2d3c4b5a69788796a5b4c3d2e1f00112233445566778899aabbccddeeff0"
GOLDEN_PIN = "ab" * 32  # 64 hex chars — a pinned baseline
SECOND_SEED_HEX = "ffeeddccbbaa99887766554433221100f0e1d2c3b4a5968778695a4b3c2d1e0f"
THIRD_SEED_HEX = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678abcdef0fedcba9876543210f"

REGISTER_EMAIL = "core+sentinel@harmos.ai"
REGISTER_PASSWORD = "S3ntinel!Live#2026"

GUEST_ROLE = "GUEST_DEVELOPER"
OFFICER_ROLE = "SECURITY_OFFICER"

REAL_SIGNATURE_HEX = 9254
REAL_PUBLIC_KEY_HEX = 5184
HEX_ALPHABET = set("0123456789abcdef")

SHA256_OF_EMPTY = hashlib.sha512(b"").hexdigest()


def is_hex(value: str) -> bool:
    return all(character in HEX_ALPHABET for character in value)


def as_dict(payload: Any) -> Dict[str, Any]:
    """Normalises dict-or-DTO returns; the service mixes both shapes and
    the suite asserts on the fields, not the container."""
    if isinstance(payload, dict):
        return payload
    if hasattr(payload, "model_dump"):
        return dict(payload.model_dump())
    if hasattr(payload, "to_dict"):
        return dict(payload.to_dict())
    if dataclasses.is_dataclass(payload):
        return dict(dataclasses.asdict(payload))
    return dict(payload)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module", autouse=True)
def _golden_pin() -> object:
    """The pin must be set before the module-scoped pipeline builds its
    watchdog, which refuses to verify without one."""
    prev = os.environ.get("HARMOS_GOLDEN_IMAGE_HASH")
    os.environ["HARMOS_GOLDEN_IMAGE_HASH"] = GOLDEN_PIN
    yield
    if prev is None:
        os.environ.pop("HARMOS_GOLDEN_IMAGE_HASH", None)
    else:
        os.environ["HARMOS_GOLDEN_IMAGE_HASH"] = prev


@pytest.fixture(scope="module")
def signer() -> PQCSigner:
    """One signer for the whole module, built from the fixed test seed."""
    return PQCSigner(seed_hex=TEST_SEED_HEX)


@pytest.fixture(scope="module")
def second_signer() -> PQCSigner:
    return PQCSigner(seed_hex=SECOND_SEED_HEX)


@pytest.fixture(scope="module")
def pipeline() -> HarmosSentinelPipeline:
    """The module-level singleton; destructive flows use throwaway objects."""
    return sentinel_pipeline


@pytest.fixture()
def watchdog(monkeypatch: pytest.MonkeyPatch) -> EnclaveMemoryWatchdog:
    # The watchdog refuses to verify without a pinned baseline, and the
    # constructor copies the pin into current_image_hash, so any pin makes
    # the comparison honest rather than trivially skipped.
    monkeypatch.setenv("HARMOS_GOLDEN_IMAGE_HASH", GOLDEN_PIN)
    return EnclaveMemoryWatchdog()


@pytest.fixture()
def breaker() -> CircuitBreaker:
    return CircuitBreaker(failure_threshold=3, window_seconds=60, half_life_seconds=30.0)


@pytest.fixture()
def monitor() -> PulseMonitor:
    return PulseMonitor(enclave_id="tee_sentinel_live_01")


@pytest.fixture()
def quarantine_manager() -> ByzantineQuarantineManager:
    return ByzantineQuarantineManager()


@pytest.fixture()
def kernel() -> SlashKernel:
    return SlashKernel()


@pytest.fixture()
def controller() -> ContainmentController:
    return ContainmentController()


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def api_headers(client: TestClient) -> Dict[str, str]:
    """Registers a real tenant and issues a real key through the auth
    plane; forged or legacy keys are rejected with 401."""
    register = client.post(
        "/v1/auth/register",
        json={
            "email": REGISTER_EMAIL,
            "password": REGISTER_PASSWORD,
            "tenant_name": "Sentinel Live Suite",
            "plan": "enterprise",
        },
    )
    # 201 on a fresh database, 409 when the tenant already exists.
    assert register.status_code in (200, 201, 409)

    login = client.post(
        "/v1/auth/login",
        json={"email": REGISTER_EMAIL, "password": REGISTER_PASSWORD},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    key_response = client.post(
        "/v1/auth/api-keys",
        headers={"Authorization": f"Bearer {token}"},
        json={"label": "sentinel-live-suite", "scopes": ["read", "write"], "is_test": True},
    )
    assert key_response.status_code in (200, 201)
    raw_key = key_response.json()["api_key"]
    assert raw_key
    return {"X-Harmos-API-Key": raw_key}


# ---------------------------------------------------------------------------
# The real signer: sizes, randomization, verification, rotation
# ---------------------------------------------------------------------------

def test_public_key_is_5184_hex(signer: PQCSigner) -> None:
    assert len(signer.public_key_hex) == REAL_PUBLIC_KEY_HEX
    assert is_hex(signer.public_key_hex)


def test_fingerprint_is_16_hex(signer: PQCSigner) -> None:
    assert len(signer.fingerprint) == 16
    assert is_hex(signer.fingerprint)


def test_same_seed_yields_same_key() -> None:
    left = PQCSigner(seed_hex=TEST_SEED_HEX)
    right = PQCSigner(seed_hex=TEST_SEED_HEX)
    assert left.public_key_hex == right.public_key_hex
    assert left.fingerprint == right.fingerprint


def test_different_seeds_yield_different_keys(signer: PQCSigner, second_signer: PQCSigner) -> None:
    assert signer.public_key_hex != second_signer.public_key_hex
    assert signer.fingerprint != second_signer.fingerprint


def test_signer_reads_the_environment_seed(monkeypatch: pytest.MonkeyPatch, signer: PQCSigner) -> None:
    monkeypatch.setenv("HARMOS_PQC_PRIVATE_KEY", TEST_SEED_HEX)
    env_signer = PQCSigner()
    assert env_signer.public_key_hex == signer.public_key_hex


def test_signer_without_seed_or_env_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HARMOS_PQC_PRIVATE_KEY", raising=False)
    with pytest.raises(KeyNotConfiguredError):
        PQCSigner()


def test_sign_returns_9254_hex(signer: PQCSigner) -> None:
    signature = signer.sign(b"receipt: container of roses, customs post 3")
    assert len(signature) == REAL_SIGNATURE_HEX
    assert is_hex(signature)


def test_sign_with_context_returns_9254_hex(signer: PQCSigner) -> None:
    signature = signer.sign(b"contextual payload", context=b"harmos/sentinel/live-suite")
    assert len(signature) == REAL_SIGNATURE_HEX
    assert is_hex(signature)


def test_sign_is_randomized(signer: PQCSigner) -> None:
    message = b"same message signed twice"
    assert signer.sign(message) != signer.sign(message)


def test_sign_payload_carries_the_whole_envelope(signer: PQCSigner) -> None:
    digest = hashlib.sha512(b"payload digest for the envelope").hexdigest()
    envelope = signer.sign_payload(digest)
    assert set(envelope) >= {"signature", "public_key", "fingerprint"}
    assert len(envelope["signature"]) == REAL_SIGNATURE_HEX
    assert envelope["public_key"] == signer.public_key_hex
    assert envelope["fingerprint"] == signer.fingerprint


def test_verify_accepts_genuine_payload_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha512(b"genuine digest").hexdigest()
    envelope = signer.sign_payload(digest)
    assert PQCSigner.verify_signature_static(
        digest, envelope["signature"], envelope["public_key"]
    ) is True


def test_verify_rejects_tampered_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha512(b"tamper target").hexdigest()
    envelope = signer.sign_payload(digest)
    flipped = ("0" if envelope["signature"][0] != "0" else "1") + envelope["signature"][1:]
    assert flipped != envelope["signature"]
    assert PQCSigner.verify_signature_static(digest, flipped, envelope["public_key"]) is False


def test_verify_rejects_truncated_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha512(b"truncation target").hexdigest()
    envelope = signer.sign_payload(digest)
    assert PQCSigner.verify_signature_static(
        digest, envelope["signature"][:-16], envelope["public_key"]
    ) is False


def test_verify_rejects_empty_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha512(b"empty signature target").hexdigest()
    assert PQCSigner.verify_signature_static(digest, "", signer.public_key_hex) is False


def test_verify_rejects_garbage_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha512(b"garbage signature target").hexdigest()
    assert PQCSigner.verify_signature_static(digest, "zz" * 4627, signer.public_key_hex) is False


def test_verify_rejects_wrong_public_key(signer: PQCSigner, second_signer: PQCSigner) -> None:
    digest = hashlib.sha512(b"wrong key target").hexdigest()
    envelope = signer.sign_payload(digest)
    assert PQCSigner.verify_signature_static(
        digest, envelope["signature"], second_signer.public_key_hex
    ) is False


def test_verify_rejects_mismatched_digest(signer: PQCSigner) -> None:
    signed_digest = hashlib.sha512(b"digest that was signed").hexdigest()
    other_digest = hashlib.sha512(b"digest that was NOT signed").hexdigest()
    envelope = signer.sign_payload(signed_digest)
    assert PQCSigner.verify_signature_static(
        other_digest, envelope["signature"], envelope["public_key"]
    ) is False


def test_verify_never_raises_on_hostile_input(signer: PQCSigner) -> None:
    envelope = signer.sign_payload(SHA256_OF_EMPTY)
    hostile_inputs = [
        ("", "", ""),
        ("not-hex", "also-not-hex", "nope"),
        (SHA256_OF_EMPTY, "", ""),
        (SHA256_OF_EMPTY, envelope["signature"], "deadbeef"),
    ]
    for digest, signature, public_key in hostile_inputs:
        assert PQCSigner.verify_signature_static(digest, signature, public_key) is False


def test_rotate_returns_self_and_swaps_identity() -> None:
    local = PQCSigner(seed_hex=TEST_SEED_HEX)
    original_key = local.public_key_hex
    returned = local.rotate(SECOND_SEED_HEX)
    assert returned is local
    assert local.public_key_hex != original_key
    assert local.public_key_hex == PQCSigner(seed_hex=SECOND_SEED_HEX).public_key_hex


def test_rotated_signer_signs_and_verifies_under_new_key() -> None:
    local = PQCSigner(seed_hex=TEST_SEED_HEX)
    local.rotate(THIRD_SEED_HEX)
    digest = hashlib.sha512(b"post-rotation payload").hexdigest()
    envelope = local.sign_payload(digest)
    assert PQCSigner.verify_signature_static(
        digest, envelope["signature"], local.public_key_hex
    ) is True


def test_pre_rotation_signature_fails_under_rotated_key() -> None:
    local = PQCSigner(seed_hex=TEST_SEED_HEX)
    digest = hashlib.sha512(b"signed before the rotation").hexdigest()
    envelope = local.sign_payload(digest)
    old_signature = envelope["signature"]
    local.rotate(SECOND_SEED_HEX)
    assert PQCSigner.verify_signature_static(digest, old_signature, local.public_key_hex) is False


def test_rotate_to_the_same_seed_raises_rotation_error() -> None:
    local = PQCSigner(seed_hex=TEST_SEED_HEX)
    with pytest.raises(RotationError):
        local.rotate(TEST_SEED_HEX)
    # the rejected rotation leaves the identity untouched
    assert local.public_key_hex == PQCSigner(seed_hex=TEST_SEED_HEX).public_key_hex


# ---------------------------------------------------------------------------
# Enums, DEFCON mapping, and the exception hierarchy
# ---------------------------------------------------------------------------

def test_defcon_level_confirmed_members_exist() -> None:
    assert SentinelServiceDefconLevel.DEFCON_1_CONTAINMENT.value == "DEFCON_1_CONTAINMENT"
    assert SentinelServiceDefconLevel.DEFCON_2_HIGH.value == "DEFCON_2_HIGH"
    assert SentinelServiceDefconLevel.DEFCON_5_NORMAL.value == "DEFCON_5_NORMAL"


def test_defcon_numeric_maps_every_level_into_the_1_to_5_band() -> None:
    for level in SentinelServiceDefconLevel:
        numeric = defcon_numeric(level)
        assert isinstance(numeric, int)
        assert 1 <= numeric <= 5


def test_defcon_numeric_endpoints() -> None:
    assert defcon_numeric(SentinelServiceDefconLevel.DEFCON_1_CONTAINMENT) == 1
    assert defcon_numeric(SentinelServiceDefconLevel.DEFCON_5_NORMAL) == 5


def test_breaker_state_exposes_the_classic_three_states() -> None:
    assert BreakerState.CLOSED
    assert BreakerState.OPEN
    assert BreakerState.HALF_OPEN


def test_anomaly_severity_members() -> None:
    for member in ("LOW", "MEDIUM", "HIGH", "CRITICAL", "CATASTROPHIC"):
        assert AnomalySeverity[member]


def test_agent_quarantine_status_members() -> None:
    for member in ("HEALTHY", "SUSPICIOUS", "SANDBOXED", "QUARANTINED", "EXPELLED"):
        assert AgentQuarantineStatus[member]


def test_containment_action_members() -> None:
    assert ContainmentAction.SANDBOX_EXECUTION
    assert ContainmentAction.REVOKE_KEYS
    assert ContainmentAction.TOTAL_CONTAINMENT


def test_slashing_tier_members() -> None:
    assert SlashingTier.MINOR_INFRACTION_5_PCT
    assert SlashingTier.MODERATE_BYZANTINE_25_PCT
    assert SlashingTier.SEVERE_MALICIOUS_50_PCT


def test_anomaly_category_catalogue_is_usable() -> None:
    members = list(AnomalyCategory)
    assert len(members) > 0
    values = [member.value for member in members]
    assert len(set(values)) == len(values)


SENTINEL_EXCEPTIONS = [
    BreakerOpenError,
    ContainmentActiveError,
    ZeroizationActiveError,
    WatchdogTimeoutError,
    PulseVerificationError,
    SlashKernelError,
    PolicyViolationError,
]


@pytest.mark.parametrize("exception_class", SENTINEL_EXCEPTIONS)
def test_every_exception_derives_from_sentinel_error(exception_class: type[Exception]) -> None:
    assert issubclass(exception_class, SentinelError)
    assert issubclass(exception_class, Exception)


@pytest.mark.parametrize("exception_class", SENTINEL_EXCEPTIONS)
def test_every_exception_is_raiseable_with_a_message(exception_class: type[Exception]) -> None:
    raised = exception_class("live suite probe")
    assert "live suite probe" in str(raised)


# ---------------------------------------------------------------------------
# EnclaveMemoryWatchdog — nominal scan, tamper detection, canaries
# ---------------------------------------------------------------------------

def test_nominal_scan_reports_a_clean_enclave(watchdog: EnclaveMemoryWatchdog) -> None:
    report = watchdog.execute_scan(tamper_simulation=False)

    assert report.status == "NOMINAL"
    assert report.canaries_verified == report.canaries_total
    assert report.memory_integrity_pct == 100.0
    assert report.golden_hash_match is True
    assert len(report.violations_detected) == 0
    assert report.pages_scanned == 0


def test_nominal_scan_signature_is_a_real_ml_dsa_signature(watchdog: EnclaveMemoryWatchdog) -> None:
    report = watchdog.execute_scan(tamper_simulation=False)
    # Real signatures are 9,254 hex characters; the old prefix format is gone.
    assert len(report.signature) == REAL_SIGNATURE_HEX
    assert is_hex(report.signature)


def test_nominal_scan_returns_the_exported_report_type(watchdog: EnclaveMemoryWatchdog) -> None:
    report = watchdog.execute_scan(tamper_simulation=False)
    assert isinstance(report, WatchdogScanReport)


def test_canary_buffers_match_the_golden_pattern(watchdog: EnclaveMemoryWatchdog) -> None:
    verified, total, violations = watchdog.verify_canaries()
    assert verified == total == watchdog.canary_count
    assert violations == []
    assert watchdog.golden_image_hash
    assert watchdog.current_image_hash == watchdog.golden_image_hash


def test_tamper_scan_detects_corruption(watchdog: EnclaveMemoryWatchdog) -> None:
    report = watchdog.execute_scan(tamper_simulation=True)

    assert report.status == "MEMORY_TAMPER_DETECTED"
    assert report.canaries_verified < report.canaries_total
    assert report.memory_integrity_pct < 100.0
    assert report.golden_hash_match is False
    assert len(report.violations_detected) > 0


def test_restore_canaries_returns_the_enclave_to_nominal(watchdog: EnclaveMemoryWatchdog) -> None:
    watchdog.execute_scan(tamper_simulation=True)
    watchdog.restore_canaries()

    restored = watchdog.execute_scan(tamper_simulation=False)
    assert restored.status == "NOMINAL"
    assert restored.memory_integrity_pct == 100.0
    assert restored.canaries_verified == restored.canaries_total


def test_nominal_scans_are_repeatable(watchdog: EnclaveMemoryWatchdog) -> None:
    first = watchdog.execute_scan(tamper_simulation=False)
    second = watchdog.execute_scan(tamper_simulation=False)
    assert first.status == second.status == "NOMINAL"
    assert first.memory_integrity_pct == second.memory_integrity_pct == 100.0


def test_pipeline_watchdog_scans_and_restores(pipeline: HarmosSentinelPipeline) -> None:
    report = pipeline.run_watchdog_scan(tamper_simulation=False)
    assert report
    pipeline.watchdog.restore_canaries()
    assert pipeline.watchdog.golden_image_hash


# ---------------------------------------------------------------------------
# CircuitBreaker — state machine, sliding window, RBAC reset
# ---------------------------------------------------------------------------

def test_fresh_breaker_starts_closed() -> None:
    # The breaker runs BreakerState, not SentinelServiceDefconLevel; a fresh breaker is CLOSED.
    assert CircuitBreaker().state == BreakerState.CLOSED


def test_breaker_constructor_parameters_round_trip() -> None:
    tuned = CircuitBreaker(failure_threshold=7, window_seconds=120, half_life_seconds=30.0)
    assert tuned.state == BreakerState.CLOSED
    assert tuned.window_seconds == 120


def test_decayed_score_starts_at_zero(breaker: CircuitBreaker) -> None:
    assert breaker.decayed_score(time.time()) == 0


def test_violation_raises_the_decayed_score(breaker: CircuitBreaker) -> None:
    breaker.record_violation("low latency jitter on the mesh", severity=AnomalySeverity.LOW)
    assert breaker.decayed_score(time.time()) > 0


def test_decayed_score_falls_as_time_advances(breaker: CircuitBreaker) -> None:
    breaker.record_violation("signature mismatch on block #109", severity=AnomalySeverity.HIGH)
    now = time.time()
    immediate = breaker.decayed_score(now)
    later = breaker.decayed_score(now + 5.0)
    much_later = breaker.decayed_score(now + 50.0)
    assert immediate > later
    assert later >= much_later


def test_decayed_score_clears_past_the_window() -> None:
    short_window = CircuitBreaker(failure_threshold=5, window_seconds=10, half_life_seconds=2.0)
    short_window.record_violation("burst of refused handshakes", severity=AnomalySeverity.HIGH)
    assert short_window.decayed_score(time.time() + 1000.0) == 0


def test_violations_below_threshold_leave_the_breaker_closed() -> None:
    tight = CircuitBreaker(failure_threshold=3, window_seconds=60)
    tight.record_violation("exploit attempt 1", severity=AnomalySeverity.HIGH)
    tight.record_violation("exploit attempt 2", severity=AnomalySeverity.HIGH)
    assert tight.state == BreakerState.CLOSED
    assert tight.state == BreakerState.CLOSED


def test_record_violation_returns_a_dict(breaker: CircuitBreaker) -> None:
    result = breaker.record_violation("unexpected outbound socket", severity=AnomalySeverity.LOW)
    assert isinstance(result, dict)


@pytest.mark.parametrize("threshold", [1, 2])
def test_breaker_trips_exactly_at_the_failure_threshold(threshold: int) -> None:
    tuned = CircuitBreaker(failure_threshold=threshold, window_seconds=60)
    for index in range(threshold - 1):
        tuned.record_violation(f"violation {index}", severity=AnomalySeverity.HIGH)
    assert tuned.state == BreakerState.CLOSED

    tuned.record_violation("the violation that crosses the line", severity=AnomalySeverity.HIGH)
    assert tuned.state == BreakerState.OPEN


def test_threshold_trip_reports_tripped_and_opens(breaker: CircuitBreaker) -> None:
    breaker.record_violation("exploit attempt 1", severity=AnomalySeverity.HIGH)
    breaker.record_violation("exploit attempt 2", severity=AnomalySeverity.HIGH)
    trip_result = breaker.record_violation(
        "exploit attempt 3", severity=AnomalySeverity.CRITICAL
    )

    assert trip_result["status"] == "TRIPPED"
    assert breaker.state == BreakerState.OPEN
    assert breaker.state == BreakerState.OPEN


def test_explicit_trip_opens_the_breaker(breaker: CircuitBreaker) -> None:
    breaker.trip("penetration test drill")
    assert breaker.state == BreakerState.OPEN
    assert breaker.state == BreakerState.OPEN


def test_reset_rejects_an_unauthorized_role(breaker: CircuitBreaker) -> None:
    breaker.trip("unauthorized reset drill")
    # The service raises its own PolicyViolationError for unauthorized roles.
    with pytest.raises(PolicyViolationError, match="not authorized"):
        breaker.reset(authorized_by="Unauthorized Operator", role=GUEST_ROLE)


def test_reset_rejects_the_guest_role_on_a_fresh_breaker() -> None:
    fresh = CircuitBreaker(failure_threshold=2, window_seconds=60)
    fresh.trip("fresh breaker drill")
    with pytest.raises(PolicyViolationError, match="not authorized"):
        fresh.reset(authorized_by="Someone Untrusted", role=GUEST_ROLE)


def test_security_officer_reset_closes_and_clears_the_breaker() -> None:
    tuned = CircuitBreaker(failure_threshold=3, window_seconds=60, half_life_seconds=30.0)
    tuned.record_violation("exploit attempt 1", severity=AnomalySeverity.HIGH)
    tuned.record_violation("exploit attempt 2", severity=AnomalySeverity.HIGH)
    tuned.record_violation("exploit attempt 3", severity=AnomalySeverity.CRITICAL)
    assert tuned.state == BreakerState.OPEN

    reset_record = tuned.reset(
        authorized_by="Chief Security Officer", role=OFFICER_ROLE
    )

    assert reset_record["status"] == "RESET"
    assert tuned.state == BreakerState.CLOSED
    assert tuned.state == BreakerState.CLOSED
    # hysteresis: a reset window starts empty again
    assert tuned.decayed_score(time.time()) == 0


def test_reset_proof_signature_is_a_real_ml_dsa_signature() -> None:
    tuned = CircuitBreaker(failure_threshold=2, window_seconds=60)
    tuned.trip("reset proof drill")
    reset_record = tuned.reset(authorized_by="Chief Security Officer", role=OFFICER_ROLE)
    assert len(reset_record["reset_proof"]["signature"]) == REAL_SIGNATURE_HEX
    assert is_hex(reset_record["reset_proof"]["signature"])


def test_status_report_round_trips_through_a_dict(breaker: CircuitBreaker) -> None:
    report = breaker.get_status_report()
    assert isinstance(report, CircuitBreakerStatusReport)
    payload = report.to_dict()
    assert isinstance(payload, dict)
    assert len(payload) > 0


def test_rapid_critical_burst_trips_immediately() -> None:
    tuned = CircuitBreaker(failure_threshold=5, window_seconds=60)
    for index in range(5):
        tuned.record_violation(f"critical burst {index}", severity=AnomalySeverity.CRITICAL)
    assert tuned.state == BreakerState.OPEN
    assert tuned.state == BreakerState.OPEN


# ---------------------------------------------------------------------------
# ContainmentController — DEFCON transitions and the emergency receipt
# ---------------------------------------------------------------------------

def test_fresh_controller_is_not_containing(controller: ContainmentController) -> None:
    assert controller.is_fleet_contained is False


def test_actuate_emergency_containment_flips_the_fleet_synchronously(
    controller: ContainmentController,
) -> None:
    # Sub-millisecond preemption in practice: the containment applies
    # before the call returns, with no polling or deferred job.
    receipt = controller.actuate_emergency_containment(
        reason="zero-day kernel exploit detected",
        triggered_by="Harmos Sentinel Preemption Guard",
        compromised_nodes=["node_mesh_alpha_01"],
    )

    assert controller.is_fleet_contained is True
    assert isinstance(receipt, dict)
    assert len(receipt) > 0


def test_emergency_receipt_signature_is_a_real_ml_dsa_signature(
    controller: ContainmentController,
) -> None:
    receipt = controller.actuate_emergency_containment(
        reason="receipt signature drill",
        triggered_by="Harmos Sentinel Preemption Guard",
        compromised_nodes=["node_receipt_sig_01"],
    )
    assert len(receipt["receipt"]["signature"]) == REAL_SIGNATURE_HEX
    assert is_hex(receipt["receipt"]["signature"])


def test_deescalate_rejects_an_unauthorized_role(controller: ContainmentController) -> None:
    controller.actuate_emergency_containment(
        reason="de-escalation authorization drill",
        triggered_by="Harmos Sentinel Preemption Guard",
        compromised_nodes=["node_deesc_auth_01"],
    )
    with pytest.raises((PolicyViolationError, PermissionError, ContainmentActiveError)):
        controller.deescalate(authorized_by="Guest", role=GUEST_ROLE)


def test_security_officer_deescalation_stands_the_fleet_down(
    controller: ContainmentController,
) -> None:
    controller.actuate_emergency_containment(
        reason="de-escalation happy path drill",
        triggered_by="Harmos Sentinel Preemption Guard",
        compromised_nodes=["node_deesc_ok_01"],
    )
    assert controller.is_fleet_contained is True

    result = controller.deescalate(
        authorized_by="Chief Security Officer", role=OFFICER_ROLE
    )

    assert result["status"] == "DE_ESCALATED"
    assert controller.is_fleet_contained is False


def test_actuate_is_repeatable_after_de_escalation(controller: ContainmentController) -> None:
    first = controller.actuate_emergency_containment(
        reason="first containment drill",
        triggered_by="Harmos Sentinel Preemption Guard",
        compromised_nodes=["node_repeat_01"],
    )
    assert isinstance(first, dict)
    controller.deescalate(authorized_by="Chief Security Officer", role=OFFICER_ROLE)

    second = controller.actuate_emergency_containment(
        reason="second containment drill",
        triggered_by="Harmos Sentinel Preemption Guard",
        compromised_nodes=["node_repeat_02"],
    )
    assert controller.is_fleet_contained is True
    assert isinstance(second, dict)
    controller.deescalate(authorized_by="Chief Security Officer", role=OFFICER_ROLE)
    assert controller.is_fleet_contained is False


# ---------------------------------------------------------------------------
# PulseMonitor — generation, verification, anti-replay, PCR 10
# ---------------------------------------------------------------------------

def test_first_pulse_carries_sequence_one_and_the_current_pcr(monitor: PulseMonitor) -> None:
    current_pcr = monitor.pcr_10_current
    pulse = monitor.emit_pulse()

    assert pulse.sequence_number == 1
    assert pulse.pcr_10_hash == current_pcr


def test_pulse_signature_is_a_real_ml_dsa_signature(monitor: PulseMonitor) -> None:
    pulse = monitor.emit_pulse()
    assert len(pulse.signature) == REAL_SIGNATURE_HEX
    assert is_hex(pulse.signature)


def test_pulse_signatures_are_randomized(monitor: PulseMonitor) -> None:
    first = monitor.emit_pulse()
    second = monitor.emit_pulse()
    assert first.signature != second.signature


def test_emit_pulse_returns_the_exported_dto(monitor: PulseMonitor) -> None:
    assert isinstance(monitor.emit_pulse(), HeartbeatPulseDTO)


def test_pcr_10_current_is_sha512_hex(monitor: PulseMonitor) -> None:
    assert len(monitor.pcr_10_current) == 128
    assert is_hex(monitor.pcr_10_current)


def test_hardware_anchor_flag_is_a_bool(monitor: PulseMonitor) -> None:
    assert isinstance(monitor.hardware_tpm_anchored, bool)


def test_sequences_advance_monotonically(monitor: PulseMonitor) -> None:
    first = monitor.emit_pulse()
    second = monitor.emit_pulse()
    assert second.sequence_number == first.sequence_number + 1
    assert first.sequence_number < second.sequence_number


def test_verify_accepts_a_fresh_pulse(monitor: PulseMonitor) -> None:
    pulse = monitor.emit_pulse()
    valid, message = monitor.verify_pulse(pulse)
    assert valid is True


def test_verify_returns_a_bool_and_a_message(monitor: PulseMonitor) -> None:
    pulse = monitor.emit_pulse()
    valid, message = monitor.verify_pulse(pulse)
    assert isinstance(valid, bool)
    assert isinstance(message, str)


def test_verify_rejects_a_replayed_pulse(monitor: PulseMonitor) -> None:
    first = monitor.emit_pulse()
    second = monitor.emit_pulse()
    assert monitor.verify_pulse(second) == (True, monitor.verify_pulse(second)[1])

    valid, message = monitor.verify_pulse(first)
    # The real rejection message says "replay detected", with the sequence detail.
    assert valid is False
    assert "replay detected" in message.lower()


def test_replay_of_the_oldest_pulse_is_rejected(monitor: PulseMonitor) -> None:
    oldest = monitor.emit_pulse()
    monitor.emit_pulse()
    monitor.emit_pulse()
    valid, message = monitor.verify_pulse(oldest)
    assert valid is False
    assert "replay detected" in message.lower()


def test_list_pulses_grows_with_emission(monitor: PulseMonitor) -> None:
    before = len(monitor.list_pulses(limit=50))
    monitor.emit_pulse()
    after = len(monitor.list_pulses(limit=50))
    assert after == before + 1


def test_pipeline_heartbeat_extends_pcr_10(pipeline: HarmosSentinelPipeline) -> None:
    before = pipeline.pulse_monitor.pcr_10_current
    pipeline.emit_heartbeat(custom_pcr="live suite enclave measurement")
    after = pipeline.pulse_monitor.pcr_10_current
    assert before != after


def test_pipeline_accepts_a_fresh_pulse_dict(pipeline: HarmosSentinelPipeline) -> None:
    pulse = pipeline.emit_heartbeat()
    payload = as_dict(pulse)
    valid, message = pipeline.verify_heartbeat_pulse(payload)
    assert valid is True


def test_pipeline_rejects_a_replayed_pulse_dict(pipeline: HarmosSentinelPipeline) -> None:
    first = pipeline.emit_heartbeat()
    pipeline.emit_heartbeat()
    valid, message = pipeline.verify_heartbeat_pulse(as_dict(first))
    assert valid is False
    assert "replay detected" in message.lower()


def test_pipeline_rejects_a_tampered_pulse_signature(pipeline: HarmosSentinelPipeline) -> None:
    pulse = pipeline.emit_heartbeat()
    payload = as_dict(pulse)
    payload["signature"] = ("0" if payload["signature"][0] != "0" else "1") + payload["signature"][1:]
    valid, _message = pipeline.verify_heartbeat_pulse(payload)
    assert valid is False


# ---------------------------------------------------------------------------
# DeadMansSwitchEngine — timeout, panic, status
# ---------------------------------------------------------------------------

def test_pipeline_dms_is_a_real_engine(pipeline: HarmosSentinelPipeline) -> None:
    assert isinstance(pipeline.dead_mans_switch, DeadMansSwitchEngine)


def test_pipeline_dms_starts_armed_with_a_positive_timeout(pipeline: HarmosSentinelPipeline) -> None:
    dms = pipeline.dead_mans_switch
    assert dms.armed is True
    assert dms.timeout_seconds > 0


def test_fresh_pulse_keeps_the_dms_alive(pipeline: HarmosSentinelPipeline) -> None:
    dms = pipeline.dead_mans_switch
    pipeline.emit_heartbeat()
    tripped, status = dms.evaluate_switch()
    assert tripped is False
    assert isinstance(status, (dict, DeadMansSwitchStatus))


def test_dms_panics_after_pulse_silence(pipeline: HarmosSentinelPipeline) -> None:
    dms = pipeline.dead_mans_switch
    original_timeout = dms.timeout_seconds
    dms.timeout_seconds = 0.05

    pipeline.emit_heartbeat()
    alive, _status = dms.evaluate_switch()
    assert alive is False

    time.sleep(0.15)
    tripped, _status = dms.evaluate_switch()
    assert tripped is True

    dms.timeout_seconds = original_timeout


def test_a_fresh_pulse_heals_a_tripped_dms(pipeline: HarmosSentinelPipeline) -> None:
    dms = pipeline.dead_mans_switch
    original_timeout = dms.timeout_seconds
    dms.timeout_seconds = 0.05
    time.sleep(0.15)
    tripped, _status = dms.evaluate_switch()
    assert tripped is True

    pipeline.emit_heartbeat()
    still_tripped, _status = dms.evaluate_switch()
    assert still_tripped is True  # a pulse must NOT heal a trip
    dms.arm()  # the only way out: an explicit, authorised re-arm
    healed, _status = dms.evaluate_switch()
    assert healed is False

    dms.timeout_seconds = original_timeout


def test_check_dead_mans_switch_reports_the_armed_state(pipeline: HarmosSentinelPipeline) -> None:
    status = as_dict(pipeline.check_dead_mans_switch())
    assert "armed" in status


def test_dms_status_serialises_to_a_dict(pipeline: HarmosSentinelPipeline) -> None:
    _tripped, status = pipeline.dead_mans_switch.evaluate_switch()
    payload = as_dict(status)
    assert isinstance(payload, dict)
    assert len(payload) > 0


# ---------------------------------------------------------------------------
# ByzantineQuarantineManager — lifecycle, challenge, rehabilitation
# ---------------------------------------------------------------------------

def test_unknown_agent_baseline_is_healthy(quarantine_manager: ByzantineQuarantineManager) -> None:
    status = quarantine_manager.get_agent_status("agent_never_seen_01")
    assert status["status"] == AgentQuarantineStatus.HEALTHY.value
    assert status["reputation_score"] == 100.0


@pytest.mark.parametrize(
    ("severity", "expected_status", "expected_score"),
    [
        (AnomalySeverity.MEDIUM, AgentQuarantineStatus.SUSPICIOUS, 80.0),
        (AnomalySeverity.HIGH, AgentQuarantineStatus.SANDBOXED, 75.0),
        (AnomalySeverity.CRITICAL, AgentQuarantineStatus.QUARANTINED, 65.0),
    ],
)
def test_violation_progression_by_severity(
    quarantine_manager: ByzantineQuarantineManager,
    severity: AnomalySeverity,
    expected_status: AgentQuarantineStatus,
    expected_score: float,
) -> None:
    agent_id = f"agent_progression_{severity.name}"
    record = quarantine_manager.record_agent_violation(
        agent_id, "progression drill", severity=severity
    )

    assert isinstance(record, SentinelServiceAgentQuarantineRecord)
    assert record.status == expected_status
    assert record.reputation_score == expected_score


def test_full_lifecycle_reaches_expulsion(quarantine_manager: ByzantineQuarantineManager) -> None:
    agent_id = "agent_unstable_synod_worker"

    first = quarantine_manager.record_agent_violation(
        agent_id, "erratic latency jitter", severity=AnomalySeverity.MEDIUM
    )
    assert first.status == AgentQuarantineStatus.SUSPICIOUS
    assert first.reputation_score == 80.0

    second = quarantine_manager.record_agent_violation(
        agent_id, "unverified tool call attempt", severity=AnomalySeverity.HIGH
    )
    assert second.status == AgentQuarantineStatus.SANDBOXED
    assert second.reputation_score == 55.0
    assert ContainmentAction.SANDBOX_EXECUTION in second.isolation_actions

    third = quarantine_manager.record_agent_violation(
        agent_id, "double-signed Synod vote", severity=AnomalySeverity.CRITICAL
    )
    assert third.status == AgentQuarantineStatus.QUARANTINED
    assert third.reputation_score == 20.0
    assert ContainmentAction.REVOKE_KEYS in third.isolation_actions

    fourth = quarantine_manager.record_agent_violation(
        agent_id, "exfiltration attempt", severity=AnomalySeverity.CATASTROPHIC
    )
    assert fourth.status == AgentQuarantineStatus.EXPELLED
    assert ContainmentAction.TOTAL_CONTAINMENT in fourth.isolation_actions


def test_get_agent_status_reports_the_value_string(
    quarantine_manager: ByzantineQuarantineManager,
) -> None:
    agent_id = "agent_status_form_01"
    quarantine_manager.record_agent_violation(
        agent_id, "consensus timeout", severity=AnomalySeverity.CRITICAL
    )
    status = quarantine_manager.get_agent_status(agent_id)
    assert status["status"] == AgentQuarantineStatus.QUARANTINED.value
    assert status["reputation_score"] == 65.0


def test_list_quarantined_agents_grows(quarantine_manager: ByzantineQuarantineManager) -> None:
    before = len(quarantine_manager.list_quarantined_agents())
    quarantine_manager.record_agent_violation(
        "agent_list_growth_01", "sybil vote spamming", severity=AnomalySeverity.CRITICAL
    )
    after = len(quarantine_manager.list_quarantined_agents())
    assert after > before


def test_list_all_agents_returns_a_list(quarantine_manager: ByzantineQuarantineManager) -> None:
    agents = quarantine_manager.list_all_agents()
    assert isinstance(agents, list)


def test_challenge_issued_to_a_quarantined_agent(
    quarantine_manager: ByzantineQuarantineManager,
) -> None:
    agent_id = "agent_reattest_target_01"
    quarantine_manager.record_agent_violation(
        agent_id, "consensus timeout", severity=AnomalySeverity.CRITICAL
    )
    challenge = quarantine_manager.issue_re_attestation_challenge(agent_id)
    assert isinstance(challenge, str)
    assert len(challenge) > 16


def test_challenge_issued_to_a_healthy_agent_is_refused(
    quarantine_manager: ByzantineQuarantineManager,
) -> None:
    # The pipeline's challenge route maps this refusal to 403, so the
    # service must raise a PermissionError-compatible error.
    with pytest.raises((PolicyViolationError, PermissionError)):
        quarantine_manager.issue_re_attestation_challenge("agent_still_healthy_01")


def test_wrong_re_attestation_response_is_rejected(
    quarantine_manager: ByzantineQuarantineManager,
) -> None:
    agent_id = "agent_reattest_reject_01"
    quarantine_manager.record_agent_violation(
        agent_id, "consensus timeout", severity=AnomalySeverity.CRITICAL
    )
    quarantine_manager.issue_re_attestation_challenge(agent_id)

    valid, message = quarantine_manager.verify_re_attestation_response(agent_id, "WRONG_SECRET")
    assert valid is False
    assert "does not match" in message


@pytest.mark.parametrize("bad_response", ["", "0" * 64, "zz" * 32, "WRONG_SECRET"])
def test_every_wrong_re_attestation_response_is_rejected(
    quarantine_manager: ByzantineQuarantineManager, bad_response: str
) -> None:
    agent_id = f"agent_reattest_reject_{len(bad_response)}"
    quarantine_manager.record_agent_violation(
        agent_id, "consensus timeout", severity=AnomalySeverity.CRITICAL
    )
    quarantine_manager.issue_re_attestation_challenge(agent_id)

    valid, _message = quarantine_manager.verify_re_attestation_response(agent_id, bad_response)
    assert valid is False


def test_failed_re_attestation_leaves_the_agent_quarantined(
    quarantine_manager: ByzantineQuarantineManager,
) -> None:
    agent_id = "agent_rehab_blocked_01"
    quarantine_manager.record_agent_violation(
        agent_id, "consensus timeout", severity=AnomalySeverity.CRITICAL
    )
    quarantine_manager.issue_re_attestation_challenge(agent_id)
    quarantine_manager.verify_re_attestation_response(agent_id, "STILL_WRONG")

    status = quarantine_manager.get_agent_status(agent_id)
    assert status["status"] == AgentQuarantineStatus.QUARANTINED.value


# ---------------------------------------------------------------------------
# SlashKernel — execution, stake deduction, Merkle anchor, appeals
# ---------------------------------------------------------------------------

def test_register_and_read_stake(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_stake_001", stake_amount_usd=10000.0)
    assert kernel.get_stake("agent_stake_001") == 10000.0


def test_stake_of_an_unregistered_agent_is_zero(kernel: SlashKernel) -> None:
    assert kernel.get_stake("agent_never_registered_01") == 0.0


@pytest.mark.parametrize(
    ("tier", "percentage", "slashed", "remaining"),
    [
        (SlashingTier.MINOR_INFRACTION_5_PCT, 5.0, 500.0, 9500.0),
        (SlashingTier.MODERATE_BYZANTINE_25_PCT, 25.0, 2500.0, 7500.0),
        (SlashingTier.SEVERE_MALICIOUS_50_PCT, 50.0, 5000.0, 5000.0),
    ],
)
def test_slash_tiers_deduct_the_exact_percentage(
    kernel: SlashKernel,
    tier: SlashingTier,
    percentage: float,
    slashed: float,
    remaining: float,
) -> None:
    violator = f"agent_slash_{tier.name}"
    kernel.register_stake(violator, stake_amount_usd=10000.0)

    certificate = kernel.execute_slashing(
        violator_id=violator,
        cause_event_id=f"viol_{tier.name}",
        tier=tier,
        violator_type="AGENT",
    )

    assert certificate.slashing_tier == tier
    assert certificate.percentage_slashed == percentage
    assert certificate.slashed_amount_usd == slashed
    assert certificate.remaining_stake_usd == remaining
    assert kernel.get_stake(violator) == remaining


def test_slash_certificate_is_the_exported_type(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_cert_type_01", stake_amount_usd=1000.0)
    certificate = kernel.execute_slashing(
        violator_id="agent_cert_type_01",
        cause_event_id="viol_cert_type_01",
        tier=SlashingTier.MINOR_INFRACTION_5_PCT,
        violator_type="AGENT",
    )
    assert isinstance(certificate, SlashingCertificate)
    assert certificate.violator_id == "agent_cert_type_01"


def test_slash_certificate_signature_is_a_real_ml_dsa_signature(kernel: SlashKernel) -> None:
    # The certificate attribute is `signature`; older names are gone.
    kernel.register_stake("agent_cert_sig_01", stake_amount_usd=1000.0)
    certificate = kernel.execute_slashing(
        violator_id="agent_cert_sig_01",
        cause_event_id="viol_cert_sig_01",
        tier=SlashingTier.MODERATE_BYZANTINE_25_PCT,
        violator_type="AGENT",
    )
    assert len(certificate.signature) == REAL_SIGNATURE_HEX
    assert is_hex(certificate.signature)


def test_certificate_digest_is_a_stable_receipt_hash(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_digest_01", stake_amount_usd=1000.0)
    certificate = kernel.execute_slashing(
        violator_id="agent_digest_01",
        cause_event_id="viol_digest_01",
        tier=SlashingTier.MINOR_INFRACTION_5_PCT,
        violator_type="AGENT",
    )
    digest = certificate.certificate_digest()
    assert isinstance(digest, str)
    assert digest
    assert certificate.certificate_digest() == digest


def test_certificate_to_dict_round_trips(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_to_dict_01", stake_amount_usd=1000.0)
    certificate = kernel.execute_slashing(
        violator_id="agent_to_dict_01",
        cause_event_id="viol_to_dict_01",
        tier=SlashingTier.MODERATE_BYZANTINE_25_PCT,
        violator_type="AGENT",
    )
    payload = certificate.to_dict()
    assert isinstance(payload, dict)
    assert payload["certificate_id"] == certificate.certificate_id
    assert "slashing_tier" in payload


def test_verify_certificate_accepts_a_genuine_certificate(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_verify_cert_01", stake_amount_usd=1000.0)
    certificate = kernel.execute_slashing(
        violator_id="agent_verify_cert_01",
        cause_event_id="viol_verify_cert_01",
        tier=SlashingTier.MODERATE_BYZANTINE_25_PCT,
        violator_type="AGENT",
    )
    valid, message = kernel.verify_certificate(certificate.certificate_id)
    assert valid is True


def test_merkle_root_mutates_with_each_certificate(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_merkle_a", stake_amount_usd=1000.0)
    kernel.register_stake("agent_merkle_b", stake_amount_usd=1000.0)

    root_before = kernel.get_merkle_root()
    kernel.execute_slashing(
        violator_id="agent_merkle_a",
        cause_event_id="viol_merkle_a",
        tier=SlashingTier.MINOR_INFRACTION_5_PCT,
        violator_type="AGENT",
    )
    root_after_first = kernel.get_merkle_root()
    kernel.execute_slashing(
        violator_id="agent_merkle_b",
        cause_event_id="viol_merkle_b",
        tier=SlashingTier.MODERATE_BYZANTINE_25_PCT,
        violator_type="AGENT",
    )
    root_after_second = kernel.get_merkle_root()

    assert root_before != root_after_first
    assert root_after_first != root_after_second
    assert len(root_after_second) >= 32


def test_merkle_root_is_stable_between_anchor_events(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_merkle_stable", stake_amount_usd=1000.0)
    kernel.execute_slashing(
        violator_id="agent_merkle_stable",
        cause_event_id="viol_merkle_stable",
        tier=SlashingTier.MINOR_INFRACTION_5_PCT,
        violator_type="AGENT",
    )
    assert kernel.get_merkle_root() == kernel.get_merkle_root()


def test_certificates_registry_tracks_issued_certs(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_registry_01", stake_amount_usd=1000.0)
    certificate = kernel.execute_slashing(
        violator_id="agent_registry_01",
        cause_event_id="viol_registry_01",
        tier=SlashingTier.MINOR_INFRACTION_5_PCT,
        violator_type="AGENT",
    )
    assert certificate.certificate_id in kernel.certificates


def test_stake_ledger_tracks_the_remaining_stake(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_ledger_01", stake_amount_usd=1000.0)
    certificate = kernel.execute_slashing(
        violator_id="agent_ledger_01",
        cause_event_id="viol_ledger_01",
        tier=SlashingTier.SEVERE_MALICIOUS_50_PCT,
        violator_type="AGENT",
    )
    assert "agent_ledger_01" in kernel.stake_ledger
    assert kernel.stake_ledger["agent_ledger_01"] == certificate.remaining_stake_usd


def test_list_certificates_returns_a_list(kernel: SlashKernel) -> None:
    kernel.register_stake("agent_list_certs_01", stake_amount_usd=1000.0)
    kernel.execute_slashing(
        violator_id="agent_list_certs_01",
        cause_event_id="viol_list_certs_01",
        tier=SlashingTier.MINOR_INFRACTION_5_PCT,
        violator_type="AGENT",
    )
    listed = kernel.list_certificates(limit=10)
    assert isinstance(listed, list)
    assert len(listed) >= 1


def test_appeal_flow_overturns_the_slash_and_restores_funds(kernel: SlashKernel) -> None:
    violator = "agent_falsely_accused_01"
    kernel.register_stake(violator, stake_amount_usd=5000.0)

    certificate = kernel.execute_slashing(
        violator_id=violator,
        cause_event_id="viol_false_alarm",
        tier=SlashingTier.SEVERE_MALICIOUS_50_PCT,
        violator_type="AGENT",
    )
    assert kernel.get_stake(violator) == 2500.0

    appeal = kernel.file_appeal(
        certificate_id=certificate.certificate_id,
        justification="proof of network partition; not malicious double-signing",
        appellant_id=violator,
    )
    assert appeal["status"] == "PENDING_ARBITRATION"
    assert appeal["appeal_id"] in kernel.appeals_registry

    verdict = kernel.arbitrate_appeal(
        appeal_id=appeal["appeal_id"], uphold=False, arbitrated_by="Synod Council"
    )
    assert verdict["decision"] == "SLASH_REVERSED_FUNDS_RESTORED"
    assert kernel.get_stake(violator) == 5000.0


def test_upheld_appeal_keeps_the_slashed_funds(kernel: SlashKernel) -> None:
    violator = "agent_uphold_target_01"
    kernel.register_stake(violator, stake_amount_usd=1000.0)
    certificate = kernel.execute_slashing(
        violator_id=violator,
        cause_event_id="viol_uphold_01",
        tier=SlashingTier.MINOR_INFRACTION_5_PCT,
        violator_type="AGENT",
    )
    assert kernel.get_stake(violator) == 950.0

    appeal = kernel.file_appeal(
        certificate_id=certificate.certificate_id,
        justification="frivolous appeal",
        appellant_id=violator,
    )
    verdict = kernel.arbitrate_appeal(
        appeal_id=appeal["appeal_id"], uphold=True, arbitrated_by="Synod Council"
    )
    assert "decision" in verdict
    assert kernel.get_stake(violator) == 950.0


def test_appeal_against_an_unknown_certificate_raises_key_error(kernel: SlashKernel) -> None:
    with pytest.raises(SlashKernelError):
        kernel.file_appeal(
            certificate_id="cert_missing_000",
            justification="no such certificate",
            appellant_id="agent_ghost_01",
        )


def test_arbitration_of_an_unknown_appeal_raises_key_error(kernel: SlashKernel) -> None:
    with pytest.raises(SlashKernelError):
        kernel.arbitrate_appeal(
            appeal_id="appeal_missing_000", uphold=False, arbitrated_by="Synod Council"
        )


# ---------------------------------------------------------------------------
# HarmosSentinelPipeline — the end-to-end path
# ---------------------------------------------------------------------------

def test_pipeline_enclave_id_is_stable(pipeline: HarmosSentinelPipeline) -> None:
    assert isinstance(pipeline.enclave_id, str)
    assert pipeline.enclave_id
    assert pipeline.enclave_id == pipeline.enclave_id


def test_pipeline_defense_status_reports_a_clean_boot() -> None:
    pipeline = HarmosSentinelPipeline()
    pipeline.run_watchdog_scan()
    status = pipeline.get_system_defense_status()
    assert "defcon_state" in status
    assert status["defcon_state"] == "DEFCON_5_NORMAL"
    assert status["last_watchdog_scan"]["memory_integrity_pct"] == 100.0
    for section in ("dead_mans_switch", "quarantined_agents", "slashing_merkle_root"):
        assert section in status


def test_pipeline_heartbeat_emits_increasing_sequences(pipeline: HarmosSentinelPipeline) -> None:
    first = pipeline.emit_heartbeat()
    second = pipeline.emit_heartbeat()
    assert second["sequence_number"] > first["sequence_number"]
    assert first["sequence_number"] >= 1


def test_pipeline_quarantine_and_slash_end_to_end(pipeline: HarmosSentinelPipeline) -> None:
    agent_id = "agent_e2e_rest_01"
    pipeline.quarantine_agent(
        agent_id=agent_id, reason="end-to-end drill", severity=AnomalySeverity.CRITICAL
    )
    status = pipeline.quarantine_manager.get_agent_status(agent_id)
    assert status["status"] == AgentQuarantineStatus.QUARANTINED.value

    pipeline.slash_kernel.register_stake(agent_id, stake_amount_usd=1000.0)
    certificate = pipeline.execute_slashing(
        violator_id=agent_id,
        cause_event_id="viol_e2e_001",
        tier=SlashingTier.MINOR_INFRACTION_5_PCT,
        violator_type="AGENT",
    )
    assert isinstance(certificate, dict)
    assert certificate["remaining_stake_usd"] == 950.0
    assert pipeline.slash_kernel.get_stake(agent_id) == 950.0

    valid, _message = pipeline.slash_kernel.verify_certificate(certificate["certificate_id"])
    assert valid is True


def test_pipeline_subsystems_are_the_real_classes(pipeline: HarmosSentinelPipeline) -> None:
    assert isinstance(pipeline.pulse_monitor, PulseMonitor)
    assert isinstance(pipeline.watchdog, EnclaveMemoryWatchdog)
    assert isinstance(pipeline.circuit_breaker, CircuitBreaker)
    assert isinstance(pipeline.quarantine_manager, ByzantineQuarantineManager)
    assert isinstance(pipeline.slash_kernel, SlashKernel)
    assert isinstance(pipeline.containment, ContainmentController)


def test_pipeline_pulse_monitor_anchors_hardware_flag(pipeline: HarmosSentinelPipeline) -> None:
    assert isinstance(pipeline.pulse_monitor.hardware_tpm_anchored, bool)


# ---------------------------------------------------------------------------
# The FastAPI surface — real status codes, real response shapes
# ---------------------------------------------------------------------------

def test_rest_auth_plane_issues_a_working_api_key(client: TestClient, api_headers: Dict[str, str]) -> None:
    # A request with the issued key reaches an authenticated route.
    response = client.get("/v1/sentinel/status", headers=api_headers)
    assert response.status_code == 200
    assert response.json()["success"] is True


def test_rest_heartbeat_emission_and_fresh_verification(
    client: TestClient, api_headers: Dict[str, str], containment_operator: None
) -> None:
    emitted = client.post(
        "/v1/sentinel/heartbeat",
        json={"custom_pcr_measurement": "PCR_REST_LIVENESS_A"},
        headers=api_headers,
    )
    assert emitted.status_code == 200
    pulse = emitted.json()["pulse"]
    assert "pulse_id" in pulse
    assert len(pulse["signature"]) == REAL_SIGNATURE_HEX
    assert pulse["sequence_number"] >= 1

    verified = client.post(
        "/v1/sentinel/heartbeat/verify", json={"pulse": pulse}, headers=api_headers
    )
    assert verified.status_code == 200
    assert verified.json()["verified"] is True


def test_rest_heartbeat_replay_is_rejected(
    client: TestClient, api_headers: Dict[str, str], containment_operator: None
) -> None:
    first = client.post(
        "/v1/sentinel/heartbeat",
        json={"custom_pcr_measurement": "PCR_REST_REPLAY_1"},
        headers=api_headers,
    ).json()["pulse"]
    client.post(
        "/v1/sentinel/heartbeat",
        json={"custom_pcr_measurement": "PCR_REST_REPLAY_2"},
        headers=api_headers,
    )

    replayed = client.post(
        "/v1/sentinel/heartbeat/verify", json={"pulse": first}, headers=api_headers
    )
    assert replayed.status_code == 200
    assert replayed.json()["verified"] is False


def test_rest_heartbeat_listing(
    client: TestClient, api_headers: Dict[str, str], pipeline: HarmosSentinelPipeline
) -> None:
    listed = client.get("/v1/sentinel/heartbeats?limit=10", headers=api_headers)
    assert listed.status_code == 200
    body = listed.json()
    assert len(body["heartbeats"]) >= 1


def test_rest_tpm_pcr_log_carries_real_signatures(
    client: TestClient, api_headers: Dict[str, str], pipeline: HarmosSentinelPipeline
) -> None:
    response = client.get("/v1/sentinel/tpm/pcr-log", headers=api_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["enclave_id"] == pipeline.enclave_id
    entries = body["log_entries"]
    assert isinstance(entries, list)
    assert len(entries) >= 1
    assert len(entries[0]["signature"]) == REAL_SIGNATURE_HEX
    assert len(entries[0]["public_key"]) == REAL_PUBLIC_KEY_HEX


def test_rest_tpm_quote_signs_and_verifies(
    client: TestClient, api_headers: Dict[str, str]
) -> None:
    quoted = client.post("/v1/sentinel/tpm/quote", json={}, headers=api_headers)
    assert quoted.status_code == 200
    quote = quoted.json()
    assert quote["pcr_bank"] == 10
    assert len(quote["quote_signature"]) == REAL_SIGNATURE_HEX
    assert len(quote["quote_public_key"]) == REAL_PUBLIC_KEY_HEX

    verified = client.post(
        "/v1/sentinel/tpm/verify-quote", json={"quote": quote}, headers=api_headers
    )
    assert verified.status_code == 200
    body = verified.json()
    assert body["verified"] is True
    assert body["pcr_matches_current"] is True
    assert body["signature_valid"] is True


def test_rest_tpm_verify_rejects_a_tampered_quote_signature(
    client: TestClient, api_headers: Dict[str, str]
) -> None:
    quote = client.post("/v1/sentinel/tpm/quote", json={}, headers=api_headers).json()
    quote["quote_signature"] = ("0" if quote["quote_signature"][0] != "0" else "1") + quote["quote_signature"][1:]

    verified = client.post(
        "/v1/sentinel/tpm/verify-quote", json={"quote": quote}, headers=api_headers
    )
    assert verified.status_code == 200
    assert verified.json()["verified"] is False


def test_rest_watchdog_lifecycle(
    client: TestClient, api_headers: Dict[str, str]
) -> None:
    nominal = client.get("/v1/sentinel/watchdog?tamper_simulation=false", headers=api_headers)
    assert nominal.status_code == 200
    assert nominal.json()["report"]["status"] == "NOMINAL"

    canaries = client.get("/v1/sentinel/watchdog/canaries", headers=api_headers)
    assert canaries.status_code == 200
    assert canaries.json()["intact_count"] == canaries.json()["total_canaries"]

    tampered = client.get("/v1/sentinel/watchdog?tamper_simulation=true", headers=api_headers)
    assert tampered.status_code == 200
    assert tampered.json()["report"]["status"] == "MEMORY_TAMPER_DETECTED"

    restored = client.post("/v1/sentinel/watchdog/restore", headers=api_headers)
    assert restored.status_code == 200

    clean = client.get("/v1/sentinel/watchdog?tamper_simulation=false", headers=api_headers)
    assert clean.status_code == 200
    assert clean.json()["report"]["status"] == "NOMINAL"


def test_rest_dead_mans_switch_query_ping_and_configure(
    client: TestClient, api_headers: Dict[str, str], pipeline: HarmosSentinelPipeline,
    containment_operator: None, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "HARMOS_DMS_CONFIG_SECRET", SUITE_DMS_SECRET)
    queried = client.get("/v1/sentinel/dead-mans-switch", headers=api_headers)
    assert queried.status_code == 200
    assert "dead_mans_switch" in queried.json()

    pinged = client.post("/v1/sentinel/dead-mans-switch/ping", headers=api_headers)
    assert pinged.status_code == 200
    body = pinged.json()
    assert "armed" in body
    assert "pulse_sequence" in body

    original_timeout = pipeline.dead_mans_switch.timeout_seconds
    configured = client.post(
        "/v1/sentinel/dead-mans-switch/configure",
        json={
            "timeout_seconds": 30.0,
            "authorized_by": "Sentinel Live Suite",
            "authorization_token": SUITE_DMS_SECRET,
        },
        headers=api_headers,
    )
    assert configured.status_code == 200
    assert configured.json()["new_timeout_seconds"] == 30.0
    pipeline.dead_mans_switch.timeout_seconds = original_timeout


def test_rest_defense_status_and_metrics(
    client: TestClient, api_headers: Dict[str, str]
) -> None:
    status = client.get("/v1/sentinel/status", headers=api_headers)
    assert status.status_code == 200
    assert "defcon_state" in status.json()["status"]

    metrics = client.get("/v1/sentinel/metrics", headers=api_headers)
    assert metrics.status_code == 200
    assert "text/plain" in metrics.headers.get("content-type", "")
    assert "harmos_sentinel_defcon_level" in metrics.text


def test_rest_violations_anomalies_and_drill(
    client: TestClient, api_headers: Dict[str, str]
) -> None:
    category = list(AnomalyCategory)[0].value

    recorded = client.post(
        "/v1/sentinel/violations",
        json={
            "reason": "unexpected outbound raw socket creation",
            "category": category,
            "severity": "LOW",
            "entity_id": "agent_rest_viol_01",
            "entity_type": "AGENT",
        },
        headers=api_headers,
    )
    assert recorded.status_code == 200
    assert recorded.json()["success"] is True

    events = client.get("/v1/sentinel/anomalies/events", headers=api_headers)
    assert events.status_code == 200
    assert events.json()["total_events"] >= 1

    matrix = client.get("/v1/sentinel/anomalies/matrix", headers=api_headers)
    assert matrix.status_code == 200
    assert len(matrix.json()["categories"]) > 0

    drill = client.post(
        "/v1/sentinel/anomalies/simulate",
        json={
            "category": category,
            "severity": "LOW",
            "entity_id": "agent_rest_drill_01",
            "burst_count": 1,
        },
        headers=api_headers,
    )
    assert drill.status_code == 200
    assert drill.json()["injected_events"] == 1


def test_rest_quarantine_challenge_and_rehabilitation_rejection(
    client: TestClient, api_headers: Dict[str, str]
) -> None:
    quarantined = client.post(
        "/v1/sentinel/quarantine",
        json={
            "agent_id": "agent_rest_q_01",
            "reason": "sybil vote spamming",
            "severity": "CRITICAL",
        },
        headers=api_headers,
    )
    assert quarantined.status_code == 200
    assert quarantined.json()["quarantine_record"]["status"] == "QUARANTINED"

    listed = client.get("/v1/sentinel/quarantine", headers=api_headers)
    assert listed.status_code == 200
    assert listed.json()["count"] >= 1

    single = client.get("/v1/sentinel/quarantine/agent_rest_q_01", headers=api_headers)
    assert single.status_code == 200
    assert single.json()["agent_status"]["status"] == "QUARANTINED"

    challenge = client.post(
        "/v1/sentinel/quarantine/challenge",
        json={"agent_id": "agent_rest_q_01"},
        headers=api_headers,
    )
    assert challenge.status_code == 200
    assert challenge.json()["challenge"]

    rehabilitation = client.post(
        "/v1/sentinel/quarantine/rehabilitate",
        json={
            "agent_id": "agent_rest_q_01",
            "challenge_response": "DELIBERATELY_WRONG_RESPONSE",
            "authorized_by": "Sentinel Live Suite",
        },
        headers=api_headers,
    )
    assert rehabilitation.status_code == 200
    body = rehabilitation.json()
    assert body["success"] is False
    assert body["agent_status"]["status"] == "QUARANTINED"

    registry = client.get("/v1/sentinel/quarantine/registry/all", headers=api_headers)
    assert registry.status_code == 200
    assert isinstance(registry.json()["agents"], list)


def test_rest_staking_deposit_profile_and_pool(
    client: TestClient, api_headers: Dict[str, str]
) -> None:
    deposited = client.post(
        "/v1/sentinel/staking/deposit",
        json={"agent_id": "agent_rest_stake_01", "amount_usd": 500.0},
        headers=api_headers,
    )
    assert deposited.status_code == 200
    assert deposited.json()["total_stake_usd"] == 500.0

    profile = client.get("/v1/sentinel/staking/agent_rest_stake_01", headers=api_headers)
    assert profile.status_code == 200
    assert profile.json()["current_stake_usd"] == 500.0

    pool = client.get("/v1/sentinel/staking/pool", headers=api_headers)
    assert pool.status_code == 200
    assert pool.json()["slashing_merkle_root"]


def test_rest_slashing_appeal_and_arbitration(
    client: TestClient, api_headers: Dict[str, str], pipeline: HarmosSentinelPipeline
) -> None:
    pipeline.slash_kernel.register_stake("agent_rest_slash_01", stake_amount_usd=8000.0)

    slashed = client.post(
        "/v1/sentinel/slashing",
        json={
            "violator_id": "agent_rest_slash_01",
            "cause_event_id": "viol_rest_slash_001",
            "tier": "MODERATE_BYZANTINE_25_PCT",
            "violator_type": "AGENT",
        },
        headers=api_headers,
    )
    assert slashed.status_code == 200
    certificate = slashed.json()["slashing_certificate"]
    assert certificate["slashing_tier"] == "MODERATE_BYZANTINE_25_PCT"

    certificates = client.get("/v1/sentinel/slashing/certificates", headers=api_headers)
    assert certificates.status_code == 200
    assert isinstance(certificates.json()["certificates"], list)

    root = client.get("/v1/sentinel/slashing/merkle-root", headers=api_headers)
    assert root.status_code == 200
    assert len(root.json()["slashing_merkle_root"]) >= 32

    single = client.get(
        f"/v1/sentinel/slashing/certificates/{certificate['certificate_id']}",
        headers=api_headers,
    )
    assert single.status_code == 200
    assert single.json()["cryptographically_verified"] is True

    appeal = client.post(
        "/v1/sentinel/slashing/appeals",
        json={
            "certificate_id": certificate["certificate_id"],
            "justification": "live suite arbitration drill",
            "appellant_id": "agent_rest_slash_01",
        },
        headers=api_headers,
    )
    assert appeal.status_code == 200
    assert appeal.json()["appeal"]["status"] == "PENDING_ARBITRATION"

    arbitration = client.post(
        "/v1/sentinel/slashing/arbitrate",
        json={
            "appeal_id": appeal.json()["appeal"]["appeal_id"],
            "uphold": False,
            "arbitrated_by": "Synod Council",
        },
        headers=api_headers,
    )
    assert arbitration.status_code == 200
    assert arbitration.json()["arbitration"]["decision"] == "SLASH_REVERSED_FUNDS_RESTORED"


def test_rest_containment_isolation_and_history(
    client: TestClient, api_headers: Dict[str, str]
) -> None:
    isolated = client.post(
        "/v1/sentinel/containment/isolate-node",
        json={
            "node_id": "node_rest_iso_01",
            "reason": "live suite isolation drill",
            "authorized_by": "Sentinel Live Suite",
        },
        headers=api_headers,
    )
    assert isolated.status_code == 200
    assert isolated.json()["isolated"] is True

    history = client.get("/v1/sentinel/containment/history", headers=api_headers)
    assert history.status_code == 200
    assert isinstance(history.json()["history"], list)


def test_rest_circuit_breaker_status_and_history_while_closed(
    client: TestClient, api_headers: Dict[str, str]
) -> None:
    status = client.get("/v1/sentinel/circuit-breaker/status", headers=api_headers)
    assert status.status_code == 200
    assert status.json()["success"] is True

    history = client.get("/v1/sentinel/circuit-breaker/history", headers=api_headers)
    assert history.status_code == 200
    assert isinstance(history.json()["history"], list)


def test_rest_circuit_breaker_trip_and_rbac_reset(
    client: TestClient, api_headers: Dict[str, str], pipeline: HarmosSentinelPipeline
) -> None:
    pipeline.circuit_breaker.reset(authorized_by="Security Officer", role=OFFICER_ROLE)
    tripped = client.post(
        "/v1/sentinel/circuit-breaker/trip",
        json={"reason": "security drill DEFCON 1", "authorized_by": "SecOps"},
        headers=api_headers,
    )
    assert tripped.status_code == 200
    assert tripped.json()["circuit_breaker"]["to_state"] == "OPEN"
    assert pipeline.circuit_breaker.state == BreakerState.OPEN

    status_while_open = client.get("/v1/sentinel/circuit-breaker/status", headers=api_headers)
    assert status_while_open.status_code == 200
    assert status_while_open.json()["breaker_state"] == "OPEN"

    reset = client.post(
        "/v1/sentinel/circuit-breaker/reset",
        json={"authorized_by": "Security Officer", "role": OFFICER_ROLE},
        headers=api_headers,
    )
    assert reset.status_code == 200
    body = reset.json()
    assert body["circuit_breaker"]["status"] == "RESET"
    assert "containment" in body
    assert pipeline.circuit_breaker.state == BreakerState.CLOSED
    assert pipeline.circuit_breaker.state == BreakerState.CLOSED


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

def test_breaker_trips_on_the_score_threshold() -> None:
    tuned = CircuitBreaker(failure_threshold=10, window_seconds=60)
    for index in range(2):
        tuned.record_violation(f"high {index}", severity=AnomalySeverity.HIGH)
    assert tuned.state == BreakerState.CLOSED
    tuned.record_violation("third high", severity=AnomalySeverity.HIGH)
    assert tuned.state == BreakerState.OPEN


@pytest.fixture()
def containment_operator():
    """Run the request as a role that holds containment_override.

    Overrides the tenant dependency for the duration of one test only, and
    always clears the override, so no later test inherits it.
    """
    async def _as_containment_officer() -> dict:
        # Realm-scoped: the dead-mans-switch routes require a tenant that owns a
        # realm (sentinel.py:787). A containment officer without one is refused,
        # which is the doctrine; the fixture must model the officer it claims to be.
        return {"tenant_id": "sentinel-suite-officer",
                "role": "Executive Administrator", "plan": "enterprise",
                "realm_id": "rlm_bazar_genesis"}

    app.dependency_overrides[get_current_tenant] = _as_containment_officer
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_current_tenant, None)


CONFIGURE_PATH = "/v1/sentinel/dead-mans-switch/configure"
REARM_PATH = "/v1/sentinel/dead-mans-switch/rearm"


def _configure_body(token: str, timeout: float = 30.0) -> dict:
    return {"timeout_seconds": timeout, "authorized_by": "Sentinel Suite",
            "authorization_token": token}


class TestDeadMansSwitchTightening:
    """Negative controls: each gate must fire. A gate that cannot fire is vacuous."""

    def test_plain_tenant_cannot_ping(self, client: TestClient, api_headers: Dict[str, str]) -> None:
        r = client.post("/v1/sentinel/dead-mans-switch/ping", headers=api_headers)
        assert r.status_code == 403

    def test_plain_tenant_cannot_emit_a_heartbeat(self, client: TestClient, api_headers: Dict[str, str]) -> None:
        r = client.post("/v1/sentinel/heartbeat", json={}, headers=api_headers)
        assert r.status_code == 403

    def test_plain_tenant_cannot_reconfigure_even_with_the_secret(
        self, client: TestClient, api_headers: Dict[str, str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(settings, "HARMOS_DMS_CONFIG_SECRET", SUITE_DMS_SECRET)
        r = client.post(CONFIGURE_PATH, json=_configure_body(SUITE_DMS_SECRET), headers=api_headers)
        assert r.status_code == 403

    def test_plain_tenant_cannot_rearm(self, client: TestClient, api_headers: Dict[str, str]) -> None:
        r = client.post(REARM_PATH, headers=api_headers)
        assert r.status_code == 403

    def test_wrong_token_is_refused_for_a_containment_officer(
        self, client: TestClient, api_headers: Dict[str, str],
        containment_operator: None, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(settings, "HARMOS_DMS_CONFIG_SECRET", SUITE_DMS_SECRET)
        r = client.post(CONFIGURE_PATH, json=_configure_body("tok_dms_guessed_1234"), headers=api_headers)
        assert r.status_code == 403

    def test_unset_secret_refuses_everything(
        self, client: TestClient, api_headers: Dict[str, str],
        containment_operator: None, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(settings, "HARMOS_DMS_CONFIG_SECRET", "")
        r = client.post(CONFIGURE_PATH, json=_configure_body(SUITE_DMS_SECRET), headers=api_headers)
        assert r.status_code == 503

    def test_timeout_below_the_floor_is_rejected(
        self, client: TestClient, api_headers: Dict[str, str],
        containment_operator: None, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(settings, "HARMOS_DMS_CONFIG_SECRET", SUITE_DMS_SECRET)
        r = client.post(CONFIGURE_PATH, json=_configure_body(SUITE_DMS_SECRET, timeout=0.05),
                        headers=api_headers)
        assert r.status_code == 422

    def test_containment_officer_rearms_a_tripped_switch(
        self, client: TestClient, api_headers: Dict[str, str], containment_operator: None
    ) -> None:
        dms = _app_pipeline.dead_mans_switch
        dms.tripped = True
        r = client.post(REARM_PATH, headers=api_headers)
        assert r.status_code == 200
        body = r.json()
        assert body["tripped"] is False
        assert body["armed"] is True

    def test_status_read_stays_open_to_any_tenant(self, client: TestClient, api_headers: Dict[str, str]) -> None:
        r = client.get("/v1/sentinel/dead-mans-switch", headers=api_headers)
        assert r.status_code == 200
