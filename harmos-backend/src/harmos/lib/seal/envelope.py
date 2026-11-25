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


from harmos.lib.bazar_event_seal import (
    _REQUIRED_EVENT_FIELDS as _BAZAR_REQUIRED_FIELDS,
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
    "seal_transcript_bytes", "sign_seal_event",
    "verify_seal_event",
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
    "sentinel", "ask", "oracle", "stamp", "proof", "citadel",
})

# The transcript validates this vocabulary, so it is the deal chain's:
# platform | tenant | agent | court | system. Finer-grained actor naming
# rides in actor_id.
ACTOR_TYPES: Final[frozenset[str]] = frozenset(
    {"platform", "tenant", "agent", "court", "system"})

GENESIS_PREV: Final[str] = "0" * 128

# The transcript signer refuses any field set that is not exactly this,
# so we adopt it verbatim: deal_id carries the object id, and causal refs
# ride inside the signed payload instead of a separate digest.
REQUIRED_EVENT_FIELDS: Final[frozenset[str]] = _BAZAR_REQUIRED_FIELDS

_HEX128: Final[int] = 128


def _merkle_leaf(*args: Any, **kwargs: Any) -> str:
    """Deferred import: models load this module before they finish loading."""
    from harmos.models.bazar import merkle_leaf
    return merkle_leaf(*args, **kwargs)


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
    signed_payload = dict(payload)
    if causal_refs:
        signed_payload["_causal_refs"] = list(causal_refs)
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
        "deal_id": object_id,
        "realm_id": realm_id,
        "event_sequence": event_sequence,
        "chain_length": chain_length,
        "event_type": event_type,
        "actor_type": actor_type,
        "actor_id": actor_id,
        "actor_assertion_digest": actor_assertion_digest,
        "occurred_at": stamp,
        "recorded_at": recorded,
        "payload_digest": payload_digest(signed_payload),
        "prev_leaf_hash": prev_leaf_hash,
        "state_schema_version": SEAL_STATE_SCHEMA_VERSION,
        "old_state_hash": state_digest(old),
        "new_state_hash": state_digest(new),
    }
    missing = REQUIRED_EVENT_FIELDS - set(body)
    if missing:
        raise SealPayloadError(f"envelope missing {sorted(missing)}")
    return body


def leaf_hash(body: Mapping[str, Any], occurred_at: Any) -> str:
    """The leaf: same formula as the deal chain, canonical envelope."""
    return _merkle_leaf(
        str(body["prev_leaf_hash"]),
        str(body["event_type"]),
        canonical_bytes(body).decode("utf-8"),
        float(body["occurred_at"]),
    )


def _lp(value: bytes) -> bytes:
    return len(value).to_bytes(8, "big") + value


def seal_transcript_bytes(body: Mapping[str, Any]) -> bytes:
    """Domain-tagged, length-prefixed transcript over every required field.

    Mirrors the deal transcript exactly, but with the seal domain so a
    custody or identity event can never be mistaken for a deal event.
    """
    from harmos.lib.seal.exceptions import SealPayloadError as _Err

    if set(body) != REQUIRED_EVENT_FIELDS:
        raise _Err("event body fields do not match the schema exactly")
    if body["envelope_version"] != SEAL_EVENT_VERSION:
        raise _Err("unknown envelope version")
    if body["algorithm_id"] != SEAL_EVENT_ALGORITHM:
        raise _Err("unknown algorithm_id — no fallback")
    if body["digest_algorithm"] != SEAL_EVENT_DIGEST:
        raise _Err("missing or unknown digest_algorithm")
    if body["plane"] not in PLANES:
        raise _Err(f"unknown plane {body['plane']!r}")
    if body["actor_type"] not in ACTOR_TYPES:
        raise _Err(f"unknown actor_type {body['actor_type']!r}")
    for label in ("object_type", "object_id_", "key_id", "realm_id",
                  "event_type", "actor_id", "occurred_at", "recorded_at",
                  "payload_digest", "old_state_hash", "new_state_hash"):
        key = "deal_id" if label == "object_id_" else label
        value = body.get(key)
        if not isinstance(value, str) or not value or len(value) > 512:
            raise _Err(f"{key} must be a non-empty string <= 512 chars")
    if not isinstance(body["event_sequence"], int) or isinstance(
            body["event_sequence"], bool) or body["event_sequence"] < 0:
        raise _Err("event_sequence must be a non-negative integer")
    if body["chain_length"] != body["event_sequence"] + 1:
        raise _Err("chain_length must be event_sequence + 1")
    fields = tuple(str(body[k]) for k in sorted(REQUIRED_EVENT_FIELDS))
    return SEAL_EVENT_DOMAIN + b"".join(_lp(f.encode("utf-8")) for f in fields)


def sign_seal_event(signer, body: Mapping[str, Any]) -> str:
    return signer.sign(seal_transcript_bytes(body), context=SEAL_EVENT_CONTEXT)


def verify_seal_event(record: Mapping[str, Any], *,
                      signer_public_key_hex: str) -> bool:
    from harmos.lib.merkle import PQCSigner
    try:
        if set(record) != {"body", "signature"}:
            return False
        message = seal_transcript_bytes(record["body"])
        return PQCSigner.verify_message(
            message, record["signature"], signer_public_key_hex,
            context=SEAL_EVENT_CONTEXT)
    except Exception:  # noqa: BLE001 — verification never raises
        return False
