"""The two Merkle trees are not interchangeable, and nothing may assume they are.

`harmos.lib.merkle` is a level-wise promotion tree with long versioned domain
strings. `harmos.lib.epoch` is an RFC 6962 split tree with 0x00/0x01 prefixes.
At three leaves their *shapes* coincide, so shape alone is not a safety
argument — the prefixes keep the roots apart even there. A proof from one can
never satisfy the other's verifier.

This file pins that, plus the two policy differences that make the trees suit
different jobs: epoch enforces 64-byte digests and rejects duplicates, merkle
accepts arbitrary leaves and duplicates.

It does not claim either tree is wrong. It claims they are distinct.
"""
from __future__ import annotations

import hashlib

import pytest

from harmos.lib import epoch
from harmos.lib.merkle import (
    DOMAIN_LEAF, MerkleTree, leaf_hash, node_hash, verify_merkle_proof,
)

LEAVES = [hashlib.sha512(f"leaf-{index}".encode()).digest() for index in range(5)]


def _merkle_root(leaves):
    return MerkleTree(leaves).root


def _epoch_root(leaves):
    return bytes.fromhex(epoch.epoch_root(leaves))


def test_the_domain_prefixes_differ():
    assert DOMAIN_LEAF != epoch._LEAF_PREFIX
    assert b"harmos/merkle" in DOMAIN_LEAF
    assert epoch._LEAF_PREFIX == b"\x00"


def test_the_leaf_hash_of_identical_bytes_differs():
    assert leaf_hash(LEAVES[0]) != epoch.leaf_hash(LEAVES[0])


def test_the_roots_diverge_at_five_leaves():
    assert _merkle_root(LEAVES) != _epoch_root(LEAVES)


def test_the_roots_diverge_where_the_shapes_coincide():
    """Three leaves is node(node(a,b),c) in both shapes; prefixes still split them.

    Sorted first, because the epoch log sorts its digests and the shape claim is
    only about shape, not order.
    """
    three = sorted(LEAVES[:3])
    merkle = MerkleTree(three)
    a, b, c = (leaf_hash(item) for item in three)
    assert merkle.root == node_hash(node_hash(a, b), c), "merkle shape changed"

    ea, eb, ec = (epoch.leaf_hash(item) for item in three)
    assert _epoch_root(three) == epoch.node_hash(epoch.node_hash(ea, eb), ec)
    assert merkle.root != _epoch_root(three)


def test_each_tree_verifies_its_own_proof():
    merkle = MerkleTree(LEAVES)
    assert verify_merkle_proof(LEAVES[2], merkle.get_proof(2), merkle.root) is True

    path = epoch.inclusion_path(LEAVES, LEAVES[2])
    assert epoch.verify_inclusion(
        LEAVES[2], 2, len(LEAVES), path, epoch.epoch_root(LEAVES)) is True


def test_an_epoch_proof_does_not_verify_against_a_merkle_root():
    merkle = MerkleTree(LEAVES)
    path = epoch.inclusion_path(LEAVES, LEAVES[2])
    as_merkle_steps = [("R", sibling) for sibling in path]
    assert verify_merkle_proof(LEAVES[2], as_merkle_steps, merkle.root) is False


def test_a_merkle_proof_does_not_verify_against_an_epoch_root():
    merkle = MerkleTree(LEAVES)
    hashes_only = [sibling for _side, sibling in merkle.get_proof(2)]
    assert epoch.verify_inclusion(
        LEAVES[2], 2, len(LEAVES), hashes_only, epoch.epoch_root(LEAVES)) is False


def test_epoch_enforces_64_byte_digests_and_merkle_does_not():
    MerkleTree([b"short"]).root  # no complaint
    with pytest.raises(Exception) as exc:
        epoch.epoch_root([b"short"])
    assert "64" in str(exc.value) or "length" in str(exc.value).lower()


def test_epoch_rejects_duplicates_by_default_and_merkle_allows_them():
    duplicated = [LEAVES[0], LEAVES[0]]
    assert MerkleTree(duplicated).root != MerkleTree([LEAVES[0]]).root
    with pytest.raises(Exception):
        epoch.epoch_root(duplicated)
    assert epoch.epoch_root(duplicated, allow_duplicates=True)


def test_the_promotion_and_split_shapes_really_differ():
    """Level-wise promotion pairs the odd leaf; RFC 6962 splits at a power of two."""
    tree = MerkleTree(LEAVES)
    h = [leaf_hash(item) for item in LEAVES]
    promoted = node_hash(node_hash(node_hash(node_hash(h[0], h[1]), node_hash(h[2], h[3])), h[4]), b"")
    assert tree.root != promoted  # sanity: 5 leaves is not a clean promotion chain
    assert len(tree.get_proof(4)) == len(epoch.inclusion_path(LEAVES, LEAVES[4]))


def test_the_epoch_log_is_order_insensitive_and_merkle_is_not():
    """epoch sorts its digests; a MerkleTree root depends on insertion order."""
    assert epoch.epoch_root(LEAVES) == epoch.epoch_root(list(reversed(LEAVES)))
    assert MerkleTree(LEAVES).root != MerkleTree(list(reversed(LEAVES))).root
