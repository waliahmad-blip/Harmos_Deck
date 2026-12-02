"""Tests for the KUN Section 5 lookup argument (exact-cover fold)."""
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
    for p in _SRC.rglob("*lookup_argument*.py"):
        if p.suffix != ".py":
            continue
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "build_lookup_argument_r1cs"):
            return mod
    raise ImportError("lookup argument module not found under src/")


la = _load_py()


def _rust_bin():
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / "kun_lookup_argument"
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


RUST_BIN = _rust_bin()
needs_rust = pytest.mark.skipif(
    RUST_BIN is None, reason="kun_lookup_argument binary not built"
)


def test_counts_at_b4():
    muls, linears = la.constraint_counts(4)
    assert muls == 16
    assert linears == 17


def test_full_counts_at_b4_k8():
    muls, linears = la.full_constraint_counts(4, 8)
    assert muls == 16
    assert linears == 25


def test_honest_totals_at_n64_b4():
    muls, linears, slots = la.honest_lookup_totals(64, 4)
    assert muls == 16
    assert slots == 16
    assert linears > 16


def test_lookup_beats_bit_at_b4_n64():
    muls, _, _ = la.honest_lookup_totals(64, 4)
    assert muls < 64


def test_bit_beats_lookup_at_b8_n64():
    muls, _, _ = la.honest_lookup_totals(64, 8)
    assert muls > 64


def test_valid_exact_cover_folds_to_one():
    limbs = [3, 7, 0, 15, 1, 2, 13, 5]
    w = la.witness_assignment(limbs, 4, 3.0)
    assert la.verify_witness(4, 8, 3.0, w)


def test_full_cover_no_leftover():
    limbs = list(range(16))
    w = la.witness_assignment(limbs, 4, 3.0)
    assert la.verify_witness(4, 16, 3.0, w)


def test_out_of_table_limb_is_rejected():
    with pytest.raises(ValueError):
        la.witness_assignment([16], 4, 3.0)


def test_duplicate_limbs_are_rejected():
    with pytest.raises(ValueError):
        la.witness_assignment([3, 3], 4, 3.0)


def test_tampered_z_is_rejected():
    limbs = [3, 7, 0, 15]
    w = la.witness_assignment(limbs, 4, 3.0)
    w["z_last"] = 42.0
    assert not la.verify_witness(4, 4, 3.0, w)


def test_tampered_f_breaks_limb_tie():
    limbs = [3, 7, 0, 15]
    w = la.witness_assignment(limbs, 4, 3.0)
    w["f_0"] = 9.0
    assert not la.verify_witness(4, 4, 3.0, w)


def test_zero_limb_bits_rejected():
    with pytest.raises(ValueError):
        la.constraint_counts(0)


def test_k_exceeding_slots_rejected():
    with pytest.raises(ValueError):
        la.full_constraint_counts(2, 5)


@needs_rust
def test_differential_counts():
    for b in (2, 3, 4, 6):
        out = subprocess.run(
            [str(RUST_BIN), "counts", str(b)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        rm, rl = int(out[0]), int(out[1])
        pm, pl = la.constraint_counts(b)
        assert (rm, rl) == (pm, pl), f"b={b}"


@needs_rust
def test_differential_totals():
    for n, b in ((16, 4), (64, 4), (64, 6), (32, 4)):
        out = subprocess.run(
            [str(RUST_BIN), "totals", str(n), str(b)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        rm, rl, rs = int(out[0]), int(out[1]), int(out[2])
        pm, pl, ps = la.honest_lookup_totals(n, b)
        assert (rm, rl, rs) == (pm, pl, ps), f"n={n} b={b}"


@needs_rust
def test_differential_check():
    cases = [
        (3.0, 4, [3, 7, 0, 15, 1, 2, 13, 5]),
        (3.0, 4, list(range(16))),
        (2.0, 3, [1, 5, 2]),
        (5.0, 4, [0, 8, 4, 12, 1, 9, 5, 13, 2, 10, 6, 14, 3, 11, 7, 15]),
    ]
    for beta, b, limbs in cases:
        args = [str(RUST_BIN), "check", repr(beta), str(b)] + [str(x) for x in limbs]
        out = subprocess.run(
            args, capture_output=True, text=True, check=True
        ).stdout.strip()
        rust_ok = out == "1"
        py_ok = la.verify_witness(b, len(limbs), beta, la.witness_assignment(limbs, b, beta))
        assert rust_ok == py_ok, f"beta={beta} b={b} limbs={limbs}"
