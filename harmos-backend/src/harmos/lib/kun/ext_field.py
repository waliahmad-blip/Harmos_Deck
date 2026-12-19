# src/harmos/lib/kun/ext_field.py
"""KUN B2 — F_(p^4) extension field over KoalaBear for FS folding challenges.

Quartic f(x) = x^4 - x - 5. Irreducibility over F_p is verified at
import by Rabin's test: x^(p^4) == x mod f, f squarefree, and
gcd(x^(p^2) - x, f) constant. If the check fails, import fails loudly.

Element representation: tuple (c0, c1, c2, c3) meaning c0 + c1*x + c2*x^2 + c3*x^3.
Reduction rules from x^4 = x + 5:
  x^4 = x + 5
  x^5 = x^2 + 5*x
  x^6 = x^3 + 5*x^2
"""
from __future__ import annotations

import math

P = 2130706433  # KoalaBear: 2**31 - 2**24 + 1

ExtEl = tuple[int, int, int, int]

ONE: ExtEl = (1, 0, 0, 0)
ZERO: ExtEl = (0, 0, 0, 0)


def add(a: ExtEl, b: ExtEl) -> ExtEl:
    return ((a[0] + b[0]) % P, (a[1] + b[1]) % P,
            (a[2] + b[2]) % P, (a[3] + b[3]) % P)


def mul(a: ExtEl, b: ExtEl) -> ExtEl:
    c = [0] * 7
    for i in range(4):
        ai = a[i]
        if ai == 0:
            continue
        for j in range(4):
            bij = b[j]
            if bij == 0:
                continue
            c[i + j] = (c[i + j] + ai * bij) % P
    # reduce x^4 = x + 5, x^5 = x^2 + 5x, x^6 = x^3 + 5x^2
    return ((c[0] + 5 * c[4]) % P,
            (c[1] + c[4] + 5 * c[5]) % P,
            (c[2] + c[5] + 5 * c[6]) % P,
            (c[3] + c[6]) % P)


def pow_el(a: ExtEl, e: int) -> ExtEl:
    r = ONE
    while e > 0:
        if e & 1:
            r = mul(r, a)
        a = mul(a, a)
        e >>= 1
    return r


def _deg(p: list[int]) -> int:
    for d in range(len(p) - 1, -1, -1):
        if p[d] % P != 0:
            return d
    return -1


def _pgcd(a: list[int], b: list[int]) -> list[int]:
    ua, ub = list(a), list(b)
    while _deg(ub) >= 0:
        while _deg(ua) >= _deg(ub):
            inv = pow(ub[_deg(ub)], P - 2, P)
            factor = ua[_deg(ua)] * inv % P
            shift = _deg(ua) - _deg(ub)
            for k in range(_deg(ub) + 1):
                ua[shift + k] = (ua[shift + k] - factor * ub[k]) % P
        ua, ub = ub, ua
    return ua


_F_COEFFS = [(-5) % P, (-1) % P, 0, 0, 1]


def _verify_irreducible() -> None:
    # Rabin: f irreducible iff squarefree, x^(p^4) == x mod f,
    # and gcd(x^(p^2) - x, f) constant.
    fp = [(-1) % P, 0, 0, 4]
    if _deg(_pgcd(_F_COEFFS, fp)) != 0:
        raise RuntimeError("B2: x^4 - x - 5 is not squarefree over F_p")
    if pow_el((0, 1, 0, 0), P ** 4) != (0, 1, 0, 0):
        raise RuntimeError("B2: x^4 - x - 5 failed Rabin test (x^(p^4) != x mod f)")
    xp2 = pow_el((0, 1, 0, 0), P * P)
    diff = [xp2[0], (xp2[1] - 1) % P, xp2[2], xp2[3]]
    if _deg(_pgcd(diff, _F_COEFFS)) != 0:
        raise RuntimeError("B2: x^4 - x - 5 has a nontrivial factor over F_p")


_verify_irreducible()


def challenge_space_bits() -> float:
    return math.log2(P ** 4)
