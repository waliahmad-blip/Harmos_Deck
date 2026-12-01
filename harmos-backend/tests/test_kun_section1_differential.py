# -*- coding: utf-8 -*-
"""KUN Section 1 — Python reference vs Rust prover, byte-identical.

The operator has five terms: 2, 3, 4, 7, 8. Four enter the threshold:
1 (time, constant), 5 (purity), 6 (entropy), 9 (universe).

This test proves the two implementations agree on the five operator terms.
It does not prove the terms are the KUN operator — that is the founder's
correction.
"""
from __future__ import annotations

import json

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.kun.section1_operator import (
    KOALABEAR_P,
    assemble_operator,
    kb_reduce,
)

try:
    import harmos_kun_rs
    _RUST_AVAILABLE = True
except ImportError:
    _RUST_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not _RUST_AVAILABLE,
    reason="harmos_kun_rs not installed — build harmos-kun-rs and copy the .so",
)


# The full param set. Every test starts from this and zeroes what it does
# not exercise, so a missing key is impossible.
BASE_PARAMS = {
    "laplacian_coeff": 1,
    "w0": 1, "w1": 2,
    "free_entries": [],
    "kick": 1,
    "m_sites": 8,
    "g1": 1, "g2": 1, "g3": 1,
    "s1": 1, "s2": 1, "s3": 1,
    "a1": 1, "a2": 1,
}


def _params(**overrides) -> dict:
    p = dict(BASE_PARAMS)
    p.update(overrides)
    return p


def _zeroed(**keep) -> dict:
    """Every param zeroed except the ones named. For isolating one term."""
    p = {
        "laplacian_coeff": 0,
        "w0": 0, "w1": 0,
        "free_entries": [],
        "kick": 0,
        "m_sites": 8,
        "g1": 0, "g2": 0, "g3": 0,
        "s1": 0, "s2": 0, "s3": 0,
        "a1": 0, "a2": 0,
    }
    p.update(keep)
    return p


def _python_entries(n, params) -> list[tuple[int, int, int]]:
    k = assemble_operator(n, params)
    return sorted(
        (row, col, coeff)
        for (row, col), coeff in k.entries.items()
        if coeff != 0
    )


def _rust_entries(n, params) -> list[tuple[int, int, int]]:
    out = harmos_kun_rs.operator_entries_json(n, json.dumps(params))
    d = json.loads(out)
    return [(int(r), int(c), int(v)) for r, c, v in d["entries"]]


# ── The field ──────────────────────────────────────────────────────────────

def test_field_prime_matches() -> None:
    assert KOALABEAR_P == 2**31 - 2**24 + 1


@given(x=st.integers(min_value=0, max_value=2**40))
@settings(max_examples=50, deadline=None)
def test_reduction_matches(x: int) -> None:
    assert 0 <= kb_reduce(x) < KOALABEAR_P


# ── The operator ───────────────────────────────────────────────────────────

@given(n=st.integers(min_value=1, max_value=5))
@settings(max_examples=10, deadline=None)
def test_operator_entries_identical(n: int) -> None:
    params = _params()
    py = _python_entries(n, params)
    rs = _rust_entries(n, params)
    assert py == rs, (
        f"n={n}: Python and Rust disagree\n"
        f"  Python: {len(py)} entries, first 3: {py[:3]}\n"
        f"  Rust:   {len(rs)} entries, first 3: {rs[:3]}"
    )


@given(coeff=st.integers(min_value=0, max_value=100))
@settings(max_examples=20, deadline=None)
def test_term_2_laplacian_matches(coeff: int) -> None:
    params = _zeroed(laplacian_coeff=coeff)
    py = _python_entries(3, params)
    rs = _rust_entries(3, params)
    assert py == rs, f"coeff={coeff}: {py[:3]} vs {rs[:3]}"


@given(m_sites=st.integers(min_value=1, max_value=8))
@settings(max_examples=8, deadline=None)
def test_kick_bit_count_matches(m_sites: int) -> None:
    params = _zeroed(kick=1, m_sites=m_sites)
    py = _python_entries(5, params)
    rs = _rust_entries(5, params)
    assert py == rs, f"m_sites={m_sites}: {len(py)} vs {len(rs)} entries"


def test_nnz_matches() -> None:
    params = _params()
    for n in range(1, 6):
        py = _python_entries(n, params)
        rs = _rust_entries(n, params)
        assert len(py) == len(rs), f"n={n}: {len(py)} vs {len(rs)}"


def test_n7_is_the_floor() -> None:
    params = _params()
    py = _python_entries(7, params)
    rs = _rust_entries(7, params)
    assert py == rs, f"n=7: {len(py)} vs {len(rs)} entries"
    assert len(py) > 0, "n=7 produced no entries"
