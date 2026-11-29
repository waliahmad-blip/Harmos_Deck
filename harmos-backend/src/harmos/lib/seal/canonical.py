# -*- coding: utf-8 -*-
"""Canonical encoding for signed seal bytes.

One encoding exists and it is not ours: it is the one the deal chain
already uses. `canonical_json_bytes` comes from harmos.lib.merkle and
`_normalize_payload` from harmos.lib.bazar_event_seal — the private name
is imported deliberately, because a second implementation would be a
second encoding and the two would drift.

Rules, inherited and not negotiable:
- booleans are refused (platform repr drift),
- floats become fixed 6-decimal strings,
- money is integer minor units, exact or refused,
- None becomes the literal "null",
- unknown types are refused.
"""
from __future__ import annotations

import hashlib
from typing import Any, Final, Mapping

from harmos.lib.bazar_event_seal import (
    MINOR_SCALE,
    _normalize_payload,
    normalize_money,
    normalize_timestamp,
)
from harmos.lib.merkle import canonical_json_bytes

from harmos.lib.seal.exceptions import CanonicalizationError, SealPayloadError
from harmos.lib.rust_bridge import canonical_hash as _rust_canonical_hash
from harmos.lib import seal_microservice_client as _ms

__all__ = [
    "MINOR_SCALE", "NONE_MARKER",
    "normalize_money", "normalize_timestamp", "normalize_value",
    "normalize_snapshot", "canonical_bytes", "payload_digest",
    "state_digest", "require_str",
]

NONE_MARKER: Final[str] = "NONE"


def _wrap(exc: Exception) -> CanonicalizationError:
    return CanonicalizationError(str(exc))


def normalize_value(value: Any) -> Any:
    """Normalize any payload value for signed bytes."""
    try:
        return _normalize_payload(value)
    except Exception as exc:  # noqa: BLE001 — re-raised in our taxonomy
        raise _wrap(exc) from exc


def normalize_snapshot(snapshot: Mapping[str, Any]) -> dict:
    """Normalize a state snapshot. Keys must be strings."""
    if not isinstance(snapshot, Mapping):
        raise CanonicalizationError(
            f"snapshot must be a mapping, got {type(snapshot).__name__}")
    out = {}
    for key, value in snapshot.items():
        if not isinstance(key, str):
            raise CanonicalizationError(f"snapshot key {key!r} is not a string")
        out[key] = normalize_value(value)
    return out


def canonical_bytes(value: Any) -> bytes:
    """Canonical JSON bytes of an ALREADY normalized structure."""
    try:
        return canonical_json_bytes(value)
    except Exception as exc:  # noqa: BLE001
        raise _wrap(exc) from exc


def payload_digest(payload: Mapping[str, Any]) -> str:
    """SHA-512 over the canonical form of a normalized payload."""
    return _rust_canonical_hash(canonical_bytes(normalize_value(dict(payload or {}))))


def state_digest(snapshot: Mapping[str, Any]) -> str:
    """SHA-512 over the canonical form of a normalized snapshot."""
    return _rust_canonical_hash(canonical_bytes(normalize_snapshot(snapshot)))


def require_str(value: Any, label: str, max_len: int) -> str:
    if not isinstance(value, str) or not value:
        raise SealPayloadError(f"{label} must be a non-empty string")
    if len(value) > max_len:
        raise SealPayloadError(f"{label} exceeds {max_len} chars")
    return value
