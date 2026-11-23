# -*- coding: utf-8 -*-
"""C3 wave D: signed rekey.

A rekey is a fresh ML-KEM exchange, signed with ML-DSA-87 over a rekey
transcript binding the epoch, the old traffic key and the new key. These cases
pin what is signed and what verification refuses. Verification is stateless, so
an older epoch still verifies; that is recorded rather than assumed.
"""
from __future__ import annotations

import copy
import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.c3_handshake import (
    C3Identity, C3Initiator, C3Responder, accept, finish, initiate, respond,
)
from harmos.services.c3_rekey import C3Error
from harmos.services.c3_rekey import build_rekey, verify_rekey

CTX = b"HARMOS-SIG-V2:conduit:c3-rekey"
SIGNED_FIELDS = {"epoch", "old_key_digest", "ek", "ct", "new_key"}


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


def test_2_the_signed_field_set_is_exactly_these_four(parties):
    session, state, _ = _session(parties)
    rekey = build_rekey(state.identity.signer, epoch=1, old_key=session.traffic_keys)
    assert set(rekey["fields"]) == SIGNED_FIELDS


def test_3_a_rekey_signed_by_an_impostor_is_refused(parties):
    session, state, _ = _session(parties)
    impostor = PQCSigner(secrets.token_hex(32))
    rekey = build_rekey(impostor, epoch=1, old_key=session.traffic_keys)
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, session.traffic_keys) is False


def test_4_a_rekey_with_a_wrong_old_key_is_refused(parties):
    session, state, _ = _session(parties)
    rekey = build_rekey(state.identity.signer, epoch=1, old_key=session.traffic_keys)
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, b"\x00" * 32) is False


def test_5_a_rekey_with_a_non_positive_epoch_is_refused(parties):
    session, state, _ = _session(parties)
    with pytest.raises(C3Error, match="epoch"):
        build_rekey(state.identity.signer, epoch=0, old_key=session.traffic_keys)


def test_6_a_tampered_digest_is_refused(parties):
    session, state, _ = _session(parties)
    rekey = copy.deepcopy(build_rekey(state.identity.signer, epoch=1, old_key=session.traffic_keys))
    rekey["digest"] = "0" * 128
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, session.traffic_keys) is False


def test_7_a_tampered_field_is_refused(parties):
    session, state, _ = _session(parties)
    rekey = copy.deepcopy(build_rekey(state.identity.signer, epoch=1, old_key=session.traffic_keys))
    rekey["fields"]["epoch"] = 2
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, session.traffic_keys) is False


def test_8_a_missing_field_map_is_refused(parties):
    session, state, _ = _session(parties)
    rekey = copy.deepcopy(build_rekey(state.identity.signer, epoch=1, old_key=session.traffic_keys))
    rekey.pop("fields")
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, session.traffic_keys) is False


def test_9_a_short_old_key_is_refused(parties):
    session, state, _ = _session(parties)
    rekey = build_rekey(state.identity.signer, epoch=1, old_key=session.traffic_keys)
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, b"\x00" * 16) is False


def test_10_verification_is_stateless_so_an_older_epoch_still_verifies(parties):
    session, state, _ = _session(parties)
    old = session.traffic_keys
    older = build_rekey(state.identity.signer, epoch=1, old_key=old)
    newer = build_rekey(state.identity.signer, epoch=9, old_key=old)
    assert older["fields"]["epoch"] < newer["fields"]["epoch"]
    assert verify_rekey(older, state.identity.signer.public_key_hex, old) is True
    assert verify_rekey(newer, state.identity.signer.public_key_hex, old) is True


def test_11_a_substituted_new_key_is_refused(parties):
    """new_key is signed, so a swapped key breaks the digest."""
    session, state, _ = _session(parties)
    old = session.traffic_keys
    rekey = copy.deepcopy(build_rekey(state.identity.signer, epoch=1, old_key=old))
    rekey["new_key"] = "00" * 32
    assert "new_key" in rekey["fields"]
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, old) is False


def test_12_a_tampered_signed_new_key_is_refused(parties):
    """The signed copy tampered alone must break the digest."""
    session, state, _ = _session(parties)
    old = session.traffic_keys
    rekey = copy.deepcopy(build_rekey(state.identity.signer, epoch=1, old_key=old))
    rekey["fields"]["new_key"] = "00" * 32
    assert rekey["new_key"] != rekey["fields"]["new_key"]
    assert verify_rekey(rekey, state.identity.signer.public_key_hex, old) is False


def test_13_the_two_new_key_copies_agree_after_build(parties):
    session, state, _ = _session(parties)
    rekey = build_rekey(state.identity.signer, epoch=1, old_key=session.traffic_keys)
    assert rekey["new_key"] == rekey["fields"]["new_key"]
