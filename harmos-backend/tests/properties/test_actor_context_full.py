# -*- coding: utf-8 -*-
"""Comprehensive ActorContext validation — kill every surviving mutant.

The 18-mutant gate on __post_init__ had 2 survivors. These tests
target the specific mutations mutmut 3.x generates on the validation
branches.
"""
from __future__ import annotations
import pytest
from harmos.lib.seal.envelope import ACTOR_TYPES
from harmos.lib.seal.exceptions import SealPayloadError
from harmos.lib.seal.writer import ActorContext

VALID = "a" * 128


# ─── Positive baseline ──────────────────────────────────────────────
@pytest.mark.parametrize("actor_type", sorted(ACTOR_TYPES))
def test_valid_actor_type(actor_type):
    assert ActorContext(actor_type, "id", VALID).actor_type == actor_type


# ─── Non-str of various lengths (proves or/and on isinstance+len) ──
@pytest.mark.parametrize("bad", [
    b"a" * 128,        # non-str, CORRECT length (proves `or` not `and`)
    b"a" * 127,        # non-str, wrong length
    b"a" * 129,        # non-str, wrong length
    bytearray(b"a" * 128),  # bytearray is not str
    ["a"] * 128,       # list is not str
    (("a",) * 128),    # tuple is not str
])
def test_non_string_digest_rejected(bad):
    with pytest.raises(SealPayloadError, match="must be 128 hex"):
        ActorContext("system", "id", bad)


# ─── Valid str of every length around 128 (proves `_HEX128 == 128`) ─
@pytest.mark.parametrize("length", [0, 1, 63, 64, 127, 129, 130, 256, 512])
def test_wrong_length_str_rejected(length):
    with pytest.raises(SealPayloadError, match="must be 128 hex"):
        ActorContext("system", "id", "a" * length)


def test_exact_length_128_accepted():
    """If _HEX128 is mutated to 127 or 129, this fails."""
    ActorContext("system", "id", "a" * 128)


# ─── Base-16 validation (proves int(d, 16) is called with base 16) ─
@pytest.mark.parametrize("digest", [
    "f" * 128,                      # 'f' is hex but not base 10
    "abcdef0123456789" * 8,         # mixed
    "0123456789ABCDEF" * 8,         # uppercase
    "A" * 128,                      # uppercase hex
])
def test_base16_hex_accepted(digest):
    """If int(d, 10) or int(d, 8) is used, 'f'*128 fails."""
    ActorContext("system", "id", digest)


@pytest.mark.parametrize("bad", [
    "g" * 128,   # not hex
    "z" * 128,   # not hex
    "A" * 127 + "g",
    " " * 128,
    "-" * 128,
])
def test_non_hex_rejected(bad):
    with pytest.raises((SealPayloadError, ValueError)):
        ActorContext("system", "id", bad)


# ─── actor_id falsy variants ────────────────────────────────────────
@pytest.mark.parametrize("bad_id", ["", None, 0, False, [], {}])
def test_falsy_actor_id_rejected(bad_id):
    with pytest.raises(SealPayloadError, match="actor_id is empty"):
        ActorContext("system", bad_id, VALID)


def test_whitespace_actor_id_accepted():
    """Whitespace is truthy — must NOT be rejected."""
    ActorContext("system", " ", VALID)


# ─── actor_type rejection ──────────────────────────────────────────
@pytest.mark.parametrize("bad_type", [
    "", "BOGUS", "PLATFORM", "SYSTEM", "system ", " system",
    "root", "admin", "none", None, 123, False, 0,
])
def test_bad_actor_type_rejected(bad_type):
    with pytest.raises(SealPayloadError, match="unknown actor_type"):
        ActorContext(bad_type, "id", VALID)


# ─── Immutability ───────────────────────────────────────────────────
def test_frozen():
    ctx = ActorContext("system", "id", VALID)
    with pytest.raises(Exception):
        ctx.actor_type = "platform"
