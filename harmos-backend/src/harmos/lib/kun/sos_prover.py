"""KUN B2-M1 — the offline certificate finder.

The circuit (section6_sos_r1cs) VERIFIES certificates; this module FINDS
them. Two modes:

1. Scalar: delta >= 0 integer -> Lagrange four-square (the fast path).
2. Polynomial: univariate p(x), deg <= DEGREE_BOUND, via root-pairing —
   the classically COMPLETE method for univariate SOS:

       PSD  <=>  SOS  (univariate)

   Real double roots contribute (x - r)^2; each conjugate pair a +/- bi
   contributes (x - a)^2 + b^2; Brahmagupta's identity chains the
   product of sums-of-two-squares back into a sum of TWO squares:

       (u^2 + v^2)(s1^2 + s2^2) = (u s1 - v s2)^2 + (u s2 + v s1)^2

   A Gram-matrix formulation was tried first and abandoned: the
   minimum-norm particular solution of the (underdetermined) coefficient
   system need not be the PSD completion, so certifiable polynomials
   were refused. Root-pairing has no such freedom — it is constructive,
   deterministic, and complete.

   Honest refusal: odd degree, negative leading coefficient, a negative
   region (odd-multiplicity real root / screened by sampling), or a
   failed post-construction identity check -> None. Never a fake
   certificate.

Degree bound: F6 (docs/DECISIONS/F6-SOS-DEGREE-BOUND.md) fixes 8.
"""

from __future__ import annotations

import importlib.util
import math
import pathlib
import sys
from dataclasses import dataclass

import numpy as np


def _load_four_square():
    here = pathlib.Path(__file__).parent
    spec = importlib.util.spec_from_file_location(
        "_sos_r1cs", here / "section6_sos_r1cs.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_sos_r1cs"] = mod
    spec.loader.exec_module(mod)
    return mod


_sos_r1cs = _load_four_square()
four_square = _sos_r1cs.four_square

DEGREE_BOUND = 8  # F6 — docs/DECISIONS/F6-SOS-DEGREE-BOUND.md


@dataclass(frozen=True)
class SosCertificate:
    """A found certificate: p(x) = sum_k s_k(x)^2."""

    poly: tuple[float, ...]
    squares: tuple[tuple[float, ...], ...]  # coefficient lists, ascending
    degree_used: int

    def evaluate(self, x: float) -> float:
        total = 0.0
        for s in self.squares:
            v = 0.0
            for c in reversed(s):
                v = v * x + c
            total += v * v
        return total

    def max_square_degree(self) -> int:
        return max((len(s) - 1 for s in self.squares), default=0)


def _trim(coeffs: list[float]) -> list[float]:
    while len(coeffs) > 1 and abs(coeffs[-1]) < 1e-12:
        coeffs.pop()
    return coeffs


def _poly_mul(a: list[float], b: list[float]) -> list[float]:
    out = [0.0] * (len(a) + len(b) - 1)
    for i, ca in enumerate(a):
        for j, cb in enumerate(b):
            out[i + j] += ca * cb
    return out


def _poly_sub(a: list[float], b: list[float]) -> list[float]:
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else 0.0) - (b[i] if i < len(b) else 0.0)
            for i in range(n)]


def _poly_add(a: list[float], b: list[float]) -> list[float]:
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else 0.0) + (b[i] if i < len(b) else 0.0)
            for i in range(n)]


def verify_certificate(cert: SosCertificate) -> bool:
    """Independent check: sample the identity at probe points."""
    import random

    rng = random.Random(0xF6)
    for _ in range(64):
        x = rng.uniform(-10.0, 10.0)
        lhs = 0.0
        for i, c in enumerate(cert.poly):
            lhs += c * (x ** i)
        rhs = cert.evaluate(x)
        if abs(lhs - rhs) > 1e-6 * max(1.0, abs(lhs)):
            return False
    return True


def find_polynomial_sos(
    poly: list[float], degree_bound: int = DEGREE_BOUND
) -> SosCertificate | None:
    """Find an SOS decomposition of p(x), or None if none exists.

    Complete for univariate polynomials: p admits an SOS iff p is
    positive-semidefinite, and the root-pairing construction realizes it
    whenever the PSD screen passes.
    """
    coeffs = _trim([float(c) for c in poly])
    if len(coeffs) == 0:
        raise ValueError("polynomial must have at least one coefficient")
    deg = len(coeffs) - 1
    if deg % 2 != 0:
        return None  # odd degree goes negative at infinity -> not SOS
    if deg > degree_bound:
        raise ValueError(
            f"degree {deg} exceeds the F6 bound {degree_bound}; "
            "escalation requires a signed ruling"
        )
    if coeffs[-1] < 0:
        return None  # negative leading coefficient -> not SOS
    if all(abs(c) < 1e-12 for c in coeffs):
        return SosCertificate(poly=tuple(coeffs), squares=((0.0,),), degree_used=0)

    # ---- PSD screen: sample on a Cauchy-bounded interval ----------------
    lead = coeffs[-1]
    radius = 1.0 + max((abs(c / lead) for c in coeffs[:-1]), default=0.0)
    xs = np.linspace(-radius, radius, 2048)
    vals = np.polyval(np.array(coeffs[::-1]), xs)
    scale = max(1.0, float(np.abs(vals).max()))
    if float(vals.min()) < -1e-7 * scale:
        return None  # p takes negative values -> not SOS

    # ---- root pairing ----------------------------------------------------
    roots = [complex(r) for r in np.roots(coeffs[::-1])]
    tol = 1e-6
    remaining = roots[:]
    quad_factors: list[tuple[float, float]] = []  # (a, b): (x-a)^2 + b^2
    real_double: list[float] = []                 # r: (x - r)^2

    while remaining:
        r = remaining.pop(0)
        if abs(r.imag) <= tol * (1.0 + abs(r.real)):
            partner = None
            for idx, rp in enumerate(remaining):
                if (
                    abs(rp.imag) <= tol * (1.0 + abs(rp.real))
                    and abs(rp.real - r.real) <= tol * (1.0 + abs(r.real))
                ):
                    partner = idx
                    break
            if partner is None:
                return None  # odd-multiplicity real root -> sign change
            remaining.pop(partner)
            real_double.append(r.real)
        else:
            partner = None
            for idx, rp in enumerate(remaining):
                if abs(rp.conjugate() - r) <= tol * (1.0 + abs(r)):
                    partner = idx
                    break
            if partner is None:
                return None  # unpaired complex root -> complex coefficients
            remaining.pop(partner)
            quad_factors.append((r.real, abs(r.imag)))

    # ---- assemble squares via Brahmagupta --------------------------------
    squares: list[list[float]] | None = None
    for a, b in quad_factors:
        u = [-a, 1.0]  # (x - a)
        v = [b]        # constant b
        if squares is None:
            squares = [u, v]
        else:
            s1, s2 = squares[0], squares[1]
            squares = [
                _poly_sub(_poly_mul(u, s1), _poly_mul(v, s2)),
                _poly_add(_poly_mul(u, s2), _poly_mul(v, s1)),
            ]
    if squares is None:
        squares = [[1.0]]
    for r in real_double:
        f = [-r, 1.0]
        squares = [_poly_mul(f, s) for s in squares]

    lam = math.sqrt(lead)
    final = [tuple(_trim([c * lam for c in s])) for s in squares]
    cert = SosCertificate(poly=tuple(coeffs), squares=tuple(final), degree_used=deg)
    if not verify_certificate(cert):
        return None  # numerical honesty: the identity must hold
    return cert


def scalar_certificate(delta: int) -> SosCertificate:
    """Fast path: delta >= 0 -> Lagrange four-square, as a certificate."""
    if delta < 0:
        raise ValueError(f"no scalar SOS for negative delta {delta}")
    a, b, c, d = four_square(delta)
    return SosCertificate(
        poly=(float(delta),),
        squares=((float(a),), (float(b),), (float(c),), (float(d),)),
        degree_used=0,
    )
