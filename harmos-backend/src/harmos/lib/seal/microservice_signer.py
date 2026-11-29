# -*- coding: utf-8 -*-
"""MicroserviceSigner — PQCSigner-compatible interface backed by Rust microservice.

Drop-in replacement for PQCSigner when HARMOS_SEAL_USE_MICROSERVICE=1.
Same interface: sign(data, context), public_key_hex, fingerprint.

The microservice runs on 127.0.0.1:8092 with its own liboqs 0.13.0.
Python backend uses liboqs 0.16.0. Separate processes, no conflict.
"""
from __future__ import annotations
from typing import Optional

from harmos.lib import seal_microservice_client as _ms


class MicroserviceSignerError(Exception):
    """Raised when the microservice is unavailable or fails."""


class MicroserviceSigner:
    """PQCSigner-compatible interface backed by the Rust microservice."""

    def __init__(self) -> None:
        h = _ms.health()
        if h is None:
            raise MicroserviceSignerError(
                "seal microservice not available on 127.0.0.1:8092")
        self._public_key_hex = h.get("public_key_hex", "")
        self._fingerprint = h.get("fingerprint", "")
        self._algorithm = h.get("algorithm", "ML-DSA-87")
        if not self._public_key_hex:
            raise MicroserviceSignerError(
                "microservice health missing public_key_hex")

    @property
    def public_key_hex(self) -> str:
        return self._public_key_hex

    @property
    def fingerprint(self) -> str:
        return self._fingerprint

    @property
    def algorithm(self) -> str:
        return self._algorithm

    def sign(self, data: bytes, context: bytes = b"") -> str:
        """Sign data with context. Returns hex signature."""
        result = _ms.sign(data, context)
        if result is None:
            raise MicroserviceSignerError("microservice sign failed")
        return result["signature_hex"]

    def verify(
        self, data: bytes, signature_hex: str, context: bytes = b"",
    ) -> bool:
        """Verify signature with this signer's public key."""
        ok = _ms.verify(
            data, signature_hex, self._public_key_hex, context)
        if ok is None:
            raise MicroserviceSignerError("microservice verify failed")
        return ok

    @staticmethod
    def verify_static(
        data: bytes, signature_hex: str, public_key_hex: str,
        context: bytes = b"",
    ) -> bool:
        """Verify signature with explicit public key."""
        ok = _ms.verify(data, signature_hex, public_key_hex, context)
        if ok is None:
            raise MicroserviceSignerError("microservice verify failed")
        return ok
