"""Tests for the KUN Section 4 eigenpair-residual R1CS (Half B only)."""
from __future__ import annotations

import importlib.util
import sys
import pathlib

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load_py():
    for p in _SRC.rglob("*eigenpair_r1cs*.py"):
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "build_eigenpair_r1cs"):
            return mod
    raise ImportError("eigenpair R1CS module not found under src/")


ep = _load_py()


def _identity(d: int):
    return [[1.0 + 0j if i == j else 0j for j in range(d)] for i in range(d)]


def test_counts_at_d7_match_handoff():
    muls, linears = ep.constraint_counts(7)
    assert muls == 4 * 343 + 4 * 49
    assert linears == 3 * 49 + 7
    assert ep.complex_mul_count(7) == 343
    assert ep.range_check_count(7) == 7


def test_identity_eigenpairs_verify():
    d = 4
    m = _identity(d)
    v = _identity(d)
    lam = [1.0] * d
    tau_sq = 1e-18
    w = ep.witness_assignment(m, v, lam, tau_sq)
    assert ep.verify_witness(m, v, lam, tau_sq, w)
    for x in ep.residuals(m, v, lam):
        assert x < 1e-24


def test_wrong_lambda_is_rejected():
    d = 3
    m = _identity(d)
    v = _identity(d)
    lam = [2.0, 2.0, 2.0]
    tau_sq = 1e-18
    w = ep.witness_assignment(m, v, lam, tau_sq)
    assert not ep.verify_witness(m, v, lam, tau_sq, w)
    for x in ep.residuals(m, v, lam):
        assert x > 0.5


def test_tau_too_small_is_rejected():
    d = 2
    m = _identity(d)
    v = _identity(d)
    lam = [2.0, 2.0]
    tau_sq = 1e-18
    w = ep.witness_assignment(m, v, lam, tau_sq)
    assert not ep.verify_witness(m, v, lam, tau_sq, w)


def test_tau_large_enough_accepts():
    d = 2
    m = _identity(d)
    v = _identity(d)
    lam = [2.0, 2.0]
    tau_sq = 10.0
    w = ep.witness_assignment(m, v, lam, tau_sq)
    assert ep.verify_witness(m, v, lam, tau_sq, w)


def test_dimension_mismatch_is_rejected():
    with pytest.raises(ValueError):
        ep.witness_assignment(_identity(3), _identity(2), [1.0, 1.0, 1.0], 1.0)


def test_zero_dimension_is_rejected():
    with pytest.raises(ValueError):
        ep.build_eigenpair_r1cs(0)


def test_negative_tau_sq_is_rejected():
    with pytest.raises(ValueError):
        ep.witness_assignment(_identity(2), _identity(2), [1.0, 1.0], -1.0)


def test_counts_scale_cubically():
    m1, _ = ep.constraint_counts(2)
    m2, _ = ep.constraint_counts(4)
    assert m1 == 4 * 8 + 4 * 4
    assert m2 == 4 * 64 + 4 * 16
