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


# ---------- persistent full-proof and adversarial differential ----------
import copy as _copy
import dataclasses as _dataclasses
import json as _json
import random as _random


def _proof_dict(proof):
    return {
        "n0": proof.n0,
        "roots": [r.hex() for r in proof.roots],
        "final_values": list(proof.final_values),
        "queries": [[
            {
                "idx": r.idx,
                "idx2": r.idx2,
                "v1": r.v1,
                "v2": r.v2,
                "path1": [x.hex() for x in r.path1],
                "path2": [x.hex() for x in r.path2],
            }
            for r in query
        ] for query in proof.queries],
        "accept": fri.verify(proof),
    }


def _first_diff(a, b, path="$"):
    if type(a) is not type(b):
        return f"{path}: Rust type {type(a)} != Python type {type(b)}"
    if isinstance(a, dict):
        if a.keys() != b.keys():
            return f"{path}: dictionary keys differ"
        for key in a:
            diff = _first_diff(a[key], b[key], f"{path}.{key}")
            if diff:
                return diff
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: Rust length {len(a)} != Python length {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            diff = _first_diff(x, y, f"{path}[{i}]")
            if diff:
                return diff
        return None
    if a != b:
        return f"{path}: Rust={a!r} Python={b!r}"
    return None


FULL_DIFF_CASES = [(2, 4), (4, 4)] + DIFF_CASES


@needs_rust
@pytest.mark.parametrize("n,q", FULL_DIFF_CASES)
def test_full_proof_object_differential(n, q):
    evals = fri.poly_evals(list(range(1, n + 1)), n)
    rust = _json.loads(_run("full", n, q, *evals))
    python = _proof_dict(fri.prove(evals, q))
    diff = _first_diff(rust, python)
    assert diff is None, f"N={n} Q={q}: {diff}"


@needs_rust
def test_seeded_full_proof_differential():
    cases = int(os.getenv("KUN_FRI_RANDOM_CASES", "128"))
    seed = int(os.getenv("KUN_FRI_SEED", "20261217"))
    if cases < 1:
        raise ValueError("KUN_FRI_RANDOM_CASES must be >= 1")

    rng = _random.Random(seed)
    sizes = (2, 4, 8, 16, 32, 64, 128, 256)

    for case_index in range(cases):
        n = rng.choice(sizes)
        q = rng.randint(1, 32)
        coeffs = [
            rng.randrange(fri.FP)
            for _ in range(rng.randint(1, n))
        ]
        evals = fri.poly_evals(coeffs, n)
        rust = _json.loads(_run("full", n, q, *evals))
        python = _proof_dict(fri.prove(evals, q))
        diff = _first_diff(rust, python)
        assert diff is None, (
            f"seed={seed} case={case_index} N={n} Q={q} "
            f"coeffs={coeffs!r}: {diff}"
        )

    print(f"SEEDED_FULL_PROOF_PARITY=PASS CASES={cases} SEED={seed}")


def _flip_first_byte(value):
    return bytes([value[0] ^ 1]) + value[1:]


def _python_mutation(proof, mutation):
    p = _copy.deepcopy(proof)

    if mutation == "root-byte":
        p.roots[0] = _flip_first_byte(p.roots[0])
    elif mutation == "final-value":
        p.final_values[0] = (p.final_values[0] + 1) % fri.FP
    elif mutation == "final-noncanonical":
        p.final_values[0] = fri.FP
    elif mutation == "query-index":
        qr = p.queries[0][0]
        p.queries[0][0] = _dataclasses.replace(
            qr, idx=(qr.idx + 1) % p.n0
        )
    elif mutation == "query-pair":
        qr = p.queries[0][0]
        p.queries[0][0] = _dataclasses.replace(
            qr, idx2=(qr.idx2 + 1) % p.n0
        )
    elif mutation == "query-v1":
        qr = p.queries[0][0]
        p.queries[0][0] = _dataclasses.replace(
            qr, v1=(qr.v1 + 1) % fri.FP
        )
    elif mutation == "query-v2":
        qr = p.queries[0][0]
        p.queries[0][0] = _dataclasses.replace(
            qr, v2=(qr.v2 + 1) % fri.FP
        )
    elif mutation == "query-v1-noncanonical":
        p.queries[0][0] = _dataclasses.replace(
            p.queries[0][0], v1=fri.FP
        )
    elif mutation == "path1-byte":
        p.queries[0][0].path1[0] = _flip_first_byte(
            p.queries[0][0].path1[0]
        )
    elif mutation == "path2-byte":
        p.queries[0][0].path2[0] = _flip_first_byte(
            p.queries[0][0].path2[0]
        )
    elif mutation == "path1-truncate":
        p.queries[0][0].path1.pop()
    elif mutation == "path2-truncate":
        p.queries[0][0].path2.pop()
    elif mutation == "path1-extend":
        p.queries[0][0].path1.append(bytes(64))
    elif mutation == "path2-extend":
        p.queries[0][0].path2.append(bytes(64))
    elif mutation == "drop-query":
        p.queries.pop(0)
    elif mutation == "duplicate-query":
        p.queries.append(_copy.deepcopy(p.queries[0]))
    elif mutation == "drop-round":
        p.queries[0].pop(0)
    elif mutation == "duplicate-round":
        p.queries[0].append(_copy.deepcopy(p.queries[0][0]))
    elif mutation == "empty-queries":
        p.queries.clear()
    elif mutation == "drop-root":
        p.roots.pop(0)
    elif mutation == "duplicate-root":
        p.roots.append(p.roots[0])
    elif mutation == "n0-double":
        p = _dataclasses.replace(p, n0=p.n0 * 2)
    elif mutation == "n0-half":
        p = _dataclasses.replace(p, n0=p.n0 // 2)
    elif mutation == "n0-invalid":
        p = _dataclasses.replace(p, n0=3)
    else:
        raise ValueError(f"unknown mutation: {mutation}")

    return p


MUTATIONS = (
    "root-byte",
    "final-value",
    "final-noncanonical",
    "query-index",
    "query-pair",
    "query-v1",
    "query-v2",
    "query-v1-noncanonical",
    "path1-byte",
    "path2-byte",
    "path1-truncate",
    "path2-truncate",
    "path1-extend",
    "path2-extend",
    "drop-query",
    "duplicate-query",
    "drop-round",
    "duplicate-round",
    "empty-queries",
    "drop-root",
    "duplicate-root",
    "n0-double",
    "n0-half",
    "n0-invalid",
)


@needs_rust
@pytest.mark.parametrize("n,q", [(16, 8), (64, 16)])
@pytest.mark.parametrize("mutation", MUTATIONS)
def test_differential_malformed_proofs(n, q, mutation):
    evals = fri.poly_evals(list(range(1, n + 1)), n)
    proof = fri.prove(evals, q)
    mutated = _python_mutation(proof, mutation)

    rust = _run("mutate", n, q, mutation, *evals)
    assert rust == "0", f"Rust accepted {mutation} at N={n}"

    try:
        accepted = fri.verify(mutated)
    except Exception:
        accepted = False
    assert not accepted, f"Python accepted {mutation} at N={n}"


@pytest.mark.parametrize("final_values", [[], [1], [1, 2, 3]])
def test_python_final_arity_rejected(final_values):
    evals = fri.poly_evals(list(range(1, 17)), 16)
    proof = fri.prove(evals, 8)
    malformed = _dataclasses.replace(proof, final_values=final_values)
    assert not fri.verify(malformed)


# --- KUN-FL L2b-2: pin this file to the BASE-FIELD legacy entry points ---
# kun_fl_install.ON is now True, so the shipped names route to the LIFTED path.
# These files characterise BASE-FIELD semantics; each is pinned to the *_legacy
# twin on every object the file actually binds.
import sys as _l2_sys
import pytest as _l2_pytest


def _l2b2_targets():
    _g = globals()
    _c = [_l2_sys.modules.get("harmos.lib.kun.fri")]
    for _n in ("fri", "_fri", "F", "module"):
        _c.append(_g.get(_n))
    _ld = _g.get("_load_py")
    if callable(_ld):
        try:
            _c.append(_ld())
        except Exception:
            pass
    for _o in list(_g.values()):
        if hasattr(_o, "prove_legacy") and hasattr(_o, "verify_legacy"):
            _c.append(_o)
    _seen, _out = set(), []
    for _o in _c:
        if _o is None or id(_o) in _seen:
            continue
        if hasattr(_o, "prove_legacy") and hasattr(_o, "verify_legacy"):
            _seen.add(id(_o))
            _out.append(_o)
    return _out


@_l2_pytest.fixture(autouse=True)
def _l2b2_pin_base_field_legacy(monkeypatch):
    for _o in _l2b2_targets():
        for _b in ("prove", "verify", "prove_deep", "verify_deep"):
            _leg = getattr(_o, _b + "_legacy", None)
            if _leg is not None:
                monkeypatch.setattr(_o, _b, _leg, raising=False)
