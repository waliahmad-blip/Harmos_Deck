"""Contract and negative-path tests for the gateway system bridge endpoints."""
from fastapi.testclient import TestClient

from harmos.main import app


def test_system_health_across_planes():
    r = TestClient(app).get("/v1/system/health")
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is True and d["service"] == "harmos-gateway"
    assert set(d["planes"]) == {"kun", "ask", "vigil", "authority", "notary"}
    assert all(p["status"] in ("UP", "DEGRADED", "UNAVAILABLE") for p in d["planes"].values())


def test_pipeline_metrics_are_honest_zeros():
    r = TestClient(app).get("/v1/pipeline/metrics")
    assert r.status_code == 200
    d = r.json()
    assert d["instructions_evaluated"] == 0 and d["instructions_sealed"] == 0
    assert d["p50_latency_ms"] is None and d["p95_latency_ms"] is None and d["p99_latency_ms"] is None


def test_vigil_refusals_requires_bearer():
    r = TestClient(app).get("/v1/vigil/refusals")
    assert r.status_code in (401, 403, 503)


def test_authority_state_requires_bearer():
    r = TestClient(app).get("/v1/authority/state")
    assert r.status_code in (401, 403, 503)


def test_assurance_gate_from_record():
    r = TestClient(app).get("/v1/assurance/gate")
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "AVAILABLE"
    assert d["total_checks"] == len(d["checks"])
    assert d["passed_checks"] + d["failed_checks"] == d["total_checks"]


def test_receipts_latest_is_honest():
    r = TestClient(app).get("/v1/receipts/latest")
    assert r.status_code == 200
    assert r.json()["receipts"] == []


def test_marketplace_retired():
    r = TestClient(app).get("/v1/bazar/listings")
    assert r.status_code == 410
    assert r.json()["detail"] == "marketplace retired"


def test_claim_status_schema_intact():
    r = TestClient(app).get("/v1/kun/claim-status")
    assert r.status_code == 200
    d = r.json()
    assert abs(d["published_classical_bits"] - 1039.999994) < 1e-6
    assert d["claim_512_status"] == "WITHDRAWN"
    assert d["kun_2000"]["claimable"] is False
