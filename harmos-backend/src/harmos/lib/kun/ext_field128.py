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


def add(a, b) -> tuple:
    return tuple((a[i] + b[i]) % FP for i in range(DEG))


def neg(a) -> tuple:
    return tuple((-a[i]) % FP for i in range(DEG))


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
            r[k - DEG] -= c0 * c
            r[k - DEG + 1] -= c1 * c
    return tuple(x % FP for x in r[:DEG])


def scalar(c, a) -> tuple:
    c %= FP
    return tuple((c * a[i]) % FP for i in range(DEG))


def is_zero(a) -> bool:
    return all(x % FP == 0 for x in a)


def _trim(a):
    while a and a[-1] % FP == 0:
        a.pop()
    return a


def _pdivmod(a, b):
    a = list(a)
    db = len(b) - 1
    invb = pow(b[-1], -1, FP)
    q = [0] * max(0, len(a) - len(b) + 1)
    while a and len(a) - 1 >= db:
        c = a[-1] * invb % FP
        sh = len(a) - 1 - db
        q[sh] = c
        for i in range(len(b)):
            a[sh + i] = (a[sh + i] - c * b[i]) % FP
        _trim(a)
    return _trim(q), _trim(a)


def _pgcdext(a, b):
    old_r, r = list(a), list(b)
    old_s, s = [1], [0]
    while r:
        q, rem = _pdivmod(old_r, r)
        old_r, r = r, rem
        ns = _psub(old_s, _pmul(q, s))
        old_s, s = s, ns
    return old_r, old_s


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


def inv(a) -> tuple:
    if is_zero(a):
        raise ZeroDivisionError("0 has no inverse in F_{FP^128}")
    g, s = _pgcdext(_trim(list(a)), list(MOD))
    if len(g) - 1 != 0:
        raise ZeroDivisionError("element is not invertible")
    k = pow(g[0] % FP, -1, FP)          # normalise: s*a + t*MOD = g, so a^-1 = s / g
    s = [(x * k) % FP for x in s]
    s = s + [0] * (DEG - len(s))
    return tuple(x % FP for x in s[:DEG])
