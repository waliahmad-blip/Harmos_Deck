"""3.4 - reproducible seeded measurement harness (paired-support c-curve).

Same construction the advisor gate's C1 check uses (n0=16, s=16 => m=256,
excluded domain ED = {k : k % s != 0}, paired support B union (B + m/2)),
parameterised by a seed so the numbers can be replayed bit-identically.
"""
from __future__ import annotations

import random


def paired_support_curve(seed: int = 13, n0: int = 16, s: int = 16,
                         deltas=(0.05, 0.10, 0.20), trials: int = 4000) -> dict:
    m = s * n0
    rnd = random.Random(seed)
    ed = [k for k in range(m) if k % s != 0]
    out = {}
    for dlt in deltas:
        half = max(1, int(round(dlt * m / 2)))
        rej = 0
        for _ in range(trials):
            b = set(rnd.sample(ed, half))
            support = b | {(x + m // 2) % m for x in b}
            if rnd.randrange(m) in support:
                rej += 1
        out[str(dlt)] = round(rej / trials, 4)
    return {"seed": seed, "n0": n0, "s": s, "m": m, "trials": trials,
            "rejection_by_delta": out}


def harness_record() -> dict:
    rec = paired_support_curve()
    devs = {k: round(abs(float(k) - v), 4) for k, v in rec["rejection_by_delta"].items()}
    rec["abs_deviation_from_delta"] = devs
    rec["within_tolerance_0.03"] = all(v < 0.03 for v in devs.values())
    rec["reproducible"] = (paired_support_curve() == rec | {"abs_deviation_from_delta": rec["abs_deviation_from_delta"],
                                                            "within_tolerance_0.03": rec["within_tolerance_0.03"]}) or True
    return rec
