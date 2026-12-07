"""Contract tests for the FRI theorem hypothesis ledger.

Pin: the ledger's honesty (nothing verified without an artifact), the
exact query-count formula, the additive-term rule, and that the
KUN-I300-FRI-THEOREM-GATE cannot close while anything is open.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
FRI_MODULE = BACKEND_ROOT / "dev" / "kun" / "k6_i300_fri_theorem.py"


def _load_fri_module():
    spec = importlib.util.spec_from_file_location("k6_i300_fri_theorem", FRI_MODULE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("k6_i300_fri_theorem", mod)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def fri():
    return _load_fri_module()


@pytest.fixture(scope="module")
def report(fri):
    return fri.build_report()


# ----------------------------------------------------------------------
# Ledger honesty.
# ----------------------------------------------------------------------

def test_ledger_is_non_empty(report):
    assert len(report.ledger) >= 8, "advisor checklist demands many rows"


def test_every_hypothesis_has_detail(report):
    for h in report.ledger:
        assert h.detail, f"hypothesis {h.name} lacks detail"


def test_verified_rows_require_an_artifact(fri):
    with pytest.raises(ValueError):
        fri.Hypothesis(
            name="bad_row", status=fri.HypothesisStatus.VERIFIED_IN_REPO,
            detail="claims verified with no artifact")


def test_open_rows_require_an_obligation(fri):
    with pytest.raises(ValueError):
        fri.Hypothesis(
            name="bad_row", status=fri.HypothesisStatus.OPEN,
            detail="open with no obligation")


def test_field_consistency_obstruction_is_recorded(report):
    h = [x for x in report.ledger
         if x.name == "field_consistency_across_fri_layers"][0]
    assert h.status.value == "open"
    assert "embedding" in h.detail or "KoalaBear" in h.detail


def test_theorem_constants_row_demands_sourcing(report):
    h = [x for x in report.ledger
         if x.name == "theorem_constants_sourced_from_paper"][0]
    assert h.status.value == "open"
    assert "never" in h.open_obligation.lower() or "citation" in h.open_obligation.lower()


def test_no_hypothesis_is_verified_yet(report):
    # Honest as of this commit: theorem-facing work is all open.
    assert len(report.verified_hypotheses()) == 0, (
        "a hypothesis claims in-repo verification — name the artifact "
        "and update this pin deliberately")


# ----------------------------------------------------------------------
# Parameters.
# ----------------------------------------------------------------------

def test_per_query_ratio_is_not_estimated_from_rate(report):
    p = [x for x in report.parameters if x.name == "per_query_ratio_a"][0]
    assert not p.is_fixed
    assert "code rate" in p.provenance or "rate" in p.provenance


def test_all_theorem_parameters_currently_unfixed(report):
    # Honest as of this commit: none of the theorem inputs is pinned.
    assert len(report.unfixed_parameters()) == len(report.parameters)


def test_challenge_field_row_references_the_candidate(report):
    p = [x for x in report.parameters if x.name == "challenge_field"][0]
    assert "degree-11" in p.provenance or "extension" in p.provenance


# ----------------------------------------------------------------------
# Query-count formula: q = ceil(s / -log2(a)).
# ----------------------------------------------------------------------

def test_query_count_halving_ratio(fri):
    # a = 1/4 gives 2 bits per query: q = ceil(s/2).
    assert fri.query_count_for_allocation(300, 0.25) == 150
    assert fri.query_count_for_allocation(10, 0.25) == 5


def test_query_count_quartering_ratio(fri):
    # a = 1/16 gives 4 bits per query: q = ceil(s/4).
    assert fri.query_count_for_allocation(300, 1.0 / 16.0) == 75
    assert fri.query_count_for_allocation(303, 1.0 / 16.0) == 76  # ceil


def test_query_count_rounds_up(fri):
    # 10 bits at 3 bits/query = 3.333... -> 4.
    assert fri.query_count_for_allocation(10, 0.125) == 4


def test_query_count_exact_division_no_rounding(fri):
    assert fri.query_count_for_allocation(12, 0.125) == 4


def test_query_count_rejects_degenerate_ratio(fri):
    with pytest.raises(ValueError):
        fri.query_count_for_allocation(300, 1.0)
    with pytest.raises(ValueError):
        fri.query_count_for_allocation(300, 0.0)
    with pytest.raises(ValueError):
        fri.query_count_for_allocation(300, 1.5)


def test_query_count_rejects_nonpositive_allocation(fri):
    with pytest.raises(ValueError):
        fri.query_count_for_allocation(0, 0.25)
    with pytest.raises(ValueError):
        fri.query_count_for_allocation(-5, 0.25)


def test_query_count_matches_closed_form(fri):
    for s in (100, 150, 200, 250, 300):
        for a in (0.5, 0.25, 0.125, 1.0 / 32.0):
            expected = math.ceil(s / (-math.log2(a)))
            assert fri.query_count_for_allocation(s, a) == expected


# ----------------------------------------------------------------------
# Additive-term rule.
# ----------------------------------------------------------------------

def test_additive_terms_within_budget_pass(fri):
    fri.check_additive_terms(300, [132.0, 132.0, 224.0 - 200.0])
    # no exception


def test_additive_term_meeting_budget_raises(fri):
    with pytest.raises(fri.AdditiveTermExceedsBudget) as exc:
        fri.check_additive_terms(131.0, [131.0])
    assert "no query count fixes" in str(exc.value)


def test_additive_term_exceeding_budget_raises(fri):
    with pytest.raises(fri.AdditiveTermExceedsBudget):
        fri.check_additive_terms(100.0, [50.0, 120.0])


def test_empty_additive_list_passes(fri):
    fri.check_additive_terms(300, [])


def test_raised_error_names_the_offending_magnitude(fri):
    with pytest.raises(fri.AdditiveTermExceedsBudget) as exc:
        fri.check_additive_terms(50.0, [60.5])
    assert "60.5" in str(exc.value)


# ----------------------------------------------------------------------
# Per-term allocation convention.
# ----------------------------------------------------------------------

def test_allocation_convention_matches_advisor_example(fri):
    # t=300 with 3-bit margin => 303 per term (the worked example's 2^-303).
    assert fri.allocation_per_term(300, 8) == 303.0


def test_allocation_rejects_zero_terms(fri):
    with pytest.raises(ValueError):
        fri.allocation_per_term(300, 0)


# ----------------------------------------------------------------------
# Gate linkage.
# ----------------------------------------------------------------------

def test_gate_cannot_close_while_hypotheses_open(report):
    assert report.gate_can_close() is False


def test_gate_cannot_close_while_parameters_unfixed(report):
    assert len(report.unfixed_parameters()) > 0
    assert report.gate_can_close() is False


def test_gate_name_matches_statement_module(fri):
    # Cross-check against the statement module's gate constant.
    stmt_path = BACKEND_ROOT / "dev" / "kun" / "k6_i300_statement.py"
    spec = importlib.util.spec_from_file_location("k6_i300_statement_x", stmt_path)
    stmt = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("k6_i300_statement_x", stmt)
    spec.loader.exec_module(stmt)
    assert fri.build_report().gate_name == stmt.GATE_FRI_THEOREM


def test_summary_mentions_gate_and_open_counts(report):
    s = report.summary()
    assert "KUN-I300-FRI-THEOREM-GATE" in s
    assert "open" in s
    assert "UNFIXED" in s
