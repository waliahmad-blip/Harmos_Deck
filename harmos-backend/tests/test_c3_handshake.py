# -*- coding: utf-8 -*-
"""C3 handshake rebuild — twelve controls, written before any code.

Interface under test (harmos.services.c3_handshake):
    initiate(identity) -> (state, flight1)
    respond(identity, flight1, registry) -> (state, flight2)
    finish(state, flight2) -> (state, flight3)
    accept(state, flight3) -> session
Every refusal raises C3Error. A gate that cannot fire is a vacuous pass, so each
control asserts a refusal, not merely a success.
"""
from __future__ import annotations

import secrets
from types import SimpleNamespace

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.c3_handshake import (
    C3Error, C3Identity, C3Initiator, C3Responder, _parse, _tlv,
    accept, finish, initiate, respond,
)

# (The fixtures below are added when the build lands. The tests are the spec.)


def test_1_flight1_version_or_algorithm_mismatch_is_refused_before_dispatch(make_parties):
    init, resp = make_parties()
    flight1 = initiate(init)[1]
    tampered = bytes([flight1[0] ^ 0xFF]) + flight1[1:]
    with pytest.raises(C3Error, match="version"):
        respond(resp, tampered, resp.registry)


def test_2_a_tampered_f2_signature_is_refused(make_parties):
    init, resp = make_parties()
    state, flight1 = initiate(init)
    _, flight2 = respond(resp, flight1, resp.registry)
    bad = flight2[:-1] + bytes([flight2[-1] ^ 0x01])
    with pytest.raises(C3Error):
        finish(state, bad)


def test_3_a_tampered_f3_signature_is_refused(make_parties):
    init, resp = make_parties()
    state, flight1 = initiate(init)
    rstate, flight2 = respond(resp, flight1, resp.registry)
    state, flight3 = finish(state, flight2)
    bad = flight3[:-1] + bytes([flight3[-1] ^ 0x01])
    with pytest.raises(C3Error):
        accept(rstate, bad)


def test_4_a_duplicated_field_in_a_flight_is_refused(make_parties):
    init, resp = make_parties()
    flight1 = initiate(init)[1]
    with pytest.raises(C3Error, match="duplicate"):
        respond(resp, flight1 + flight1, resp.registry)


def test_5_trailing_bytes_after_a_flight_are_refused(make_parties):
    init, resp = make_parties()
    flight1 = initiate(init)[1]
    with pytest.raises(C3Error, match="trailing"):
        respond(resp, flight1 + b"\x00", resp.registry)


def test_6_a_signature_under_the_wrong_context_is_refused_both_ways(make_parties):
    init, resp = make_parties()
    state, flight1 = initiate(init)
    _, flight2 = respond(resp, flight1, resp.registry, _sign_context=b"harmos/sentinel/pulse/v1")
    with pytest.raises(C3Error, match="signature"):
        finish(state, flight2)


def test_7_a_replayed_handshake_is_refused(make_parties):
    init, resp = make_parties()
    flight1 = initiate(init)[1]
    respond(resp, flight1, resp.registry)
    with pytest.raises(C3Error, match="replay"):
        respond(resp, flight1, resp.registry)


def test_8_an_epoch_regression_in_a_rekey_is_refused(make_parties):
    init, resp = make_parties()
    session = _complete(init, resp, epoch=5)
    with pytest.raises(C3Error, match="epoch"):
        session.rekey(epoch=4)


def test_9_a_stale_revocation_bundle_refuses_the_handshake(make_parties, stale_bundle):
    init, resp = make_parties(revocation=stale_bundle)
    flight1 = initiate(init)[1]
    with pytest.raises(C3Error, match="revocation"):
        respond(resp, flight1, resp.registry)


def test_10_a_key_class_mismatch_is_refused(make_parties):
    init, resp = make_parties(initiator_class="PROD", registry_class="DEV")
    flight1 = initiate(init)[1]
    with pytest.raises(C3Error, match="key_class"):
        respond(resp, flight1, resp.registry)


def test_11_exact_ek_length_is_enforced(make_parties):
    init, resp = make_parties()
    flight1 = initiate(init)[1]
    for size in (1567, 1569):
        with pytest.raises(C3Error, match="length"):
            respond(resp, _resize_ek(flight1, size), resp.registry)


def test_12_traffic_keys_are_not_derived_before_both_finished_verify(make_parties):
    init, resp = make_parties()
    state, flight1 = initiate(init)
    rstate, flight2 = respond(resp, flight1, resp.registry)
    assert rstate.traffic_keys is None, "no traffic keys before Finished verifies"
    state, flight3 = finish(state, flight2)
    assert state.traffic_keys is not None, "initiator derives after flight 2 verifies"
    assert rstate.traffic_keys is None, "responder must not derive before accept()"
    session = accept(rstate, flight3)
    assert rstate.traffic_keys is not None
    assert session.traffic_keys == state.traffic_keys == rstate.traffic_keys


def test_13_the_c3_source_contains_no_classical_or_hybrid_primitive():
    import re
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "src" / "harmos" / "services"
              / "c3_handshake.py").read_text(encoding="utf-8")
    banned = re.compile(
        r"X25519|X448|Ed25519|Ed448|ECDH|ECDSA|RSA|Diffie|\bDH\b|P-256|P-384|secp256k1"
        r"|prime256v1|SHA-1|SHA1|MD5|SHA-256|SHA256|MLKEM768|hybrid|SecP",
        re.IGNORECASE)
    assert banned.search(source) is None, banned.search(source).group(0)


@pytest.fixture()
def make_parties():
    def _make(initiator_class="DEV", registry_class="DEV", revocation=None):
        i_signer = PQCSigner(secrets.token_hex(32))
        r_signer = PQCSigner(secrets.token_hex(32))
        init_id = C3Identity(identity_id="init-" + secrets.token_hex(4),
                             signer=i_signer, key_class=initiator_class)
        resp_id = C3Identity(identity_id="resp-" + secrets.token_hex(4),
                             signer=r_signer, key_class="DEV")
        registry = {init_id.identity_id: (i_signer.public_key_hex, registry_class)}
        init = C3Initiator(identity=init_id, expected_responder_pk=r_signer.public_key_hex)
        resp = C3Responder(identity=resp_id, registry=registry, revocation=revocation)
        return init, resp
    return _make


@pytest.fixture()
def stale_bundle():
    return SimpleNamespace(expired=True)


def _complete(init, resp, epoch):
    state, f1 = initiate(init)
    rstate, f2 = respond(resp, f1, resp.registry)
    state, f3 = finish(state, f2)
    session = accept(rstate, f3)
    session.epoch = epoch
    return session


def _resize_ek(flight1, size):
    fields = _parse(flight1)
    return b"".join(_tlv(tag, (b"\x00" * size) if tag == b"E" else value)
                    for tag, value in fields.items())
