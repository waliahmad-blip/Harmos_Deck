"""Tests for the degree-11 research prototype."""

from pathlib import Path
from runpy import run_path

import pytest

MODULE = run_path(
    str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_field.py")
)
P = MODULE["P"]
N = MODULE["DEGREE"]
ZERO = (0,) * N
ONE = (1,) + (0,) * (N - 1)
X = (0, 1) + (0,) * (N - 2)


def test_irreducibility_checker_on_small_known_examples():
    check = MODULE["is_irreducible"]

    assert check([2, 0, 1], 5)
    assert not check([1, 0, 1], 5)
    assert not check([0, 0, 1], 5)


def test_selected_modulus_is_monic_degree_11_and_passes_check():
    chosen = MODULE["modulus"]()

    assert len(chosen) == N + 1
    assert chosen[-1] == 1
    assert MODULE["is_irreducible"](chosen, P)


def test_field_arithmetic_and_inverse():
    add = MODULE["add"]
    multiply = MODULE["multiply"]
    inverse = MODULE["inverse"]

    a = tuple(range(N))
    b = tuple((3 * index + 1) % P for index in range(N))
    c = tuple((5 * index + 2) % P for index in range(N))

    assert add(a, ZERO) == a
    assert multiply(a, ONE) == a
    assert multiply(a, ZERO) == ZERO
    assert multiply(a, b) == multiply(b, a)
    assert multiply(a, add(b, c)) == add(multiply(a, b), multiply(a, c))
    assert multiply(X, inverse(X)) == ONE

    with pytest.raises(ZeroDivisionError):
        inverse(ZERO)


def test_modulus_relation():
    chosen = MODULE["modulus"]()
    constant = chosen[0]
    expected = ((-constant) % P, P - 1) + (0,) * (N - 2)

    assert MODULE["power"](X, N) == expected


def test_canonical_encoding_round_trip_and_rejection():
    value = tuple(range(N))
    encoded = MODULE["encode"](value)

    assert len(encoded) == 44
    assert MODULE["decode"](encoded) == value

    with pytest.raises(ValueError):
        MODULE["decode"](encoded[:-1])

    noncanonical = P.to_bytes(4, "little") + bytes(40)
    with pytest.raises(ValueError):
        MODULE["decode"](noncanonical)

    with pytest.raises(ValueError):
        MODULE["encode"]((P,) + (0,) * (N - 1))


def test_rejection_sampler_uses_all_coefficients():
    draws = iter(
        [P.to_bytes(4, "little")]
        + [index.to_bytes(4, "little") for index in range(N)]
    )

    def source(size):
        assert size == 4
        return next(draws)

    assert MODULE["sample"](source) == tuple(range(N))


def test_rejection_sampler_has_a_bounded_failure():
    rejected = P.to_bytes(4, "little")

    with pytest.raises(RuntimeError):
        MODULE["sample"](lambda size: rejected, max_draws_per_coefficient=2)
