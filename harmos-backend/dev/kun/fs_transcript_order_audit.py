"""1.5 (premise): instrument the v4 challenge draws and check the transcript ORDER.

Hooks challenge_sites.rho_base_ext34 / rho_q_ext34 / alpha_ext34 during a real
batched_prove_v4 and records the call sequence. The order must be:

  rho_base            (consumes root0 only)
  alpha x (r - 1)     (global chain, each from the previous root)
  for each query:  rho_q (root0, idx0)  BEFORE  that query's alphas

and no draw may occur whose input was committed after it. This checks the
IMPLEMENTATION premise of the FS transcript-order argument; the argument itself
(no challenge can be ground from values committed later) is still to write.
"""
from __future__ import annotations

import json


def observed_order(trace_count=2, n0=64, final_size=8, q=2, fold_factor=2):
    from harmos.lib.kun import batched_v4 as V
    from harmos.lib.kun import challenge_sites as CS
    names = ("rho_base_ext34", "rho_q_ext34", "alpha_ext34")
    orig = {n: getattr(CS, n) for n in names}
    log = []

    def wrap(n):
        f = orig[n]

        def g(*a, **k):
            log.append({"fn": n, "nargs": len(a)})
            return f(*a, **k)
        return g

    traces = [[(t + 1) * (i * i % 97) % V.P for i in range(n0)] for t in range(trace_count)]
    try:
        for n in names:
            setattr(CS, n, wrap(n))
        V.batched_prove_v4(traces, n0=n0, final_size=final_size, q=q,
                           fold_factor=fold_factor)
    finally:
        for n in names:
            setattr(CS, n, orig[n])
    return log


def audit(trace_count=2, n0=64, final_size=8, q=2, fold_factor=2):
    log = observed_order(trace_count, n0, final_size, q, fold_factor)
    seq = [e["fn"] for e in log]
    r = 0
    x = n0 // final_size
    while x > 1:
        x //= fold_factor
        r += 1
    block = ["rho_q_ext34"] + ["alpha_ext34"] * r
    expected = ["rho_base_ext34"] + ["alpha_ext34"] * r + block * q
    checks = {
        "first_draw_is_rho_base": seq[0] == "rho_base_ext34",
        "exactly_one_rho_base": seq.count("rho_base_ext34") == 1,
        "rho_base_takes_one_arg": all(e["nargs"] == 1 for e in log if e["fn"] == "rho_base_ext34"),
        "rho_q_takes_two_args": all(e["nargs"] == 2 for e in log if e["fn"] == "rho_q_ext34"),
        "alpha_takes_two_args": all(e["nargs"] == 2 for e in log if e["fn"] == "alpha_ext34"),
        "rho_q_count_equals_q": seq.count("rho_q_ext34") == q,
        "alpha_count_is_r_times_(q+1)": seq.count("alpha_ext34") == r * (q + 1),
        "exact_expected_sequence": seq == expected,
    }
    return {"sequence": seq, "expected": expected, "rounds": r,
            "checks": checks, "all_checks_pass": all(checks.values()),
            "status": "IMPLEMENTATION premise checked by instrumentation; the FS transcript-order argument itself is still unwritten",
            "figure_or_gate_change": "none"}
