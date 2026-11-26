# -*- coding: utf-8 -*-
"""ActorContext.__post_init__ — every validation branch must fire.

The 18 surviving mutants from the mutation gate were all on this
function: no test exercised the five refusal branches.
"""
from __future__ import annotations
import pytest
from harmos.lib.seal.envelope import ACTOR_TYPES
from harmos.lib.seal.exceptions import SealPayloadError
from harmos.lib.seal.writer import ActorContext

VALID_DIGEST = "a" * 128


@pytest.mark.parametrize("actor_type", sorted(ACTOR_TYPES))
def test_actor_context_accepts_every_valid_actor_type(actor_type):
    ctx = ActorContext(actor_type, "some-id", VALID_DIGEST)
    assert ctx.actor_type == actor_type


@pytest.mark.parametrize("bad_type", ["", "bogus", "PLATFORM", "SYSTEM", "platform ", " platform", "root", "admin", "none", None, 123])
def test_actor_context_rejects_unknown_actor_type(bad_type):
    with pytest.raises(SealPayloadError, match="unknown actor_type"):
        ActorContext(bad_type, "some-id", VALID_DIGEST)


@pytest.mark.parametrize("bad_id", ["", None, 0])
def test_actor_context_rejects_empty_actor_id(bad_id):
    with pytest.raises(SealPayloadError, match="actor_id is empty"):
        ActorContext("system", bad_id, VALID_DIGEST)


def test_actor_context_accepts_whitespace_id():
    ctx = ActorContext("system", " ", VALID_DIGEST)
    assert ctx.actor_id == " "


@pytest.mark.parametrize("bad_digest", [None, 12345, b"a" * 128])
def test_actor_context_rejects_non_string_digest(bad_digest):
    with pytest.raises(SealPayloadError, match="must be 128 hex"):
        ActorContext("system", "id", bad_digest)


@pytest.mark.parametrize("length", [0, 1, 127, 129, 256])
def test_actor_context_rejects_wrong_length_digest(length):
    with pytest.raises(SealPayloadError, match="must be 128 hex"):
        ActorContext("system", "id", "a" * length)


@pytest.mark.parametrize("bad_char", ["z", "Z", "g", "!", " ", "-", "_"])
def test_actor_context_rejects_non_hex_digest(bad_char):
    with pytest.raises((SealPayloadError, ValueError)):
        ActorContext("system", "id", bad_char * 128)


@pytest.mark.parametrize("digest", ["0" * 128, "f" * 128, "F" * 128, "0123456789abcdef" * 8, "0123456789ABCDEF" * 8])
def test_actor_context_accepts_valid_hex_digest(digest):
    ctx = ActorContext("system", "id", digest)
    assert ctx.actor_assertion_digest == digest


def test_actor_context_is_frozen():
    ctx = ActorContext("system", "id", VALID_DIGEST)
    with pytest.raises((AttributeError, Exception)):
        ctx.actor_type = "platform"
