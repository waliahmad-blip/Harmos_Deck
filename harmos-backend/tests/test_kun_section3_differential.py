# -*- coding: utf-8 -*-
"""KUN Section 3 — Newton's identities vs Leverrier–Faddeev.

The two paths must give the same characteristic polynomial. Newton is O(d²),
Faddeev is O(d⁴). The differential test proves they agree.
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
)
from harmos.lib.kun.section3_newton import (
    char_poly_from_newton,
    newton_identities,
    spectrum_from_char_poly,
)


def _mixed_state(d: int):
    return [[1.0 / d + 0j if i == j else 0.0 + 0j for j in range(d)]
            for i in range(d)]


def _pure_state(d: int):
    m = [[0j] * d for _ in range(d)]
    m[0][0] = 1.0 + 0j
    return m


# ── Newton vs Faddeev ────────────────────────────────────────────────────

@given(d=st.integers(min_value=2, max_value=6))
@settings(max_examples=5, deadline=None)
def test_newton_matches_faddeev(d: int) -> None:
    """Both paths give the same characteristic polynomial."""
    rho = _mixed_state(d)
    p = power_sums(rho, d)
    c_newton = char_poly_from_newton(p, d)
    c_faddeev = leverrier_faddeev(rho, d)
    for i, (a, b) in enumerate(zip(c_newton, c_faddeev), 1):
        assert abs(a - b) < 1e-10, f"d={d} c_{i}: {a} vs {b}"


def test_newton_matches_faddeev_pure_state() -> None:
    """A pure state gives the same polynomial both ways."""
    d = 4
    rho = _pure_state(d)
    p = power_sums(rho, d)
    c_newton = char_poly_from_newton(p, d)
    c_faddeev = leverrier_faddeev(rho, d)
    for i, (a, b) in enumerate(zip(c_newton, c_faddeev), 1):
        assert abs(a - b) < 1e-12, f"c_{i}: {a} vs {b}"


# ── The elementary symmetric polynomials ─────────────────────────────────

def test_e1_is_p1() -> None:
    """e_1 = p_1 by definition."""
    d = 4
    p = power_sums(_mixed_state(d), d)
    e = newton_identities(p, d)
    assert abs(e[0] - p[0]) < 1e-12


def test_e2_formula() -> None:
    """e_2 = (p_1² - p_2) / 2."""
    d = 4
    p = power_sums(_mixed_state(d), d)
    e = newton_identities(p, d)
    expected = (p[0] * p[0] - p[1]) / 2
    assert abs(e[1] - expected) < 1e-12


def test_e_count_is_d() -> None:
    d = 4
    p = power_sums(_mixed_state(d), d)
    e = newton_identities(p, d)
    assert len(e) == d


# ── The characteristic polynomial ────────────────────────────────────────

def test_char_poly_of_mixed_state_is_exact() -> None:
    """The characteristic polynomial of I/4 is (λ - 0.25)^4.

    Coefficients: -1, 0.375, -0.0625, 0.00390625. All real.
    """
    d = 4
    p = power_sums(_mixed_state(d), d)
    c = char_poly_from_newton(p, d)
    expected = [-1.0, 0.375, -0.0625, 0.00390625]
    for i, (got, want) in enumerate(zip(c, expected), 1):
        assert abs(got.real - want) < 1e-12, f"c_{i}.real = {got.real}, expected {want}"
        assert abs(got.imag) < 1e-12, f"c_{i}.imag = {got.imag}, expected 0"


def test_coefficients_are_real_for_hermitian() -> None:
    """A Hermitian ρ gives real coefficients."""
    d = 4
    p = power_sums(_mixed_state(d), d)
    c = char_poly_from_newton(p, d)
    for i, z in enumerate(c, 1):
        assert abs(z.imag) < 1e-12, f"c_{i} has imaginary part {z.imag}"


# ── The spectrum ────────────────────────────────────────────────────────

def test_spectrum_of_mixed_state_is_four_quarters() -> None:
    """The spectrum of I/4 is {0.25, 0.25, 0.25, 0.25}.

    A quadruple root is ill-conditioned: numpy.roots uses the companion
    matrix, which loses ~4 digits on repeated roots. The error is ~3.5e-5,
    expected, not a bug. The tolerance is 1e-4 for that reason.

    The circuit does NOT compute roots. It supplies lambda as a witness and
    constrains it by the characteristic polynomial. The residual check below
    is what the circuit actually does.
    """
    d = 4
    p = power_sums(_mixed_state(d), d)
    c = char_poly_from_newton(p, d)
    roots = spectrum_from_char_poly(c, d)
    for r in roots:
        assert abs(r.real - 0.25) < 1e-4, f"root {r} is not 0.25 (tol 1e-4)"
        assert abs(r.imag) < 1e-4, f"root {r} has imaginary part"


def test_spectrum_roots_satisfy_the_polynomial() -> None:
    """Every root, plugged back into the polynomial, gives ~0.

    This is the check the circuit performs: it does not compute the root, it
    verifies that the supplied lambda satisfies the characteristic equation.
    """
    d = 4
    p = power_sums(_mixed_state(d), d)
    c = char_poly_from_newton(p, d)
    roots = spectrum_from_char_poly(c, d)

    for r in roots:
        # Evaluate lambda^d + c_1 lambda^{d-1} + ... + c_d at lambda = r.
        acc = complex(1.0, 0.0)
        for ck in c:
            acc = acc * r + ck
        assert abs(acc) < 1e-6, (
            f"root {r} does not satisfy the polynomial: residual {acc}")


def test_spectrum_of_pure_state_is_one_and_zeros() -> None:
    """The spectrum of |0><0| is {1, 0, 0, 0}."""
    d = 4
    p = power_sums(_pure_state(d), d)
    c = char_poly_from_newton(p, d)
    roots = spectrum_from_char_poly(c, d)
    reals = sorted([r.real for r in roots], reverse=True)
    assert abs(reals[0] - 1.0) < 1e-6, f"largest root {reals[0]} is not 1"
    for r in reals[1:]:
        assert abs(r) < 1e-6, f"small root {r} is not 0"


# ── Refusals ────────────────────────────────────────────────────────────

def test_newton_refuses_wrong_count() -> None:
    with pytest.raises(ValueError):
        newton_identities([1.0 + 0j, 0.5 + 0j], 4)

# ── The real differential: Python vs Rust ────────────────────────────────

@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_newton_coefficients_match_rust() -> None:
    """Python and Rust give the same characteristic polynomial."""
    import json
    d = 4
    p = power_sums(_mixed_state(d), d)
    py = char_poly_from_newton(p, d)
    p_json = json.dumps([(z.real, z.imag) for z in p])
    rs_json = harmos_kun_rs.newton_coefficients_json(p_json, d)
    rs = json.loads(rs_json)
    for i, (a, b) in enumerate(zip(py, rs), 1):
        assert abs(a.real - b[0]) < 1e-12, f"c_{i}.re: {a.real} vs {b[0]}"
        assert abs(a.imag - b[1]) < 1e-12, f"c_{i}.im: {a.imag} vs {b[1]}"
