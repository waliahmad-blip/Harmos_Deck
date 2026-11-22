# -*- coding: utf-8 -*-
"""C3 wave C: membership and genesis-signed certificates — controls, written first.

A certificate binds a node identity to its ML-DSA-87 public key, key class and a
monotonic sequence. It is signed by the Genesis root under a dedicated context.
Verification pins the Genesis root out of band and never trusts a carried key.
"""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.c3_membership import (
    C3MembershipError, build_certificate, verify_certificate,
)

CTX = b"HARMOS-SIG-V2:conduit:membership"


@pytest.fixture()
def genesis() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture()
def node() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


def _cert(genesis, node, **overrides):
    fields = {
        "node_id": "node-1",
        "public_key_hex": node.public_key_hex,
        "key_class": "DEV",
        "sequence": 1,
    }
    fields.update(overrides)
    return build_certificate(genesis, fields)


def test_1_a_genesis_signed_certificate_verifies(genesis, node):
    cert = _cert(genesis, node)
    assert verify_certificate(cert, genesis.public_key_hex) is True


def test_2_a_certificate_signed_by_an_impostor_is_refused(genesis, node):
    impostor = PQCSigner(secrets.token_hex(32))
    cert = _cert(impostor, node)
    assert verify_certificate(cert, genesis.public_key_hex) is False


def test_3_a_tampered_public_key_breaks_the_digest(genesis, node):
    cert = _cert(genesis, node)
    cert["fields"]["public_key_hex"] = PQCSigner(secrets.token_hex(32)).public_key_hex
    assert verify_certificate(cert, genesis.public_key_hex) is False


def test_4_a_non_positive_sequence_is_refused(genesis, node):
    with pytest.raises(C3MembershipError, match="sequence"):
        _cert(genesis, node, sequence=0)


def test_5_a_public_key_of_the_wrong_length_is_refused(genesis, node):
    with pytest.raises(C3MembershipError, match="public key"):
        _cert(genesis, node, public_key_hex="00" * 32)


def test_6_verification_requires_the_pinned_root(genesis, node):
    cert = _cert(genesis, node)
    with pytest.raises(C3MembershipError, match="root"):
        verify_certificate(cert, "")
