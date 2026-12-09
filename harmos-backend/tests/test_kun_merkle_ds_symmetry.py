#!/usr/bin/env python3
"""Link-8 generate/verify symmetry tests (founder 8-A ruling, 2026-12-09).

Before the fix, verify_authentication_path applied domain separation at
every level while generate_authentication_path built plain levels — so an
honest path NEVER verified (verify(generate(x)) roundtrip = False, proven
by manual probe). These tests enforce the roundtrip by construction.

compute_merkle_root_ds is imported lazily so that PRE-PATCH this file
collects cleanly and fails at test level (feature-absent RED), never as
an ImportError collection error."""

import sys
import os
import hashlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from harmos.lib.kun.merkle_auth.path_verification import (
    create_merkle_processor,
    TreePurpose,
    compute_merkle_root,
)
import harmos.lib.kun.merkle_auth.path_verification as pv_mod


def _ds_fn():
    fn = getattr(pv_mod, "compute_merkle_root_ds", None)
    if fn is None:
        raise AttributeError(
            "compute_merkle_root_ds not implemented yet (feature-absent)")
    return fn


def _leaves(n):
    return [hashlib.sha256(b"leaf_%d" % k).digest() for k in range(n)]


def test_roundtrip_honest_path_verifies():
    ds = _ds_fn()
    proc = create_merkle_processor(TreePurpose.FRI_LAYER)
    leaves = _leaves(8)
    root = ds(leaves, TreePurpose.FRI_LAYER)
    for idx in range(8):
        ap = proc.generate_authentication_path(idx, leaves[idx], leaves, root)
        res = proc.verify_authentication_path(ap)
        assert res.is_valid, (
            "honest path idx=%d must verify: computed=%s root=%s (%s)"
            % (idx, res.computed_root.hex()[:12], root.hex()[:12],
               res.failure_reason))


def test_tampered_sibling_still_rejected():
    ds = _ds_fn()
    proc = create_merkle_processor(TreePurpose.FRI_LAYER)
    leaves = _leaves(4)
    root = ds(leaves, TreePurpose.FRI_LAYER)
    ap = proc.generate_authentication_path(1, leaves[1], leaves, root)
    sib = ap.siblings[0]
    flipped = sib._replace(
        hash_value=bytes(b ^ 0xFF for b in sib.hash_value))
    bad = ap._replace(siblings=[flipped] + list(ap.siblings[1:]))
    res = proc.verify_authentication_path(bad)
    assert not res.is_valid, "tampered sibling must be rejected"


def test_cross_purpose_roots_differ():
    ds = _ds_fn()
    leaves = _leaves(4)
    r_fri = ds(leaves, TreePurpose.FRI_LAYER)
    r_agg = ds(leaves, TreePurpose.PROOF_AGGREGATION)
    assert r_fri != r_agg, "domain separation must distinguish purposes"


def test_plain_compute_merkle_root_pins_unchanged():
    leaves = _leaves(2)
    expected = hashlib.sha256(leaves[0] + leaves[1]).digest()
    assert compute_merkle_root(leaves) == expected, (
        "plain utility must remain the pinned plain construction")
    single = _leaves(1)
    assert compute_merkle_root(single) == single[0]


def test_batch_verify_all_honest_paths():
    from harmos.lib.kun.merkle_auth.path_verification import (
        batch_verify_authentication_paths,
    )
    ds = _ds_fn()
    proc = create_merkle_processor(TreePurpose.FRI_LAYER)
    leaves = _leaves(8)
    root = ds(leaves, TreePurpose.FRI_LAYER)
    paths = [proc.generate_authentication_path(i, leaves[i], leaves, root)
             for i in range(8)]
    results = batch_verify_authentication_paths(paths)
    assert all(r.is_valid for r in results), (
        "all honest paths must verify in batch: %r"
        % [(r.is_valid, r.failure_reason) for r in results])
