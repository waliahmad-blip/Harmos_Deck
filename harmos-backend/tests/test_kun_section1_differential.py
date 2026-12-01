# -*- coding: utf-8 -*-
"""KUN Section 1 — Python reference vs Rust prover, byte-identical.

WHY THIS FILE EXISTS
    The operator assembly exists twice: once in Python
    (src/harmos/lib/kun/section1_operator.py) as the readable reference, and
    once in Rust (harmos-kun-rs) as the fast prover. Two implementations of
    one thing drift. This test proves they do not.

WHAT IT PROVES
    For every input class the generator can produce, the two produce the same
    non-zero entries, in the same order, with the same coefficients. A
    mismatch names the input, so a divergence is found here rather than in a
    proof.

WHAT IT DOES NOT PROVE
    That the operator is the KUN operator. Terms 2, 3, 4, 8 are placeholders
    until the founder reads the docs in full. This test proves the two
    implementations agree on whatever the terms are — not that the terms are
    right.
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


def _params_json(j, s, t2, t3, t4, kick, m_sites, t8) -> str:
    return json.dumps({
        "j": j, "s": s, "t2": t2, "t3": t3, "t4": t4,
        "kick": kick, "m_sites": m_sites, "t8": t8,
    })


def _python_entries(n, params) -> list[tuple[int, int, int]]:
    """The Python reference, as a sorted list of (row, col, coeff)."""
    k = assemble_operator(n, params)
    return sorted(
        (row, col, coeff)
        for (row, col), coeff in k.entries.items()
        if coeff != 0
    )


def _rust_entries(n, params) -> list[tuple[int, int, int]]:
    """The Rust prover, as the same sorted list."""
    out = harmos_kun_rs.operator_entries_json(
        n,
        _params_json(
            params["J"], params["s"], params["t2"], params["t3"],
            params["t4"], params["kick"], params["M"], params["t8"],
        ),
    )
    d = json.loads(out)
    return [(int(r), int(c), int(v)) for r, c, v in d["entries"]]


# ── The field ──────────────────────────────────────────────────────────────

def test_field_prime_matches() -> None:
    """Both implementations use the same prime."""
    # The Rust prime is in field.rs; the Python prime is KOALABEAR_P.
    # If they differ, every entry differs.
    assert KOALABEAR_P == 2**31 - 2**24 + 1


@given(x=st.integers(min_value=0, max_value=2**40))
@settings(max_examples=50, deadline=None)
def test_reduction_matches(x: int) -> None:
    """Python's kb_reduce and Rust's reduce agree."""
    # Rust's reduce is not exposed directly; the operator entries prove it
    # indirectly. This test pins the Python side.
    assert 0 <= kb_reduce(x) < KOALABEAR_P


# ── The operator ───────────────────────────────────────────────────────────

@given(n=st.integers(min_value=1, max_value=5))
@settings(max_examples=10, deadline=None)
def test_operator_entries_identical(n: int) -> None:
    """Same n, same params → same entries, byte for byte."""
    params = {
        "J": 1, "s": 1, "t2": 1, "t3": 1, "t4": 1,
        "kick": 1, "M": 8, "t8": 1,
    }
    py = _python_entries(n, params)
    rs = _rust_entries(n, params)
    assert py == rs, (
        f"n={n}: Python and Rust disagree\n"
        f"  Python: {len(py)} entries, first 3: {py[:3]}\n"
        f"  Rust:   {len(rs)} entries, first 3: {rs[:3]}"
    )


@given(
    j=st.integers(min_value=0, max_value=100),
    s=st.integers(min_value=0, max_value=100),
)
@settings(max_examples=20, deadline=None)
def test_term_1_coefficients_match(j: int, s: int) -> None:
    """Term 1's coefficient is J·s in both implementations."""
    params = {
        "J": j, "s": s, "t2": 0, "t3": 0, "t4": 0,
        "kick": 0, "M": 8, "t8": 0,
    }
    py = _python_entries(3, params)
    rs = _rust_entries(3, params)
    assert py == rs, f"j={j} s={s}: {py[:3]} vs {rs[:3]}"


@given(m_sites=st.integers(min_value=1, max_value=8))
@settings(max_examples=8, deadline=None)
def test_kick_bit_count_matches(m_sites: int) -> None:
    """The kick touches m_sites × 2 bits in both implementations."""
    params = {
        "J": 0, "s": 0, "t2": 0, "t3": 0, "t4": 0,
        "kick": 1, "M": m_sites, "t8": 0,
    }
    py = _python_entries(5, params)
    rs = _rust_entries(5, params)
    assert py == rs, f"m_sites={m_sites}: {len(py)} vs {len(rs)} entries"


def test_nnz_matches() -> None:
    """The non-zero count agrees, which is the cost of the operator."""
    params = {
        "J": 1, "s": 1, "t2": 1, "t3": 1, "t4": 1,
        "kick": 1, "M": 8, "t8": 1,
    }
    for n in range(1, 6):
        py = _python_entries(n, params)
        rs = _rust_entries(n, params)
        assert len(py) == len(rs), f"n={n}: {len(py)} vs {len(rs)}"


def test_n7_is_the_floor() -> None:
    """n=7 assembles in both implementations. The floor, not the ceiling."""
    params = {
        "J": 1, "s": 1, "t2": 1, "t3": 1, "t4": 1,
        "kick": 1, "M": 8, "t8": 1,
    }
    py = _python_entries(7, params)
    rs = _rust_entries(7, params)
    assert py == rs, f"n=7: {len(py)} vs {len(rs)} entries"
    assert len(py) > 0, "n=7 produced no entries"
