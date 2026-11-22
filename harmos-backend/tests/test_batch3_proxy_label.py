# -*- coding: utf-8 -*-
"""R1: a proxy receipt's label must be true (three controls, written first).

A proxy receipt is ML-DSA-87 signed and is not anchored to any external rail. Its
label is therefore MLDSA87 when the signature verifies, and NONE when it does not.
EXTERNAL_RECORDED is reserved for rail-anchored evidence, and the proxy plane has
no rail link, so it must not appear in the proxy code at all.
"""
from __future__ import annotations

from pathlib import Path

from harmos.services import proxy_service as ps


def test_1_a_verified_signature_is_labelled_mldsa87():
    assert ps.attestation_backing(True) == "MLDSA87"


def test_2_an_unverified_signature_is_labelled_none():
    assert ps.attestation_backing(False) == "NONE"


def test_3_the_proxy_code_never_claims_an_external_anchor():
    assert "EXTERNAL_RECORDED" not in Path(ps.__file__).read_text(encoding="utf-8")
