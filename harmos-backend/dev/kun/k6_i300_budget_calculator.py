"""I300/REF soundness budget calculator (advisor addendum, directive 7).

Query count is an OUTPUT of the gate, not an input. Implements the
advisor's model: a theorem supplies a query-dependent term a^q (a = the
theorem's EFFECTIVE acceptance factor, never assumed from the code rate)
plus fixed additive terms. Verdicts:
  - smallest query count justified by the theorem for a target, OR
  - "unreachable by increasing queries" when a fixed term already
    exhausts the budget.
Run twice per the advisor: q=33 fixed (what can REF claim?) and the I300
budget fixed (what must I300 run?). Re-run on the confidential profile
when masking changes degrees or openings.

Date-boundary note (advisor directive 9): theorem constants carry their
primary-source date; nothing here is labeled "current as of 2026".
"""
from __future__ import annotations

import math

KOALABEAR_P = 2130706433  # KoalaBear prime
import sys

# Sourced constants (provenance in dev/kun/k6_i300_theorem12.py
# SOURCED_VALUES + docs/refs/ excerpts; dates = paper publication dates).
THEOREM_3_3 = {
    "name": "FRI Theorem 3.3 (ECCC TR17-134 rev2 / ICALP 2018 eq. 8-10)",
    "primary_source_date": "2018-07-04 (ICALP); rev2 2018-01-12 (ECCC)",
    "a_effective_at_rho_1_16": 1 - (1 - 3 / 16 - 4 / 1024.0) / 4,
    "form": "fixed + a^q",
    "fixed_term_bits_example_N20_base": 9.40,
}
CONJECTURE_3_4 = {
    "name": "Conjecture 3.4 at maximal distance (ECCC rev2)",
    "primary_source_date": "2018-01-12",
    "a_effective_at_rho_1_16": 1 / 16,
    "form": "a^q (conjectured)",
    "status": "CONJECTURE — never a headline without the label",
}


def required_a(target_bits: int, q: int) -> float:
    """The advisor's row generator: a <= 2^(-s/q)."""
    return 2.0 ** (-target_bits / q)


def min_queries(target_bits: int, a: float) -> int:
    """Smallest q with a^q <= 2^-target."""
    if not 0 < a < 1:
        raise ValueError("a must be in (0,1)")
    return math.ceil(target_bits / (-math.log2(a)))


def assess(theorem: dict, target_bits: int, q_fixed: int | None = None,
           fixed_term_bits: float = 0.0) -> dict:
    """Advisor verdict shape: smallest justified q, or unreachable."""
    a = theorem["a_effective_at_rho_1_16"]
    budget_for_queries = target_bits - fixed_term_bits
    if budget_for_queries <= 0:
        return {"verdict": "unreachable by increasing queries",
                "reason": "fixed additive term already exhausts the budget",
                "theorem": theorem["name"]}
    q_needed = min_queries(budget_for_queries, a)
    out = {
        "theorem": theorem["name"],
        "a_effective": round(a, 6),
        "target_bits": target_bits,
        "fixed_term_bits": fixed_term_bits,
        "min_queries_justified": q_needed,
        "required_a_at_q": {str(q): round(required_a(budget_for_queries, q), 6)
                            for q in (33, 76, 152, 404)},
    }
    if q_fixed is not None:
        bits_at_q = -q_fixed * math.log2(a)
        out["bits_at_fixed_q"] = round(bits_at_q, 2)
        out["fixed_q_verdict"] = (
            f"q={q_fixed} delivers {bits_at_q:.2f} query-term bits "
            f"under this theorem; REF publishes only this, no conjectural "
            f"headline" if theorem is CONJECTURE_3_4 else
            f"q={q_fixed} delivers {bits_at_q:.2f} query-term bits under "
            f"this theorem")
    return out


def advisor_requirement_table() -> list[dict]:
    """The addendum's table, verbatim arithmetic (directive 3)."""
    rows = []
    for s, note in ((128, "REF theorem-ledger header row"),
                    (300, "granting even the optimistic a=1/16: 33 queries "
                          "give 132, not 300"),
                    (303, "illustrative reservation for other terms")):
        rows.append({
            "goal_bits": s,
            "a_required_at_33q": round(required_a(s, 33), 6),
            "note": note,
            "q_if_a_1_16": min_queries(s, 1 / 16),
            "q_if_a_1_4": min_queries(s, 1 / 4),
        })
    return rows


def run_twice() -> dict:
    """Directive 7: run the calculator twice."""
    return {
        "REF_q33_fixed": assess(
            THEOREM_3_3, 128, q_fixed=33,
            fixed_term_bits=THEOREM_3_3["fixed_term_bits_example_N20_base"]),
        "REF_q33_conjecture_labeled": assess(
            CONJECTURE_3_4, 128, q_fixed=33),
        "I300_budget_fixed": assess(
            THEOREM_3_3, 300, q_fixed=None,
            fixed_term_bits=THEOREM_3_3["fixed_term_bits_example_N20_base"]),
        "I300_budget_conjecture": assess(
            CONJECTURE_3_4, 300, q_fixed=None),
        "advisor_requirement_table": advisor_requirement_table(),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(run_twice(), indent=1))

def i300_exp_query_count(target_bits: int = 300) -> dict:
    """The KUN-I300-EXP query count, DERIVED not hardcoded (founder ruling
    2026-12-08: the proven-theorem path at any cost). Re-derives from the
    sourced Theorem 3.3 parameters on every call — if C1 sourcing later
    strengthens the effective acceptance factor, this number drops by
    itself. Conditional on the FRI theorem module's open hypotheses
    (domain, degree, field consistency, fold scope, terminal, sampler,
    oracle model) — tracked, not waived."""
    fixed = THEOREM_3_3["fixed_term_bits_example_N20_base"]
    r = assess(THEOREM_3_3, target_bits, q_fixed=None, fixed_term_bits=fixed)
    r["founder_ruling"] = ("2026-12-08: proven-theorem path adopted 'at any "
                           "cost' (docs/DECISIONS/"
                           "KUN-FOUNDER-RULING-I300-QUERIES.md); the count is "
                           "derived, re-derived on parameter change")
    r["conditional_on"] = [
        "evaluation domain pinned + subgroup structure",
        "degree bounds = actual enforced degrees",
        "cross-field consistency (P/FP bridge on the production path)",
        "fold-arity schedule within theorem scope",
        "terminal degree reached",
        "challenge sampler unbiased over the full extension element",
        "committed-oracle model stated with externally enforced roots",
    ]
    return r

# Founder Amendment 1 (2026-12-08): the ADOPTED I300-EXP count — the
# founder's margin above the derived minimum. The derived count remains
# the FLOOR; if a parameter change raises the derived count above this,
# a new founder ruling is required (margin must never silently invert).
ADOPTED_I300_COUNT = 1000
ADOPTED_Q300_COUNT = 2128  # founder ruling: covers derived 1842 and ladder q 2128


def i300_exp_adopted_count(target_bits: int = 300) -> dict:
    """Adopted I300-EXP count with its governance chain and the Review-5/6
    three-outcome semantics. Amendment 2: 1,000 is EXPERIMENTAL; the
    certified minimum is UNDETERMINED while hypotheses are open — open
    hypotheses take PRECEDENCE over cap arithmetic (Review-6 RULE)."""
    derived = i300_exp_query_count(target_bits)
    dmin = derived["min_queries_justified"]
    open_n = _open_hypothesis_count()
    if open_n > 0:
        status = ("NOT_CERTIFIABLE (open hypotheses: benchmark may run; "
                  "release claim may not — Review-6 precedence)")
        outcome = "NOT_CERTIFIABLE"
    elif dmin > ADOPTED_I300_COUNT:
        status = ("MARGIN-INVERTED — derived minimum exceeds the adopted "
                  "count; new founder ruling required")
        outcome = "EXCEEDS_CAP"
    else:
        status = "WITHIN_CAP — adopted count covers the derived minimum"
        outcome = "WITHIN_CAP"
    return {
        "adopted_count": ADOPTED_I300_COUNT,
        "derived_minimum": dmin,
        "margin_queries": ADOPTED_I300_COUNT - dmin,
        "open_hypotheses": open_n,
        "outcome": outcome,
        "status": status,
        "derived": derived,
    }

# ===========================================================================
# v2 (Review-5 corrections, turn 27): probability composition before bits,
# exact rationals, three-outcome guard, honest event naming, domain ints.
# ===========================================================================

from fractions import Fraction

# EXACT parameters (unrounded, per Review-5 correction 1):
#   eta=1, N=2^20, rho=1/16:
#   cap c = (1 - 3/16 - 2/1024)/4 = (830/1024)/4 = 415/2048
#   a = 1 - c = 1633/2048
A_THEOREM_3_3_EXACT = Fraction(817, 1024)
DOMAIN_CARDINALITY_N = 2 ** 20          # integer, stored beside every eval
COMMIT_PHASE_EVENT = ("FRI commit-phase algebraic error, eq. 8 term "
                      "3*|L^(0)|/|F| — NOT SHA-512 Merkle collision resistance "
                      "(Review-5 naming correction)")


def commit_phase_fraction(log2_field: float, field_cardinality: "int | None" = None) -> Fraction:
    """FRI commit-phase algebraic error 3*|L^(0)|/|F| as an exact Fraction.

    EXACT INTEGER PATH (added for the founder's 512-bit QUANTUM ruling):
    pass field_cardinality = p**d. The float path 2**log2_field overflows for
    log2|F| > ~1023, and a 512-bit quantum figure needs T = 1024 classical,
    i.e. log2|F| > 1045.6. The float path is kept and now raises a clear error
    instead of OverflowError.
    """
    if field_cardinality is not None:
        den = int(field_cardinality)
    else:
        if log2_field > 1000.0:
            raise ValueError(
                "log2_field=%.3f exceeds the float-exponent path; pass "
                "field_cardinality=p**d as an exact int" % log2_field)
        den = int(round(2 ** log2_field))
    return Fraction(3 * DOMAIN_CARDINALITY_N, den)


def assess_v2(target_bits: int, log2_field: float,
              a: Fraction = A_THEOREM_3_3_EXACT,
              hypotheses_open: int | None = None,
    field_cardinality: int | None = None,
    adopted: int | None = None) -> dict:
    """Review-5 composition: epsilon_total <= epsilon_fixed + a^q.
    Step 1: require epsilon_fixed < 2^-target (else NOT_CERTIFIABLE —
    no query count fixes a dominating fixed term).
    Step 2: solve a^q <= 2^-target - epsilon_fixed for the smallest q."""
    target_frac = Fraction(1, 2 ** target_bits)
    fixed_frac = commit_phase_fraction(log2_field, field_cardinality=field_cardinality)
    base = {
        "theorem": "FRI Theorem 3.3 (ECCC TR17-134 rev2 eq. 8-10)",
        "target_bits": target_bits,
        "domain_cardinality_N": DOMAIN_CARDINALITY_N,
        "log2_field": round(log2_field, 3),
        "a_exact": f"{a.numerator}/{a.denominator}",
        "a_decimal": round(float(a), 9),
        "bits_per_query": round(-math.log2(float(a)), 4),
        "commit_phase_event": COMMIT_PHASE_EVENT,
        "commit_phase_fraction": f"{fixed_frac.numerator}/{fixed_frac.denominator}",
        "commit_phase_bits": round((math.log2(fixed_frac.denominator) - math.log2(fixed_frac.numerator)), 2)
        if fixed_frac > 0 else None,
        "hypotheses_open": hypotheses_open,
    }
    if fixed_frac >= target_frac:
        base.update({
            "outcome": "NOT_CERTIFIABLE",
            "reason": ("commit-phase term alone (2^"
                       f"{round((math.log2(fixed_frac.denominator) - math.log2(fixed_frac.numerator)), 2)}) already "
                       f"exceeds the {target_bits}-bit budget — unreachable by "
                       "increasing queries (Review-5 composition rule)"),
        })
        return base
    if hypotheses_open is None:
        hypotheses_open = _open_hypothesis_count()
    slack = target_frac - fixed_frac
    slack_bits = -math.log2(float(slack))
    q_min = math.ceil(slack_bits / (-math.log2(float(a))))
    # Review-6 correction 1: missing hypotheses take PRECEDENCE over cap
    # arithmetic. EXCEEDS_CAP is reserved for a justified minimum above the
    # founder's cap with all hypotheses closed.
    if hypotheses_open > 0:
        outcome = "NOT_CERTIFIABLE"
    elif q_min > (ADOPTED_I300_COUNT if adopted is None else adopted):
        outcome = "EXCEEDS_CAP"
    else:
        outcome = "WITHIN_CAP"
    base.update({
        "outcome": outcome,
        "open_hypotheses": hypotheses_open,
        "slack_bits_after_fixed": round(slack_bits, 2),
        "min_queries_justified": q_min,
        "note": ("EXCEEDS_CAP: arithmetic certified, hypotheses open — "
                 "benchmark may run; release claim may not (Review-5 D3)"
                 if hypotheses_open else "fully certified"),
    })
    return base


def advisor_corrected_table() -> list[dict]:
    """R9 table at a = 817/1024 (delta_0 = 207/1024):
    33 -> 10.75; 892 -> 290.6; 921 -> 300.1; 1000 -> 325.8."""
    a = float(A_THEOREM_3_3_EXACT)
    out = []
    for q in (33, 892, 921, 1000):
        out.append({"queries": q,
                    "query_term_bits": round(q * (-math.log2(a)), 2)})
    return out

class GraduationError(ValueError):
    pass


def graduate_bit_figure(figure: str, degree_gate_id: str | None,
                        distance_implication_id: str | None) -> dict:
    """Review-5 next-commit directive: NO bit figure graduates from
    'theorem example' to 'KUN verifier bound' without BOTH a degree-gate
    artifact ID and a distance-implication ID. Fail-closed."""
    missing = []
    if not degree_gate_id or not str(degree_gate_id).strip():
        missing.append("degree-gate artifact ID (KUN-FRI-DEGREE-GATE)")
    if not distance_implication_id or not str(distance_implication_id).strip():
        missing.append("distance-implication ID (falsity -> distance leg)")
    if missing:
        raise GraduationError(
            f"bit figure {figure!r} cannot graduate to a KUN verifier bound; "
            f"missing: {', '.join(missing)}")
    return {
        "figure": figure,
        "degree_gate_id": degree_gate_id,
        "distance_implication_id": distance_implication_id,
        "status": "graduated to KUN verifier bound (conditional on the "
                  "artifact contents, which reviewers must check)",
    }

def _open_hypothesis_count() -> int:
    """Live count of OPEN hypotheses from the FRI theorem module's ledger.
    Case-insensitive on the enum (HypothesisStatus.OPEN has .name == "OPEN"
    but .value == "open" — the turn-29 bug compared .name to lowercase)."""
    import importlib.util
    from pathlib import Path
    p = Path(__file__).resolve().parent / "k6_i300_fri_theorem.py"
    spec = importlib.util.spec_from_file_location("k6fri_guard", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6fri_guard"] = M
    spec.loader.exec_module(M)
    rep = M.build_report()
    count = 0
    for h in rep.ledger:
        st = getattr(h, "status", None)
        name = str(getattr(st, "name", "")).upper()
        val = str(getattr(st, "value", "")).lower()
        if name == "OPEN" or val == "open":
            count += 1
    return count

# ===========================================================================
# BCI+20 mode (turn 33): the modern proven batched-FRI soundness bound,
# sourced via ethSTARK v1.2 Theorem 3 (= [BCI+20, Thm 8.3]) — banked at
# docs/refs/ethstark_thm3_extraction.md. alpha_0 = rho(1+1/2m) — ~4
# bits/query at rho=1/16 (vs ~0.34 under the 2018 Thm 3.3 reading).
# CALIBRATED against the paper's numerical example at rho=1/4 (the
# alpha-consistent rate; the example's stated 2^-4 is a flagged
# discrepancy). Commit-phase error carries (m+O(1))^7 factors — it CAPS
# the degree-11 field; the sweep finds degree-12..14 combos meeting 300
# bits at s=76..80. Conditional on the SAME open hypotheses —
# NOT_CERTIFIABLE precedence unchanged (Review-6).
# ===========================================================================

THEOREM_BCI20 = {
    "name": "BCI+20 Thm 8.3 (via ethSTARK v1.2 Thm 3)",
    "primary_source_date": "2020 FOCS / 2023 J.ACM; ethSTARK doc 2023",
    "form": "eps_C((m+O(1))^7 factors) + alpha_0^s, alpha_0=rho(1+1/2m)",
    "calibration": "paper example reproduced at rho=1/4 (see extraction md)",
}


def bci20_commit_error(q_bits, n_bits, rho, m, rounds, power=7):
    import math as _m
    n = 2.0 ** n_bits
    q = 2.0 ** q_bits
    l_sum = 2 * rounds
    t1 = 1.5 * ((m + 3.5) ** power / (3 * rho ** 1.5)) * (n * n / q)
    t2 = (rho ** -0.5) * ((2 * m + 1) ** power) * (n + 1) / q * l_sum
    return t1 + t2


def bci20_commit_error_exact(n_bits, q_bits, rho, m, rounds):
    """BCI+20 Lemma 8.2 (page 39 of 10467091.pdf) verbatim:

        eps_C = (m + 1/2)^7 * |D|^2 / (2 rho^{3/2} |F|)
              + (2m + 1)(|D| + 1) * prod_i l^(i) / (sqrt(rho) |F|)

    prod_i l^(i) is the product of the prover-message ratios |D^(i)|/|D^(i+1)|
    (for a 2-to-1 fold chain over `rounds` rounds it is 2^rounds).
    """
    n = 2.0 ** n_bits
    q = 2.0 ** q_bits
    prod_l = 2.0 ** rounds
    t1 = ((m + 0.5) ** 7) * (n * n) / (2.0 * (rho ** 1.5) * q)
    t2 = (2 * m + 1) * (n + 1) * prod_l / ((rho ** 0.5) * q)
    return t1 + t2


def assess_bci20(target_bits=300, n_bits=20, ext_degree=14, m=3,
                 rounds=20, rho_num=1, rho_den=16, hypotheses_open=None):
    import math as _m
    rho = rho_num / rho_den
    q_bits = ext_degree * _m.log2(KOALABEAR_P)
    ec = bci20_commit_error(q_bits, n_bits, rho, m, rounds, power=7)
    ec_bits = -_m.log2(ec) if ec > 0 else float("inf")
    a0 = rho * (1 + 1.0 / (2 * m))
    bpq = -_m.log2(a0)
    out = {
        "theorem": THEOREM_BCI20["name"],
        "target_bits": target_bits, "ext_degree": ext_degree, "m": m,
        "q_bits": round(q_bits, 2),
        "alpha_0": round(a0, 8), "bits_per_query": round(bpq, 4),
        "commit_phase_bits": round(ec_bits, 2),
        "commit_phase_event": "BCI+20 commit-phase error eps_C — NOT SHA-512",
    }
    if hypotheses_open is None:
        hypotheses_open = _open_hypothesis_count()
    out["open_hypotheses"] = hypotheses_open
    if ec >= 2 ** -target_bits:
        out.update({"outcome": "NOT_CERTIFIABLE",
                    "reason": (f"commit term 2^-{ec_bits:.0f} dominates at "
                               f"ext degree {ext_degree} — widen the field")})
        return out
    slack = 2 ** -target_bits - ec
    s_need = _m.ceil((-_m.log2(slack)) / bpq)
    out["min_queries_justified"] = s_need
    if hypotheses_open > 0:
        out["outcome"] = "NOT_CERTIFIABLE"
    elif s_need > ADOPTED_I300_COUNT:
        out["outcome"] = "EXCEEDS_CAP"
    else:
        out["outcome"] = "WITHIN_CAP"
    return out


def bci20_sweep(target_bits=300, n_bits=20, rounds=20):
    out = []
    for deg in (11, 12, 13, 14, 15, 16):
        for m in (3, 20, 2047):
            r = assess_bci20(target_bits, n_bits, deg, m, rounds,
                             hypotheses_open=0)
            out.append({"ext_degree": deg, "m": m,
                        "commit_bits": r["commit_phase_bits"],
                        "s": r.get("min_queries_justified"),
                        "meets": r["outcome"] != "NOT_CERTIFIABLE"
                        or "dominates" not in r.get("reason", "")})
    return out
