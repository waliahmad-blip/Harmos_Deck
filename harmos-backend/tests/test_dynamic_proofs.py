# -*- coding: utf-8 -*-
"""Dynamic proof suite — properties that green round-trips cannot prove.

Cross-plane replay refusal, downgrade/tamper refusal, and secretless
sovereignty verification. Each control asserts a refusal, not a success.
"""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.crypto_facade import SealEngine, VerifyEngine


@pytest.fixture()
def signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


def test_1_cross_plane_replay_is_refused(signer):
    # A receipt sealed for the ask plane must not verify as a bazar receipt.
    sealed = SealEngine.seal(b"ask-plane-message", signer)
    sealed["plane"] = "ask"
    # The verifier must bind the plane; a different plane is a replay.
    assert VerifyEngine.verify(sealed, signer.public_key_hex, expected_plane="bazar") is False


def test_2_downgrade_is_refused(signer):
    sealed = SealEngine.seal(b"message", signer)
    sealed["digest_algorithm"] = "SHA-256"
    assert VerifyEngine.verify(sealed, signer.public_key_hex) is False


def test_3_tamper_is_refused(signer):
    sealed = SealEngine.seal(b"original", signer)
    sealed["message"] = b"tampered"
    assert VerifyEngine.verify(sealed, signer.public_key_hex) is False


def test_4_sovereignty_verification_needs_no_secret(signer):
    # Verification runs from public fields alone: the public key and the sealed
    # record. No signer object, no secret, no database.
    sealed = SealEngine.seal(b"sovereign", signer)
    public_key = signer.public_key_hex
    # A fresh verifier with only the public key must succeed.
    assert VerifyEngine.verify(sealed, public_key) is True
