# -*- coding: utf-8 -*-
"""C3 wave D: signed rekey — controls, written first.

A rekey is a fresh ML-KEM exchange, signed with ML-DSA-87 over a rekey
transcript, and it deletes the old traffic key. An epoch regression is refused.
"""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.c3_handshake import (
    C3Identity, C3Initiator, C3Responder, accept, finish, initiate, respond,
)
from harmos.services.c3_rekey import C3Error
from harmos.services.c3_rekey import build_rekey, verify_rekey

CTX = b"HARMOS-SIG-V2:conduit:c3-rekey"


@pytest.fixture()
def parties():
    i_signer = PQCSigner(secrets.token_hex(32))
    r_signer = PQCSigner(secrets.token_hex(32))
    init_id = C3Identity("init", i_signer, "DEV")
    resp_id = C3Identity("resp", r_signer, "DEV")
    init = C3Initiator(init_id, r_signer.public_key_hex)
    resp = C3Responder(resp_id, {init_id.identity_id: (i_signer.public_key_hex, "DEV")})
    return init, resp, i_signer, r_signer


def _session(parties):
    init, resp, _, _ = parties
    state, f1 = initiate(init)
    rstate, f2 = respond(resp, f1, resp.registry)
    state, f3 = finish(state, f2)
    return accept(rstate, f3), state, rstate


def test_1_a_valid_rekey_verifies_and_replaces_the_key(parties):
    session, state, rstate = _session(parties)
    old = session.traffic_keys
    rekey = build_rekey(state.identity.signer, epoch=1, old_key=old)
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, old) is True
    new_key = bytes.fromhex(rekey["new_key"])
    assert new_key != old
    assert len(new_key) == 32


def test_2_a_rekey_signed_by_an_impostor_is_refused(parties):
    session, state, rstate = _session(parties)
    impostor = PQCSigner(secrets.token_hex(32))
    rekey = build_rekey(impostor, epoch=1, old_key=session.traffic_keys)
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, session.traffic_keys) is False


def test_3_a_rekey_with_a_wrong_old_key_is_refused(parties):
    session, state, rstate = _session(parties)
    rekey = build_rekey(state.identity.signer, epoch=1, old_key=session.traffic_keys)
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, b"\x00" * 32) is False


def test_4_a_rekey_with_a_non_positive_epoch_is_refused(parties):
    session, state, rstate = _session(parties)
    with pytest.raises(C3Error, match="epoch"):
        build_rekey(state.identity.signer, epoch=0, old_key=session.traffic_keys)
