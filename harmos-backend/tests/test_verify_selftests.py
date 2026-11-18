"""Wires the known-answer self-tests in api/v1/verify.py into pytest.

WHY THIS FILE EXISTS
    verify.py carries its self-tests behind ``run_known_answer_self_tests``,
    reachable by running ``python -m harmos.api.v1.verify`` by hand. A harness
    nobody runs contributes nothing to the suite count. This module makes every
    self-test count, and it asserts the count so a silently dropped test is a
    failure rather than a smaller number.

WHAT IT DOES NOT DO
    It does not prove FIPS 204 conformance. The self-tests prove that signing
    and verification agree with each other and that every gate refuses what it
    must refuse. Only an ACVP known-answer test proves agreement with the
    standard. That is CI debt, tracked separately.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from harmos.api.v1.verify import (
    SelfTestReport,
    SelfTestResult,
    run_known_answer_self_tests,
)

#: The number of self-tests verify.py must carry. If this changes on purpose,
#: update it here in the same commit — a shrinking count is a lost detector.
EXPECTED_COUNT = 31

#: Self-tests that exercise real cryptography rather than plumbing. If any of
#: these disappears, the suite still passes but the PQ claim is unbacked, so
#: their presence is asserted by name.
REQUIRED_PQ_TESTS = frozenset(
    {
        "mldsa_87_round_trip",
        "mldsa_87_tampered_signature",
        "mldsa_87_wrong_context",
        "mldsa_87_wrong_key",
        "key_id_mismatch",
        "merkle_inclusion_positive",
        "merkle_leaf_tamper",
        "merkle_sibling_swap",
        "domain_separation",
        "digest_algorithm_required",
        "dev_key_refused",
        "full_verdict_anchored",
        "full_verdict_unanchored",
    }
)


@pytest.fixture(scope="module")
def report() -> SelfTestReport:
    """Run the self-tests once for the whole module."""
    return run_known_answer_self_tests()


def test_report_is_a_self_test_report(report: SelfTestReport) -> None:
    """The aggregate call returns the documented type."""
    assert isinstance(report, SelfTestReport), (
        f"run_known_answer_self_tests returned {type(report).__name__}"
    )


def test_report_carries_the_expected_count(report: SelfTestReport) -> None:
    """The registry has not silently shrunk."""
    assert len(report.results) == EXPECTED_COUNT, (
        f"expected {EXPECTED_COUNT} self-tests, found {len(report.results)}; "
        f"if this changed on purpose, update EXPECTED_COUNT here too"
    )


def test_every_result_is_a_self_test_result(report: SelfTestReport) -> None:
    """Every entry is the documented type, not a bare bool or a string."""
    for result in report.results:
        assert isinstance(result, SelfTestResult), (
            f"{result!r} is {type(result).__name__}, expected SelfTestResult"
        )


def test_every_result_has_a_name_and_a_detail(report: SelfTestReport) -> None:
    """A result that cannot be named cannot be reported on."""
    for result in report.results:
        assert result.name, f"a self-test has an empty name: {result!r}"
        assert result.detail, f"{result.name} has an empty detail"


def test_every_result_passes(report: SelfTestReport) -> None:
    """No self-test may fail. A failure here is a defect in the verifier."""
    failures = report.failures
    assert not failures, "self-tests failed: " + "; ".join(
        f"{result.name}: {result.detail}" for result in failures
    )


def test_report_aggregate_is_true(report: SelfTestReport) -> None:
    """The aggregate flag agrees with the individual results."""
    assert report.passed is True, "aggregate report says it did not pass"


def test_required_pq_tests_are_present(report: SelfTestReport) -> None:
    """The real-cryptography self-tests have not been quietly removed.

    A suite of plumbing tests passes just as green as a suite that also proves
    ML-DSA-87 signatures verify and tampered ones do not. This assertion is what
    keeps the second kind from disappearing without a failure.
    """
    present = {result.name for result in report.results}
    missing = sorted(REQUIRED_PQ_TESTS - present)
    assert not missing, f"PQ self-tests missing from the registry: {missing}"


@pytest.mark.parametrize("name", sorted(REQUIRED_PQ_TESTS))
def test_required_pq_test_passes(report: SelfTestReport, name: str) -> None:
    """Each named PQ self-test exists and passed."""
    by_name = {result.name: result for result in report.results}
    assert name in by_name, f"{name} is not in the registry"
    result = by_name[name]
    assert result.passed, f"{name} failed: {result.detail}"


def test_report_is_serialisable(report: SelfTestReport) -> None:
    """The report can be turned into a dict, so CI can publish it."""
    payload = report.as_dict()
    assert isinstance(payload, dict), f"as_dict returned {type(payload).__name__}"
    assert payload, "as_dict returned an empty dict"
    assert payload["total"] == EXPECTED_COUNT, (
        f"as_dict total is {payload['total']}, expected {EXPECTED_COUNT}"
    )
    assert payload["passed"] is True, "as_dict says the report did not pass"
    assert payload["failed"] == 0, f"as_dict reports {payload['failed']} failures"
    assert len(payload["results"]) == EXPECTED_COUNT, (
        "as_dict results length does not match the registry"
    )


def test_serialised_results_carry_name_passed_detail(report: SelfTestReport) -> None:
    """Every serialised entry has the three fields CI publishes."""
    for entry in report.as_dict()["results"]:
        assert set(entry) == {"name", "passed", "detail"}, (
            f"serialised entry has unexpected keys: {sorted(entry)}"
        )
        assert isinstance(entry["passed"], bool), (
            f"{entry['name']} passed is {type(entry['passed']).__name__}"
        )


def test_self_tests_are_callable_and_repeatable() -> None:
    """Running the suite twice produces the same verdict.

    A self-test that depends on ambient state would pass once and fail later.
    This catches that class before CI does.
    """
    first = run_known_answer_self_tests()
    second = run_known_answer_self_tests()
    assert first.passed == second.passed, "the suite is not repeatable"
    assert [r.name for r in first.results] == [r.name for r in second.results], (
        "the suite's result order is not stable"
    )
