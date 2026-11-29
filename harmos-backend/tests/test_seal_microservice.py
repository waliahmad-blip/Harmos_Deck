# -*- coding: utf-8 -*-
"""Seal microservice — integration tests.

Proves the Rust ML-DSA-87 microservice works end-to-end from Python.
Skipped if microservice not running (127.0.0.1:8092).
"""
from __future__ import annotations
import pytest
from harmos.lib import seal_microservice_client as ms


def _service_up() -> bool:
    return ms.health() is not None


pytestmark = pytest.mark.skipif(
    not _service_up(),
    reason="seal microservice not running on 127.0.0.1:8092")


def test_health():
    """Health endpoint reports ML-DSA-87 + fingerprint."""
    h = ms.health()
    assert h is not None
    assert h["status"] == "ok"
    assert h["algorithm"] == "ML-DSA-87"
    assert len(h["fingerprint"]) == 16
    assert h["public_key_len"] == 2592  # ML-DSA-87 public key size


def test_sign_returns_valid_signature():
    """Sign returns 9254-hex signature (ML-DSA-87 size)."""
    result = ms.sign(b"test data", b"HARMOS-SIG-V2:seal:event")
    assert result is not None
    assert len(result["signature_hex"]) == 9254
    assert len(result["public_key_hex"]) == 5184
    assert result["algorithm"] == "ML-DSA-87"


def test_verify_roundtrip():
    """Sign then verify returns True."""
    result = ms.sign(b"test data", b"HARMOS-SIG-V2:seal:event")
    assert result is not None
    ok = ms.verify(
        b"test data", result["signature_hex"], result["public_key_hex"],
        b"HARMOS-SIG-V2:seal:event")
    assert ok is True


def test_verify_wrong_data():
    """Verify with wrong data returns False."""
    result = ms.sign(b"test data", b"HARMOS-SIG-V2:seal:event")
    assert result is not None
    ok = ms.verify(
        b"wrong data", result["signature_hex"], result["public_key_hex"],
        b"HARMOS-SIG-V2:seal:event")
    assert ok is False


def test_verify_wrong_context():
    """Verify with wrong context returns False (context binding)."""
    result = ms.sign(b"test data", b"HARMOS-SIG-V2:seal:event")
    assert result is not None
    ok = ms.verify(
        b"test data", result["signature_hex"], result["public_key_hex"],
        b"HARMOS-SIG-V2:marketplace:verify")
    assert ok is False


def test_verify_wrong_public_key():
    """Verify with wrong public key returns False."""
    result = ms.sign(b"test data", b"HARMOS-SIG-V2:seal:event")
    assert result is not None
    # Use a different public key (all zeros)
    wrong_pk = "00" * 2592
    ok = ms.verify(
        b"test data", result["signature_hex"], wrong_pk,
        b"HARMOS-SIG-V2:seal:event")
    assert ok is False


def test_sign_no_context():
    """Sign with no context works (empty context)."""
    result = ms.sign(b"test data")
    assert result is not None
    assert len(result["signature_hex"]) == 9254
    ok = ms.verify(
        b"test data", result["signature_hex"], result["public_key_hex"])
    assert ok is True


def test_sign_deterministic_public_key():
    """Same microservice instance → same public key across calls."""
    r1 = ms.sign(b"a", b"HARMOS-SIG-V2:seal:event")
    r2 = ms.sign(b"b", b"HARMOS-SIG-V2:seal:event")
    assert r1 is not None and r2 is not None
    assert r1["public_key_hex"] == r2["public_key_hex"]
    assert r1["fingerprint"] == r2["fingerprint"]


def test_all_four_contexts():
    """All 4 signing contexts work independently."""
    contexts = [
        b"HARMOS-SIG-V2:seal:event",
        b"HARMOS-SIG-V2:bazar:deal-event",
        b"HARMOS-SIG-V2:bazar:signer-delegation",
        b"HARMOS-SIG-V2:marketplace:verify",
    ]
    for ctx in contexts:
        result = ms.sign(b"test", ctx)
        assert result is not None, f"sign failed for {ctx}"
        ok = ms.verify(b"test", result["signature_hex"],
                       result["public_key_hex"], ctx)
        assert ok is True, f"verify failed for {ctx}"


def test_cross_context_replay_rejected():
    """Signature from one context cannot verify under another."""
    result = ms.sign(b"test", b"HARMOS-SIG-V2:seal:event")
    assert result is not None
    # Try to verify under marketplace context
    ok = ms.verify(b"test", result["signature_hex"],
                   result["public_key_hex"],
                   b"HARMOS-SIG-V2:marketplace:verify")
    assert ok is False, "cross-context replay must be rejected"


def test_enabled_flag_default_off():
    """HARMOS_SEAL_USE_MICROSERVICE defaults to off."""
    import os
    # Clear if set
    old = os.environ.pop("HARMOS_SEAL_USE_MICROSERVICE", None)
    try:
        assert ms.enabled() is False
    finally:
        if old is not None:
            os.environ["HARMOS_SEAL_USE_MICROSERVICE"] = old


def test_enabled_flag_on():
    """HARMOS_SEAL_USE_MICROSERVICE=1 enables."""
    import os
    old = os.environ.get("HARMOS_SEAL_USE_MICROSERVICE")
    os.environ["HARMOS_SEAL_USE_MICROSERVICE"] = "1"
    try:
        assert ms.enabled() is True
    finally:
        if old is None:
            os.environ.pop("HARMOS_SEAL_USE_MICROSERVICE", None)
        else:
            os.environ["HARMOS_SEAL_USE_MICROSERVICE"] = old
