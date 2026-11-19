# -*- coding: utf-8 -*-
"""ML-DSA-87 public keys as JWK (RFC 9964 AKP).

Source: RFC 9964 (IETF Standards Track), section 3 (AKP key type) and
section 5 (ML-DSA algorithms). For ML-DSA-87 the `pub` parameter is the
raw FIPS 204 public key, 2592 bytes, base64url-encoded without padding.
The `alg` parameter is "ML-DSA-87". Table 1 of RFC 9964 gives the size.

This module refuses anything that is not a 2592-byte ML-DSA-87 key. A
classical key (for example a 32-byte key) is never converted, never
labelled, and never published under this JWK form.
"""
from __future__ import annotations

import base64
import re
from typing import Any, Final

__all__ = ["MLDSA87_PUBLIC_KEY_BYTES", "MLDSA87_PUBLIC_KEY_HEX_LEN",
           "AKP_KTY", "AKP_ALG_MLDSA87", "akp_jwk_for_mldsa87"]

MLDSA87_PUBLIC_KEY_BYTES: Final[int] = 2592
MLDSA87_PUBLIC_KEY_HEX_LEN: Final[int] = MLDSA87_PUBLIC_KEY_BYTES * 2
AKP_KTY: Final[str] = "AKP"
AKP_ALG_MLDSA87: Final[str] = "ML-DSA-87"

_HEX: Final[re.Pattern[str]] = re.compile(r"[0-9a-f]+")


def akp_jwk_for_mldsa87(public_key_hex: str) -> dict[str, Any]:
    """Return the RFC 9964 AKP JWK for a 5184-hex ML-DSA-87 public key.

    Raises ValueError for any other input. There is no fallback.
    """
    if not isinstance(public_key_hex, str):
        raise ValueError("public key must be a hex string")
    if len(public_key_hex) != MLDSA87_PUBLIC_KEY_HEX_LEN:
        raise ValueError(
            f"ML-DSA-87 public key must be exactly {MLDSA87_PUBLIC_KEY_HEX_LEN} "
            f"lowercase hex characters, got {len(public_key_hex)}")
    if _HEX.fullmatch(public_key_hex) is None:
        raise ValueError("ML-DSA-87 public key must be lowercase hex")
    raw = bytes.fromhex(public_key_hex)
    if len(raw) != MLDSA87_PUBLIC_KEY_BYTES:
        raise ValueError("ML-DSA-87 public key length invariant violated")
    pub = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    return {"kty": AKP_KTY, "alg": AKP_ALG_MLDSA87, "pub": pub}
