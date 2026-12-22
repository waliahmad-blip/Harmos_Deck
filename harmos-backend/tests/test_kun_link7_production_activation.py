# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
#!/usr/bin/env python3
"""Link-7 production activation tests (2026-12-09).

The prover obligation is discharged: real batched_prove output flows
through Link-7 tree mode end-to-end. The layer data is the production
val_levels chain (rho-weighted combined trace, repeatedly _fold-ed with
the production per-round alphas), byte-encoded via the production _enc.
The fold check runs the PRODUCTION _fold — not the scaffold sha256 fold.

Every expectation is computed from the run itself or re-derived from the
production machinery; nothing is asserted from memory."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import harmos.lib.kun.batched as kb
from harmos.lib.kun.batched import _enc, _fold, _challenge
from harmos.lib.kun.fri_query.query_binding import (
    generate_bound_queries_with_trees,
    verify_query_consistency,
    create_fri_query_processor,
)
from harmos.lib.kun.merkle_auth.path_verification import (
    compute_merkle_root_ds, TreePurpose,
)

N0 = 64
FINAL_SIZE = 8
F = 2
TRACES = [[(t + 1) * (i * i + 7) % kb.P for i in range(N0)] for t in range(4)]


def _real_world():
    """Real proof + production val_levels chain + production fold_fn."""
    pr = kb.batched_prove_v3(traces=TRACES, n0=N0, final_size=FINAL_SIZE,
                          q=4, fold_factor=F)
    T = pr.trace_count
    r = len(pr.queries[0].chain_roots)

    # Production derivations, re-run from source semantics. D3: the proof
    # carries only the final root, so intermediate global roots are
    # reconstructed by re-folding the global combined level.
    rho = _challenge(b"kun/batch/rho", pr.root0)
    assert rho[0] == pr.rho, "rho derivation drifted"
    combined = [kb._combine_ext(rho, [TRACES[t][i] for t in range(T)])
                for i in range(N0)]
    levels = [combined]
    alphas = []
    roots_all = [pr.root0]
    for k in range(r):
        a = _challenge(b"kun/batch/alpha", roots_all[-1], k.to_bytes(4, "big"))
        alphas.append(a)
        levels.append(_fold(levels[-1], a, F))
        stk = kb.merkle_levels([kb._leafk(v) for v in levels[-1]])
        roots_all.append(stk[-1][0])
    assert roots_all[-1] == pr.round_roots[-1], "final root drifted"
    # The production chain must land exactly on the proof's final values
    assert levels[-1] == list(pr.final_values), (
        "val_levels chain reproduction drifted from the real proof")
    # D3: per-query chain reproduction (rho_q) binds each query's qfinal
    for qp in pr.queries:
        rho_q = _challenge(b"kun/batch/rho", pr.root0, qp.idx0.to_bytes(4, "big"))
        cq = [kb._combine_ext(rho_q, [TRACES[t][i] for t in range(T)])
              for i in range(N0)]
        cr = [pr.root0]
        lvl = cq
        prev = None
        for k in range(r):
            prev = lvl
            a = _challenge(b"kun/batch/alpha", cr[-1], k.to_bytes(4, "big"))
            lvl = _fold(lvl, a, F)
            stk = kb.merkle_levels([kb._leafk(v) for v in lvl])
            cr.append(stk[-1][0])
        assert cr[:r] == qp.chain_roots, "per-query chain roots drifted"
        assert prev == list(qp.last_level), "last_level drifted"
        assert lvl == list(qp.terminal_values), "terminal tail drifted"

    layer_leaves = [[_enc(v) for v in lvl] for lvl in levels]

    def fold_fn(group, layer_idx):
        ints = [int.from_bytes(g, "little") for g in group]
        return _enc(_fold(ints, alphas[layer_idx], F)[0])

    return pr, levels, layer_leaves, alphas, fold_fn


def test_production_val_levels_chain_reproduces():
    pr, levels, _, _, _ = _real_world()
    assert len(levels) == len(pr.queries[0].chain_roots) + 1
    assert levels[-1] == list(pr.final_values)


def test_end_to_end_real_proof_through_link7():
    pr, levels, layer_leaves, alphas, fold_fn = _real_world()
    ts = kb._challenge(b"kun/batch/rho", pr.root0)[0].to_bytes(16, "big")
    folding_steps = len(levels)

    batch, ds_roots, auth_paths = generate_bound_queries_with_trees(
        N0, 4, folding_steps, ts, layer_leaves,
        fold_factor=F, fold_fn=fold_fn)
    assert len(batch.queries) == 4
    assert len(ds_roots) == folding_steps

    res = verify_query_consistency(
        batch, ds_roots, [b""] * folding_steps,
        transcript_state=ts, auth_paths=auth_paths, fold_fn=fold_fn)
    assert res.is_valid, "real-proof world must verify: %r" % (
        res.failure_reasons,)
    assert res.soundness_achieved == 1.0


def test_end_to_end_via_processor():
    pr, levels, layer_leaves, alphas, fold_fn = _real_world()
    _a0 = kb._challenge(b"kun/batch/alpha", pr.root0, b"\x00" * 4)
    ts = b"".join(int(c).to_bytes(16, "big") for c in _a0)
    folding_steps = len(levels)
    ds_roots = [compute_merkle_root_ds(list(l), TreePurpose.FRI_LAYER)
                for l in layer_leaves]

    proc = create_fri_query_processor(
        domain_size=N0, soundness_parameter=4, folding_steps=folding_steps)
    res = proc.process_queries(
        ts, ds_roots, [b""] * folding_steps,
        layer_leaves=layer_leaves, fold_factor=F, fold_fn=fold_fn)
    assert res.is_valid, "processor tree mode must verify: %r" % (
        res.failure_reasons,)


def test_group_fold_tamper_rejected():
    pr, levels, layer_leaves, alphas, fold_fn = _real_world()
    ts = kb._challenge(b"kun/batch/rho", pr.root0)[0].to_bytes(16, "big")
    folding_steps = len(levels)

    batch, ds_roots, auth_paths = generate_bound_queries_with_trees(
        N0, 3, folding_steps, ts, layer_leaves,
        fold_factor=F, fold_fn=fold_fn)

    # Tamper ONE group byte on query 0, layer 0 — the fold must mismatch
    tampered = [list(q.fold_groups) for q in batch.queries]
    g = tampered[0][0]
    g[0] = bytes(b ^ 0x01 for b in g[0])
    from harmos.lib.kun.fri_query.query_binding import QueryIndex
    doctored = QueryIndex(
        index=batch.queries[0].index,
        layer_indices=batch.queries[0].layer_indices,
        merkle_paths=batch.queries[0].merkle_paths,
        leaf_values=batch.queries[0].leaf_values,
        challenge_binding=batch.queries[0].challenge_binding,
        fold_groups=tampered[0],
    )
    from harmos.lib.kun.fri_query.query_binding import QueryBatch
    qb = QueryBatch(queries=[doctored] + list(batch.queries[1:]),
                    soundness_parameter=3, domain_size=N0,
                    folding_steps=folding_steps)
    res = verify_query_consistency(
        qb, ds_roots, [b""] * folding_steps,
        transcript_state=ts, auth_paths=auth_paths, fold_fn=fold_fn)
    assert not res.is_valid, "tampered group must be rejected"
    assert any("Group fold failed" in r for r in res.failure_reasons), (
        "rejection must name the group-fold check: %r" % (
            res.failure_reasons,))


def test_fold_factor_4_generalization():
    """f-ary geometry beyond f=2: hand-built world using the production
    _fold at f=4 (16 -> 4 -> 1)."""
    f = 4
    a0, a1 = 5, 7
    level0 = [_enc((i * i + 3) % kb.P) for i in range(16)]
    l1 = _fold([int.from_bytes(x, "little") for x in level0], a0, f)
    level1 = [_enc(v) for v in l1]
    l2 = _fold(l1, a1, f)
    level2 = [_enc(v) for v in l2]
    layers = [level0, level1, level2]

    def fold_fn(group, j):
        ints = [int.from_bytes(g, "little") for g in group]
        return _enc(_fold(ints, (a0, a1)[j], f)[0])

    ts = b"f4-activation-ts"
    batch, ds_roots, auth_paths = generate_bound_queries_with_trees(
        16, 2, 3, ts, layers, fold_factor=f, fold_fn=fold_fn)
    for q in batch.queries:
        assert q.layer_indices == [q.index, q.index // 4, q.index // 16]
        assert len(q.fold_groups) == 2
        assert len(q.fold_groups[0]) == 4

    res = verify_query_consistency(
        batch, ds_roots, [b""] * 3,
        transcript_state=ts, auth_paths=auth_paths, fold_fn=fold_fn)
    assert res.is_valid, "f=4 world must verify: %r" % (res.failure_reasons,)


def test_fold_factor_validation():
    layers = [[b"x"]]  # deliberately wrong shape
    try:
        generate_bound_queries_with_trees(
            16, 1, 3, b"ts", layers, fold_factor=1)
    except ValueError as e:
        assert "fold_factor" in str(e)
    else:
        raise AssertionError("fold_factor < 2 must raise")
