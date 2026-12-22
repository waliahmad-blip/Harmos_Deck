"""3.6 - measured resource budgets for the v4 (512-bit quantum) path.

Measured unit costs, not guessed headline numbers. Python reference only; the
Rust release hash throughput is CITED from the committed record
(dev/kun/wide_digest1536_record.json) rather than re-measured here.
"""
from __future__ import annotations

import time


def _time(fn, n):
    t0 = time.perf_counter()
    for _ in range(n):
        fn()
    el = time.perf_counter() - t0
    return el, el / n


def budget_record() -> dict:
    from harmos.lib.kun import batched_v4 as V
    from harmos.lib.kun import ext_field34 as E
    from harmos.lib.kun.wide_digest1536 import hash1536

    a = tuple((i * i + 3 * i + 7) % E.FP for i in range(E.DEG))
    b = tuple((5 * i + 11) % E.FP for i in range(E.DEG))
    _, per_mul = _time(lambda: E.mul(a, b), 400)
    _, per_hash = _time(lambda: hash1536(b"x" * 136, b"leaf"), 60)

    traces = [[(t + 1) * (i * i % 97) % V.P for i in range(64)] for t in range(2)]
    t0 = time.perf_counter()
    pr = V.batched_prove_v4(traces, n0=64, final_size=8, q=2, fold_factor=2)
    prove_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    ok, why = V.batched_verify_v4(pr)
    verify_s = time.perf_counter() - t0
    blob = V.serialize_v4(pr)

    return {
        "instance_for_prove_verify": {"T": 2, "n0": 64, "final_size": 8, "q": 2},
        "python_unit_costs": {
            "ext_field34_mul_us": round(per_mul * 1e6, 2),
            "hash1536_136B_us": round(per_hash * 1e6, 2),
        },
        "python_prove_verify": {
            "prove_ms": round(prove_s * 1e3, 1),
            "verify_ms": round(verify_s * 1e3, 1),
            "verify_ok": bool(ok),
            "verify_why": why,
        },
        "wire_bytes_64_leaves": len(blob),
        "rust_release_cited": {
            "source": "dev/kun/wide_digest1536_record.json speed_rust_release",
            "hashes_per_second": 2070106.2,
            "us_per_hash": 0.483,
        },
        "scaling_note": "work scales as O(n0) leaf hashes + O(q * r) chain work per proof; this record measures UNIT costs and one 64-leaf instance, not a ladder-sized run",
        "figure_or_gate_change": "none",
    }
