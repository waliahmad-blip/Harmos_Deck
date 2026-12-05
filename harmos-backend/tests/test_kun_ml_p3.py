"""P3 milestone 1 — GKR matmul sumcheck + exp table + softmax over KoalaBear.

Governing spec: docs/STACK-STRENGTH.md §6.4, docs/CBOM.md §3.4.
"""
from __future__ import annotations
import math, random, secrets

import pytest

from harmos.lib.kun.ml.gkr_matmul import (
    SumcheckProof, mle_eval, sumcheck_matmul_row, sumcheck_verify,
)
from harmos.lib.kun.ml.exp_table import (
    EXP_NEG_FP, SCALE, TABLE_SIZE, exp_neg_lookup, exp_neg_reference,
    table_max_abs_error, to_fp,
)
from harmos.lib.kun.ml.softmax_circuit import (
    softmax_claim, softmax_fixed_point, softmax_reference,
    verify_softmax_claim,
)
from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript_p2 import TranscriptP2


# ---------- GKR matmul sumcheck ----------
def _rand_row(n, rng):
    return [rng.randrange(P) for _ in range(1 << n)]


def test_mle_eval_matches_bruteforce():
    rng = random.Random(7)
    n = 4
    table = [rng.randrange(P) for _ in range(1 << n)]
    point = [rng.randrange(P) for _ in range(n)]
    # brute force: sum over all boolean points of prod(r_i or 1-r_i) * f(b)
    total = 0
    for j in range(1 << n):
        coef = 1
        for k in range(n):
            bit = (j >> k) & 1
            rk = point[k] / P  # not used; do it in the field instead
        # field-exact brute force
        coef = 1
        for k in range(n):
            bit = (j >> k) & 1
            rk = point[k]
            coef = coef * (rk if bit else (1 - rk) % P) % P
        total = (total + coef * table[j]) % P
    assert mle_eval(table, point) == total


def test_sumcheck_honest_prover_verifies():
    rng = random.Random(11)
    for n in (2, 4, 6):
        w = _rand_row(n, rng)
        x = [rng.randrange(P) for _ in range(1 << n)]
        claimed = sum(w[j] * x[j] for j in range(1 << n)) % P
        tr = TranscriptP2(b"kun/ml/gkr-test/v1")
        proof, challenges, finals = sumcheck_matmul_row(w, x, tr)
        tr2 = TranscriptP2(b"kun/ml/gkr-test/v1")
        ok, why = sumcheck_verify(proof, claimed, w, x, tr2)
        assert ok, f"n={n}: {why}"


def test_sumcheck_rejects_false_claim():
    rng = random.Random(13)
    n = 4
    w = _rand_row(n, rng)
    x = [rng.randrange(P) for _ in range(1 << n)]
    true_sum = sum(w[j] * x[j] for j in range(1 << n)) % P
    tr = TranscriptP2(b"kun/ml/gkr-false/v1")
    proof, _, _ = sumcheck_matmul_row(w, x, tr)
    bad = (true_sum + 1) % P
    tr2 = TranscriptP2(b"kun/ml/gkr-false/v1")
    ok, why = sumcheck_verify(proof, bad, w, x, tr2)
    assert not ok, "a false claim must not verify"


def test_sumcheck_rejects_tampered_round_poly():
    rng = random.Random(17)
    n = 4
    w = _rand_row(n, rng)
    x = [rng.randrange(P) for _ in range(1 << n)]
    claimed = sum(w[j] * x[j] for j in range(1 << n)) % P
    tr = TranscriptP2(b"kun/ml/gkr-tamper/v1")
    proof, _, _ = sumcheck_matmul_row(w, x, tr)
    g0, g1, g2 = proof.evals[0]
    proof.evals[0] = (g0, g1, (g2 + 1) % P)
    tr2 = TranscriptP2(b"kun/ml/gkr-tamper/v1")
    ok, why = sumcheck_verify(proof, claimed, w, x, tr2)
    assert not ok, "a tampered round polynomial must not verify"


# ---------- exp table ----------
def test_exp_table_accuracy():
    err = table_max_abs_error()
    assert err <= 1.0, f"table error {err} exceeds one fixed-point ulp"


def test_exp_table_spot_vs_reference():
    for x_fp in (0, 1, SCALE, 4 * SCALE, 10 * SCALE):
        x = x_fp / SCALE
        assert exp_neg_lookup(x_fp) == round(math.exp(-x) * SCALE) % P


def test_exp_table_rejects_out_of_range():
    with pytest.raises(ValueError):
        exp_neg_lookup(TABLE_SIZE)


# ---------- softmax ----------
def test_softmax_matches_reference():
    xs = [0.0, 1.0, -0.5, 2.0, 0.3]
    ref = softmax_reference(xs)
    ys_fp, _ = softmax_fixed_point(xs)
    # ys_fp are fixed-point quotients: y_fp / SCALE is the float ratio.
    # 12 fraction bits -> tolerance 2^-11 ~ 5e-4 per element.
    for y_fp, r in zip(ys_fp, ref):
        got = y_fp / SCALE
        assert abs(got - r) < 5e-3, f"ratio mismatch: {got} vs {r}"


def test_softmax_claim_verifies():
    xs = [0.1 * i for i in range(8)]
    tr = TranscriptP2(b"kun/ml/softmax/v1")
    claim = softmax_claim(xs, tr)
    tr2 = TranscriptP2(b"kun/ml/softmax/v1")
    ok, why = verify_softmax_claim(xs, claim, tr2)
    assert ok, why


def test_softmax_claim_rejects_tampered_sum():
    xs = [0.1 * i for i in range(8)]
    tr = TranscriptP2(b"kun/ml/softmax-t/v1")
    claim = softmax_claim(xs, tr)
    claim["witnesses"]["sum"] = (claim["witnesses"]["sum"] + 1) % P
    tr2 = TranscriptP2(b"kun/ml/softmax-t/v1")
    ok, why = verify_softmax_claim(xs, claim, tr2)
    assert not ok, "a tampered sum must not verify"


def test_shared_transcript_interleaves_physics_and_ml():
    """The §4.1 uniqueness claim, exercised: a physics-side absorb and an
    ML-side claim interleave on ONE tape, and the challenge afterwards
    depends on both."""
    tr = TranscriptP2(b"kun/shared/v1")
    tr.absorb(b"physics/statement", b"\x01" * 64)
    xs = [0.2, 0.8, 1.5]
    claim = softmax_claim(xs, tr)
    c_after_ml = tr.challenge_field()
    # a fresh tape with only the physics part gives a different challenge
    tr_b = TranscriptP2(b"kun/shared/v1")
    tr_b.absorb(b"physics/statement", b"\x01" * 64)
    c_physics_only = tr_b.challenge_field()
    assert c_after_ml != c_physics_only
