#!/usr/bin/env python3
"""Link-7 real-verification tests (Option B, 2026-12-09).

Real Merkle sibling-walks via merkle_auth (Link 8) and real Fiat-Shamir
challenge-binding recomputation. Feature-absent RED was verified before
the patch (TypeError on the new kwargs); these must stay green after, and
they reject any regression to the pseudo-Merkle concat check or the
length-only binding stub."""

import sys
import os
import hashlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from harmos.lib.kun.fri_query.query_binding import (
    generate_query_indices,
    verify_query_consistency,
    QueryBatch,
    _compute_folded_value,
    _verify_challenge_binding,
)
from harmos.lib.kun.merkle_auth.path_verification import (
    create_merkle_processor,
    TreePurpose,
    compute_merkle_root_ds,
)

DOMAIN = 8
LAYERS = 2


def _build_world(transcript_state, n_queries=3):
    """Build a fully real world: consistent folded layers, real trees,
    real authentication paths bound to the queries' claimed leaves."""
    challenges = [
        hashlib.sha256(b"chal0").digest(),
        hashlib.sha256(b"chal1").digest(),
    ]
    layer0 = [hashlib.sha256(b"L0_%d" % k).digest() for k in range(DOMAIN)]
    layer1 = [_compute_folded_value(l, challenges[0]) for l in layer0]
    layers = [layer0, layer1]
    roots = [compute_merkle_root_ds(layer0, TreePurpose.FRI_LAYER),
               compute_merkle_root_ds(layer1, TreePurpose.FRI_LAYER)]

    batch = generate_query_indices(DOMAIN, n_queries, LAYERS, transcript_state)
    proc = create_merkle_processor(TreePurpose.FRI_LAYER)

    queries = []
    paths_per_query = []
    for q in batch.queries:
        leaves = []
        paths = []
        for j in range(LAYERS):
            # Toy fold preserves domain indexing (layer1[k] = fold(layer0[k])),
            # so every layer indexes with the layer-0 position. The verifier's
            # folding check expects leaf_values[j+1] == fold(leaf_values[j]);
            # index//2 (real FRI halving) would break that pairing in this world.
            li = q.layer_indices[0] % DOMAIN
            leaf = layers[j][li]
            ap = proc.generate_authentication_path(li, leaf, layers[j], roots[j])
            leaves.append(leaf)
            paths.append(ap)
        queries.append(q._replace(leaf_values=leaves))
        paths_per_query.append(paths)

    real_batch = QueryBatch(
        queries=queries,
        soundness_parameter=n_queries,
        domain_size=DOMAIN,
        folding_steps=LAYERS,
    )
    return real_batch, roots, challenges, paths_per_query


def test_real_merkle_walk_honest():
    ts = hashlib.sha256(b"ts-honest").digest()
    batch, roots, chals, paths = _build_world(ts)
    res = verify_query_consistency(
        batch, roots, chals, transcript_state=ts, auth_paths=paths
    )
    assert res.is_valid, "honest real-walk world must verify: %r" % (
        res.failure_reasons,)
    assert res.soundness_achieved == 1.0


def test_real_merkle_tampered_sibling_rejected():
    ts = hashlib.sha256(b"ts-tamper").digest()
    batch, roots, chals, paths = _build_world(ts)

    bad = [list(p) for p in paths]
    sibs = bad[0][0].siblings
    flipped = sibs[0]._replace(
        hash_value=bytes(b ^ 0xFF for b in sibs[0].hash_value)
    )
    bad[0][0] = bad[0][0]._replace(siblings=[flipped] + list(sibs[1:]))

    res = verify_query_consistency(
        batch, roots, chals, transcript_state=ts, auth_paths=bad
    )
    assert not res.is_valid, "tampered sibling must be rejected"
    assert any("Merkle walk failed" in r for r in res.failure_reasons), (
        "failure must name the real-walk check: %r" % (res.failure_reasons,))


def test_challenge_binding_real_recompute():
    ts = hashlib.sha256(b"ts-bind").digest()
    batch = generate_query_indices(64, 1, 1, ts)
    q = batch.queries[0]

    # REAL mode: honest binding passes, tampered binding fails
    assert _verify_challenge_binding(q.challenge_binding, q.index, ts)
    tampered = bytes([q.challenge_binding[0] ^ 0xFF]) + q.challenge_binding[1:]
    assert not _verify_challenge_binding(tampered, q.index, ts)

    # LEGACY mode (no transcript): length sanity, as pinned
    assert _verify_challenge_binding(q.challenge_binding, q.index)

    # End-to-end: tampered binding rejected when transcript_state supplied
    roots = [
        hashlib.sha256(q.merkle_paths[j] + q.leaf_values[j]).digest()
        for j in range(1)
    ]
    qb = QueryBatch(
        queries=[q._replace(challenge_binding=tampered)],
        soundness_parameter=1,
        domain_size=64,
        folding_steps=1,
    )
    res = verify_query_consistency(qb, roots, [b"c0"], transcript_state=ts)
    assert not res.is_valid
    assert any("Challenge binding" in r for r in res.failure_reasons)
