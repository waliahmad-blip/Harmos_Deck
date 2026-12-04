# -*- coding: utf-8 -*-
"""Coverage debt 56: bazar_integrations pure helpers.

The service owns external integrations (WhatsApp, R2 presigning, polish).
These tests exercise the pure functions — no network, no DB.
"""
from __future__ import annotations

import pytest


def test_module_imports() -> None:
    from harmos.services import bazar_integrations
    assert bazar_integrations is not None


def test_sigv4_sign_is_hmac_sha256() -> None:
    from harmos.services.bazar_integrations import _sigv4_sign
    a = _sigv4_sign(b"key", "message")
    b = _sigv4_sign(b"key", "message")
    assert a == b, "sigv4_sign is not deterministic"
    assert isinstance(a, (bytes, bytearray)), f"expected bytes, got {type(a).__name__}"
    assert len(a) == 32, f"expected 32-byte HMAC-SHA256, got {len(a)}"


def test_sigv4_derive_is_deterministic() -> None:
    from harmos.services.bazar_integrations import _sigv4_derive
    a = _sigv4_derive("secret", "20260101", "us-east-1", "s3")
    b = _sigv4_derive("secret", "20260101", "us-east-1", "s3")
    assert a == b, "sigv4_derive is not deterministic"


def test_uri_encode_encodes_spaces() -> None:
    from harmos.services.bazar_integrations import _uri_encode
    out = _uri_encode("hello world", "")
    assert "%20" in out or "+" in out, f"space not encoded: {out!r}"


def test_extract_json_from_prose() -> None:
    from harmos.services.bazar_integrations import _extract_json
    out = _extract_json('Here is the result: {"title": "x", "price": 10} done.')
    assert out is not None, "extract_json returned None"
    assert isinstance(out, dict), f"expected dict, got {type(out).__name__}"
    assert out.get("title") == "x"


def test_validate_polish_payload_accepts_valid() -> None:
    from harmos.services.bazar_integrations import validate_polish_payload
    out = validate_polish_payload({"title": "A listing", "price": 10})
    assert out is not None


def test_validate_polish_payload_rejects_garbage() -> None:
    from harmos.services.bazar_integrations import validate_polish_payload
    with pytest.raises(Exception):
        validate_polish_payload("not a dict")


def test_integration_status_is_callable() -> None:
    from harmos.services.bazar_integrations import integration_status
    assert callable(integration_status)
