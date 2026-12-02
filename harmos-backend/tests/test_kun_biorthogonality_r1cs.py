"""Tests for the KUN biorthogonality R1CS (Appendix B §8, test 3)."""
from __future__ import annotations

import importlib.util
import os
import pathlib
import subprocess
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load_py():
    for p in _SRC.rglob("*biorthogonality*.py"):
        if p.suffix != ".py":
            continue
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "build_biorthogonality_r1cs"):
            return mod
    raise ImportError("biorthogonality module not found under src/")


bo = _load_py()


def _rust_bin():
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / "kun_biortho_r1cs"
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


RUST_BIN = _rust_bin()
needs_rust = pytest.mark.skipif(
    RUST_BIN is None, reason="kun_biortho_r1cs binary not built"
)


def _identity(d):
    return [[1.0 + 0j if i == j else 0j for j in range(d)] for i in range(d)]


def _unit(d):
    v = [0j] * d
    v[0] = 1.0 + 0j
    return v


def test_counts_at_d7():
    muls, linears = bo.constraint_counts(7)
    assert muls == 4 * 49 + 8 * 7
    assert linears == 2 * 7 + 8


def test_counts_at_d4():
    assert bo.constraint_counts(4) == (96, 16)


def test_exact_pair_verifies():
    d = 4
    w = bo.witness_assignment(_identity(d), _unit(d), _unit(d), 1.0 + 0j)
    assert bo.verify_witness(_identity(d), _unit(d), _unit(d), 1.0 + 0j, w)


def test_unnormalized_phi_is_rejected():
    # test 3 of the twelve: <phi|psi> = 1 + epsilon -> reject
    d = 3
    phi = _unit(d)
    phi[0] = 1.0 + 1e-6 + 0j
    psi = _unit(d)
    k = _identity(d)
    w = bo.witness_assignment(k, phi, psi, 1.0 + 0j)
    assert not bo.verify_witness(k, phi, psi, 1.0 + 0j, w)


def test_wrong_eres_is_rejected():
    d = 3
    k = _identity(d)
    w = bo.witness_assignment(k, _unit(d), _unit(d), 2.0 + 0j)
    assert not bo.verify_witness(k, _unit(d), _unit(d), 2.0 + 0j, w)


def test_complex_phase_pair_verifies():
    d = 2
    s = 1.0 / 2.0 ** 0.5
    psi = [s + 0j, 1j * s]
    k = _identity(d)
    w = bo.witness_assignment(k, psi, psi, 1.0 + 0j)
    assert bo.verify_witness(k, psi, psi, 1.0 + 0j, w)


def test_inner_product_helper():
    psi = [0.6 + 0j, 0.8j]
    assert abs(bo.inner_product(psi, psi) - 1.0) < 1e-12


def test_braket_residual_helper():
    d = 2
    k = _identity(d)
    k[0][0] = 2.0 + 0j
    assert abs(bo.braket_residual(k, _unit(d), _unit(d)) - 2.0) < 1e-12


def test_zero_dimension_rejected():
    with pytest.raises(ValueError):
        bo.build_biorthogonality_r1cs(0)


def test_length_mismatch_rejected():
    with pytest.raises(ValueError):
        bo.witness_assignment(_identity(3), _unit(2), _unit(3), 1.0 + 0j)


@needs_rust
def test_differential_counts():
    for d in (1, 2, 3, 4, 7):
        out = subprocess.run(
            [str(RUST_BIN), "counts", str(d)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        rm, rl = int(out[0]), int(out[1])
        pm, pl = bo.constraint_counts(d)
        assert (rm, rl) == (pm, pl), f"d={d}"


@needs_rust
def test_differential_check_exact():
    d = 3
    k = _identity(d)
    phi, psi = _unit(d), _unit(d)
    args = [str(RUST_BIN), "check", str(d)]
    for i in range(d):
        for j in range(d):
            args.extend([repr(k[i][j].real), repr(k[i][j].imag)])
    for v in (phi, psi):
        for c in v:
            args.extend([repr(c.real), repr(c.imag)])
    args.extend(["1.0", "0.0"])
    out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip()
    assert out == "1"


@needs_rust
def test_differential_check_unnormalized():
    # both sides must reject 1 + epsilon — test 3 of the twelve
    d = 3
    k = _identity(d)
    phi = _unit(d)
    phi[0] = 1.0 + 1e-6 + 0j
    psi = _unit(d)
    args = [str(RUST_BIN), "check", str(d)]
    for i in range(d):
        for j in range(d):
            args.extend([repr(k[i][j].real), repr(k[i][j].imag)])
    for v in (phi, psi):
        for c in v:
            args.extend([repr(c.real), repr(c.imag)])
    args.extend(["1.0", "0.0"])
    out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip()
    rust_ok = out == "1"
    py_ok = bo.verify_witness(k, phi, psi, 1.0 + 0j, bo.witness_assignment(k, phi, psi, 1.0 + 0j))
    assert not rust_ok and not py_ok
