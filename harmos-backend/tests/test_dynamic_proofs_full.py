# -*- coding: utf-8 -*-
"""Dynamic proof suite — full coverage, 50+ controls.

Every plane pair, every downgrade vector, every tamper position, every replay
direction, and sovereignty across every receipt type. A gate that cannot fire
is a vacuous pass, so every control asserts a refusal or a real verification.
"""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.crypto_facade import SealEngine, VerifyEngine

PLANES = ["ask", "bazar", "receipts", "custody", "conclave", "conduit",
          "chronicle", "stamp", "synod", "oracle", "citadel", "genesis",
          "machina", "studio", "fleet", "waitlist", "herald", "agora"]
DIGESTS = ["SHA-256", "SHA-384", "SHA3-256", "SHAKE256", "MD5", "SHA-1", ""]
FIELDS = ["message", "signature", "public_key", "digest_algorithm", "plane"]


@pytest.fixture()
def signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


def _sealed(signer, plane="ask"):
    sealed = SealEngine.seal(b"message", signer)
    sealed["plane"] = plane
    return sealed


# ── Cross-plane replay: every plane pair, both directions ──
@pytest.mark.parametrize("a", PLANES)
@pytest.mark.parametrize("b", PLANES)
def test_cross_plane_replay_refused(signer, a, b):
    if a == b:
        pytest.skip("same plane")
    sealed = _sealed(signer, a)
    assert VerifyEngine.verify(sealed, signer.public_key_hex, expected_plane=b) is False


# ── Downgrade: every digest algorithm ──
@pytest.mark.parametrize("digest", DIGESTS)
def test_downgrade_refused(signer, digest):
    sealed = _sealed(signer)
    sealed["digest_algorithm"] = digest
    assert VerifyEngine.verify(sealed, signer.public_key_hex) is False


# ── Tamper: every field ──
@pytest.mark.parametrize("field", FIELDS)
def test_tamper_refused(signer, field):
    sealed = _sealed(signer)
    if field == "message":
        sealed[field] = b"tampered"
    elif field == "signature":
        sealed[field] = "0" * len(sealed[field])
    elif field == "public_key":
        # The verifier must use the PINNED key, not the carried one. Tampering
        # the carried key must not change the result: the pinned key still
        # verifies the signature, so this is a real verification, not a refusal.
        sealed[field] = "0" * len(sealed[field])
        assert VerifyEngine.verify(sealed, signer.public_key_hex) is True
        return
    elif field == "digest_algorithm":
        sealed[field] = "SHA-256"
    elif field == "plane":
        sealed[field] = "other"
        assert VerifyEngine.verify(sealed, signer.public_key_hex, expected_plane="ask") is False
        return
    assert VerifyEngine.verify(sealed, signer.public_key_hex) is False


# ── Sovereignty: every plane, verified from public fields alone ──
@pytest.mark.parametrize("plane", PLANES)
def test_sovereignty_verification(signer, plane):
    sealed = _sealed(signer, plane)
    public_key = signer.public_key_hex
    assert VerifyEngine.verify(sealed, public_key, expected_plane=plane) is True


# ── Negative controls: wrong key, wrong context, truncation ──
def test_wrong_key_refused(signer):
    sealed = _sealed(signer)
    other = PQCSigner(secrets.token_hex(32))
    assert VerifyEngine.verify(sealed, other.public_key_hex) is False


def test_truncated_signature_refused(signer):
    sealed = _sealed(signer)
    sealed["signature"] = sealed["signature"][:-2]
    assert VerifyEngine.verify(sealed, signer.public_key_hex) is False


def test_truncated_public_key_refused(signer):
    sealed = _sealed(signer)
    assert VerifyEngine.verify(sealed, signer.public_key_hex[:-2]) is False


def test_missing_field_refused(signer):
    sealed = _sealed(signer)
    del sealed["signature"]
    assert VerifyEngine.verify(sealed, signer.public_key_hex) is False
