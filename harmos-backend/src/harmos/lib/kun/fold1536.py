"""The KUN-20000 fold over F(FP^1536).

The fold CARRIES THE FULL ELEMENT (the D26 ratchet lesson): no coefficient-0 projection.
    acc = sum_{j<f} alpha^j * vals[i+j]
"""
from __future__ import annotations

from harmos.lib.kun import ext_field1536 as E


def fold(vals, alpha, f: int) -> list:
    if len(vals) % f:
        raise ValueError("fold requires level length divisible by fold factor")
    out = []
    for i in range(0, len(vals), f):
        acc = E.ZERO
        apow = E.ONE
        for j in range(f):
            acc = E.add(acc, E.mul(apow, vals[i + j]))
            apow = E.mul(apow, alpha)
        out.append(acc)          # FULL element, never acc[0]
    return out
