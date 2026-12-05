"""SLH-DSA root signing — F4 (D83), signed 2026-12-05.

The claim: the root is signed by SLH-DSA (FIPS 205), a hash-based second
family that survives Shor even if the lattice mathematics behind ML-DSA
breaks. This test proves the signer works and the signature verifies.
"""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import SLHSigner


def test_slh_signer_constructs():
    seed = secrets.token_hex(128)
    signer = SLHSigner(seed)
    assert signer.public_key_hex
    assert len(signer.public_key_hex) > 0
    assert signer.fingerprint()


def test_slh_sign_and_verify():
    seed = secrets.token_hex(128)
    signer = SLHSigner(seed)
    message = b"harmos genesis root v1"
    sig = signer.sign(message)
    assert len(sig) > 0
    assert signer.verify(message, sig) is True


def test_slh_rejects_tampered_message():
    seed = secrets.token_hex(128)
    signer = SLHSigner(seed)
    message = b"harmos genesis root v1"
    sig = signer.sign(message)
    assert signer.verify(b"tampered", sig) is False


def test_slh_rejects_tampered_signature():
    seed = secrets.token_hex(128)
    signer = SLHSigner(seed)
    message = b"harmos genesis root v1"
    sig = signer.sign(message)
    tampered = bytearray(sig)
    tampered[0] ^= 0xFF
    assert signer.verify(message, bytes(tampered)) is False


def test_slh_seed_length_guard():
    with pytest.raises(ValueError):
        SLHSigner("ab" * 16)  # 16 bytes, not 128
