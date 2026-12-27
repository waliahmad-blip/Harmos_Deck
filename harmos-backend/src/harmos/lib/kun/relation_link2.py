"""KUN-RELATION-TO-ORACLE-GATE, Link 2 (Advisor Review-7 R1, link 2):
identities -> committed verifier checks.

Part (a) — KUN's actual reduction, documented (see the gate record):
the production path checks every rank-1 constraint POINTWISE on the
full witness (satisfy), with Merkle-authenticated roots, FS-re-derived
challenges, and explicit binding checks. That is the full-opening mode.

Part (b) — THE BRIDGE: the pointwise check and the polynomial-division
check are EQUIVALENT on the trace domain:

    R(X) = c(X) - a(X)*b(X)  vanishes on H
    <=>  Z_H(X) divides R(X)
    <=>  there EXISTS a quotient Q(X) = R(X)/Z_H(X) with
         deg(Q) = deg(R) - |H|, and R = Z_H * Q identically.

Demonstrated executably: for random witnesses, the pointwise verdict
(all residuals zero on H) coincides with exact divisibility by Z_H,
and the quotient Q reconstructed by polynomial division reproduces R
when multiplied back. The committed form follows: commit to Q (degree
bound deg(R) - |H|), and the verifier checks R == Z_H*Q at ONE random
point instead of |H| pointwise checks — the succinct replacement.

HONEST SCOPE: single-constraint bridge on the 16-point domain; the
multi-constraint composition and the commitment layer are the
remaining Link-2 work (the composition is Link 4).
"""
from __future__ import annotations

KOALABEAR_P = 2130706433


def poly_mul(a: list[int], b: list[int], p: int = KOALABEAR_P) -> list[int]:
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] = (out[i + j] + x * y) % p
    return out


def poly_sub(a: list[int], b: list[int], p: int = KOALABEAR_P) -> list[int]:
    n = max(len(a), len(b))
    return [( (a[i] if i < len(a) else 0) - (b[i] if i < len(b) else 0) ) % p
            for i in range(n)]


def poly_divmod(num: list[int], den: list[int],
                p: int = KOALABEAR_P) -> tuple[list[int], list[int]]:
    """Polynomial division over GF(p). Returns (quotient, remainder)."""
    num = list(num)
    while num and num[-1] == 0:
        num.pop()
    den2 = list(den)
    while den2 and den2[-1] == 0:
        den2.pop()
    if not den2:
        raise ValueError("divide by zero polynomial")
    q = [0] * max(1, len(num) - len(den2) + 1)
    rem = list(num)
    while len(rem) >= len(den2) and any(rem):
        while rem and rem[-1] == 0:
            rem.pop()
        if len(rem) < len(den2) or not any(rem):
            break
        shift = len(rem) - len(den2)
        inv = pow(den2[-1], p - 2, p)
        factor = (rem[-1] * inv) % p
        q[shift] = factor
        for i, d in enumerate(den2):
            rem[shift + i] = (rem[shift + i] - factor * d) % p
    while q and q[-1] == 0:
        q.pop()
    return q, rem


def vanishing_poly(points: list[int], p: int = KOALABEAR_P) -> list[int]:
    """Z_H(X) = prod (X - h) for h in H."""
    z = [1]
    for h in points:
        z = poly_mul(z, [(-h) % p, 1], p)
    return z


def residual_identity_equivalence(a_vals: list[int], b_vals: list[int],
                                  c_vals: list[int], domain: list[int],
                                  p: int = KOALABEAR_P) -> dict:
    """THE EQUIVALENCE, executable: pointwise-zero on H <=> Z_H | R.

    Interpolates a, b, c on the domain, forms R = c - a*b, then:
    1. pointwise verdict: all residuals zero on H?
    2. division verdict: does Z_H divide R exactly (remainder zero)?
    3. quotient round-trip: Z_H * Q == R identically?
    All three must AGREE for every witness.

    Degree conventions (turn 36b fix): the expected quotient degree uses
    R's ACTUAL degree (after zero-stripping), not the padded length. If
    deg(R) < |H| and R vanishes on H, then R is identically zero and the
    quotient is the zero polynomial (degree 0 by convention) — the gate's
    valid fixture (a=X, b=X^2, c=X^3) is exactly this case. The GENERAL
    case (random degree-15 columns: deg(R)=30, quotient degree 14) is
    where the committed-quotient design lives — see
    general_case_equivalence()."""
    n = len(domain)

    def interp(vals) -> list:
        A = [[pow(domain[i], k, p) for k in range(n)] + [vals[i] % p]
             for i in range(n)]
        for col in range(n):
            piv = next((r for r in range(col, n) if A[r][col] % p), None)
            if piv is None:
                continue
            A[col], A[piv] = A[piv], A[col]
            inv = pow(A[col][col], p - 2, p)
            A[col] = [(x * inv) % p for x in A[col]]
            for r in range(n):
                if r != col and A[r][col]:
                    f = A[r][col]
                    A[r] = [(A[r][k] - f * A[col][k]) % p
                            for k in range(n + 1)]
        return [A[i][n] for i in range(n)]

    ca = interp(a_vals)
    cb = interp(b_vals)
    cc = interp(c_vals)

    def poly_mul(a: list[int], b: list[int]) -> list[int]:
        out = [0] * (len(a) + len(b) - 1)
        for i, x in enumerate(a):
            for j, y in enumerate(b):
                out[i + j] = (out[i + j] + x * y) % p
        return out

    ab = poly_mul(ca, cb)
    R_poly = [((cc[i] if i < len(cc) else 0) - (ab[i] if i < len(ab) else 0)) % p
              for i in range(max(len(cc), len(ab)))]
    Z_H = vanishing_poly(domain, p)
    Q, rem = poly_divmod(R_poly, Z_H, p)
    pointwise_zero = all((c_vals[i] - a_vals[i] * b_vals[i]) % p == 0
                         for i in range(n))
    divides = all(r % p == 0 for r in rem)
    # roundtrip: Z_H * Q == R identically (pad to common length; the
    # zero-polynomial edge — Q empty, R all zeros — now compares True)
    prod = poly_mul(Z_H, Q if Q else [0])
    L = max(len(prod), len(R_poly))
    roundtrip = ((prod + [0] * (L - len(prod))) ==
                 (R_poly + [0] * (L - len(R_poly))))

    def actual_degree(poly):
        d = -1
        for i, c in enumerate(poly):
            if c % p:
                d = i
        return d

    d_R = actual_degree(R_poly)
    if d_R < 0:                      # R identically zero
        expected_qdeg = 0            # Q = 0, degree 0 by convention
        actual_qdeg = 0
    elif divides and d_R >= n:
        expected_qdeg = d_R - n      # deg(Q) = deg(R) - |H|
        actual_qdeg = (len(Q) - 1) if Q else 0
    else:
        expected_qdeg = None         # not divisible — no degree claim
        actual_qdeg = (len(Q) - 1) if Q else 0
    return {
        "pointwise_zero_on_H": pointwise_zero,
        "Z_H_divides_R": divides,
        "quotient_degree": actual_qdeg,
        "expected_quotient_degree": expected_qdeg,
        "actual_degree_of_R": d_R,
        "quotient_roundtrip_ZH_times_Q_equals_R": roundtrip,
        "equivalent": (pointwise_zero == divides == roundtrip),
    }


def general_case_equivalence(seed: int = 20261209, n: int = 16,
                             p: int = KOALABEAR_P) -> dict:
    """THE GENERAL CASE — where the committed quotient lives. Random
    degree-15 columns a, b; c = a*b POINTWISE on H. The polynomial
    product a*b has degree 30, c is the degree-15 interpolant, so
    R = c - a*b vanishes on all 16 points with degree 30: the quotient
    Q has degree 30 - 16 = 14 — the degree bound the commitment carries.
    This is exactly the STARK construction: trace columns degree < N,
    product degree < 2N, quotient absorbs the difference."""
    from harmos.lib.kun.relation_to_oracle_gate import _domain_points
    import random
    rng = random.Random(seed)
    pts = _domain_points()
    a = [rng.randrange(0, p) for _ in pts]
    b = [rng.randrange(0, p) for _ in pts]
    c = [(a[i] * b[i]) % p for i in range(len(pts))]
    r = residual_identity_equivalence(a, b, c, pts, p)
    r["case"] = "general (random degree-15 columns; deg(R)=30, deg(Q)=14)"
    return r
