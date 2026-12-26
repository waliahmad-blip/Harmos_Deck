"""Live irreducibility certificate for a challenge-field modulus.

Rabin's test: f of degree n over F_p is irreducible iff
    x^(p^n) == x  (mod f)
and, for every prime q dividing n,
    gcd(x^(p^(n/q)) - x, f) == 1.

Everything here is COMPUTED. No certificate is read from a file: the previous record
asserted three `true`s that a factorisation disproved.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

FP = 3221225473


def _inv(a: int, p: int) -> int:
    return pow(a % p, p - 2, p)


def _mul(a: List[int], b: List[int], p: int) -> List[int]:
    r = [0] * (len(a) + len(b) - 1)
    for i, ai in enumerate(a):
        if ai:
            for j, bj in enumerate(b):
                r[i + j] = (r[i + j] + ai * bj) % p
    return r


def _monic(a: List[int], p: int) -> List[int]:
    a = [c % p for c in a]
    while a and a[-1] == 0:
        a.pop()
    if a:
        k = _inv(a[-1], p)
        a = [(c * k) % p for c in a]
    return a


def _mod(a: List[int], b: List[int], p: int) -> List[int]:
    a = [c % p for c in a]
    b = _monic(b, p)
    if not b:
        raise ZeroDivisionError("polynomial division by zero")
    n = len(b) - 1
    while len(a) - 1 >= n and a:
        c = a[-1]
        if c:
            d = len(a) - 1 - n
            for i in range(len(b)):
                a[d + i] = (a[d + i] - c * b[i]) % p
        a.pop()
    return _monic(a, p)


def _powmod(base: List[int], e: int, f: List[int], p: int) -> List[int]:
    r = [1]
    b = _mod(base, f, p)
    while e:
        if e & 1:
            r = _mod(_mul(r, b, p), f, p)
        b = _mod(_mul(b, b, p), f, p)
        e >>= 1
    return r


def _gcd(a: List[int], b: List[int], p: int) -> List[int]:
    a = _monic(a, p)
    b = _monic(b, p)
    while b:
        a, b = b, _mod(a, b, p)
    return a


def _sub(a: List[int], b: List[int], p: int) -> List[int]:
    n = max(len(a), len(b))
    return _monic(
        [(a[i] if i < len(a) else 0) - (b[i] if i < len(b) else 0) for i in range(n)], p
    )


def _prime_factors(n: int) -> List[int]:
    out, d = [], 2
    while d * d <= n:
        if n % d == 0:
            out.append(d)
            while n % d == 0:
                n //= d
        d += 1
    if n > 1:
        out.append(n)
    return out


def rabin_certificate(f: List[int], p: int = FP) -> Dict[str, object]:
    """Compute Rabin's conditions for f (ascending coefficients)."""
    f = _monic(f, p)
    n = len(f) - 1
    x = [0, 1]
    frob = _powmod(x, p ** n, f, p) == x
    gcds: Dict[int, Tuple[int, bool]] = {}
    ok = frob
    for q in _prime_factors(n):
        g = _gcd(f, _sub(_powmod(x, p ** (n // q), f, p), x, p), p)
        coprime = len(g) <= 1
        gcds[q] = (max(len(g) - 1, 0), coprime)
        ok = ok and coprime
    return {
        "degree": n,
        "field_prime": p,
        "frobenius_x_pow_pn_equals_x": frob,
        "gcd_conditions": {str(k): {"degree": v[0], "coprime": v[1]} for k, v in gcds.items()},
        "irreducible": bool(ok),
    }
