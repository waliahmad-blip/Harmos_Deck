"""Tests for the isolated I300 algebraic-check experiment."""

from pathlib import Path
from runpy import run_path

import pytest

MODULE = run_path(
    str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_algebraic.py")
)
P = MODULE["P"]
N = MODULE["DEGREE"]
ZERO = (0,) * N


@pytest.mark.parametrize("index", range(11))
def test_linear_polynomial_uses_each_challenge_coefficient(index):
    challenge = tuple(1 if position == index else 0 for position in range(N))

    assert MODULE["evaluate_base_polynomial"]((0, 1), challenge) == challenge


def test_unequal_polynomials_can_match_at_roots():
    left = (0, 1)
    right = (0, 0, 1)

    zero = ZERO
    one = (1,) + (0,) * (N - 1)
    two = (2,) + (0,) * (N - 1)

    assert MODULE["difference_degree"](left, right) == 2
    assert MODULE["equal_at_challenge"](left, right, zero)
    assert MODULE["equal_at_challenge"](left, right, one)
    assert not MODULE["equal_at_challenge"](left, right, two)


def test_difference_degree_handles_cancellation():
    degree = MODULE["difference_degree"]

    assert degree((1, 2, 3), (1, 2)) == 2
    assert degree((1, 2, 0), (1, 2)) is None
    assert degree((0,), (0,)) is None


def test_challenge_sampler_consumes_all_coefficients():
    draws = iter(index.to_bytes(4, "little") for index in range(N))

    def source(size):
        assert size == 4
        return next(draws)

    assert MODULE["sample_challenge"](source) == tuple(range(N))


def test_invalid_inputs_are_rejected():
    evaluate = MODULE["evaluate_base_polynomial"]

    with pytest.raises(ValueError):
        evaluate((), ZERO)
    with pytest.raises(ValueError):
        evaluate((P,), ZERO)
    with pytest.raises(ValueError):
        evaluate((True,), ZERO)
    with pytest.raises(ValueError):
        evaluate((1,), (0,) * (N - 1))
