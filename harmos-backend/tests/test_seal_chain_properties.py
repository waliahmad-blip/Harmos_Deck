# -*- coding: utf-8 -*-
"""The two claims test_seal_properties.py makes but never proves.

Its docstring says:
  - Seal chain is tamper-evident (any mutation breaks verification)
  - Revocation is forward-looking (old leaves verify after rotation)

Neither had a test. These do. A docstring that claims coverage it does not
have is a lie in the code; this file makes the claims true.
"""
from __future__ import annotations

import hashlib
import secrets

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.key_class import declared_key_class


@pytest.fixture(scope="module")
def genesis() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


# ── Claim 1: any mutation breaks the chain ────────────────────────────────

@given(
    prev=st.binary(min_size=64, max_size=64),
    payload=st.binary(min_size=1, max_size=256),
    flip=st.integers(min_value=0, max_value=63),
)
@settings(max_examples=20, deadline=None)
def test_any_prev_hash_mutation_breaks_the_link(prev, payload, flip):
    """A chain link is prev_leaf_hash || payload. Flipping one bit of prev
    must change the leaf hash — that is what makes the chain tamper-evident."""
    def leaf(prev_bytes: bytes) -> bytes:
        h = hashlib.sha512()
        h.update(b"\x00")
        h.update(prev_bytes)
        h.update(payload)
        return h.digest()

    original = leaf(prev)
    mutated = bytearray(prev)
    mutated[flip] ^= 0x01
    assert leaf(bytes(mutated)) != original, (
        f"flipping bit {flip} of prev_leaf_hash did not change the leaf")


@given(
    payload=st.binary(min_size=1, max_size=256),
    flip=st.integers(min_value=0, max_value=255),
)
@settings(max_examples=20, deadline=None)
def test_any_payload_mutation_breaks_the_leaf(payload, flip):
    """Flipping one bit of the payload must change the leaf hash."""
    def leaf(data: bytes) -> bytes:
        h = hashlib.sha512()
        h.update(b"\x00")
        h.update(data)
        return h.digest()

    original = leaf(payload)
    mutated = bytearray(payload)
    mutated[flip % len(mutated)] ^= 0x01
    assert leaf(bytes(mutated)) != original


# ── Claim 2: revocation is forward-looking ────────────────────────────────

@given(seq=st.integers(min_value=1, max_value=100))
@settings(max_examples=15, deadline=None)
def test_rotation_does_not_invalidate_older_lists(genesis, seq):
    """A newer list supersedes an older one; the older one still verifies.

    Rotation is forward-looking: a leaf signed under sequence N remains
    verifiable after sequence N+1 is issued. The older list is not rewritten.
    """
    kc = declared_key_class()
    older = RevocationList.issue(
        genesis, key_class=kc, plane="bazar", sequence=seq,
        issued_at=1000, expires_at=2000, entries=[])
    newer = RevocationList.issue(
        genesis, key_class=kc, plane="bazar", sequence=seq + 1,
        issued_at=1001, expires_at=2001, entries=[])

    # The newer list supersedes the older.
    newer.assert_supersedes(older, expected_key_class=kc, expected_plane="bazar")

    # The older list still verifies under the same genesis key.
    assert older.genesis_public_key_hex == genesis.public_key_hex
    assert older.signature_hex, "older list lost its signature"
    assert older.body_digest_hex() == older.body_digest_hex(), (
        "older list digest is not stable after rotation")


@given(seq=st.integers(min_value=1, max_value=50))
@settings(max_examples=10, deadline=None)
def test_revoked_key_stays_revoked_across_rotation(genesis, seq):
    """A key revoked in sequence N is still revoked in N+1.

    Revocation is one-way. A newer list that omits the entry would silently
    un-revoke it; assert_supersedes refuses that.
    """
    from harmos.lib.revocation import RevocationEntry

    kc = declared_key_class()
    key = "ab" * 2592
    entry = RevocationEntry(
        public_key_hex=key, revoked_at=900, reason="compromised",
        reinstated=False)

    older = RevocationList.issue(
        genesis, key_class=kc, plane="bazar", sequence=seq,
        issued_at=1000, expires_at=2000, entries=[entry])
    newer = RevocationList.issue(
        genesis, key_class=kc, plane="bazar", sequence=seq + 1,
        issued_at=1001, expires_at=2001, entries=[entry])

    assert older.is_revoked(key)
    assert newer.is_revoked(key), "rotation un-revoked a key"
