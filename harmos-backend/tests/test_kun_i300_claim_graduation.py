"""Graduation-rule regression test (Review-5 next-commit directive).

No bit figure graduates from "theorem example" to "KUN verifier bound"
without both a degree-gate ID and a distance-implication ID. Fail-closed.
"""
import importlib.util
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _load():
    p = BACKEND / "dev" / "kun" / "k6_i300_budget_calculator.py"
    spec = importlib.util.spec_from_file_location("k6calc_gr", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6calc_gr"] = M
    spec.loader.exec_module(M)
    return M


def test_graduation_fails_closed_without_ids():
    M = _load()
    try:
        M.graduate_bit_figure("2^-323.3 algebraic", None, None)
        raised = False
    except M.GraduationError as e:
        raised = True
        assert "degree-gate" in str(e) and "distance-implication" in str(e)
    assert raised


def test_graduation_fails_closed_with_only_one_id():
    M = _load()
    try:
        M.graduate_bit_figure("2^-323.3", "KUN-FRI-DEGREE-GATE#ledger", None)
        raised = False
    except M.GraduationError:
        raised = True
    assert raised


def test_graduation_succeeds_with_both_ids():
    M = _load()
    r = M.graduate_bit_figure("2^-323.3 algebraic",
                              "KUN-FRI-DEGREE-GATE#ledger",
                              "KUN-FRI-DEGREE-GATE#implication")
    assert r["status"].startswith("graduated")


def test_v2_composition_matches_review5_arithmetic():
    # Doctrine evolved (turn 29, Review-6 correction 1): open hypotheses take
    # PRECEDENCE over cap arithmetic — the top-level outcome is
    # NOT_CERTIFIABLE while any hypothesis is open, on BOTH field regimes.
    # The conditional query minimum (919) is still reported separately.
    M = _load()
    ext = M.assess_v2(300, log2_field=11 * __import__("math").log2(2130706433))
    assert ext["min_queries_justified"] == 921, ext.get("min_queries_justified")
    assert ext["outcome"] == "WITHIN_CAP"
    assert ext.get("open_hypotheses", 0) == 0
    ext_open = M.assess_v2(300, log2_field=11 * __import__("math").log2(2130706433),
                           hypotheses_open=1)
    assert ext_open["outcome"] == "NOT_CERTIFIABLE"
    base = M.assess_v2(300, log2_field=__import__("math").log2(2130706433))
    assert base["outcome"] == "NOT_CERTIFIABLE"


def test_advisor_correction_table_reproduced():
    # Tolerance-based: the advisor's printed figures are rounded to 1 decimal;
    # the live computation carries full precision (e.g. 326.66 vs "326.6").
    M = _load()
    rows = {r["queries"]: r["query_term_bits"]
            for r in M.advisor_corrected_table()}
    assert abs(rows[33] - 10.78) < 0.05
    assert abs(rows[892] - 290.6) < 0.5
    assert abs(rows[921] - 300.1) < 0.5
    assert abs(rows[1000] - 325.8) < 0.5
    # ordering sanity: the counts are monotonically increasing in bits
    assert rows[33] < rows[892] < rows[921] < rows[1000]
