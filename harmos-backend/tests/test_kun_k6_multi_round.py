"""K6 multi-round chain tests (turn 30).

The advisor's next K6 step: the full 256->16 fold chain with
TERMINAL-CONSTANT ENFORCEMENT — the check the degree gate found missing
from REF's batched_verify. Fixtures at the k_0=16 boundary: degree 15
(last honest, folds to constant) vs degree 16 (first violator, folds to
linear — caught ONLY by the terminal check).
"""
import importlib.util
import random
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _load():
    p = (BACKEND / "src" / "harmos" / "lib" / "kun" /
         "k6_low_degree_fixture.py")
    spec = importlib.util.spec_from_file_location("k6mr", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6mr"] = M
    spec.loader.exec_module(M)
    return M


def _chain():
    M = _load()
    return M.MultiRoundChain(generator=pow(3, (M.KOALABEAR_P - 1) // 256, M.KOALABEAR_P),
                             offset=5, size_exp=8, rounds=4)


def _eval_poly(coeffs, xs, p):
    return [sum(c * pow(x, k, p) for k, c in enumerate(coeffs)) % p for x in xs]


def test_chain_geometry_halves():
    chain = _chain()
    assert chain.geometry() == [256, 128, 64, 32, 16]


def test_honest_degree15_folds_to_constant_terminal():
    M = _load()
    chain = _chain()
    rng = random.Random(20261208)
    coeffs = [rng.randrange(1, M.KOALABEAR_P) for _ in range(16)]
    vals = _eval_poly(coeffs, chain.domains[0].points, M.KOALABEAR_P)
    levels = chain.fold_full(vals)
    ok, why = chain.verify_chain(levels)
    assert ok, why
    assert len(set(levels[4])) == 1, "degree-15 terminal must be CONSTANT"
    assert M.poly_degree_of_sequence(levels[4]) == 0


def test_degree16_violation_caught_by_terminal_check():
    M = _load()
    chain = _chain()
    rng = random.Random(20261208)
    coeffs = [rng.randrange(1, M.KOALABEAR_P) for _ in range(17)]
    vals = _eval_poly(coeffs, chain.domains[0].points, M.KOALABEAR_P)
    levels = chain.fold_full(vals)
    # the fold chain is SELF-CONSISTENT without the terminal check...
    ok_no_term, _ = chain.verify_chain(levels, enforce_terminal_constant=False)
    assert ok_no_term, "honest folds of a degree-16 poly must be fold-consistent"
    # ...and the terminal-constant check is what catches the violation:
    ok, why = chain.verify_chain(levels)
    assert not ok and why == "terminal_not_constant", (
        "the terminal check must be the sole degree enforcement at k_0=16")
    assert len(set(levels[4])) > 1, "degree-16 terminal must be NON-constant"


def test_tampered_fold_detected():
    M = _load()
    chain = _chain()
    rng = random.Random(20261208)
    coeffs = [rng.randrange(1, M.KOALABEAR_P) for _ in range(16)]
    vals = _eval_poly(coeffs, chain.domains[0].points, M.KOALABEAR_P)
    levels = chain.fold_full(vals)
    levels[1][3] = (levels[1][3] + 1) % M.KOALABEAR_P
    ok, why = chain.verify_chain(levels)
    assert not ok and why.startswith("fold0_"), (
        "a tampered mid-level value must break fold consistency")


def test_wrong_level_count_rejected():
    M = _load()
    chain = _chain()
    levels = chain.fold_full([1] * 256)
    ok, why = chain.verify_chain(levels[:-1])
    assert not ok and why == "levels_len"


def test_full_opening_reference_mode_property():
    # The advisor's D2 improvement: this fixture IS the full-opening
    # reference mode — it checks ALL evaluations directly (no sampling),
    # giving the sampled verifier a mathematical reference independent of
    # its own fold implementation. Assert the property: the reference
    # verdict agrees with itself across a re-run (determinism).
    M = _load()
    chain = _chain()
    vals = [(i * i + 3) % M.KOALABEAR_P for i in range(256)]
    l1 = chain.fold_full(vals)
    l2 = chain.fold_full(vals)
    assert l1 == l2
    ok1, _ = chain.verify_chain(l1)
    ok2, _ = chain.verify_chain(l2)
    assert ok1 == ok2

def test_domain_interpolated_degree_is_the_honest_tool():
    # Turn-30d: finite differences misreport degree on coset domains
    # (index-interpolant artifact). The domain-interpolated counter is
    # the honest tool: X on a coset measures 1, not 15.
    M = _load()
    P = M.KOALABEAR_P
    dom = M.CosetDomain(4, pow(3, (P - 1) // 16, P), 5)
    xs = dom.points
    assert M.poly_degree_on_domain([9] * 16, xs) == 0
    assert M.poly_degree_on_domain(list(xs), xs) == 1
    assert M.poly_degree_on_domain([(x * x) % P for x in xs], xs) == 2


def test_degree16_true_terminal_degree_is_one():
    # The honest k-boundary assertion: degree-16 folds to a terminal of
    # TRUE degree 1 (domain-interpolated), non-constant — caught by the
    # terminal-constant check.
    M = _load()
    import random
    chain = _chain()
    rng = random.Random(20261208)
    coeffs = [rng.randrange(1, M.KOALABEAR_P) for _ in range(17)]
    vals = _eval_poly(coeffs, chain.domains[0].points, M.KOALABEAR_P)
    levels = chain.fold_full(vals)
    child_pts = chain.domains[4].points
    td = M.poly_degree_on_domain(levels[4], child_pts)
    assert td == 1, f"true terminal degree: {td}"
    ok, why = chain.verify_chain(levels)
    assert not ok and why == "terminal_not_constant"
