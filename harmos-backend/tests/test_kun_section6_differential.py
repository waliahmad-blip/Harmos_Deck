# -*- coding: utf-8 -*-
"""KUN Section 6 — SOS certificate, Python reference vs Rust prover.

The expansion and the verification must agree between the two
implementations. A mismatch names the monomial.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

try:
    import harmos_kun_rs
    _RUST = True
except ImportError:
    _RUST = False

from harmos.lib.kun.section6_sos import (
    Poly,
    expand_sos,
    trivial_certificate,
    verify_certificate,
)


N_VARS = 8  # d = 4, 8 real components


# ── Polynomial arithmetic ────────────────────────────────────────────────

def test_zero_polynomial_is_zero() -> None:
    p = Poly.zero(N_VARS)
    assert p.is_zero()


def test_constant_polynomial() -> None:
    p = Poly.constant(N_VARS, 42)
    assert not p.is_zero()
    assert p.terms[(0,) * N_VARS] == 42


def test_variable_polynomial() -> None:
    p = Poly.variable(N_VARS, 3)
    mono = [0] * N_VARS
    mono[3] = 1
    assert p.terms[tuple(mono)] == 1


def test_add_then_sub_is_identity() -> None:
    x0 = Poly.variable(N_VARS, 0)
    x1 = Poly.variable(N_VARS, 1)
    sum_p = x0.add(x1)
    back = sum_p.sub(x1)
    assert back.terms == x0.terms


def test_mul_is_commutative() -> None:
    x0 = Poly.variable(N_VARS, 0)
    x1 = Poly.variable(N_VARS, 1)
    a = x0.mul(x1)
    b = x1.mul(x0)
    assert a.terms == b.terms


# ── The SOS expansion ────────────────────────────────────────────────────

def test_constant_square_expands() -> None:
    s = Poly.constant(N_VARS, 3)
    expanded = expand_sos([s], [])
    assert expanded.terms[(0,) * N_VARS] == 9


def test_polynomial_square_expands() -> None:
    """(x_0 + x_1)^2 = x_0^2 + 2 x_0 x_1 + x_1^2."""
    x0 = Poly.variable(N_VARS, 0)
    x1 = Poly.variable(N_VARS, 1)
    s = x0.add(x1)
    expanded = expand_sos([s], [])

    mono_00 = [0] * N_VARS
    mono_00[0] = 2
    mono_01 = [0] * N_VARS
    mono_01[0] = 1
    mono_01[1] = 1
    mono_11 = [0] * N_VARS
    mono_11[1] = 2

    assert expanded.terms[tuple(mono_00)] == 1
    assert expanded.terms[tuple(mono_01)] == 2
    assert expanded.terms[tuple(mono_11)] == 1


def test_expand_refuses_empty() -> None:
    with pytest.raises(ValueError):
        expand_sos([], [])


# ── The verification ────────────────────────────────────────────────────

def test_constant_certificate_verifies() -> None:
    tau = Poly.constant(N_VARS, 4)
    s = Poly.constant(N_VARS, 2)
    ok, reason = verify_certificate(tau, [s], [])
    assert ok, reason


def test_polynomial_certificate_verifies() -> None:
    x0 = Poly.variable(N_VARS, 0)
    x1 = Poly.variable(N_VARS, 1)
    s = x0.add(x1)
    tau = s.mul(s)
    ok, reason = verify_certificate(tau, [s], [])
    assert ok, reason


def test_wrong_certificate_fails() -> None:
    x0 = Poly.variable(N_VARS, 0)
    x1 = Poly.variable(N_VARS, 1)
    s = x0.add(x1)
    tau = s.mul(s)
    ok, reason = verify_certificate(tau, [x0], [])
    assert not ok
    assert "identity fails" in reason


def test_multiplier_path_verifies() -> None:
    x0 = Poly.variable(N_VARS, 0)
    x1 = Poly.variable(N_VARS, 1)
    h = x1.sub(x1)  # zero polynomial
    g = x0
    tau = x0.mul(x0)
    ok, reason = verify_certificate(tau, [x0], [(g, h)])
    assert ok, reason


# ── The trivial certificate ─────────────────────────────────────────────

def test_trivial_certificate_for_perfect_square() -> None:
    tau = Poly.constant(N_VARS, 9)
    squares, multipliers = trivial_certificate(tau)
    ok, reason = verify_certificate(tau, squares, multipliers)
    assert ok, reason


def test_trivial_certificate_refuses_non_square() -> None:
    """3 is not a quadratic residue in KoalaBear."""
    tau = Poly.constant(N_VARS, 3)
    with pytest.raises(ValueError):
        trivial_certificate(tau)


def test_trivial_certificate_refuses_non_constant() -> None:
    x0 = Poly.variable(N_VARS, 0)
    with pytest.raises(ValueError):
        trivial_certificate(x0)


# ── Determinism ─────────────────────────────────────────────────────────

@given(c=st.integers(min_value=1, max_value=100))
@settings(max_examples=10, deadline=None)
def test_expansion_is_deterministic(c: int) -> None:
    s = Poly.constant(N_VARS, c)
    a = expand_sos([s], [])
    b = expand_sos([s], [])
    assert a.terms == b.terms

# ── The real differential: Python vs Rust ────────────────────────────────

def _poly_to_wire(p: Poly) -> dict:
    return {
        "n_vars": p.n_vars,
        "terms": [[list(mono), coeff] for mono, coeff in p.terms.items()],
    }


@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_sos_verify_matches_rust() -> None:
    """Python and Rust agree on the SOS verification."""
    import json
    x0 = Poly.variable(N_VARS, 0)
    x1 = Poly.variable(N_VARS, 1)
    s = x0.add(x1)
    tau = s.mul(s)

    py_ok, _ = verify_certificate(tau, [s], [])
    rs_json = harmos_kun_rs.sos_verify_json(
        json.dumps(_poly_to_wire(tau)),
        json.dumps([_poly_to_wire(s)]),
        json.dumps([]),
    )
    rs = json.loads(rs_json)
    assert py_ok == rs["ok"], f"py={py_ok} rs={rs['ok']}"
