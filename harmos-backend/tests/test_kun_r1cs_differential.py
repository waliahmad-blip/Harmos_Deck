# -*- coding: utf-8 -*-
"""KUN R1CS — Python reference vs Rust prover, on the matmul cell.

The constraint is C[i][j] = Σ_k A[i][k] * B[k][j]. Both implementations must
accept a correct witness and refuse a wrong one.
"""
from __future__ import annotations

import json

import pytest

try:
    import harmos_kun_rs
    _RUST = True
except ImportError:
    _RUST = False

from harmos.lib.kun.r1cs import R1CS, WitnessBuilder, matmul_cell


def _run_python(a_vals, b_vals, products, sum_value):
    w = WitnessBuilder()
    a_vars = w.alloc_many(a_vals)
    b_vars = w.alloc_many(b_vals)
    r = R1CS()
    c = matmul_cell(r, w, a_vars, b_vars, 2, 0, 0, "matmul")

    # The builder allocated: a_vars (indices 1..2), b_vars (3..4),
    # products (5..6), sum (7).
    for i, p in enumerate(products):
        # Index 0 is the constant 1, so products start at 1 + len(a) + len(b).
        w.values[1 + len(a_vars) + len(b_vars) + i] = p
    w.values[c] = sum_value

    try:
        r.check(w.values)
        return True
    except AssertionError:
        return False


@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_correct_witness_agrees() -> None:
    """Python and Rust both accept 1*3 + 2*4 = 11."""
    py = _run_python([1, 2], [3, 4], [3, 8], 11)
    rs = harmos_kun_rs.r1cs_matmul_cell_check(
        json.dumps([1, 2]), json.dumps([3, 4]),
        json.dumps([3, 8]), 11)
    assert py is True
    assert rs is True


@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_wrong_witness_agrees() -> None:
    """Python and Rust both refuse a wrong sum."""
    py = _run_python([1, 2], [3, 4], [3, 8], 12)
    rs = harmos_kun_rs.r1cs_matmul_cell_check(
        json.dumps([1, 2]), json.dumps([3, 4]),
        json.dumps([3, 8]), 12)
    assert py is False
    assert rs is False


@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_wrong_products_agrees() -> None:
    """Python and Rust both refuse wrong intermediate products."""
    py = _run_python([1, 2], [3, 4], [4, 8], 12)
    rs = harmos_kun_rs.r1cs_matmul_cell_check(
        json.dumps([1, 2]), json.dumps([3, 4]),
        json.dumps([4, 8]), 12)
    assert py is False
    assert rs is False


@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_zero_products_agrees() -> None:
    """Python and Rust agree on zero."""
    py = _run_python([0, 0], [0, 0], [0, 0], 0)
    rs = harmos_kun_rs.r1cs_matmul_cell_check(
        json.dumps([0, 0]), json.dumps([0, 0]),
        json.dumps([0, 0]), 0)
    assert py is True
    assert rs is True
