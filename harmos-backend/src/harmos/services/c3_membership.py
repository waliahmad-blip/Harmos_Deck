# -*- coding: utf-8 -*-
"""C3 membership: genesis-signed certificates for conduit nodes.

A certificate binds a node identity to its ML-DSA-87 public key, key class and a
monotonic sequence. It is signed by the Genesis root under a dedicated context.
Verification pins the Genesis root out of band and never trusts a carried key.

Post-quantum public-key layer: ML-DSA-87 (FIPS 204). No classical component.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

from harmos.lib.merkle import PQCSigner

CTX: bytes = b"HARMOS-SIG-V2:conduit:membership"
PUBLIC_KEY_HEX_LEN: int = 5184
SIGNATURE_HEX_LEN: int = 9254
REQUIRED_FIELDS: frozenset[str] = frozenset(
    {"node_id", "public_key_hex", "key_class", "sequence"})


class C3MembershipError(ValueError):
    """A membership certificate is malformed or does not verify. Fail closed."""


def _digest(fields: Mapping[str, Any]) -> str:
    canonical = json.dumps(dict(fields), sort_keys=True, separators=(",", ":"))
    return hashlib.sha512(canonical.encode("utf-8")).hexdigest()


def build_certificate(genesis: PQCSigner, fields: Mapping[str, Any]) -> dict[str, Any]:
    if set(fields) != REQUIRED_FIELDS:
        raise C3MembershipError("certificate fields do not match the schema exactly")
    node_id = fields["node_id"]
    public_key_hex = fields["public_key_hex"]
    key_class = fields["key_class"]
    sequence = fields["sequence"]
    if not isinstance(node_id, str) or not node_id or len(node_id) > 128:
        raise C3MembershipError("node_id must be 1..128 characters")
    if not isinstance(public_key_hex, str) or len(public_key_hex) != PUBLIC_KEY_HEX_LEN:
        raise C3MembershipError(f"public key must be {PUBLIC_KEY_HEX_LEN} hex characters")
    if not isinstance(key_class, str) or key_class not in ("DEV", "PROD"):
        raise C3MembershipError("key_class must be DEV or PROD")
    if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence < 1:
        raise C3MembershipError("sequence must be a positive integer")
    body = {
        "node_id": node_id,
        "public_key_hex": public_key_hex,
        "key_class": key_class,
        "sequence": sequence,
    }
    digest = _digest(body)
    signature = genesis.sign(digest, context=CTX)
    return {"fields": body, "digest": digest, "signature": signature}


def verify_certificate(cert: Mapping[str, Any], genesis_public_key_hex: str) -> bool:
    if not genesis_public_key_hex:
        raise C3MembershipError("a pinned Genesis root is required to verify a certificate")
    if len(genesis_public_key_hex) != PUBLIC_KEY_HEX_LEN:
        raise C3MembershipError(f"Genesis root must be {PUBLIC_KEY_HEX_LEN} hex characters")
    try:
        fields = cert["fields"]
        digest = cert["digest"]
        signature = cert["signature"]
    except (KeyError, TypeError):
        return False
    if set(fields) != REQUIRED_FIELDS:
        return False
    if _digest(fields) != digest:
        return False
    if not isinstance(signature, str) or len(signature) != SIGNATURE_HEX_LEN:
        return False
    return PQCSigner.verify_message(digest, signature, genesis_public_key_hex, context=CTX)
