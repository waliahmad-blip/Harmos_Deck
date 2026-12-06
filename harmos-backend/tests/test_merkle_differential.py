# -*- coding: utf-8 -*-
"""Port 3a differential — the exposed Merkle functions vs Python.

The MerkleTree class is not yet a pyclass (port 3b). What IS exposed:
merkle_leaf, merkle_node, merkle_root. This differential holds those three
to the Python reference on every case.

The empty tree is the case that matters most: the Rust returned sha512(b"")
while Python returns sha512(b"harmos/merkle/empty/v2-sha512\\x00"). That
divergence was invisible until this test existed.
"""
from __future__ import annotations

import hashlib

import pytest

from harmos.lib.merkle import EMPTY_ROOT, MerkleTree, leaf_hash, node_hash

try:
    import harmos_seal_rs
    HAS_RUST = True
except ImportError:
    HAS_RUST = False

pytestmark = pytest.mark.skipif(not HAS_RUST, reason="harmos_seal_rs not built")

COUNTS = list(range(0, 17))


def _py_root(leaves):
    t = MerkleTree()
    for leaf in leaves:
        t.append(leaf)
    return t.root  # property, not a method — merkle.py:59 shows no parens


def _rs_root(leaves):
    hashes = [leaf_hash(leaf).hex() for leaf in leaves]
    return bytes.fromhex(harmos_seal_rs.merkle_root(hashes))


@pytest.mark.parametrize("n", COUNTS)
def test_root_matches(n):
    leaves = [f"leaf{i}".encode() for i in range(n)]
    assert _rs_root(leaves) == _py_root(leaves), f"n={n}"


def test_empty_root_is_domain_tagged():
    assert _rs_root([]) == EMPTY_ROOT
    assert _rs_root([]) != hashlib.sha512(b"").digest()
    assert _rs_root([]) == hashlib.sha512(
        b"harmos/merkle/empty/v2-sha512\x00").digest()


@pytest.mark.parametrize("data", [b"", b"a", b"leaf0", b"\x00\xff", b"x" * 1000],
                         ids=["empty", "a", "leaf0", "nul_ff", "long"])
def test_leaf_hash_matches(data):
    assert bytes.fromhex(harmos_seal_rs.merkle_leaf(data)) == leaf_hash(data)


@pytest.mark.parametrize("n", list(range(1, 9)))
def test_node_hash_matches(n):
    left = leaf_hash(f"l{n}".encode())
    right = leaf_hash(f"r{n}".encode())
    got = bytes.fromhex(harmos_seal_rs.merkle_node(left.hex(), right.hex()))
    assert got == node_hash(left, right)


def test_order_matters():
    a = _rs_root([b"x", b"y"])
    b = _rs_root([b"y", b"x"])
    assert a != b
    assert a == _py_root([b"x", b"y"])
    assert b == _py_root([b"y", b"x"])


def test_tampered_leaf_changes_root():
    assert _rs_root([b"a", b"b"]) != _rs_root([b"a", b"c"])


@pytest.mark.parametrize("n", [1, 2, 3, 5, 8, 13, 16])
def test_odd_promotion_matches(n):
    leaves = [f"p{i}".encode() for i in range(n)]
    assert _rs_root(leaves) == _py_root(leaves), f"n={n}"
