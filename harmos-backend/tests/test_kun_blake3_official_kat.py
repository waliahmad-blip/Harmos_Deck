"""BLAKE3 official test vectors — the world-vector KAT (§132 doctrine).

Source: BLAKE3-team/BLAKE3 test_vectors.json (committed at
dev/kun/blake3_official_vectors.json, 36 cases).

Schema (verified against the file, 2026-12-05):
  - cases live under "cases" (not "tests")
  - key: the 32-byte ASCII string in "key" (NOT hex)
  - context_string: ASCII (47 bytes, within the 1..64 derive_key bound)
  - inputs: bytes(i % 251 for i in range(input_len)) — the generator's
    repeating 0..250 rule, stated in the file's _comment
  - outputs are EXTENDED (128-byte hex); our 32-byte digest must match
    the FIRST 64 hex chars — the file's own instruction: "implementations
    should also check that the first 32 bytes match their default-length
    output"

All three modes: hash, keyed_hash, derive_key.
"""
from __future__ import annotations

import json
import pathlib

import pytest

from harmos.lib.kun.blake3_reference import blake3, derive_key, mac

_VECTORS = (pathlib.Path(__file__).resolve().parents[1]
            / "dev" / "kun" / "blake3_official_vectors.json")

pytestmark = pytest.mark.skipif(
    not _VECTORS.exists(), reason="official vectors file not present")


def _cases():
    data = json.loads(_VECTORS.read_text())
    key = data["key"].encode("ascii")
    context = data["context_string"].encode("ascii")
    return data["cases"], key, context


def _inp(length: int) -> bytes:
    return bytes(i % 251 for i in range(length))


def test_official_vector_count():
    cases, _, _ = _cases()
    assert len(cases) >= 30, (
        f"expected ~36 official vectors, got {len(cases)}")


def test_official_hash_all_lengths():
    cases, _, _ = _cases()
    for case in cases:
        got = blake3(_inp(case["input_len"])).hex()
        assert got == case["hash"][:64], (
            f"hash input_len={case['input_len']}")


def test_official_keyed_all_lengths():
    cases, key, _ = _cases()
    for case in cases:
        got = mac(key, _inp(case["input_len"])).hex()
        assert got == case["keyed_hash"][:64], (
            f"keyed input_len={case['input_len']}")


def test_official_derive_key_all_lengths():
    cases, _, context = _cases()
    for case in cases:
        got = derive_key(context, _inp(case["input_len"])).hex()
        assert got == case["derive_key"][:64], (
            f"derive_key input_len={case['input_len']}")


def test_extended_output_prefix_semantics():
    """The file's own instruction: the first 32 bytes of the extended
    output equal the default-length output. Spot-check via the binding."""
    cases, _, _ = _cases()
    case = cases[0]
    # the official extended output is 131 bytes (262 hex chars)
    assert len(case["hash"]) == 262, (
        f"extended output {len(case['hash'])} chars, expected 262")
    assert blake3(_inp(0)).hex() == case["hash"][:64]


def test_keyed_mode_internal_consistency():
    """Multi-chunk keyed path: boundary behavior 1023/1024/1025."""
    key = b"whats the Elvish word for friend"
    base = _inp(1025)
    assert mac(key, base[:1023]) != mac(key, base[:1024])
    assert mac(key, base[:1024]) != mac(key, base[:1025])
