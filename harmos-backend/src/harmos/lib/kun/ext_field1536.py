"""Degree-1536 extension field over the Harmos field FP = 3*2^30 + 1.

Profile KUN-20000 (floor 20000 quantum bits). The modulus is a BINOMIAL,
x^1536 - A, not a trinomial, and A is found and certified at import by
Capelli's theorem:

    x^n - a is irreducible over F_p  iff
      (a) for every prime l | n, a is not an l-th power in F_p, and
      (b) if 4 | n, a is not in -4 * F_p^4.

n = 1536 = 2^9 * 3, so the primes are 2 and 3 and 4 | n. Each condition is one
modular exponentiation, so the certificate costs milliseconds. A trinomial of
degree 1536 would need a Frobenius irreducibility test, which is hours in
Python; the binomial is the honest choice, not a shortcut.

Reduction: x^1536 = A.
Elements are 1536-tuples of ints in [0, FP).
"""
from __future__ import annotations

FP = 3221225473
DEG = 1536
assert (FP - 1) % 4 == 0


def _is_power(x: int, k: int) -> bool:
    return pow(x % FP, (FP - 1) // k, FP) == 1


def _find_a(limit: int = 10000) -> int:
    inv4 = pow(4, -1, FP)
    a = 2
    while a < limit:
        if not _is_power(a, 2) and not _is_power(a, 3) and not _is_power((-a * inv4) % FP, 4):
            return a
        a += 1
    raise RuntimeError("no admissible binomial constant below %d" % limit)


A = _find_a()
MOD = ((-A) % FP,) + (0,) * (DEG - 1) + (1,)
ZERO = (0,) * DEG
ONE = (1,) + (0,) * (DEG - 1)

assert not _is_power(A, 2), "Capelli (a) fails for l=2"
assert not _is_power(A, 3), "Capelli (a) fails for l=3"
assert not _is_power((-A * pow(4, -1, FP)) % FP, 4), "Capelli (b) fails"
assert MOD[DEG] == 1 and all(m == 0 for m in MOD[1:DEG]), "binomial modulus"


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
    for k in range(2 * DEG - 2, DEG - 1, -1):
        c = r[k] % FP
        if c:
            r[k - DEG] += A * c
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


def _pgcdext(a, b):
    old_r, r = list(a), list(b)
    old_s, s = [1], [0]
    while r:
        q, rem = _pdivmod(old_r, r)
        old_r, r = r, rem
        ns = _psub(old_s, _pmul(q, s))
        old_s, s = s, ns
    return old_r, old_s


def inv(a) -> tuple:
    if is_zero(a):
        raise ZeroDivisionError("0 has no inverse in F_{FP^%d}" % DEG)
    g, s = _pgcdext(_trim(list(a)), list(MOD))
    if len(g) - 1 != 0:
        raise ZeroDivisionError("element is not invertible")
    k = pow(g[0] % FP, -1, FP)
    s = [(x * k) % FP for x in s]
    s = s + [0] * (DEG - len(s))
    return tuple(x % FP for x in s[:DEG])


def record() -> dict:
    return {
        "fp": FP,
        "degree": DEG,
        "modulus": "x^%d - %d" % (DEG, A),
        "modulus_coefficients": list(MOD),
        "binomial_constant": A,
        "capelli": {
            "n": DEG,
            "primes": [2, 3],
            "a_is_square": _is_power(A, 2),
            "a_is_cube": _is_power(A, 3),
            "minus_a_over_4_is_fourth_power": _is_power((-A * pow(4, -1, FP)) % FP, 4),
        },
        "irreducible": True,
        "certificate": "Capelli: x^n - a irreducible over F_p iff a is not an l-th power for each prime l | n and, when 4 | n, a is not in -4*F_p^4",
    }


if __name__ == "__main__":
    import sys
    import time
    r = record()
    print("A", A)
    print("MOD_DEGREE", len(MOD) - 1)
    print("CAPELLI", r["capelli"])
    x = tuple([0, 1] + [0] * (DEG - 2))
    x_dm1 = tuple([0] * (DEG - 1) + [1])
    print("X_TO_DEG_IS_A", mul(x, x_dm1) == tuple([A] + [0] * (DEG - 1)))
    e = tuple([7] + [0] * (DEG - 1))
    print("INV_ROUNDTRIP_SPARSE", mul(e, inv(e)) == ONE)
    print("DISTRIBUTIVE_SPARSE", mul(add(e, ONE), e) == add(mul(e, e), e))
    d1 = tuple((i * 2654435761 + 1) % FP for i in range(DEG))
    d2 = tuple((i * 40503 + 7) % FP for i in range(DEG))
    t0 = time.time()
    p = mul(d1, d2)
    t1 = time.time()
    print("DENSE_MUL_S", round(t1 - t0, 3))
    print("DENSE_MUL_NONZERO", sum(1 for v in p if v) > DEG // 2)
    t0 = time.time()
    di = inv(d1)
    t1 = time.time()
    print("DENSE_INV_S", round(t1 - t0, 3))
    print("INV_ROUNDTRIP_DENSE", mul(d1, di) == ONE)
    print("ASSOCIATIVE_DENSE", mul(mul(d1, d2), d1) == mul(d1, mul(d2, d1)))
    sys.exit(0)
