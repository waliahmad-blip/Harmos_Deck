"""Degree-34 extension field over the Harmos field FP = 3*2^30 + 1.

Founder ruling (S43): the KUN security layer targets 512-bit QUANTUM soundness
and does not rest on KoalaBear, Poseidon2 or a cited FRI theorem. This module is
plain polynomial arithmetic over the Harmos field FP with the certified
irreducible polynomial

    f(x) = x^34 + x + 106

Frobenius certificate (dev/kun/k6_q512_field_candidate.json):
    x^(p^34) == x mod f
    gcd(x^(p^17) - x, f) = 1   (q = 2)
    gcd(x^(p^2)  - x, f) = 1   (q = 17)

Elements are 34-tuples of ints in [0, FP). Reduction: x^34 = -(x + 106).
API mirrors ext_field11 (ZERO, ONE, add, sub, neg, mul, inv, DEG, MOD).
"""
from __future__ import annotations

import math

FP = 3221225473
DEG = 34
MOD = (106, 1) + (0,) * (DEG - 2) + (1,)
assert all(m == 0 for m in MOD[2:DEG]), "fast reduction assumes a trinomial modulus"
ZERO = (0,) * DEG
ONE = (1,) + (0,) * (DEG - 1)


def _trim(a):
    while a and a[-1] % FP == 0:
        a.pop()
    return a


def _pmul(a, b):
    if not a or not b:
        return []
    r = [0] * (len(a) + len(b) - 1)
    for i in range(len(a)):
        ai = a[i]
        if ai:
            for j in range(len(b)):
                r[i + j] += ai * b[j]
    return _trim([x % FP for x in r])


def _psub(a, b):
    n = max(len(a), len(b))
    return _trim([((a[i] if i < len(a) else 0) - (b[i] if i < len(b) else 0)) % FP
                  for i in range(n)])


def _pdivmod(a, b):
    a = list(a)
    db = len(b) - 1
    invb = pow(b[-1], -1, FP)
    q = [0] * max(0, len(a) - len(b) + 1)
    while a and len(a) - 1 >= db:
        c = a[-1] * invb % FP
        sh = len(a) - 1 - db
        q[sh] = c
        for i in range(db + 1):
            a[sh + i] = (a[sh + i] - c * b[i]) % FP
        while a and a[-1] == 0:
            a.pop()
    return _trim(q), a


def _pgcdext(a, b):
    old_r, r = list(a), list(b)
    old_s, s = [1], []
    while r:
        q, rem = _pdivmod(old_r, r)
        old_r, r = r, rem
        old_s, s = s, _psub(old_s, _pmul(q, s))
    if old_r:
        inv_lead = pow(old_r[-1], -1, FP)
        old_r = [(x * inv_lead) % FP for x in old_r]
        old_s = [(x * inv_lead) % FP for x in old_s]
    return old_r, old_s


def add(a, b) -> tuple:
    return tuple((a[i] + b[i]) % FP for i in range(DEG))


def sub(a, b) -> tuple:
    return tuple((a[i] - b[i]) % FP for i in range(DEG))


def neg(a) -> tuple:
    return tuple((-a[i]) % FP for i in range(DEG))


def scalar(c, a) -> tuple:
    c %= FP
    return tuple((c * a[i]) % FP for i in range(DEG))


def mul(a, b) -> tuple:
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
            r[k - DEG + 1] -= c1 * c
            r[k - DEG] -= c0 * c
    return tuple(x % FP for x in r[:DEG])


def inv(a) -> tuple:
    if all(x % FP == 0 for x in a):
        raise ZeroDivisionError("0 has no inverse in F_{FP^34}")
    g, s = _pgcdext(_trim(list(a)), list(MOD))
    if len(g) - 1 != 0:
        raise ZeroDivisionError("element is not invertible")
    s = s + [0] * (DEG - len(s))
    return tuple(x % FP for x in s[:DEG])


def is_zero(a) -> bool:
    return all(x % FP == 0 for x in a)


def log2_order() -> float:
    return DEG * math.log2(FP)
