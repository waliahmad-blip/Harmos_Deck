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
TAG_RHO_EXT = b"kun/batch/rho/v2"
TAG_ALPHA = b"kun/batch/alpha"
TAG_STMT = b"kun/recur/stmt/v1\x00"

def _h(*parts: bytes) -> bytes:
    return hashlib.sha512(b"".join(parts)).digest()

def challenge(*parts: bytes) -> int:
    """SHA-512 128-bit draw mod P, with domain-separated byte concatenation."""
    return int.from_bytes(_h(*parts)[:16], "big") % P

def rho_base(root0: bytes) -> int:
    """R1: coeff-0 projection of the F_{p^4} rho draw (tag kun/batch/rho/v2)."""
    return rho_base_ext(root0)[0]

def rho_q(root0: bytes, idx0: int) -> int:
    """R1: coeff-0 projection of the F_{p^4} rho_q draw."""
    return rho_q_ext(root0, idx0)[0]

def rho_base_ext(root0: bytes) -> tuple[int, int, int, int]:
    """R1: global batching challenge as an F_{p^4} element (~124-bit space).

    One SHA-512 digest split into four 16-byte draws, each reduced mod P.
    Domain tag v2 separates from the legacy base-field rho draws. The wire
    carries coefficient 0 only (16B BE), exactly like the alpha projection.
    """
    d = hashlib.sha512(TAG_RHO_EXT + root0).digest()
    return (int.from_bytes(d[0:16], "big") % P,
            int.from_bytes(d[16:32], "big") % P,
            int.from_bytes(d[32:48], "big") % P,
            int.from_bytes(d[48:64], "big") % P)

def rho_q_ext(root0: bytes, idx0: int) -> tuple[int, int, int, int]:
    """R1: per-query batching challenge rho_q as an F_{p^4} element."""
    d = hashlib.sha512(TAG_RHO_EXT + root0 + int(idx0).to_bytes(4, "big")).digest()
    return (int.from_bytes(d[0:16], "big") % P,
            int.from_bytes(d[16:32], "big") % P,
            int.from_bytes(d[32:48], "big") % P,
            int.from_bytes(d[48:64], "big") % P)

def alpha(chain_root: bytes, k: int) -> int:
    return challenge(TAG_ALPHA, chain_root, int(k).to_bytes(4, "big"))

def alphas(chain_roots: list[bytes]) -> list[int]:
    return [alpha(chain_roots[k], k) for k in range(len(chain_roots))]


TAG_ALPHA_EXT = b"kun/batch/alpha/v2"


def alpha_ext(chain_root: bytes, k: int) -> tuple[int, int, int, int]:
    """B2: folding challenge as an F_{p^4} element (~124 bits of challenge space).

    One SHA-512 digest split into four 16-byte draws, each reduced mod P.
    Domain tag v2 separates from the legacy base-field alpha draws.
    """
    d = hashlib.sha512(TAG_ALPHA_EXT + chain_root + int(k).to_bytes(4, "big")).digest()
    return (int.from_bytes(d[0:16], "big") % P,
            int.from_bytes(d[16:32], "big") % P,
            int.from_bytes(d[32:48], "big") % P,
            int.from_bytes(d[48:64], "big") % P)

# ---- R2: F_{p^11} draws (tag v3) ----
TAG_RHO_EXT11 = b"kun/batch/rho/v3"
TAG_ALPHA_EXT11 = b"kun/batch/alpha/v3"
_EXT11_DEG = 11

_LIMIT_512 = ((1 << 512) // P) * P


def _ext11_draw(tag: bytes, *parts: bytes) -> tuple[int, ...]:
    """R6: F_{p^11} draw — EXACTLY uniform (rejection sampling).

    Same input layout as R2 (tag||parts||byte(c)); the digest is now reduced
    over all 512 bits and redrawn only if it lies at or above
    floor(2^512/P)*P (probability P/2^512 = 2^-481).  R2 took the first 16
    bytes only, leaving a per-coefficient bias <= P/2^128 = 2^-97.01 and
    TV <= 2^-93.55 over the 11 coordinates — the 93-bit cap on the batched
    challenge space.
    """
    base = tag + b"".join(parts)
    coeffs = []
    for c in range(_EXT11_DEG):
        attempt = 0
        while True:
            suffix = bytes([c]) if attempt == 0 else bytes([c, attempt])
            d = hashlib.sha512(base + suffix).digest()
            x = int.from_bytes(d, "big")
            if x < _LIMIT_512:
                coeffs.append(x % P)
                break
            attempt += 1
    return tuple(coeffs)

def rho_base_ext11(root0: bytes) -> tuple[int, ...]:
    """R2: global batching challenge as F_{p^11} element (~340.88-bit space)."""
    return _ext11_draw(TAG_RHO_EXT11, root0)

def rho_q_ext11(root0: bytes, idx0: int) -> tuple[int, ...]:
    """R2: per-query batching challenge rho_q as F_{p^11} element."""
    return _ext11_draw(TAG_RHO_EXT11, root0, int(idx0).to_bytes(4, "big"))

def alpha_ext11(chain_root: bytes, k: int) -> tuple[int, ...]:
    """R2: folding challenge as F_{p^11} element (~340.88 bits)."""
    return _ext11_draw(TAG_ALPHA_EXT11, chain_root, int(k).to_bytes(4, "big"))

def challenge_space_bits_ext11() -> float:
    import math
    return math.log2(P ** 11)


# ---------------------------------------------------------------------------
# WIDTH-34 DRAW (S47) -- the 512-bit QUANTUM challenge width.

from harmos.lib.kun.ext_field34 import FP as _FP34, DEG as _DEG34

TAG_RHO_EXT34 = b"kun/batch/rho/v4"
TAG_ALPHA_EXT34 = b"kun/batch/alpha/v4"
LIMIT_512_FP = ((1 << 512) // _FP34) * _FP34


def _ext34_draw(tag: bytes, *parts: bytes) -> tuple:
    """Exact-uniform F_{FP^34} challenge via HARMOS-W2304 plus rejection.

    Each coefficient comes from a 512-bit chunk of the 2048-bit sponge output
    and is rejected unless it lies below floor(2^512/FP)*FP, then reduced mod
    FP -- the same exact-uniform discipline as the width-11 sampler (R6), with
    the wide sponge as the chunk source.
    """
    from harmos.lib.kun.kun_digest import hash_digest
    coeffs = []
    blk = 0
    while len(coeffs) < _DEG34:
        out = hash_digest(b"".join(parts) + blk.to_bytes(4, "big"), tag)
        for j in range(3):
            v = int.from_bytes(out[64 * j:64 * j + 64], "big")
            if v < LIMIT_512_FP:
                coeffs.append(v % _FP34)
                if len(coeffs) == _DEG34:
                    break
        blk += 1
        if blk > 64:
            raise RuntimeError("draw failed to fill 34 coefficients")
    return tuple(coeffs)


def rho_base_ext34(root0: bytes) -> tuple:
    return _ext34_draw(TAG_RHO_EXT34, root0)


def rho_q_ext34(root0: bytes, idx0: int) -> tuple:
    return _ext34_draw(TAG_RHO_EXT34, root0, int(idx0).to_bytes(4, "big"))


def alpha_ext34(chain_root: bytes, k: int) -> tuple:
    return _ext34_draw(TAG_ALPHA_EXT34, chain_root, int(k).to_bytes(4, "big"))


def challenge_space_bits_ext34() -> float:
    import math
    return math.log2(_FP34 ** _DEG34)
