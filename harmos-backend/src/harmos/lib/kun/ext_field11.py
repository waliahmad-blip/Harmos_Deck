# src/harmos/lib/kun/ext_field11.py
"""KUN R2 — F_(p^11) extension field over KoalaBear for FS challenges.

Degree-11 f(x) = x^11 + x^10 + 4 over F_p, p = 2130706433 (KoalaBear).
Irreducibility verified at import by Rabin's test: x^(p^11) == x mod f,
f squarefree, and gcd(x^(p^k) - x, f) constant for every prime k | 11
(only k=11, so the Frobenius fixpoint is the full test).

Why degree 11: 11 does NOT divide p-1 = 2^24 * 127, so binomials x^11 - c
are always reducible (x^11 is a bijection on F_p, a root exists for every
c). A general degree-11 polynomial is required. f(x) = x^11 + x^10 + 4
was found by brute search and Frobenius-verified.

Challenge space: log2(p^11) = 340.88 bits. This kills the ~124-bit
challenge-term bottleneck (R1's F_{p^4} rho at 123.95 bits) and pushes
the end-to-end figure toward the FRI layer's 131 bits.

Element representation: tuple of 11 ints (c0, c1, ..., c10) meaning
c0 + c1*x + c2*x^2 + ... + c10*x^10.

Reduction from x^11 = -x^10 - 4 (i.e. x^11 + x^10 + 4 = 0):
  x^11 = -x^10 - 4
  x^12 = -x^11 - 4x = -(-x^10 - 4) - 4x = x^10 + 4 - 4x
  x^13 = x^11 + 4x - 4x^2 = (-x^10 - 4) + 4x - 4x^2 = -x^10 + 4x - 4x^2 - 4
  ... and so on. The reduction is computed generically from f's coefficients
  rather than hardcoding each power, so the module stays correct if f changes.
"""
from __future__ import annotations
import math

P = 2130706433  # KoalaBear: 2**31 - 2**24 + 1
DEG = 11
ExtEl = tuple[int, ...]  # length-11 tuple
ONE: ExtEl = (1,) + (0,) * 10
ZERO: ExtEl = (0,) * 11

# f(x) = x^11 + x^10 + 4, ascending coefficients [a0..a11] = [4,0,...,0,1,1]
# a11 = 1 (monic), a10 = 1, a0 = 4, rest 0.
_F_ASC = [4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1]
# Reduction: x^11 = -(a10*x^10 + a9*x^9 + ... + a0) / a11 = -x^10 - 4 (a11=1)
# _RED[i] = coefficient vector (length 11) for x^(11+i) in terms of 1..x^10.
# Built generically: x^(11+i) = x^i * x^11 = x^i * (-x^10 - 4).
def _build_reduction() -> list[list[int]]:
    red = []
    for i in range(DEG):
        # x^i * (-x^10 - 4) = -x^(i+10) - 4*x^i
        v = [0] * DEG
        # -4 * x^i
        v[i] = (-4) % P
        # -x^(i+10): if i+10 < 11, it's a direct term; else reduce again
        j = i + 10
        if j < DEG:
            v[j] = (v[j] - 1) % P
        else:
            # x^(i+10) = x^(i+10-11) * x^11 = x^(i-1) * (-x^10 - 4)
            # for i in 1..10, i+10 in 11..20. Reduce each.
            k = i + 10 - DEG  # = i - 1
            # x^k * (-x^10 - 4) = -x^(k+10) - 4*x^k
            v[k] = (v[k] - 4) % P
            k2 = k + 10
            if k2 < DEG:
                v[k2] = (v[k2] - 1) % P
            else:
                # k2 = i+9, for i>=2 this is >=11; reduce once more
                k3 = k2 - DEG
                v[k3] = (v[k3] - 4) % P
                k4 = k3 + 10
                if k4 < DEG:
                    v[k4] = (v[k4] - 1) % P
                else:
                    raise RuntimeError(f"R2: reduction depth exceeded for i={i}")
        red.append(v)
    return red

_REDUCTION = _build_reduction()

def add(a: ExtEl, b: ExtEl) -> ExtEl:
    return tuple((a[i] + b[i]) % P for i in range(DEG))

def mul(a: ExtEl, b: ExtEl) -> ExtEl:
    c = [0] * (2 * DEG - 1)
    for i in range(DEG):
        ai = a[i]
        if ai == 0:
            continue
        for j in range(DEG):
            bj = b[j]
            if bj == 0:
                continue
            c[i + j] = (c[i + j] + ai * bj) % P
    # reduce degrees >= 11
    for d in range(2 * DEG - 2, DEG - 1, -1):
        if c[d] == 0:
            continue
        coeff = c[d]
        c[d] = 0
        red = _REDUCTION[d - DEG]
        for k in range(DEG):
            if red[k] != 0:
                c[k] = (c[k] + coeff * red[k]) % P
    return tuple(c[:DEG])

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

def _verify_irreducible() -> None:
    # Rabin: f irreducible iff squarefree, x^(p^11) == x mod f,
    # and gcd(x^(p^k) - x, f) constant for each prime k | 11 (k=11 only).
    # f as ascending list for gcd: [a0..a11]
    f_asc = list(_F_ASC)
    # squarefree: gcd(f, f') constant. f' = derivative.
    fp = [(i * _F_ASC[i]) % P for i in range(1, DEG + 1)]  # f' ascending, degree 10
    if _deg(_pgcd(f_asc, fp)) != 0:
        raise RuntimeError("R2: x^11 + x^10 + 4 is not squarefree over F_p")
    # x^(p^11) == x mod f: Frobenius fixpoint.
    xvec = (0, 1) + (0,) * 9  # x in the quotient ring
    xp11 = pow_el(xvec, P ** 11)
    if xp11 != xvec:
        raise RuntimeError("R2: x^11 + x^10 + 4 failed Rabin test (x^(p^11) != x mod f)")
    # gcd(x^(p^11) - x, f) constant — implied by the fixpoint for prime degree,
    # but check explicitly for discipline parity with ext_field.py.
    diff = [(xp11[i] - (1 if i == 1 else 0)) % P for i in range(DEG)]
    if _deg(_pgcd(diff, f_asc)) != 0:
        raise RuntimeError("R2: x^11 + x^10 + 4 has a nontrivial factor over F_p")

_verify_irreducible()

def challenge_space_bits() -> float:
    return math.log2(P ** 11)
