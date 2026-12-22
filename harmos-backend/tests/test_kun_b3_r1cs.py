# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
"""B3-M4 — fold-chain R1CS: pinned counts, real-proof witness, tamper, differential."""
from __future__ import annotations

import subprocess
from pathlib import Path

from harmos.lib.kun import batched as kb
from harmos.lib.kun import batched_r1cs as br

BACKEND = Path(__file__).resolve().parents[1]
RUST_BIN = BACKEND.parent / "harmos-kun-rs" / "target" / "debug" / "kun_b3r1cs_diff"


def _alphas(pr):
    r = len(pr.queries[0].chain_roots)
    roots = [pr.root0] + [pr.root0] * (r - 1)
    return [
        kb._challenge(b"kun/batch/alpha", roots[k], k.to_bytes(4, "big"))
        for k in range(r)
    ]


def test_counts_pinned_4_4_2():
    _L, cs = br.build_cs(4, 4, 2)
    # R2: F_{p^11} repin — pt/cb/pf/fd stride 11, rhopow/apow 11-coeff
    # generic reduction rows, layout alpha=rho+11=12 (no rho/alpha overlap).
    assert br.counts(cs) == (1353, 200, 1553)


def test_counts_pinned_4_2_4():
    _L, cs = br.build_cs(4, 2, 4)
    assert br.counts(cs) == (1023, 202, 1225)


def test_real_proof_witness_satisfies_fold4():
    pr = kb.batched_prove_v3(
        [[(i * 37 + tr * 11) % kb.P for i in range(256)] for tr in range(4)],
        fold_factor=4,
    )
    alphas = _alphas(pr)
    for qp in pr.queries:
        L, w = br.witness_from_query(pr, qp, alphas)
        _L2, cs = br.build_cs(pr.trace_count, pr.fold_factor, len(pr.queries[0].chain_roots))
        assert br.satisfy(L, cs, w), f"query idx0={qp.idx0} unsatisfied"


def test_real_proof_witness_satisfies_fold2():
    pr = kb.batched_prove_v3(
        [[(i * 37 + tr * 11) % kb.P for i in range(256)] for tr in range(4)],
        fold_factor=2,
    )
    alphas = _alphas(pr)
    L, w = br.witness_from_query(pr, pr.queries[0], alphas)
    _L2, cs = br.build_cs(pr.trace_count, pr.fold_factor, len(pr.queries[0].chain_roots))
    assert br.satisfy(L, cs, w)


def test_tampered_nextval_rejected():
    pr = kb.batched_prove_v3(
        [[(i * 37 + tr * 11) % kb.P for i in range(256)] for tr in range(4)],
        fold_factor=4,
    )
    alphas = _alphas(pr)
    L, w = br.witness_from_query(pr, pr.queries[0], alphas)
    _L2, cs = br.build_cs(pr.trace_count, pr.fold_factor, len(pr.queries[0].chain_roots))
    w[L.base_nv] ^= 1
    assert not br.satisfy(L, cs, w)


def test_structural_fingerprint_deterministic():
    assert br.structural_fingerprint(4, 4, 2) == br.structural_fingerprint(4, 4, 2)
    assert br.structural_fingerprint(4, 4, 2) != br.structural_fingerprint(4, 2, 4)


def test_differential_rust_cli():
    assert RUST_BIN.exists(), f"build missing: {RUST_BIN}"
    for t, f, r in ((4, 4, 2), (4, 2, 4)):
        out = subprocess.run(
            [str(RUST_BIN)], input=f"{t} {f} {r}\n",
            capture_output=True, text=True, timeout=120,
        )
        assert out.returncode == 0, out.stderr
        _L, cs = br.build_cs(t, f, r)
        quad, lin, total = br.counts(cs)
        _lay, w = br.synth_witness(t, f, r)
        L2 = br.make_layout(t, f, r)
        expected = (
            f"quad={quad} lin={lin} total={total} "
            f"sat={1 if br.satisfy(L2, cs, w) else 0} "
            f"hash={br.structural_fingerprint(t, f, r)}"
        )
        assert out.stdout.strip() == expected, f"({t},{f},{r}): {out.stdout.strip()!r} != {expected!r}"
