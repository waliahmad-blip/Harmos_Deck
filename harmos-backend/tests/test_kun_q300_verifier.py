"""KUN-Q300-EXP is allowlisted and has a live verifier (v4 batched path)."""
import copy

from harmos.lib.kun import batched_v4 as V
from harmos.lib.kun import profile_registry as pr
from harmos.lib.kun.statement_kernel import EXACT_EIGENPAIR_V1

M = ((2.0, 0.0), (0.0, 3.0))
PI = {"matrix": M, "eigenvalue": 2.0, "vector": (1.0, 0.0)}


def _q300_proof():
    traces = [[(t + 1) * (i * i % 97) % V.P for i in range(64)] for t in range(2)]
    pr4 = V.batched_prove_v4(traces, n0=64, final_size=8, q=2, fold_factor=2)
    pr4.profile = pr.KUN_Q300_EXP
    return pr4


def test_q300_accepts_a_real_v4_proof():
    r = pr.verify(EXACT_EIGENPAIR_V1, PI, [pr.KUN_Q300_EXP], _q300_proof())
    assert isinstance(r, pr.VerifiedClaim)
    assert r.profile == pr.KUN_Q300_EXP
    assert "512" in r.detail and "F_{FP^34}" in r.detail


def test_q300_rejects_a_tampered_v4_proof():
    proof = _q300_proof()
    _v = proof.queries[0].terminal_values[0]
    # KUN-FL L3: the v4 value type is the full F_{FP^34} element; bump ONE
    # COEFFICIENT so the tamper stays a tamper and stays rejected.
    proof.queries[0].terminal_values[0] = (((_v[0] + 1) % V.P,) + tuple(_v[1:])) if isinstance(_v, (tuple, list)) else ((_v + 1) % V.P)
    r = pr.verify(EXACT_EIGENPAIR_V1, PI, [pr.KUN_Q300_EXP], proof)
    assert isinstance(r, pr.Rejection)
    assert "fold_full_tail" in r.reason


def test_q300_identification_is_not_authorization():
    r = pr.verify(EXACT_EIGENPAIR_V1, PI, [pr.KUN_REF], _q300_proof())
    assert isinstance(r, pr.Rejection)
    assert "does not accept" in r.reason


def test_q300_requires_a_v4_shaped_proof():
    class NotV4:
        profile = pr.KUN_Q300_EXP
    r = pr.verify(EXACT_EIGENPAIR_V1, PI, [pr.KUN_Q300_EXP], NotV4())
    assert isinstance(r, pr.Rejection)
    assert "v4 batched proof" in r.reason
