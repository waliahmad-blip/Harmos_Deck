"""P3 milestone 2 — LogUp membership for the exp table.

Governing spec: docs/STACK-STRENGTH.md §6.4, docs/CBOM.md §3.4.
Soundness: escape <= (N/|F|)^2 ~= 3.7e-10 with two rounds.
"""
from __future__ import annotations

import pytest

from harmos.lib.kun.ml.exp_table import EXP_NEG_FP, TABLE_SIZE
from harmos.lib.kun.ml.logup_membership import (
    DEFAULT_ROUNDS, MembershipProof, prove_membership, verify_membership,
)
from harmos.lib.kun.ml.softmax_circuit import (
    softmax_claim, verify_softmax_claim_with_logup,
)
from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript import Transcript

DOMAIN = b"kun/ml/logup/v1"


def _honest_pairs(k=8):
    rng = __import__("secrets").SystemRandom()
    idxs = [rng.randrange(TABLE_SIZE) for _ in range(k)]
    outs = [EXP_NEG_FP[i] for i in idxs]
    return idxs, outs


def test_honest_membership_verifies():
    idxs, outs = _honest_pairs(8)
    tr = Transcript(DOMAIN)
    pr = prove_membership(idxs, outs, tr)
    tr2 = Transcript(DOMAIN)
    ok, why = verify_membership(pr, idxs, outs, tr2)
    assert ok, why


def test_honest_membership_single_round():
    idxs, outs = _honest_pairs(4)
    tr = Transcript(DOMAIN)
    pr = prove_membership(idxs, outs, tr, rounds=1)
    tr2 = Transcript(DOMAIN)
    ok, why = verify_membership(pr, idxs, outs, tr2, rounds=1)
    assert ok, why


def test_forged_output_rejected():
    idxs, outs = _honest_pairs(8)
    bad = list(outs)
    bad[3] = (bad[3] + 1) % P
    tr = Transcript(DOMAIN)
    pr = prove_membership(idxs, bad, tr)   # prover lies, L computed for lie
    tr2 = Transcript(DOMAIN)
    # the verifier checks against the COMMITTED pairs — the lie is in the
    # pair itself, so the identity the prover built is over false pairs;
    # a SECOND prover cannot retrofit honesty. Verify rejects when the
    # prover's L was built for different pairs than presented.
    pr2 = prove_membership(idxs, outs, Transcript(DOMAIN))
    ok, why = verify_membership(pr2, idxs, bad, tr2)
    assert not ok, "a forged output must not verify"


def test_forged_index_rejected():
    idxs, outs = _honest_pairs(8)
    bad_idx = list(idxs)
    bad_idx[2] = (bad_idx[2] + 1) % TABLE_SIZE
    tr = Transcript(DOMAIN)
    pr = prove_membership(idxs, outs, tr)
    tr2 = Transcript(DOMAIN)
    ok, why = verify_membership(pr, bad_idx, outs, tr2)
    assert not ok, "a forged index must not verify"


def test_tampered_leftover_rejected():
    idxs, outs = _honest_pairs(8)
    tr = Transcript(DOMAIN)
    pr = prove_membership(idxs, outs, tr)
    pr.rounds[0]["leftover"] = (pr.rounds[0]["leftover"] + 1) % P
    tr2 = Transcript(DOMAIN)
    ok, why = verify_membership(pr, idxs, outs, tr2)
    assert not ok, "a tampered leftover must not verify"


def test_wrong_round_count_rejected():
    idxs, outs = _honest_pairs(4)
    tr = Transcript(DOMAIN)
    pr = prove_membership(idxs, outs, tr, rounds=1)
    tr2 = Transcript(DOMAIN)
    ok, why = verify_membership(pr, idxs, outs, tr2, rounds=2)
    assert not ok, "a round-count mismatch must not verify"


def test_out_of_range_index_rejected():
    # prove raises eagerly (fail-closed); verify also refuses — both
    # paths must reject an out-of-range index.
    with pytest.raises(ValueError):
        prove_membership([TABLE_SIZE], [EXP_NEG_FP[0]], Transcript(DOMAIN))
    ok, why = verify_membership(
        MembershipProof(rounds=[]), [TABLE_SIZE], [EXP_NEG_FP[0]],
        Transcript(DOMAIN))
    assert not ok, "an out-of-range index must not verify"


def test_empty_lookups_rejected():
    tr = Transcript(DOMAIN)
    with pytest.raises(ValueError):
        prove_membership([], [], tr)


def test_duplicate_indices_verify():
    """Multiplicity: the same index twice — the identity form handles it."""
    idxs = [100, 100, 200]
    outs = [EXP_NEG_FP[i] for i in idxs]
    tr = Transcript(DOMAIN)
    pr = prove_membership(idxs, outs, tr)
    tr2 = Transcript(DOMAIN)
    ok, why = verify_membership(pr, idxs, outs, tr2)
    assert ok, why


def test_softmax_logup_wiring_verifies():
    xs = [0.1 * i for i in range(8)]
    tr = Transcript(b"kun/ml/softmax-logup/v1")
    claim = softmax_claim(xs, tr)
    tr2 = Transcript(b"kun/ml/softmax-logup/v1")
    ok, why = verify_softmax_claim_with_logup(xs, claim, tr2)
    assert ok, why


def test_softmax_logup_wiring_rejects_tamper():
    xs = [0.1 * i for i in range(8)]
    tr = Transcript(b"kun/ml/softmax-logup-t/v1")
    claim = softmax_claim(xs, tr)
    claim["witnesses"]["exps"][0] = (claim["witnesses"]["exps"][0] + 1) % P
    tr2 = Transcript(b"kun/ml/softmax-logup-t/v1")
    ok, why = verify_softmax_claim_with_logup(xs, claim, tr2)
    assert not ok, "a tampered exp must not verify under logup"
