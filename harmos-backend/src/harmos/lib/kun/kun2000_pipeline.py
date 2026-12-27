"""KUN-2000 shipped backend proof pipeline (Branch B, no delta).

Invariants:
  - Every numeric bound and version is derived from profile_kun2000 and the
    primitive modules; no cryptographic figure is typed by hand.
  - Deterministic: no ambient clock, no hidden I/O, no reliance on cwd.
  - Fail closed: malformed evaluations, over-cap or duplicate queries, and
    failed verification raise PipelineError or return verified=False.
  - verifier_built=True is an implementation fact. claimable stays False while
    H1, H2a, H3 (G11) and G12 remain open.
"""
from __future__ import annotations

import json
import pathlib
from typing import Any, Callable, Dict, Sequence

from harmos.lib.kun import ext_field128 as E128
from harmos.lib.kun import fri2000
from harmos.lib.kun import kun2000_verifier_path as VP
from harmos.lib.kun import profile_kun2000 as P

RECORD_PATH = pathlib.Path(__file__).resolve().parents[4] / "dev" / "kun" / "kun2000_pipeline_record.json"
SOURCE_MODULES = (
    "ext_field128", "wide_digest6144", "challenge_sites128", "fold128",
    "merkle6144", "fri2000", "kun2000_verifier_path",
)
OPEN_GAPS = ("G11", "G12")


class PipelineError(ValueError):
    """Named error for a rejected KUN-2000 pipeline input."""


def validate_evaluations(evaluations: Sequence[Sequence[int]]) -> None:
    """Validate the bounded evaluation vector with named, fail-closed errors."""
    if isinstance(evaluations, (str, bytes, bytearray)) or not hasattr(evaluations, "__len__"):
        raise PipelineError("evaluations_not_sequence")
    if len(evaluations) != P.N0:
        raise PipelineError("evaluation_count_mismatch")
    for e in evaluations:
        if isinstance(e, (str, bytes, bytearray)) or not hasattr(e, "__len__"):
            raise PipelineError("element_not_sequence")
        if len(e) != E128.DEG:
            raise PipelineError("element_degree_mismatch")
        for c in e:
            if isinstance(c, bool) or not isinstance(c, int) or not (0 <= c < E128.FP):
                raise PipelineError("coefficient_out_of_range")


def pipeline_record() -> Dict[str, Any]:
    """Return the generator-derived pipeline record; never hand-type a figure."""
    return {
        "profile_id": P.PROFILE_ID,
        "ledger_version": P.LEDGER_VERSION,
        "transcript_version": P.TRANSCRIPT_VERSION,
        "wire_version": P.WIRE_VERSION,
        "source_modules": list(SOURCE_MODULES),
        "q_proof": P.Q_PROOF,
        "n0": P.N0,
        "query_cap": P.QUERY_CAP,
        "ledger": P.ledger_terms(),
        "h1_budget": VP.ledger_budget(0.0),
        "verifier_built": True,
        "claimable": False,
        "branch": "B",
        "open_gaps": list(OPEN_GAPS),
        "scope": "shipped KUN-2000 backend verifier path; arithmetic only, not a security claim",
    }


def write_pipeline_record() -> Dict[str, Any]:
    """Write the canonical pipeline record next to the other dev/kun records."""
    rec = pipeline_record()
    payload = json.dumps(rec, sort_keys=True, indent=2) + "\n"
    RECORD_PATH.write_text(payload)
    return rec


def read_pipeline_record() -> Dict[str, Any]:
    """Read the on-disk pipeline record with a named error on missing JSON."""
    try:
        return json.loads(RECORD_PATH.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise PipelineError("pipeline_record_unreadable") from exc


def prove_kun2000(
    evaluations: Sequence[Sequence[int]],
    *,
    q: int = P.Q_PROOF,
    verify_fn: Callable[[Dict[str, Any]], bool] = fri2000.verify,
) -> Dict[str, Any]:
    """Prove a KUN-2000 evaluation vector and return proof plus verifier manifest."""
    validate_evaluations(evaluations)
    if isinstance(q, bool) or not isinstance(q, int) or q != P.Q_PROOF:
        raise PipelineError("proof_query_count_mismatch")
    if q > P.QUERY_CAP:
        raise PipelineError("query_count_exceeds_cap")
    proof = fri2000.prove(list(evaluations), q=q)
    manifest = VP.verify_kun2000_manifest(proof, verify_fn=verify_fn)
    return {"proof": proof, "manifest": manifest, "pipeline_record": pipeline_record()}


def verify_kun2000(
    proof: Dict[str, Any],
    *,
    verify_fn: Callable[[Dict[str, Any]], bool] = fri2000.verify,
) -> Dict[str, Any]:
    """Validate shape, run the shipped verifier, and emit a deterministic manifest."""
    return VP.verify_kun2000_manifest(proof, verify_fn=verify_fn)
