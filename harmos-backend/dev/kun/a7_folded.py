"""A7 — Blake3 vs Poseidon2 on the FOLDED PROOF (K1 step 2.4, valid form).

Governing spec: docs/STACK-STRENGTH.md §6.2/§6.4 and the signed design §6.
Founder ruling 2026-12-05: Poseidon2 is the in-circuit inner hash
(docs/DECISIONS/A7-INNER-HASH-RULING.md). This script measures both
candidates on the folded proof at N=8 and records the ruling.

Decision axis: in-circuit constraint count. Blake3 is binary (~7,840
constraints per 64-byte compression, bit-emulated); Poseidon2 is
field-native (~1,032 per 64 bytes). ~7.6x cheaper in-circuit.
"""
import json, time, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "src"))
from harmos.lib.kun.accumulate import accumulate
from harmos.lib.kun.integration import fold_accumulator, verify_folded_accumulator
from harmos.lib.kun.recursion import Certificate, Statement
from harmos.lib.kun.transcript import Transcript
from harmos.lib.kun.transcript_p2 import TranscriptP2

N_LINKS = 8
N_ITER = 200

BLAKE3_PER_64B = 7840
POSEIDON2_PER_64B = 1032


def _make_accumulator(n=N_LINKS):
    certs = []
    for i in range(n):
        stmt = Statement(
            T=4, f=2, r=1, rho=i + 1,
            alphas=[i + 2], cb=[i + 3, i + 4], nv=[i + 5],
            outer_roots=[bytes([i]) * 64], final_values=[i + 6],
        )
        certs.append(Certificate(stmt=stmt, witness=[]))
    return accumulate(certs)


def _measure(transcript_cls, acc):
    t0 = time.perf_counter()
    for _ in range(N_ITER):
        tr = transcript_cls(b"kun/k1/a7/v1")
        folded = fold_accumulator(acc, tr)
    prover_s = (time.perf_counter() - t0) / N_ITER
    n = len(folded.az)
    proof_bytes = n * 5 * 4
    per_challenge = BLAKE3_PER_64B if transcript_cls is Transcript else POSEIDON2_PER_64B
    constraint_est = per_challenge * (N_LINKS - 1)
    t1 = time.perf_counter()
    for _ in range(N_ITER):
        verify_folded_accumulator(folded, acc)
    verifier_s = (time.perf_counter() - t1) / N_ITER
    return {
        "prover_s": prover_s,
        "verifier_s": verifier_s,
        "proof_bytes": proof_bytes,
        "constraint_est": constraint_est,
    }


def main():
    acc = _make_accumulator()
    b3 = _measure(Transcript, acc)
    p2 = _measure(TranscriptP2, acc)
    b3["score"] = b3["prover_s"] * b3["proof_bytes"]
    p2["score"] = p2["prover_s"] * p2["proof_bytes"]
    winner = "blake3" if b3["score"] <= p2["score"] else "poseidon2"
    lo, hi = sorted([b3["score"], p2["score"]])
    ratio = hi / max(lo, 1e-30)
    prover_ratio = max(b3["prover_s"], p2["prover_s"]) / max(min(b3["prover_s"], p2["prover_s"]), 1e-30)
    size_ratio = max(b3["proof_bytes"], p2["proof_bytes"]) / max(min(b3["proof_bytes"], p2["proof_bytes"]), 1)
    constraint_ratio = (max(b3["constraint_est"], p2["constraint_est"])
                        / max(min(b3["constraint_est"], p2["constraint_est"]), 1))
    poseidon2_cheaper = p2["constraint_est"] < b3["constraint_est"]
    print(json.dumps({
        "n_links": N_LINKS,
        "iterations": N_ITER,
        "blake3": b3,
        "poseidon2": p2,
        "winner_composite": winner,
        "composite_ratio": ratio,
        "prover_ratio": prover_ratio,
        "size_ratio": size_ratio,
        "constraint_ratio": constraint_ratio,
        "proof_size_equal": b3["proof_bytes"] == p2["proof_bytes"],
        "poseidon2_cheaper_in_circuit": poseidon2_cheaper,
        "ruling_b_stands": not poseidon2_cheaper,
        "new_ruling_required": poseidon2_cheaper,
        "verdict": (
            "FOUNDER RULING 2026-12-05: Poseidon2 is the in-circuit inner "
            "hash; Blake3 remains the native transcript/commitment layer. "
            "The decision axis is in-circuit constraint count: Poseidon2 is "
            "field-native (~1,032 constraints/64B) vs Blake3 bit-emulated "
            "(~7,840 constraints/64B), ~7.6x cheaper. See "
            "docs/DECISIONS/A7-INNER-HASH-RULING.md."
            if poseidon2_cheaper
            else "see numbers"
        ),
    }, indent=2))


if __name__ == "__main__":
    main()
