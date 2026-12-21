# -*- coding: utf-8 -*-
"""FRI theorem hypothesis closure artifacts (dev/kun/k6_i300_fri_theorem.py).

Each test here is the enforcing artifact for one row of
build_hypothesis_ledger(). A row may only be flipped to VERIFIED_IN_REPO
when its artifact exists and passes.
"""
from __future__ import annotations

import random

from harmos.lib.kun import fri as F


def test_terminal_condition_reaches_declared_terminal_degree():
    """#5 terminal_condition_reaches_declared_terminal_degree.

    Declared terminal degree: 0 (a constant column). A degree < n0 witness
    folded t = log2(n0) times with arity 2 lands on degree < n0 / 2^t < 1,
    so the size-s terminal column (folded_values, section 14) is constant.
    Enforced on the real prover + verifier fold schedule.
    """
    n0, s = 64, 16
    m = s * n0
    t = n0.bit_length() - 1                        # log2(n0) fold rounds
    fold_rounds = m.bit_length() - s.bit_length() + 1
    assert fold_rounds == t + 1                    # t folds + terminal round
    rnd = random.Random(1234)
    for _ in range(4):
        evals = [rnd.randrange(1, F.FP) for _ in range(n0)]
        proof = F.prove_deep(evals, 8, s=s)
        assert len(set(proof.folded_values)) == 1           # degree 0 reached
        assert len(proof.roots) == fold_rounds + 1
        assert F.verify_deep(proof, min_queries=8) is True
