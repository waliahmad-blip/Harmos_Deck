"""Differential tests for KUN R1CS Sections 2-4.

Section 5 proved the pattern: the Rust CLI is called from pytest and its
output compared to the Python reference. This file backfills that pattern
for Sections 2, 3, and 4, which had CLI binaries but no pytest calls.
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import subprocess
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load(pattern, attr):
    for p in _SRC.rglob(pattern):
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, attr):
            return mod
    raise ImportError(f"{pattern} with {attr} not found")


ps = _load("*power_sums_r1cs*.py", "build_power_sum_r1cs")
sv = _load("*spectral_verify_r1cs*.py", "build_spectral_r1cs")
nw = _load("*newton_r1cs*.py", "build_newton_r1cs")
ep = _load("*eigenpair_r1cs*.py", "build_eigenpair_r1cs")


def _rust_bin(name):
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / name
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


POWER_BIN = _rust_bin("kun_power_sum_r1cs")
SPECTRAL_BIN = _rust_bin("kun_spectral_verify_r1cs")
NEWTON_BIN = _rust_bin("kun_newton_r1cs")
EIGENPAIR_BIN = _rust_bin("kun_eigenpair_r1cs")

needs_power = pytest.mark.skipif(POWER_BIN is None, reason="kun_power_sum_r1cs not built")
needs_spectral = pytest.mark.skipif(SPECTRAL_BIN is None, reason="kun_spectral_verify_r1cs not built")
needs_newton = pytest.mark.skipif(NEWTON_BIN is None, reason="kun_newton_r1cs not built")
needs_eigenpair = pytest.mark.skipif(EIGENPAIR_BIN is None, reason="kun_eigenpair_r1cs not built")


def _identity(d):
    return [[1.0 + 0j if i == j else 0j for j in range(d)] for i in range(d)]


@needs_power
def test_power_counts_differential():
    for d in (1, 2, 3, 5, 7):
        for k in (1, 2, 3):
            out = subprocess.run(
                [str(POWER_BIN), "counts", str(d), str(k)],
                capture_output=True, text=True, check=True,
            ).stdout.split()
            rm, rl = int(out[0]), int(out[1])
            pm, pl = ps.constraint_counts(d, k)
            assert (rm, rl) == (pm, pl), f"d={d} k={k}"


@needs_power
def test_power_trace_differential():
    d = 4
    rho = _identity(d)
    args = [str(POWER_BIN), "trace", str(d), "2"]
    for i in range(d):
        for j in range(d):
            args.extend([repr(rho[i][j].real), repr(rho[i][j].imag)])
    out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.split()
    rust_re, rust_im = float(out[0]), float(out[1])
    w = ps.witness_assignment(rho, 2)
    assert abs(rust_re - w["trace_re"]) < 1e-12
    assert abs(rust_im - w["trace_im"]) < 1e-12


@needs_spectral
def test_spectral_counts_differential():
    for d in (1, 2, 3, 5, 7):
        out = subprocess.run(
            [str(SPECTRAL_BIN), "counts", str(d)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        rm, rl = int(out[0]), int(out[1])
        pm, pl = sv.constraint_counts(d)
        assert (rm, rl) == (pm, pl), f"d={d}"


@needs_spectral
def test_spectral_residual_differential():
    d = 3
    rho = _identity(d)
    u = _identity(d)
    lam = [1.0, 1.0, 1.0]
    args = [str(SPECTRAL_BIN), "residual", str(d)]
    for i in range(d):
        for j in range(d):
            args.extend([repr(rho[i][j].real), repr(rho[i][j].imag)])
    for i in range(d):
        for j in range(d):
            args.extend([repr(u[i][j].real), repr(u[i][j].imag)])
    args.extend([repr(x) for x in lam])
    out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.split()
    rust_ru, rust_uu, rust_sd = (float(x) for x in out)
    py_ru, py_uu, py_sd = sv.residuals(rho, u, lam)
    assert abs(rust_ru - py_ru) < 1e-12
    assert abs(rust_uu - py_uu) < 1e-12
    assert abs(rust_sd - py_sd) < 1e-12


@needs_newton
def test_newton_counts_differential():
    for d in (1, 2, 3, 5, 7, 9):
        out = subprocess.run(
            [str(NEWTON_BIN), "counts", str(d)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        rm, rl = int(out[0]), int(out[1])
        pm, pl = nw.constraint_counts(d)
        assert (rm, rl) == (pm, pl), f"d={d}"


@needs_newton
def test_newton_elementary_differential():
    lam = [0.4, 0.3, 0.2, 0.1]
    p = nw.power_sums_from_eigenvalues(lam)
    args = [str(NEWTON_BIN), "elementary"] + [repr(x) for x in p]
    out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.split()
    rust_e = [float(x) for x in out]
    py_e = nw.elementary_from_power_sums(p)
    for a, b in zip(rust_e, py_e):
        assert abs(a - b) < 1e-12


@needs_newton
def test_newton_fromlam_differential():
    lam = [0.6, 0.25, 0.15]
    args = [str(NEWTON_BIN), "fromlam"] + [repr(x) for x in lam]
    out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.split()
    rust_p = [float(x) for x in out]
    py_p = nw.power_sums_from_eigenvalues(lam)
    for a, b in zip(rust_p, py_p):
        assert abs(a - b) < 1e-12


@needs_eigenpair
def test_eigenpair_counts_differential():
    for d in (1, 2, 3, 5, 7):
        out = subprocess.run(
            [str(EIGENPAIR_BIN), "counts", str(d)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        rm, rl = int(out[0]), int(out[1])
        pm, pl = ep.constraint_counts(d)
        assert (rm, rl) == (pm, pl), f"d={d}"


@needs_eigenpair
def test_eigenpair_residual_differential():
    d = 3
    m = _identity(d)
    v = _identity(d)
    lam = [1.0, 1.0, 1.0]
    args = [str(EIGENPAIR_BIN), "residual", str(d)]
    for i in range(d):
        for j in range(d):
            args.extend([repr(m[i][j].real), repr(m[i][j].imag)])
    for i in range(d):
        for j in range(d):
            args.extend([repr(v[i][j].real), repr(v[i][j].imag)])
    args.extend([repr(x) for x in lam])
    out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.split()
    rust_r = [float(x) for x in out]
    py_r = ep.residuals(m, v, lam)
    for a, b in zip(rust_r, py_r):
        assert abs(a - b) < 1e-12
