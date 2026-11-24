# -*- coding: utf-8 -*-
"""Seal envelope v1 — its own family, its own domain separator.

The deal chain's envelope (HARMOS-BAZAR-EVENT-V1) is frozen and byte-
identical; this is a SEPARATE family so the two never cross-verify. The
leaf formula is still models.bazar.merkle_leaf — one formula, imported,
not re-derived.
"""
from __future__ import annotations

import hashlib
from typing import Any, Final, Mapping, Sequence

from harmos.models.bazar import merkle_leaf

from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM,
    BAZAR_EVENT_DIGEST,
    STATE_SCHEMA_VERSION,
)
from harmos.lib.seal.canonical import (
    NONE_MARKER,
    canonical_bytes,
    normalize_snapshot,
    normalize_timestamp,
    payload_digest,
    state_digest,
)
from harmos.lib.seal.exceptions import SealPayloadError

__all__ = [
    "SEAL_EVENT_VERSION", "SEAL_EVENT_ALGORITHM", "SEAL_EVENT_DIGEST",
    "SEAL_EVENT_CONTEXT", "SEAL_EVENT_DOMAIN", "SEAL_STATE_SCHEMA_VERSION",
    "PLANES", "ACTOR_TYPES", "GENESIS_PREV", "REQUIRED_EVENT_FIELDS",
    "build_envelope", "leaf_hash",
]

SEAL_EVENT_VERSION: Final[str] = "HARMOS-SEAL-EVENT-V1"
SEAL_EVENT_ALGORITHM: Final[str] = BAZAR_EVENT_ALGORITHM
SEAL_EVENT_DIGEST: Final[str] = BAZAR_EVENT_DIGEST
SEAL_EVENT_CONTEXT: Final[bytes] = b"HARMOS-SIG-V2:seal:event"
SEAL_EVENT_DOMAIN: Final[bytes] = b"HARMOS-SEAL-EVENT/v1-sha512\x00"
SEAL_STATE_SCHEMA_VERSION: Final[int] = STATE_SCHEMA_VERSION

# A plane is a signing scope. Adding one is a deliberate act: it needs its
# own delegated key, or the writer fails closed.
PLANES: Final[frozenset[str]] = frozenset({
    "bazar", "custody", "identity", "verdict", "agora", "conduit",
    "sentinel", "ask", "oracle", "stamp", "proof",
})

ACTOR_TYPES: Final[frozenset[str]] = frozenset({
    "human_session", "service_principal", "system_cron", "delegated_agent",
    "external_webhook",
})

GENESIS_PREV: Final[str] = "0" * 128

REQUIRED_EVENT_FIELDS: Final[frozenset[str]] = frozenset({
    "envelope_version", "algorithm_id", "digest_algorithm", "key_class",
    "key_id", "plane", "object_type", "object_id", "realm_id",
    "event_sequence", "chain_length", "event_type", "actor_type",
    "actor_id", "actor_assertion_digest", "occurred_at", "recorded_at",
    "payload_digest", "prev_leaf_hash", "state_schema_version",
    "old_state_hash", "new_state_hash", "causal_refs_digest",
})

_HEX128: Final[int] = 128


def _hex128(value: Any, label: str) -> str:
    if not isinstance(value, str) or len(value) != _HEX128:
        raise SealPayloadError(f"{label} must be {_HEX128} hex chars")
    try:
        int(value, 16)
    except ValueError as exc:
        raise SealPayloadError(f"{label} is not hex") from exc
    return value


def build_envelope(
    *,
    plane: str,
    object_type: str,
    object_id: str,
    realm_id: str,
    event_sequence: int,
    chain_length: int,
    event_type: str,
    actor_type: str,
    actor_id: str,
    actor_assertion_digest: str,
    occurred_at: Any,
    payload: Mapping[str, Any],
    prev_leaf_hash: str,
    old_state: Mapping[str, Any] | None,
    new_state: Mapping[str, Any] | None,
    key_id: str,
    key_class: str,
    causal_refs: Sequence[Mapping[str, Any]] = (),
    recorded_at: Any | None = None,
) -> dict:
    """Build a complete, normalized envelope. Nothing signs here."""
    if plane not in PLANES:
        raise SealPayloadError(f"unknown plane {plane!r}")
    if actor_type not in ACTOR_TYPES:
        raise SealPayloadError(f"unknown actor_type {actor_type!r}")
    if event_sequence < 0:
        raise SealPayloadError("event_sequence must be >= 0")
    if chain_length < 1:
        raise SealPayloadError("chain_length must be >= 1")
    if event_sequence == 0 and prev_leaf_hash != GENESIS_PREV:
        raise SealPayloadError("sequence 0 must carry the genesis prev hash")
    if event_sequence > 0:
        _hex128(prev_leaf_hash, "prev_leaf_hash")
    _hex128(actor_assertion_digest, "actor_assertion_digest")

    old = normalize_snapshot(old_state or {})
    new = normalize_snapshot(new_state or {})
    refs = normalize_snapshot({"refs": list(causal_refs)})
    stamp = normalize_timestamp(occurred_at)
    recorded = normalize_timestamp(recorded_at if recorded_at is not None else occurred_at)

    body = {
        "envelope_version": SEAL_EVENT_VERSION,
        "algorithm_id": SEAL_EVENT_ALGORITHM,
        "digest_algorithm": SEAL_EVENT_DIGEST,
        "key_class": key_class,
        "key_id": key_id,
        "plane": plane,
        "object_type": object_type,
        "object_id": object_id,
        "realm_id": realm_id,
        "event_sequence": event_sequence,
        "chain_length": chain_length,
        "event_type": event_type,
        "actor_type": actor_type,
        "actor_id": actor_id,
        "actor_assertion_digest": actor_assertion_digest,
        "occurred_at": stamp,
        "recorded_at": recorded,
        "payload_digest": payload_digest(payload),
        "prev_leaf_hash": prev_leaf_hash,
        "state_schema_version": SEAL_STATE_SCHEMA_VERSION,
        "old_state_hash": state_digest(old),
        "new_state_hash": state_digest(new),
        "causal_refs_digest": hashlib.sha512(
            canonical_bytes(refs)).hexdigest(),
    }
    missing = REQUIRED_EVENT_FIELDS - set(body)
    if missing:
        raise SealPayloadError(f"envelope missing {sorted(missing)}")
    return body


def leaf_hash(body: Mapping[str, Any], occurred_at: Any) -> str:
    """The leaf: same formula as the deal chain, canonical envelope."""
    return merkle_leaf(
        str(body["prev_leaf_hash"]),
        str(body["event_type"]),
        canonical_bytes(body).decode("utf-8"),
        float(body["occurred_at"]),
    )
