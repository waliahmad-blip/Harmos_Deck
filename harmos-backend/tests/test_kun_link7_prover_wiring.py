#!/usr/bin/env python3
"""Option A prover-side wiring tests (2026-12-09).

Tree mode: generate_bound_queries_with_trees builds REAL per-layer
Merkle trees (Link-8, 8-A DS symmetry), publishes compute_merkle_root_ds
roots, and returns REAL authentication paths — closing the seam the old
integration test only gestured at. Stand-in mode (no layer_leaves) is
demoted to test-only scaffolding by the provenance comment.

World construction note: the scaffold's folding check requires
leaf_values[j+1] == fold(leaf_values[j]) at the FS-derived indices; the
test world's layer 0 is pair-duplicated so the fold relation holds for
ANY index (general fold semantics = a recorded Link-7 design note)."""

import sys
import os
import hashlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import harmos.lib.kun.fri_query.query_binding as qb
from harmos.lib.kun.fri_query.query_binding import (
    generate_bound_queries_with_trees,
    generate_query_indices,
    verify_query_consistency,
    create_fri_query_processor,
    _compute_folded_value,
)
from harmos.lib.kun.merkle_auth.path_verification import TreePurpose

DOMAIN = 16
FOLDING = 2


def _tree_fn():
    fn = getattr(qb, "generate_bound_queries_with_trees", None)
    if fn is None:
        raise AttributeError(
            "generate_bound_queries_with_trees not implemented (feature-absent)")
    return fn


def _world():
    """Fold-consistent layers + DS roots + challenges."""
    chal0 = hashlib.sha256(b"chal0").digest()
    layer0 = []
    for k in range(DOMAIN // 2):
        h = hashlib.sha256(b"L0_%d" % k).digest()
        layer0.extend([h, h])          # pair-duplicated: fold chain holds for any idx
    layer1 = [_compute_folded_value(layer0[2 * k], chal0)
              for k in range(DOMAIN // 2)]
    return [layer0, layer1], [chal0, hashlib.sha256(b"filler").digest()]


def test_tree_mode_real_paths_verify():
    gen = _tree_fn()
    ts = hashlib.sha256(b"ts-tree").digest()
    layers, chals = _world()
    batch, ds_roots, auth_paths = gen(
        DOMAIN, 4, FOLDING, ts, layers)

    assert len(batch.queries) == 4
    assert len(ds_roots) == FOLDING
    res = verify_query_consistency(
        batch, ds_roots, chals, transcript_state=ts, auth_paths=auth_paths)
    assert res.is_valid, "real-tree world must verify: %r" % (
        res.failure_reasons,)
    assert res.soundness_achieved == 1.0


def test_tree_mode_end_to_end_process_queries():
    gen = _tree_fn()
    ts = hashlib.sha256(b"ts-e2e").digest()
    layers, chals = _world()
    proc = create_fri_query_processor(
        domain_size=DOMAIN, soundness_parameter=3, folding_steps=FOLDING)

    # Compute DS roots the way a prover would publish them
    from harmos.lib.kun.merkle_auth.path_verification import (
        compute_merkle_root_ds,
    )
    ds_roots = [compute_merkle_root_ds(list(l), TreePurpose.FRI_LAYER)
                for l in layers]

    res = proc.process_queries(ts, ds_roots, chals, layer_leaves=layers)
    assert res.is_valid, "end-to-end tree mode must verify: %r" % (
        res.failure_reasons,)


def test_tree_mode_published_root_mismatch_rejected():
    gen = _tree_fn()
    ts = hashlib.sha256(b"ts-mismatch").digest()
    layers, chals = _world()
    proc = create_fri_query_processor(
        domain_size=DOMAIN, soundness_parameter=2, folding_steps=FOLDING)

    wrong_roots = [hashlib.sha256(b"not-the-root").digest()
                   for _ in range(FOLDING)]
    res = proc.process_queries(ts, wrong_roots, chals, layer_leaves=layers)
    assert not res.is_valid
    assert any("published roots" in r for r in res.failure_reasons), (
        "mismatch must be named: %r" % (res.failure_reasons,))


def test_tree_mode_tampered_layer_detected():
    gen = _tree_fn()
    ts = hashlib.sha256(b"ts-tamper").digest()
    layers, chals = _world()

    batch, ds_roots, _ = gen(DOMAIN, 3, FOLDING, ts, layers)

    # Attacker opens a MODIFIED layer against honest published roots
    tampered0 = list(layers[0])
    tampered0[5] = bytes(b ^ 0xFF for b in tampered0[5])
    from harmos.lib.kun.merkle_auth.path_verification import (
        MerkleTreeProcessor,
    )
    proc = MerkleTreeProcessor(TreePurpose.FRI_LAYER)
    forged_paths = []
    for q in batch.queries:
        per_layer = []
        for j in range(FOLDING):
            layer = tampered0 if j == 0 else layers[1]
            idx_j = q.layer_indices[j]
            ap = proc.generate_authentication_path(
                idx_j, layer[idx_j], layer, ds_roots[j])
            per_layer.append(ap)
        forged_paths.append(per_layer)

    res = verify_query_consistency(
        batch, ds_roots, chals, transcript_state=ts, auth_paths=forged_paths)
    assert not res.is_valid, "tampered-layer openings must be rejected"


def test_tree_mode_layer_validation():
    """v2 contract (production activation): divisibility by f**j + EXACT
    per-layer sizes (domain_size // f**j). Stricter than the former
    power-of-two-only check — a wrong-sized layer is named and rejected."""
    gen = _tree_fn()
    ts = hashlib.sha256(b"ts-validate").digest()
    layers, _ = _world()

    # Layer-size mismatch: 6 leaves where 12 are required at layer 0
    try:
        gen(12, 2, FOLDING, ts, [l[:6] for l in layers])
    except ValueError as e:
        assert "layer 0" in str(e) and "leaves" in str(e)
    else:
        raise AssertionError("wrong layer size must raise")

    # Wrong layer COUNT
    try:
        gen(16, 2, FOLDING, ts, layers[:1])
    except ValueError as e:
        assert "folding_steps" in str(e)
    else:
        raise AssertionError("wrong layer count must raise")

    # fold_factor validation
    try:
        generate_bound_queries_with_trees(
            16, 2, FOLDING, ts, layers, fold_factor=1)
    except ValueError as e:
        assert "fold_factor" in str(e)
    else:
        raise AssertionError("fold_factor < 2 must raise")

    # Non-divisible domain: 10 not divisible by 2**2 at layer 2
    try:
        gen(10, 2, 2, ts, [l[:10] for l in layers])
    except ValueError as e:
        assert "divisible" in str(e) or "layer" in str(e)
    else:
        raise AssertionError("non-divisible domain must raise")


def test_stand_in_mode_unchanged_and_deterministic():
    ts = hashlib.sha256(b"ts-legacy").digest()
    b1 = generate_query_indices(DOMAIN, 3, FOLDING, ts)
    b2 = generate_query_indices(DOMAIN, 3, FOLDING, ts)
    assert b1 == b2, "stand-in mode must remain deterministic"
    for q in b1.queries:
        assert len(q.merkle_paths) == FOLDING
        assert len(q.leaf_values) == FOLDING
