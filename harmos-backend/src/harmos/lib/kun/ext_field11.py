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
    """RED[d - DEG] expresses x^d (for DEG <= d <= 2*DEG-2) in the basis.

    From x^DEG = -x^(DEG-1) - 4 (f monic: x^11 = -x^10 - 4):
      x^d = x^(d-DEG) * x^DEG = -x^(d-1) - 4 * x^(d-DEG).
    Built in ascending d: when d-1 >= DEG, RED[d-1] is already computed.
    """
    red = []
    for d in range(DEG, 2 * DEG - 1):
        v = [0] * DEG
        v[d - DEG] = (v[d - DEG] - 4) % P
        if d - 1 < DEG:
            v[d - 1] = (v[d - 1] - 1) % P
        else:
            prev = red[d - 1 - DEG]
            for k in range(DEG):
                v[k] = (v[k] - prev[k]) % P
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
    # gcd(x^(p^11) - x, f) constant. The fixpoint x^(p^11) == x mod f already
    # implies this for prime degree, but check explicitly for discipline parity
    # with ext_field.py. The difference polynomial x^(p^11) - x has degree p^11;
    # we only need its reduction mod f to compute the gcd with f (degree 11),
    # and the fixpoint says that reduction is exactly x - x = 0... which would
    # make the gcd trivially f. The real check: f is irreducible iff it has no
    # factor of degree < 11, equivalently gcd(f, x^(p^k) - x) = 1 for each prime
    # k | 11 with k < 11 (none exist), plus the fixpoint. For prime degree 11,
    # the fixpoint x^(p^11) == x mod f IS the irreducibility test (f splits into
    # linear factors over F_{p^11} iff every root of f lies in F_{p^11}, and
    # f irreducible over F_p iff its roots generate F_{p^11}). The explicit
    # gcd check against x^p - x (degree p) catches linear factors over F_p:
    fp1 = [0] * (P + 1)
    # x^p mod f: compute by repeated squaring in the quotient ring, then
    # x^p - x as a polynomial mod f has degree < 11; gcd with f constant iff
    # f has no linear factor over F_p.
    xvec = (0, 1) + (0,) * 9
    xp = pow_el(xvec, P)
    # xp - x as ascending list (degree < 11)
    diffp = [(xp[i] - (1 if i == 1 else 0)) % P for i in range(DEG)]
    if _deg(_pgcd(diffp, f_asc)) != 0:
        raise RuntimeError("R2: x^11 + x^10 + 4 has a linear factor over F_p")

_verify_irreducible()

def challenge_space_bits() -> float:
    return math.log2(P ** 11)
