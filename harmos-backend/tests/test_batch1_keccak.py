# -*- coding: utf-8 -*-
"""G47: the Keccak-256 path must be real Keccak or fail loudly — three controls, written first.

Today the code imports the `Crypto` package, which this environment does not have
(only `pycryptodomex`, which provides `Cryptodome`). The ImportError is swallowed
and SHA3-256 is returned, which is a different hash. EVM hashes computed by the
platform are therefore wrong without any error.
"""
from __future__ import annotations

import sys

import pytest

from harmos.services.chronicle_service import ChronicleCryptoEngine

KECCAK_EMPTY = bytes.fromhex("c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
SHA3_EMPTY = bytes.fromhex("a7ffc6f8bf1ed76651c14756a061d662f580ff4de43b49fa82d80a4b80f8434a")


def test_1_keccak_of_empty_input_matches_the_known_vector():
    assert ChronicleCryptoEngine.keccak256(b"") == KECCAK_EMPTY
    assert ChronicleCryptoEngine.keccak256(b"") != SHA3_EMPTY


def test_2_without_a_keccak_backend_it_refuses_instead_of_falling_back(monkeypatch):
    monkeypatch.setitem(sys.modules, "Crypto.Hash", None)
    monkeypatch.setitem(sys.modules, "Crypto.Hash.keccak", None)
    monkeypatch.setitem(sys.modules, "Cryptodome.Hash", None)
    monkeypatch.setitem(sys.modules, "Cryptodome.Hash.keccak", None)
    with pytest.raises(RuntimeError, match="keccak"):
        ChronicleCryptoEngine.keccak256(b"")


def test_3_the_backend_label_never_claims_a_fallback_is_keccak():
    label = ChronicleCryptoEngine.keccak_backend()
    assert "NOT-keccak" not in label
    assert "fallback" not in label.lower()
