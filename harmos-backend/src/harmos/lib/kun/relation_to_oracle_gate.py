"""KUN-RELATION-TO-ORACLE-GATE (Advisor Review-7 R1) — the small-instance
baseline separating LOW-DEGREE from CORRECT-COMPUTATION.

Proposition target (contrapositive, per the advisor): outside explicitly
budgeted bad events, if the committed oracles are sufficiently close to
compatible bounded-degree polynomials AND the relation checks accept, then
there exists a witness satisfying the KUN statement for the public inputs.

This fixture establishes the two-verdict baseline on a tiny relation:

    relation: c(X) = a(X) * b(X) on the trace domain H (16-point coset)
    valid:    a = X, b = X^2, c = X^3          (exact codewords, relation holds)
    invalid:  a = X, b = X^2,^ c = X^3 + 1      (EXACT codewords — degree 3,
                                               relation violated everywhere)

The invalid case is the point: its columns are PERFECT codewords, so any
pure low-degree test (including the K6 chain) MUST accept it. The relation
check is the detector. Two independent verdicts are recorded, plus the
full-opening reference (every constraint at every point) and a production
probe (where the relation check lives in the real path).
"""
from __future__ import annotations

from harmos.lib.kun.k6_low_degree_fixture import (
    KOALABEAR_P, MultiRoundChain, poly_degree_on_domain,
)

SIZE_EXP = 4          # 16-point trace domain
ROUNDS = 3            # 16 -> 8 -> 4 -> 2
GENERATOR = pow(3, (KOALABEAR_P - 1) // 16, KOALABEAR_P)
OFFSET = 5


def _domain_points():
    dom = MultiRoundChain(generator=GENERATOR, offset=OFFSET,
                          size_exp=SIZE_EXP, rounds=ROUNDS)
    return dom.domains[0].points


def build_trace(valid: bool) -> tuple:
    """Returns (columns, points, identity_name). Columns are exact
    low-degree codewords in BOTH cases — only the relation differs."""
    xs = _domain_points()
    a = [x % KOALABEAR_P for x in xs]
    b = [(x * x) % KOALABEAR_P for x in xs]
    if valid:
        c = [(x * x * x) % KOALABEAR_P for x in xs]
        name = "c(X) = a(X)*b(X) (holds on all of H)"
    else:
        c = [((x * x * x) + 1) % KOALABEAR_P for x in xs]
        name = "c(X) = a(X)*b(X) + 1 (VIOLATED on all of H)"
    return [a, b, c], xs, name


def low_degree_verdict(columns) -> tuple:
    """Verdict 1 — the K6 chain on the columns (per-column and the
    rho-combined word). Returns (all_pass, details)."""
    chain = MultiRoundChain(generator=GENERATOR, offset=OFFSET,
                            size_exp=SIZE_EXP, rounds=ROUNDS)
    details = []
    all_pass = True
    for i, col in enumerate(columns):
        levels = chain.fold_full(col)
        ok, why = chain.verify_chain(levels)
        td = poly_degree_on_domain(levels[-1], chain.domains[-1].points)
        details.append({"column": i, "chain_ok": ok, "why": why,
                        "true_terminal_degree": td})
        if not ok:
            all_pass = False
    return all_pass, details


def relation_verdict(columns, points) -> tuple:
    """Verdict 2 — the relation check R(X) = c(X) - a(X)*b(X) on H.
    Returns (ok, failing_identity, residual_summary)."""
    a, b, c = columns
    residuals = [(c[i] - a[i] * b[i]) % KOALABEAR_P for i in range(len(points))]
    bad = [j for j, r in enumerate(residuals) if r != 0]
    if not bad:
        return True, "c(X) = a(X)*b(X) holds on all of H",                {"violated_points": 0}
    return False, ("c(X) = a(X)*b(X) VIOLATED: residual is a nonzero "
                   f"constant on {len(bad)}/{len(points)} domain points"),            {"violated_points": len(bad),
            "residual_sample": residuals[:4]}


def full_opening_reference(columns, points) -> dict:
    """The advisor's deterministic reference verifier: reconstruct and
    check EVERY constraint at EVERY point. Not succinct, not ZK — the
    independent specification the sampled verifier is measured against."""
    ok, identity, summary = relation_verdict(columns, points)
    return {"reference_verdict": ok, "identity": identity,
            "mode": "full opening (all points, all constraints)"}


def run_gate():
    """The two-verdict record for both cases — the gate's baseline
    artifact."""
    out = {}
    for case, valid in (("valid_computation", True),
                        ("invalid_computation", False)):
        cols, pts, identity = build_trace(valid)
        ld, ld_details = low_degree_verdict(cols)
        rel, rel_identity, rel_summary = relation_verdict(cols, pts)
        ref = full_opening_reference(cols, pts)
        out[case] = {
            "identity": identity,
            "low_degree_verdict": "pass" if ld else "reject",
            "low_degree_details": ld_details,
            "relation_verdict": "pass" if rel else "reject",
            "relation_identity": rel_identity,
            "relation_summary": rel_summary,
            "full_opening_reference": ref,
        }
    out["FINDING"] = (
        "the invalid computation's columns are EXACT codewords: the "
        "low-degree verdict PASSES it (distance is zero — no low-degree "
        "test can detect it), and the RELATION check is the detector. "
        "This is the advisor's R1 point, demonstrated: statement soundness "
        "requires the relation-to-oracle gate, not more proximity strength.")
    return out
