#!/usr/bin/env python3
"""Merkle-chain convention matrix + tamper battery (2026-12-09).

Encodes the audited convention landscape as executable tests:
- production cluster: batched.merkle_levels == k6_linked_mode.merkle_levels
  (SHA512-prefixed node hash, odd-PROMOTION) — feeds recursion.py outer_roots
- fri.py: SHA256 prefix-separated node hash, power-of-two domain ENFORCED
  in merkle_verify; cuda_fri delegates on CPU (64-BYTE leaf contract) and
  must byte-match fri
- merkle_auth plain utility: bare sha256(left||right), odd rule aligned to
  PROMOTION (was duplicate — changed this milestone, no pin covered odd
  counts); DS tier is the Link-7/8 profile
- documented, intentional differences are asserted AS differences so any
  silent convention drift fails loudly.

Tamper battery: merkle_auth previously had ZERO tamper references; these
tests close that hole."""

import sys
import os
import hashlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from harmos.lib.kun.batched import merkle_levels
from harmos.lib.kun.k6_linked_mode import merkle_levels as k6_levels
from harmos.lib.kun.merkle_auth.path_verification import (
    create_merkle_processor,
    TreePurpose,
    compute_merkle_root,
    compute_merkle_root_ds,
    batch_verify_authentication_paths,
)
from harmos.lib.kun import fri
from harmos.lib.kun import cuda_fri


def _leaves(n, tag=b"M"):
    return [hashlib.sha256(tag + b"_%d" % k).digest() for k in range(n)]


def _leaves64(n, tag=b"M"):
    """64-byte leaves — cuda_fri.merkle_root's documented contract."""
    return [hashlib.sha512(tag + b"_%d" % k).digest() for k in range(n)]


def _ref_promote_root(leaves):
    """Independent reference: bare textbook hash, odd-PROMOTION rule."""
    lvl = list(leaves)
    while len(lvl) > 1:
        nxt = [hashlib.sha256(lvl[i] + lvl[i + 1]).digest()
               for i in range(0, len(lvl) - 1, 2)]
        if len(lvl) % 2 == 1:
            nxt.append(lvl[-1])
        lvl = nxt
    return lvl[0]


# ── Convention matrix ──────────────────────────────────────────────

def test_production_cluster_byte_agreement():
    for n in (2, 5, 8, 9):
        lv = _leaves(n)
        assert merkle_levels(lv)[-1][0] == k6_levels(lv)[-1][0], (
            "batched and k6 must agree byte-for-byte at n=%d" % n)


def test_ma_plain_matches_promotion_reference():
    for n in (2, 5, 8, 9):
        lv = _leaves(n)
        assert compute_merkle_root(lv) == _ref_promote_root(lv), (
            "compute_merkle_root must use odd-PROMOTION at n=%d" % n)


def test_ma_plain_vs_production_difference_is_stable():
    """Bare-textbook vs SHA512-prefixed: roots intentionally differ.
    If this ever becomes equal, one convention changed silently."""
    lv = _leaves(8)
    assert compute_merkle_root(lv) != merkle_levels(lv)[-1][0], (
        "unexpected root equality across documented-different conventions")


def test_fri_pow2_domain_enforced():
    """fri's domain is power-of-two, ENFORCED in merkle_verify's count
    checks. merkle_root/merkle_path are pow2-only builders (they raise on
    odd counts — audited 2026-12-09); the enforcement surface is verify,
    so this test presents valid n=8 artifacts under wrong counts and
    asserts rejection, plus index-out-of-range rejection."""
    lv8 = _leaves64(8)
    r = fri.merkle_root(lv8)
    p = fri.merkle_path(lv8, 3)
    assert fri.merkle_verify(r, lv8[3], 3, p, 8)

    # Wrong count -> path-length check fails -> rejected (the pow2 gate)
    assert not fri.merkle_verify(r, lv8[3], 3, p, 5), (
        "count=5 must be rejected (path length mismatch)")
    assert not fri.merkle_verify(r, lv8[3], 3, p, 16), (
        "count=16 must be rejected (path length mismatch)")
    # Index beyond the domain -> rejected
    assert not fri.merkle_verify(r, lv8[3], 8, p, 8), (
        "index >= count must be rejected")


def test_fri_cuda_cpu_byte_match():
    lv = [fri.leaf_hash(k) for k in range(8)]  # HARMOS-W2304 256-byte leaves (cuda_fri contract)
    assert fri.merkle_root(lv) == cuda_fri.merkle_root(lv), (
        "cuda_fri CPU path must byte-match fri.merkle_root")


def test_edge_cases_single_and_pinned_empty():
    one = _leaves(1)
    assert compute_merkle_root(one) == one[0]
    assert merkle_levels(one)[-1][0] == one[0]
    empty = compute_merkle_root([])
    assert empty == hashlib.sha256(b"empty_tree").digest()


# ── merkle_auth tamper battery (was: zero coverage) ────────────────

def _honest_path(n=8, idx=3):
    proc = create_merkle_processor(TreePurpose.FRI_LAYER)
    lv = _leaves(n)
    root = compute_merkle_root_ds(lv, TreePurpose.FRI_LAYER)
    ap = proc.generate_authentication_path(idx, lv[idx], lv, root)
    return proc, lv, root, ap


def test_tamper_flipped_sibling_rejected():
    proc, lv, root, ap = _honest_path()
    sib = ap.siblings[0]
    flipped = sib._replace(
        hash_value=bytes(b ^ 0xFF for b in sib.hash_value))
    bad = ap._replace(siblings=[flipped] + list(ap.siblings[1:]))
    assert not proc.verify_authentication_path(bad).is_valid


def test_tampered_leaf_value_rejected():
    proc, lv, root, ap = _honest_path()
    bad = ap._replace(leaf_value=bytes(b ^ 0x01 for b in ap.leaf_value))
    assert not proc.verify_authentication_path(bad).is_valid


def test_wrong_published_root_rejected():
    proc, lv, root, ap = _honest_path()
    wrong_root = hashlib.sha256(b"other").digest()
    bad = ap._replace(root_commitment=wrong_root)
    assert not proc.verify_authentication_path(bad).is_valid


def test_path_from_other_leaf_rejected():
    proc, lv, root, ap = _honest_path(idx=3)
    _, _, _, other = _honest_path(idx=5)
    forged = other._replace(leaf_index=3)
    assert not proc.verify_authentication_path(forged).is_valid


def test_generate_rejects_leaf_value_mismatch():
    proc, lv, root, _ = _honest_path()
    try:
        proc.generate_authentication_path(3, b"not-the-leaf", lv, root)
    except ValueError:
        pass
    else:
        raise AssertionError("leaf-value mismatch must raise")


def test_batch_verify_mixed_honest_tampered():
    proc = create_merkle_processor(TreePurpose.FRI_LAYER)
    lv = _leaves(8)
    root = compute_merkle_root_ds(lv, TreePurpose.FRI_LAYER)
    paths = [proc.generate_authentication_path(i, lv[i], lv, root)
             for i in range(8)]
    sib = paths[2].siblings[0]
    flipped = sib._replace(
        hash_value=bytes(b ^ 0xFF for b in sib.hash_value))
    paths[2] = paths[2]._replace(
        siblings=[flipped] + list(paths[2].siblings[1:]))
    results = batch_verify_authentication_paths(paths)
    assert len(results) == 8
    honest_ok = all(results[i].is_valid for i in range(8) if i != 2)
    tampered_bad = not results[2].is_valid
    assert honest_ok and tampered_bad, (
        "batch must accept all honest and reject exactly the tampered: %r"
        % [(r.is_valid, r.failure_reason) for r in results])
