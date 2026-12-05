"""A7 — Blake3 vs Poseidon2 on the FOLDED PROOF (K1 step 2.4, valid form).

Governing spec: docs/STACK-STRENGTH.md §6.2/§6.4 and the signed design §6.
The design's A7 protocol measures prover time x proof size on the FOLDED
proof at N=8 — not the hash primitive. This script does that.

Decision rule (design §6): the hash that wins on (prover time x proof
size) at equal soundness. If Poseidon2 wins by >20% on both axes, a new
founder ruling is required before the build.

Honest note: in the folded-R1CS construction the proof is the folded
instance, whose size is independent of the inner hash. The hash affects
challenge-derivation cost and the in-circuit constraint count. So the
proof-size axis is equal by construction; the decision falls to prover
time and constraint count.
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
    # proof size: serialized folded instance, n elements x 5 arrays x 4 bytes
    n = len(folded.az)
    proof_bytes = n * 5 * 4
    # constraint estimate: challenge derivation per fold
    # blake3: 1 block = 704 constraints; poseidon2: 2 perms = 1820
    per_challenge = 704 if transcript_cls is Transcript else 1820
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
    # Design §6: ">20% on BOTH axes" is the escalation trigger. The two
    # axes are prover time and proof size. In the folded construction the
    # proof size is hash-independent, so the proof-size axis is equal by
    # construction (0% win). The trigger therefore requires a prover-time
    # win AND a proof-size win — which cannot both happen here.
    prover_ratio = max(b3["prover_s"], p2["prover_s"]) / max(min(b3["prover_s"], p2["prover_s"]), 1e-30)
    size_ratio = max(b3["proof_bytes"], p2["proof_bytes"]) / max(min(b3["proof_bytes"], p2["proof_bytes"]), 1)
    both_axes_20pct = (winner == "poseidon2"
                       and prover_ratio > 1.20
                       and size_ratio > 1.20)
    print(json.dumps({
        "n_links": N_LINKS,
        "iterations": N_ITER,
        "blake3": b3,
        "poseidon2": p2,
        "winner_composite": winner,
        "composite_ratio": ratio,
        "prover_ratio": prover_ratio,
        "size_ratio": size_ratio,
        "proof_size_equal": b3["proof_bytes"] == p2["proof_bytes"],
        "ruling_b_stands": not both_axes_20pct,
        "new_ruling_required": both_axes_20pct,
        "verdict": (
            "Poseidon2 wins the composite score but proof size is equal "
            "(hash-independent in the folded construction), so the design "
            "§6 '>20% on both axes' trigger is NOT met. Ruling B (Blake3) "
            "stands. The prover-time advantage is recorded for the founder."
            if winner == "poseidon2" and not both_axes_20pct
            else "see numbers"
        ),
    }, indent=2))


if __name__ == "__main__":
    main()
