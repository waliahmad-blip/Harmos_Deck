# -*- coding: utf-8 -*-
"""KUN Section 5 — range discipline, Python reference vs Rust prover.

The limb decomposition, the range check, and the reduction proof must agree
between the two implementations.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

try:
    import harmos_kun_rs
    _RUST = True
except ImportError:
    _RUST = False

from harmos.lib.kun.section1_operator import KOALABEAR_P
from harmos.lib.kun.section5_range import (
    LIMB_BITS,
    LIMBS_PER_VALUE,
    check_all_in_range,
    limb_decompose,
    limb_in_range,
    limb_recompose,
    prove_reduction,
    prove_reduction_holds,
    range_check,
)


# ── Limb decomposition ───────────────────────────────────────────────────

@given(value=st.integers(min_value=0, max_value=2**31 - 1))
@settings(max_examples=30, deadline=None)
def test_limb_roundtrip(value: int) -> None:
    """Decompose then recompose gives the original."""
    limbs = limb_decompose(value)
    assert limb_recompose(limbs) == value


@given(value=st.integers(min_value=0, max_value=2**31 - 1))
@settings(max_examples=30, deadline=None)
def test_every_limb_is_in_range(value: int) -> None:
    """Every limb is in [0, 2^16)."""
    limbs = limb_decompose(value)
    for limb in limbs:
        assert limb_in_range(limb), f"limb {limb} is out of range"


def test_limb_count_is_two() -> None:
    """A 31-bit value needs 2 limbs."""
    assert LIMBS_PER_VALUE == 2
    assert LIMB_BITS == 16


# ── Range check ──────────────────────────────────────────────────────────

@given(value=st.integers(min_value=0, max_value=2**31 - 1))
@settings(max_examples=30, deadline=None)
def test_value_below_2_31_fits(value: int) -> None:
    ok, _ = range_check(value)
    assert ok, f"value {value} should fit"


def test_value_at_2_31_does_not_fit() -> None:
    ok, _ = range_check(2**31)
    assert not ok


def test_value_at_2_31_minus_1_fits() -> None:
    ok, _ = range_check(2**31 - 1)
    assert ok


def test_negative_value_does_not_fit() -> None:
    ok, _ = range_check(-1)
    assert not ok


# ── Reduction proof ──────────────────────────────────────────────────────

@given(
    a=st.integers(min_value=0, max_value=2**31 - 1),
    b=st.integers(min_value=0, max_value=2**31 - 1),
)
@settings(max_examples=20, deadline=None)
def test_reduction_holds_for_any_product(a: int, b: int) -> None:
    """product = quotient · modulus + remainder, always."""
    product = a * b
    q, r = prove_reduction(product)
    assert prove_reduction_holds(product, q, r)


@given(
    a=st.integers(min_value=1, max_value=2**31 - 1),
    b=st.integers(min_value=1, max_value=2**31 - 1),
)
@settings(max_examples=20, deadline=None)
def test_wrong_quotient_fails(a: int, b: int) -> None:
    """A wrong quotient breaks the identity."""
    product = a * b
    q, r = prove_reduction(product)
    assert not prove_reduction_holds(product, q + 1, r)


def test_remainder_at_modulus_fails() -> None:
    """A remainder equal to the modulus is out of range."""
    product = 1_000_000 * 1_000_000
    q, _ = prove_reduction(product)
    assert not prove_reduction_holds(product, q, KOALABEAR_P)


# ── The full check ───────────────────────────────────────────────────────

def test_check_all_in_range_accepts_valid() -> None:
    ok, failures = check_all_in_range([0, 1, 1000, 2**31 - 1])
    assert ok
    assert failures == []


def test_check_all_in_range_rejects_invalid() -> None:
    ok, failures = check_all_in_range([0, 2**31, 1000])
    assert not ok
    assert len(failures) == 1
    assert "2^31" in failures[0]

# ── The real differential: Python vs Rust ────────────────────────────────

@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_range_check_matches_rust() -> None:
    """Python and Rust agree on what fits."""
    import json
    for value in [0, 1, 12345, 2**31 - 1, 2**31]:
        py_ok, _ = range_check(value)
        rs_json = harmos_kun_rs.range_check_json(value, 31)
        rs = json.loads(rs_json)
        assert py_ok == rs["ok"], f"value {value}: py={py_ok} rs={rs['ok']}"


@pytest.mark.skipif(not _RUST, reason="harmos_kun_rs not installed")
def test_reduction_matches_rust() -> None:
    """Python and Rust agree on the reduction."""
    import json
    product = 1_000_000 * 1_000_000
    py_q, py_r = prove_reduction(product)
    rs_json = harmos_kun_rs.prove_reduction_json(product, KOALABEAR_P)
    rs = json.loads(rs_json)
    assert py_q == rs["quotient"], f"quotient: {py_q} vs {rs['quotient']}"
    assert py_r == rs["remainder"], f"remainder: {py_r} vs {rs['remainder']}"
