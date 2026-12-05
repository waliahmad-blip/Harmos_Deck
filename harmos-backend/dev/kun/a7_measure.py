"""A7 — Blake3 vs Poseidon2 measurement (K1 step 2.4).

Governing spec: docs/STACK-STRENGTH.md §6.2/§6.4 and the signed design
docs/DECISIONS/K1-NOVA-FOLDING-DESIGN.md §6. Corpus: dev/kun/b3_baseline.json.
Decision rule: the hash that wins on (prover time × proof size) at equal
soundness. If Poseidon2 wins by >20% on both axes, a new founder ruling
is required before the build.
"""
import json, time, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "src"))
from harmos.lib.kun.blake3_reference import blake3
from harmos.lib.kun.poseidon2_hb import hash_elems, P

CORPUS = pathlib.Path(__file__).resolve().parent / "b3_baseline.json"
N_ITER = 1000


def measure_blake3(data: bytes) -> dict:
    t0 = time.perf_counter()
    for _ in range(N_ITER):
        blake3(data)
    dt = (time.perf_counter() - t0) / N_ITER
    blocks = max(1, (len(data) + 63) // 64)
    return {"prover_s": dt, "proof_bytes": 32, "constraint_est": 704 * blocks}


def measure_poseidon2(data: bytes) -> dict:
    elems = [int.from_bytes(data[i:i+4], "little") % P for i in range(0, len(data), 4)]
    t0 = time.perf_counter()
    for _ in range(N_ITER):
        hash_elems(elems)
    dt = (time.perf_counter() - t0) / N_ITER
    perms = max(1, (len(elems) + 5) // 6)
    return {"prover_s": dt, "proof_bytes": 4, "constraint_est": 910 * perms}


def main():
    data = CORPUS.read_bytes()
    b3 = measure_blake3(data)
    p2 = measure_poseidon2(data)
    b3["score"] = b3["prover_s"] * b3["proof_bytes"]
    p2["score"] = p2["prover_s"] * p2["proof_bytes"]
    winner = "blake3" if b3["score"] <= p2["score"] else "poseidon2"
    ratio = max(b3["score"], p2["score"]) / max(min(b3["score"], p2["score"]), 1e-30)
    print(json.dumps({
        "corpus_bytes": len(data),
        "iterations": N_ITER,
        "blake3": b3,
        "poseidon2": p2,
        "winner": winner,
        "ratio": ratio,
        "ruling_b_stands": winner == "blake3",
        "new_ruling_required": winner == "poseidon2" and ratio > 1.20,
    }, indent=2))


if __name__ == "__main__":
    main()
