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

    def fiber_pairs(self) -> list:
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

# ===========================================================================
# Multi-round chain (turn 30b) — the advisor's next K6 step: the full fold
# chain 256->128->64->32->16 with TERMINAL-CONSTANT ENFORCEMENT, the check
# the degree gate found missing from REF's batched_verify.
#
# Math: a polynomial of degree <= d on a domain of size N folds to degree
# <= floor(d/2) on N/2 (E(X^2) has degree <= floor(d/2), O(X^2) <=
# floor((d-1)/2), and G = E + alpha*O). Four folds of a degree-15
# polynomial: 15 -> 7 -> 3 -> 1 -> 0 (CONSTANT terminal). Four folds of a
# degree-16 polynomial: 16 -> 8 -> 4 -> 2 -> 1 (LINEAR terminal — the
# 16 terminal values differ). The terminal-constancy check therefore
# distinguishes the last honest degree from the first violator at the
# k_0 = 16 boundary.
#
# Alphas here are FIXED constants (the FS binding is a tracked hypothesis,
# separate from this fixture's purpose: the degree-reduction geometry and
# the terminal enforcement).
# ===========================================================================

DEFAULT_ROUNDS = 4
DEFAULT_ALPHAS = (123456789, 987654321, 555555557, 999999937)


class MultiRoundChain:
    """A chain of nested coset domains with the fiber fold applied per
    round, plus a verifier-side checker that recomputes every fold and
    enforces the terminal-constant degree claim."""

    def __init__(self, generator: int, offset: int, size_exp: int = 8,
                 rounds: int = DEFAULT_ROUNDS, p: int = KOALABEAR_P):
        if size_exp < rounds + 1:
            raise ValueError("domain too small for the requested rounds")
        self.p = p
        self.rounds = rounds
        self.domains = [CosetDomain(size_exp, generator, offset, p)]
        # rounds folds need rounds+1 domains (the terminal domain is
        # part of the chain's identity — the turn-30b off-by-one fix)
        for _ in range(rounds):
            self.domains.append(self.domains[-1].child_domain())

    def fold_full(self, values: list[int], alphas=DEFAULT_ALPHAS) -> list[list[int]]:
        """Prover side: honest fold through all rounds. Returns the level
        arrays [level0, level1, ..., levelR] (level R = terminal)."""
        if len(alphas) < self.rounds:
            raise ValueError("need one alpha per round")
        cur = [v % self.p for v in values]
        levels = [cur]
        for k in range(self.rounds):
            dom = self.domains[k]
            index = {pt: i for i, pt in enumerate(dom.points)}
            nxt = []
            for (x, y) in dom.fiber_pairs():
                u = cur[index[x]]
                v = cur[index[y]]
                nxt.append(fri_fold_child(u, v, x, alphas[k], self.p))
            cur = nxt
            levels.append(cur)
        return levels

    def verify_chain(self, levels: list[list[int]], alphas=DEFAULT_ALPHAS,
                     enforce_terminal_constant: bool = True) -> tuple[bool, str]:
        """Verifier side: recompute EVERY fold from the previous level's
        fiber pairs and compare to the claimed next level; then (the check
        REF lacks) enforce that the terminal word is CONSTANT — the
        degree-<1 claim at the end of the chain. Fail-closed."""
        if len(levels) != self.rounds + 1:
            return False, "levels_len"
        if len(alphas) < self.rounds:
            return False, "alphas_len"
        for k in range(self.rounds):
            dom = self.domains[k]
            claimed = levels[k + 1]
            child_size = dom.child_domain().size
            if len(claimed) != child_size:
                return False, f"level{k}_size"
            index = {pt: i for i, pt in enumerate(dom.points)}
            for j, (x, y) in enumerate(dom.fiber_pairs()):
                u = levels[k][index[x]]
                v = levels[k][index[y]]
                expected = fri_fold_child(u, v, x, alphas[k], self.p)
                if expected != claimed[j]:
                    return False, f"fold{k}_fiber{j}"
        if enforce_terminal_constant:
            terminal = levels[self.rounds]
            if any(v != terminal[0] for v in terminal):
                return False, "terminal_not_constant"
        return True, "ok"

    def geometry(self) -> list[int]:
        """The domain sizes across the chain (the degree-ledger skeleton)."""
        return [d.size for d in self.domains]


def poly_degree_of_sequence(seq: list[int], p: int = KOALABEAR_P) -> int:
    """Exact polynomial degree of a value sequence under its positional
    map, via finite differences. Convention: a CONSTANT sequence has
    degree 0 (one differencing reaches zero) — the turn-30b off-by-one
    (increment-before-check) reported constants as degree 1."""
    diffs = [int(v) % p for v in seq]
    deg = -1
    while any(d != 0 for d in diffs):
        deg += 1
        diffs = [(diffs[i + 1] - diffs[i]) % p for i in range(len(diffs) - 1)]
        if deg > len(seq) + 1:
            break
    return max(deg, 0)

def poly_degree_on_domain(values: list[int], points: list[int],
                          p: int = KOALABEAR_P) -> int:
    """TRUE polynomial degree of a word: interpolate through
    (point, value) over the ACTUAL domain points and return the highest
    nonzero coefficient index.

    Why this exists (turn 30d): finite differences
    (poly_degree_of_sequence) are only valid when the evaluation points
    are consecutive integers 0..N-1. Coset domains (g*omega^rev(i)) are
    not — measuring them with finite differences returns the degree of
    the INDEX-interpolant, which is inflated (a degree-1 word on a
    16-point coset measured 15). This function is the honest tool for
    coset domains, and doubles as the advisor's independent
    small-domain oracle measurement."""
    n = len(values)
    if len(points) != n:
        raise ValueError("values and points must have equal length")
    if len(set(points)) != n:
        raise ValueError("domain points must be distinct")
    # Gaussian elimination on the Vandermonde system mod p
    A = [[pow(points[i], k, p) for k in range(n)] + [values[i] % p]
         for i in range(n)]
    for col in range(n):
        pivot = next((r for r in range(col, n) if A[r][col] % p), None)
        if pivot is None:
            continue
        A[col], A[pivot] = A[pivot], A[col]
        inv = pow(A[col][col], p - 2, p)
        A[col] = [(x * inv) % p for x in A[col]]
        for r in range(n):
            if r != col and A[r][col]:
                factor = A[r][col]
                A[r] = [(A[r][k] - factor * A[col][k]) % p
                        for k in range(n + 1)]
    coeffs = [A[i][n] for i in range(n)]
    for k in range(n - 1, -1, -1):
        if coeffs[k] % p:
            return k
    return 0
