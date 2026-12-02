# -*- coding: utf-8 -*-
"""KUN R1CS Section 2 — power sums, Python reference vs Rust prover."""
from __future__ import annotations

import json

import pytest

try:
    import harmos_kun_rs
    _RUST = True
except ImportError:
    _RUST = False

from harmos.lib.kun.r1cs import R1CS, WitnessBuilder, power_sums_constraints


def _run_python(rho_re, rho_im, d):
    w = WitnessBuilder()
    r = R1CS()
    p_vars = power_sums_constraints(r, w, rho_re, rho_im, d)
    r.check(w.values)
    return [w.values[p] for p in p_vars], r.num_constraints()


def _run_rust(rho_re, rho_im, d):
    return json.loads(harmos_kun_rs.r1cs_power_sums_check(
        json.dumps(rho_re), json.dumps(rho_im), d))


def test_pure_state_d2() -> None:
    rho_re = [[1, 0], [0, 0]]
    rho_im = [[0, 0], [0, 0]]
    py_p, py_c = _run_python(rho_re, rho_im, 2)
    assert py_p == [1, 1]
    if _RUST:
        rs = _run_rust(rho_re, rho_im, 2)
        assert rs["ok"] is True
        assert rs["power_sums"] == [1, 1]
        assert rs["constraints"] == py_c


def test_identity_d2() -> None:
    rho_re = [[1, 0], [0, 1]]
    rho_im = [[0, 0], [0, 0]]
    py_p, py_c = _run_python(rho_re, rho_im, 2)
    assert py_p == [2, 2]
    if _RUST:
        rs = _run_rust(rho_re, rho_im, 2)
        assert rs["ok"] is True
        assert rs["power_sums"] == [2, 2]
        assert rs["constraints"] == py_c


def test_scaled_identity_d2() -> None:
    rho_re = [[2, 0], [0, 2]]
    rho_im = [[0, 0], [0, 0]]
    py_p, py_c = _run_python(rho_re, rho_im, 2)
    assert py_p == [4, 8]
    if _RUST:
        rs = _run_rust(rho_re, rho_im, 2)
        assert rs["ok"] is True
        assert rs["power_sums"] == [4, 8]
        assert rs["constraints"] == py_c


def test_zero_d2() -> None:
    rho_re = [[0, 0], [0, 0]]
    rho_im = [[0, 0], [0, 0]]
    py_p, py_c = _run_python(rho_re, rho_im, 2)
    assert py_p == [0, 0]
    if _RUST:
        rs = _run_rust(rho_re, rho_im, 2)
        assert rs["ok"] is True
        assert rs["power_sums"] == [0, 0]


def test_identity_d3() -> None:
    d = 3
    rho_re = [[1 if i == j else 0 for j in range(d)] for i in range(d)]
    rho_im = [[0] * d for _ in range(d)]
    py_p, py_c = _run_python(rho_re, rho_im, d)
    assert py_p == [3, 3, 3]
    if _RUST:
        rs = _run_rust(rho_re, rho_im, d)
        assert rs["ok"] is True
        assert rs["power_sums"] == [3, 3, 3]
        assert rs["constraints"] == py_c
