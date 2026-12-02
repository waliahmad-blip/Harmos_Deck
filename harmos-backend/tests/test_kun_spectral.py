# -*- coding: utf-8 -*-
"""KUN spectral verification — the advisor's tests.

Option D: the prover computes the spectral decomposition off-circuit; the
circuit verifies it. These tests prove the verification is correct and that
no hidden d=2 or d=4 path survives.
"""
from __future__ import annotations

import math

import pytest

from harmos.lib.kun.section2_leverrier import (
    entropy_from_spectrum,
    leverrier_faddeev,
    power_sums,
    purity_direct,
    verify_spectral_decomposition,
)


def _identity(n: int):
    return [[complex(1.0 if i == j else 0.0, 0.0) for j in range(n)]
            for i in range(n)]


def _mixed_state(n: int):
    return [[complex(1.0 / n if i == j else 0.0, 0.0) for j in range(n)]
            for i in range(n)]


def _pure_state(n: int):
    m = [[complex(0.0, 0.0) for _ in range(n)] for _ in range(n)]
    m[0][0] = complex(1.0, 0.0)
    return m


# ═══════════════════════════════════════════════════════════════════════════
# The advisor's tests
# ═══════════════════════════════════════════════════════════════════════════

def test_non_unitary_u_is_rejected() -> None:
    """A non-unitary U is rejected even with plausible eigenvalues."""
    n = 4
    rho = _mixed_state(n)
    # U = 2·I is not unitary (U†U = 4·I, not I).
    U = [[complex(2.0 if i == j else 0.0, 0.0) for j in range(n)]
         for i in range(n)]
    lambdas = [0.25, 0.25, 0.25, 0.25]
    ok, failures = verify_spectral_decomposition(rho, U, lambdas)
    assert not ok
    assert any("U^dag U" in f for f in failures), failures


def test_wrong_eigenpair_is_rejected() -> None:
    """A wrong eigenpair satisfying neither ρU=UΛ nor the entropy is rejected."""
    n = 4
    rho = _mixed_state(n)
    # U = I is unitary, but λ = (0.5, 0.5, 0, 0) does not satisfy ρU = UΛ
    # because ρ = 0.25·I, so ρU = 0.25·I ≠ UΛ = diag(0.5, 0.5, 0, 0).
    U = _identity(n)
    lambdas = [0.5, 0.5, 0.0, 0.0]
    ok, failures = verify_spectral_decomposition(rho, U, lambdas)
    assert not ok
    assert any("rho U" in f for f in failures), failures


def test_two_valid_bases_for_degenerate_state_both_accepted() -> None:
    """A degenerate state has many valid eigenvector bases. All are accepted.

    ρ = 0.25·I commutes with every unitary U, so ρU = UΛ holds for any
    unitary U when Λ = 0.25·I. The spectrum is what matters, not the basis.
    """
    n = 4
    rho = _mixed_state(n)
    lambdas = [0.25, 0.25, 0.25, 0.25]

    # Basis 1: the identity.
    U1 = _identity(n)
    ok1, f1 = verify_spectral_decomposition(rho, U1, lambdas)
    assert ok1, f1

    # Basis 2: a Hadamard-like unitary (normalized).
    s = 1.0 / math.sqrt(2)
    U2 = [[complex(0.0, 0.0) for _ in range(n)] for _ in range(n)]
    U2[0][0] = complex(s, 0.0)
    U2[0][1] = complex(s, 0.0)
    U2[1][0] = complex(s, 0.0)
    U2[1][1] = complex(-s, 0.0)
    U2[2][2] = complex(1.0, 0.0)
    U2[3][3] = complex(1.0, 0.0)
    ok2, f2 = verify_spectral_decomposition(rho, U2, lambdas)
    assert ok2, f2


def test_pure_state_purity_and_entropy() -> None:
    """A pure state gives Tr(ρ^1^) = 1 and S(ρ) = 0."""
    n = 4
    rho = _pure_state(n)
    assert abs(purity_direct(rho) - 1.0) < 1e-12
    lambdas = [1.0, 0.0, 0.0, 0.0]
    assert abs(entropy_from_spectrum(lambdas)) < 1e-12


def test_zero_eigenvalue_convention() -> None:
    """0 ln 0 = 0, explicitly. No NaN, no unconstrained logarithm."""
    lambdas = [0.5, 0.5, 0.0, 0.0]
    s = entropy_from_spectrum(lambdas)
    assert abs(s - math.log(2)) < 1e-12, f"S = {s}, expected ln 2"


def test_negative_eigenvalue_rejected() -> None:
    """A negative eigenvalue is rejected."""
    n = 4
    rho = _mixed_state(n)
    U = _identity(n)
    lambdas = [0.5, 0.5, 0.5, -0.5]
    ok, failures = verify_spectral_decomposition(rho, U, lambdas)
    assert not ok
    assert any("negative" in f for f in failures), failures


def test_trace_not_one_rejected() -> None:
    """Σλᵢ ≠ 1 is rejected."""
    n = 4
    rho = _mixed_state(n)
    U = _identity(n)
    lambdas = [0.5, 0.5, 0.5, 0.5]  # sum = 2
    ok, failures = verify_spectral_decomposition(rho, U, lambdas)
    assert not ok
    assert any("sum lambda_i" in f for f in failures), failures


def test_direct_purity_agrees_with_sum_of_squares() -> None:
    """Direct purity and Σλᵢ^1^ agree on valid mixed-state test vectors."""
    n = 4
    rho = _mixed_state(n)
    # Direct purity: Tr(ρ^1^) = 1/N for the maximally mixed state.
    direct = purity_direct(rho)
    assert abs(direct - 0.25) < 1e-12

    # Spectral: Σλᵢ^1^ = 4 · 0.25^1^ = 0.25.
    lambdas = [0.25, 0.25, 0.25, 0.25]
    spectral = sum(lam ** 2 for lam in lambdas)
    assert abs(direct - spectral) < 1e-12


def test_dimension_mismatch_rejected() -> None:
    """No hidden d=4 or d=2 path survives. d must equal len(rho)."""
    # A 7×7 matrix with d=4 must raise.
    rho_7 = _mixed_state(7)
    with pytest.raises(ValueError):
        power_sums(rho_7, 4)
    with pytest.raises(ValueError):
        leverrier_faddeev(rho_7, 4)

    # A 4×4 matrix with d=7 must raise.
    rho_4 = _mixed_state(4)
    with pytest.raises(ValueError):
        power_sums(rho_4, 7)
    with pytest.raises(ValueError):
        leverrier_faddeev(rho_4, 7)


def test_spectral_verify_at_n7() -> None:
    """The spectral verification works at N=7, the v1 cap."""
    n = 7
    rho = _mixed_state(n)
    U = _identity(n)
    lambdas = [1.0 / n] * n
    ok, failures = verify_spectral_decomposition(rho, U, lambdas)
    assert ok, failures


def test_spectral_verify_pure_state_at_n7() -> None:
    """A pure state at N=7 verifies with λ = (1, 0, ..., 0)."""
    n = 7
    rho = _pure_state(n)
    U = _identity(n)
    lambdas = [1.0] + [0.0] * (n - 1)
    ok, failures = verify_spectral_decomposition(rho, U, lambdas)
    assert ok, failures
    assert abs(purity_direct(rho) - 1.0) < 1e-12
    assert abs(entropy_from_spectrum(lambdas)) < 1e-12
