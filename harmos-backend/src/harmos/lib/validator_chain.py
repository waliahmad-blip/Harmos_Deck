"""Validator key chain for Conduit (decision A1).

The chain of trust runs one way:

    Genesis root key  --signs-->  Synod set (members, threshold)
    Synod quorum      --signs-->  Validator set (voter keys and epoch windows)
    Validator set     --loaded into-->  Conduit validator key registry

Genesis signs only the Synod set. A Synod quorum of ``threshold`` distinct members
must sign the validator set. Conduit accepts a key only when the whole chain verifies.
Every signature is ML-DSA-87 (FIPS 204), with a context string that names the set it
belongs to, so a signature over one set cannot be presented as a signature over another.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from harmos.lib.key_class import DEV, assert_root_allowed
from harmos.lib.merkle import PQCSigner
from harmos.services.conduit_service import ValidatorKeyRecord

SYNOD_SET_KIND = "synod-set"
VALIDATOR_SET_KIND = "validator-set"
SYNOD_CONTEXT = b"HARMOS-SYNOD-SET-V1"
VALIDATOR_CONTEXT = b"HARMOS-VALIDATOR-SET-V1"


class ChainError(ValueError):
    """The validator key chain does not verify. Nothing is loaded."""


def _canonical(body: Mapping[str, Any]) -> bytes:
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


@dataclass(frozen=True)
class SignedSet:
    """A canonical body with one ML-DSA-87 signature per signing public key."""

    body: dict[str, Any]
    signatures: dict[str, str] = field(default_factory=dict)


def sign_set(body: Mapping[str, Any], signers: Sequence[PQCSigner], context: bytes) -> SignedSet:
    """Sign a canonical set body with each signer, under the given context."""
    raw = _canonical(body)
    sigs = {signer.public_key_hex: signer.sign(raw, context=context) for signer in signers}
    return SignedSet(body=dict(body), signatures=sigs)


def count_valid_signatures(
    signed: SignedSet,
    trusted_public_keys: Iterable[str],
    context: bytes,
) -> int:
    """Number of distinct trusted public keys whose signature verifies over the body."""
    raw = _canonical(signed.body)
    trusted = set(trusted_public_keys)
    valid = 0
    for public_key, signature in signed.signatures.items():
        if public_key not in trusted:
            continue
        if PQCSigner.verify_message(raw, signature, public_key, context=context):
            valid += 1
    return valid


def build_synod_set(
    epoch: int,
    members: Sequence[str],
    threshold: int,
) -> dict[str, Any]:
    """Canonical body for a Synod set. ``members`` are ML-DSA-87 public keys in hex."""
    if threshold < 1 or threshold > len(members):
        raise ChainError("threshold must be between 1 and the member count")
    if len(set(members)) != len(members):
        raise ChainError("Synod members must be distinct")
    return {
        "kind": SYNOD_SET_KIND,
        "epoch": int(epoch),
        "members": sorted(members),
        "threshold": int(threshold),
    }


def build_validator_set(epoch: int, validators: Sequence[ValidatorKeyRecord]) -> dict[str, Any]:
    """Canonical body for a validator set, one entry per voter."""
    ids = [record.voter_id for record in validators]
    if len(set(ids)) != len(ids):
        raise ChainError("validator IDs must be distinct")
    return {
        "kind": VALIDATOR_SET_KIND,
        "epoch": int(epoch),
        "validators": [
            {
                "voter_id": record.voter_id,
                "public_key_hex": record.public_key_hex,
                "valid_from_epoch": int(record.valid_from_epoch),
                "valid_until_epoch": int(record.valid_until_epoch),
                "revoked": bool(record.revoked),
            }
            for record in sorted(validators, key=lambda r: r.voter_id)
        ],
    }


def _require_revoked_flag(entry: Mapping[str, Any]) -> bool:
    """The revoked flag is mandatory and boolean. Missing never means live.

    A validator entry that omits ``revoked`` is malformed, not unrevoked:
    defaulting it to False would let an attacker strip the field from a
    signed set body and load a revoked key as live (G3).
    """
    if "revoked" not in entry:
        raise ChainError("validator entry is missing the mandatory 'revoked' field")
    value = entry["revoked"]
    if not isinstance(value, bool):
        raise ChainError("validator entry 'revoked' must be a boolean")
    return value


def verify_chain(
    synod: SignedSet,
    validators: SignedSet,
    genesis_public_key: str,
    root_key_class: str = DEV,
) -> list[ValidatorKeyRecord]:
    """Verify Genesis to Synod to validators. Return the voter records, or raise ChainError.

    ``root_key_class`` is the class the caller declares for the Genesis key. It defaults to
    DEV, so the chain is refused in the production environment unless the caller states PROD.
    """
    try:
        assert_root_allowed(root_key_class)
    except RuntimeError as exc:
        raise ChainError(str(exc)) from exc
    if synod.body.get("kind") != SYNOD_SET_KIND:
        raise ChainError("first set is not a Synod set")
    if validators.body.get("kind") != VALIDATOR_SET_KIND:
        raise ChainError("second set is not a validator set")

    if count_valid_signatures(synod, [genesis_public_key], SYNOD_CONTEXT) < 1:
        raise ChainError("Synod set is not signed by the Genesis root")

    members = list(synod.body.get("members", []))
    threshold = int(synod.body.get("threshold", 0))
    if threshold < 1 or threshold > len(members):
        raise ChainError("Synod threshold is out of range")

    if int(validators.body.get("epoch", -1)) < int(synod.body.get("epoch", 0)):
        raise ChainError("validator set predates the Synod set it must follow")

    quorum = count_valid_signatures(validators, members, VALIDATOR_CONTEXT)
    if quorum < threshold:
        raise ChainError(
            f"validator set has {quorum} valid Synod signatures; {threshold} are required"
        )

    records: list[ValidatorKeyRecord] = []
    for entry in validators.body.get("validators", []):
        try:
            records.append(ValidatorKeyRecord(
                voter_id=str(entry["voter_id"]),
                public_key_hex=str(entry["public_key_hex"]),
                valid_from_epoch=int(entry["valid_from_epoch"]),
                valid_until_epoch=int(entry["valid_until_epoch"]),
                revoked=_require_revoked_flag(entry),
            ))
        except (KeyError, TypeError, ValueError) as exc:
            raise ChainError(f"malformed validator entry: {exc}") from exc
    if not records:
        raise ChainError("validator set is empty")
    return records


def load_into_engine(engine: Any, records: Iterable[ValidatorKeyRecord]) -> int:
    """Register verified records with a Conduit engine. Returns the number registered."""
    count = 0
    for record in records:
        engine.register_validator_key(record)
        count += 1
    return count
