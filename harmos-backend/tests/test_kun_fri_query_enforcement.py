"""Queue item 4 — FRI query-count enforcement regression tests.

Each FRI query contributes log2(blowup) bits of proximity; a verifier that
accepts arbitrary query counts lets a prover collapse the soundness margin.
These tests freeze the gap (pre-fix behavior) and its closure (min_queries).
"""
import dataclasses

from harmos.lib.kun import fri as F
from harmos.lib.kun.fri_config import CURRENT, TARGET


def _honest_proof():
    evals = [i * 7 % 2130706433 for i in range(256)]
    return F.prove(evals, CURRENT.num_queries)


def test_honest_proof_verifies():
    assert F.verify(_honest_proof())


def test_shrunk_proof_rejected_via_fs_binding_even_without_floor():
    pr = _honest_proof()
    shrunk = dataclasses.replace(pr, queries=pr.queries[:1])
    # VERIFIED MECHANISM (tamper probe, turn 5): the query count is
    # Fiat-Shamir-bound — q = len(proof.queries) feeds _query_seed, so any
    # shrink changes the seed and every query index, failing the
    # chain[0].idx check. Implicit enforcement; the explicit min_queries
    # floor below is defense-in-depth, not the primary gate.
    assert not F.verify(shrunk)


def test_min_queries_floor_rejects_shrunk_proof():
    pr = _honest_proof()
    shrunk = dataclasses.replace(pr, queries=pr.queries[:1])
    assert not F.verify(shrunk, min_queries=CURRENT.num_queries)


def test_min_queries_accepts_exact_and_full_counts():
    pr = _honest_proof()
    assert F.verify(pr, min_queries=CURRENT.num_queries)
    exact = dataclasses.replace(pr, queries=pr.queries[:TARGET.num_queries])
    assert F.verify(exact, min_queries=TARGET.num_queries)


def test_target_posture_at_least_current():
    # Ground truth from fri_config (turn 5c): CURRENT and TARGET both run
    # 33 queries; the posture difference lives in the FS/grinding budget.
    # Property names are discovered at runtime so this test never invents
    # an API that does not exist (the soundness_margin lesson is on record).
    import inspect
    props = [n for n, v in inspect.getmembers(type(CURRENT))
             if isinstance(getattr(type(CURRENT), n, None), property)]
    assert TARGET.num_queries >= CURRENT.num_queries
    margin_props = [p for p in props
                    if any(k in p.lower() for k in ("margin", "fs", "security", "bits"))]
    for mp in margin_props:
        tv, cv = getattr(TARGET, mp), getattr(CURRENT, mp)
        if isinstance(tv, (int, float)) and isinstance(cv, (int, float)):
            assert tv >= cv, f"TARGET.{mp}={tv} weaker than CURRENT.{mp}={cv}"
    print("compared margin properties:", margin_props)
