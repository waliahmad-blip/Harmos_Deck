# -*- coding: utf-8 -*-
"""Signed state-transition records for evidence-bearing row changes.

Stage 7b (advisor ruling): locks are concurrency controls, not cryptographic
claims. This module adds an OPTIONAL signed evidence layer above the G43
locks for bazar deal state. It never replaces the lock: two transactions can
both produce valid signatures; the DB lock/CAS picks the winner. Signing
happens INSIDE the locked transaction; sign failure rolls back.

Doctrine:
- ML-DSA-87 (FIPS 204), SHA-512 (FIPS 180-4), length-prefixed canonical
  transcript, versioned NUL-terminated domain tag.
- Every field is required. Missing digest_algorithm or algorithm_id = refuse.
- Verifier recomputes state hashes from public snapshots; a carried hash is
  an attacker-controlled claim until recomputed.
- Honest limit: a signed chain proves attribution + tamper-evidence, not
  freshness. Truncation to an earlier prefix still verifies unless an anchor
  checkpoint binds the latest hash. Never claim rollback-proof.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Final, Mapping

from harmos.lib.merkle import PQCSigner

__all__ = [
    "STATE_TRANSITION_VERSION",
    "STATE_TRANSITION_ALGORITHM",
    "STATE_TRANSITION_DIGEST",
    "STATE_TRANSITION_DOMAIN_PREFIX",
    "StateTransitionError",
    "state_transition_context",
    "canonical_state_bytes",
    "state_hash",
    "transition_body_bytes",
    "sign_transition",
    "verify_transition",
]

STATE_TRANSITION_VERSION: Final[str] = "HARMOS-STATE-V2"
STATE_TRANSITION_ALGORITHM: Final[str] = "MLDSA87"
STATE_TRANSITION_DIGEST: Final[str] = "SHA-512"
STATE_TRANSITION_DOMAIN_PREFIX: Final[bytes] = b"HARMOS-STATE-V2:"

_REQUIRED_BODY: Final[frozenset[str]] = frozenset({
    "envelope_version", "algorithm_id", "digest_algorithm", "key_class",
    "key_id", "plane", "object_type", "row_id", "sequence",
    "old_state_hash", "new_state_hash", "issued_at",
})


class StateTransitionError(ValueError):
    """A transition record is malformed, unverifiable, or downgraded."""


def state_transition_context(plane: str) -> bytes:
    """FIPS 204 context: HARMOS-SIG-V2:<plane>:state-transition."""
    if not plane or not plane.isascii() or not plane.replace("_", "").isalnum():
        raise StateTransitionError("plane must be a simple lowercase token")
    return f"HARMOS-SIG-V2:{plane}:state-transition".encode("ascii")


def _lp(value: bytes) -> bytes:
    return len(value).to_bytes(8, "big") + value


def canonical_state_bytes(snapshot: Mapping[str, Any]) -> bytes:
    """Canonical bytes for a row snapshot: sorted compact JSON, ASCII."""
    try:
        raw = json.dumps(snapshot, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True).encode("ascii")
    except (TypeError, ValueError) as exc:
        raise StateTransitionError("state snapshot is not canonicalizable") from exc
    return raw


def state_hash(snapshot: Mapping[str, Any]) -> str:
    """SHA-512 over the canonical row snapshot. Recomputed by verifiers."""
    return hashlib.sha512(canonical_state_bytes(snapshot)).hexdigest()


def transition_body_bytes(body: Mapping[str, Any]) -> bytes:
    """Domain-tagged, length-prefixed transcript over every required field."""
    if set(body) != _REQUIRED_BODY:
        raise StateTransitionError("transition body fields do not match the schema exactly")
    if body["envelope_version"] != STATE_TRANSITION_VERSION:
        raise StateTransitionError("unknown transition envelope version")
    if body["algorithm_id"] != STATE_TRANSITION_ALGORITHM:
        raise StateTransitionError("unknown algorithm_id — no fallback")
    if body["digest_algorithm"] != STATE_TRANSITION_DIGEST:
        raise StateTransitionError("missing or unknown digest_algorithm — refuse")
    plane = body["plane"]
    if not isinstance(plane, str) or not plane:
        raise StateTransitionError("plane must be a non-empty string")
    domain = STATE_TRANSITION_DOMAIN_PREFIX + plane.encode("ascii") + b":state-transition/v2-sha512\x00"
    fields = (
        str(body["envelope_version"]), str(body["algorithm_id"]),
        str(body["digest_algorithm"]), str(body["key_class"]),
        str(body["key_id"]), str(body["plane"]), str(body["object_type"]),
        str(body["row_id"]), str(body["sequence"]),
        str(body["old_state_hash"]), str(body["new_state_hash"]),
        str(body["issued_at"]),
    )
    return domain + b"".join(_lp(f.encode("utf-8")) for f in fields)


@dataclass(frozen=True)
class SignedTransition:
    body: dict[str, Any]
    signature_hex: str
    public_key_hex: str


def sign_transition(signer: PQCSigner, *, key_class: str, key_id: str,
                    plane: str, object_type: str, row_id: str, sequence: int,
                    old_state_hash: str, new_state_hash: str,
                    issued_at: int) -> SignedTransition:
    """Sign a transition. Caller must hold the row lock and pass exact hashes."""
    body = {
        "envelope_version": STATE_TRANSITION_VERSION,
        "algorithm_id": STATE_TRANSITION_ALGORITHM,
        "digest_algorithm": STATE_TRANSITION_DIGEST,
        "key_class": key_class, "key_id": key_id, "plane": plane,
        "object_type": object_type, "row_id": row_id, "sequence": int(sequence),
        "old_state_hash": old_state_hash, "new_state_hash": new_state_hash,
        "issued_at": int(issued_at),
    }
    message = transition_body_bytes(body)
    signature = signer.sign(message, context=state_transition_context(plane))
    return SignedTransition(body=body, signature_hex=signature,
                            public_key_hex=signer.public_key_hex)


def verify_transition(record: Mapping[str, Any]) -> bool:
    """Verify signature + schema from public fields. No DB, no secrets."""
    try:
        if set(record) != {"body", "signature", "public_key"}:
            return False
        body = record["body"]
        message = transition_body_bytes(body)
        return PQCSigner.verify_message(
            message, record["signature"], record["public_key"],
            context=state_transition_context(body["plane"]))
    except (KeyError, TypeError, ValueError, StateTransitionError):
        return False
