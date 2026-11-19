# -*- coding: utf-8 -*-
"""ML-DSA-87 DID key proofs: real keys, real signatures, negative controls."""
from __future__ import annotations

import base64
import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.lib.mldsa_jwk import MLDSA87_PUBLIC_KEY_BYTES, akp_jwk_for_mldsa87

CTX = b"HARMOS-SIG-V2:test:akp-jwk"


def _b64url_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def test_jwk_shape_matches_rfc9964():
    key = PQCSigner(secrets.token_hex(32)).public_key_hex
    jwk = akp_jwk_for_mldsa87(key)
    assert set(jwk) == {"kty", "alg", "pub"}
    assert jwk["kty"] == "AKP"
    assert jwk["alg"] == "ML-DSA-87"
    assert "=" not in jwk["pub"], "base64url must be unpadded"


def test_jwk_pub_decodes_to_the_exact_key_bytes():
    signer = PQCSigner(secrets.token_hex(32))
    jwk = akp_jwk_for_mldsa87(signer.public_key_hex)
    raw = _b64url_decode(jwk["pub"])
    assert len(raw) == MLDSA87_PUBLIC_KEY_BYTES
    assert raw == signer.public_key_bytes


def test_signature_verifies_through_the_jwk_public_key():
    signer = PQCSigner(secrets.token_hex(32))
    message = b"did-proof:" + secrets.token_bytes(16)
    signature = signer.sign(message, context=CTX)
    jwk = akp_jwk_for_mldsa87(signer.public_key_hex)
    pub_hex = _b64url_decode(jwk["pub"]).hex()
    assert PQCSigner.verify_message(message, signature, pub_hex, context=CTX) is True
    # Negative control: flipped message bit must not verify.
    tampered = bytes([message[0] ^ 1]) + message[1:]
    assert PQCSigner.verify_message(tampered, signature, pub_hex, context=CTX) is False


@pytest.mark.parametrize("bad", [
    "",                       # empty
    "ab" * 2591,              # one byte short
    "ab" * 2593,              # one byte long
    "AB" * 2592,              # uppercase refused
    "zz" * 2592,              # non-hex, right length
    "ab" * 32,                # 32-byte classical-length key
    "ab" * 64,                # 64-byte classical-length key
], ids=["empty", "short", "long", "uppercase", "non_hex", "len32", "len64"])
def test_classical_or_malformed_keys_refused(bad):
    with pytest.raises(ValueError):
        akp_jwk_for_mldsa87(bad)


def test_non_string_refused():
    with pytest.raises(ValueError):
        akp_jwk_for_mldsa87(None)  # type: ignore[arg-type]
