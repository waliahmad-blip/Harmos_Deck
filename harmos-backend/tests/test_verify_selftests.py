"""Wires the 24 known-answer self-tests in api/v1/verify.py into pytest.

WHY (F39)
    verify.py carries 561 lines of self-test code in 24 SELF_TESTS entries, reachable only
    by running `python -m harmos.api.v1.verify` by hand. Measured 2026-11-08:
    nothing in tests/, test_*.py or scripts/ calls selftest_entrypoint,
    SELF_TESTS or run_known_answer_self_tests. So those 561 lines contributed
    zero to the quoted 1,655.

    That is evidence that looks like coverage and is not — the same class as
    E4's INCOMPLETE verdict and D70's miscounted severity.

    This module makes them count. It does not modify verify.py.

WHAT IT DOES NOT DO
    It does not move the harness to tests/. That is a T3 edit to a verification
    file and a separate decision. A harness that runs is worth more than a
    harness in the right directory.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from harmos.api.v1.verify import (
    SELF_TESTS,
    SelfTestResult,
    run_known_answer_self_tests,
)

EXPECTED_COUNT = 24

_IDS = [
    getattr(case, "__name__", f"selftest_{i}")
    for i, case in enumerate(SELF_TESTS)
]


def test_self_test_registry_shape() -> None:
    """The registry exists, has the expected size, and holds callables."""
    assert SELF_TESTS, "SELF_TESTS is empty; the harness proves nothing"
    assert len(SELF_TESTS) == EXPECTED_COUNT, (
        f"expected {EXPECTED_COUNT} self-tests, found {len(SELF_TESTS)}; "
        f"if this changed on purpose, update EXPECTED_COUNT here too"
    )
    for case in SELF_TESTS:
        assert callable(case), f"{case!r} is not callable"


@pytest.mark.parametrize("case", SELF_TESTS, ids=_IDS)
def test_known_answer(case: Callable[[], SelfTestResult]) -> None:
    """Each self-test must pass, and must say so about itself.

    The assertion message uses repr(result) rather than a named field, because
    the field name is SelfTestResult's business and this test should not be the
    thing that breaks if it is renamed.
    """
    result = case()
    assert isinstance(result, SelfTestResult), (
        f"{getattr(case, '__name__', '?')} returned {type(result).__name__}, "
        f"expected SelfTestResult"
    )
    assert result.passed, (
        f"{getattr(case, '__name__', '?')} failed: {result!r}"
    )


def test_report_aggregates_and_passes() -> None:
    """The aggregate report passes, and its result count matches the registry."""
    report = run_known_answer_self_tests()
    assert report.passed, f"aggregate report has failures: {report!r}"
    assert len(report.results) == len(SELF_TESTS), (
        f"report holds {len(report.results)} results for "
        f"{len(SELF_TESTS)} self-tests"
    )


def test_report_is_serialisable() -> None:
    """The report can be turned into a dict, so CI can publish it."""
    payload = run_known_answer_self_tests().as_dict()
    assert isinstance(payload, dict), f"as_dict returned {type(payload).__name__}"
    assert payload, "as_dict returned an empty dict"