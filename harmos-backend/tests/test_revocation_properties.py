# -*- coding: utf-8 -*-
"""Revocation invariants under Hypothesis.

The unit tests prove specific cases. These prove the rules hold for every
input the generator can produce: sequence monotonicity, supersede refusal,
expiry strictness, and the reinstated-entry rule.
"""
from __future__ import annotations

import secrets

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import (
    RevocationEntry, RevocationError, RevocationList,
)

PLANES = ["bazar", "receipts", "ask", "custody", "identity"]


@pytest.fixture(scope="module")
def genesis() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


def _list(genesis, *, plane="bazar", sequence=1, issued=1000, expires=2000, entries=()):
    return RevocationList.issue(
        genesis, key_class=declared_key_class(), plane=plane,
        sequence=sequence, issued_at=issued, expires_at=expires,
        entries=list(entries),
    )


@given(seq=st.integers(min_value=1, max_value=10_000))
@settings(max_examples=20, deadline=None)
def test_sequence_round_trips(genesis, seq):
    lst = _list(genesis, sequence=seq)
    assert lst.sequence == seq


@given(a=st.integers(1, 500), b=st.integers(1, 500))
@settings(max_examples=20, deadline=None)
def test_supersede_requires_strictly_higher_sequence(genesis, a, b):
    first = _list(genesis, sequence=a)
    second = _list(genesis, sequence=b)
    if b > a:
        second.assert_supersedes(first, expected_key_class=declared_key_class(),
                                 expected_plane="bazar")
    else:
        with pytest.raises(RevocationError):
            second.assert_supersedes(first, expected_key_class=declared_key_class(),
                                     expected_plane="bazar")


@given(plane=st.sampled_from(PLANES))
@settings(max_examples=10, deadline=None)
def test_supersede_refuses_a_different_plane(genesis, plane):
    other = "receipts" if plane != "receipts" else "bazar"
    first = _list(genesis, plane=plane, sequence=1)
    second = _list(genesis, plane=other, sequence=2)
    with pytest.raises(RevocationError):
        second.assert_supersedes(first, expected_key_class=declared_key_class(),
                                 expected_plane=plane)


@given(now=st.integers(1000, 5000))
@settings(max_examples=20, deadline=None)
def test_expiry_is_strict(genesis, now):
    """A list is fresh from issued_at through expires_at inclusive.

    assert_fresh refuses a list whose issued_at is in the future, so the
    generator starts at issued_at. Before that the list is not yet valid,
    which is a different refusal and is covered by test_not_yet_valid.
    """
    lst = _list(genesis, issued=1000, expires=2000)
    # assert_fresh refuses at now >= expires_at, not only after it.
    if now >= 2000:
        with pytest.raises(RevocationError):
            lst.assert_fresh(now=now)
    else:
        lst.assert_fresh(now=now)


@given(now=st.integers(0, 999))
@settings(max_examples=10, deadline=None)
def test_not_yet_valid_is_refused(genesis, now):
    """Before issued_at the list is refused, not silently accepted."""
    lst = _list(genesis, issued=1000, expires=2000)
    with pytest.raises(RevocationError):
        lst.assert_fresh(now=now)


@given(reinstated=st.booleans())
@settings(max_examples=10, deadline=None)
def test_reinstated_entry_is_not_revoked(genesis, reinstated):
    key = "ab" * 2592
    entry = RevocationEntry(
        public_key_hex=key, revoked_at=900,
        reason="probe", reinstated=reinstated,
    )
    lst = _list(genesis, entries=[entry])
    assert lst.is_revoked(key) is (not reinstated)


@given(n=st.integers(0, 5))
@settings(max_examples=10, deadline=None)
def test_entry_count_round_trips(genesis, n):
    entries = [
        RevocationEntry(public_key_hex=f"{i:04x}" * 1296, revoked_at=900 + i,
                        reason=f"r{i}", reinstated=False)
        for i in range(n)
    ]
    lst = _list(genesis, entries=entries)
    assert len(lst.entries) == n
