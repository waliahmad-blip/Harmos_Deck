"""Tests for the KUN Section 6 SOS-certificate R1CS."""
from __future__ import annotations

import importlib.util
import os
import pathlib
import subprocess
import sys

import pytest
from hypothesis import given, settings, strategies as st

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"


def _load_py():
    for p in _SRC.rglob("*sos_r1cs*.py"):
        if p.suffix != ".py":
            continue
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "build_sos_r1cs"):
            return mod
    raise ImportError("sos r1cs module not found under src/")


so = _load_py()


def _rust_bin():
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / "kun_sos_r1cs"
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


RUST_BIN = _rust_bin()
needs_rust = pytest.mark.skipif(
    RUST_BIN is None, reason="kun_sos_r1cs binary not built"
)


# ---------- unit ----------
def test_counts_s4_p0():
    assert so.constraint_counts(4, 0) == (4, 2)


def test_counts_s4_p3():
    assert so.constraint_counts(4, 3) == (7, 2)


def test_four_square_known_values():
    assert so.four_square(0) == (0, 0, 0, 0)
    assert so.four_square(1) == (0, 0, 0, 1)
    assert so.four_square(4) == (0, 0, 0, 2)
    a, b, c, d = so.four_square(23)
    assert a * a + b * b + c * c + d * d == 23


def test_certificate_verifies():
    w = so.certificate_witness(100, 37, 4, 0)
    assert so.verify_witness(4, 0, w)


def test_certificate_with_products_verifies():
    # delta = 51 = 6^2 + 3^2 + (2*3) = 36 + 9 + 6
    w = so.witness_assignment(100, 49, [6, 3, 0, 0], [2], [3])
    assert so.verify_witness(4, 1, w)


def test_tampered_square_rejected():
    w = so.certificate_witness(100, 37, 4, 0)
    w["t_sq_0"] += 1
    assert not so.verify_witness(4, 0, w)


def test_unbalanced_certificate_rejected():
    w = so.certificate_witness(100, 37, 4, 0)
    w["tau"] = 101  # delta shifts, sum no longer balances
    assert not so.verify_witness(4, 0, w)


def test_negative_delta_rejected():
    with pytest.raises(ValueError):
        so.certificate_witness(10, 20, 4, 0)


def test_s_below_four_rejected_by_helper():
    with pytest.raises(ValueError):
        so.certificate_witness(100, 99, 3, 0)


def test_zero_dimension_rejected():
    with pytest.raises(ValueError):
        so.build_sos_r1cs(0, 0)


def test_range_seam():
    assert so.range_check_seam(4, 3) == 10


# ---------- properties ----------
@given(st.integers(min_value=0, max_value=20000))
@settings(max_examples=200, deadline=None)
def test_property_four_square_always_balances(delta):
    a, b, c, d = so.four_square(delta)
    assert a * a + b * b + c * c + d * d == delta


@given(
    st.integers(min_value=0, max_value=50000),
    st.integers(min_value=4, max_value=8),
)
@settings(max_examples=100, deadline=None)
def test_property_certificate_always_verifies(r_tilde, s):
    tau = r_tilde + 50000
    w = so.certificate_witness(tau, r_tilde, s, 0)
    assert so.verify_witness(s, 0, w)


# ---------- differential ----------
@needs_rust
@pytest.mark.parametrize("s,p", [(4, 0), (4, 3), (6, 2), (8, 5)])
def test_differential_counts(s, p):
    out = subprocess.run(
        [str(RUST_BIN), "counts", str(s), str(p)],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    assert (int(out[0]), int(out[1])) == so.constraint_counts(s, p)


@needs_rust
@pytest.mark.parametrize("delta", [0, 1, 4, 23, 63, 1000, 5474, 6823, 99991])
def test_differential_four_square_identical(delta):
    out = subprocess.run(
        [str(RUST_BIN), "four", str(delta)],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    rust_tuple = tuple(int(x) for x in out)
    assert rust_tuple == so.four_square(delta), f"delta={delta}"


@needs_rust
@pytest.mark.parametrize(
    "tau,rtilde,s,p",
    [(100, 37, 4, 0), (1000, 555, 4, 3), (50000, 12345, 6, 2)],
)
def test_differential_cert_accepts(tau, rtilde, s, p):
    out = subprocess.run(
        [str(RUST_BIN), "cert", str(tau), str(rtilde), str(s), str(p)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert out == "1"
    assert so.verify_witness(s, p, so.certificate_witness(tau, rtilde, s, p))
