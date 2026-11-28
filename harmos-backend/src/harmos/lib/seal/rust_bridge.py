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
