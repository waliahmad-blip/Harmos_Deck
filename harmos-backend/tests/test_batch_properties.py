# -*- coding: utf-8 -*-
"""Batch invariants under Hypothesis.

A batch root is order-sensitive, a proof verifies only for its own leaf, and
a signed manifest verifies only under the key that signed it. These prove
those rules for every input the generator can produce.
"""
from __future__ import annotations

import hashlib
import secrets

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.merkle import (
    MerkleBatch, PQCSigner, SignedBatchManifest, sign_batch_manifest,
)


@pytest.fixture(scope="module")
def signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


def _digest(i: int) -> bytes:
    return hashlib.sha512(f"receipt-{i}".encode()).digest()


def _receipt(i: int):
    """A ReceiptDigest, which is what MerkleBatch.add expects."""
    from harmos.lib.merkle import ReceiptDigest
    d = _digest(i)
    return ReceiptDigest(
        receipt_id=f"rcpt_{i:04d}",
        nonce=f"{i:032x}",
        code_manifest_hash=d.hex(),
        merkle_leaf_hash=d.hex(),
    )


@given(n=st.integers(min_value=1, max_value=16))
@settings(max_examples=15, deadline=None)
def test_root_is_deterministic(n):
    a = MerkleBatch.for_day(1)
    b = MerkleBatch.for_day(1)
    for i in range(n):
        a.add(_receipt(i))
        b.add(_receipt(i))
    assert a.root() == b.root()


@given(n=st.integers(min_value=2, max_value=12))
@settings(max_examples=10, deadline=None)
def test_root_is_order_sensitive(n):
    forward = MerkleBatch.for_day(1)
    reverse = MerkleBatch.for_day(1)
    for i in range(n):
        forward.add(_receipt(i))
    for i in reversed(range(n)):
        reverse.add(_receipt(i))
    assert forward.root() != reverse.root()


@given(n=st.integers(min_value=1, max_value=12),
       idx=st.integers(min_value=0, max_value=11))
@settings(max_examples=20, deadline=None)
def test_proof_verifies_for_its_own_leaf(n, idx):
    if idx >= n:
        return
    batch = MerkleBatch.for_day(1)
    for i in range(n):
        batch.add(_receipt(i))
    steps = batch.proof(idx)
    # The batch stores receipt.digest(), not the raw sha512.
    assert batch.verify(_receipt(idx).digest(), steps)


@given(n=st.integers(min_value=2, max_value=10),
       idx=st.integers(min_value=0, max_value=9))
@settings(max_examples=15, deadline=None)
def test_proof_refuses_a_different_leaf(n, idx):
    if idx >= n:
        return
    batch = MerkleBatch.for_day(1)
    for i in range(n):
        batch.add(_receipt(i))
    steps = batch.proof(idx)
    wrong = _receipt(idx + 1000).digest()
    assert not batch.verify(wrong, steps)


@given(n=st.integers(min_value=1, max_value=10))
@settings(max_examples=10, deadline=None)
def test_manifest_round_trips(n):
    batch = MerkleBatch.for_day(1)
    for i in range(n):
        batch.add(_receipt(i))
    manifest = batch.manifest()
    restored = MerkleBatch.from_manifest(manifest)
    assert restored.root() == batch.root()


@given(n=st.integers(min_value=1, max_value=8))
@settings(max_examples=10, deadline=None)
def test_signed_manifest_verifies_under_its_key(signer, n):
    batch = MerkleBatch.for_day(1)
    for i in range(n):
        batch.add(_receipt(i))
    signed = sign_batch_manifest(batch, signer)
    assert signed.verify()


@given(n=st.integers(min_value=1, max_value=8))
@settings(max_examples=10, deadline=None)
def test_signed_manifest_refuses_a_different_key(signer, n):
    batch = MerkleBatch.for_day(1)
    for i in range(n):
        batch.add(_receipt(i))
    signed = sign_batch_manifest(batch, signer)
    other = PQCSigner(secrets.token_hex(32))
    assert not signed.verify(public_key=other.public_key_hex)


@given(n=st.integers(min_value=1, max_value=8))
@settings(max_examples=10, deadline=None)
def test_signed_manifest_round_trips(signer, n):
    batch = MerkleBatch.for_day(1)
    for i in range(n):
        batch.add(_receipt(i))
    signed = sign_batch_manifest(batch, signer)
    restored = SignedBatchManifest.from_dict(signed.to_dict())
    assert restored.verify()
    assert restored.payload_bytes() == signed.payload_bytes()
