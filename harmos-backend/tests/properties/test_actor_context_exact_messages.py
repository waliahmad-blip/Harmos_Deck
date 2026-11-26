# -*- coding: utf-8 -*-
"""Exact message assertions kill the 2 string-literal mutants.

pytest.raises(match=...) uses re.search, so a mutated message with
"XX" prefixes still matches the substring. Exact equality kills them.
"""
from __future__ import annotations
import pytest
from harmos.lib.seal.exceptions import SealPayloadError
from harmos.lib.seal.writer import ActorContext

VALID = "a" * 128


def test_empty_actor_id_exact_message():
    """Kills mutmut_5: 'actor_id is empty' -> 'XXactor_id is emptyXX'."""
    with pytest.raises(SealPayloadError) as exc:
        ActorContext("system", "", VALID)
    assert str(exc.value) == "actor_id is empty", f"got {str(exc.value)!r}"


def test_wrong_length_digest_exact_message():
    """Kills mutmut_12: '... must be 128 hex' -> 'XX... must be 128 hexXX'."""
    with pytest.raises(SealPayloadError) as exc:
        ActorContext("system", "id", "a" * 127)
    assert str(exc.value) == "actor_assertion_digest must be 128 hex", (
        f"got {str(exc.value)!r}")
