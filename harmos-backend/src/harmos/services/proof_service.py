"""The PROOF panel's data (ledger D158 §7): every value with its provenance.

Each field is {value, source, asOf, reason} where source is "live" (read on
this request, or recorded by a measuring script whose time is asOf) or
"unavailable" (with the reason). This service never emits "sample": sample
data exists only as the frontend's badged fallback when this route is down.

Live on every request: receipt-ledger counts, the three trees and epoch_day,
an ML-DSA-87 sign-and-verify probe, the latest receipt's leaf -> root walk,
and the local model fleet. Recorded (harmos-backend/status/proof_manifest.json,
written by scripts/build_proof_manifest.py): battery and suite counts, builder
HEAD and T3 status, wire v2 progress. A request-time server does not run test
suites or read other repositories; it reports the last measurement and its age.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, Callable

import httpx
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.config import settings
from harmos.services import trees_service

MANIFEST = Path(__file__).resolve().parents[3] / "status" / "proof_manifest.json"
LEDGER_TABLES = ("ask_receipts", "execution_receipts", "epoch_anchors", "anchor_proofs",
                 "genesis_epoch", "citadel_keys")


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def live(value: Any, as_of: str | None = None) -> dict[str, Any]:
    return {"value": value, "source": "live", "asOf": as_of or _now(), "reason": None}


def unavailable(reason: str) -> dict[str, Any]:
    return {"value": None, "source": "unavailable", "asOf": _now(), "reason": reason}


async def _ledger_counts(db: AsyncSession) -> dict[str, Any]:
    counts = {}
    for table in LEDGER_TABLES:
        counts[table] = int((await db.execute(sa.text(f'SELECT COUNT(*) FROM "{table}"'))).scalar_one())
    return live(counts)


async def _latest_receipt_proof(db: AsyncSession) -> dict[str, Any]:
    row = (await db.execute(sa.text(
        "SELECT receipt_id FROM ask_receipts ORDER BY created_at DESC LIMIT 1"))).first()
    if row is None:
        return unavailable("ask_receipts holds no receipt yet, so there is no leaf to walk")
    return live(await trees_service.receipt_proof(db, row.receipt_id))


def _model_fleet() -> dict[str, Any]:
    root = settings.ORACLE_EMBED_BASE.rstrip("/")
    root = root[:-3] if root.endswith("/v1") else root
    try:
        tags = httpx.get(f"{root}/api/tags", timeout=5.0).json().get("models", [])
    except Exception as exc:
        return unavailable(f"model host {root} unreachable: {type(exc).__name__}")
    return live([{"name": m.get("name"), "bytes": m.get("size"),
                  "family": (m.get("details") or {}).get("family"),
                  "parameters": (m.get("details") or {}).get("parameter_size")} for m in tags])


def _manifest_field(manifest: dict[str, Any] | None, key: str) -> dict[str, Any]:
    if manifest is None:
        return unavailable(f"{MANIFEST.name} not found; run scripts/build_proof_manifest.py")
    entry = manifest.get(key)
    if entry is None:
        return unavailable(f"{MANIFEST.name} does not record {key!r}")
    return live(entry, manifest.get("generated_at"))


async def summary(db: AsyncSession, signer_probe: Callable[[], dict[str, Any]],
                  model_fleet: dict[str, Any]) -> dict[str, Any]:
    trees = await trees_service.trees(db, None)
    as_of = trees["as_of"]
    roots = {
        "day": live({"root": trees["day"]["root"], "size": trees["day"]["size"]}, as_of),
        "checkpoint": live({"root": trees["checkpoint"]["root"], "size": trees["checkpoint"]["size"]}, as_of),
        "registry": unavailable(trees["registry"]["reason"]),
    }
    probe = signer_probe()
    signature = (live(probe) if probe["status"] == "operational"
                 else {**unavailable(probe.get("error") or f"signer {probe['status']}"), "value": probe})
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except FileNotFoundError:
        manifest = None
    return {
        "generated_at": _now(),
        "ledger_counts": await _ledger_counts(db),
        "epoch_day": live(trees["epoch_day"], as_of),
        "roots": roots,
        "wire": live(trees["wire"], as_of),
        "signature": signature,
        "latest_receipt": await _latest_receipt_proof(db),
        "model_fleet": model_fleet,
        "battery": _manifest_field(manifest, "battery"),
        "suite": _manifest_field(manifest, "suite"),
        "builder": _manifest_field(manifest, "builder"),
        "wire_v2": _manifest_field(manifest, "wire_v2"),
    }
