"""Tests for the KUN cross-field differential (test 14)."""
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
    for p in _SRC.rglob("*cross_field*.py"):
        if p.suffix != ".py":
            continue
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "cross_field_check"):
            return mod
    raise ImportError("cross_field module not found under src/")


cf = _load_py()


def _rust_bin():
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / "kun_cross_field"
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


RUST_BIN = _rust_bin()
needs_rust = pytest.mark.skipif(
    RUST_BIN is None, reason="kun_cross_field binary not built"
)


# ---------- unit ----------
def test_field_constants():
    assert cf.KOALABEAR_P == 2130706433
    assert cf.MERSENNE31_P == 2147483647
    assert cf.SAFE_BOUND == cf.KOALABEAR_P


def test_add_mul_roundtrip_both_fields():
    for p in (cf.KOALABEAR_P, cf.MERSENNE31_P):
        a, b = 123456789, 987654321
        prod = cf.f_mul(a, b, p)
        assert cf.f_mul(prod, cf.f_inv(b, p), p) == a


def test_golden_vector_agrees():
    r = cf.golden_vector()
    assert r.in_safe_range
    assert r.agree
    assert r.provenance_ok
    assert r.koalabear == r.mersenne31
    assert r.exact == 6823


def test_large_inputs_diverge_but_provenance_holds():
    r = cf.cross_field_check([30000], [30000])
    assert not r.in_safe_range
    assert r.koalabear == r.exact % cf.KOALABEAR_P
    assert r.mersenne31 == r.exact % cf.MERSENNE31_P
    assert r.provenance_ok


def test_length_mismatch_rejected():
    with pytest.raises(ValueError):
        cf.golden_kernel_exact([1, 2], [1])
    with pytest.raises(ValueError):
        cf.golden_kernel_field([1, 2], [1], cf.KOALABEAR_P)


def test_empty_kernel_rejected():
    with pytest.raises(ValueError):
        cf.golden_kernel_exact([], [])


def test_unknown_field_rejected():
    with pytest.raises(ValueError):
        cf.f_add(1, 2, 97)


def test_negative_weights_reduce_differently_but_provenance_holds():
    # Outside the agreement theorem's scope: residues differ by design.
    r = cf.cross_field_check([-3], [4])
    assert not r.in_safe_range
    assert not r.agree
    assert r.exact == -48
    assert r.provenance_ok


# ---------- properties ----------
@given(
    st.lists(st.integers(min_value=-50, max_value=50), min_size=1, max_size=12),
    st.lists(st.integers(min_value=-50, max_value=50), min_size=1, max_size=12),
)
@settings(max_examples=200, deadline=None)
def test_property_small_inputs_agree(ws, xs):
    if len(ws) != len(xs):
        return
    r = cf.cross_field_check(ws, xs)
    if r.in_safe_range:
        assert r.agree
    assert r.provenance_ok


@given(
    st.lists(st.integers(min_value=1, max_value=100000), min_size=1, max_size=6),
    st.lists(st.integers(min_value=1, max_value=100000), min_size=1, max_size=6),
)
@settings(max_examples=100, deadline=None)
def test_property_provenance_always_holds(ws, xs):
    if len(ws) != len(xs):
        return
    r = cf.cross_field_check(ws, xs)
    assert r.koalabear == r.exact % cf.KOALABEAR_P
    assert r.mersenne31 == r.exact % cf.MERSENNE31_P


# ---------- differential ----------
def _run(*args):
    return subprocess.run(
        [str(RUST_BIN)] + [str(a) for a in args],
        capture_output=True, text=True, check=True,
    ).stdout.split()


def _parse(out):
    return {
        "exact": int(out[0]),
        "kb": int(out[1]),
        "m31": int(out[2]),
        "in_range": out[3] == "1",
        "agree": out[4] == "1",
        "prov": out[5] == "1",
    }


@needs_rust
def test_differential_golden_vector():
    rust = _parse(_run("golden"))
    py = cf.golden_vector()
    assert rust["exact"] == py.exact
    assert rust["kb"] == py.koalabear
    assert rust["m31"] == py.mersenne31
    assert rust["agree"] == py.agree
    assert rust["prov"] == py.provenance_ok


@needs_rust
@pytest.mark.parametrize(
    "ws,xs",
    [
        ([1, 2, 3], [4, 5, 6]),
        ([7], [11]),
        ([-3, 12], [4, 9]),
        ([100, 200, 300, 400], [13, 17, 19, 23]),
        ([30000], [30000]),  # above SAFE_BOUND — provenance path
    ],
)
def test_differential_check(ws, xs):
    rust = _parse(_run("check", *ws, "--", *xs))
    py = cf.cross_field_check(ws, xs)
    assert rust["exact"] == py.exact
    assert rust["kb"] == py.koalabear
    assert rust["m31"] == py.mersenne31
    assert rust["in_range"] == py.in_safe_range
    assert rust["agree"] == py.agree
    assert rust["prov"] == py.provenance_ok
