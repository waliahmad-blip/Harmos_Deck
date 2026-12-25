# -*- coding: utf-8 -*-
"""Rust bridge — hybrid seal layer.

Uses harmos_seal_rs (Rust, pyo3) when available. Falls back to Python
hashlib.sha512 when not. Both produce byte-identical output.

Feature flag: HARMOS_SEAL_BACKEND=rust|python|auto (default: auto)
  - auto: try Rust, fall back to Python
  - rust: require Rust, raise if missing
  - python: force Python (for differential testing)

The Rust crate is built from harmos-seal-rs/ via maturin. See
docs/RUST_SEAL_MICROSERVICE.md for the full port plan.
"""
from __future__ import annotations

import hashlib
import os
from typing import Optional

# Try to import Rust crate
_RUST_AVAILABLE = False
_RUST_MODULE = None
try:
    import harmos_seal_rs as _RUST_MODULE
    _RUST_AVAILABLE = True
except ImportError:
    pass


def _backend() -> str:
    """Resolve backend from env. Default: auto."""
    return os.environ.get("HARMOS_SEAL_BACKEND", "auto").lower()


def canonical_hash(data: bytes) -> str:
    """SHA-512 hex digest of data.

    Rust path: harmos_seal_rs.canonical_hash (5x faster)
    Python path: hashlib.sha512 (fallback)
    """
    backend = _backend()
    if backend == "python":
        return hashlib.sha512(data).hexdigest()
    if backend == "rust":
        if not _RUST_AVAILABLE:
            raise RuntimeError(
                "HARMOS_SEAL_BACKEND=rust but harmos_seal_rs not installed")
        return _RUST_MODULE.canonical_hash(data)
    # auto
    if _RUST_AVAILABLE:
        return _RUST_MODULE.canonical_hash(data)
    return hashlib.sha512(data).hexdigest()


def canonical_hash_hex(hex_data: str) -> str:
    """SHA-512 hex digest of hex-decoded data."""
    backend = _backend()
    if backend == "python":
        return hashlib.sha512(bytes.fromhex(hex_data)).hexdigest()
    if backend == "rust":
        if not _RUST_AVAILABLE:
            raise RuntimeError(
                "HARMOS_SEAL_BACKEND=rust but harmos_seal_rs not installed")
        return _RUST_MODULE.canonical_hash_hex(hex_data)
    if _RUST_AVAILABLE:
        return _RUST_MODULE.canonical_hash_hex(hex_data)
    return hashlib.sha512(bytes.fromhex(hex_data)).hexdigest()


def backend_info() -> dict:
    """Report which backend is active. For diagnostics."""
    backend = _backend()
    return {
        "requested": backend,
        "rust_available": _RUST_AVAILABLE,
        "active": (
            "rust" if (backend == "rust" or (backend == "auto" and _RUST_AVAILABLE))
            else "python"
        ),
    }

def merkle_leaf(leaf_data: bytes) -> str:
    """Leaf hash, delegated to harmos.lib.merkle.

    One definition only: the Merkle rules live in harmos.lib.merkle
    (NUL-terminated domain tags, NOT RFC 6962's 0x00/0x01 prefixes).
    The previous fallback reimplemented the old prefixes and disagreed
    with the Rust path on any host where harmos_seal_rs was absent.
    """
    backend = _backend()
    if backend == "rust" and not _RUST_AVAILABLE:
        raise RuntimeError(
            "HARMOS_SEAL_BACKEND=rust but harmos_seal_rs not installed")
    if backend == "python" or (backend == "auto" and not _RUST_AVAILABLE):
        from harmos.lib.merkle import leaf_hash as _ref_leaf_hash
        return _ref_leaf_hash(leaf_data).hex()
    return _RUST_MODULE.merkle_leaf(leaf_data)


def merkle_node(left_hex: str, right_hex: str) -> str:
    """Internal node hash, delegated to harmos.lib.merkle."""
    backend = _backend()
    if backend == "rust" and not _RUST_AVAILABLE:
        raise RuntimeError(
            "HARMOS_SEAL_BACKEND=rust but harmos_seal_rs not installed")
    if backend == "python" or (backend == "auto" and not _RUST_AVAILABLE):
        from harmos.lib.merkle import node_hash as _ref_node_hash
        return _ref_node_hash(
            bytes.fromhex(left_hex), bytes.fromhex(right_hex)).hex()
    return _RUST_MODULE.merkle_node(left_hex, right_hex)


def merkle_root(leaf_hashes: list[str]) -> str:
    """Merkle root, delegated rules: odd nodes promoted, never duplicated."""
    backend = _backend()
    if backend == "rust" and not _RUST_AVAILABLE:
        raise RuntimeError(
            "HARMOS_SEAL_BACKEND=rust but harmos_seal_rs not installed")
    if backend == "python" or (backend == "auto" and not _RUST_AVAILABLE):
        from harmos.lib.merkle import node_hash as _ref_node_hash, EMPTY_ROOT
        if not leaf_hashes:
            return EMPTY_ROOT.hex()
        hashes = [bytes.fromhex(h) for h in leaf_hashes]
        if any(len(h) != 64 for h in hashes):
            raise ValueError("merkle_root needs 64-byte leaf hashes")
        level = hashes
        while len(level) > 1:
            nxt = []
            for i in range(0, len(level), 2):
                if i + 1 < len(level):
                    nxt.append(_ref_node_hash(level[i], level[i + 1]))
                else:
                    nxt.append(level[i])
            level = nxt
        return level[0].hex()
    return _RUST_MODULE.merkle_root(leaf_hashes)


def domain_leaf_hash(domain: bytes, data: bytes) -> str:
    """Domain-separated SHA-512: SHA-512(domain || data)."""
    backend = _backend()
    has_rust = _RUST_AVAILABLE and hasattr(_RUST_MODULE, "domain_leaf_hash")
    if backend == "python" or (backend == "auto" and not has_rust):
        return hashlib.sha512(domain + data).hexdigest()
    if backend == "rust" and not has_rust:
        raise RuntimeError(
            "HARMOS_SEAL_BACKEND=rust but harmos_seal_rs.domain_leaf_hash missing")
    return _RUST_MODULE.domain_leaf_hash(domain, data)


def domain_canonical_hash(domain: bytes, data: bytes) -> str:
    """Domain-separated SHA-512 for canonical JSON."""
    backend = _backend()
    has_rust = _RUST_AVAILABLE and hasattr(_RUST_MODULE, "domain_canonical_hash")
    if backend == "python" or (backend == "auto" and not has_rust):
        return hashlib.sha512(domain + data).hexdigest()
    if backend == "rust" and not has_rust:
        raise RuntimeError(
            "HARMOS_SEAL_BACKEND=rust but harmos_seal_rs.domain_canonical_hash missing")
    return _RUST_MODULE.domain_canonical_hash(domain, data)
