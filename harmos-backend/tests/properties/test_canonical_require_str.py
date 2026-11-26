# -*- coding: utf-8 -*-
"""Direct tests for canonical.require_str — kill 6 no-tests mutants.

Mutant map (from mutmut show):
- mutmut_1: 'or not value' -> 'and not value'
- mutmut_2: 'not isinstance' -> 'isinstance'
- mutmut_3: 'or not value' -> 'or value'
- mutmut_4: raise message -> None
- mutmut_5: '>' -> '>='
- mutmut_6: raise message -> None
"""
from __future__ import annotations
import pytest
from harmos.lib.seal.canonical import require_str
from harmos.lib.seal.exceptions import SealPayloadError


def test_valid_string_returned():
    assert require_str("a", "x", 10) == "a"


def test_exact_length_accepted():
    assert require_str("a" * 10, "x", 10) == "a" * 10


def test_over_length_rejected_with_message():
    with pytest.raises(SealPayloadError) as exc:
        require_str("a" * 11, "x", 10)
    assert "exceeds" in str(exc.value)
    assert str(exc.value) != "None"


def test_empty_string_rejected_with_message():
    with pytest.raises(SealPayloadError) as exc:
        require_str("", "x", 10)
    assert "non-empty" in str(exc.value)
    assert str(exc.value) != "None"


def test_non_string_rejected():
    with pytest.raises(SealPayloadError) as exc:
        require_str(123, "x", 10)
    assert "non-empty" in str(exc.value)


def test_none_rejected():
    with pytest.raises(SealPayloadError):
        require_str(None, "x", 10)


def test_whitespace_string_accepted():
    assert require_str(" ", "x", 10) == " "
