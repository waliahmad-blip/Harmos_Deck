"""Dynamic refusals for receipt v2, not the SealEngine facade.

Verification uses the public receipt fields and RECEIPT_CONTEXT_V2.
No secret, no database, no network.
"""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt_v2 import (
    RECEIPT_CONTEXT_V2,
    AssuranceProfile,
    AttestationBacking,
    SignatureScheme,
    assert_versioned_write,
    sign_receipt_v2,
    signed_message_v2,
    verify_receipt_v2,
)

PROFILE = AssuranceProfile(SignatureScheme.MLDSA87, AttestationBacking.SOFTWARE_MODELLED)


@pytest.fixture
def signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


def _receipt(signer: PQCSigner, **overrides: str) -> dict:
    fields = {
        "receipt_id": "receipt-1",
        "nonce": "nonce-1",
        "manifest_hash": "m" * 64,
        "merkle_root": "a" * 64,
    }
    fields.update(overrides)
    return sign_receipt_v2(signer, profile=PROFILE, **fields)


def test_tamper_of_each_signed_field_is_refused(signer: PQCSigner) -> None:
    for field, value in (
        ("receipt_id", "receipt-2"),
        ("nonce", "nonce-2"),
        ("manifest_hash", "n" * 64),
        ("merkle_root", "b" * 64),
    ):
        receipt = _receipt(signer)
        receipt[field] = value
        assert verify_receipt_v2(receipt) is False


def test_assurance_backing_tamper_is_refused(signer: PQCSigner) -> None:
    receipt = _receipt(signer)
    receipt["assurance_profile"] = {
        "signature_scheme": "MLDSA87",
        "attestation_backing": "HARDWARE_ATTESTED",
    }
    assert verify_receipt_v2(receipt) is False


def test_scheme_downgrade_is_refused(signer: PQCSigner) -> None:
    receipt = _receipt(signer)
    receipt["assurance_profile"] = {
        "signature_scheme": "NONE",
        "attestation_backing": "SOFTWARE_MODELLED",
    }
    assert verify_receipt_v2(receipt) is False


def test_format_downgrade_is_refused(signer: PQCSigner) -> None:
    receipt = _receipt(signer)
    receipt["format_version"] = 1
    assert verify_receipt_v2(receipt) is False


def test_cross_receipt_replay_is_refused(signer: PQCSigner) -> None:
    first = _receipt(signer, receipt_id="receipt-1")
    second = _receipt(signer, receipt_id="receipt-2")
    second["signature"] = first["signature"]
    assert verify_receipt_v2(second) is False


def test_wrong_context_is_refused(signer: PQCSigner) -> None:
    receipt = _receipt(signer)
    message = signed_message_v2(
        receipt["receipt_id"],
        receipt["nonce"],
        receipt["manifest_hash"],
        receipt["merkle_root"],
        PROFILE,
    )
    receipt["signature"] = signer.sign(message, b"harmos/receipt/v1")
    assert verify_receipt_v2(receipt) is False


def test_wrong_public_key_is_refused(signer: PQCSigner) -> None:
    receipt = _receipt(signer)
    other = PQCSigner(secrets.token_hex(32))
    receipt["public_key"] = other.public_key_hex
    assert verify_receipt_v2(receipt) is False


def test_truncated_signature_is_refused(signer: PQCSigner) -> None:
    receipt = _receipt(signer)
    signature = receipt["signature"]
    receipt["signature"] = signature[:-2] if isinstance(signature, str) else signature[:-1]
    assert verify_receipt_v2(receipt) is False


def test_missing_field_is_refused(signer: PQCSigner) -> None:
    receipt = _receipt(signer)
    del receipt["nonce"]
    assert verify_receipt_v2(receipt) is False


def test_sovereignty_uses_public_fields_only(signer: PQCSigner) -> None:
    receipt = _receipt(signer)
    public = signer.public_key_hex
    del signer
    assert receipt["public_key"] == public
    assert verify_receipt_v2(receipt) is True


def test_anchor_status_is_outside_the_signed_message(signer: PQCSigner) -> None:
    message = signed_message_v2("receipt-1", "nonce-1", "m" * 64, "a" * 64, PROFILE)
    assert b"anchor" not in message
    assert b"OTS_" not in message
    receipt = _receipt(signer)
    receipt["anchor_status"] = "OTS_BITCOIN_CONFIRMED"
    assert verify_receipt_v2(receipt) is True


def test_non_mldsa_scheme_is_refused_at_sign() -> None:
    profile = AssuranceProfile(SignatureScheme.NONE, AttestationBacking.SOFTWARE_MODELLED)
    with pytest.raises(ValueError):
        signed_message_v2("receipt-1", "nonce-1", "m" * 64, "a" * 64, profile)


def test_newline_in_a_signed_field_is_refused() -> None:
    with pytest.raises(ValueError):
        signed_message_v2("receipt\n1", "nonce-1", "m" * 64, "a" * 64, PROFILE)


def test_unversioned_write_is_frozen() -> None:
    with pytest.raises(ValueError):
        assert_versioned_write("")


def test_signed_message_binds_v2_context(signer: PQCSigner) -> None:
    receipt = _receipt(signer)
    assert verify_receipt_v2(receipt) is True
    message = signed_message_v2(
        receipt["receipt_id"],
        receipt["nonce"],
        receipt["manifest_hash"],
        receipt["merkle_root"],
        PROFILE,
    )
    assert RECEIPT_CONTEXT_V2 == b"harmos/receipt/v2"
    assert message.startswith(b"format_version=2\n")
