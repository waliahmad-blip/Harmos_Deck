# -*- coding: utf-8 -*-
"""Rust bridge — differential test. Rust and Python must produce
byte-identical output for every input."""
from __future__ import annotations
import hashlib
import os
import pytest
from harmos.lib.rust_bridge import (
    canonical_hash, canonical_hash_hex, backend_info,
)


def test_backend_info():
    info = backend_info()
    assert info["requested"] in ("auto", "rust", "python")
    assert info["active"] in ("rust", "python")


def test_rust_and_python_identical_bytes():
    """Same input → same output, regardless of backend."""
    inputs = [
        b"",
        b"test",
        b"a" * 1000,
        bytes(range(256)),
        b'{"event":"test","ts":1234567890}',
    ]
    for data in inputs:
        rust_out = canonical_hash(data)
        python_out = hashlib.sha512(data).hexdigest()
        assert rust_out == python_out, f"mismatch for {data[:20]!r}"


def test_rust_and_python_identical_hex():
    inputs = ["", "74657374", "00" * 100, "deadbeef" * 100]
    for hex_data in inputs:
        rust_out = canonical_hash_hex(hex_data)
        python_out = hashlib.sha512(bytes.fromhex(hex_data)).hexdigest()
        assert rust_out == python_out, f"mismatch for {hex_data[:20]!r}"


def test_force_python_backend():
    """HARMOS_SEAL_BACKEND=python forces Python path."""
    os.environ["HARMOS_SEAL_BACKEND"] = "python"
    try:
        out = canonical_hash(b"test")
        assert out == hashlib.sha512(b"test").hexdigest()
        info = backend_info()
        assert info["active"] == "python"
    finally:
        del os.environ["HARMOS_SEAL_BACKEND"]


def test_force_rust_backend():
    """HARMOS_SEAL_BACKEND=rust requires Rust."""
    os.environ["HARMOS_SEAL_BACKEND"] = "rust"
    try:
        info = backend_info()
        if not info["rust_available"]:
            pytest.skip("Rust crate not installed")
        out = canonical_hash(b"test")
        assert out == hashlib.sha512(b"test").hexdigest()
        assert info["active"] == "rust"
    finally:
        del os.environ["HARMOS_SEAL_BACKEND"]


def test_auto_backend_prefers_rust():
    """auto mode uses Rust when available."""
    os.environ["HARMOS_SEAL_BACKEND"] = "auto"
    try:
        info = backend_info()
        if info["rust_available"]:
            assert info["active"] == "rust"
        else:
            assert info["active"] == "python"
    finally:
        del os.environ["HARMOS_SEAL_BACKEND"]

def test_merkle_leaf_identical():
    """Domain-tagged leaf hash: Rust and Python byte-identical.

    The Python reference is harmos.lib.merkle.leaf_hash, NOT a hand-rolled
    sha512(0x00 || data). HARMOS uses NUL-terminated domain tags, not RFC
    6962's 0x00/0x01 prefixes. This test previously reimplemented the old
    prefix and compared the correct Rust against it.
    """
    from harmos.lib.rust_bridge import merkle_leaf
    from harmos.lib.merkle import leaf_hash
    for data in [b"", b"test", b"a" * 1000, bytes(range(256))]:
        rust_out = merkle_leaf(data)
        python_out = leaf_hash(data).hex()
        assert rust_out == python_out, f"leaf mismatch for {data[:20]!r}"


def test_merkle_node_identical():
    """Domain-tagged internal node: Rust and Python byte-identical.

    The Python reference is harmos.lib.merkle.node_hash, NOT a hand-rolled
    sha512(0x01 || left || right).
    """
    from harmos.lib.rust_bridge import merkle_node
    from harmos.lib.merkle import leaf_hash, node_hash
    left = leaf_hash(b"left")
    right = leaf_hash(b"right")
    rust_out = merkle_node(left.hex(), right.hex())
    python_out = node_hash(left, right).hex()
    assert rust_out == python_out


def test_merkle_root_identical():
    """Merkle root: Rust and Python byte-identical, odd nodes promoted.

    The Python reference is harmos.lib.merkle.MerkleTree, NOT a hand-rolled
    loop with sha512(0x01 || left || right).
    """
    from harmos.lib.rust_bridge import merkle_root
    from harmos.lib.merkle import MerkleTree, leaf_hash
    for n in [1, 2, 3, 4, 5, 7]:
        leaves = [f"leaf{i}".encode() for i in range(n)]
        t = MerkleTree()
        for l in leaves:
            t.append(l)
        hashes = [leaf_hash(l).hex() for l in leaves]
        rust_out = merkle_root(hashes)
        assert rust_out == t.root.hex(), f"root mismatch for {n} leaves"


def test_merkle_root_empty():
    """Empty tree → sha512(DOMAIN_EMPTY), not sha512(b"")."""
    from harmos.lib.rust_bridge import merkle_root
    from harmos.lib.merkle import EMPTY_ROOT
    rust_out = merkle_root([])
    assert rust_out == EMPTY_ROOT.hex()
