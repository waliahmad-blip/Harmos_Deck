"""KUN M1 — canonical FS challenge derivation sites.

This module is the single Python derivation point for production KUN
Fiat-Shamir challenge tags. It is deliberately independent of batched.py
to avoid circular imports. Callers may keep legacy wrapper names, but those
wrappers must delegate here.
"""
from __future__ import annotations

import hashlib

P = 2130706433

TAG_RHO = b"kun/batch/rho"
TAG_ALPHA = b"kun/batch/alpha"
TAG_STMT = b"kun/recur/stmt/v1\x00"

def _h(*parts: bytes) -> bytes:
    return hashlib.sha512(b"".join(parts)).digest()

def challenge(*parts: bytes) -> int:
    """SHA-512 128-bit draw mod P, with domain-separated byte concatenation."""
    return int.from_bytes(_h(*parts)[:16], "big") % P

def rho_base(root0: bytes) -> int:
    return challenge(TAG_RHO, root0)

def rho_q(root0: bytes, idx0: int) -> int:
    return challenge(TAG_RHO, root0, int(idx0).to_bytes(4, "big"))

def alpha(chain_root: bytes, k: int) -> int:
    return challenge(TAG_ALPHA, chain_root, int(k).to_bytes(4, "big"))

def alphas(chain_roots: list[bytes]) -> list[int]:
    return [alpha(chain_roots[k], k) for k in range(len(chain_roots))]
