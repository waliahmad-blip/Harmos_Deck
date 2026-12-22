# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
"""B3-M2/M3 — batched FRI: honest path, tamper controls, compression, Rust differential."""
from __future__ import annotations

import subprocess
from pathlib import Path

from harmos.lib.kun import batched as kb

BACKEND = Path(__file__).resolve().parents[1]
RUST_BIN = BACKEND.parent / "harmos-kun-rs" / "target" / "debug" / "kun_batched_diff"
DECISION_DOC = BACKEND / "docs" / "DECISIONS" / "B3-M3-DECISION.md"


def _traces(t=4, n0=256):
    return [[(i * 37 + tr * 11) % kb.P for i in range(n0)] for tr in range(t)]


def _diff(traces, fold):
    inp = f"4 256 16 8 {fold}\n" + "\n".join(",".join(str(v) for v in tr) for tr in traces) + "\n"
    out = subprocess.run([str(RUST_BIN)], input=inp, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def _honest(fold=2):
    pr = kb.batched_prove_v3(_traces(), fold_factor=fold)
    ok, reason = kb.batched_verify_v3(pr)
    assert ok, reason
    return pr


def test_roundtrip_verifies_fold2():
    pr = _honest(2)
    ok, reason = kb.batched_verify_v3(pr)
    assert ok, reason


def test_roundtrip_verifies_fold4():
    pr = _honest(4)
    ok, reason = kb.batched_verify_v3(pr)
    assert ok, reason


def test_tampered_final_rejected():
    pr = _honest(2)
    pr.final_values[0] ^= 1
    ok, reason = kb.batched_verify_v3(pr)
    assert not ok
    assert reason


def test_tampered_group_rejected():
    pr = _honest(2)
    pr.queries[0].group0[0][0] ^= 1
    ok, reason = kb.batched_verify_v3(pr)
    assert not ok
    assert reason


def test_tampered_level_values_rejected():
    pr = _honest(2)
    assert pr.queries[0].levels
    pr.queries[0].levels[0].values[0] ^= 1
    ok, reason = kb.batched_verify_v3(pr)
    assert not ok
    assert reason


def test_tampered_terminal_values_rejected():
    pr = _honest(2)
    pr.queries[0].terminal_values[0] ^= 1
    ok, reason = kb.batched_verify_v3(pr)
    assert not ok
    assert reason == "fold_full_tail"


def test_tampered_chain_roots_len_rejected():
    pr = _honest(2)
    pr.queries[0].chain_roots.pop()
    ok, reason = kb.batched_verify_v3(pr)
    assert not ok
    assert reason == "chain_roots_len"


def test_tampered_chain_roots_base_rejected():
    pr = _honest(2)
    pr.queries[0].chain_roots[0] = bytes(64)
    ok, reason = kb.batched_verify_v3(pr)
    assert not ok
    assert reason == "chain_roots_base"


def test_tampered_non_base_chain_root_rejected():
    pr = _honest(2)
    pr.queries[0].chain_roots[1] = bytes(64)
    ok, reason = kb.batched_verify_v3(pr)
    assert not ok
    assert reason


def test_wrong_rho_rejected():
    pr = _honest(2)
    pr.rho ^= 1
    ok, reason = kb.batched_verify_v3(pr)
    assert not ok and reason == "rho"


def test_bad_domain_shape_rejected():
    pr = _honest(4)
    pr.n0 = 128
    ok, reason = kb.batched_verify_v3(pr)
    assert not ok and reason == "domain_shape"


def test_merkle_promotion_odd_leaf_count():
    leaves = [kb._h(f"leaf{i}".encode()) for i in range(5)]
    stack = kb.merkle_levels(leaves)
    root = stack[-1][0]
    for idx in range(5):
        path = kb._auth_path(stack, idx)
        assert kb._verify_path(leaves[idx], path, root), f"idx={idx}"
    bad = kb._h(b"other")
    assert not kb._verify_path(bad, kb._auth_path(stack, 2), root)


def test_range_path_matches_single_leaf_path_cost():
    leaves = [kb._h(f"leaf{i}".encode()) for i in range(16)]
    stack = kb.merkle_levels(leaves)
    root = stack[-1][0]
    rp = kb._range_path(stack, 4, 4)
    sub = [kb._h(f"leaf{i}".encode()) for i in range(4, 8)]
    assert kb._verify_range(sub, rp, root)
    assert len(rp) == 2


def test_batched_beats_flat():
    traces = _traces()
    bp = kb.batched_prove_v3(traces)
    assert kb.batched_verify_v3(bp)[0]
    flat = sum(len(kb.serialize_v3(kb.batched_prove_v3([tr]))) for tr in traces)
    batched = len(kb.serialize_v3(bp))
    assert batched < flat, f"batched={batched} flat={flat}"
    print(f"compression: batched={batched}B flat(T=4)={flat}B ratio={flat / batched:.2f}x")


def test_serialize_deterministic_both_folds():
    for fold in (2, 4):
        pa = kb.batched_prove_v3(_traces(), fold_factor=fold)
        assert kb.batched_verify_v3(pa)[0], f"fold{fold} honest"
        a = kb.serialize_v3(pa)
        pb = kb.batched_prove_v3(_traces(), fold_factor=fold)
        assert kb.batched_verify_v3(pb)[0], f"fold{fold} repeat honest"
        b = kb.serialize_v3(pb)
        assert a == b


def test_differential_rust_cli_fold2():
    assert RUST_BIN.exists(), f"build missing: {RUST_BIN}"
    traces = _traces()
    py = kb.batched_prove_v3(traces, fold_factor=2)
    assert kb.batched_verify_v3(py)[0]
    assert _diff(traces, 2) == kb.serialize_v3(py).hex()


def test_differential_rust_cli_fold4():
    assert RUST_BIN.exists(), f"build missing: {RUST_BIN}"
    traces = _traces()
    py = kb.batched_prove_v3(traces, fold_factor=4)
    assert kb.batched_verify_v3(py)[0]
    assert _diff(traces, 4) == kb.serialize_v3(py).hex()


def test_m3_decision_doc_records_measured_verdict():
    assert DECISION_DOC.exists(), "run dev/kun/b3_m3_measure.py first"
    text = DECISION_DOC.read_text()
    assert "VERDICT:" in text
    assert "measured" in text.lower()
