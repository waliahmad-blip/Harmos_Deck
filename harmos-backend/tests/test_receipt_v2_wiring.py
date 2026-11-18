import copy
import secrets

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt import ConclaveVerdict, ExecutionReceipt
from harmos.lib.revocation_store import STORE
from harmos.services.conclave_service import verify_receipt_static


def _issue():
    signer = PQCSigner(secrets.token_hex(32))
    verdict = ConclaveVerdict("APPROVED", 90, 0, 0, "PASSED", "test verdict")
    return ExecutionReceipt.create_and_sign(
        "rcpt_wire_0001", "agent_test", {"tool_name": "t", "parameters": {}}, verdict,
        "a" * 128, "b" * 128, signer)


def test_issued_receipt_is_v2_and_verifies():
    receipt = _issue()
    assert receipt.format_version == 2
    assert receipt.verify_integrity()["signature_valid"] is True


def test_serialized_receipt_carries_labels_and_verifies_statically():
    payload = _issue().to_dict()
    assert payload["format_version"] == 2
    assert payload["cryptographic_attestation"]["assurance_profile"] == {
        "signature_scheme": "MLDSA87", "attestation_backing": "SOFTWARE_MODELLED"}
    assert verify_receipt_static(
        payload, revocation_list=STORE.get("receipts"),
        expected_key_class=declared_key_class()) is True


def test_changed_nonce_is_refused():
    payload = copy.deepcopy(_issue().to_dict())
    payload["nonce"] = "z" * 24
    assert verify_receipt_static(
        payload, revocation_list=STORE.get("receipts"),
        expected_key_class=declared_key_class()) is False


def test_changed_label_is_refused():
    payload = copy.deepcopy(_issue().to_dict())
    payload["cryptographic_attestation"]["assurance_profile"]["attestation_backing"] = "PARTY_ATTESTED"
    assert verify_receipt_static(
        payload, revocation_list=STORE.get("receipts"),
        expected_key_class=declared_key_class()) is False
