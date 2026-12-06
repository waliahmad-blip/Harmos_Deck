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

@pytest.mark.xfail(reason="port 2b: the RevocationList pyclass is not wired yet", strict=False)
def test_api_surface_pyclass():
    assert hasattr(harmos_seal_rs, "RevocationList"), "Rust needs the RevocationList pyclass"
