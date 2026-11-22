"""Receipt format v2: assurance labels inside the signed message.

The labels are the founder's chosen names (ledger: assurance label names).
Only the two labels that describe the signature are signed. The anchor status
changes after an anchor is confirmed, so it is recorded in the log, never in
the signed bytes. Existing v1 receipts are not touched by this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Mapping

from harmos.lib.merkle import PQCSigner

FORMAT_VERSION = 2
RECEIPT_CONTEXT_V2 = b"harmos/receipt/v2"


class SignatureScheme(StrEnum):
    MLDSA87 = "MLDSA87"
    SHARED_SECRET_MAC = "SHARED_SECRET_MAC"
    NONE = "NONE"


class AttestationBacking(StrEnum):
    SOFTWARE_MODELLED = "SOFTWARE_MODELLED"
    PARTY_ATTESTED = "PARTY_ATTESTED"
    HARDWARE_ATTESTED = "HARDWARE_ATTESTED"
    EXTERNAL_RECORDED = "EXTERNAL_RECORDED"


class AnchorStatus(StrEnum):
    UNANCHORED = "UNANCHORED"
    OTS_PENDING = "OTS_PENDING"
    OTS_BITCOIN_CONFIRMED = "OTS_BITCOIN_CONFIRMED"


@dataclass(frozen=True)
class AssuranceProfile:
    signature_scheme: SignatureScheme
    attestation_backing: AttestationBacking

    def to_dict(self) -> dict[str, str]:
        return {
            "signature_scheme": self.signature_scheme.value,
            "attestation_backing": self.attestation_backing.value,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AssuranceProfile":
        if set(data) != {"signature_scheme", "attestation_backing"}:
            raise ValueError("assurance_profile must hold exactly signature_scheme and attestation_backing")
        return cls(SignatureScheme(data["signature_scheme"]), AttestationBacking(data["attestation_backing"]))


def signed_message_v2(receipt_id: str, nonce: str, manifest_hash: str, merkle_root: str,
                      profile: AssuranceProfile) -> bytes:
    if profile.signature_scheme is not SignatureScheme.MLDSA87:
        raise ValueError("a v2 receipt is signed with MLDSA87; other schemes are not receipts")
    fields = [receipt_id, nonce, manifest_hash, merkle_root]
    if any((not value) or ("\n" in value) for value in fields):
        raise ValueError("receipt fields must be non-empty and contain no newline")
    lines = [
        f"format_version={FORMAT_VERSION}",
        f"receipt_id={receipt_id}",
        f"nonce={nonce}",
        f"manifest_hash={manifest_hash}",
        f"merkle_root={merkle_root}",
        f"signature_scheme={profile.signature_scheme.value}",
        f"attestation_backing={profile.attestation_backing.value}",
    ]
    return "\n".join(lines).encode("utf-8")


def sign_receipt_v2(signer: PQCSigner, receipt_id: str, nonce: str, manifest_hash: str,
                    merkle_root: str, profile: AssuranceProfile) -> dict[str, Any]:
    message = signed_message_v2(receipt_id, nonce, manifest_hash, merkle_root, profile)
    return {
        "format_version": FORMAT_VERSION,
        "receipt_id": receipt_id,
        "nonce": nonce,
        "manifest_hash": manifest_hash,
        "merkle_root": merkle_root,
        "assurance_profile": profile.to_dict(),
        "signature": signer.sign(message, RECEIPT_CONTEXT_V2),
        "public_key": signer.public_key_hex,
    }


def verify_receipt_v2(receipt: Mapping[str, Any]) -> bool:
    try:
        if receipt.get("format_version") != FORMAT_VERSION:
            return False
        profile = AssuranceProfile.from_dict(receipt["assurance_profile"])
        message = signed_message_v2(receipt["receipt_id"], receipt["nonce"], receipt["manifest_hash"],
                                    receipt["merkle_root"], profile)
    except (KeyError, TypeError, ValueError):
        return False
    return PQCSigner.verify_message(message, receipt["signature"], receipt["public_key"], RECEIPT_CONTEXT_V2)


def assert_versioned_write(version: str) -> None:
    """Refuse an unversioned receipt write (write freeze, AB5).

    The 30-day read sunset and caller audit are separate. This gate refuses a
    write that does not carry a version, so no new unversioned receipt can be
    created. Legacy reads remain until the sunset.
    """
    if not version:
        raise ValueError("unversioned receipt writes are frozen; a version is required")


def envelope_key_class() -> str:
    """The key class the envelope must carry (C6).

    Read from the declared key class at seal time. A missing or unknown class
    is refused, never defaulted.
    """
    from harmos.lib.key_class import declared_key_class
    key_class = declared_key_class()
    if key_class not in ("DEV", "PROD"):
        raise ValueError(f"unknown key class {key_class!r}")
    return key_class
