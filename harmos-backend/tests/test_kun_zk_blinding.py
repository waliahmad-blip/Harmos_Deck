"""Tests for the KUN ZK blinding layer (A6)."""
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
    for p in _SRC.rglob("*zk_blinding*.py"):
        if p.suffix != ".py":
            continue
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "split"):
            return mod
    raise ImportError("zk_blinding module not found under src/")


zk = _load_py()


def _rust_bin():
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / "kun_zk_blinding"
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


RUST_BIN = _rust_bin()
needs_rust = pytest.mark.skipif(
    RUST_BIN is None, reason="kun_zk_blinding binary not built"
)


# ---------- unit ----------
def test_split_reconstructs_exactly():
    for v in (0, 1, 42, 1 << 100, -(1 << 100), -7):
        s1, s2 = zk.split(v)
        assert zk.reconstruct(s1, s2) == v


def test_shares_sum_to_value():
    s1, s2 = zk.split(123456789)
    assert s1.value + s2.value == 123456789


def test_same_index_rejected():
    s = zk.Share(index=0, value=1)
    with pytest.raises(ValueError):
        zk.reconstruct(s, s)


def test_bound_enforced():
    with pytest.raises(ValueError):
        zk.split(zk.FIELD_BOUND)
    with pytest.raises(ValueError):
        zk.split(-zk.FIELD_BOUND)


def test_vector_round_trip():
    vals = [0, 5, -3, 1 << 50]
    sh1, sh2 = zk.split_vector(vals)
    assert zk.reconstruct_vector(sh1, sh2) == vals


def test_vector_length_mismatch_rejected():
    sh1, sh2 = zk.split_vector([1, 2, 3])
    with pytest.raises(ValueError):
        zk.reconstruct_vector(sh1[:2], sh2)


def test_challenges_distinct_per_counter():
    c0 = zk.derive_challenge(b"circuit", b"nonce", 0)
    c1 = zk.derive_challenge(b"circuit", b"nonce", 1)
    assert c0 != c1


def test_challenges_distinct_per_nonce():
    a = zk.derive_challenge(b"circuit", b"nonce-a", 0)
    b = zk.derive_challenge(b"circuit", b"nonce-b", 0)
    assert a != b


def test_empty_prefix_rejected():
    with pytest.raises(ValueError):
        zk.derive_challenge(b"", b"nonce", 0)
    with pytest.raises(ValueError):
        zk.derive_challenge(b"circuit", b"", 0)


def test_stream_count_enforced():
    with pytest.raises(ValueError):
        zk.derive_challenge_stream(b"c", b"n", 0)
    assert len(zk.derive_challenge_stream(b"c", b"n", 4)) == 4


def test_gate_open_returns_operands():
    a = zk.split(30)
    b = zk.split(7)
    ch = zk.derive_challenge(b"gates", b"n", 0)
    va, vb = zk.blind_open_gate(0, a, b, ch)
    assert va * vb == 210


def test_commitment_binding_differs_by_challenge():
    sh1, sh2 = zk.split_vector([1, 2, 3])
    c1 = zk.derive_challenge(b"c", b"n1", 0)
    c2 = zk.derive_challenge(b"c", b"n2", 0)
    assert zk.commitment_digest(sh1, c1) != zk.commitment_digest(sh1, c2)


# ---------- properties ----------
@given(st.integers(min_value=-(1 << 100), max_value=1 << 100))
@settings(max_examples=200, deadline=None)
def test_property_split_always_reconstructs(v):
    s1, s2 = zk.split(v)
    assert zk.reconstruct(s1, s2) == v


@given(st.integers(min_value=0, max_value=1000))
@settings(max_examples=100, deadline=None)
def test_property_share_uniformity_spread(v):
    if v < 10:
        return
    seen = set()
    for _ in range(100):
        s1, _ = zk.split(v)
        seen.add(s1.value)
    assert len(seen) >= min(8, v), "share-0 spread too narrow"


# ---------- differential ----------
@needs_rust
def test_differential_sum():
    for v, seed in ((0, 1), (42, 2), (1 << 50, 3), (-7, 4), (1 << 100, 5)):
        out = subprocess.run(
            [str(RUST_BIN), "sum", str(v), str(seed)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        assert int(out) == v, f"v={v} seed={seed}"


@needs_rust
def test_differential_split_sums():
    for v, seed in ((0, 1), (42, 2), (999, 3), (-13, 4)):
        out = subprocess.run(
            [str(RUST_BIN), "split", str(v), str(seed)],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        s1, s2 = int(out[0]), int(out[1])
        assert s1 + s2 == v, f"v={v} seed={seed}"


@needs_rust
def test_differential_challenge_distinctness():
    # Both languages must produce DISTINCT challenges per counter —
    # the derivation property, not the digest bytes (hashes differ by design).
    outs = set()
    for ctr in range(5):
        out = subprocess.run(
            [str(RUST_BIN), "challenge", str(ctr)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        outs.add(out)
    assert len(outs) == 5
    py_outs = {zk.derive_challenge(b"kun-zk-transcript", b"session", c) for c in range(5)}
    assert len(py_outs) == 5
