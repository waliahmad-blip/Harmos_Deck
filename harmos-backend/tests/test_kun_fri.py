"""Tests for the KUN FRI commitment layer (rec 7).

Unit + property + differential. The differential compares complete
transcripts (roots, final values, query indices) between Python and Rust,
and accept/reject decisions under tampering.
"""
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
    for p in _SRC.rglob("fri.py"):
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[p.stem] = mod
        spec.loader.exec_module(mod)
        if hasattr(mod, "prove"):
            return mod
    raise ImportError("fri module not found under src/")


fri = _load_py()


def _rust_bin():
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / "kun_fri"
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


RUST_BIN = _rust_bin()
needs_rust = pytest.mark.skipif(
    RUST_BIN is None, reason="kun_fri binary not built"
)


# ---------- unit ----------
def test_domain_generator_order():
    dom = fri.domain(16)
    assert dom[0] == 1
    assert dom[8] == fri.FP - 1
    assert fri.fp_pow(dom[1], 16) == 1


def test_field_roundtrip():
    a, b = 123456789, 987654321
    prod = fri.fp_mul(a, b)
    assert fri.fp_mul(prod, fri.fp_inv(b)) == a


def test_merkle_tamper_detected():
    leaves = [fri.leaf_hash(v) for v in range(8)]
    root = fri.merkle_root(leaves)
    path = fri.merkle_path(leaves, 3)
    assert fri.merkle_verify(root, leaves[3], 3, path, 8)
    assert not fri.merkle_verify(root, fri.leaf_hash(999), 3, path, 8)


def test_fri_accepts_valid_proof():
    evals = fri.poly_evals([1, 2, 3, 4, 5, 6, 7, 8], 16)
    proof = fri.prove(evals, 8)
    assert fri.verify(proof)


def test_fri_deterministic():
    evals = fri.poly_evals([3, 1, 4, 1, 5, 9, 2, 6], 16)
    p1 = fri.prove(evals, 8)
    p2 = fri.prove(evals, 8)
    assert p1 == p2


def test_fri_tampered_query_value_rejected():
    evals = fri.poly_evals([1, 2, 3, 4, 5, 6, 7, 8], 16)
    proof = fri.prove(evals, 8)
    qr = proof.queries[0][0]
    tampered = fri.FriProof(
        n0=proof.n0,
        roots=proof.roots,
        final_values=proof.final_values,
        queries=[
            [fri.QueryRound(qr.idx, qr.idx2, (qr.v1 + 1) % fri.FP, qr.v2, qr.path1, qr.path2)]
            + proof.queries[0][1:]
        ] + proof.queries[1:],
    )
    assert not fri.verify(tampered)


def test_fri_tampered_final_rejected():
    evals = fri.poly_evals([1, 2, 3, 4, 5, 6, 7, 8], 16)
    proof = fri.prove(evals, 8)
    tampered = fri.FriProof(
        n0=proof.n0,
        roots=proof.roots,
        final_values=[(proof.final_values[0] + 1) % fri.FP, proof.final_values[1]],
        queries=proof.queries,
    )
    assert not fri.verify(tampered)


def test_fri_n2_trivial():
    proof = fri.prove([7, 42], 4)
    assert proof.roots == []
    assert proof.final_values == [7, 42]
    assert fri.verify(proof)


def test_fri_bad_params_rejected():
    with pytest.raises(ValueError):
        fri.prove([1, 2, 3], 4)
    with pytest.raises(ValueError):
        fri.prove([1, 2], 0)
    with pytest.raises(ValueError):
        fri.prove([fri.FP, 2], 4)


# ---------- properties ----------
@st.composite
def eval_sets(draw):
    n = draw(st.sampled_from([4, 8, 16]))
    coeffs = draw(
        st.lists(st.integers(min_value=0, max_value=fri.FP - 1), min_size=1, max_size=n)
    )
    return n, coeffs


@given(eval_sets())
@settings(max_examples=40, deadline=None)
def test_property_valid_proof_accepts(case):
    n, coeffs = case
    evals = fri.poly_evals(coeffs, n)
    assert fri.verify(fri.prove(evals, 4))


@given(eval_sets())
@settings(max_examples=40, deadline=None)
def test_property_deterministic_transcript(case):
    n, coeffs = case
    evals = fri.poly_evals(coeffs, n)
    assert fri.prove(evals, 4) == fri.prove(evals, 4)


# ---------- differential ----------
DIFF_CASES = [(8, 8), (16, 8), (32, 12), (64, 16), (256, 16)]


def _run(*args):
    return subprocess.run(
        [str(RUST_BIN)] + [str(a) for a in args],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


@needs_rust
@pytest.mark.parametrize("n,q", DIFF_CASES)
def test_differential_transcript(n, q):
    evals = fri.poly_evals(list(range(1, n + 1)), n)
    out = _run("roots", n, q, *evals)
    roots_part, finals_part, idxs_part = out.split(" | ")
    rust_roots = roots_part.split(",") if roots_part else []
    rust_finals = [int(x) for x in finals_part.split()]
    rust_idxs = [int(x) for x in idxs_part.split(",") if x]

    proof = fri.prove(evals, q)
    py_roots = [r.hex() for r in proof.roots]
    assert rust_roots == py_roots, f"N={n}: roots differ"
    assert rust_finals == proof.final_values, f"N={n}: finals differ"
    assert rust_idxs == [c[0].idx for c in proof.queries], f"N={n}: indices differ"


@needs_rust
@pytest.mark.parametrize("n,q", [(16, 8), (64, 16)])
def test_differential_accept(n, q):
    evals = fri.poly_evals(list(range(1, n + 1)), n)
    assert _run("accept", n, q, *evals) == "1"
    assert fri.verify(fri.prove(evals, q))


@needs_rust
@pytest.mark.parametrize("n,q", [(16, 8), (64, 16)])
def test_differential_tamper_query(n, q):
    evals = fri.poly_evals(list(range(1, n + 1)), n)
    proof = fri.prove(evals, q)
    qr = proof.queries[0][0]
    newval = (qr.v1 + 1) % fri.FP
    rust = _run("tamperq", n, q, 0, 1, newval, *evals)
    assert rust == "0"
    tampered = fri.FriProof(
        n0=proof.n0, roots=proof.roots, final_values=proof.final_values,
        queries=[
            [fri.QueryRound(qr.idx, qr.idx2, newval, qr.v2, qr.path1, qr.path2)]
            + proof.queries[0][1:]
        ] + proof.queries[1:],
    )
    assert not fri.verify(tampered)


@needs_rust
@pytest.mark.parametrize("n,q", [(16, 8), (64, 16)])
def test_differential_tamper_final(n, q):
    evals = fri.poly_evals(list(range(1, n + 1)), n)
    proof = fri.prove(evals, q)
    newval = (proof.final_values[0] + 1) % fri.FP
    rust = _run("tamperf", n, q, 0, newval, *evals)
    assert rust == "0"
    tampered = fri.FriProof(
        n0=proof.n0, roots=proof.roots,
        final_values=[newval, proof.final_values[1]],
        queries=proof.queries,
    )
    assert not fri.verify(tampered)
