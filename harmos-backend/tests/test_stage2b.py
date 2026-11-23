# -*- coding: utf-8 -*-
"""Stage 2B: conduit C3 factory and write freeze."""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt_v2 import assert_versioned_write
from harmos.services.conduit_service import C3SessionFactory
from harmos.services.c3_handshake import C3Identity


def _factory():
    signer = PQCSigner(secrets.token_hex(32))
    identity = C3Identity("node-1", signer, "DEV")
    return signer, C3SessionFactory(identity, {})


def test_1_c3_factory_establishes_a_handshake():
    signer, factory = _factory()
    state, flight1 = factory.establish(signer.public_key_hex)
    assert flight1.startswith(b"V"), "flight1 must start with the V TLV tag"


def test_2_the_returned_state_carries_the_identity_and_peer_key():
    signer, factory = _factory()
    state, _ = factory.establish(signer.public_key_hex)
    assert state.identity is factory.identity
    assert state.identity.identity_id == "node-1"
    assert state.expected_responder_pk == signer.public_key_hex


def test_3_flight1_carries_every_required_tlv_tag():
    signer, factory = _factory()
    _, flight1 = factory.establish(signer.public_key_hex)
    for tag in (b"V", b"A", b"I", b"K", b"E"):
        assert tag in flight1, tag


def test_4_two_establish_calls_produce_different_flights():
    signer, factory = _factory()
    _, first = factory.establish(signer.public_key_hex)
    _, second = factory.establish(signer.public_key_hex)
    assert first != second, "no fresh KEM key per handshake"


def test_5_write_freeze_refuses_an_unversioned_write():
    with pytest.raises(ValueError, match="frozen"):
        assert_versioned_write("")


def test_6_write_freeze_allows_a_versioned_write():
    assert assert_versioned_write("v2") is None


@pytest.mark.parametrize("value", ["v1", "v2", "v10"])
def test_7_any_v_prefixed_write_passes_the_freeze(value):
    assert_versioned_write(value)
