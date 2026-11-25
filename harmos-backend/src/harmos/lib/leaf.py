# -*- coding: utf-8 -*-
"""The one leaf formula. Every plane recomputes it identically.

SHA-512(prev | event_type | canonical_payload | ts). Any tampering with any
event breaks every leaf downstream — the property the court relies on.

Deliberately dependency-free so models and the seal envelope can both import
it without a cycle.
"""
from __future__ import annotations

import hashlib

__all__ = ["merkle_leaf", "sha512_hex"]


def sha512_hex(data: bytes) -> str:
    """Content-address helper shared by sealing call-sites."""
    return hashlib.sha512(data).hexdigest()


def merkle_leaf(prev_hash: str, event_type: str, payload_canonical: str, ts: float) -> str:
    """Deterministic chain leaf. The first event in a chain passes prev_hash=""."""
    material = f"{prev_hash}|{event_type}|{payload_canonical}|{ts:.6f}".encode("utf-8")
    return sha512_hex(material)
