# -*- coding: utf-8 -*-
"""R1: a proxy receipt's label must be true.

A proxy receipt is ML-DSA-87 signed and is not anchored to any external rail. Its
label is therefore MLDSA87 when the signature verifies, and NONE when it does not.
EXTERNAL_RECORDED is reserved for rail-anchored evidence, and the proxy plane has
no rail link, so it must not appear in the proxy code at all.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harmos.services import proxy_service as ps

ALLOWED = {"MLDSA87", "NONE"}


def test_1_a_verified_signature_is_labelled_mldsa87():
    assert ps.attestation_backing(True) == "MLDSA87"


def test_2_an_unverified_signature_is_labelled_none():
    assert ps.attestation_backing(False) == "NONE"


@pytest.mark.parametrize("truthy", [True, 1, "yes", [0]])
def test_3_any_truthy_value_labels_mldsa87(truthy):
    assert ps.attestation_backing(truthy) == "MLDSA87"


@pytest.mark.parametrize("falsy", [False, 0, "", None, []])
def test_4_any_falsy_value_labels_none(falsy):
    assert ps.attestation_backing(falsy) == "NONE"


def test_5_the_label_vocabulary_is_exactly_two_values():
    for value in (True, False):
        assert ps.attestation_backing(value) in ALLOWED


def test_6_the_proxy_code_never_claims_an_external_anchor():
    assert "EXTERNAL_RECORDED" not in Path(ps.__file__).read_text(encoding="utf-8")


def test_7_the_proxy_code_never_claims_a_classical_scheme():
    text = Path(ps.__file__).read_text(encoding="utf-8")
    for word in ("ECDSA", "Ed25519", "RSA"):
        assert word not in text, word
