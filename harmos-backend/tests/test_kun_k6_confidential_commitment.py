"""Contract tests for the hiding-commitment prototype.

Pin: canonical framing (no concatenation ambiguity), the 256-bit
randomness floor, binding/hiding honesty in the docstring, domain
separation, tamper rejection, demonstrative equivocation resistance,
and that nothing here claims ZK or touches a statement wire.
"""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _load(name, relpath):
    spec = importlib.util.spec_from_file_location(name, BACKEND_ROOT / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def cc():
    return _load("k6_confidential_commitment",
                 "dev/kun/k6_confidential_commitment.py")


@pytest.fixture(scope="module")
def r32():
    return hashlib.blake2b(b"test-seed", digest_size=32).digest()


# ----------------------------------------------------------------------
# Determinism and sensitivity.
# ----------------------------------------------------------------------

def test_deterministic(cc, r32):
    assert cc.commit(b"m", r32) == cc.commit(b"m", r32)


def test_message_bit_flip_changes_commitment(cc, r32):
    c1 = cc.commit(b"message-A", r32)
    c2 = cc.commit(b"message-B", r32)
    assert c1 != c2


def test_randomness_bit_flip_changes_commitment(cc, r32):
    r2 = bytearray(r32)
    r2[0] ^= 1
    assert cc.commit(b"m", r32) != cc.commit(b"m", bytes(r2))


def test_distinct_randomness_gives_distinct_commitments(cc):
    seen = set()
    for i in range(64):
        r = hashlib.blake2b(f"r{i}".encode(), digest_size=32).digest()
        seen.add(cc.commit(b"fixed-message", r))
    assert len(seen) == 64


# ----------------------------------------------------------------------
# Canonical framing.
# ----------------------------------------------------------------------

def test_concatenation_ambiguity_eliminated(cc, r32):
    # (b"ab", b"c") vs (b"a", b"bc") as message splits must differ —
    # the length prefix makes the framing unambiguous.
    c1 = cc.commit(b"abc", r32)
    c2 = cc.commit(b"abc", r32, tag=b"x")
    assert c1 != c2  # tag separation sanity
    # Same total bytes, different framing: tag vs message boundary.
    c3 = cc.commit(b"bc", r32, tag=b"a")
    c4 = cc.commit(b"a", r32, tag=b"bc")
    assert c3 != c4


def test_tag_domain_separation(cc, r32):
    c1 = cc.commit(b"m", r32, tag=b"purpose-1")
    c2 = cc.commit(b"m", r32, tag=b"purpose-2")
    assert c1 != c2


def test_empty_message_commits(cc, r32):
    c = cc.commit(b"", r32)
    assert len(c) == cc.DIGEST_SIZE
    assert cc.verify(b"", r32, c)


# ----------------------------------------------------------------------
# Randomness floor.
# ----------------------------------------------------------------------

def test_short_randomness_rejected_at_commit(cc):
    with pytest.raises(ValueError):
        cc.commit(b"m", b"too-short")


def test_short_randomness_fails_verify(cc):
    assert cc.verify(b"m", b"too-short", b"\x00" * 32) is False


def test_randomness_floor_is_256_bits(cc):
    assert cc.MIN_RANDOMNESS_BYTES == 32


# ----------------------------------------------------------------------
# Verify and tamper.
# ----------------------------------------------------------------------

def test_verify_roundtrip(cc, r32):
    c = cc.commit(b"payload", r32)
    assert cc.verify(b"payload", r32, c)


def test_tampered_message_fails(cc, r32):
    c = cc.commit(b"payload", r32)
    assert not cc.verify(b"payloae", r32, c)


def test_tampered_commitment_fails(cc, r32):
    c = bytearray(cc.commit(b"payload", r32))
    c[0] ^= 1
    assert not cc.verify(b"payload", r32, bytes(c))


def test_wrong_tag_fails(cc, r32):
    c = cc.commit(b"payload", r32, tag=b"a")
    assert not cc.verify(b"payload", r32, c, tag=b"b")


# ----------------------------------------------------------------------
# Demonstrative binding (equivocation search).
# ----------------------------------------------------------------------

def test_equivocation_search_finds_nothing_small(cc, r32):
    found, _ = cc.find_second_opening(b"true-message", r32,
                                      b"forged-message",
                                      max_trials=1 << 12)
    assert not found


def test_equivocation_search_api_shape(cc, r32):
    # The demo path: identical message/alt with identical derived r
    # would trivially collide; guard the function's honesty instead —
    # it searches randomness only, never reuses the supplied r.
    found, second = cc.find_second_opening(b"m", r32, b"m",
                                           max_trials=1 << 8)
    assert not found and second == b""


# ----------------------------------------------------------------------
# Honesty pins: what this does and does NOT claim.
# ----------------------------------------------------------------------

def test_docstring_claims_computational_not_statistical(cc):
    src = Path(cc.__file__).read_text(encoding="utf-8")
    assert "computational" in src
    assert "random-oracle model" in src or "ROM" in src
    assert "NOT statistical" in src or "not statistical" in src.lower()


def test_docstring_disclaims_zero_knowledge(cc):
    src = Path(cc.__file__).read_text(encoding="utf-8")
    assert "NOT PROVIDED" in src or "not provided" in src.lower()


def test_poseidon_not_hardcoded(cc):
    src = Path(cc.__file__).read_text(encoding="utf-8")
    assert "deliberately NOT Poseidon2-hardcoded" in src


def test_open_obligations_declared(cc):
    joined = " ".join(cc.OPEN_OBLIGATIONS)
    for needle in ("in-circuit", "QROM", "witness-hiding",
                   "key-commitment", "wire into"):
        assert needle in joined


def test_report_renders(cc):
    text = cc.report()
    assert "hiding commitment" in text
    assert "NOT zero knowledge" in text or "NOT PROVIDED" in text


# ----------------------------------------------------------------------
# Isolation: no statement impact.
# ----------------------------------------------------------------------

def test_strict_pins_untouched():
    spec = importlib.util.spec_from_file_location(
        "stmt_cc", BACKEND_ROOT / "dev/kun/k6_i300_statement.py")
    stmt = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("stmt_cc", stmt)
    spec.loader.exec_module(stmt)
    assert len(stmt.build_statement().open_pins()) == 0
