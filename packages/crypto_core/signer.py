# -*- coding: utf-8 -*-
"""
Harmos signer interface (frozen research tree).

The classical implementation that used to live here has been removed. It signed with
Ed25519 and, when that library was missing, fell back to an HMAC-SHA3-512 tag. Its
fallback verifier also accepted any signature of sufficient length. None of that
satisfies the post-quantum constraints, so the module now fails closed:

* Constructing a signer raises ``PostQuantumBindingError``.
* ``sign_payload`` and ``sign`` raise ``PostQuantumBindingError``.
* Every verification returns ``False``.

The production signer is ``harmos.lib.merkle.PQCSigner`` (ML-DSA-87, FIPS 204). The
classes and function names below stay so that existing imports still resolve. Their
behaviour is now refusal.
"""
from typing import Dict, Optional


class PostQuantumBindingError(RuntimeError):
    """Raised when a signature would have to be produced without a post-quantum binding."""


_REFUSAL = (
    "packages/crypto_core has no post-quantum signing binding. "
    "Use harmos.lib.merkle.PQCSigner (ML-DSA-87)."
)


class PQCSigner:
    """Fail-closed placeholder for the post-quantum signer interface."""

    def __init__(self, private_seed: Optional[str] = None) -> None:
        raise PostQuantumBindingError(_REFUSAL)

    def _build_envelope(self, payload_digest: str, public_key_hex: str) -> bytes:
        raise PostQuantumBindingError(_REFUSAL)

    def sign_payload(self, payload_digest: str) -> Dict[str, str]:
        raise PostQuantumBindingError(_REFUSAL)

    def verify_signature(self, payload_digest: str, signature: str, public_key: str) -> bool:
        return False

    @classmethod
    def verify_signature_static(cls, payload_digest: str, signature: str, public_key: str) -> bool:
        return False

    def sign(self, data: bytes | str) -> str:
        raise PostQuantumBindingError(_REFUSAL)

    def verify(self, data: bytes | str, signature: str, public_key: str) -> bool:
        return False
