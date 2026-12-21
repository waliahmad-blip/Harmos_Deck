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


def test_evaluation_domain_is_power_of_two():
    """#1 evaluation_domain_is_power_of_two.

    The evaluation domain is a power-of-two subgroup of FP*: pin the size at
    config level, refuse a non-power-of-two, and verify the subgroup
    structure on the real fri.domain.
    """
    import pytest
    from harmos.lib.kun.raw_config import RawFriConfig, HARMOS_FP

    cfg = RawFriConfig(domain_size=256, degree_bound=16, blowup=16, num_queries=51)
    assert cfg.domain_size & (cfg.domain_size - 1) == 0       # power of two
    assert cfg.domain_size <= (1 << cfg.two_adicity)         # within 2^30
    with pytest.raises(ValueError):
        RawFriConfig(domain_size=192, degree_bound=16, blowup=2, num_queries=51)

    for n in (16, 64, 256):
        assert (HARMOS_FP - 1) % n == 0                       # n divides FP-1
        dom = F.domain(n)
        assert len(dom) == n
        assert len(set(dom)) == n                             # distinct
        g = pow(dom[0], n, HARMOS_FP)
        assert all(pow(x, n, HARMOS_FP) == g for x in dom)    # subgroup/coset
        assert all((dom[j + n // 2] + dom[j]) % HARMOS_FP == 0
                   for j in range(n // 2))                    # antipodal pairs
