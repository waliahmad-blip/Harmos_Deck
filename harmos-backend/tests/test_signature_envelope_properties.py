# -*- coding: utf-8 -*-
"""Signature envelope invariants under Hypothesis.

A signature is valid only for the exact bytes and the exact context it was
made under. These prove that for every input the generator can produce.
"""
from __future__ import annotations

import secrets

import pytest
from hypothesis import given, settings, strategies as st

from harmos.lib.merkle import PQCSigner

CONTEXTS = [
    b"HARMOS-SIG-V2:seal:event",
    b"HARMOS-SIG-V2:bazar:deal-event",
    b"HARMOS-SIG-V2:bazar:signer-delegation",
    b"HARMOS-SIG-V2:marketplace:verify",
]


@pytest.fixture(scope="module")
def signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


@given(data=st.binary(min_size=0, max_size=512))
@settings(max_examples=20, deadline=None)
def test_sign_verify_roundtrip(signer, data):
    ctx = CONTEXTS[0]
    sig = signer.sign(data, context=ctx)
    assert PQCSigner.verify_message(data, sig, signer.public_key_hex, context=ctx)


@given(data=st.binary(min_size=1, max_size=256))
@settings(max_examples=15, deadline=None)
def test_tampered_data_is_refused(signer, data):
    ctx = CONTEXTS[0]
    sig = signer.sign(data, context=ctx)
    tampered = bytes([data[0] ^ 0xFF]) + data[1:]
    assert not PQCSigner.verify_message(
        tampered, sig, signer.public_key_hex, context=ctx)


@given(i=st.integers(0, 3), j=st.integers(0, 3))
@settings(max_examples=16, deadline=None)
def test_context_binding_is_exact(signer, i, j):
    data = b"context probe"
    sig = signer.sign(data, context=CONTEXTS[i])
    ok = PQCSigner.verify_message(data, sig, signer.public_key_hex,
                                  context=CONTEXTS[j])
    assert ok is (i == j)


@given(data=st.binary(min_size=0, max_size=256))
@settings(max_examples=15, deadline=None)
def test_signature_is_deterministic_length(signer, data):
    sig = signer.sign(data, context=CONTEXTS[0])
    assert len(sig) == 9254, f"expected 9254 hex chars, got {len(sig)}"


@given(data=st.binary(min_size=0, max_size=256))
@settings(max_examples=10, deadline=None)
def test_wrong_public_key_is_refused(signer, data):
    other = PQCSigner(secrets.token_hex(32))
    ctx = CONTEXTS[0]
    sig = signer.sign(data, context=ctx)
    assert not PQCSigner.verify_message(
        data, sig, other.public_key_hex, context=ctx)
