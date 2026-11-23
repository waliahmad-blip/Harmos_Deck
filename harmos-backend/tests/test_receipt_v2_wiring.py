"""Receipt v2 wiring: the serialization path must fail closed.

Every negative case here mutates a field the signature actually commits to,
through the real to_dict() output, and asserts the static verifier refuses.
test_payload_keys_are_the_expected_set guards the tamper targets against a
rename making them vacuous. The format-version cases matter because
verify_receipt_static branches on it: dropping it must not quietly reach a
different verifier and pass.
"""
import copy
import secrets

import pytest

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt import ConclaveVerdict, ExecutionReceipt
from harmos.lib.revocation_store import STORE
from harmos.services.conclave_service import verify_receipt_static

EXPECTED_KEYS = {
    "receipt_id", "agent_id", "action", "conclave_verdict", "manifest_hash",
    "merkle_root", "nonce", "timestamp", "cryptographic_attestation",
    "format_version",
}


def _issue() -> ExecutionReceipt:
    signer = PQCSigner(secrets.token_hex(32))
    verdict = ConclaveVerdict("APPROVED", 90, 0, 0, "PASSED", "test verdict")
    return ExecutionReceipt.create_and_sign(
        "rcpt_wire_0001", "agent_test", {"tool_name": "t", "parameters": {}}, verdict,
        "a" * 128, "b" * 128, signer)


def _payload() -> dict:
    return _issue().to_dict()


def _verify(payload) -> bool:
    return verify_receipt_static(
        payload, revocation_list=STORE.get("receipts"),
        expected_key_class=declared_key_class())


def _mutated(**changes) -> dict:
    payload = copy.deepcopy(_payload())
    payload.update(changes)
    return payload


def test_issued_receipt_is_v2_and_verifies():
    receipt = _issue()
    assert receipt.format_version == 2
    assert receipt.verify_integrity()["signature_valid"] is True


def test_serialized_receipt_carries_labels_and_verifies_statically():
    payload = _payload()
    assert payload["format_version"] == 2
    assert payload["cryptographic_attestation"]["assurance_profile"] == {
        "signature_scheme": "MLDSA87", "attestation_backing": "SOFTWARE_MODELLED"}
    assert _verify(payload) is True


def test_payload_keys_are_the_expected_set():
    assert set(_payload()) == EXPECTED_KEYS
    assert set(_payload()["cryptographic_attestation"]) == {
        "signature", "public_key", "assurance_profile"}


def test_changed_nonce_is_refused():
    assert _verify(_mutated(nonce="z" * 24)) is False


def test_changed_label_is_refused():
    payload = copy.deepcopy(_payload())
    payload["cryptographic_attestation"]["assurance_profile"]["attestation_backing"] = "PARTY_ATTESTED"
    assert _verify(payload) is False


def test_changed_merkle_root_is_refused():
    assert _verify(_mutated(merkle_root="c" * 128)) is False


def test_changed_manifest_hash_is_refused():
    assert _verify(_mutated(manifest_hash="d" * 128)) is False


def test_changed_receipt_id_is_refused():
    assert _verify(_mutated(receipt_id="rcpt_wire_0002")) is False


def test_tampered_signature_is_refused():
    payload = copy.deepcopy(_payload())
    sig = payload["cryptographic_attestation"]["signature"]
    mid = len(sig) // 2
    flipped = sig[:mid] + ("0" if sig[mid] != "0" else "1") + sig[mid + 1:]
    assert flipped != sig
    payload["cryptographic_attestation"]["signature"] = flipped
    assert _verify(payload) is False


def test_truncated_signature_is_refused():
    payload = copy.deepcopy(_payload())
    payload["cryptographic_attestation"]["signature"] = (
        payload["cryptographic_attestation"]["signature"][:-2])
    assert _verify(payload) is False


def test_tampered_public_key_is_refused():
    payload = copy.deepcopy(_payload())
    key = payload["cryptographic_attestation"]["public_key"]
    payload["cryptographic_attestation"]["public_key"] = (
        key[:-1] + ("0" if key[-1] != "0" else "1"))
    assert payload["cryptographic_attestation"]["public_key"] != key
    assert _verify(payload) is False


def test_cross_receipt_signature_replay_is_refused():
    donor = _payload()["cryptographic_attestation"]["signature"]
    payload = copy.deepcopy(_payload())
    assert payload["cryptographic_attestation"]["signature"] != donor
    payload["cryptographic_attestation"]["signature"] = donor
    assert _verify(payload) is False


def test_stripped_attestation_is_refused():
    payload = copy.deepcopy(_payload())
    payload.pop("cryptographic_attestation")
    assert _verify(payload) is False


def test_scheme_downgrade_is_refused():
    payload = copy.deepcopy(_payload())
    payload["cryptographic_attestation"]["assurance_profile"]["signature_scheme"] = "NONE"
    assert _verify(payload) is False


def test_format_version_downgrade_is_refused():
    # 2 -> 1 falls into the v1 branch, which recomputes a different digest.
    assert _verify(_mutated(format_version=1)) is False


def test_missing_format_version_is_refused():
    payload = copy.deepcopy(_payload())
    payload.pop("format_version")
    assert _verify(payload) is False


def test_missing_nonce_is_refused():
    payload = copy.deepcopy(_payload())
    payload.pop("nonce")
    assert _verify(payload) is False


def test_empty_payload_is_refused():
    assert verify_receipt_static({}) is False
    assert verify_receipt_static({}, revocation_list=STORE.get("receipts")) is False
