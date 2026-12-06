"""Tests for the experimental exact-integer planning screens."""

from math import gcd
from pathlib import Path
from runpy import run_path

import pytest

from harmos.lib.kun.poseidon2_hb import P, SBOX_EXP
from harmos.lib.kun.section1_operator import KOALABEAR_P

MODULE = run_path(
    str(Path(__file__).resolve().parents[1] / "dev/kun/k6_i300_planning.py")
)


@pytest.mark.parametrize(
    ("target", "expected"),
    [(150, 6), (200, 8), (300, 11), (384, 14), (512, 18)],
)
def test_advisor_example_is_exact_and_minimal(target, expected):
    degree = MODULE["minimum_extension_degree"](
        KOALABEAR_P, 1 << 16, target, 8
    )
    threshold = (1 << 16) << (target + 3)

    assert degree == expected
    assert KOALABEAR_P**degree >= threshold
    assert KOALABEAR_P**(degree - 1) < threshold


def test_illustrative_query_bound_is_exact_and_minimal():
    queries = MODULE["minimum_query_count"](1, 16, 300, 8)

    assert queries == 76
    assert (1 << 303) <= 16**queries
    assert (1 << 303) > 16**(queries - 1)


def test_tuple_support_screen():
    fn = MODULE["minimum_field_elements"]

    assert fn(KOALABEAR_P, 900) == 30
    assert KOALABEAR_P**29 < 2**900 <= KOALABEAR_P**30
    assert fn(KOALABEAR_P, 1024) == 34


def test_current_sbox_exponent_arithmetic():
    assert P == KOALABEAR_P
    assert SBOX_EXP == 7
    assert gcd(SBOX_EXP, P - 1) == 1
    assert gcd(SBOX_EXP, P**4 - 1) == 1


def test_invalid_inputs_are_rejected():
    with pytest.raises(ValueError):
        MODULE["minimum_extension_degree"](1, 1, 300, 8)
    with pytest.raises(ValueError):
        MODULE["minimum_extension_degree"](KOALABEAR_P, 0, 300, 8)
    with pytest.raises(ValueError):
        MODULE["minimum_query_count"](1, 1, 300, 8)
    with pytest.raises(ValueError):
        MODULE["allocation_bits"](300, 0)
