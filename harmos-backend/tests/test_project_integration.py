# -*- coding: utf-8 -*-
"""The project integration test — every seam, end to end.

The unit tests prove each component in isolation. The differentials prove
two implementations agree. Neither proves the components compose. A receipt
that signs correctly, seals correctly, and revokes correctly can still fail
to verify if the seams between them are wrong.

WHAT IT COVERS
    1. Key generation and determinism
    2. Canonical JSON: Python and Rust byte-identical, every type
    3. Merkle: leaf, node, root, proof, multi-proof, empty, odd promotion
    4. Revocation: issue, from_dict, supersede, revoke, reinstate, tamper
    5. check_receipt_key: every outcome
    6. The full path: sign -> seal -> merkle -> revoke -> verify
    7. Tamper at every layer
    8. Cross-implementation: every hash, both sides
"""
from __future__ import annotations

import hashlib
import secrets

import pytest

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import (
    EMPTY_ROOT, MerkleTree, PQCSigner, leaf_hash, node_hash,
)
from harmos.lib.revocation import (
    RevocationEntry, RevocationError, RevocationList, check_receipt_key,
)

try:
    import harmos_seal_rs
    HAS_RUST = True
except ImportError:
    HAS_RUST = False

KC = declared_key_class()
rust = pytest.mark.skipif(not HAS_RUST, reason="harmos_seal_rs not built")


# ── 1. key generation ──

def test_signer_is_deterministic_from_seed():
    seed = "ab" * 32
    assert PQCSigner(seed).public_key_hex == PQCSigner(seed).public_key_hex


def test_different_seeds_produce_different_keys():
    a = PQCSigner(secrets.token_hex(32))
    b = PQCSigner(secrets.token_hex(32))
    assert a.public_key_hex != b.public_key_hex


def test_public_key_is_the_right_length():
    assert len(PQCSigner(secrets.token_hex(32)).public_key_hex) == 5184


# ── 2. canonical JSON ──

CANONICAL_CORPUS = [
    None, 0, 1, -1, 42, 10**18, -(10**18),
    "", "plain", "café", "€", "\U0001f510",
    [], [1, 2, 3], [1, [2, [3]]],
    {}, {"a": 1}, {"a": {"b": [1, 2]}},
    {"b": 1, "a": 2, "A": 3, "0": 4, "_": 5},
]


@rust
@pytest.mark.parametrize("value", CANONICAL_CORPUS, ids=lambda v: repr(v)[:30])
def test_canonical_json_matches_rust(value):
    from harmos.lib.merkle import canonical_json_bytes
    assert bytes(harmos_seal_rs.canonical_json_bytes(value)) == canonical_json_bytes(value)


@rust
@pytest.mark.parametrize("value", [True, False, 1.5, 0.0, 1e30],
                         ids=["true", "false", "1.5", "0.0", "1e30"])
def test_canonical_json_refuses_the_same_types(value):
    from harmos.lib.merkle import CanonicalJsonError, canonical_json_bytes
    with pytest.raises(CanonicalJsonError):
        canonical_json_bytes(value)
    with pytest.raises(CanonicalJsonError):
        harmos_seal_rs.canonical_json_bytes(value)


# ── 3. merkle ──

@rust
@pytest.mark.parametrize("data", [b"", b"a", b"leaf0", b"\x00\xff", b"x" * 1000],
                         ids=["empty", "a", "leaf0", "nul_ff", "long"])
def test_leaf_hash_matches_rust(data):
    assert bytes.fromhex(harmos_seal_rs.merkle_leaf(data)) == leaf_hash(data)


@rust
def test_node_hash_matches_rust():
    l, r = leaf_hash(b"left"), leaf_hash(b"right")
    assert bytes.fromhex(harmos_seal_rs.merkle_node(l.hex(), r.hex())) == node_hash(l, r)


@rust
@pytest.mark.parametrize("n", list(range(0, 17)))
def test_merkle_root_matches_rust(n):
    leaves = [f"leaf{i}".encode() for i in range(n)]
    t = MerkleTree()
    for l in leaves:
        t.append(l)
    hashes = [leaf_hash(l).hex() for l in leaves]
    assert bytes.fromhex(harmos_seal_rs.merkle_root(hashes)) == t.root


def test_empty_root_is_domain_tagged():
    assert MerkleTree().root == EMPTY_ROOT
    assert EMPTY_ROOT != hashlib.sha512(b"").digest()


def test_odd_promotion_is_not_duplication():
    t3 = MerkleTree()
    for l in (b"a", b"b", b"c"):
        t3.append(l)
    t4 = MerkleTree()
    for l in (b"a", b"b", b"c", b"c"):
        t4.append(l)
    assert t3.root != t4.root


def test_inclusion_proof_verifies():
    """Python's API is tree.prove(index).verify(root). There is no static
    MerkleTree.verify_inclusion — that is the Rust form."""
    for n in range(1, 9):
        t = MerkleTree()
        for i in range(n):
            t.append(f"leaf{i}".encode())
        root = t.root
        for i in range(n):
            proof = t.prove(i)
            assert proof.verify(root), f"n={n} i={i}"


def test_multi_proof_verifies():
    for n in range(1, 9):
        t = MerkleTree()
        for i in range(n):
            t.append(f"leaf{i}".encode())
        root = t.root
        for a in range(n):
            for b in range(a, n):
                assert t.multi_proof([a, b]).verify(root), f"n={n} idx=[{a},{b}]"


def test_prefix_root_is_stable():
    t = MerkleTree()
    t.append(b"a")
    r1 = t.prefix_root(1)
    t.append(b"b")
    t.append(b"c")
    assert t.prefix_root(1) == r1


def test_height_matches_levels():
    t = MerkleTree()
    assert t.height == 0
    t.append(b"a")
    assert t.height == 0
    t.append(b"b")
    assert t.height == 1


# ── 4. revocation ──

@pytest.fixture(scope="module")
def genesis():
    return PQCSigner(secrets.token_hex(32))


def _list(genesis, **over):
    a = dict(key_class=KC, plane="receipts", sequence=1, issued_at=1000,
             expires_at=2000, entries=[])
    a.update(over)
    entries = [RevocationEntry(**e) for e in a["entries"]]
    return RevocationList.issue(
        genesis, key_class=a["key_class"], plane=a["plane"],
        sequence=a["sequence"], issued_at=a["issued_at"],
        expires_at=a["expires_at"], entries=entries)


def test_revocation_roundtrip(genesis):
    lst = _list(genesis)
    parsed = RevocationList.from_dict(
        lst.to_dict(), trusted_genesis_public_key_hex=genesis.public_key_hex)
    assert parsed.body_digest_hex() == lst.body_digest_hex()


def test_revocation_tampered_sequence_refused(genesis):
    wire = _list(genesis).to_dict()
    wire["sequence"] = 2
    with pytest.raises(RevocationError):
        RevocationList.from_dict(
            wire, trusted_genesis_public_key_hex=genesis.public_key_hex)


def test_revocation_wrong_root_refused(genesis):
    wire = _list(genesis).to_dict()
    other = PQCSigner(secrets.token_hex(32))
    with pytest.raises(RevocationError, match="trust root"):
        RevocationList.from_dict(
            wire, trusted_genesis_public_key_hex=other.public_key_hex)


def test_revocation_silent_drop_refused(genesis):
    key = "ab" * 2592
    e = {"public_key_hex": key, "revoked_at": 900, "reason": "c", "reinstated": False}
    v1 = _list(genesis, sequence=1, entries=[e])
    v2 = _list(genesis, sequence=2, entries=[])
    with pytest.raises(RevocationError, match="one-way"):
        v2.assert_supersedes(v1, expected_key_class=KC, expected_plane="receipts")


def test_revocation_reinstatement_accepted(genesis):
    key = "ab" * 2592
    e1 = {"public_key_hex": key, "revoked_at": 900, "reason": "c", "reinstated": False}
    e2 = {"public_key_hex": key, "revoked_at": 900, "reason": "rotated", "reinstated": True}
    v1 = _list(genesis, sequence=1, entries=[e1])
    v2 = _list(genesis, sequence=2, entries=[e2])
    v2.assert_supersedes(v1, expected_key_class=KC, expected_plane="receipts")
    assert v2.is_revoked(key) is False


def test_revocation_expiry_is_strict(genesis):
    lst = _list(genesis)
    lst.assert_fresh(now=1999)
    with pytest.raises(RevocationError, match="expired"):
        lst.assert_fresh(now=2000)


# ── 5. check_receipt_key ──

def test_check_no_list_is_unchecked():
    d = check_receipt_key("ab" * 2592, revocation_list=None,
                          expected_key_class=KC, expected_plane="receipts")
    assert d.checked is False and d.clear is False


def test_check_revoked_key(genesis):
    key = "ab" * 2592
    e = {"public_key_hex": key, "revoked_at": 900, "reason": "c", "reinstated": False}
    d = check_receipt_key(key, revocation_list=_list(genesis, entries=[e]),
                          expected_key_class=KC, expected_plane="receipts", now=1500)
    assert d.checked is True and d.clear is False


def test_check_clear_key(genesis):
    d = check_receipt_key("ab" * 2592, revocation_list=_list(genesis),
                          expected_key_class=KC, expected_plane="receipts", now=1500)
    assert d.checked is True and d.clear is True


def test_check_expired_list_raises(genesis):
    with pytest.raises(RevocationError, match="expired"):
        check_receipt_key("ab" * 2592, revocation_list=_list(genesis),
                          expected_key_class=KC, expected_plane="receipts", now=9999)


def test_check_wrong_plane_raises(genesis):
    with pytest.raises(RevocationError, match="plane"):
        check_receipt_key("ab" * 2592, revocation_list=_list(genesis),
                          expected_key_class=KC, expected_plane="ask", now=1500)


# ── 6. the full path ──

def test_full_path_a_receipt_verifies_end_to_end(genesis):
    signer = PQCSigner(secrets.token_hex(32))
    payload = b"the receipt body"
    ctx = b"HARMOS-SIG-V2:receipt:test"
    signature = signer.sign(payload, context=ctx)

    assert PQCSigner.verify_message(payload, signature, signer.public_key_hex, context=ctx)

    tree = MerkleTree()
    tree.append(payload)
    tree.append(b"other receipt")
    assert tree.prove(0).verify(tree.root)

    d = check_receipt_key(signer.public_key_hex, revocation_list=_list(genesis),
                          expected_key_class=KC, expected_plane="receipts", now=1500)
    assert d.checked is True and d.clear is True


def test_full_path_a_revoked_key_fails_the_same_receipt(genesis):
    signer = PQCSigner(secrets.token_hex(32))
    payload = b"the receipt body"
    ctx = b"HARMOS-SIG-V2:receipt:test"
    signature = signer.sign(payload, context=ctx)

    assert PQCSigner.verify_message(payload, signature, signer.public_key_hex, context=ctx)

    e = {"public_key_hex": signer.public_key_hex, "revoked_at": 900,
         "reason": "compromised", "reinstated": False}
    d = check_receipt_key(signer.public_key_hex,
                          revocation_list=_list(genesis, entries=[e]),
                          expected_key_class=KC, expected_plane="receipts", now=1500)
    assert d.checked is True and d.clear is False


# ── 7. tamper at every layer ──

def test_tamper_the_payload_breaks_the_signature():
    signer = PQCSigner(secrets.token_hex(32))
    ctx = b"HARMOS-SIG-V2:receipt:test"
    sig = signer.sign(b"the receipt body", context=ctx)
    assert not PQCSigner.verify_message(b"the receipt BODY", sig, signer.public_key_hex, context=ctx)


def test_tamper_the_context_breaks_the_signature():
    signer = PQCSigner(secrets.token_hex(32))
    sig = signer.sign(b"the receipt body", context=b"HARMOS-SIG-V2:receipt:test")
    assert not PQCSigner.verify_message(
        b"the receipt body", sig, signer.public_key_hex,
        context=b"HARMOS-SIG-V2:receipt:OTHER")


def test_tamper_the_leaf_breaks_the_merkle_proof():
    """A proof for leaf 0 verifies the real root; a different leaf's proof
    does not verify that root."""
    tree = MerkleTree()
    tree.append(b"a")
    tree.append(b"b")
    root = tree.root
    assert tree.prove(0).verify(root)
    # a proof for a different tree does not verify this root
    other = MerkleTree()
    other.append(b"WRONG")
    other.append(b"b")
    assert not other.prove(0).verify(root)


def test_tamper_the_revocation_signature_breaks_the_list(genesis):
    wire = _list(genesis).to_dict()
    sig = wire["signature"]
    wire["signature"] = ("0" if sig[0] != "0" else "1") + sig[1:]
    with pytest.raises(RevocationError):
        RevocationList.from_dict(
            wire, trusted_genesis_public_key_hex=genesis.public_key_hex)


def test_tamper_the_revocation_entry_breaks_the_list(genesis):
    key = "ab" * 2592
    e = {"public_key_hex": key, "revoked_at": 900, "reason": "c", "reinstated": False}
    wire = _list(genesis, entries=[e]).to_dict()
    wire["entries"][0]["reinstated"] = True
    with pytest.raises(RevocationError):
        RevocationList.from_dict(
            wire, trusted_genesis_public_key_hex=genesis.public_key_hex)


# ── 8. cross-implementation ──

@rust
def test_cross_impl_leaf_and_node_and_root():
    data = b"the integration test leaf"
    l = leaf_hash(data)
    assert bytes.fromhex(harmos_seal_rs.merkle_leaf(data)) == l

    r = leaf_hash(b"the other leaf")
    assert bytes.fromhex(harmos_seal_rs.merkle_node(l.hex(), r.hex())) == node_hash(l, r)

    t = MerkleTree()
    t.append(data)
    t.append(b"the other leaf")
    hashes = [leaf_hash(data).hex(), leaf_hash(b"the other leaf").hex()]
    assert bytes.fromhex(harmos_seal_rs.merkle_root(hashes)) == t.root


@rust
def test_cross_impl_empty_root():
    assert bytes.fromhex(harmos_seal_rs.merkle_root([])) == EMPTY_ROOT
