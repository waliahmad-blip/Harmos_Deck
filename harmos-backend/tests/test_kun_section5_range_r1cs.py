"""Tests for the KUN Section 5 range-discipline R1CS.

The differential is wired in: the Rust CLI is called from pytest and its
output compared to the Python reference. This is recommendation 1 from the
checkpoint — the differential is proven, not just asserted.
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


def _load_py():
    for p in _SRC.rglob("*range_r1cs*.py"):
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "build_range_r1cs"):
            return mod
    raise ImportError("range R1CS module not found under src/")


sv = _load_py()


def _rust_bin():
    candidates = [
        _ROOT.parent / "harmos-kun-rs" / "target" / "debug" / "kun_range_r1cs",
        _ROOT.parent / "harmos-kun-rs" / "target" / "release" / "kun_range_r1cs",
    ]
    for p in candidates:
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


RUST_BIN = _rust_bin()
needs_rust = pytest.mark.skipif(
    RUST_BIN is None, reason="kun_range_r1cs binary not built"
)


def test_bit_counts_at_n64():
    muls, linears = sv.constraint_counts(64)
    assert muls == 64
    assert linears == 65


def test_limb_counts_at_n64_l8():
    muls, linears, k = sv.limb_constraint_counts(64, 8)
    assert muls == 64
    assert linears == 73
    assert k == 8


def test_lookup_counts_at_n64_l8():
    muls, linears, k = sv.lookup_constraint_counts(64, 8)
    assert muls == 0
    assert linears == 1
    assert k == 8


def test_lookup_is_cheaper_than_bit():
    bit_muls, _ = sv.constraint_counts(64)
    lookup_muls, _, k = sv.lookup_constraint_counts(64, 8)
    assert lookup_muls + 3 * k < bit_muls


def test_zero_verifies():
    w = sv.witness_assignment(0, 64)
    assert sv.verify_witness(0, 64, w)


def test_max_verifies():
    max_val = (1 << 64) - 1
    w = sv.witness_assignment(max_val, 64)
    assert sv.verify_witness(max_val, 64, w)


def test_out_of_range_rejected():
    with pytest.raises(ValueError):
        sv.witness_assignment(1 << 64, 64)


def test_negative_rejected():
    with pytest.raises(ValueError):
        sv.witness_assignment(-1, 64)


def test_limb_zero_verifies():
    w = sv.limb_witness_assignment(0, 64, 8)
    assert sv.verify_limb_witness(0, 64, 8, w)


def test_limb_max_verifies():
    max_val = (1 << 64) - 1
    w = sv.limb_witness_assignment(max_val, 64, 8)
    assert sv.verify_limb_witness(max_val, 64, 8, w)


def test_lookup_zero_verifies():
    w = sv.lookup_witness_assignment(0, 64, 8)
    assert sv.verify_lookup_witness(0, 64, 8, w)


def test_lookup_max_verifies():
    max_val = (1 << 64) - 1
    w = sv.lookup_witness_assignment(max_val, 64, 8)
    assert sv.verify_lookup_witness(max_val, 64, 8, w)


def test_n1_trivial():
    muls, linears = sv.constraint_counts(1)
    assert muls == 1
    assert linears == 2


def test_zero_n_rejected():
    with pytest.raises(ValueError):
        sv.build_range_r1cs(0)


def test_zero_limb_rejected():
    with pytest.raises(ValueError):
        sv.build_limb_range_r1cs(64, 0)


@needs_rust
def test_differential_counts():
    for n in (1, 8, 16, 32, 64):
        out = subprocess.run(
            [str(RUST_BIN), "counts", str(n)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        rm, rl = int(out[0]), int(out[1])
        pm, pl = sv.constraint_counts(n)
        assert (rm, rl) == (pm, pl), f"n={n}"


@needs_rust
def test_differential_limb_counts():
    for n, l in ((16, 4), (32, 8), (64, 8), (64, 16)):
        out = subprocess.run(
            [str(RUST_BIN), "limb_counts", str(n), str(l)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        rm, rl, rk = int(out[0]), int(out[1]), int(out[2])
        pm, pl, pk = sv.limb_constraint_counts(n, l)
        assert (rm, rl, rk) == (pm, pl, pk), f"n={n} l={l}"


@needs_rust
def test_differential_lookup_counts():
    for n, l in ((16, 4), (32, 8), (64, 8), (64, 16)):
        out = subprocess.run(
            [str(RUST_BIN), "lookup_counts", str(n), str(l)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        rm, rl, rk = int(out[0]), int(out[1]), int(out[2])
        pm, pl, pk = sv.lookup_constraint_counts(n, l)
        assert (rm, rl, rk) == (pm, pl, pk), f"n={n} l={l}"


@needs_rust
def test_differential_check():
    for n, value in ((8, 0), (8, 255), (16, 65535), (64, 0), (64, (1 << 64) - 1)):
        out = subprocess.run(
            [str(RUST_BIN), "check", str(n), str(value)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        rust_ok = out == "1"
        py_ok = sv.verify_witness(value, n, sv.witness_assignment(value, n))
        assert rust_ok == py_ok, f"n={n} value={value}"
