"""Ask receipt verification: positive test that documents resume finding 1.

A receipt issued by the real issuance path must pass the Ask signature check.
It does not: the Ask checker builds a plain-string binding and hands it to a
verifier that needs a hex digest. The test is a strict expected failure. When
the defect is fixed, it passes unexpectedly, strict mode fails the suite, and
the marker is removed in the same change.
"""

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt import ConclaveVerdict, ExecutionReceipt
from harmos.services.ask_pipeline import SignatureVerifier


def _ask_style_receipt():
    signer = PQCSigner(secrets.token_hex(32))
    verdict = ConclaveVerdict("APPROVED", 90, 0, 0, "SEALED", "ask verification")
    return ExecutionReceipt.create_and_sign(
        "rcpt_ask_0001", "herald_test", {"type": "ask_verification"}, verdict,
        "aa" * 32, "bb" * 32, signer)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="resume finding 1: ask_pipeline binding is a plain string, not a hex digest",
)
def test_ask_style_receipt_passes_the_ask_signature_check():
    receipt = _ask_style_receipt()
    result = SignatureVerifier().check(
        receipt_id=receipt.receipt_id,
        nonce=receipt.nonce,
        question_hash=receipt.manifest_hash,
        merkle_root=receipt.merkle_root,
        signature=receipt.signature,
        public_key=receipt.public_key,
    )
    assert result.signature_valid is True
