"""Seal canonical JSON — Python vs Rust differential.

The seal layer canonicalizes before hashing. If the Rust canonicalizer
diverges from Python by one byte, every seal hash diverges.

Two classes of case:
  - ENCODE: both produce the same bytes
  - REFUSE: both raise CanonicalJsonError (booleans and floats are
    outside the canonical receipt vocabulary)

Governing spec: docs/WIRE_FORMAT.md (canonical JSON), RFC 8785 (JCS).
"""
from __future__ import annotations

import pytest

from harmos.lib import merkle
from harmos.lib.merkle import CanonicalJsonError

try:
    import harmos_seal_rs
    HAS_RUST = True
except Exception:
    HAS_RUST = False

pytestmark = pytest.mark.skipif(
    not HAS_RUST, reason="harmos_seal_rs not built")


# Cases that MUST encode — both sides produce identical bytes.
ENCODE_CORPUS = [
    None,
    0, 1, -1, 42, -42, 2**53, -(2**53),
    "", "a", "hello", "hello world",
    '"', '\\', '\n', '\r', '\t', '\b', '\f', '\x00', '\x1f',
    'a"b', 'a\\b', 'a\nb', 'a\tb', 'a\x00b',
    'café', '日本語', '🎉', 'a\u0301', 'Ω', 'ß',
    [], [1, 2, 3], [1, [2, [3, [4]]]],
    {}, {"a": 1}, {"a": 1, "b": 2},
    {"b": 2, "a": 1},
    {"a": {"b": {"c": 1}}},
    {"Z": 1, "a": 2, "A": 3},
    {"10": 1, "2": 2, "1": 3},
    {"": 1},
    {"a": None}, {"a": []}, {"a": {}},
    {"msg": 'line1\nline2', "path": 'C:\\Users\\test'},
    {"café": 1, "naïve": 2},
    {"k" + str(i): i for i in range(20)},
    list(range(50)),
]

# Cases that MUST refuse — both raise CanonicalJsonError.
REFUSE_CORPUS = [
    True, False,
    0.0, -0.0, 1.5, -1.5, 1e10, 1e-10, 3.141592653589793,
    1.0, 100.0, 0.1, 0.2, 0.3,
    {"name": "test", "value": 42, "active": True, "tags": ["a", "b"]},
    [1, 2.5, 3],
    {"nested": {"deep": 1.5}},
]


@pytest.mark.parametrize("case", ENCODE_CORPUS, ids=lambda c: repr(c)[:40])
def test_canonical_matches_rust(case):
    py = merkle.canonical_json_bytes(case)
    rs = bytes(harmos_seal_rs.canonical_json_bytes(case))
    assert py == rs, (
        f"canonical divergence for {case!r}\n"
        f"  py: {py!r}\n"
        f"  rs: {rs!r}")


@pytest.mark.parametrize("case", REFUSE_CORPUS, ids=lambda c: repr(c)[:40])
def test_both_refuse_with_the_same_class(case):
    """Booleans and floats are outside the canonical vocabulary. Both
    implementations must raise CanonicalJsonError — a caller doing
    `except CanonicalJsonError` must catch both."""
    with pytest.raises(CanonicalJsonError):
        merkle.canonical_json_bytes(case)
    with pytest.raises(CanonicalJsonError):
        harmos_seal_rs.canonical_json_bytes(case)


def test_canonical_digest_matches_rust():
    """The digest is sha512(DOMAIN_CANONICAL_JSON + canonical_bytes) —
    the domain prefix is part of the contract, not optional."""
    case = {"name": "test", "value": 42, "tags": ["a", "b"]}
    py = merkle.canonical_json_digest(case)
    rs_bytes = bytes(harmos_seal_rs.canonical_json_bytes(case))
    import hashlib
    rs = hashlib.sha512(merkle.DOMAIN_CANONICAL_JSON + rs_bytes).digest()
    assert py == rs


def test_canonical_is_deterministic():
    case = {"b": 2, "a": 1, "c": [3, 2, 1]}
    a = merkle.canonical_json_bytes(case)
    b = merkle.canonical_json_bytes(case)
    assert a == b


def test_canonical_sorts_keys():
    case = {"Z": 1, "a": 2, "A": 3}
    out = merkle.canonical_json_bytes(case)
    assert out.index(b'"A"') < out.index(b'"Z"') < out.index(b'"a"')
