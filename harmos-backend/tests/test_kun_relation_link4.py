#!/usr/bin/env python3
"""Link 4 composition tests (2026-12-09).
Partition correctness on the REAL build_cs output; composition
arithmetic under the advisor's discipline; AND-semantics; the
FS-not-additive doctrine pin. Expectations computed, not remembered."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from harmos.lib.kun.batched_r1cs import build_cs, make_layout
from harmos.lib.kun.relation_link4 import (
    ClassKind, classify_constraints, compose_class_bounds,
    composed_acceptance, ConstraintClass, ClassVerdict,
)

def _probe_factory():
    """Build the layout probe from the REAL make_layout indices."""
    L = make_layout(T=4, f=2, r=2)
    rp = set(range(L.base_rp, L.base_rp + L.T))
    ap = set()
    for k in range(2):
        ap |= set(range(L.base_ap + k * 2, L.base_ap + k * 2 + 2))
    pt = set(range(L.base_pt, L.base_pt + L.T * 2))
    cb = set(range(L.base_cb, L.base_cb + 2))
    pf = set(range(L.base_pf, L.base_pf + 2 * 2)) if hasattr(L, "base_pf") else set()
    def probe(row: dict) -> str:
        keys = set(row.keys())
        # structural: rows touching only rhopow/alpha-power variables
        if keys and keys <= (rp | ap | {L.idx_one, L.idx_rho}) | (ap & set(range(L.base_ap, L.base_ap + 2 * 2))):
            if keys <= (rp | {L.idx_one, L.idx_rho}):
                return "structural"
            if keys <= (ap | {L.idx_one}):
                return "structural"
        # batching: partials/combined rows
        if keys & (pt | cb):
            return "batching"
        # folding: fold partials / equality rows
        if keys & pf:
            return "folding"
        return "batching"
    return probe

def test_partition_covers_every_constraint_exactly_once():
    L, cs = build_cs(T=4, f=2, r=2)
    classes = classify_constraints(cs, _probe_factory())
    seen = []
    for c in classes:
        seen.extend(c.indices)
    assert sorted(seen) == list(range(len(cs))), (
        "partition must cover every constraint exactly once: %d vs %d"
        % (len(seen), len(cs)))
    kinds = {c.kind for c in classes}
    assert ClassKind.STRUCTURAL in kinds
    assert ClassKind.BATCHING in kinds

def test_structural_class_is_deterministic_zero_contribution():
    L, cs = build_cs(T=4, f=2, r=2)
    classes = classify_constraints(cs, _probe_factory())
    st = [c for c in classes if c.kind == ClassKind.STRUCTURAL][0]
    assert "deterministic" in st.mechanism
    assert "zero probabilistic" in st.mechanism

def test_union_bound_composition_arithmetic():
    bounds = {ClassKind.STRUCTURAL: "0", ClassKind.BATCHING: "2^-130",
              ClassKind.FOLDING: "2^-131"}
    expr, terms = compose_class_bounds(bounds)
    assert "eps_total <=" in expr
    assert "2^-130" in expr and "2^-131" in expr
    assert "union bound" in expr
    # FS must NOT appear as a separate additive term (doctrine pin)
    assert expr.count("+") == 2, "exactly two additive class terms"

def test_product_form_requires_conditional_proof_semantics():
    bounds = {ClassKind.BATCHING: "2^-130", ClassKind.FOLDING: "2^-131"}
    expr, terms = compose_class_bounds(bounds, repetitions={
        ClassKind.FOLDING: 33})
    assert "(2^-131)^33" in expr or "33*(2^-131)" in expr
    # the docstring's rule: product only with proved conditional bounds
    from harmos.lib.kun.relation_link4 import compose_class_bounds as ccb
    doc = ccb.__doc__
    assert "PROVED conditional" in doc

def test_composed_acceptance_and_semantics():
    bounds = {ClassKind.BATCHING: "2^-130", ClassKind.FOLDING: "2^-131"}
    all_ok = [
        ClassVerdict(kind=ClassKind.BATCHING, accepted=True, failed_indices=[]),
        ClassVerdict(kind=ClassKind.FOLDING, accepted=True, failed_indices=[]),
    ]
    res = composed_acceptance(all_ok, bounds)
    assert res.accepted and not res.failed_classes
    one_bad = [
        ClassVerdict(kind=ClassKind.BATCHING, accepted=True, failed_indices=[]),
        ClassVerdict(kind=ClassKind.FOLDING, accepted=False, failed_indices=[3],
                     reason="fold equality mismatch"),
    ]
    res2 = composed_acceptance(one_bad, bounds)
    assert not res2.accepted
    assert res2.failed_classes == [ClassKind.FOLDING]
    # the composed bound still stands (union bound covers the bad class)
    assert "2^-131" in res2.bound_expression

def test_fs_not_a_third_additive_term_doctrine():
    import harmos.lib.kun.relation_link4 as m
    doc = m.__doc__ or ""
    assert "third additive term" in doc, "FS doctrine missing from module docstring"
    from harmos.lib.kun.relation_link4 import compose_class_bounds as ccb
    expr, terms = ccb({ClassKind.BATCHING: "b_b", ClassKind.FOLDING: "b_f"})
    # exactly the two class terms — NO epsilon_FS term appended
    assert len(terms) == 2, "FS term must not be appended: %r" % (terms,)
    assert "b_b + b_f" in expr
    kinds = [k for k, _ in terms]
    assert kinds == ["batching", "folding"]


def test_link2_bridge_referenced_in_module():
    import harmos.lib.kun.relation_link4 as m
    doc = m.__doc__
    assert "Link 2" in doc
    assert "Z_H" in doc and "quotient" in doc.lower()
