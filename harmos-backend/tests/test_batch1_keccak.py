# -*- coding: utf-8 -*-
"""G47: the Keccak-256 path must be real Keccak or fail loudly.

Today the code imports the `Crypto` package, which this environment does not
have (only `pycryptodomex`, which provides `Cryptodome`). The ImportError is
swallowed and SHA3-256 is returned, which is a different hash. EVM hashes
computed by the platform are therefore wrong without any error.

Vectors are pinned at three lengths plus the empty string, and Keccak is
asserted to differ from SHA3 for non-empty input, so a silent swap to SHA3
cannot pass on the empty vector alone.
"""
from __future__ import annotations

import hashlib
import sys

import pytest

from harmos.services.chronicle_service import ChronicleCryptoEngine

VECTORS = {
    b"": "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470",
    b"abc": "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45",
    b"The quick brown fox jumps over the lazy dog":
        "4d741b6f1eb29cb2a9b9911c82f56fa8d73b04959d3d9d222895df6c0b28aa15",
}


def test_1_keccak_of_empty_input_matches_the_known_vector():
    assert ChronicleCryptoEngine.keccak256(b"") == bytes.fromhex(VECTORS[b""])


@pytest.mark.parametrize("payload,expected", sorted(VECTORS.items()))
def test_2_every_known_vector_matches(payload, expected):
    assert ChronicleCryptoEngine.keccak256(payload).hex() == expected


@pytest.mark.parametrize("payload", [p for p in VECTORS if p])
def test_3_keccak_differs_from_sha3_for_non_empty_input(payload):
    assert ChronicleCryptoEngine.keccak256(payload) != hashlib.sha3_256(payload).digest()


def test_4_output_is_32_bytes():
    assert len(ChronicleCryptoEngine.keccak256(b"length probe")) == 32


def test_5_without_a_keccak_backend_it_refuses_instead_of_falling_back(monkeypatch):
    monkeypatch.setitem(sys.modules, "Crypto.Hash", None)
    monkeypatch.setitem(sys.modules, "Crypto.Hash.keccak", None)
    monkeypatch.setitem(sys.modules, "Cryptodome.Hash", None)
    monkeypatch.setitem(sys.modules, "Cryptodome.Hash.keccak", None)
    with pytest.raises(RuntimeError, match="keccak"):
        ChronicleCryptoEngine.keccak256(b"")


def test_6_the_backend_label_never_claims_a_fallback_is_keccak():
    label = ChronicleCryptoEngine.keccak_backend()
    assert "NOT-keccak" not in label
    assert "fallback" not in label.lower()
