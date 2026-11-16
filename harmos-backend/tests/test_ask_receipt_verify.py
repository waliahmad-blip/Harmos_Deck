"""Ask receipt verification: positive and tamper tests.

A receipt issued by the real issuance path must pass the Ask signature check.
Each field the signature commits to is then changed in turn, and every change
must fail. The tamper cases cover the binding fields, a wrong key, a corrupted
signature, and a stale or foreign key.
"""

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt import ConclaveVerdict, ExecutionReceipt
from harmos.services.ask_pipeline import SignatureVerifier


QUESTION_HASH = "aa" * 32
MERKLE_ROOT = "bb" * 32


def _ask_style_receipt(signer=None):
    signer = signer or PQCSigner(secrets.token_hex(32))
    verdict = ConclaveVerdict("APPROVED", 90, 0, 0, "SEALED", "ask verification")
    return ExecutionReceipt.create_and_sign(
        "rcpt_ask_0001", "herald_test", {"type": "ask_verification"}, verdict,
        QUESTION_HASH, MERKLE_ROOT, signer)


def _check(receipt, **overrides):
    fields = {
        "receipt_id": receipt.receipt_id,
        "nonce": receipt.nonce,
        "question_hash": receipt.manifest_hash,
        "merkle_root": receipt.merkle_root,
        "signature": receipt.signature,
        "public_key": receipt.public_key,
    }
    fields.update(overrides)
    return SignatureVerifier().check(**fields)


def test_ask_style_receipt_passes_the_ask_signature_check():
    receipt = _ask_style_receipt()
    result = _check(receipt)
    assert result.signature_valid is True
    assert result.reason == "verified"


def test_tampered_merkle_root_fails():
    receipt = _ask_style_receipt()
    assert _check(receipt, merkle_root="cc" * 32).signature_valid is False


def test_tampered_question_hash_fails():
    receipt = _ask_style_receipt()
    assert _check(receipt, question_hash="dd" * 32).signature_valid is False


def test_swapped_receipt_id_fails():
    receipt = _ask_style_receipt()
    assert _check(receipt, receipt_id="rcpt_ask_9999").signature_valid is False


def test_changed_nonce_fails():
    receipt = _ask_style_receipt()
    assert _check(receipt, nonce="00" * 12).signature_valid is False


def test_wrong_public_key_fails():
    receipt = _ask_style_receipt()
    other = PQCSigner(secrets.token_hex(32))
    assert _check(receipt, public_key=other.public_key_hex).signature_valid is False


def test_corrupted_signature_fails():
    receipt = _ask_style_receipt()
    corrupted = "00" * (len(receipt.signature) // 2)
    assert _check(receipt, signature=corrupted).signature_valid is False


@pytest.mark.parametrize("field", ["receipt_id", "nonce", "question_hash", "merkle_root"])
def test_each_binding_field_is_required(field):
    receipt = _ask_style_receipt()
    overrides = {field: "" }
    result = _check(receipt, **overrides)
    assert result.signature_valid is False
