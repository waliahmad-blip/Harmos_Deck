# -*- coding: utf-8 -*-
"""Stage 2B: conduit C3 factory and write freeze — controls first."""
from __future__ import annotations

import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt_v2 import assert_versioned_write
from harmos.services.conduit_service import C3SessionFactory
from harmos.services.c3_handshake import C3Identity


def test_1_c3_factory_establishes_a_handshake():
    signer = PQCSigner(secrets.token_hex(32))
    identity = C3Identity("node-1", signer, "DEV")
    factory = C3SessionFactory(identity, {})
    state, flight1 = factory.establish(signer.public_key_hex)
    assert flight1.startswith(b"V"), "flight1 must start with the V TLV tag"


def test_2_write_freeze_refuses_an_unversioned_write():
    with pytest.raises(ValueError, match="frozen"):
        assert_versioned_write("")


def test_3_write_freeze_allows_a_versioned_write():
    assert_versioned_write("v2")
