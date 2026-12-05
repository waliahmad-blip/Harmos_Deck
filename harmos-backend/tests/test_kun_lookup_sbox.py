"""Lookup S-box for Poseidon2 — measured, not assumed.

Governing spec: docs/STACK-STRENGTH.md §6.2 and §121.6.
"""
from __future__ import annotations
import secrets
import pytest

from harmos.lib.kun.lookup_sbox import (
    lookup_sbox_16, lookup_sbox_full, measure,
    constraint_count_mult, constraint_count_lookup,
)
from harmos.lib.kun.poseidon2_hb import P


def test_16bit_table_matches_pow():
    for x in [0, 1, 2, 3, 255, 256, 65535]:
        assert lookup_sbox_16(x) == pow(x, 7, P)


def test_16bit_table_rejects_out_of_range():
    with pytest.raises(ValueError):
        lookup_sbox_16(1 << 16)


def test_full_field_matches_pow():
    rng = secrets.SystemRandom()
    cases = [0, 1, 2, P - 1, 1 << 16, (1 << 16) - 1]
    cases += [rng.randrange(P) for _ in range(100)]
    for x in cases:
        assert lookup_sbox_full(x) == pow(x, 7, P), f"x={x}"


def test_full_field_rejects_out_of_range():
    with pytest.raises(ValueError):
        lookup_sbox_full(P)


def test_measurement_is_honest():
    m = measure()
    assert m["mult_constraints"] == 12
    assert m["lookup_constraints"] == 64
    assert m["lookup_cheaper"] is False
    assert "NOT cheaper" in m["verdict"]


def test_constraint_counts_pinned():
    assert constraint_count_mult() == 12
    assert constraint_count_lookup() == 64
