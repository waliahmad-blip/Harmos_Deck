"""Founder-ruling contract tests (turn 29b — amended through Review-5/6).

Freezes: derived minimum 890 (recomputed live), adopted count 1000
(Amendment 1), Amendment 2 semantics (experimental; certified minimum
undetermined), the three-outcome guard with hypothesis precedence
(Review-6 RULE), the dedup sampler finding, and the benchmark artifact
at q=33/n0=256 and q=1000/n0=1024 with honest verification.
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _load_calc():
    p = BACKEND / "dev" / "kun" / "k6_i300_budget_calculator.py"
    spec = importlib.util.spec_from_file_location("k6calc_fr", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6calc_fr"] = M
    spec.loader.exec_module(M)
    return M


def test_derived_minimum_892_recomputed_live():
    M = _load_calc()
    r = M.i300_exp_query_count()
    a = M.THEOREM_3_3["a_effective_at_rho_1_16"]
    budget = 300 - M.THEOREM_3_3["fixed_term_bits_example_N20_base"]
    expected = math.ceil(budget / (-math.log2(a)))
    assert r["min_queries_justified"] == expected == 892


def test_adopted_count_1000_with_governance_chain():
    M = _load_calc()
    r = M.i300_exp_adopted_count()
    assert r["adopted_count"] == 1000
    assert r["derived_minimum"] == 892
    assert r["open_hypotheses"] == 0
    assert r["status"].startswith("WITHIN_CAP"), (
        "all ten FRI-theorem hypotheses are VERIFIED_IN_REPO")


def test_amendment2_recorded_in_ruling_doc():
    doc = (BACKEND / "docs" / "DECISIONS" /
           "KUN-FOUNDER-RULING-I300-QUERIES.md").read_text()
    assert "Amendment 2" in doc
    assert "certified minimum undetermined" in doc
    assert "SUPERSEDED" in doc or "superseded" in doc


def test_three_outcomes_all_reachable():
    # STRUCTURAL FINDING (turn 29c): under the degree-11 extension field the
    # commit term (3N/|F| ~= 2^-319.3) CAPS the budget — for targets above
    # ~319.3 bits the fixed term dominates, so EXCEEDS_CAP is UNREACHABLE
    # there: the profile jumps WITHIN_CAP -> NOT_CERTIFIABLE directly.
    # EXCEEDS_CAP becomes reachable only with a wider field (commit term
    # pushed below the query-term budget) — demonstrated at log2_field=400.
    M = _load_calc()
    lp = math.log2(2130706433)
    # WITHIN_CAP: no open hypotheses, count under the cap (extension field)
    r1 = M.assess_v2(300, log2_field=11 * lp, hypotheses_open=0)
    assert r1["outcome"] == "WITHIN_CAP" and r1["min_queries_justified"] == 921
    # EXCEEDS_CAP: wider field frees the budget; count exceeds the 1000 cap
    r2 = M.assess_v2(330, log2_field=400.0, hypotheses_open=0)
    assert r2["outcome"] == "EXCEEDS_CAP", r2.get("outcome")
    assert r2["min_queries_justified"] > 1000
    # NOT_CERTIFIABLE via open hypotheses (explicit count: the live count is 0)
    r3 = M.assess_v2(300, log2_field=11 * lp, hypotheses_open=1)
    assert r3["outcome"] == "NOT_CERTIFIABLE"
    # NOT_CERTIFIABLE via fixed-term dominance (base field)
    r4 = M.assess_v2(300, log2_field=lp)
    assert r4["outcome"] == "NOT_CERTIFIABLE"
    # the unreachability finding, frozen: extension field at target 330
    r5 = M.assess_v2(330, log2_field=11 * lp, hypotheses_open=0)
    assert r5["outcome"] == "NOT_CERTIFIABLE", (
        "extension-field commit term must dominate targets above ~319.3 bits")


def test_benchmark_33_and_1000_both_verify():
    p = BACKEND / "dev" / "kun" / "k6_i300_query_benchmark.json"
    data = json.loads(p.read_text())
    runs = data["runs"]
    assert runs["q33_n256"]["verify_ok"]
    assert runs["q1000_n1024"]["verify_ok"]
    assert runs["q1000_n1024"]["actual_chains"] == 1000
    assert runs["q33_n256"]["actual_chains"] == 33


def test_dedup_sampler_finding_recorded():
    p = BACKEND / "dev" / "kun" / "k6_i300_query_benchmark.json"
    data = json.loads(p.read_text())
    sem = data["sampler_semantics"]
    assert sem["dedup"] is True
    assert "q <= n0" in sem["hard_constraint"]
    # and the occupancy evidence: distinct indices == q (dedup at work)
    runs = data["runs"]
    assert runs["q1000_n1024"]["distinct_initial_indices"] == 1000


def test_cross_domain_ratios_carry_the_caveat():
    p = BACKEND / "dev" / "kun" / "k6_i300_query_benchmark.json"
    data = json.loads(p.read_text())
    assert data["ratios_1000_over_33_cross_domain"]
    assert "different domain sizes" in data["cross_domain_caveat"]
