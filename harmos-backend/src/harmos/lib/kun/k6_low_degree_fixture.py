"""K6 low-degree-test candidate — one-round fixture (Advisor Review-6 R1
addendum, "smallest useful K6 commit").

Implements the EXPLICIT evaluation-domain fold that the production raw
fold is not: a KoalaBear coset, the bit-reversal index map, and the
verifier-side fiber equation

    G(x^2) = (u+v)/2 + alpha*(u-v)/(2x)

with fixtures P=1, P=X, P=X^2 whose expected children (in Y=x^2) are
1, alpha, Y respectively. The production raw fold (u + alpha*v on
adjacent entries) is included as the comparison that FAILS the
two-challenge ordering-independent test.

This is a TEST INSTRUMENT for the K6 candidate — not REF, not ZK, not a
production proof format (advisor D2 boundary).
"""
from __future__ import annotations

KOALABEAR_P = 2130706433


def reverse_bits(value: int, width: int) -> int:
    out = 0
    for _ in range(width):
        out = (out << 1) | (value & 1)
        value >>= 1
    return out


class CosetDomain:
    """Multiplicative coset domain with the bit-reversed index map:
    point(i) = g * omega^reverse_bits(i, m), |domain| = 2^m."""

    def __init__(self, size_exp: int, generator: int, offset: int,
                 p: int = KOALABEAR_P):
        self.size = 1 << size_exp
        self.m = size_exp
        self.generator = generator
        self.offset = offset
        self.p = p
        self.points = [
            (offset * pow(generator, reverse_bits(i, size_exp), p)) % p
            for i in range(self.size)
        ]

    def fiber_pairs(self):
        """Adjacent positions (2j, 2j+1) are x, -x under this map."""
        return [(self.points[2 * j], self.points[2 * j + 1])
                for j in range(self.size // 2)]

    def child_domain(self):
        return CosetDomain(self.m - 1,
                           (self.generator * self.generator) % self.p,
                           (self.offset * self.offset) % self.p, self.p)


def fri_fold_child(u: int, v: int, x: int, alpha: int, p: int = KOALABEAR_P) -> int:
    """The standard evaluation-form fiber fold:
    G(x^2) = (u+v)/2 + alpha*(u-v)/(2x)."""
    inv2 = pow(2, p - 2, p)
    inv2x = pow((2 * x) % p, p - 2, p)
    return ((u + v) * inv2 + alpha * ((u - v) * inv2x)) % p


def raw_fold_pair(u: int, v: int, alpha: int, p: int = KOALABEAR_P) -> int:
    """The production raw fold on a pair: u + alpha*v (batched.py:_fold)."""
    return (u + alpha * v) % p


def two_challenge_regression(domain: CosetDomain, poly_vals: list[int],
                             alphas: tuple[int, int],
                             p: int = KOALABEAR_P) -> dict:
    """The advisor's ordering-independent test: if the raw fold on P(X)=X
    were constant across fibers for TWO distinct challenges, subtracting
    the identities would force every second-pair point to be equal --
    impossible with disjoint pairs. Returns per-challenge variance of the
    raw fold across fibers (zero variance = constant = FRI-like)."""
    out = {}
    pairs = domain.fiber_pairs()
    for alpha in alphas:
        children = [(poly_vals[domain.points.index(x)] if False else
                     (u + alpha * v) % p)
                    for (x, y), u, v in
                    zip(pairs, [poly_vals[domain.points.index(x)] for x, _ in pairs],
                        [poly_vals[domain.points.index(y)] for _, y in pairs])]
        variance = len(set(children))
        out[alpha] = {"distinct_children": variance,
                      "constant_across_fibers": variance == 1}
    return out
