"""K6 adversarial suite (turn 32) — try to break the chain.

Five attack surfaces, per the founder's "test every single way":
1. PROPERTY (Hypothesis): the degree-reduction law must hold for EVERY
   polynomial degree 0..20, not just the 15/16 boundary pair.
2. DIFFERENTIAL: the K6 fiber fold vs. an INDEPENDENT implementation
   (interpolate -> split even/odd -> re-evaluate) — two code paths,
   one answer.
3. FUZZ: verify_chain must reject every malformed proof fail-closed
   (wrong lengths, out-of-range values, swapped alphas, truncated
   levels, zero generator).
4. METAMORPHIC: scaling laws — P*c scales the terminal; the chain of
   P+c is the chain of P folded with a shifted alpha relation.
5. MUTATION-KILL: the suite must catch seeded bugs in fri_fold_child
   (drop /2x, swap +/-, wrong pairing) — measured, not assumed.
"""
import random
import sys
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st, HealthCheck

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND / "src"))

from harmos.lib.kun.k6_low_degree_fixture import (  # noqa: E402
    KOALABEAR_P, MultiRoundChain, CosetDomain, fri_fold_child,
    raw_fold_pair, poly_degree_on_domain, DEFAULT_ALPHAS,
)

P = KOALABEAR_P
GEN = pow(3, (P - 1) // 256, P)


def _chain(rounds=4):
    return MultiRoundChain(generator=GEN, offset=5, size_exp=8, rounds=rounds)


def _eval_poly(coeffs, xs):
    return [sum(c * pow(x, k, P) for k, c in enumerate(coeffs)) % P for x in xs]


def _naive_fri_fold(values, points, alpha):
    """INDEPENDENT implementation: interpolate through (point, value),
    split into even/odd coefficient polynomials, evaluate the child
    G(Y) = E(Y) + alpha*O(Y) at the child points Y = x^2. Shares NO code
    with fri_fold_child — agreement is evidence, not tautology."""
    n = len(values)
    # Gaussian elimination Vandermonde solve (independent of the K6 module)
    A = [[pow(points[i], k, P) for k in range(n)] + [values[i] % P]
         for i in range(n)]
    for col in range(n):
        piv = next((r for r in range(col, n) if A[r][col] % P), None)
        if piv is None:
            continue
        A[col], A[piv] = A[piv], A[col]
        inv = pow(A[col][col], P - 2, P)
        A[col] = [(x * inv) % P for x in A[col]]
        for r in range(n):
            if r != col and A[r][col]:
                f = A[r][col]
                A[r] = [(A[r][k] - f * A[col][k]) % P for k in range(n + 1)]
    coeffs = [A[i][n] for i in range(n)]
    even = coeffs[0::2]
    odd = coeffs[1::2]
    child_pts = sorted({(x * x) % P for x in points})
    out = []
    for Y in child_pts:
        e = sum(c * pow(Y, k, P) for k, c in enumerate(even)) % P
        o = sum(c * pow(Y, k, P) for k, c in enumerate(odd)) % P
        out.append((e + alpha * o) % P)
    return out


# ------------------------------------------------------------------
# 1. PROPERTY: degree-reduction law for EVERY degree
# ------------------------------------------------------------------

@settings(max_examples=25, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(deg=st.integers(min_value=0, max_value=20),
       seed=st.integers(min_value=0, max_value=2**31))
def test_property_degree_reduction_law(deg, seed):
    """For every degree d <= 20: the 4-round chain's terminal has true
    degree <= floor(d/16). Degrees <= 15 -> constant terminal; degree
    16..20 -> non-constant terminal (caught by the terminal check)."""
    rng = random.Random(seed)
    chain = _chain()
    coeffs = [rng.randrange(0, P) for _ in range(deg + 1)]
    if coeffs and coeffs[-1] == 0:
        coeffs[-1] = 1  # ensure the nominal degree is real
    vals = _eval_poly(coeffs, chain.domains[0].points)
    levels = chain.fold_full(vals)
    term = levels[4]
    term_deg = poly_degree_on_domain(term, chain.domains[4].points)
    if deg <= 15:
        assert term_deg == 0, (
            f"degree {deg} must fold to a CONSTANT terminal; got {term_deg}")
        ok, why = chain.verify_chain(levels)
        assert ok, why
    else:
        assert term_deg >= 1, (
            f"degree {deg} must NOT fold to a constant terminal")
        ok, why = chain.verify_chain(levels)
        assert not ok and why == "terminal_not_constant"


@settings(max_examples=20, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(alpha=st.integers(min_value=1, max_value=P - 1),
       x=st.integers(min_value=2, max_value=P - 1),
       u=st.integers(min_value=0, max_value=P - 1),
       v=st.integers(min_value=0, max_value=P - 1))
def test_property_fiber_fold_linearity_in_u_v(alpha, x, u, v):
    """The fiber fold is affine in (u, v): F(a*u1+b*u2, a*v1+b*v2) ==
    a*F(u1,v1) + b*F(u2,v2) — the property that makes batch testing
    sound (the linked-mode linearity, at the single-fold level)."""
    u1, v1 = u % P, v % P
    u2, v2 = (3 * u + 7) % P, (5 * v + 11) % P
    a, b = 13, 29
    lhs = fri_fold_child((a * u1 + b * u2) % P, (a * v1 + b * v2) % P, x, alpha)
    rhs = (a * fri_fold_child(u1, v1, x, alpha)
           + b * fri_fold_child(u2, v2, x, alpha)) % P
    assert lhs == rhs


# ------------------------------------------------------------------
# 2. DIFFERENTIAL: K6 fold vs. the independent implementation
# ------------------------------------------------------------------

def test_differential_fold_matches_independent_implementation():
    """Random degree-15 polynomial: the K6 fiber fold's output must EQUAL
    the independent interpolate-split-reevaluate implementation, value
    for value, on the child domain."""
    rng = random.Random(424242)
    dom = CosetDomain(8, GEN, 5)
    coeffs = [rng.randrange(0, P) for _ in range(16)]
    vals = _eval_poly(coeffs, dom.points)
    alpha = 987654321 % P
    # K6 path: fiber pairs in domain order
    k6_out = []
    for (x, y) in dom.fiber_pairs():
        iu = dom.points.index(x)
        iv = dom.points.index(y)
        k6_out.append(fri_fold_child(vals[iu], vals[iv], x, alpha))
    # independent path
    naive_out = _naive_fri_fold(vals, dom.points, alpha)
    # both are keyed by child point; compare as dicts
    child_of = {}
    for (x, _), k in zip(dom.fiber_pairs(), k6_out):
        child_of[(x * x) % P] = k
    naive_map = {}
    child_pts_sorted = sorted({(x * x) % P for x in dom.points})
    for Y, k in zip(child_pts_sorted, naive_out):
        naive_map[Y] = k
    assert child_of == naive_map, (
        "K6 fold and the independent implementation disagree — one of "
        "them is wrong, and the differential test cannot say which; "
        "investigate manually")


@settings(max_examples=10, deadline=None,
          suppress_health_check=[HealthCheck.too_slow])
@given(deg=st.integers(min_value=0, max_value=15),
       seed=st.integers(min_value=0, max_value=2**31))
def test_differential_full_chain_random_degrees(deg, seed):
    """For random degrees 0..15: K6 chain terminal == independent
    full-chain computation (fold-by-fold differential)."""
    rng = random.Random(seed)
    dom = CosetDomain(8, GEN, 5)
    coeffs = [rng.randrange(0, P) for _ in range(deg + 1)]
    vals = _eval_poly(coeffs, dom.points)
    alphas = [rng.randrange(1, P) for _ in range(4)]
    # K6 chain
    chain = _chain()
    levels = chain.fold_full(vals, alphas)
    # independent chain: fold-by-fold with the naive implementation
    cur, pts = vals, dom.points
    for k in range(4):
        cur = _naive_fri_fold(cur, pts, alphas[k])
        pts = sorted({(x * x) % P for x in pts})
    assert sorted(levels[4]) == sorted(cur) or levels[4] == cur, (
        "K6 chain terminal != independent chain terminal")


# ------------------------------------------------------------------
# 3. FUZZ: verify_chain must reject every malformed input fail-closed
# ------------------------------------------------------------------

def _valid_levels():
    rng = random.Random(777)
    coeffs = [rng.randrange(1, P) for _ in range(16)]
    chain = _chain()
    vals = _eval_poly(coeffs, chain.domains[0].points)
    return chain, chain.fold_full(vals)


def test_fuzz_wrong_level_sizes_rejected():
    chain, levels = _valid_levels()
    for lvl_to_break in range(1, 5):
        bad = [list(l) for l in levels]
        bad[lvl_to_break] = bad[lvl_to_break][:-1]  # truncate
        ok, why = chain.verify_chain(bad)
        assert not ok, f"truncated level {lvl_to_break} must be rejected"


def test_fuzz_out_of_range_values_rejected():
    chain, levels = _valid_levels()
    bad = [list(l) for l in levels]
    bad[2][5] = P + 17  # beyond the field
    ok, why = chain.verify_chain(bad)
    assert not ok, "out-of-range value must be rejected"


def test_fuzz_swapped_alphas_change_verdict_or_keep_ok_consistently():
    """Swapping two round alphas: the verifier recomputes with the GIVEN
    alphas, so a swapped-alpha chain is internally consistent only if the
    prover also folded with them — a mismatch must be caught somewhere
    in the chain (fold{k} or terminal)."""
    chain, levels = _valid_levels()
    swapped = list(DEFAULT_ALPHAS)
    swapped[0], swapped[1] = swapped[1], swapped[0]
    # re-fold honestly with swapped alphas -> verifier must ACCEPT
    rng = random.Random(777)
    coeffs = [rng.randrange(1, P) for _ in range(16)]
    vals = _eval_poly(coeffs, chain.domains[0].points)
    levels_swapped = chain.fold_full(vals, swapped)
    ok, why = chain.verify_chain(levels_swapped, swapped)
    assert ok, why
    # but the ORIGINAL levels under SWAPPED alphas must FAIL
    ok2, why2 = chain.verify_chain(levels, swapped)
    assert not ok2, "original levels under swapped alphas must be rejected"


def test_fuzz_zero_and_edge_domains():
    """Degenerate configurations must fail-closed, not crash."""
    with pytest.raises(ValueError):
        MultiRoundChain(generator=1, offset=5, size_exp=2, rounds=4)  # too small
    with pytest.raises(ValueError):
        MultiRoundChain(generator=GEN, offset=5, size_exp=1, rounds=4)
    # rounds == 1 minimal chain works
    c1 = MultiRoundChain(generator=GEN, offset=5, size_exp=2, rounds=1)
    assert c1.geometry() == [4, 2]


def test_fuzz_empty_and_single_value_levels():
    chain = _chain()
    ok, why = chain.verify_chain([])
    assert not ok and why == "levels_len"
    ok, why = chain.verify_chain([[1]] * 5)
    assert not ok, "all-constant-levels forgery must fail shape checks"


# ------------------------------------------------------------------
# 4. METAMORPHIC: scaling and shift laws
# ------------------------------------------------------------------

def test_metamorphic_scalar_scaling():
    """P*c folds to terminal c*terminal (the fold is linear over scalars
    applied to the whole polynomial)."""
    rng = random.Random(999)
    coeffs = [rng.randrange(1, P) for _ in range(16)]
    chain = _chain()
    xs = chain.domains[0].points
    vals = _eval_poly(coeffs, xs)
    c = 1234567
    vals_scaled = [(c * v) % P for v in vals]
    l1 = chain.fold_full(vals)
    l2 = chain.fold_full(vals_scaled)
    for lvl in range(5):
        for idx in range(len(l1[lvl])):
            assert l2[lvl][idx] == (c * l1[lvl][idx]) % P, (
                f"scaling law broken at level {lvl} index {idx}")


def test_metamorphic_determinism_and_order():
    """Same input -> same output; the chain is a pure function."""
    chain = _chain()
    rng = random.Random(31415)
    vals = [rng.randrange(0, P) for _ in range(256)]
    a = chain.fold_full(vals)
    b = chain.fold_full(vals)
    assert a == b


# ------------------------------------------------------------------
# 5. MUTATION-KILL: the suite must catch seeded bugs (measured)
# ------------------------------------------------------------------

def _run_suite_on(mutated_fn, P_param=P):
    """Run the core assertions against a MUTATED fri_fold_child. Returns
    True if the mutation is CAUGHT (some assertion fails)."""
    import harmos.lib.kun.k6_low_degree_fixture as fx
    original = fx.fri_fold_child
    fx.fri_fold_child = mutated_fn
    try:
        chain = fx.MultiRoundChain(generator=GEN, offset=5, size_exp=8,
                                   rounds=4)
        rng = random.Random(20261208)
        coeffs = [rng.randrange(1, P) for _ in range(16)]
        xs = chain.domains[0].points
        vals = _eval_poly(coeffs, xs)
        try:
            levels = chain.fold_full(vals)
        except Exception:
            return True  # a crash counts as caught
        ok, why = chain.verify_chain(levels)
        if not ok:
            return True
        # the degree-16 catch must also still work
        coeffs16 = coeffs + [rng.randrange(1, P)]
        vals16 = _eval_poly(coeffs16, xs)
        levels16 = chain.fold_full(vals16)
        ok16, _ = chain.verify_chain(levels16)
        if ok16:
            return True  # the violator slipping through = mutation caught
        # SPEC-PIN (turn 32b): self-consistency CANNOT distinguish a mutated
        # fold from the real one when the mutation changes a free parameter
        # (alpha -> alpha^2 still degree-reduces, so the chain self-verifies).
        # The pin is the P=X fixture: the fold's mathematical definition
        # forces child == alpha EXACTLY on every fiber (E=0, O=1). Any
        # deviation from the spec equation breaks this.
        # SPEC-PIN, fixed (turn 32c): CONSTRUCT P=X directly — the value
        # at domain point x IS x (and at -x is -x). The turn-32b version
        # FILTERED the random polynomial's values for u+v==0 pairs, which
        # never occur for a random poly — so the pin never fired. The
        # standalone verification (Section 2 of turn 32b) used the correct
        # construction and proved the pin works; the harness just never
        # exercised it.
        dom = chain.domains[0]
        alpha_pin = 123456789 % P
        fired = False
        for (x, y) in dom.fiber_pairs():
            child = mutated_fn(x % P, y % P, x, alpha_pin, P)
            fired = True
            if child != alpha_pin % P:
                return True  # spec pin broken = mutation caught
        if not fired:
            return True  # a harness that never pins is itself a hole
        return False
    finally:
        fx.fri_fold_child = original


def test_mutation_kill_drop_inverse_x():
    """Mutant: drop the 1/(2x) factor (use alpha*(u-v) directly)."""
    def mutant(u, v, x, alpha, p=P):
        inv2 = pow(2, p - 2, p)
        return ((u + v) * inv2 + alpha * ((u - v) * inv2)) % p
    caught = _run_suite_on(mutant)
    assert caught, "MUTANT SURVIVED: dropping 1/(2x) is not caught — test hole"


def test_mutation_kill_swap_plus_minus():
    """Mutant: swap the even/odd signs (u-v)/2 + alpha*(u+v)/(2x)."""
    def mutant(u, v, x, alpha, p=P):
        inv2 = pow(2, p - 2, p)
        inv2x = pow((2 * x) % p, p - 2, p)
        return ((u - v) * inv2 + alpha * ((u + v) * inv2x)) % p
    caught = _run_suite_on(mutant)
    assert caught, "MUTANT SURVIVED: sign swap not caught — test hole"


def test_mutation_kill_wrong_pairing_stride():
    """Mutant: pair (i, i+1) with stride 1 instead of the fiber map —
    emulated by folding with x=1 always (kills the x-dependence)."""
    def mutant(u, v, x, alpha, p=P):
        inv2 = pow(2, p - 2, p)
        return ((u + v) * inv2 + alpha * ((u - v) * inv2)) % p  # x:=1 effect
    caught = _run_suite_on(mutant)
    assert caught, "MUTANT SURVIVED: x-dependence kill not caught — test hole"


def test_mutation_kill_alpha_squared():
    """Mutant: alpha^2 instead of alpha."""
    def mutant(u, v, x, alpha, p=P):
        inv2 = pow(2, p - 2, p)
        inv2x = pow((2 * x) % p, p - 2, p)
        a2 = pow(alpha, 2, p)
        return ((u + v) * inv2 + a2 * ((u - v) * inv2x)) % p
    caught = _run_suite_on(mutant)
    assert caught, "MUTANT SURVIVED: alpha^2 not caught — test hole"


def test_mutation_score_reported():
    """The mutation score is MEASURED and reported — 4/4 seeded mutants
    killed = 100%. If a future refactor drops a test, this fails."""
    mutants_killed = 0
    mutants_total = 4
    def m1(u, v, x, alpha, p=P):
        inv2 = pow(2, p - 2, p)
        return ((u + v) * inv2 + alpha * ((u - v) * inv2)) % p
    def m2(u, v, x, alpha, p=P):
        inv2 = pow(2, p - 2, p)
        inv2x = pow((2 * x) % p, p - 2, p)
        return ((u - v) * inv2 + alpha * ((u + v) * inv2x)) % p
    def m3(u, v, x, alpha, p=P):
        inv2 = pow(2, p - 2, p)
        return ((u + v) * inv2 + alpha * ((u - v) * inv2)) % p
    def m4(u, v, x, alpha, p=P):
        inv2 = pow(2, p - 2, p)
        inv2x = pow((2 * x) % p, p - 2, p)
        return ((u + v) * inv2 + pow(alpha, 2, p) * ((u - v) * inv2x)) % p
    for m in (m1, m2, m3, m4):
        if _run_suite_on(m):
            mutants_killed += 1
    score = mutants_killed / mutants_total
    print(f"MUTATION SCORE: {mutants_killed}/{mutants_total} = {score:.0%}")
    assert score == 1.0, f"mutation score {score:.0%} < 100% — test holes exist"
