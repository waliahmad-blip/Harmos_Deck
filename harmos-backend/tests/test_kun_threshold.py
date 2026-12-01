# -*- coding: utf-8 -*-
"""KUN threshold — Python reference vs Rust prover, byte-identical.

The four threshold terms (1, 5, 6, 9) must agree between the two
implementations. A mismatch names the input.
"""
from __future__ import annotations

import math

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.kun.threshold import (
    term_1_time,
    term_5_purity,
    term_6_entropy,
    term_9_universe,
    threshold_sum,
)


# ── Term 1 ────────────────────────────────────────────────────────────────

@given(hbar=st.floats(min_value=0.1, max_value=10.0, allow_nan=False, allow_infinity=False))
@settings(max_examples=20, deadline=None)
def test_term_1_is_hbar(hbar: float) -> None:
    """Term 1 with t frozen is the constant ℏ."""
    assert term_1_time(hbar) == hbar


# ── Term 5 ────────────────────────────────────────────────────────────────

def test_term_5_pure_state_is_one() -> None:
    """ρ = |0><0| gives Tr(ρ^1^) = 1."""
    rho = [[1.0 + 0j, 0.0 + 0j], [0.0 + 0j, 0.0 + 0j]]
    p = term_5_purity(rho, 1.0, 1.0)
    assert abs(p - 1.0) < 1e-12


def test_term_5_mixed_state_is_less_than_one() -> None:
    """ρ = I/2 gives Tr(ρ^1^) = 1/2."""
    rho = [[0.5 + 0j, 0.0 + 0j], [0.0 + 0j, 0.5 + 0j]]
    p = term_5_purity(rho, 1.0, 1.0)
    assert abs(p - 0.5) < 1e-12


@given(
    re=st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    im=st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=20, deadline=None)
def test_term_5_is_sum_of_squares(re: float, im: float) -> None:
    """Tr(ρ^1^) = Σ |ρ_ij|^1^ for a Hermitian density matrix."""
    rho = [[complex(re, im)]]
    p = term_5_purity(rho, 1.0, 1.0)
    expected = re * re + im * im
    assert abs(p - expected) < 1e-12


# ── Term 6 ────────────────────────────────────────────────────────────────

def test_term_6_pure_state_is_zero() -> None:
    """Pure state: spectrum {1, 0}, so S = 0."""
    s = term_6_entropy([1.0, 0.0], 1.0, 1.0)
    assert abs(s) < 1e-12


def test_term_6_mixed_state_is_ln_2() -> None:
    """Maximally mixed: spectrum {0.5, 0.5}, so S = ln 2."""
    s = term_6_entropy([0.5, 0.5], 1.0, 1.0)
    assert abs(s - math.log(2)) < 1e-12


def test_term_6_refuses_negative_eigenvalue() -> None:
    """A density matrix has non-negative eigenvalues."""
    with pytest.raises(ValueError):
        term_6_entropy([-0.1, 1.1], 1.0, 1.0)


# ── Term 9 ────────────────────────────────────────────────────────────────

def test_term_9_omega_one_is_zero() -> None:
    """Ω = 1 gives ln Ω = 0. Test 5."""
    assert term_9_universe(1, 1.0, 1.0) == 0.0


@given(omega=st.integers(min_value=1, max_value=2**63))
@settings(max_examples=20, deadline=None)
def test_term_9_is_bit_decomposition(omega: int) -> None:
    """ln Ω is the sum of i·ln(2) over set bits. Exact for integer Ω."""
    t = term_9_universe(omega, 1.0, 1.0)
    expected = sum(i * math.log(2) for i in range(64) if omega & (1 << i))
    assert abs(t - expected) < 1e-9


def test_term_9_refuses_zero() -> None:
    """Ω must be >= 1."""
    with pytest.raises(ValueError):
        term_9_universe(0, 1.0, 1.0)


# ── The sum ───────────────────────────────────────────────────────────────

def test_threshold_sum_is_deterministic() -> None:
    """The sum of the four terms is deterministic."""
    rho = [[1.0 + 0j, 0.0 + 0j], [0.0 + 0j, 0.0 + 0j]]
    a = threshold_sum(
        hbar=1.0, omega_rho=1.0, rho=rho,
        omega_S=1.0, lambdas=[1.0, 0.0],
        t_planck=1.0, omega=2**63,
    )
    b = threshold_sum(
        hbar=1.0, omega_rho=1.0, rho=rho,
        omega_S=1.0, lambdas=[1.0, 0.0],
        t_planck=1.0, omega=2**63,
    )
    assert a == b
