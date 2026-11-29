# -*- coding: utf-8 -*-
"""HARMOS seal microservice client — HTTP client for Rust PQCSigner.

The Rust microservice runs on 127.0.0.1:8092 with its own liboqs 0.13.0.
Python backend uses liboqs 0.16.0. No conflict — separate processes.

Feature flag: HARMOS_SEAL_MICROSERVICE_URL (default: http://127.0.0.1:8092)
If unset or unreachable, falls back to Python PQCSigner.
"""
from __future__ import annotations
import os
from typing import Optional

import httpx


def _url() -> str:
    return os.environ.get(
        "HARMOS_SEAL_MICROSERVICE_URL", "http://127.0.0.1:8092")


def _available() -> bool:
    try:
        r = httpx.get(f"{_url()}/health", timeout=1.0)
        return r.status_code == 200
    except Exception:
        return False


def sign(data: bytes, context: bytes = b"") -> Optional[dict]:
    """Sign via microservice. Returns dict or None if unavailable."""
    try:
        r = httpx.post(
            f"{_url()}/sign",
            json={
                "data_hex": data.hex(),
                "context_hex": context.hex(),
            },
            timeout=5.0,
        )
        if r.status_code == 200:
            return r.json()
        return None
    except Exception:
        return None


def verify(
    data: bytes, signature_hex: str, public_key_hex: str,
    context: bytes = b"",
) -> Optional[bool]:
    """Verify via microservice. Returns bool or None if unavailable."""
    try:
        r = httpx.post(
            f"{_url()}/verify",
            json={
                "data_hex": data.hex(),
                "signature_hex": signature_hex,
                "public_key_hex": public_key_hex,
                "context_hex": context.hex(),
            },
            timeout=5.0,
        )
        if r.status_code == 200:
            return r.json().get("verified", False)
        return None
    except Exception:
        return None


def health() -> Optional[dict]:
    """Health check. Returns dict or None if unavailable."""
    try:
        r = httpx.get(f"{_url()}/health", timeout=1.0)
        if r.status_code == 200:
            return r.json()
        return None
    except Exception:
        return None

def enabled() -> bool:
    """Feature flag: HARMOS_SEAL_USE_MICROSERVICE=1 enables microservice.

    Default: off (Python PQCSigner). Set to 1 to use Rust microservice.
    """
    return os.environ.get("HARMOS_SEAL_USE_MICROSERVICE", "0") == "1"
