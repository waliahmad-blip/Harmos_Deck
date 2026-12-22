"""v4 ladder over the Harmos field FP (512-bit QUANTUM target).

Mirrors dev/kun/advisor_gate.py ladder() but replaces two things:
  - the field in the degree term is FP = 3*2^30 + 1 (not KoalaBear), and
  - the rate is the theorem-exact a = 817/1024.
W = 93 is the grinding budget (S24).
"""
from __future__ import annotations

import math

FP = 3221225473
# a = 817/1024 is the CODE RATE; the per-query soundness is -log2(a).
CODE_RATE = 817 / 1024
BITS_PER_QUERY = -math.log2(CODE_RATE)
W = 93
S = 16


def ladder_v4(T: int, w: int = W, s: int = S) -> tuple:
    q = math.ceil((T + w) / BITS_PER_QUERY)
    n0 = 1
    while n0 < q:
        n0 <<= 1
    m = s * n0
    t = int(math.log2(n0))
    d = math.ceil((T + w + math.log2(t * m)) / math.log2(FP))
    return q, n0, d


def ladder_record(targets=(300, 600, 1024)) -> dict:
    rows = {}
    for T in targets:
        q, n0, d = ladder_v4(T)
        rows[str(T)] = {"q": q, "n0": n0, "deg": d,
                        "quantum_bits": T / 2.0}
    return {"field": "Harmos FP = 3221225473", "rate": "817/1024", "w": W,
            "rows": rows, "figure_or_gate_change": "none"}
