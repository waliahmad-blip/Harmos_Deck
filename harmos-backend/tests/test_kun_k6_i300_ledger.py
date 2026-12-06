"""Tests for exact arithmetic in the provisional I300 ledger."""

from fractions import Fraction
from pathlib import Path
from runpy import run_path

import pytest

MODULE = run_path(
    str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_ledger.py")
)
assess = MODULE["assess_interactive_budget"]


def row(name, numerator, denominator, reference="example reference"):
    return {
        "name": name,
        "numerator": numerator,
        "denominator": denominator,
        "reference": reference,
    }


def test_eight_equal_allocations_hit_the_target_exactly():
    events = [row(str(index), 1, 1 << 303) for index in range(8)]
    result = assess(300, events, coverage_reference="example coverage")

    assert result["complete_union_bound"] == {
        "numerator": 1,
        "denominator": 1 << 300,
    }
    assert result["numerical_target_met"] is True
    assert result["metadata_ready_for_review"] is True
    assert result["cryptographic_proof_established"] is False


def test_ninth_equal_event_exceeds_the_target():
    events = [row(str(index), 1, 1 << 303) for index in range(9)]
    result = assess(300, events, coverage_reference="example coverage")

    assert result["numerical_target_met"] is False
    assert result["cryptographic_proof_established"] is False


def test_open_event_prevents_a_complete_bound():
    events = [
        row("known", 1, 1 << 303),
        row("open", None, None, reference=None),
    ]
    result = assess(300, events)

    assert result["missing_bounds"] == ["open"]
    assert result["missing_references"] == ["open"]
    assert result["complete_union_bound"] is None
    assert result["numerical_target_met"] is None
    assert result["metadata_ready_for_review"] is False


def test_missing_references_do_not_become_proof():
    result = assess(10, [row("event", 1, 1 << 11, reference=None)])

    assert result["numerical_target_met"] is True
    assert result["missing_references"] == ["event"]
    assert result["coverage_reference_supplied"] is False
    assert result["metadata_ready_for_review"] is False
    assert result["cryptographic_proof_established"] is False


def test_illustrative_degree_11_arithmetic():
    result = MODULE["illustrative_ledger"]()
    bound = result["complete_union_bound"]
    actual = Fraction(bound["numerator"], bound["denominator"])

    assert actual <= Fraction(1, 1 << 300)
    assert result["numerical_target_met"] is True
    assert result["cryptographic_proof_established"] is False


def test_actual_protocol_ledger_is_explicitly_open():
    result = MODULE["provisional_protocol_ledger"]()

    assert len(result["missing_bounds"]) == 3
    assert result["complete_union_bound"] is None
    assert result["numerical_target_met"] is None
    assert result["cryptographic_proof_established"] is False


def test_duplicate_and_invalid_events_are_rejected():
    with pytest.raises(ValueError):
        assess(10, [row("same", 1, 2), row("same", 1, 2)])
    with pytest.raises(ValueError):
        assess(10, [row("bad", 2, 1)])
    with pytest.raises(ValueError):
        assess(10, [row("bad", 1, 0)])
    with pytest.raises(ValueError):
        assess(10, [row("bad", None, 2)])
    with pytest.raises(ValueError):
        assess(-1, [row("bad", 1, 2)])
    with pytest.raises(ValueError):
        assess(10, [])
