# -*- coding: utf-8 -*-
"""Rust bridge — differential test. Rust and Python must produce
byte-identical output for every input."""
from __future__ import annotations
import hashlib
import os
import pytest
from harmos.lib.seal.rust_bridge import (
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
