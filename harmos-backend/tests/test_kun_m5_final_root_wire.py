# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
"""M5 — D3 final-root-only wire battery."""
from __future__ import annotations

import copy
import subprocess
from pathlib import Path

import pytest

from harmos.lib.kun import batched as kb

BACKEND = Path(__file__).resolve().parents[1]
RUST_BIN = BACKEND.parent / "harmos-kun-rs" / "target" / "debug" / "kun_batched_diff"
P = kb.P

def _traces(n0=64, seed=11, t=4):
    return [[(i * 7919 + tr * 104729 + seed * 1299709 + i * i) % P
             for i in range(n0)] for tr in range(t)]

def _proof(n0=64, final_size=8, q=5, fold=2, seed=11):
    return kb.batched_prove_v3(traces=_traces(n0=n0, seed=seed),
                            n0=n0, final_size=final_size, q=q,
                            fold_factor=fold)

def _assert_honest(pr):
    ok, why = kb.batched_verify_v3(pr)
    assert ok, why

def _round_root_offset(pr):
    blob = kb.serialize_v3(pr)
    # R4 wire: 5*4 header + root0(128) + rho(16) = 164
    off = 164
    nq = int.from_bytes(blob[off:off + 4], "big")
    off += 4
    assert nq == len(pr.queries)
    for _ in range(nq):
        ncr = int.from_bytes(blob[off:off + 4], "big")
        off += 4
        off += ncr * 128
        nll = int.from_bytes(blob[off:off + 4], "big")
        off += 4 + 4 * nll
        ntv = int.from_bytes(blob[off:off + 4], "big")
        off += 4 + 4 * ntv
    return blob, off

@pytest.mark.parametrize("n0,fs,q,f", [(64, 8, 5, 2), (64, 4, 5, 4), (256, 16, 8, 2)])
def test_honest_proofs_verify_with_final_root_only_wire(n0, fs, q, f):
    pr = _proof(n0=n0, final_size=fs, q=q, fold=f)
    _assert_honest(pr)
    blob, off = _round_root_offset(pr)
    count = int.from_bytes(blob[off:off + 4], "big")
    assert count == 1
    assert blob[off + 4:off + 132] == pr.round_roots[-1]

def test_wire_carries_only_final_root():
    pr = _proof()
    _assert_honest(pr)
    blob, off = _round_root_offset(pr)
    count = int.from_bytes(blob[off:off + 4], "big")
    assert count == 1, count
    assert blob[off + 4:off + 132] == pr.round_roots[-1]
    assert len(pr.round_roots) == 1, "D3: in-memory round_roots is exactly the final root"

def test_final_root_only_object_still_verifies():
    pr = _proof(n0=256, final_size=16, q=8, fold=2)
    _assert_honest(pr)
    bad = copy.deepcopy(pr)
    bad.round_roots = [bad.round_roots[-1]]
    _assert_honest(bad)

def test_single_root_object_is_the_carried_form():
    # D3: the honest object already carries exactly one root; duplicating
    # it trips the strict length check, zeroing it trips final_root.
    pr = _proof(n0=256, final_size=16, q=8, fold=2)
    _assert_honest(pr)
    assert len(pr.round_roots) == 1
    two = copy.deepcopy(pr)
    two.round_roots = [pr.round_roots[0], pr.round_roots[0]]
    ok, why = kb.batched_verify_v3(two)
    assert not ok and why == "round_roots_len", (ok, why)

def test_final_root_tamper_is_rejected():
    pr = _proof(n0=256, final_size=16, q=8, fold=2)
    _assert_honest(pr)
    bad = copy.deepcopy(pr)
    bad.round_roots[-1] = bytes(64)
    ok, why = kb.batched_verify_v3(bad)
    assert not ok and why == "final_root", (ok, why)

def test_empty_round_roots_rejected():
    pr = _proof()
    _assert_honest(pr)
    bad = copy.deepcopy(pr)
    bad.round_roots = []
    ok, why = kb.batched_verify_v3(bad)
    assert not ok and why == "round_roots_len", (ok, why)

def test_rust_batched_diff_matches_final_root_only_wire():
    assert RUST_BIN.exists(), f"build missing: {RUST_BIN}"
    traces = [[(i * 37 + tr * 11) % P for i in range(256)] for tr in range(4)]
    inp = ("4 256 16 8 2\n"
           + "\n".join(",".join(str(v) for v in tr) for tr in traces) + "\n")
    out = subprocess.run([str(RUST_BIN)], input=inp, capture_output=True,
                         text=True, timeout=180)
    assert out.returncode == 0, out.stderr
    py = kb.batched_prove_v3(traces, fold_factor=2)
    _assert_honest(py)
    assert out.stdout.strip() == kb.serialize_v3(py).hex()
