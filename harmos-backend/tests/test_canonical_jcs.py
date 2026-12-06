# -*- coding: utf-8 -*-
"""RFC 8785 JCS conformance — the HARMOS profile, measured.

VERDICT
    HARMOS is a canonical JSON PROFILE, not a JCS implementation. Four
    divergences from RFC 8785 are pinned below. Three are deliberate
    (floats, booleans, non-ASCII escaping); one is an accident of sorting
    (supplementary characters). The CBOM's §8.5 gate names this file; the
    honest outcome is that RFC 8785 stays CANDIDATE until the divergences
    are either fixed or formally accepted as a profile.

WHAT MATCHES RFC 8785
    §3.2.1    no insignificant whitespace
    §3.2.2.1  the null literal
    §3.2.2.2  quote, backslash, control chars escaped; solidus NOT escaped;
              \\uXXXX hex digits lowercase
    §3.2.2.3  integers: no leading zeros, no plus sign, no decimal point
    §3.2.3    object keys sorted (BMP only — see divergence 4)

WHAT DIVERGES
    1. Non-ASCII strings: HARMOS emits \\uXXXX; RFC 8785 emits UTF-8.
    2. Floats: HARMOS refuses; RFC 8785 specifies ECMAScript formatting.
    3. Booleans: HARMOS refuses; RFC 8785 emits true/false.
    4. Key sorting: HARMOS sorts by code point; RFC 8785 by UTF-16 code
       units. Diverges only for supplementary characters (U+10000+).

WHY THE DIVERGENCES EXIST
    The seal layer's canonical vocabulary is receipts: strings, integers,
    arrays, objects, null. Floats are platform history; booleans invite
    encoding drift; ASCII escaping makes the signed bytes portable across
    every transport. The profile is narrower than JCS on purpose.

THE GATE
    Each divergence has an xfail(strict=True) test that asserts what RFC
    8785 WOULD require. If a divergence is ever fixed, the xfail flips to
    xpass and strict=True fails the suite — the fix cannot land silently.
"""
from __future__ import annotations

import json

import pytest

from harmos.lib.merkle import CanonicalJsonError, canonical_json_bytes


# ── §3.2.1: no insignificant whitespace ──

def test_no_whitespace_anywhere():
    """RFC 8785 §3.2.1: no insignificant whitespace. HARMOS matches."""
    out = canonical_json_bytes({"a": [1, 2, {"b": None}], "c": "x"})
    assert b" " not in out
    assert b"\n" not in out
    assert b"\t" not in out
    assert b"\r" not in out


# ── §3.2.2.1: literals ──

def test_null_is_the_literal_null():
    """RFC 8785 §3.2.2.1: null is the four bytes 'null'. HARMOS matches."""
    assert canonical_json_bytes(None) == b"null"


# ── §3.2.2.2: string escaping (the matching subset) ──

@pytest.mark.parametrize("value,expected", [
    ('"', b'"\\""'),
    ("\\", b'"\\\\"'),
    ("/", b'"/"'),
    ("\n", b'"\\n"'),
    ("\r", b'"\\r"'),
    ("\t", b'"\\t"'),
    ("\b", b'"\\b"'),
    ("\f", b'"\\f"'),
    ("\x00", b'"\\u0000"'),
    ("\x0f", b'"\\u000f"'),
    ("\x1f", b'"\\u001f"'),
], ids=["quote", "backslash", "solidus", "newline", "cr", "tab",
        "backspace", "formfeed", "nul", "0x0f", "0x1f"])
def test_escape_matches_rfc8785(value, expected):
    """RFC 8785 §3.2.2.2: the two-character escapes for \\b \\f \\n \\r \\t,
    \\" and \\\\; \\uXXXX (lowercase) for other control chars; solidus NOT
    escaped. HARMOS matches every one of these."""
    assert canonical_json_bytes(value) == expected


def test_control_chars_use_lowercase_hex():
    """RFC 8785 §3.2.2.2: hex digits in \\uXXXX are lowercase."""
    out = canonical_json_bytes("\x0f")
    assert b"\\u000f" in out
    assert b"\\u000F" not in out


# ── §3.2.2.3: integers ──

@pytest.mark.parametrize("value,expected", [
    (0, b"0"),
    (1, b"1"),
    (-1, b"-1"),
    (42, b"42"),
    (-42, b"-42"),
    (10**18, b"1000000000000000000"),
    (-(10**18), b"-1000000000000000000"),
], ids=["zero", "one", "minus_one", "42", "minus_42", "1e18", "minus_1e18"])
def test_integer_format_matches_rfc8785(value, expected):
    """RFC 8785 §3.2.2.3: integers have no leading zeros, no plus sign,
    no decimal point. HARMOS matches for every integer."""
    assert canonical_json_bytes(value) == expected


# ── §3.2.3: object key sorting (BMP) ──

def test_bmp_key_sorting_matches_rfc8785():
    """RFC 8785 §3.2.3: keys sorted. For BMP characters, code point order
    == UTF-16 code unit order, so HARMOS matches."""
    obj = {"b": 1, "a": 2, "A": 3, "0": 4, "_": 5}
    assert canonical_json_bytes(obj) == b'{"0":4,"A":3,"_":5,"a":2,"b":1}'


# ── divergence 1: non-ASCII escaping ──

def test_divergence_1_non_ascii_is_escaped():
    """HARMOS divergence 1: non-ASCII is \\uXXXX, not UTF-8.

    RFC 8785 §3.2.2.2 emits non-ASCII as UTF-8. HARMOS escapes to ASCII so
    the signed bytes are portable across every transport. This is the
    profile's choice — asserted here, and the RFC's requirement is xfailed
    below."""
    assert canonical_json_bytes("café") == b'"caf\\u00e9"'
    assert canonical_json_bytes("€") == b'"\\u20ac"'
    assert canonical_json_bytes("\U0001f510") == b'"\\ud83d\\udd10"'


@pytest.mark.xfail(
    strict=True,
    reason="RFC 8785 §3.2.2.2 emits non-ASCII as UTF-8; HARMOS escapes to ASCII",
)
def test_divergence_1_rfc8785_would_emit_utf8():
    assert canonical_json_bytes("café") == '"café"'.encode("utf-8")


# ── divergence 2: floats ──

def test_divergence_2_floats_are_refused():
    """HARMOS divergence 2: floats are refused.

    RFC 8785 §3.2.2.3 specifies ECMAScript number formatting (IEEE-754
    shortest round-trip). HARMOS refuses floats because their repr is
    platform history. The refusal is the contract."""
    for value in (1.5, 0.0, -0.0, 1e30, 1e-30,
                  float("inf"), float("-inf"), float("nan")):
        with pytest.raises(CanonicalJsonError):
            canonical_json_bytes(value)


@pytest.mark.xfail(
    strict=True,
    reason="RFC 8785 §3.2.2.3 specifies ECMAScript float formatting; HARMOS refuses floats",
)
def test_divergence_2_rfc8785_would_format_floats():
    assert canonical_json_bytes(1.5) == b"1.5"


# ── divergence 3: booleans ──

def test_divergence_3_booleans_are_refused():
    """HARMOS divergence 3: booleans are refused.

    RFC 8785 §3.2.2.1 emits true/false. HARMOS refuses them because
    receipts carry no booleans and accepting them invites encoding drift."""
    for value in (True, False):
        with pytest.raises(CanonicalJsonError):
            canonical_json_bytes(value)


@pytest.mark.xfail(
    strict=True,
    reason="RFC 8785 §3.2.2.1 emits true/false; HARMOS refuses booleans",
)
def test_divergence_3_rfc8785_would_emit_booleans():
    assert canonical_json_bytes(True) == b"true"


# ── divergence 4: supplementary-character key sorting ──

def test_divergence_4_supplementary_key_sorting():
    """HARMOS divergence 4: keys sort by code point, not UTF-16 code units.

    U+1F510 (🔐) vs U+FF5E (～):
      UTF-16 code units: U+1F510 -> D83D DD10; U+FF5E -> FF5E.
        D83D < FF5E, so RFC 8785 puts the emoji key FIRST.
      Code point order: U+FF5E < U+1F510, so HARMOS puts it SECOND.

    For BMP-only keys the two orders agree, which is why the divergence is
    invisible in every ordinary test."""
    out = canonical_json_bytes({"\U0001f510": 1, "\uff5e": 2})
    assert out == b'{"\\uff5e":2,"\\ud83d\\udd10":1}'


@pytest.mark.xfail(
    strict=True,
    reason="RFC 8785 §3.2.3 sorts by UTF-16 code units; HARMOS sorts by code point",
)
def test_divergence_4_rfc8785_would_sort_by_utf16():
    out = canonical_json_bytes({"\U0001f510": 1, "\uff5e": 2})
    assert out == '{"\U0001f510":1,"\uff5e":2}'.encode("utf-8")


# ── structural invariants (the profile's own contract) ──

def test_output_is_always_ascii():
    """The profile's portability guarantee: every output byte is ASCII."""
    for value in ("café", "€", "\U0001f510", {"k": "v"}, [1, 2, 3], None):
        canonical_json_bytes(value).decode("ascii")


def test_output_round_trips_through_json():
    """The output is valid JSON: json.loads accepts it and returns the
    same value for every case the encoder accepts."""
    cases = [
        None, 0, 1, -1, 10**18,
        "plain", "café", "€", "\U0001f510",
        [], [1, 2, 3], [1, [2, [3]]],
        {}, {"a": 1}, {"a": {"b": [1, 2]}},
    ]
    for value in cases:
        assert json.loads(canonical_json_bytes(value)) == value


def test_empty_containers():
    assert canonical_json_bytes([]) == b"[]"
    assert canonical_json_bytes({}) == b"{}"


def test_deeply_nested():
    value = {"a": {"b": {"c": {"d": [1, 2, {"e": None}]}}}}
    assert canonical_json_bytes(value) == b'{"a":{"b":{"c":{"d":[1,2,{"e":null}]}}}}'


def test_key_order_is_deterministic():
    """The same dict, built in different insertion orders, produces the
    same bytes. This is the whole point of canonicalization."""
    a = {"z": 1, "a": 2, "m": 3}
    b = {"a": 2, "m": 3, "z": 1}
    c = {"m": 3, "z": 1, "a": 2}
    assert canonical_json_bytes(a) == canonical_json_bytes(b) == canonical_json_bytes(c)


def test_unknown_types_are_refused():
    """The profile refuses anything outside its vocabulary."""
    for value in (object(), b"bytes", {1, 2}, complex(1, 2)):
        with pytest.raises(CanonicalJsonError):
            canonical_json_bytes(value)


def test_non_string_keys_are_refused():
    """Object keys must be strings — RFC 8785 §3.2.3 and the profile agree."""
    with pytest.raises(CanonicalJsonError):
        canonical_json_bytes({1: "a"})

# ═══════════════════════════════════════════════════════════════════════════
# The Rust half — the same corpus through the second implementation.
#
# The Python half above proves the encoder matches RFC 8785 on the subset.
# This half proves the Rust encoder matches Python on the SAME corpus, so a
# divergence between the two implementations cannot hide behind a corpus the
# differential does not cover. The Rust escape_ascii is a separate
# implementation; this is where it is held to the same vectors.
#
# The combined RFC 8785 escape vector was verified byte-identical before
# this file was written (2026-12-05): both sides emit the same bytes.
# ═══════════════════════════════════════════════════════════════════════════

try:
    import harmos_seal_rs
    HAS_RUST = True
except ImportError:
    HAS_RUST = False

rust = pytest.mark.skipif(not HAS_RUST, reason="harmos_seal_rs not built")

JCS_CORPUS = [
    None, 0, 1, -1, 42, 10**18, -(10**18),
    "", "plain", "café", "€", "\U0001f510",
    "\u20ac$\u000f\u000aA'\u0042\u0022\u005c\\\"\\/",
    [], [1, 2, 3], [1, [2, [3]]],
    {}, {"a": 1}, {"a": {"b": [1, 2]}},
    {"b": 1, "a": 2, "A": 3, "0": 4, "_": 5},
    {"z": [1, 2, {"y": None}], "a": "x"},
]

@rust
@pytest.mark.parametrize("value", JCS_CORPUS, ids=lambda v: repr(v)[:30])
def test_rust_matches_python_on_the_jcs_corpus(value):
    assert bytes(harmos_seal_rs.canonical_json_bytes(value)) == canonical_json_bytes(value)

@rust
@pytest.mark.parametrize("value", [True, False, 1.5, 0.0, -0.0, 1e30,
                                   float("inf"), float("nan")],
                         ids=["true", "false", "1.5", "0.0", "-0.0", "1e30", "inf", "nan"])
def test_rust_refuses_what_python_refuses(value):
    with pytest.raises(CanonicalJsonError):
        canonical_json_bytes(value)
    with pytest.raises(CanonicalJsonError):
        harmos_seal_rs.canonical_json_bytes(value)

@rust
def test_rust_refuses_unknown_types():
    for value in (object(), b"bytes", {1, 2}, complex(1, 2)):
        with pytest.raises(CanonicalJsonError):
            harmos_seal_rs.canonical_json_bytes(value)

@rust
def test_rust_output_is_ascii():
    for value in ("café", "€", "\U0001f510", {"k": "v"}, [1, 2, 3], None):
        bytes(harmos_seal_rs.canonical_json_bytes(value)).decode("ascii")
