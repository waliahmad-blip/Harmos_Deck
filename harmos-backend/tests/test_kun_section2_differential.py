# -*- coding: utf-8 -*-
"""KUN Section 2 — power sums, Python reference vs Rust prover.

The power sums p_k = Tr(ρ^k) must agree between the two implementations.
A mismatch names the input.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

try:
    import harmos_kun_rs
    _RUST = True
except ImportError:
    _RUST = False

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

def test_identity_is_real_not_imaginary() -> None:
    """The identity matrix is 1 + 0i, not 1j.

    A previous version used 1j (the imaginary unit) on the diagonal, making
    the identity i·I. Every Leverrier–Faddeev coefficient came out imaginary
    and the real part was 0. This test pins the real part of c_1 to -1, which
    is only true when the identity is real.
    """
    c = leverrier_faddeev(_mixed_state(4), 4)
    assert abs(c[0].real - (-1.0)) < 1e-12, (
        f"c_1.real = {c[0].real}, expected -1.0 — the identity may be imaginary")
    assert abs(c[0].imag) < 1e-12, (
        f"c_1.imag = {c[0].imag}, expected 0 — the identity may be imaginary")


def test_char_poly_of_mixed_state_is_exact() -> None:
    """The characteristic polynomial of I/4 is (λ - 0.25)^4.

    Coefficients: -1, 0.375, -0.0625, 0.00390625. All real.
    """
    c = leverrier_faddeev(_mixed_state(4), 4)
    expected = [-1.0, 0.375, -0.0625, 0.00390625]
    for i, (got, want) in enumerate(zip(c, expected), 1):
        assert abs(got.real - want) < 1e-12, (
            f"c_{i}.real = {got.real}, expected {want}")
        assert abs(got.imag) < 1e-12, (
            f"c_{i}.imag = {got.imag}, expected 0")

# ── The real differential: Python vs Rust ────────────────────────────────

@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_power_sums_match_rust() -> None:
    """Python and Rust give the same power sums."""
    import json
    d = 4
    rho = _mixed_state(d)
    py = power_sums(rho, d)
    rho_json = json.dumps([[(z.real, z.imag) for z in row] for row in rho])
    rs_json = harmos_kun_rs.power_sums_json(rho_json, d)
    rs = json.loads(rs_json)
    for i, (a, b) in enumerate(zip(py, rs), 1):
        assert abs(a.real - b[0]) < 1e-12, f"p_{i}.re: {a.real} vs {b[0]}"
        assert abs(a.imag - b[1]) < 1e-12, f"p_{i}.im: {a.imag} vs {b[1]}"
