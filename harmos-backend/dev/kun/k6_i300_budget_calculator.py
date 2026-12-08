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

# Sourced constants (provenance in dev/kun/k6_i300_theorem12.py
# SOURCED_VALUES + docs/refs/ excerpts; dates = paper publication dates).
THEOREM_3_3 = {
    "name": "FRI Theorem 3.3 (ECCC TR17-134 rev2 / ICALP 2018 eq. 8-10)",
    "primary_source_date": "2018-07-04 (ICALP); rev2 2018-01-12 (ECCC)",
    "a_effective_at_rho_1_16": 1 - (1 - 3 / 16 - 2 / 1024.0) / 4,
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
