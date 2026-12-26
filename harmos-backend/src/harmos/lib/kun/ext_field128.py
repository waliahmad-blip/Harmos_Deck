"""Degree-128 extension field over the Harmos field FP = 3*2^30 + 1.

Profile KUN-2000 (floor 2000 quantum bits). Modulus certified irreducible by SymPy
(2026-12-27, 38 tries):
    f(x) = x^128 + 1630978588*x + 241093507
Reduction: x^128 = -(1630978588*x + 241093507).
Elements are 128-tuples of ints in [0, FP).
"""
from __future__ import annotations

FP = 3221225473
DEG = 128
MOD = (241093507, 1630978588) + (0,) * (DEG - 2) + (1,)
assert all(m == 0 for m in MOD[2:DEG]), "fast reduction assumes a trinomial modulus"
ZERO = (0,) * DEG
ONE = (1,) + (0,) * (DEG - 1)


def add(a, b):
    return tuple((a[i] + b[i]) % FP for i in range(DEG))


def neg(a):
    return tuple((-a[i]) % FP for i in range(DEG))


def mul(a, b):
    r = [0] * (2 * DEG - 1)
    for i in range(DEG):
        ai = a[i]
        if ai:
            for j in range(DEG):
                r[i + j] += ai * b[j]
    c0, c1 = MOD[0], MOD[1]
    for k in range(2 * DEG - 2, DEG - 1, -1):
        c = r[k] % FP
        if c:
            r[k - DEG] -= c0 * c
            r[k - DEG + 1] -= c1 * c
    return tuple(x % FP for x in r[:DEG])
