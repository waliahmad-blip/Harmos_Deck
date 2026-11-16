import copy
import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt_v2 import (
    AssuranceProfile, AttestationBacking, SignatureScheme, sign_receipt_v2, verify_receipt_v2,
)

MLDSA = AssuranceProfile(SignatureScheme.MLDSA87, AttestationBacking.SOFTWARE_MODELLED)


@pytest.fixture(scope="module")
def signer():
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture
def receipt(signer):
    return sign_receipt_v2(signer, "rcpt_test_0001", "n" * 24, "a" * 128, "b" * 128, MLDSA)


def test_valid_v2_receipt_verifies(receipt):
    assert verify_receipt_v2(receipt) is True


def test_flipping_the_backing_label_breaks_the_signature(receipt):
    forged = copy.deepcopy(receipt)
    forged["assurance_profile"]["attestation_backing"] = AttestationBacking.PARTY_ATTESTED.value
    assert verify_receipt_v2(forged) is False


def test_unknown_label_value_is_refused(receipt):
    forged = copy.deepcopy(receipt)
    forged["assurance_profile"]["signature_scheme"] = "ZK_PROOF"
    assert verify_receipt_v2(forged) is False


def test_extra_label_field_is_refused(receipt):
    forged = copy.deepcopy(receipt)
    forged["assurance_profile"]["anchor_status"] = "OTS_BITCOIN_CONFIRMED"
    assert verify_receipt_v2(forged) is False


def test_mutated_signed_field_breaks_the_signature(receipt):
    forged = copy.deepcopy(receipt)
    forged["nonce"] = "m" * 24
    assert verify_receipt_v2(forged) is False


def test_truncated_signature_is_refused(receipt):
    forged = copy.deepcopy(receipt)
    forged["signature"] = forged["signature"][:-2]
    assert verify_receipt_v2(forged) is False


def test_signature_from_another_key_is_refused(receipt):
    other = PQCSigner(secrets.token_hex(32))
    forged = copy.deepcopy(receipt)
    forged["public_key"] = other.public_key_hex
    assert verify_receipt_v2(forged) is False


def test_only_mldsa_may_be_signed_as_a_receipt(signer):
    with pytest.raises(ValueError):
        sign_receipt_v2(signer, "rcpt_x", "n", "a" * 128, "b" * 128,
                        AssuranceProfile(SignatureScheme.NONE, AttestationBacking.SOFTWARE_MODELLED))


def test_newline_in_a_field_is_refused(signer):
    with pytest.raises(ValueError):
        sign_receipt_v2(signer, "rcpt_x\nnonce=forged", "n", "a" * 128, "b" * 128, MLDSA)


def test_external_recorded_label_round_trips_and_is_bound(signer):
    profile = AssuranceProfile(SignatureScheme.MLDSA87, AttestationBacking.EXTERNAL_RECORDED)
    receipt = sign_receipt_v2(signer, "rcpt_external_0001", "n" * 24, "a" * 128, "b" * 128, profile)
    assert verify_receipt_v2(receipt) is True
    forged = copy.deepcopy(receipt)
    forged["assurance_profile"]["attestation_backing"] = AttestationBacking.SOFTWARE_MODELLED.value
    assert verify_receipt_v2(forged) is False
