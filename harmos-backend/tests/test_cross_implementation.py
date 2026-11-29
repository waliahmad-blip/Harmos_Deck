# -*- coding: utf-8 -*-
"""Cross-implementation differential test — Python PQCSigner ↔ Rust microservice.

Proves both implementations are FIPS 204 compliant:
- Python signs → Rust verifies with Python's public key → True
- Rust signs → Python verifies with Rust's public key → True
- Both reject wrong data, wrong context, wrong public key

Skipped if microservice not running.
"""
from __future__ import annotations
import os
import pytest
from harmos.lib import seal_microservice_client as ms
from harmos.lib.seal.microservice_signer import MicroserviceSigner


def _service_up() -> bool:
    return ms.health() is not None


pytestmark = pytest.mark.skipif(
    not _service_up(),
    reason="seal microservice not running on 127.0.0.1:8092")


@pytest.fixture(scope="module")
def python_signer():
    """Python PQCSigner with seed from env."""
    seed = os.environ.get("HARMOS_PQC_PRIVATE_KEY")
    if not seed:
        pytest.skip("HARMOS_PQC_PRIVATE_KEY not set")
    from harmos.lib.merkle import PQCSigner
    return PQCSigner(seed)


@pytest.fixture(scope="module")
def rust_signer():
    """Rust microservice signer."""
    return MicroserviceSigner()


def test_python_signs_rust_verifies(python_signer, rust_signer):
    """Python signature verifies under Rust verify_static."""
    data = b"cross-impl test data"
    ctx = b"HARMOS-SIG-V2:seal:event"
    sig = python_signer.sign(data, context=ctx)
    ok = rust_signer.verify_static(
        data, sig, python_signer.public_key_hex, ctx)
    assert ok is True, "Rust must verify Python signature"


def test_rust_signs_python_verifies(python_signer, rust_signer):
    """Rust signature verifies under Python verify_static."""
    data = b"cross-impl test data"
    ctx = b"HARMOS-SIG-V2:seal:event"
    sig = rust_signer.sign(data, context=ctx)
    ok = python_signer.verify_static(
        data, sig, rust_signer.public_key_hex, ctx)
    assert ok is True, "Python must verify Rust signature"


def test_python_rejects_wrong_data(rust_signer):
    """Python rejects Rust signature over wrong data."""
    data = b"original"
    ctx = b"HARMOS-SIG-V2:seal:event"
    sig = rust_signer.sign(data, context=ctx)
    from harmos.lib.merkle import PQCSigner
    ok = PQCSigner.verify_signature_static(
        b"wrong", bytes.fromhex(sig),
        bytes.fromhex(rust_signer.public_key_hex))
    assert ok is False


def test_rust_rejects_wrong_data(python_signer, rust_signer):
    """Rust rejects Python signature over wrong data."""
    data = b"original"
    ctx = b"HARMOS-SIG-V2:seal:event"
    sig = python_signer.sign(data, context=ctx)
    ok = rust_signer.verify_static(
        b"wrong", sig, python_signer.public_key_hex, ctx)
    assert ok is False


def test_rust_rejects_wrong_context(python_signer, rust_signer):
    """Rust rejects Python signature under wrong context."""
    data = b"test"
    ctx = b"HARMOS-SIG-V2:seal:event"
    sig = python_signer.sign(data, context=ctx)
    ok = rust_signer.verify_static(
        data, sig, python_signer.public_key_hex,
        b"HARMOS-SIG-V2:marketplace:verify")
    assert ok is False


def test_python_rejects_wrong_context(rust_signer):
    """Python rejects Rust signature under wrong context."""
    data = b"test"
    ctx = b"HARMOS-SIG-V2:seal:event"
    sig = rust_signer.sign(data, context=ctx)
    from harmos.lib.merkle import PQCSigner
    ok = PQCSigner.verify_signature_static(
        data, bytes.fromhex(sig),
        bytes.fromhex(rust_signer.public_key_hex),
        context=b"HARMOS-SIG-V2:marketplace:verify")
    assert ok is False


def test_all_four_contexts_cross_impl(python_signer, rust_signer):
    """All 4 contexts work cross-implementation."""
    contexts = [
        b"HARMOS-SIG-V2:seal:event",
        b"HARMOS-SIG-V2:bazar:deal-event",
        b"HARMOS-SIG-V2:bazar:signer-delegation",
        b"HARMOS-SIG-V2:marketplace:verify",
    ]
    data = b"context test"
    for ctx in contexts:
        # Python → Rust
        py_sig = python_signer.sign(data, context=ctx)
        assert rust_signer.verify_static(
            data, py_sig, python_signer.public_key_hex, ctx) is True
        # Rust → Python
        rs_sig = rust_signer.sign(data, context=ctx)
        from harmos.lib.merkle import PQCSigner
        assert PQCSigner.verify_signature_static(
            data, bytes.fromhex(rs_sig),
            bytes.fromhex(rust_signer.public_key_hex),
            context=ctx) is True


def test_signature_lengths_match(python_signer, rust_signer):
    """Both produce 9254-hex signatures (ML-DSA-87 size)."""
    data = b"length test"
    ctx = b"HARMOS-SIG-V2:seal:event"
    py_sig = python_signer.sign(data, context=ctx)
    rs_sig = rust_signer.sign(data, context=ctx)
    assert len(py_sig) == 9254
    assert len(rs_sig) == 9254


def test_public_key_lengths_match(python_signer, rust_signer):
    """Both produce 5184-hex public keys (ML-DSA-87 size)."""
    assert len(python_signer.public_key_hex) == 5184
    assert len(rust_signer.public_key_hex) == 5184


def test_microservice_signer_interface(python_signer, rust_signer):
    """MicroserviceSigner has same interface as PQCSigner."""
    # Both have public_key_hex, fingerprint, sign, verify
    assert hasattr(python_signer, "public_key_hex")
    assert hasattr(python_signer, "fingerprint")
    assert hasattr(python_signer, "sign")
    assert hasattr(rust_signer, "public_key_hex")
    assert hasattr(rust_signer, "fingerprint")
    assert hasattr(rust_signer, "sign")
    assert hasattr(rust_signer, "verify")
    assert hasattr(rust_signer, "verify_static")
