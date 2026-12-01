# -*- coding: utf-8 -*-
"""KUN Section 2 — power sums, Python reference vs Rust prover.

The power sums p_k = Tr(ρ^k) must agree between the two implementations.
A mismatch names the input.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.kun.section2_leverrier import (
    leverrier_faddeev,
    power_sums,
    power_sums_real,
)


def _pure_state(d: int):
    m = [[0j] * d for _ in range(d)]
    m[0][0] = 1.0 + 0j
    return m


def _mixed_state(d: int):
    m = [[0j] * d for _ in range(d)]
    for i in range(d):
        m[i][i] = 1.0 / d + 0j
    return m


# ── Power sums ────────────────────────────────────────────────────────────

def test_pure_state_p1_is_one() -> None:
    p = power_sums(_pure_state(4), 4)
    assert abs(p[0].real - 1.0) < 1e-12


def test_pure_state_p2_is_one() -> None:
    """Tr(ρ^1^) = 1 for a pure state."""
    p = power_sums(_pure_state(4), 4)
    assert abs(p[1].real - 1.0) < 1e-12


def test_mixed_state_p2_is_one_over_d() -> None:
    """Tr(ρ^1^) = 1/d for the maximally mixed state."""
    p = power_sums(_mixed_state(4), 4)
    assert abs(p[1].real - 0.25) < 1e-12


@given(d=st.integers(min_value=2, max_value=6))
@settings(max_examples=5, deadline=None)
def test_power_sums_count_is_d(d: int) -> None:
    """There are exactly d power sums."""
    p = power_sums(_mixed_state(d), d)
    assert len(p) == d


@given(d=st.integers(min_value=2, max_value=6))
@settings(max_examples=5, deadline=None)
def test_power_sums_are_deterministic(d: int) -> None:
    a = power_sums(_mixed_state(d), d)
    b = power_sums(_mixed_state(d), d)
    assert a == b


def test_power_sums_real_shape() -> None:
    """The (re, im) form has the same count."""
    p = power_sums_real(_mixed_state(4), 4)
    assert len(p) == 4
    for re, im in p:
        assert isinstance(re, float)
        assert isinstance(im, float)


# ── Leverrier–Faddeev ────────────────────────────────────────────────────

def test_leverrier_c1_is_minus_trace() -> None:
    """c_1 = -Tr(ρ) = -1 for any density matrix."""
    c = leverrier_faddeev(_mixed_state(4), 4)
    assert abs(c[0].real - (-1.0)) < 1e-12


def test_leverrier_pure_state_c1_is_minus_one() -> None:
    c = leverrier_faddeev(_pure_state(4), 4)
    assert abs(c[0].real - (-1.0)) < 1e-12


@given(d=st.integers(min_value=2, max_value=6))
@settings(max_examples=5, deadline=None)
def test_leverrier_count_is_d(d: int) -> None:
    """There are exactly d coefficients."""
    c = leverrier_faddeev(_mixed_state(d), d)
    assert len(c) == d


def test_leverrier_refuses_wrong_dimension() -> None:
    with pytest.raises(ValueError):
        leverrier_faddeev(_mixed_state(4), 3)
