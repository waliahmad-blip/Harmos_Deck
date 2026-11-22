# -*- coding: utf-8 -*-
"""Stage 2A: checkpoints, validator chain, ask binding, crypto facade — controls first.

Each control asserts a refusal or a real verification. A gate that cannot fire
is a vacuous pass.
"""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.crypto_facade import SealEngine, VerifyEngine
from harmos.services.checkpoint import build_checkpoint, verify_checkpoint
from harmos.lib.validator_chain import verify_chain, build_validator_set
from harmos.services.ask_binding import ask_binding_fields


@pytest.fixture()
def signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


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


def test_4_checkpoint_requires_both_signatures(signer):
    cp = build_checkpoint(epoch_day=20261122, day_root="0" * 128,
                          mldsa_signer=signer, slh_signer=None)
    assert verify_checkpoint(cp, signer.public_key_hex) is False


def test_5_checkpoint_verifies_with_both_signatures(signer):
    cp = build_checkpoint(epoch_day=20261122, day_root="0" * 128,
                          mldsa_signer=signer, slh_signer=signer)
    assert verify_checkpoint(cp, signer.public_key_hex) is True


def test_6_validator_chain_refuses_a_missing_root(signer):
    from harmos.lib.validator_chain import ChainError, SignedSet
    synod = SignedSet(body={"kind": "not-synod"}, signatures=[])
    validators = SignedSet(body={"kind": "not-validator"}, signatures=[])
    with pytest.raises(ChainError):
        verify_chain(synod, validators, "", root_key_class="DEV")


def test_7_ask_binding_fields_are_present():
    fields = ask_binding_fields(epoch=20261122, label="MLDSA87")
    assert fields["plane"] == "ask"
    assert fields["evidence_label"] == "MLDSA87"
    assert fields["epoch"] == 20261122
