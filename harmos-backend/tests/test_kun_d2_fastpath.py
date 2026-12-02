# -*- coding: utf-8 -*-
"""The d=2 fast path is a TEST UTILITY. It must agree with the general path.

The density matrix is N×N, not 2×2. The fast path exists only for explicit
2×2 unit tests. This file proves it agrees with the general path at d=2.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.kun.section2_leverrier import (
    leverrier_faddeev,
    leverrier_faddeev_d2,
    power_sums,
    power_sums_d2,
)


def _mixed_state_2():
    return [[0.5 + 0j, 0.0 + 0j], [0.0 + 0j, 0.5 + 0j]]


def _pure_state_2():
    return [[1.0 + 0j, 0.0 + 0j], [0.0 + 0j, 0.0 + 0j]]


def test_power_sums_d2_matches_general_mixed() -> None:
    rho = _mixed_state_2()
    fast = power_sums_d2(rho)
    general = power_sums(rho, 2)
    for i, (a, b) in enumerate(zip(fast, general), 1):
        assert abs(a - b) < 1e-12, f"p_{i}: fast={a} general={b}"


def test_power_sums_d2_matches_general_pure() -> None:
    rho = _pure_state_2()
    fast = power_sums_d2(rho)
    general = power_sums(rho, 2)
    for i, (a, b) in enumerate(zip(fast, general), 1):
        assert abs(a - b) < 1e-12, f"p_{i}: fast={a} general={b}"


def test_leverrier_d2_matches_general_mixed() -> None:
    rho = _mixed_state_2()
    fast = leverrier_faddeev_d2(rho)
    general = leverrier_faddeev(rho, 2)
    for i, (a, b) in enumerate(zip(fast, general), 1):
        assert abs(a - b) < 1e-12, f"c_{i}: fast={a} general={b}"


def test_leverrier_d2_matches_general_pure() -> None:
    rho = _pure_state_2()
    fast = leverrier_faddeev_d2(rho)
    general = leverrier_faddeev(rho, 2)
    for i, (a, b) in enumerate(zip(fast, general), 1):
        assert abs(a - b) < 1e-12, f"c_{i}: fast={a} general={b}"


@given(
    a=st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    b=st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    c=st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    d=st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=20, deadline=None)
def test_d2_matches_general_any_matrix(a: float, b: float, c: float, d: float) -> None:
    """Any 2×2 matrix: the fast path and the general path agree."""
    rho = [[complex(a, 0.0), complex(b, 0.0)],
           [complex(c, 0.0), complex(d, 0.0)]]
    fast_p = power_sums_d2(rho)
    general_p = power_sums(rho, 2)
    for i, (x, y) in enumerate(zip(fast_p, general_p), 1):
        assert abs(x - y) < 1e-10, f"p_{i}: fast={x} general={y}"

    fast_c = leverrier_faddeev_d2(rho)
    general_c = leverrier_faddeev(rho, 2)
    for i, (x, y) in enumerate(zip(fast_c, general_c), 1):
        assert abs(x - y) < 1e-10, f"c_{i}: fast={x} general={y}"


def test_d2_refuses_wrong_dimension() -> None:
    rho = [[1.0 + 0j, 0.0 + 0j, 0.0 + 0j],
           [0.0 + 0j, 1.0 + 0j, 0.0 + 0j],
           [0.0 + 0j, 0.0 + 0j, 1.0 + 0j]]
    with pytest.raises(ValueError):
        power_sums_d2(rho)
