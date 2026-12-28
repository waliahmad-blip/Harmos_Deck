"""KUN-10000 shipped backend proof pipeline (Branch B, no delta).

Invariants:
  - Every numeric bound and version derives from profile_kun10000 and the primitive modules;
    no cryptographic figure is typed by hand.
  - Deterministic: no ambient clock, no hidden I/O, no reliance on cwd.
  - Fail closed: missing or malformed artefacts raise PipelineError with a named message.
  - verifier_built is COMPUTED: true only when the H2a record shows the canonical index guard
    was executed in both Rust verifiers (enforced_at_verification true). It is an implementation
    fact, not a security claim. claimable stays False while H1, H2a, H3 (G11) and G12 are open.
  - No Python prove path is offered: a Python prove at n0=4096 and degree 768 is not runnable.
    The shipped prover and verifier are the Rust crate; fri10000 is the reference.
"""
from __future__ import annotations

import json
import math
import pathlib
from typing import Any, Dict

from harmos.lib.kun import profile_kun10000 as P
from harmos.lib.kun import wide_digest30208 as W

RECORD_PATH = pathlib.Path(__file__).resolve().parents[4] / "dev" / "kun" / "kun10000_pipeline_record.json"
H2A_RECORD_PATH = pathlib.Path(__file__).resolve().parents[4] / "dev" / "kun" / "h2a_order_10000_record.json"
BENCH_RECORD_PATH = pathlib.Path(__file__).resolve().parents[4] / "dev" / "kun" / "kun10000_benchmark_record.json"
SOURCE_MODULES = (
    "ext_field768", "wide_digest30208", "challenge_sites768", "fold768",
    "merkle30208", "fri10000", "kun10000_compact (rust)",
)
OPEN_GAPS = ("G11", "G12", "G13")


class PipelineError(ValueError):
    """Named error for a rejected KUN-10000 pipeline artefact."""


def _read_json(path: pathlib.Path, what: str) -> Dict[str, Any]:
    """Read a record or raise a named error. No silent default."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PipelineError("%s_unreadable" % what) from exc


def required_query_cap(q: int) -> int:
    """Smallest power of two that admits q proof queries."""
    cap = 1
    while cap < q:
        cap <<= 1
    return cap


def h1_budget(qrom_loss: float = 0.0, grinding_bits: int = 0) -> Dict[str, Any]:
    """Quantum accounting with an explicit QROM loss L, computed from the ledger terms."""
    if isinstance(qrom_loss, bool) or not isinstance(qrom_loss, (int, float))             or not math.isfinite(qrom_loss) or qrom_loss < 0.0:
        raise PipelineError("invalid_qrom_loss")
    if grinding_bits != 0:
        raise PipelineError("grinding_exceeds_implementation")
    t = P.ledger_terms()
    fs = float(t["fs"])
    quantum = min(
        4.0 * float(P.Q_PROOF),
        (fs - float(qrom_loss)) / 2.0,
        float(W.CAPACITY_BITS) / 3.0,
        float(W.OUT_BYTES * 8) / 3.0,
    )
    floor = float(P.record()["floor_quantum_bits"])
    return {
        "qrom_loss": float(qrom_loss),
        "grinding_bits": int(grinding_bits),
        "fs": fs,
        "quantum": quantum,
        "floor_quantum_bits": floor,
        "l_max_for_floor": fs - 2.0 * floor,
        "l_max_for_printed_quantum": fs - 2.0 * float(t["quantum"]),
        "meets_floor": quantum >= floor,
        "claimable": False,
    }


def benchmarks_exist() -> bool:
    """True only when the benchmark record file is present and readable."""
    try:
        rec = _read_json(BENCH_RECORD_PATH, "benchmark_record")
    except PipelineError:
        return False
    return bool(rec.get("verify_s") or rec.get("prove_s"))


def pipeline_record() -> Dict[str, Any]:
    """Return the generator-derived pipeline record. verifier_built is computed, not typed."""
    h2a = _read_json(H2A_RECORD_PATH, "h2a_order_record")
    enforced = h2a.get("enforced_at_verification") is True
    return {
        "profile_id": P.PROFILE_ID,
        "ledger_version": P.LEDGER_VERSION,
        "transcript_version": P.TRANSCRIPT_VERSION,
        "wire_version": P.WIRE_VERSION,
        "source_modules": list(SOURCE_MODULES),
        "q_proof": P.Q_PROOF,
        "n0": P.N0,
        "query_cap": P.QUERY_CAP,
        "required_query_cap": required_query_cap(P.Q_PROOF),
        "ledger": P.ledger_terms(),
        "h1_budget": h1_budget(0.0, 0),
        "verifier_built": enforced,
        "verifier_languages": ["rust", "python-reference"],
        "h2a_order_enforced": enforced,
        "prototype_verifier": False,
        "benchmarks_exist": benchmarks_exist(),
        "claimable": False,
        "branch": "B",
        "open_gaps": list(OPEN_GAPS),
        "scope": "KUN-10000 backend verifier artefacts; arithmetic only, not a security claim",
    }


def write_pipeline_record() -> Dict[str, Any]:
    """Write the canonical pipeline record next to the other dev/kun records."""
    rec = pipeline_record()
    RECORD_PATH.write_text(json.dumps(rec, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return rec
