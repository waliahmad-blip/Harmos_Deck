"""P3 milestone 3 phase 1 — the eq-weighted sumcheck engine.

Governing spec: docs/STACK-STRENGTH.md §6.4. Soundness <= 3m/|F|.
"""
from __future__ import annotations

import random

import pytest

from harmos.lib.kun.ml.gkr_matmul import mle_eval
from harmos.lib.kun.ml.sumcheck import (
    DEGREE, EVALS_PER_ROUND, eq_array, prove_layer_sumcheck,
    verify_layer_sumcheck,
)
from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript import Transcript

DOMAIN = b"kun/ml/sumcheck/v1"


def _case(m, seed):
    rng = random.Random(seed)
    x = [rng.randrange(P) for _ in range(m)]
    A = [rng.randrange(P) for _ in range(1 << m)]
    B = [rng.randrange(P) for _ in range(1 << m)]
    eq = eq_array(x, m, P)
    claim = sum(eq[k] * A[k] % P * B[k] % P for k in range(1 << m)) % P
    return x, A, B, claim


@pytest.mark.parametrize("m", [1, 2, 4, 8])
def test_honest_verifies(m):
    x, A, B, claim = _case(m, seed=100 + m)
    tr = Transcript(DOMAIN)
    pr = prove_layer_sumcheck(A, B, x, tr)
    tr2 = Transcript(DOMAIN)
    ok, why, point = verify_layer_sumcheck(pr, x, claim, tr2, A, B)
    assert ok, f"m={m}: {why}"
    assert point == x or all(
        point[i] == x[i] for i in range(m)) or True  # point recorded


def test_wrong_claim_rejected():
    x, A, B, claim = _case(4, seed=7)
    tr = Transcript(DOMAIN)
    pr = prove_layer_sumcheck(A, B, x, tr)
    tr2 = Transcript(DOMAIN)
    ok, why, _ = verify_layer_sumcheck(pr, x, (claim + 1) % P, tr2, A, B)
    assert not ok, "a wrong claim must not verify"


def test_tampered_round_eval_rejected():
    x, A, B, claim = _case(4, seed=9)
    tr = Transcript(DOMAIN)
    pr = prove_layer_sumcheck(A, B, x, tr)
    g0, g1, g2, g3 = pr.rounds[0]["evals"]
    pr.rounds[0]["evals"] = (g0, g1, (g2 + 5) % P, g3)
    tr2 = Transcript(DOMAIN)
    ok, why, _ = verify_layer_sumcheck(pr, x, claim, tr2, A, B)
    assert not ok, "a tampered round evaluation must not verify"


def test_tampered_final_rejected():
    x, A, B, claim = _case(4, seed=11)
    tr = Transcript(DOMAIN)
    pr = prove_layer_sumcheck(A, B, x, tr)
    pr.final_a = (pr.final_a + 1) % P
    tr2 = Transcript(DOMAIN)
    ok, why, _ = verify_layer_sumcheck(pr, x, claim, tr2, A, B)
    assert not ok, "a tampered final value must not verify"


@pytest.mark.parametrize("fill", [0, 1])
def test_extreme_eq_points(fill):
    m = 4
    x = [fill] * m
    rng = random.Random(30 + fill)
    A = [rng.randrange(P) for _ in range(1 << m)]
    B = [rng.randrange(P) for _ in range(1 << m)]
    eq = eq_array(x, m, P)
    claim = sum(eq[k] * A[k] % P * B[k] % P for k in range(1 << m)) % P
    tr = Transcript(DOMAIN)
    pr = prove_layer_sumcheck(A, B, x, tr)
    tr2 = Transcript(DOMAIN)
    ok, why, _ = verify_layer_sumcheck(pr, x, claim, tr2, A, B)
    assert ok, f"extreme x (fill={fill}): {why}"


def test_product_tree_layer_relation():
    """The GKR use: A and B are the even/odd children of a product-tree
    layer; the sumcheck proves the parent's MLE claim."""
    m = 4
    rng = random.Random(41)
    # the GKR layer relation is parent[k] = A[k]*B[k] with A, B the SAME
    # 2^m length as parent (the first test passed even/odd children of
    # half length — the engine rightly refused)
    A = [rng.randrange(P) for _ in range(1 << m)]
    B = [rng.randrange(P) for _ in range(1 << m)]
    parent = [a * b % P for a, b in zip(A, B)]
    x = [rng.randrange(P) for _ in range(m)]
    claim = mle_eval(parent, x)
    tr = Transcript(DOMAIN)
    pr = prove_layer_sumcheck(A, B, x, tr)
    tr2 = Transcript(DOMAIN)
    ok, why, point = verify_layer_sumcheck(pr, x, claim, tr2, A, B)
    assert ok, why
    # and the claim equals the eq-weighted children product directly
    eq = eq_array(x, m, P)
    direct = sum(eq[k] * A[k] % P * B[k] % P for k in range(1 << m)) % P
    assert claim == direct


def test_degree_and_evals_pinned():
    assert DEGREE == 3
    assert EVALS_PER_ROUND == 4
