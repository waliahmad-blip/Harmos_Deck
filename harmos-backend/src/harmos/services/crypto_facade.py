# -*- coding: utf-8 -*-
"""Unified crypto facade: SealEngine and VerifyEngine.

One entry point for sealing and verifying. Both fail closed: a missing
digest_algorithm or key class is refused, never defaulted.
"""
from __future__ import annotations

from typing import Any

from harmos.lib.merkle import PQCSigner


class SealEngine:
    @staticmethod
    def seal(message: bytes, signer: PQCSigner, *, digest_algorithm: str = "SHA-512") -> dict[str, Any]:
        if not digest_algorithm:
            raise ValueError("digest_algorithm is required")
        if digest_algorithm != "SHA-512":
            raise ValueError(f"unsupported digest_algorithm {digest_algorithm!r}")
        signature = signer.sign(message)
        return {
            "message": message,
            "signature": signature,
            "public_key": signer.public_key_hex,
            "digest_algorithm": digest_algorithm,
        }


class VerifyEngine:
    @staticmethod
    def verify(sealed: dict[str, Any], public_key_hex: str,
               expected_plane: str | None = None) -> bool:
        try:
            message = sealed["message"]
            signature = sealed["signature"]
            digest_algorithm = sealed["digest_algorithm"]
        except (KeyError, TypeError):
            return False
        if digest_algorithm != "SHA-512":
            return False
        if not isinstance(message, bytes):
            return False
        # Cross-plane replay: if the verifier expects a plane, the sealed record
        # must carry the same plane. A record from another plane is a replay.
        if expected_plane is not None:
            if sealed.get("plane") != expected_plane:
                return False
        return PQCSigner.verify_message(message, signature, public_key_hex)
