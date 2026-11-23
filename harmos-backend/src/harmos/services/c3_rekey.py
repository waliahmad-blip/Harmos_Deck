# -*- coding: utf-8 -*-
"""C3 wave D: signed rekey.

A rekey is a fresh ML-KEM-1024 exchange, signed with ML-DSA-87 over a rekey
transcript that binds the epoch, the old traffic key and the new key. Binding
the new key is what stops a verifier accepting a substituted one: without it
the digest and signature stay valid over a key nobody signed. The old key is
deleted by the caller after the new key is accepted. No classical component
is used.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mlkem
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from harmos.lib.merkle import PQCSigner

CTX: bytes = b"HARMOS-SIG-V2:conduit:c3-rekey"
DOMAIN: bytes = b"HARMOS-C3-REKEY-V1\x00"
NEW_KEY_LEN: int = 32


class C3Error(RuntimeError):
    """A rekey input is refused. Fail closed."""


def _digest(fields: Mapping[str, Any]) -> str:
    canonical = json.dumps(dict(fields), sort_keys=True, separators=(",", ":"))
    return hashlib.sha512(canonical.encode("utf-8")).hexdigest()


def build_rekey(signer: PQCSigner, *, epoch: int, old_key: bytes) -> dict[str, Any]:
    if not isinstance(epoch, int) or isinstance(epoch, bool) or epoch < 1:
        raise C3Error("epoch must be a positive integer")
    if not isinstance(old_key, bytes) or len(old_key) != NEW_KEY_LEN:
        raise C3Error(f"old key must be {NEW_KEY_LEN} bytes")
    priv = mlkem.MLKEM1024PrivateKey.generate()
    ek = priv.public_key().public_bytes_raw()
    ss, ct = priv.public_key().encapsulate()
    new_key = HKDF(algorithm=hashes.SHA512(), length=NEW_KEY_LEN, salt=b"",
                   info=DOMAIN + b"traffic").derive(ss)
    fields = {
        "epoch": epoch,
        "old_key_digest": hashlib.sha512(old_key).hexdigest(),
        "ek": ek.hex(),
        "ct": ct.hex(),
        "new_key": new_key.hex(),
    }
    digest = _digest(fields)
    signature = signer.sign(digest, context=CTX)
    return {"fields": fields, "digest": digest, "signature": signature,
            "new_key": new_key.hex()}


def verify_rekey(rekey: Mapping[str, Any], signer_public_key_hex: str, old_key: bytes) -> bool:
    try:
        fields = rekey["fields"]
        digest = rekey["digest"]
        signature = rekey["signature"]
    except (KeyError, TypeError):
        return False
    if not isinstance(fields, dict):
        return False
    if not isinstance(fields.get("epoch"), int) or fields["epoch"] < 1:
        return False
    if not isinstance(old_key, bytes) or len(old_key) != NEW_KEY_LEN:
        return False
    if fields.get("old_key_digest") != hashlib.sha512(old_key).hexdigest():
        return False
    # The caller reads the top-level new_key; it must be the signed one.
    if rekey.get("new_key") != fields.get("new_key"):
        return False
    if _digest(fields) != digest:
        return False
    return PQCSigner.verify_message(digest, signature, signer_public_key_hex, context=CTX)
