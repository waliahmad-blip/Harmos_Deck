# -*- coding: utf-8 -*-
"""Stage 2A: checkpoints, validator chain, ask binding, crypto facade — controls first.

Each control asserts a refusal or a real verification. A gate that cannot fire
is a vacuous pass.

The checkpoint controls were strengthened after `verify_checkpoint` was found to
only require the SLH signature to be *present* while `build_checkpoint`
generated a throwaway keypair per call, so a wrong SLH key could never be
detected. The SLH key now comes from caller custody, is carried on the record,
and is verified; a caller that pins an expected key gets a mismatch refusal.
"""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.checkpoint import SlhSigner, build_checkpoint, verify_checkpoint
from harmos.services.crypto_facade import SealEngine, VerifyEngine
from harmos.lib.validator_chain import verify_chain, build_validator_set
from harmos.services.ask_binding import ask_binding_fields

DAY_ROOT = "0" * 128


@pytest.fixture()
def signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture()
def slh():
    custody = SlhSigner()
    try:
        yield custody
    finally:
        custody.close()


def _cp(signer, slh_signer):
    return build_checkpoint(epoch_day=20261122, day_root=DAY_ROOT,
                            mldsa_signer=signer, slh_signer=slh_signer)


def test_1_seal_and_verify_roundtrip(signer):
    msg = b"stage2a message"
    sealed = SealEngine.seal(msg, signer)
    assert VerifyEngine.verify(sealed, signer.public_key_hex) is True


def test_2_seal_refuses_a_missing_digest_algorithm(signer):
    with pytest.raises(ValueError, match="digest"):
        SealEngine.seal(b"x", signer, digest_algorithm="")


def test_3_verify_refuses_a_tampered_message(signer):
    sealed = SealEngine.seal(b"original", signer)
    sealed["message"] = b"tampered"
    assert VerifyEngine.verify(sealed, signer.public_key_hex) is False


def test_4_checkpoint_without_an_slh_signer_is_refused(signer):
    cp = _cp(signer, None)
    assert cp["slh_signature"] is None
    assert cp["slh_public_key"] is None
    assert verify_checkpoint(cp, signer.public_key_hex) is False


def test_5_checkpoint_verifies_with_both_signatures(signer, slh):
    cp = _cp(signer, slh)
    assert verify_checkpoint(cp, signer.public_key_hex, slh.public_key.hex()) is True


def test_6_a_checkpoint_verifies_from_public_fields_alone(signer, slh):
    """Sovereignty: the carried SLH key is enough, with no pinned expectation."""
    cp = _cp(signer, slh)
    assert verify_checkpoint(cp, signer.public_key_hex) is True


def test_7_a_pinned_key_mismatch_is_refused(signer, slh):
    other = SlhSigner()
    try:
        cp = _cp(signer, slh)
        assert verify_checkpoint(cp, signer.public_key_hex, other.public_key.hex()) is False
    finally:
        other.close()


def test_8_a_tampered_slh_signature_is_refused(signer, slh):
    cp = _cp(signer, slh)
    cp["slh_signature"] = "00" * len(bytes.fromhex(cp["slh_signature"]))
    assert verify_checkpoint(cp, signer.public_key_hex) is False


def test_9_a_missing_slh_public_key_is_refused(signer, slh):
    cp = _cp(signer, slh)
    cp["slh_public_key"] = None
    assert verify_checkpoint(cp, signer.public_key_hex) is False


def test_10_the_slh_key_is_stable_across_checkpoints(signer, slh):
    """A per-call keypair could never be pinned; custody makes it pinnable."""
    first, second = _cp(signer, slh), _cp(signer, slh)
    assert first["slh_public_key"] == second["slh_public_key"]
    assert first["slh_signature"] != second["slh_signature"]


def test_11_a_checkpoint_tampered_inside_its_signed_fields_is_refused(signer, slh):
    cp = _cp(signer, slh)
    cp["fields"]["day_root"] = "1" * 128
    assert verify_checkpoint(cp, signer.public_key_hex) is False


def test_12_a_checkpoint_with_an_slh_signature_from_another_key_is_refused(signer, slh):
    other = SlhSigner()
    try:
        cp = _cp(signer, slh)
        cp["slh_public_key"] = other.public_key.hex()
        assert verify_checkpoint(cp, signer.public_key_hex) is False
    finally:
        other.close()


def test_13_validator_chain_refuses_a_missing_root(signer):
    from harmos.lib.validator_chain import ChainError, SignedSet
    synod = SignedSet(body={"kind": "not-synod"}, signatures=[])
    validators = SignedSet(body={"kind": "not-validator"}, signatures=[])
    with pytest.raises(ChainError):
        verify_chain(synod, validators, "", root_key_class="DEV")


def test_14_ask_binding_fields_are_present():
    fields = ask_binding_fields(epoch=20261122, label="MLDSA87")
    assert fields["plane"] == "ask"
    assert fields["evidence_label"] == "MLDSA87"
    assert fields["epoch"] == 20261122


def test_15_verify_refuses_a_wrong_public_key(signer):
    sealed = SealEngine.seal(b"wrong key probe", signer)
    other = PQCSigner(secrets.token_hex(32))
    assert VerifyEngine.verify(sealed, other.public_key_hex) is False


def test_16_verify_refuses_a_tampered_signature(signer):
    sealed = SealEngine.seal(b"sig probe", signer)
    sealed["signature"] = "0" * len(sealed["signature"])
    assert VerifyEngine.verify(sealed, signer.public_key_hex) is False


def test_17_seal_is_randomised(signer):
    first = SealEngine.seal(b"same", signer)
    second = SealEngine.seal(b"same", signer)
    assert first["signature"] != second["signature"]
    assert VerifyEngine.verify(first, signer.public_key_hex) is True
    assert VerifyEngine.verify(second, signer.public_key_hex) is True


@pytest.mark.parametrize("label", ["MLDSA87", "NONE", "EXTERNAL_RECORDED"])
def test_18_ask_binding_carries_the_label_through(label):
    assert ask_binding_fields(epoch=20261122, label=label)["evidence_label"] == label
