"""1.5 (premise): instrument the INSTALLED v4 challenge draws and check the
transcript ORDER.

KUN-FL L3: the shipped v4 path is the LIFTED one, which draws through
challenge_sites._ext34_draw with the v5 tags (kun/batch/rho/v5,
kun/batch/alpha/v5). This audit therefore hooks that single low-level draw and
classifies each call by tag and arity:
    rho_base   tag .../rho/...   1 part   (root0 only)
    rho_q      tag .../rho/...   2 parts  (root0, idx0)
    alpha      tag .../alpha/... 2 parts  (chain_root, k)
The order must be:
  rho_base            (consumes root0 only)
  alpha x r           (global chain, each from the previous root)
  for each query:  rho_q (root0, idx0)  BEFORE  that query's alphas
and no draw may occur whose input was committed after it. This checks the
IMPLEMENTATION premise of the FS transcript-order argument; the argument itself
(no challenge can be ground from values committed later) is still to write.
"""
import json


def _classify(tag, parts):
    t = bytes(tag)
    if t.endswith(b"/rho/v5") or t.endswith(b"/rho/v4"):
        return "rho_q" if len(parts) >= 2 else "rho_base"
    if t.endswith(b"/alpha/v5") or t.endswith(b"/alpha/v4"):
        return "alpha"
    return "unknown:" + t.decode("latin-1", "replace")


def observed_order(trace_count=2, n0=64, final_size=8, q=2, fold_factor=2):
    from harmos.lib.kun import batched_v4 as V
    from harmos.lib.kun import challenge_sites as CS
    log = []
    orig_draw = CS._ext34_draw

    def hook(tag, *parts):
        log.append({"fn": _classify(tag, parts), "nargs": len(parts),
                    "tag": bytes(tag).decode("latin-1", "replace")})
        return orig_draw(tag, *parts)

    traces = [[(t + 1) * (i * i % 97) % V.P for i in range(n0)] for t in range(trace_count)]
    try:
        CS._ext34_draw = hook
        V.batched_prove_v4(traces, n0=n0, final_size=final_size, q=q,
                           fold_factor=fold_factor)
    finally:
        CS._ext34_draw = orig_draw
    return log


def audit(trace_count=2, n0=64, final_size=8, q=2, fold_factor=2):
    log = observed_order(trace_count, n0, final_size, q, fold_factor)
    seq = [e["fn"] for e in log]
    r = 0
    x = n0 // final_size
    while x > 1:
        x //= fold_factor
        r += 1
    block = ["rho_q"] + ["alpha"] * r
    expected = ["rho_base"] + ["alpha"] * r + block * q
    checks = {
        "first_draw_is_rho_base": (seq[0] == "rho_base") if seq else False,
        "exactly_one_rho_base": seq.count("rho_base") == 1,
        "rho_base_takes_one_arg": all(e["nargs"] == 1 for e in log if e["fn"] == "rho_base"),
        "rho_q_takes_two_args": all(e["nargs"] == 2 for e in log if e["fn"] == "rho_q"),
        "alpha_takes_two_args": all(e["nargs"] == 2 for e in log if e["fn"] == "alpha"),
        "rho_q_count_equals_q": seq.count("rho_q") == q,
        "alpha_count_is_r_times_(q+1)": seq.count("alpha") == r * (q + 1),
        "no_unknown_draws": all(e["fn"] in ("rho_base", "rho_q", "alpha") for e in log),
        "exact_expected_sequence": seq == expected,
    }
    return {"sequence": seq, "expected": expected, "rounds": r,
            "checks": checks, "all_checks_pass": all(checks.values()),
            "instrumented": "challenge_sites._ext34_draw (the INSTALLED lifted draw path)",
            "status": "IMPLEMENTATION premise checked by instrumentation; the FS transcript-order argument itself is still unwritten",
            "figure_or_gate_change": "none"}
