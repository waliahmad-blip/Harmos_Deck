"""KUN-2000 shipped verifier path and explicit H1 quantum budget.

Invariants:
  - Every numeric bound is derived from profile_kun2000.ledger_terms() and the
    primitive modules; no cryptographic figure is typed by hand.
  - Deterministic: no ambient clock, no hidden I/O, no reliance on cwd.
  - Fail closed: malformed, over-cap, duplicate or non-canonical proofs raise
    VerifierPathError with a named message.
  - A verified manifest is an implementation fact, not a security claim:
    claimable stays False while H1, H2a, H3 and G12 remain open (Branch B).
"""
from __future__ import annotations

from blake3 import blake3
import json
from typing import Any, Callable, Dict

from harmos.lib.kun import ext_field128 as E128
from harmos.lib.kun import fri2000
from harmos.lib.kun import profile_kun2000 as P
from harmos.lib.kun import wide_digest6144 as W6144

MAX_ROOTS = P.N0.bit_length()
MAX_CHAIN = P.N0.bit_length() - 1
MAX_ROOT_BYTES = W6144.OUT_BYTES


class VerifierPathError(ValueError):
    """Named error for a rejected KUN-2000 verifier-path input."""


def ledger_budget(qrom_loss: float, grinding_bits: int = P.GRINDING) -> Dict[str, Any]:
    """Compute the H1 quantum budget as a function of explicit QROM loss L.

    Fail closed on negative loss, non-finite loss, or a grinding credit that
    exceeds what is implemented.
    """
    if isinstance(qrom_loss, bool) or not isinstance(qrom_loss, (int, float)):
        raise VerifierPathError("invalid_qrom_loss_type")
    if qrom_loss < 0 or qrom_loss != qrom_loss or qrom_loss in (float("inf"), float("-inf")):
        raise VerifierPathError("negative_or_nonfinite_qrom_loss")
    if isinstance(grinding_bits, bool) or not isinstance(grinding_bits, int):
        raise VerifierPathError("invalid_grinding_bits_type")
    if grinding_bits < 0 or grinding_bits > P.GRINDING:
        raise VerifierPathError("grinding_exceeds_implementation")
    t = P.ledger_terms()
    fs = t["fs"] + grinding_bits
    floor = P.record()["floor_quantum_bits"]
    quantum = min(4 * P.Q_PROOF, (fs - qrom_loss) / 2.0,
                  W6144.CAPACITY_BITS / 3.0, (W6144.OUT_BYTES * 8) / 3.0)
    return {
        "q_proof": P.Q_PROOF,
        "fs": fs,
        "qrom_loss": qrom_loss,
        "grinding_bits": grinding_bits,
        "quantum": quantum,
        "floor_quantum_bits": floor,
        "l_max_for_floor": fs - 2.0 * floor,
        "meets_floor": quantum >= floor,
        "claimable": False,
    }


def assert_proof_shape(proof: Dict[str, Any], expected_q: int) -> None:
    """Validate KUN-2000 proof shape with bounded loops and named errors."""
    if not isinstance(proof, dict):
        raise VerifierPathError("proof_not_mapping")
    for key in ("roots", "final", "queries", "q"):
        if key not in proof:
            raise VerifierPathError("missing_proof_field:" + key)
    q = proof["q"]
    if isinstance(q, bool) or not isinstance(q, int) or q != expected_q:
        raise VerifierPathError("proof_query_count_mismatch")
    if q > P.QUERY_CAP:
        raise VerifierPathError("query_count_exceeds_cap")
    roots = proof["roots"]
    if not isinstance(roots, list) or len(roots) != MAX_ROOTS:
        raise VerifierPathError("root_count_mismatch")
    for r in roots:
        if not isinstance(r, (bytes, bytearray)) or len(r) > MAX_ROOT_BYTES:
            raise VerifierPathError("invalid_root")
    final = proof["final"]
    if not isinstance(final, (list, tuple)) or len(final) != E128.DEG:
        raise VerifierPathError("final_element_degree_mismatch")
    for c in final:
        if isinstance(c, bool) or not isinstance(c, int) or not (0 <= c < E128.FP):
            raise VerifierPathError("final_coefficient_out_of_range")
    queries = proof["queries"]
    if not isinstance(queries, list) or len(queries) != q:
        raise VerifierPathError("query_count_mismatch")
    seen = set()
    for item in queries:
        if not isinstance(item, tuple) or len(item) != 2:
            raise VerifierPathError("query_shape_invalid")
        idx, chain = item
        if isinstance(idx, bool) or not isinstance(idx, int) or not (0 <= idx < P.N0):
            raise VerifierPathError("query_index_out_of_range")
        if idx in seen:
            raise VerifierPathError("duplicate_query_index")
        seen.add(idx)
        if not isinstance(chain, list) or len(chain) != MAX_CHAIN:
            raise VerifierPathError("query_chain_length_mismatch")
        for level, entry in enumerate(chain):
            if not isinstance(entry, tuple) or len(entry) != 3:
                raise VerifierPathError("query_chain_entry_invalid")
            j, pair, path = entry
            expected_j = idx >> level
            if isinstance(j, bool) or not isinstance(j, int) or j != expected_j:
                raise VerifierPathError("non_canonical_query_chain")
            if not (0 <= j < (P.N0 >> level)):
                raise VerifierPathError("query_chain_index_out_of_range")
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise VerifierPathError("pair_shape_invalid")
            for e in pair:
                if not isinstance(e, (list, tuple)) or len(e) != E128.DEG:
                    raise VerifierPathError("pair_element_degree_mismatch")
                for c in e:
                    if isinstance(c, bool) or not isinstance(c, int) or not (0 <= c < E128.FP):
                        raise VerifierPathError("pair_coefficient_out_of_range")
            if not isinstance(path, list) or len(path) > MAX_CHAIN:
                raise VerifierPathError("path_length_exceeds_bound")
            for h in path:
                if not isinstance(h, (bytes, bytearray)) or len(h) > MAX_ROOT_BYTES:
                    raise VerifierPathError("invalid_path_hash")


def assert_canonical_query_indices(proof: Dict[str, Any]) -> None:
    """Enforce H2a per-site order: indices derive from committed roots only."""
    expected = fri2000._indices(proof["roots"], P.N0, proof["q"])
    actual = [idx for idx, _ in proof["queries"]]
    if actual != expected:
        raise VerifierPathError("non_canonical_query_indices")


def canonical_manifest_hash(manifest: Dict[str, Any]) -> str:
    """Hash the canonical JSON form of a manifest with no ambient state."""
    payload_dict = {k: v for k, v in manifest.items() if k != "manifest_hash"}
    payload = json.dumps(payload_dict, sort_keys=True, separators=(",", ":"), default=str)
    return blake3(payload.encode("utf-8")).hexdigest()


def verify_kun2000_manifest(
    proof: Dict[str, Any],
    verify_fn: Callable[[Dict[str, Any]], bool] = fri2000.verify,
) -> Dict[str, Any]:
    """Validate shape, run the KUN-2000 verifier, and emit a deterministic manifest.

    verify_fn is injectable for unit tests; the shipped default is fri2000.verify.
    """
    assert_proof_shape(proof, P.Q_PROOF)
    assert_canonical_query_indices(proof)
    ok = verify_fn(proof)
    if not isinstance(ok, bool):
        raise VerifierPathError("verifier_did_not_return_bool")
    manifest = {
        "profile_id": P.PROFILE_ID,
        "ledger_version": P.LEDGER_VERSION,
        "transcript_version": P.TRANSCRIPT_VERSION,
        "wire_version": P.WIRE_VERSION,
        "verified": ok,
        "proof_queries": P.Q_PROOF,
        "query_cap": P.QUERY_CAP,
        "ledger": P.ledger_terms(),
        "h1_budget": ledger_budget(0.0),
        "claimable": False,
    }
    manifest["manifest_hash"] = canonical_manifest_hash(manifest)
    return manifest
