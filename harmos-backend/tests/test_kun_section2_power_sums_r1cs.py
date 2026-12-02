"""Tests for the KUN Section 2 power-sum R1CS."""
from __future__ import annotations

import importlib.util
import sys
import pathlib

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load_py():
    for p in _SRC.rglob("*power_sums_r1cs*.py"):
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "build_power_sum_r1cs"):
            return mod
    raise ImportError("power-sum R1CS module not found under src/")


ps = _load_py()


def _identity(d: int):
    return [[1.0 + 0j if i == j else 0j for j in range(d)] for i in range(d)]


def test_counts_at_d7_k2_match_handoff():
    muls, linears = ps.constraint_counts(7, 2)
    assert muls == 4 * 7 * 7 * 7
    assert linears == 2 * 7 * 7 + 2
    assert ps.complex_mul_count(7, 2) == 343


def test_identity_trace_is_dimension():
    rho = _identity(7)
    w = ps.witness_assignment(rho, 2)
    assert abs(w["trace_re"] - 7.0) < 1e-12
    assert abs(w["trace_im"]) < 1e-12
    assert ps.verify_witness(rho, 2, w)


def test_zero_matrix_trace_is_zero():
    rho = [[0j] * 3 for _ in range(3)]
    w = ps.witness_assignment(rho, 2)
    assert w["trace_re"] == 0.0
    assert w["trace_im"] == 0.0
    assert ps.verify_witness(rho, 2, w)


def test_tampered_trace_is_rejected():
    rho = _identity(3)
    w = ps.witness_assignment(rho, 2)
    w["trace_re"] = 99.0
    assert not ps.verify_witness(rho, 2, w)


def test_k1_has_no_multiplications():
    muls, linears = ps.constraint_counts(5, 1)
    assert muls == 0
    assert linears == 2


def test_k3_counts_scale_linearly():
    m2, _ = ps.constraint_counts(4, 2)
    m3, _ = ps.constraint_counts(4, 3)
    assert m3 == 2 * m2


def test_complex_mul_count_matches_constraint_quarter():
    for d in range(1, 7):
        for k in range(1, 5):
            muls, _ = ps.constraint_counts(d, k)
            assert muls == 4 * ps.complex_mul_count(d, k)


def test_non_square_rho_is_rejected():
    with pytest.raises(ValueError):
        ps.witness_assignment([[1 + 0j, 0j]], 2)


def test_zero_dimension_is_rejected():
    with pytest.raises(ValueError):
        ps.build_power_sum_r1cs(0, 2)


def test_zero_k_is_rejected():
    with pytest.raises(ValueError):
        ps.build_power_sum_r1cs(3, 0)
