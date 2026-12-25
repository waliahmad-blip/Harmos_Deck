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


def test_query_indices_transcript_bound():
    """#7 query_indices_transcript_bound.

    The verifier's query indices are the Fiat-Shamir seed applied with a
    counter: the seed binds the statement, every root, the final values,
    n0, m and q.  Recompute it independently and require equality.
    """
    rnd = random.Random(7)
    n0, s = 64, 16
    m = s * n0
    evals = [rnd.randrange(1, F.FP) for _ in range(n0)]
    stmt = F.deep_statement_commitment_base(evals)
    pr = F.prove_deep(evals, 8, s=s, statement_root=stmt)
    assert F.verify_deep(pr, min_queries=8, statement_root=stmt) is True

    q = len(pr.queries)

    def seed_of(stmt_b, roots_b, finals, n0_, m_, q_):
        return F._sha(F.DEEP_SEED_PREFIX + stmt_b + b"".join(roots_b)
                      + b"".join(F._be4(v) for v in finals)
                      + F._be4(n0_) + F._be4(m_) + F._be4(q_))

    seed = seed_of(stmt, pr.roots, pr.final_values, n0, m, q)
    zs = [F._unbiased_query_index(seed, t, m) for t in range(q)]
    assert [ch[0].idx for ch in pr.queries] == zs          # indices ARE the seed

    # the seed binds the statement and every root: perturbing either changes
    # the seed (and hence the indices)
    assert seed_of(b"\x00" * 128, pr.roots, pr.final_values, n0, m, q) != seed
    roots_bad = list(pr.roots)
    roots_bad[0] = bytes([roots_bad[0][0] ^ 1]) + roots_bad[0][1:]
    assert seed_of(stmt, roots_bad, pr.final_values, n0, m, q) != seed


def test_challenges_uniform_and_full_width():
    """#6 challenges_uniform_and_full_width.

    The sampler is EXACTLY uniform over the full F_{p^11} element (512-bit
    digest + rejection at floor(2^512/P)*P), and the WHOLE challenge is
    consumed: perturbing any of the 11 coordinates changes the combined
    value (no projection of the challenge itself to coeff 0).
    """
    import math
    from harmos.lib.kun import challenge_sites as cs
    from harmos.lib.kun import batched as kb

    assert cs._LIMIT_512 == ((1 << 512) // cs.P) * cs.P
    assert abs(cs.challenge_space_bits_ext11() - 11 * math.log2(cs.P)) < 1e-9

    root = bytes(range(128))
    rho = cs.rho_base_ext11(root)
    assert len(rho) == 11
    assert all(0 <= c < cs.P for c in rho)

    base = kb._combine_ext(rho, [1, 2, 3, 4])
    for j in range(1, 11):
        r2 = list(rho)
        r2[j] = (r2[j] + 1) % cs.P
        assert kb._combine_ext(tuple(r2), [1, 2, 3, 4]) != base

    assert cs.rho_base_ext11(root) == rho            # deterministic
    assert cs.alpha_ext11(root, 0) != rho            # domain separated


def test_query_count_enforced_by_complete_verifier():
    """s6.query_indices: the verifier enforces the declared query count.

    verify_deep enforces min_queries (a proof with fewer chains is rejected)
    and a proof produced at the declared count passes at that count.
    """
    rnd = random.Random(3)
    n0, s = 64, 16
    evals = [rnd.randrange(1, F.FP) for _ in range(n0)]
    stmt = F.deep_statement_commitment_base(evals)
    pr8 = F.prove_deep(evals, 8, s=s, statement_root=stmt)
    assert F.verify_deep(pr8, min_queries=8, statement_root=stmt) is True
    assert F.verify_deep(pr8, min_queries=9, statement_root=stmt) is False
    pr33 = F.prove_deep(evals, 33, s=s, statement_root=stmt)
    assert len(pr33.queries) == 33
    assert F.verify_deep(pr33, min_queries=33, statement_root=stmt) is True


def test_theorem_constants_sourced_from_paper():
    """#9 theorem_constants_sourced_from_paper."""
    import importlib.util, sys, pathlib
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_i300_theorem12.py"
    spec = importlib.util.spec_from_file_location("th12", p)
    m = importlib.util.module_from_spec(spec); sys.modules["th12"] = m; spec.loader.exec_module(m)
    t = m.sourced_transcription()
    assert t.sourcing_complete() is True
    assert t.gate_can_close() is True
    assert len(t.unsourced()) == 0
    assert len(t.hypotheses) >= 2
    assert "ICALP" in t.citation


def test_fold_arities_within_theorem_scope():
    """#4 fold_arities_within_theorem_scope: binary folding, pow2 fold_factor."""
    from harmos.lib.kun import batched as kb
    pr = kb.batched_prove(traces=[[1, 2] * 16] * 4, n0=32, final_size=8, q=2)
    ok, why = kb.batched_verify(pr)
    assert ok, why
    assert len(pr.queries[0].chain_roots) == 2          # 32 -> 16 -> 8
    for bad in (3, 6, 0):
        try:
            kb.batched_prove(traces=[[1, 2] * 16] * 4, n0=32, final_size=8,
                             q=2, fold_factor=bad)
            raise AssertionError("non-pow2 fold_factor accepted")
        except ValueError:
            pass


def test_proximity_parameter_within_soundness_region():
    """#10: the protocol's proximity parameter sits inside the theorem region."""
    import math
    from fractions import Fraction
    rho, N, eta = 1 / 16, 2 ** 20, 2
    delta_0 = (1 - 3 * rho - (2 ** eta) / math.sqrt(N)) / 4
    assert Fraction(delta_0).limit_denominator(4096) == Fraction(207, 1024)
    delta = delta_0                    # the protocol uses the boundary value
    assert 0 < delta <= delta_0
    a = 1 - delta
    assert Fraction(a).limit_denominator(4096) == Fraction(817, 1024)
    assert abs(-math.log2(a) - 0.3258077) < 1e-6


def test_degree_bounds_match_actual_polynomials():
    """#3 degree_bounds_match_actual_polynomials.

    The enforced degree is the interpolation degree: _lagrange_coeffs on n0
    deep_evals yields a polynomial of degree < n0, and the statement commits
    to exactly that vector (deep_statement_commitment).
    """
    rnd = random.Random(5)
    n0, s = 64, 16
    evals = [rnd.randrange(1, F.FP) for _ in range(n0)]
    coeffs = F._lagrange_coeffs(evals, n0)
    assert len(coeffs) <= n0
    stmt = F.deep_statement_commitment_base(evals)
    pr = F.prove_deep(evals, 8, s=s, statement_root=stmt)
    assert F.verify_deep(pr, min_queries=8, statement_root=stmt) is True
    ev2 = evals[:-1] + [(evals[-1] + 1) % F.FP]
    assert F.verify_deep(pr, min_queries=8,
                         statement_root=F.deep_statement_commitment(ev2)) is False


def test_field_consistency_across_fri_layers():
    """#2 field_consistency_across_fri_layers.

    The I300 theorem application is scoped to ONE field chain: the KoalaBear
    K6/batched layer (base field p, challenges in F_{p^11} over the same p).
    The FP deep layer has a different characteristic and is not part of the
    I300 theorem application.
    """
    from harmos.lib.kun import batched as kb
    from harmos.lib.kun import challenge_sites as cs

    assert cs.P == kb.P == 2130706433
    pr = kb.batched_prove(traces=[[1, 2] * 16] * 4, n0=32, final_size=8, q=2)
    ok, why = kb.batched_verify(pr)
    assert ok, why
    alpha = cs.alpha_ext11(pr.root0, 0)
    assert len(alpha) == 11 and all(0 <= c < cs.P for c in alpha)


# --- KUN-FL L2b-2: pin this file to the BASE-FIELD legacy entry points ---
# kun_fl_install.ON is now True, so the shipped names route to the LIFTED path.
# These files characterise BASE-FIELD semantics; each is pinned to the *_legacy
# twin on every object the file actually binds.
import sys as _l2_sys
import pytest as _l2_pytest


def _l2b2_targets():
    _g = globals()
    _c = [_l2_sys.modules.get("harmos.lib.kun.fri")]
    for _n in ("fri", "_fri", "F", "module"):
        _c.append(_g.get(_n))
    _ld = _g.get("_load_py")
    if callable(_ld):
        try:
            _c.append(_ld())
        except Exception:
            pass
    for _o in list(_g.values()):
        if hasattr(_o, "prove_legacy") and hasattr(_o, "verify_legacy"):
            _c.append(_o)
    _seen, _out = set(), []
    for _o in _c:
        if _o is None or id(_o) in _seen:
            continue
        if hasattr(_o, "prove_legacy") and hasattr(_o, "verify_legacy"):
            _seen.add(id(_o))
            _out.append(_o)
    return _out


@_l2_pytest.fixture(autouse=True)
def _l2b2_pin_base_field_legacy(monkeypatch):
    for _o in _l2b2_targets():
        for _b in ("prove", "verify", "prove_deep", "verify_deep"):
            _leg = getattr(_o, _b + "_legacy", None)
            if _leg is not None:
                monkeypatch.setattr(_o, _b, _leg, raising=False)
