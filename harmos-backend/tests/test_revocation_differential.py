# -*- coding: utf-8 -*-
"""Port 2 differential — Python reference vs Rust. The byte-format gate.

ENCODE: bytes must match. REFUSE: both sides must raise RevocationError.
Every case names the Python assertion it mirrors.

This is a real gate: a regression in the canonical byte format or in any
validation rule goes red here, not in a signed receipt. The pyclass half
(FRESH / SUPERSEDE / REVOKE / FROM_DICT) is port 2b and is xfail-marked.
"""
from __future__ import annotations
import json, secrets
import pytest
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import (
    RevocationEntry, RevocationError, RevocationList,
    _validate_body, revocation_body_bytes,
)
try:
    import harmos_seal_rs
    HAS_RUST = True
except ImportError:
    HAS_RUST = False

pytestmark = pytest.mark.skipif(not HAS_RUST, reason="harmos_seal_rs not built")
KC = declared_key_class()

@pytest.fixture(scope="module")
def genesis():
    return PQCSigner(secrets.token_hex(32))

def _py_encode(genesis, **over):
    a = dict(key_class=KC, plane="receipts", sequence=1, issued_at=1000,
             expires_at=2000, entries=[])
    a.update(over)
    entries = [RevocationEntry(**e) for e in a["entries"]]
    lst = RevocationList.issue(genesis, key_class=a["key_class"], plane=a["plane"],
                               sequence=a["sequence"], issued_at=a["issued_at"],
                               expires_at=a["expires_at"], entries=entries)
    return revocation_body_bytes(lst._canonical_body())

def _py_refuse(**over):
    a = dict(schema_version="HARMOS-REVOCATION-V1", algorithm="ML-DSA-87",
             digest_algorithm="SHA-512", key_class=KC, plane="receipts",
             sequence=1, issued_at=1000, expires_at=2000, entries=[])
    a.update(over)
    _validate_body(schema_version=a["schema_version"], algorithm=a["algorithm"],
                   digest_algorithm=a["digest_algorithm"], key_class=a["key_class"],
                   plane=a["plane"], sequence=a["sequence"], issued_at=a["issued_at"],
                   expires_at=a["expires_at"], raw_entries=a["entries"])

def _rust_bytes(**over):
    a = dict(schema_version="HARMOS-REVOCATION-V1", algorithm="ML-DSA-87",
             digest_algorithm="SHA-512", key_class=KC, plane="receipts",
             sequence=1, issued_at=1000, expires_at=2000, entries=[])
    a.update(over)
    return bytes(harmos_seal_rs.revocation_signed_bytes(
        a["schema_version"], a["algorithm"], a["digest_algorithm"],
        a["key_class"], a["plane"], a["sequence"], a["issued_at"],
        a["expires_at"], json.dumps(a["entries"])))

ENTRY = {"public_key_hex": "ab"*2592, "revoked_at": 900, "reason": "r", "reinstated": False}

ENCODE = [
    ("empty", {}),
    ("one", {"entries": [ENTRY]}),
    ("sorted", {"entries": [
        {"public_key_hex": "cd"*2592, "revoked_at": 900, "reason": "r2", "reinstated": False},
        {"public_key_hex": "ab"*2592, "revoked_at": 900, "reason": "r1", "reinstated": False}]}),
    ("quote", {"entries": [dict(ENTRY, reason='has "quote"')]}),
    ("backslash", {"entries": [dict(ENTRY, reason="back\\slash")]}),
    ("unicode", {"entries": [dict(ENTRY, reason="caf\u00e9")]}),
    ("emoji", {"entries": [dict(ENTRY, reason="\U0001f510")]}),
    ("max_reason", {"entries": [dict(ENTRY, reason="x"*256)]}),
    ("prod", {"key_class": "PROD"}),
    ("plane_chars", {"plane": "a-b_c"}),
    ("seq_high", {"sequence": 10000}),
]

@pytest.mark.parametrize("name,over", ENCODE, ids=[c[0] for c in ENCODE])
def test_encode_matches(genesis, name, over):
    assert _rust_bytes(**over) == _py_encode(genesis, **over), name

REFUSE = [
    ("schema", {"schema_version": "WRONG"}),
    ("algorithm", {"algorithm": "WRONG"}),
    ("digest", {"digest_algorithm": "WRONG"}),
    ("key_class", {"key_class": "dev"}),
    ("plane_upper", {"plane": "Receipts"}),
    ("plane_empty", {"plane": ""}),
    ("seq_zero", {"sequence": 0}),
    ("issued_neg", {"issued_at": -1}),
    ("expires_le", {"expires_at": 1000}),
    ("lifetime", {"expires_at": 1000 + 90*24*3600 + 1}),
    ("dup_key", {"entries": [ENTRY, ENTRY]}),
    ("revoked_future", {"entries": [dict(ENTRY, revoked_at=1001)]}),
    ("key_short", {"entries": [dict(ENTRY, public_key_hex="ab"*100)]}),
    ("key_upper", {"entries": [dict(ENTRY, public_key_hex="AB"*2592)]}),
    ("reinstated_str", {"entries": [dict(ENTRY, reinstated="false")]}),
]

@pytest.mark.parametrize("name,over", REFUSE, ids=[c[0] for c in REFUSE])
def test_refuse_matches(name, over):
    with pytest.raises(RevocationError):
        _py_refuse(**over)
    with pytest.raises(RevocationError):
        _rust_bytes(**over)

def test_api_surface_present():
    for fn in ("revocation_body_digest", "revocation_signed_bytes"):
        assert hasattr(harmos_seal_rs, fn), f"Rust needs {fn}()"

def test_api_surface_pyclass():
    assert hasattr(harmos_seal_rs, "RevocationList"), "Rust needs the RevocationList pyclass"
    for m in ("from_dict", "assert_fresh", "assert_supersedes", "is_revoked",
              "body_digest_hex", "signed_bytes"):
        assert hasattr(harmos_seal_rs.RevocationList, m), f"Rust needs RevocationList.{m}()"


# ═══════════════════════════════════════════════════════════════════════════
# Port 2b — the pyclass half. D (FRESH), E (SUPERSEDE), F (REVOKE), G (TAMPER).
# Every case runs BOTH implementations and asserts the same outcome.
# ═══════════════════════════════════════════════════════════════════════════

def _py_list(genesis, **over):
    a = dict(key_class=KC, plane="receipts", sequence=1, issued_at=1000,
             expires_at=2000, entries=[])
    a.update(over)
    entries = [RevocationEntry(**e) for e in a["entries"]]
    return RevocationList.issue(genesis, key_class=a["key_class"], plane=a["plane"],
                                sequence=a["sequence"], issued_at=a["issued_at"],
                                expires_at=a["expires_at"], entries=entries)

def _rust_list(genesis, **over):
    lst = _py_list(genesis, **over)
    return harmos_seal_rs.RevocationList.from_dict(
        lst.to_dict(), trusted_genesis_public_key_hex=genesis.public_key_hex)

FRESH = [
    ("before", 999, True), ("at_issued", 1000, False),
    ("before_expiry", 1999, False), ("at_expiry", 2000, True),
    ("after", 2001, True),
]

@pytest.mark.parametrize("name,now,refuses", FRESH, ids=[c[0] for c in FRESH])
def test_fresh_matches(genesis, name, now, refuses):
    py_lst = _py_list(genesis)
    rs_lst = _rust_list(genesis)
    if refuses:
        with pytest.raises(RevocationError):
            py_lst.assert_fresh(now=now)
        with pytest.raises(RevocationError):
            rs_lst.assert_fresh(now=now)
    else:
        py_lst.assert_fresh(now=now)
        rs_lst.assert_fresh(now=now)

def test_supersede_class_gate_fires_without_previous(genesis):
    py_lst = _py_list(genesis)
    rs_lst = _rust_list(genesis)
    py_lst.assert_supersedes(None, expected_key_class=KC, expected_plane="receipts")
    rs_lst.assert_supersedes(None, expected_key_class=KC, expected_plane="receipts")

def test_supersede_silent_drop_refuses(genesis):
    key = "ab" * 2592
    e = {"public_key_hex": key, "revoked_at": 900, "reason": "c", "reinstated": False}
    py_v1 = _py_list(genesis, sequence=1, entries=[e])
    py_v2 = _py_list(genesis, sequence=2, entries=[])
    rs_v1 = _rust_list(genesis, sequence=1, entries=[e])
    rs_v2 = _rust_list(genesis, sequence=2, entries=[])
    with pytest.raises(RevocationError, match="one-way"):
        py_v2.assert_supersedes(py_v1, expected_key_class=KC, expected_plane="receipts")
    with pytest.raises(RevocationError, match="one-way"):
        rs_v2.assert_supersedes(rs_v1, expected_key_class=KC, expected_plane="receipts")

def test_supersede_reinstatement_accepted(genesis):
    key = "ab" * 2592
    e1 = {"public_key_hex": key, "revoked_at": 900, "reason": "c", "reinstated": False}
    e2 = {"public_key_hex": key, "revoked_at": 900, "reason": "rotated", "reinstated": True}
    py_v1 = _py_list(genesis, sequence=1, entries=[e1])
    py_v2 = _py_list(genesis, sequence=2, entries=[e2])
    rs_v1 = _rust_list(genesis, sequence=1, entries=[e1])
    rs_v2 = _rust_list(genesis, sequence=2, entries=[e2])
    py_v2.assert_supersedes(py_v1, expected_key_class=KC, expected_plane="receipts")
    rs_v2.assert_supersedes(rs_v1, expected_key_class=KC, expected_plane="receipts")
    assert py_v2.is_revoked(key) is False
    assert rs_v2.is_revoked(key) is False

def test_supersede_moved_revoked_at_refuses(genesis):
    key = "ab" * 2592
    e1 = {"public_key_hex": key, "revoked_at": 900, "reason": "c", "reinstated": False}
    e2 = {"public_key_hex": key, "revoked_at": 800, "reason": "c", "reinstated": False}
    py_v1 = _py_list(genesis, sequence=1, entries=[e1])
    py_v2 = _py_list(genesis, sequence=2, entries=[e2])
    rs_v1 = _rust_list(genesis, sequence=1, entries=[e1])
    rs_v2 = _rust_list(genesis, sequence=2, entries=[e2])
    with pytest.raises(RevocationError, match="revoked_at moved"):
        py_v2.assert_supersedes(py_v1, expected_key_class=KC, expected_plane="receipts")
    with pytest.raises(RevocationError, match="revoked_at moved"):
        rs_v2.assert_supersedes(rs_v1, expected_key_class=KC, expected_plane="receipts")

def test_is_revoked_malformed_refuses(genesis):
    py_lst = _py_list(genesis)
    rs_lst = _rust_list(genesis)
    for bad in ("zz", "AB" * 2592, "ab" * 100):
        with pytest.raises(RevocationError):
            py_lst.is_revoked(bad)
        with pytest.raises(RevocationError):
            rs_lst.is_revoked(bad)

def test_from_dict_roundtrip(genesis):
    py_lst = _py_list(genesis)
    wire = py_lst.to_dict()
    py_parsed = RevocationList.from_dict(
        wire, trusted_genesis_public_key_hex=genesis.public_key_hex)
    rs_parsed = harmos_seal_rs.RevocationList.from_dict(
        wire, trusted_genesis_public_key_hex=genesis.public_key_hex)
    assert py_parsed.body_digest_hex() == py_lst.body_digest_hex()
    assert rs_parsed.body_digest_hex() == py_lst.body_digest_hex()

def test_from_dict_extra_field_refuses(genesis):
    wire = _py_list(genesis).to_dict()
    wire["extra"] = 1
    with pytest.raises(RevocationError, match="schema exactly"):
        RevocationList.from_dict(wire, trusted_genesis_public_key_hex=genesis.public_key_hex)
    with pytest.raises(RevocationError, match="schema exactly"):
        harmos_seal_rs.RevocationList.from_dict(
            wire, trusted_genesis_public_key_hex=genesis.public_key_hex)

def test_from_dict_wrong_root_refuses(genesis):
    wire = _py_list(genesis).to_dict()
    other = PQCSigner(secrets.token_hex(32))
    with pytest.raises(RevocationError, match="trust root"):
        RevocationList.from_dict(wire, trusted_genesis_public_key_hex=other.public_key_hex)
    with pytest.raises(RevocationError, match="trust root"):
        harmos_seal_rs.RevocationList.from_dict(
            wire, trusted_genesis_public_key_hex=other.public_key_hex)

def test_from_dict_tampered_signature_refuses(genesis):
    wire = _py_list(genesis).to_dict()
    sig = wire["signature"]
    wire["signature"] = ("0" if sig[0] != "0" else "1") + sig[1:]
    with pytest.raises(RevocationError):
        RevocationList.from_dict(wire, trusted_genesis_public_key_hex=genesis.public_key_hex)
    with pytest.raises(RevocationError):
        harmos_seal_rs.RevocationList.from_dict(
            wire, trusted_genesis_public_key_hex=genesis.public_key_hex)
