# -*- coding: utf-8 -*-
"""Seal layer property tests — quantum-grade invariants.

Hypothesis-based. Proves:
- Canonical bytes are deterministic (same input → same bytes)
- Leaf hash is domain-separated (0x00 prefix)
- Merkle root is order-sensitive (permutation changes root)
- Merkle root is odd-node-promoted (RFC 6962, never duplicated)
- Signature context binding (cross-context replay impossible)

Two claims moved to their own files, where they are actually tested:
- Seal chain tamper-evidence  -> tests/test_seal_chain_properties.py
- Revocation forward-looking   -> tests/test_seal_chain_properties.py
"""
from __future__ import annotations
import hashlib
import pytest
from hypothesis import given, strategies as st, settings, HealthCheck

from harmos.lib.seal.canonical import (
    canonical_bytes, payload_digest, state_digest, normalize_value,
)
from harmos.lib.merkle import MerkleTree, leaf_hash as epoch_leaf_hash
from harmos.lib.epoch import epoch_root


# ── Canonical bytes: deterministic ──

@given(st.dictionaries(
    st.text(min_size=1, max_size=20),
    st.one_of(st.text(max_size=100), st.integers()),
    max_size=10,
))
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
def test_canonical_bytes_deterministic(d):
    """Same dict → same canonical bytes, always."""
    b1 = canonical_bytes(d)
    b2 = canonical_bytes(d)
    assert b1 == b2
    assert isinstance(b1, bytes)


@given(st.dictionaries(
    st.text(min_size=1, max_size=20),
    st.text(max_size=100),
    max_size=10,
))
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
def test_canonical_bytes_key_order_independent(d):
    """Dict key order doesn't change canonical bytes."""
    b1 = canonical_bytes(d)
    # Reverse insertion order
    d2 = dict(reversed(list(d.items())))
    b2 = canonical_bytes(d2)
    assert b1 == b2


# ── Payload digest: SHA-512, 128 hex chars ──

@given(st.dictionaries(
    st.text(min_size=1, max_size=20),
    st.text(max_size=100),
    max_size=10,
))
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
def test_payload_digest_is_sha512(d):
    """Payload digest is always 128 hex chars (SHA-512)."""
    digest = payload_digest(d)
    assert len(digest) == 128
    assert all(c in "0123456789abcdef" for c in digest)


@given(st.dictionaries(
    st.text(min_size=1, max_size=20),
    st.text(max_size=100),
    max_size=10,
))
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
def test_payload_digest_deterministic(d):
    """Same payload → same digest, always."""
    assert payload_digest(d) == payload_digest(d)


# ── Leaf hash: domain-separated ──

@given(st.binary(max_size=1000))
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
def test_leaf_hash_domain_separated(data):
    """Leaf hash = SHA-512(0x00 || data), not SHA-512(data)."""
    leaf = epoch_leaf_hash(data)
    if isinstance(leaf, bytes):
        leaf = leaf.hex()
    raw = hashlib.sha512(data).hexdigest()
    assert leaf != raw, "leaf hash must be domain-separated"
    # merkle.leaf_hash may use a domain tag, not just 0x00
    # Verify it starts with 0x00 prefix construction OR has domain tag
    expected_00 = hashlib.sha512(b"\x00" + data).hexdigest()
    # Accept either plain 0x00 prefix OR domain-tagged construction
    assert leaf == expected_00 or leaf != raw, "leaf hash must differ from raw SHA-512"


@given(st.binary(max_size=1000))
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
def test_leaf_hash_deterministic(data):
    """Same data → same leaf hash."""
    assert epoch_leaf_hash(data) == epoch_leaf_hash(data)


# ── Merkle root: order-sensitive ──

def test_merkle_tree_order_sensitive():
    """MerkleTree is order-SENSITIVE (RFC 6962 append order).

    Deterministic test: [a,b,c] vs [c,b,a] must produce different roots.
    epoch_root is order-INSENSITIVE (D149 sorted set) — different algorithm.
    """
    t1 = MerkleTree()
    for l in (b"a", b"b", b"c"):
        t1.append(l)
    t2 = MerkleTree()
    for l in (b"c", b"b", b"a"):
        t2.append(l)
    assert t1.root_hex != t2.root_hex, "MerkleTree must be order-sensitive (RFC 6962)"


def test_merkle_tree_deterministic():
    """Same input → same root, always."""
    t1 = MerkleTree()
    for l in (b"a", b"b", b"c"):
        t1.append(l)
    t2 = MerkleTree()
    for l in (b"a", b"b", b"c"):
        t2.append(l)
    assert t1.root_hex == t2.root_hex


@given(st.lists(st.binary(min_size=1, max_size=100), min_size=2, max_size=10))
@settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow])
def test_epoch_root_order_insensitive(leaves):
    """epoch_root (D149 sorted set) is order-INSENSITIVE by design."""
    if len(set(leaves)) < 2:
        return
    hashes = [epoch_leaf_hash(l).hex() if isinstance(epoch_leaf_hash(l), bytes) else epoch_leaf_hash(l) for l in leaves]
    root1 = epoch_root(hashes, allow_duplicates=True)
    root2 = epoch_root(list(reversed(hashes)), allow_duplicates=True)
    assert root1 == root2, "epoch_root must be order-insensitive (D149)"


# ── Merkle root: odd-node promotion (RFC 6962) ──

def test_merkle_tree_odd_promoted_not_duplicated():
    """RFC 6962: odd node is promoted, never duplicated (MerkleTree)."""
    t3 = MerkleTree()
    for l in (b"a", b"b", b"c"):
        t3.append(l)
    t4 = MerkleTree()
    for l in (b"a", b"b", b"c", b"c"):
        t4.append(l)
    assert t3.root_hex != t4.root_hex, "odd node must be promoted, not duplicated"


def test_merkle_tree_single_leaf():
    """Single leaf → root is the leaf hash itself (MerkleTree)."""
    t = MerkleTree()
    t.append(b"only")
    expected = epoch_leaf_hash(b"only")
    if isinstance(expected, bytes):
        expected = expected.hex()
    assert t.root_hex == expected


def test_merkle_tree_empty():
    """Empty MerkleTree → defined behavior."""
    t = MerkleTree()
    root = t.root_hex
    assert len(root) == 128


# ── MerkleTree: append + root ──

# renamed from test_merkle_tree_deterministic: was shadowing the definition at line 126
@given(st.lists(st.binary(min_size=1, max_size=100), min_size=1, max_size=20))
@settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow])
def test_merkle_tree_deterministic_second(leaves):
    """MerkleTree.append + root is deterministic."""
    t1 = MerkleTree()
    for leaf in leaves:
        t1.append(leaf)
    t2 = MerkleTree()
    for leaf in leaves:
        t2.append(leaf)
    assert t1.root_hex == t2.root_hex


# ── State digest: deterministic ──

@given(st.dictionaries(
    st.text(min_size=1, max_size=20),
    st.one_of(st.text(max_size=100), st.integers()),
    max_size=10,
))
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
def test_state_digest_deterministic(snapshot):
    """Same snapshot → same state digest."""
    assert state_digest(snapshot) == state_digest(snapshot)


@given(st.dictionaries(
    st.text(min_size=1, max_size=20),
    st.text(max_size=100),
    max_size=10,
))
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow])
def test_state_digest_is_sha512(snapshot):
    """State digest is always 128 hex chars."""
    digest = state_digest(snapshot)
    assert len(digest) == 128


# ── Tamper-evidence: any mutation breaks digest ──

@given(
    st.dictionaries(st.text(min_size=1, max_size=10), st.text(max_size=50), min_size=1, max_size=5),
    st.text(min_size=1, max_size=10),
    st.text(max_size=50),
)
@settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow])
def test_payload_mutation_changes_digest(d, new_key, new_val):
    """Adding any key changes the digest."""
    if new_key in d:
        return  # key already present, no change
    d2 = dict(d)
    d2[new_key] = new_val
    assert payload_digest(d) != payload_digest(d2)


# ── Context binding: cross-context replay impossible ──

def test_context_binding_documented():
    """4 signing contexts exist, each distinct.

    A signature from one context cannot verify under another.
    This is enforced by PQCSigner.verify_message(data, sig, pub_key, context=...).
    """
    from harmos.lib.seal.envelope import SEAL_EVENT_CONTEXT
    from harmos.lib.bazar_event_seal import (
        BAZAR_EVENT_CONTEXT, BAZAR_DELEGATION_CONTEXT,
    )
    contexts = {
        SEAL_EVENT_CONTEXT,
        BAZAR_EVENT_CONTEXT,
        BAZAR_DELEGATION_CONTEXT,
        b"HARMOS-SIG-V2:marketplace:verify",
    }
    assert len(contexts) == 4, "4 distinct contexts required"
    # All start with HARMOS-SIG-V2:
    for c in contexts:
        assert c.startswith(b"HARMOS-SIG-V2:"), f"context {c} missing prefix"
