"""Tests for the KUN Section 2 spectral-verification R1CS."""
from __future__ import annotations

import importlib.util
import sys
import pathlib

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load_py():
    for p in _SRC.rglob("*spectral_verify_r1cs*.py"):
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "build_spectral_r1cs"):
            return mod
    raise ImportError("spectral-verify R1CS module not found under src/")


sv = _load_py()


def _identity(d: int):
    return [[1.0 + 0j if i == j else 0j for j in range(d)] for i in range(d)]


def _pure(d: int):
    m = [[0j] * d for _ in range(d)]
    m[0][0] = 1.0 + 0j
    return m


def test_counts_at_d7_match_handoff():
    muls, linears = sv.constraint_counts(7)
    assert muls == 8 * 343 + 2 * 49
    assert linears == 4 * 49 + 1
    assert sv.complex_mul_count(7) == 686
    assert sv.range_check_count(7) == 7


def test_pure_state_verifies():
    d = 5
    rho = _pure(d)
    u = _identity(d)
    lam = [1.0] + [0.0] * (d - 1)
    w = sv.witness_assignment(rho, u, lam)
    assert sv.verify_witness(rho, u, lam, w)
    ru, uu, sd = sv.residuals(rho, u, lam)
    assert ru < 1e-12
    assert uu < 1e-12
    assert sd < 1e-12


def test_wrong_lambda_is_rejected():
    d = 3
    rho = _pure(d)
    u = _identity(d)
    lam = [0.5, 0.5, 0.0]
    w = sv.witness_assignment(rho, u, lam)
    assert not sv.verify_witness(rho, u, lam, w)
    ru, _, sd = sv.residuals(rho, u, lam)
    assert ru > 0.1
    assert sd < 1e-12


def test_non_unitary_u_is_rejected():
    d = 2
    rho = _pure(d)
    u = _identity(d)
    u[0][0] = 2.0 + 0j
    lam = [1.0, 0.0]
    w = sv.witness_assignment(rho, u, lam)
    assert not sv.verify_witness(rho, u, lam, w)
    _, uu, _ = sv.residuals(rho, u, lam)
    assert uu > 0.5


def test_unnormalized_lambda_is_rejected():
    d = 2
    rho = _pure(d)
    u = _identity(d)
    lam = [1.0, 1.0]
    w = sv.witness_assignment(rho, u, lam)
    assert not sv.verify_witness(rho, u, lam, w)
    _, _, sd = sv.residuals(rho, u, lam)
    assert abs(sd - 1.0) < 1e-12


def test_complex_rotation_verifies():
    d = 2
    rho = _pure(d)
    u = [[0j, 1.0 + 0j], [1.0 + 0j, 0j]]
    lam = [0.0, 1.0]
    w = sv.witness_assignment(rho, u, lam)
    assert sv.verify_witness(rho, u, lam, w)


def test_dimension_mismatch_is_rejected():
    with pytest.raises(ValueError):
        sv.witness_assignment(_pure(3), _identity(2), [1.0, 0.0, 0.0])


def test_zero_dimension_is_rejected():
    with pytest.raises(ValueError):
        sv.build_spectral_r1cs(0)


def test_counts_scale_cubically():
    m1, _ = sv.constraint_counts(2)
    m2, _ = sv.constraint_counts(4)
    assert m1 == 8 * 8 + 2 * 4
    assert m2 == 8 * 64 + 2 * 16
