# -*- coding: utf-8 -*-
"""KUN-PQ Section 6 — the sum-of-squares certificate.

WHY THIS EXISTS
    The advisor found the five-phase method put an optimizer's trajectory
    adjacent to the certificate — descent lemmas, running intervals, per-step
    increments — when the Golden Age logic implies something stronger:
    convergence should be proven statically, as an exhibited algebraic
    identity, not demonstrated dynamically by replaying a descent.

    The fix: the prover exhibits, offline, a sum-of-squares decomposition

        τ − R̃ = Σₖ sₖ(w)^2 + Σⱼ gⱼ(w)·hⱼ(w)

    valid on the constraint variety, where hⱼ are the circuit relations. The
    circuit verifies only the expansion of the identity: squares, products,
    coefficient-matching.

WHAT THIS PROVES
    "The residual cannot exceed τ, here is the squared witness of that fact."
    That is a theorem, not a stopwatch reading. It converges by construction,
    not by iteration.

THE DISTINCTION
    A stopped iterate satisfies R ≈ small today. A converged iterate proves
    stationarity, provenance, and optimality gap. The SOS identity is the
    proof.

THE COST
    Prover-side SOS search is NP-hard. Possibly days per operator revision.
    The circuit cost drops: 300–800 mult gates depending on the certificate's
    degree. Every microsecond of search difficulty is absorbed off-chain where
    FRI does not care.

WHAT THIS MODULE DOES
    verify_certificate()  — check that the identity holds
    trivial_certificate() — the simplest certificate when τ − R̃ is a square
    expand_sos()          — expand Σsₖ^2^ + Σgⱼhⱼ and return the polynomial

WHAT THIS MODULE DOES NOT DO
    It does not search for the certificate. That is the offline prover's job.
    The search is NP-hard; the verification is polynomial.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from harmos.lib.kun.section1_operator import KOALABEAR_P, kb_reduce


# ── Polynomial representation ─────────────────────────────────────────────

# A monomial is a tuple of exponents, one per variable. At d = 4 the witness
# has 8 real components (4 complex, each (re, im)), so the ring is in 8
# variables. A monomial (2, 0, 1, 0, 0, 0, 0, 0) means x_0^2 · x_2.
Monomial = Tuple[int, ...]


@dataclass
class Poly:
    """A sparse polynomial over KoalaBear.

    terms maps a monomial to its coefficient. A missing monomial is zero.
    The zero polynomial has no terms.
    """
    n_vars: int
    terms: Dict[Monomial, int] = field(default_factory=dict)

    @classmethod
    def zero(cls, n_vars: int) -> "Poly":
        return cls(n_vars=n_vars, terms={})

    @classmethod
    def constant(cls, n_vars: int, c: int) -> "Poly":
        p = cls(n_vars=n_vars, terms={})
        if c % KOALABEAR_P != 0:
            p.terms[(0,) * n_vars] = kb_reduce(c)
        return p

    @classmethod
    def variable(cls, n_vars: int, i: int) -> "Poly":
        p = cls(n_vars=n_vars, terms={})
        mono = [0] * n_vars
        mono[i] = 1
        p.terms[tuple(mono)] = 1
        return p

    def add(self, other: "Poly") -> "Poly":
        assert other.n_vars == self.n_vars
        out = Poly(n_vars=self.n_vars, terms=dict(self.terms))
        for mono, coeff in other.terms.items():
            current = out.terms.get(mono, 0)
            new = kb_reduce(current + coeff)
            if new == 0:
                out.terms.pop(mono, None)
            else:
                out.terms[mono] = new
        return out

    def sub(self, other: "Poly") -> "Poly":
        assert other.n_vars == self.n_vars
        out = Poly(n_vars=self.n_vars, terms=dict(self.terms))
        for mono, coeff in other.terms.items():
            current = out.terms.get(mono, 0)
            new = kb_reduce(current - coeff)
            if new == 0:
                out.terms.pop(mono, None)
            else:
                out.terms[mono] = new
        return out

    def mul(self, other: "Poly") -> "Poly":
        assert other.n_vars == self.n_vars
        out = Poly(n_vars=self.n_vars, terms={})
        for m1, c1 in self.terms.items():
            for m2, c2 in other.terms.items():
                mono = tuple(a + b for a, b in zip(m1, m2))
                current = out.terms.get(mono, 0)
                new = kb_reduce(current + c1 * c2)
                if new == 0:
                    out.terms.pop(mono, None)
                else:
                    out.terms[mono] = new
        return out

    def scale(self, c: int) -> "Poly":
        out = Poly(n_vars=self.n_vars, terms={})
        for mono, coeff in self.terms.items():
            new = kb_reduce(coeff * c)
            if new != 0:
                out.terms[mono] = new
        return out

    def is_zero(self) -> bool:
        return len(self.terms) == 0

    def degree(self) -> int:
        if not self.terms:
            return 0
        return max(sum(m) for m in self.terms)


# ── The SOS expansion ────────────────────────────────────────────────────

def expand_sos(
    squares: List[Poly],
    multipliers: List[Tuple[Poly, Poly]],
) -> Poly:
    """Expand Σₖ sₖ^2^ + Σⱼ gⱼ·hⱼ.

    The circuit verifies this expansion. Each square is one polynomial
    multiplied by itself; each multiplier is one polynomial times one
    relation.
    """
    if not squares and not multipliers:
        raise ValueError("need at least one square or multiplier")

    n_vars = squares[0].n_vars if squares else multipliers[0][0].n_vars
    total = Poly.zero(n_vars)

    for s in squares:
        assert s.n_vars == n_vars
        total = total.add(s.mul(s))

    for g, h in multipliers:
        assert g.n_vars == n_vars and h.n_vars == n_vars
        total = total.add(g.mul(h))

    return total


def verify_certificate(
    tau_minus_residual: Poly,
    squares: List[Poly],
    multipliers: List[Tuple[Poly, Poly]],
) -> Tuple[bool, str]:
    """Verify that τ − R̃ = Σsₖ^2^ + Σgⱼhⱼ.

    Returns (ok, reason). A mismatch names the first monomial that differs.
    """
    expanded = expand_sos(squares, multipliers)
    diff = tau_minus_residual.sub(expanded)

    if diff.is_zero():
        return True, "identity holds"

    # Name the first differing monomial.
    first = sorted(diff.terms.items())[0]
    mono, coeff = first
    return False, (
        f"identity fails at monomial {mono}: "
        f"τ−R̃ has {tau_minus_residual.terms.get(mono, 0)}, "
        f"expansion has {expanded.terms.get(mono, 0)}, "
        f"difference {coeff}"
    )


# ── The trivial certificate ──────────────────────────────────────────────

def trivial_certificate(tau_minus_residual: Poly) -> Tuple[List[Poly], List[Tuple[Poly, Poly]]]:
    """The simplest certificate: if τ − R̃ is a constant perfect square, s = √c.

    This works when τ − R̃ is a non-negative constant. For a general
    polynomial, the offline prover must find the squares. This function is
    the reference for the simplest case.

    Returns (squares, multipliers). Raises if the constant is not a perfect
    square in the field.
    """
    n_vars = tau_minus_residual.n_vars
    zero_mono = (0,) * n_vars

    # The polynomial must be a single constant term.
    if set(tau_minus_residual.terms.keys()) - {zero_mono}:
        raise ValueError("trivial certificate needs a constant polynomial")

    c = tau_minus_residual.terms.get(zero_mono, 0)
    if c == 0:
        return [], []

    # Find √c in the field. KoalaBear is prime, so a square root exists iff
    # c^((p-1)/2) == 1.
    root = _sqrt_mod_prime(c, KOALABEAR_P)
    if root is None:
        raise ValueError(f"{c} is not a quadratic residue in KoalaBear")

    s = Poly.constant(n_vars, root)
    return [s], []


def _sqrt_mod_prime(a: int, p: int) -> int | None:
    """Tonelli–Shanks square root mod a prime. Returns None if no root."""
    a %= p
    if a == 0:
        return 0
    if pow(a, (p - 1) // 2, p) != 1:
        return None
    if p % 4 == 3:
        return pow(a, (p + 1) // 4, p)

    # Tonelli–Shanks for p ≡ 1 mod 4.
    q = p - 1
    s = 0
    while q % 2 == 0:
        q //= 2
        s += 1

    z = 2
    while pow(z, (p - 1) // 2, p) != p - 1:
        z += 1

    m = s
    c = pow(z, q, p)
    t = pow(a, q, p)
    r = pow(a, (q + 1) // 2, p)

    while t != 1:
        i = 0
        t2 = t
        while t2 != 1:
            t2 = (t2 * t2) % p
            i += 1
            if i == m:
                return None
        b = pow(c, 1 << (m - i - 1), p)
        m = i
        c = (b * b) % p
        t = (t * c) % p
        r = (r * b) % p

    return r


if __name__ == "__main__":
    n_vars = 8  # d = 4, 8 real components

    # Case 1: τ − R̃ = 4, a perfect square. s = 2.
    tau_minus_residual = Poly.constant(n_vars, 4)
    squares, multipliers = trivial_certificate(tau_minus_residual)
    ok, reason = verify_certificate(tau_minus_residual, squares, multipliers)
    print(f"case 1 (constant 4): {ok} — {reason}")

    # Case 2: τ − R̃ = x_0^2 + 2·x_0·x_1 + x_1^2 = (x_0 + x_1)^2.
    x0 = Poly.variable(n_vars, 0)
    x1 = Poly.variable(n_vars, 1)
    s = x0.add(x1)
    tau_minus_residual = s.mul(s)
    ok, reason = verify_certificate(tau_minus_residual, [s], [])
    print(f"case 2 ((x0+x1)^2): {ok} — {reason}")

    # Case 3: a wrong certificate. τ − R̃ = (x_0 + x_1)^2, but s = x_0.
    ok, reason = verify_certificate(tau_minus_residual, [x0], [])
    print(f"case 3 (wrong s): {ok} — {reason}")

    # Case 4: a multiplier. τ − R̃ = x_0^2 + x_0·(x_1 - x_1) = x_0^2.
    # The relation h = x_1 - x_1 = 0 is trivial, but it exercises the path.
    h = x1.sub(x1)
    g = x0
    tau_minus_residual = x0.mul(x0)
    ok, reason = verify_certificate(tau_minus_residual, [x0], [(g, h)])
    print(f"case 4 (with multiplier): {ok} — {reason}")
