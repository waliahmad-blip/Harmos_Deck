"""Challenge draws in F(FP^1536) for profile KUN-20000.

Exact-uniform: each coefficient comes from a 512-bit chunk of HARMOS-W60160 output,
rejected unless it lies below floor(2^512/FP)*FP, then reduced mod FP.
1536 coefficients per element -> counter mode over the sponge.
"""
from __future__ import annotations

from harmos.lib.kun import ext_field1536 as E
from harmos.lib.kun import wide_digest60160 as W

FP = E.FP
DEG = E.DEG
LIMIT_512_FP = ((1 << 512) // FP) * FP
TAG_RHO = b"kun20000/rho"
TAG_ALPHA = b"kun20000/alpha"


def _chunks(seed_parts) -> object:
    """Yield 512-bit chunks from the sponge in counter mode."""
    ctr = 0
    while True:
        h = W.hash60160_prefix(b"".join(seed_parts) + ctr.to_bytes(4, "big"), b"kun20000/draw", 64)
        for i in range(0, len(h), 64):
            yield int.from_bytes(h[i:i + 64], "big")
        ctr += 1


def _draw(tag: bytes, *parts: bytes) -> tuple:
    out = []
    for chunk in _chunks((tag,) + parts):
        if chunk >= LIMIT_512_FP:
            continue
        out.append(chunk % FP)
        if len(out) == DEG:
            return tuple(out)
    raise RuntimeError("unreachable")


def rho_base(root0: bytes) -> tuple:
    return _draw(TAG_RHO, root0)


def rho_q(root0: bytes, idx0: int) -> tuple:
    return _draw(TAG_RHO, root0, int(idx0).to_bytes(4, "big"))


def alpha(chain_root: bytes, k: int) -> tuple:
    return _draw(TAG_ALPHA, chain_root, int(k).to_bytes(4, "big"))
