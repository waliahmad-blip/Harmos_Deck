"""Budget calculator + verifier-map contract tests (advisor addendum).

Freezes: the advisor's requirement-table arithmetic, the two-run verdict
shape, the "unreachable" behavior, and the verifier map's stop-rule
findings (FP FRI out of scope; OOD absent; degree leg open).
"""
import importlib.util
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _load_calc():
    p = BACKEND / "dev" / "kun" / "k6_i300_budget_calculator.py"
    spec = importlib.util.spec_from_file_location("k6calc_t", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6calc_t"] = M
    spec.loader.exec_module(M)
    return M


def test_advisor_requirement_table_arithmetic():
    M = _load_calc()
    rows = M.advisor_requirement_table()
    by_goal = {r["goal_bits"]: r for r in rows}
    # advisor verbatim: 128 bits at 33 queries needs a <= 0.0680
    assert abs(by_goal[128]["a_required_at_33q"] - 0.0680) < 0.001
    # 300 bits at 33 queries needs a <= 0.00184
    assert abs(by_goal[300]["a_required_at_33q"] - 0.00184) < 0.0001
    # under a=1/16, 303 bits takes 76 queries; under a=1/4, 152
    assert by_goal[303]["q_if_a_1_16"] == 76
    assert by_goal[303]["q_if_a_1_4"] == 152


def test_sourced_theorem_3_3_a_is_not_the_rate():
    M = _load_calc()
    a = M.THEOREM_3_3["a_effective_at_rho_1_16"]
    assert abs(a - 0.7974) < 0.001, (
        "the sourced effective acceptance factor must be the Theorem 3.3 "
        "value (~0.797), NOT the code rate 1/16")
    # and the REF verdict at q=33 reflects the honest ~10.8-bit term
    r = M.assess(M.THEOREM_3_3, 128, q_fixed=33)
    assert 10.0 <= r["bits_at_fixed_q"] <= 11.5


def test_unreachable_when_fixed_term_exhausts_budget():
    M = _load_calc()
    r = M.assess(M.THEOREM_3_3, 5, q_fixed=None, fixed_term_bits=9.4)
    assert r["verdict"] == "unreachable by increasing queries"


def test_i300_run_names_the_count_decision():
    M = _load_calc()
    r = M.run_twice()
    i300 = r["I300_budget_fixed"]
    assert i300["min_queries_justified"] > 33, (
        "under the sourced theorem, I300 needs MORE than 33 queries — "
        "the two-questions correction made numeric")
    conj = r["I300_budget_conjecture"]
    assert conj["min_queries_justified"] < i300["min_queries_justified"], (
        "the conjectured a=1/16 must show its cheaper (unproven) count")


def test_verifier_map_stop_rule_findings_on_record():
    p = BACKEND / "docs" / "DECISIONS" / "KUN-FRI-VERIFIER-MAP.md"
    text = p.read_text()
    assert "OUT OF SCOPE" in text, "Q2 verdict (FP FRI harness) must be recorded"
    assert "NO out-of-domain" in text, "Q4 verdict (no DEEP step) must be recorded"
    assert "STOP RULE" in text or "Stop-rule" in text
    assert "FIX BEFORE increasing queries" in text, (
        "the degree-leg prerequisite must carry the advisor's stop rule")
