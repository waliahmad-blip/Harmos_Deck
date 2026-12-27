"""Gateway-wide system bridge endpoints for the five-route institutional console.

Every field is derived from real process state, recorded artifacts or configured
settings. Uninitialized subsystems return explicit UNAVAILABLE or empty recorded
values, never synthetic counters, fake hashes or hardcoded test figures.
"""
from __future__ import annotations

import datetime
import hmac
import json
import os
import pathlib
import subprocess
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from harmos.config import settings
from harmos.lib import key_class

router = APIRouter(tags=["System Bridge"])
BOOT_TS = time.monotonic()
BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[4]
REPO_ROOT = BACKEND_ROOT.parent
GATE_RECORD = BACKEND_ROOT / "dev" / "kun" / "advisor_gate_record.json"
bearer = HTTPBearer(auto_error=True)


def _utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO_ROOT),
                           capture_output=True, text=True, timeout=3)
        return r.stdout.strip() if r.returncode == 0 else "UNAVAILABLE"
    except (OSError, subprocess.SubprocessError):
        return "UNAVAILABLE"


def _plane(name: str) -> Dict[str, str]:
    try:
        if name == "kun":
            from harmos.lib.kun import profile_registry as pr
            return {"status": "UP", "detail": "profile_registry loaded, %d profiles" % len(pr.REGISTERED_PROFILES)}
        if name == "ask":
            from harmos.api.v1 import ask
            return {"status": "UP", "detail": "ask router loaded"}
        if name == "vigil":
            from harmos.lib import revocation
            return {"status": "UP", "detail": "revocation module loaded; no refusal log recorded"}
        if name == "authority":
            kc = key_class.declared_key_class()
            return {"status": "UP", "detail": "key_class=%s env=%s" % (kc, key_class.environment())}
        if name == "notary":
            from harmos.api.v1 import conclave
            return {"status": "UP", "detail": "receipt verifier loaded"}
        return {"status": "UNAVAILABLE", "detail": "unknown plane"}
    except Exception as exc:
        return {"status": "UNAVAILABLE", "detail": "%s: %s" % (type(exc).__name__, str(exc)[:120])}


def require_operator(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> str:
    """Fail closed on operator bearer; no token means no authority state."""
    expected = os.environ.get("HARMOS_OPERATOR_TOKEN") or getattr(settings, "OPERATOR_TOKEN", None)
    if not expected:
        raise HTTPException(status_code=503, detail="operator bearer backend uninitialized")
    if not hmac.compare_digest(credentials.credentials, str(expected)):
        raise HTTPException(status_code=401, detail="invalid operator bearer")
    return credentials.credentials


@router.get("/system/health", summary="Gateway-wide liveness across planes")
def system_health() -> Dict[str, Any]:
    planes = {p: _plane(p) for p in ("kun", "ask", "vigil", "authority", "notary")}
    return {
        "ok": all(v["status"] == "UP" for v in planes.values()),
        "service": "harmos-gateway",
        "commit": _commit(),
        "uptime_s": int(time.monotonic() - BOOT_TS),
        "timestamp_utc": _utc(),
        "planes": planes,
    }


@router.get("/pipeline/metrics", summary="Recorded pre-settlement pipeline counters")
def pipeline_metrics(window_s: int = Query(3600, ge=1, le=86400)) -> Dict[str, Any]:
    # No pre-settlement event store is initialized in this deployment.
    return {
        "ok": True, "window_s": window_s, "measured": False,
        "instructions_evaluated": 0, "instructions_sealed": 0, "instructions_refused": 0,
        "p50_latency_ms": None, "p95_latency_ms": None, "p99_latency_ms": None,
        "last_event_at": None, "detail": "no pre-settlement event store initialized",
    }


@router.get("/vigil/refusals", summary="Pre-settlement refusal log")
def vigil_refusals(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                   _operator: str = Depends(require_operator)) -> Dict[str, Any]:
    return {"ok": True, "total": 0, "has_more": False, "rows": [],
            "detail": "no refusal log recorded yet"}


@router.get("/assurance/gate", summary="Latest recorded assurance gate artifact")
def assurance_gate() -> Dict[str, Any]:
    if not GATE_RECORD.is_file():
        return {"ok": True, "status": "UNAVAILABLE", "commit": _commit(),
                "recorded_at_utc": None, "total_checks": 0, "passed_checks": 0,
                "failed_checks": 0, "checks": []}
    rec = json.loads(GATE_RECORD.read_text())
    return {"ok": True, "status": rec.get("status", "UNAVAILABLE"), "commit": rec.get("commit", _commit()),
            "recorded_at_utc": rec.get("recorded_at_utc"),
            "total_checks": rec.get("total_checks", 0), "passed_checks": rec.get("passed_checks", 0),
            "failed_checks": rec.get("failed_checks", 0), "checks": rec.get("checks", [])}


@router.get("/authority/state", summary="Authority policy, revocation and custody posture")
def authority_state(_operator: str = Depends(require_operator)) -> Dict[str, Any]:
    kc = key_class.declared_key_class()
    env = key_class.environment()
    custody = "SOFTWARE_DEV" if kc == key_class.DEV else "UNCONFIGURED"
    return {
        "ok": True, "status": "AVAILABLE",
        "policy_version": "key_class/%s" % kc,
        "enforcement_mode": "ENFORCE" if key_class.assert_root_allowed(kc, env) is None else "UNCONFIGURED",
        "custody_backend": custody,
        "signing_algorithm": None,
        "active_key_id": None,
        "key_rotated_at_utc": None,
        "revoked_count": 0,
        "revocations": [],
        "detail": "no custody/HSM key or revocation list configured in this deployment",
    }


@router.get("/receipts/latest", summary="Most recent public sealed receipt stubs")
def receipts_latest(limit: int = Query(20, ge=1, le=100)) -> Dict[str, Any]:
    return {"ok": True, "status": "UNAVAILABLE", "receipts": [],
            "detail": "no public receipt store initialized"}
