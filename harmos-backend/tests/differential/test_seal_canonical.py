# -*- coding: utf-8 -*-
"""Differential: canonical_bytes is deterministic, insertion-order-independent,
and injective on distinct dicts.

If canonical_bytes disagrees with itself or with dict equality, every
leaf's integrity claim is wrong. These are the three properties the
seal layer depends on.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.seal.canonical import canonical_bytes, payload_digest, state_digest


@given(st.dictionaries(
    st.text(min_size=1, max_size=16),
    st.integers(min_value=-(2**31), max_value=2**31),
    min_size=0, max_size=10))
@settings(max_examples=50, deadline=None)
def test_canonical_is_deterministic(d):
    """Same dict -> same bytes, every time."""
    a = canonical_bytes(d)
    b = canonical_bytes(d)
    assert a == b, f"canonical_bytes not deterministic: {a!r} != {b!r}"


@given(st.dictionaries(
    st.text(min_size=1, max_size=16),
    st.integers(min_value=-(2**31), max_value=2**31),
    min_size=2, max_size=10))
@settings(max_examples=50, deadline=None)
def test_canonical_is_insertion_order_independent(d):
    """Two dicts with the same items in different order -> same bytes."""
    a = canonical_bytes(d)
    b = canonical_bytes(dict(reversed(list(d.items()))))
    assert a == b, (
        f"insertion order changed bytes: {list(d.items())} vs "
        f"{list(reversed(list(d.items())))}")


@given(
    st.dictionaries(st.text(min_size=1, max_size=16),
                    st.integers(), min_size=1, max_size=5),
    st.dictionaries(st.text(min_size=1, max_size=16),
                    st.integers(), min_size=1, max_size=5))
@settings(max_examples=50, deadline=None)
def test_canonical_is_injective(d1, d2):
    """Different dicts -> different bytes (modulo equality)."""
    if d1 == d2:
        assert canonical_bytes(d1) == canonical_bytes(d2)
    else:
        assert canonical_bytes(d1) != canonical_bytes(d2), (
            f"distinct dicts collide: {d1!r} vs {d2!r}")


@given(st.dictionaries(
    st.text(min_size=1, max_size=16),
    st.integers(), min_size=0, max_size=10))
@settings(max_examples=50, deadline=None)
def test_state_digest_is_deterministic(d):
    """state_digest of the same dict is deterministic."""
    a = state_digest(d)
    b = state_digest(d)
    assert a == b
    assert len(a) == 128  # SHA-512 hex
    int(a, 16)  # valid hex


@given(st.dictionaries(
    st.text(min_size=1, max_size=16),
    st.integers(), min_size=0, max_size=10))
@settings(max_examples=50, deadline=None)
def test_payload_digest_is_deterministic(d):
    """payload_digest of the same dict is deterministic."""
    a = payload_digest(d)
    b = payload_digest(d)
    assert a == b
    assert len(a) == 128
    int(a, 16)
