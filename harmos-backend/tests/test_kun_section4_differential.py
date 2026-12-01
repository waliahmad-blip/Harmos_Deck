# -*- coding: utf-8 -*-
"""KUN Section 4 — eigenpair residual, Python reference vs Rust prover.

The residual Mv − λv must agree between the two implementations. A mismatch
names the input.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

try:
    import harmos_kun_rs
    _RUST = True
except ImportError:
    _RUST = False

from harmos.lib.kun.section4_eigenpair import (
    eigenpair_residual,
    eigenpair_residual_norm,
    eigenpair_residual_real,
    is_eigenpair,
    matvec,
)


def _diagonal(d: int):
    return [[complex(float(i + 1), 0.0) if i == j else complex(0.0, 0.0)
             for j in range(d)] for i in range(d)]


def _basis(d: int, i: int):
    v = [complex(0.0, 0.0)] * d
    v[i] = complex(1.0, 0.0)
    return v


# ── Correct eigenpairs ───────────────────────────────────────────────────

@given(d=st.integers(min_value=2, max_value=6),
       i=st.integers(min_value=0, max_value=5))
@settings(max_examples=10, deadline=None)
def test_correct_eigenpair_has_zero_residual(d: int, i: int) -> None:
    """For a diagonal matrix, e_i is the eigenvector for λ = i+1."""
    if i >= d:
        return
    m = _diagonal(d)
    v = _basis(d, i)
    lam = complex(float(i + 1), 0.0)
    assert eigenpair_residual_norm(m, v, lam) < 1e-12


@given(d=st.integers(min_value=2, max_value=6),
       i=st.integers(min_value=0, max_value=5))
@settings(max_examples=10, deadline=None)
def test_is_eigenpair_accepts_correct(d: int, i: int) -> None:
    if i >= d:
        return
    m = _diagonal(d)
    v = _basis(d, i)
    lam = complex(float(i + 1), 0.0)
    assert is_eigenpair(m, v, lam, 1e-9)


# ── Wrong λ ──────────────────────────────────────────────────────────────

def test_wrong_lambda_has_nonzero_residual() -> None:
    m = _diagonal(4)
    v = _basis(4, 2)
    lam = complex(3.5, 0.0)
    assert eigenpair_residual_norm(m, v, lam) > 0.1


def test_is_eigenpair_rejects_wrong_lambda() -> None:
    m = _diagonal(4)
    v = _basis(4, 2)
    assert not is_eigenpair(m, v, complex(3.5, 0.0), 1e-9)


# ── Wrong v (the aliasing warning) ───────────────────────────────────────

def test_wrong_vector_has_nonzero_residual() -> None:
    """p(λ) = 0 proves λ is an eigenvalue. It does NOT prove v.

    An impostor witness can ride a correct λ. The per-coordinate check is
    what catches it.
    """
    m = _diagonal(4)
    v = _basis(4, 1)  # e_2, not e_3
    lam = complex(3.0, 0.0)
    assert eigenpair_residual_norm(m, v, lam) > 0.1


def test_is_eigenpair_rejects_wrong_vector() -> None:
    m = _diagonal(4)
    v = _basis(4, 1)
    assert not is_eigenpair(m, v, complex(3.0, 0.0), 1e-9)


# ── The residual shape ───────────────────────────────────────────────────

def test_residual_has_d_components() -> None:
    d = 4
    m = _diagonal(d)
    v = _basis(d, 2)
    r = eigenpair_residual(m, v, complex(3.0, 0.0))
    assert len(r) == d


def test_residual_real_shape() -> None:
    d = 4
    m = _diagonal(d)
    v = _basis(d, 2)
    r = eigenpair_residual_real(m, v, complex(3.0, 0.0))
    assert len(r) == d
    for re, im in r:
        assert isinstance(re, float)
        assert isinstance(im, float)


# ── Determinism ──────────────────────────────────────────────────────────

def test_residual_is_deterministic() -> None:
    m = _diagonal(4)
    v = _basis(4, 2)
    a = eigenpair_residual(m, v, complex(3.0, 0.0))
    b = eigenpair_residual(m, v, complex(3.0, 0.0))
    assert a == b


# ── Refusals ─────────────────────────────────────────────────────────────

def test_matvec_refuses_wrong_dimension() -> None:
    with pytest.raises(ValueError):
        matvec(_diagonal(4), _basis(3, 0))

# ── The real differential: Python vs Rust ────────────────────────────────

@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_eigenpair_residual_matches_rust() -> None:
    """Python and Rust give the same residual."""
    import json
    d = 4
    m = _diagonal(d)
    v = _basis(d, 2)
    lam = complex(3.0, 0.0)
    py = eigenpair_residual(m, v, lam)
    m_json = json.dumps([[(z.real, z.imag) for z in row] for row in m])
    v_json = json.dumps([(z.real, z.imag) for z in v])
    rs_json = harmos_kun_rs.eigenpair_residual_json(m_json, v_json, lam.real, lam.imag)
    rs = json.loads(rs_json)
    for i, (a, b) in enumerate(zip(py, rs), 1):
        assert abs(a.real - b[0]) < 1e-12, f"r_{i}.re: {a.real} vs {b[0]}"
        assert abs(a.imag - b[1]) < 1e-12, f"r_{i}.im: {a.imag} vs {b[1]}"
