# -*- coding: utf-8 -*-
"""Signed Bazar deal-event envelopes — one chain, trusted keys, no floats.

Stage 7c (founder-approved 2026-11-19). The existing bazar_deal_events
chain is the ONE evidence system; this module adds the ML-DSA-87 envelope
for new events. Legacy events stay unsigned and labelled NONE — never
retro-signed, never relabelled.

Doctrine:
- ML-DSA-87 (FIPS 204), SHA-512 (FIPS 180-4), context <=255 bytes.
- One canonical encoding: harmos.lib.merkle.canonical_json_bytes for
  payloads; u64-BE length prefixes for the transcript; money as integer
  minor units; timestamps as fixed-scale decimal strings. FLOATS AND BOOLS
  ARE REFUSED in signed bytes — platform-repr drift is a cross-implementation
  KAT hazard.
- Every field required; missing digest_algorithm or algorithm_id = refuse.
- The signature attests that Harmos RECORDED the event — not that an
  actor's assertion is true, and not freshness (truncation of a valid
  prefix still verifies until a trusted checkpoint binds the head).
- Signer trust is out-of-band: a Genesis-signed delegation cert pinned to
  the same root as G3. A key carried inside an event is NEVER trusted.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Final, Mapping

from harmos.lib.merkle import PQCSigner, canonical_json_bytes

__all__ = [
    "BAZAR_EVENT_VERSION", "BAZAR_EVENT_ALGORITHM", "BAZAR_EVENT_DIGEST",
    "BAZAR_EVENT_CONTEXT", "BAZAR_EVENT_DOMAIN",
    "BAZAR_DELEGATION_CONTEXT", "BAZAR_DELEGATION_DOMAIN",
    "STATE_SCHEMA_VERSION", "MINOR_SCALE",
    "BazarEventSealError",
    "normalize_money", "normalize_timestamp",
    "event_payload_digest", "state_snapshot_digest",
    "event_transcript_bytes", "delegation_transcript_bytes",
    "sign_event", "sign_delegation", "verify_event_signature",
    "verify_delegation", "delegation_bundle_entry",
]

BAZAR_EVENT_VERSION: Final[str] = "HARMOS-BAZAR-EVENT-V1"
BAZAR_EVENT_ALGORITHM: Final[str] = "MLDSA87"
BAZAR_EVENT_DIGEST: Final[str] = "SHA-512"
BAZAR_EVENT_CONTEXT: Final[bytes] = b"HARMOS-SIG-V2:bazar:deal-event"
BAZAR_EVENT_DOMAIN: Final[bytes] = b"HARMOS-BAZAR-EVENT/v1-sha512\x00"
BAZAR_DELEGATION_CONTEXT: Final[bytes] = b"HARMOS-SIG-V2:bazar:signer-delegation"
BAZAR_DELEGATION_DOMAIN: Final[bytes] = b"HARMOS-BAZAR-DELEGATION/v1-sha512\x00"
# 2 since 2026-11-29: bazar_realms gained owner_tenant_id, which the
# mapper-generated snapshot now covers. Events signed before that date carry 1
# and verify against their own stored value; the verifier reads the version off
# the event, never off this constant. Bumping it is how a reader tells which
# shape was signed.
STATE_SCHEMA_VERSION: Final[int] = 2
MINOR_SCALE: Final[int] = 1_000_000

_REQUIRED_EVENT_FIELDS: Final[frozenset[str]] = frozenset({
    "envelope_version", "algorithm_id", "digest_algorithm", "key_class",
    "key_id", "plane", "object_type", "realm_id", "deal_id",
    "event_sequence", "chain_length", "event_type", "actor_type",
    "actor_id", "actor_assertion_digest", "occurred_at", "recorded_at",
    "payload_digest", "prev_leaf_hash", "state_schema_version",
    "old_state_hash", "new_state_hash",
})

_REQUIRED_DELEGATION_FIELDS: Final[frozenset[str]] = frozenset({
    "envelope_version", "algorithm_id", "digest_algorithm", "key_class",
    "key_id", "public_key_hex", "plane", "realm_scope", "sequence",
    "valid_from", "valid_until",
})

_ACTOR_TYPES: Final[frozenset[str]] = frozenset(
    {"platform", "tenant", "agent", "court", "system"})
_NONE_MARKER: Final[str] = "NONE"


class BazarEventSealError(ValueError):
    """A signed-event or delegation input is malformed. Fail closed."""


def _lp(value: bytes) -> bytes:
    return len(value).to_bytes(8, "big") + value


def _require_str(value: Any, label: str, max_len: int) -> str:
    if not isinstance(value, str) or not value or len(value) > max_len:
        raise BazarEventSealError(f"{label} must be a non-empty string <= {max_len} chars")
    return value


def normalize_money(value: Any) -> int:
    """Money to integer minor units via Decimal(str(value)) — exact or refuse."""
    if isinstance(value, bool):
        raise BazarEventSealError("boolean is not money")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise BazarEventSealError(f"not a decimal amount: {value!r}") from exc
    if not dec.is_finite():
        raise BazarEventSealError("money must be finite")
    scaled = dec * MINOR_SCALE
    if scaled != scaled.to_integral_value():
        raise BazarEventSealError(f"money {value!r} exceeds 6-decimal precision")
    return int(scaled)


def normalize_timestamp(value: Any) -> str:
    """Epoch seconds to a fixed 6-decimal string. Floats are stringified
    through Decimal — never binary-expanded — so one encoding exists."""
    if isinstance(value, bool):
        raise BazarEventSealError("boolean is not a timestamp")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise BazarEventSealError(f"not a timestamp: {value!r}") from exc
    if not dec.is_finite():
        raise BazarEventSealError("timestamp must be finite")
    return f"{dec.quantize(Decimal('0.000001')):f}"


def _normalize_payload(value: Any) -> Any:
    """Recursively normalize a payload for signed bytes: floats become
    exact 6-decimal strings, ints/strings pass, null becomes the string
    "null", dicts/lists recurse, anything else refuses."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        raise BazarEventSealError("booleans are outside the signed vocabulary")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return value
    if isinstance(value, float):
        return normalize_timestamp(value)
    if isinstance(value, Mapping):
        return {k: _normalize_payload(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize_payload(v) for v in value]
    raise BazarEventSealError(
        f"{type(value).__name__} has no signed payload encoding")


def event_payload_digest(payload: Mapping[str, Any]) -> str:
    """SHA-512 over the canonical JSON encoding of the NORMALIZED payload.

    Floats are converted to exact 6-decimal strings before encoding —
    the canonical encoder refuses raw floats (platform-repr drift).
    """
    return hashlib.sha512(
        canonical_json_bytes(_normalize_payload(dict(payload)))).hexdigest()


def state_snapshot_digest(snapshot: Mapping[str, Any]) -> str:
    """SHA-512 over the canonical JSON encoding of a normalized snapshot.

    The snapshot must ALREADY be normalized (money as minor-unit ints,
    timestamps as fixed strings, nullables explicit) — this function
    refuses floats and bools via the canonical encoder.
    """
    return hashlib.sha512(canonical_json_bytes(dict(snapshot))).hexdigest()


def _transcript(domain: bytes, fields: tuple[str, ...]) -> bytes:
    return domain + b"".join(_lp(f.encode("utf-8")) for f in fields)


def event_transcript_bytes(body: Mapping[str, Any]) -> bytes:
    """Domain-tagged, length-prefixed transcript over every required field."""
    if set(body) != _REQUIRED_EVENT_FIELDS:
        raise BazarEventSealError("event body fields do not match the schema exactly")
    if body["envelope_version"] != BAZAR_EVENT_VERSION:
        raise BazarEventSealError("unknown event envelope version")
    if body["algorithm_id"] != BAZAR_EVENT_ALGORITHM:
        raise BazarEventSealError("unknown algorithm_id — no fallback")
    if body["digest_algorithm"] != BAZAR_EVENT_DIGEST:
        raise BazarEventSealError("missing or unknown digest_algorithm — refuse")
    if body["plane"] != "bazar" or body["object_type"] != "deal-event":
        raise BazarEventSealError("plane/object_type mismatch — refuse")
    if body["actor_type"] not in _ACTOR_TYPES:
        raise BazarEventSealError(f"unknown actor_type {body['actor_type']!r}")
    if not isinstance(body["event_sequence"], int) or isinstance(body["event_sequence"], bool):
        raise BazarEventSealError("event_sequence must be an integer")
    if not isinstance(body["chain_length"], int) or isinstance(body["chain_length"], bool):
        raise BazarEventSealError("chain_length must be an integer")
    if body["event_sequence"] != body["chain_length"]:
        raise BazarEventSealError("event_sequence must equal chain_length")
    if body["event_sequence"] < 1:
        raise BazarEventSealError("event_sequence is 1-based")
    if not isinstance(body["state_schema_version"], int) or body["state_schema_version"] < 1:
        raise BazarEventSealError("state_schema_version must be a positive integer")
    for label in ("key_id", "realm_id", "deal_id", "event_type",
                  "actor_id", "occurred_at", "recorded_at",
                  "payload_digest", "old_state_hash", "new_state_hash"):
        _require_str(body[label], label, 512)
    # prev_leaf_hash: the genesis value is the empty string (seq 1).
    if not isinstance(body["prev_leaf_hash"], str) or len(body["prev_leaf_hash"]) > 512:
        raise BazarEventSealError("prev_leaf_hash must be a string <= 512 chars")
    if body["actor_assertion_digest"] != _NONE_MARKER and len(body["actor_assertion_digest"]) != 128:
        raise BazarEventSealError("actor_assertion_digest must be 128 hex or the NONE marker")
    fields = tuple(str(body[k]) for k in sorted(_REQUIRED_EVENT_FIELDS))
    return _transcript(BAZAR_EVENT_DOMAIN, fields)


def delegation_transcript_bytes(body: Mapping[str, Any]) -> bytes:
    """Genesis-signed delegation transcript for a Bazar event signer."""
    if set(body) != _REQUIRED_DELEGATION_FIELDS:
        raise BazarEventSealError("delegation body fields do not match the schema exactly")
    if body["envelope_version"] != BAZAR_EVENT_VERSION:
        raise BazarEventSealError("unknown delegation envelope version")
    if body["algorithm_id"] != BAZAR_EVENT_ALGORITHM:
        raise BazarEventSealError("unknown algorithm_id — no fallback")
    if body["digest_algorithm"] != BAZAR_EVENT_DIGEST:
        raise BazarEventSealError("missing or unknown digest_algorithm — refuse")
    if body["plane"] != "bazar":
        raise BazarEventSealError("delegation plane must be bazar")
    if not isinstance(body["sequence"], int) or isinstance(body["sequence"], bool) or body["sequence"] < 1:
        raise BazarEventSealError("delegation sequence must be a positive integer")
    if len(body["public_key_hex"]) != 5184:
        raise BazarEventSealError("delegation public key must be 5184 hex")
    fields = tuple(str(body[k]) for k in sorted(_REQUIRED_DELEGATION_FIELDS))
    return _transcript(BAZAR_DELEGATION_DOMAIN, fields)


@dataclass(frozen=True)
class SignedEvent:
    body: dict[str, Any]
    signature_hex: str


@dataclass(frozen=True)
class SignedDelegation:
    body: dict[str, Any]
    signature_hex: str


def sign_event(signer: PQCSigner, body: Mapping[str, Any]) -> SignedEvent:
    """Sign a validated event body. Caller holds the row lock."""
    message = event_transcript_bytes(body)
    return SignedEvent(body=dict(body),
                        signature_hex=signer.sign(message, context=BAZAR_EVENT_CONTEXT))


def sign_delegation(genesis: PQCSigner, body: Mapping[str, Any]) -> SignedDelegation:
    """Genesis signs a Bazar signer delegation."""
    message = delegation_transcript_bytes(body)
    return SignedDelegation(body=dict(body),
                             signature_hex=genesis.sign(message, context=BAZAR_DELEGATION_CONTEXT))


def verify_event_signature(record: Mapping[str, Any], *,
                           signer_public_key_hex: str) -> bool:
    """Verify an event signature against an OUT-OF-BAND trusted key.

    The key NEVER comes from the record — a carried key is self-attestation.
    """
    try:
        if set(record) != {"body", "signature"}:
            return False
        message = event_transcript_bytes(record["body"])
        return PQCSigner.verify_message(
            message, record["signature"], signer_public_key_hex,
            context=BAZAR_EVENT_CONTEXT)
    except (KeyError, TypeError, ValueError, BazarEventSealError):
        return False


def verify_delegation(record: Mapping[str, Any], *,
                      genesis_public_key_hex: str) -> bool:
    """Verify a Genesis delegation against an OUT-OF-BAND pinned root.

    The Genesis key NEVER comes from the record or from the database row.
    A delegation that carries its own root is self-attestation: anyone can
    mint a keypair, sign a delegation with it, and store both. Only a root
    pinned outside the data being verified makes the delegation evidence.

    Returns False on any malformed input, wrong field set, unknown envelope
    version, unknown algorithm, missing digest_algorithm, wrong plane, or a
    signature that does not verify. Never raises.
    """
    try:
        if set(record) != {"body", "signature"}:
            return False
        message = delegation_transcript_bytes(record["body"])
        return PQCSigner.verify_message(
            message, record["signature"], genesis_public_key_hex,
            context=BAZAR_DELEGATION_CONTEXT)
    except (KeyError, TypeError, ValueError, BazarEventSealError):
        return False


def delegation_bundle_entry(*, key_id: str, public_key_hex: str,
                            key_class: str, realm_scope: str, sequence: int,
                            valid_from: str, valid_until: str,
                            delegation_body_json: str,
                            delegation_signature_hex: str,
                            status: str) -> dict[str, Any]:
    """One portable delegation record for an offline verifier.

    Everything a verifier needs to check the delegation WITHOUT our database:
    the signed body, the signature, and the columns the body must agree with.
    The Genesis root is deliberately absent — the verifier pins it out of band.
    """
    return {
        "key_id": key_id,
        "public_key_hex": public_key_hex,
        "key_class": key_class,
        "realm_scope": realm_scope,
        "sequence": sequence,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "status": status,
        "delegation_body_json": delegation_body_json,
        "delegation_signature_hex": delegation_signature_hex,
    }
