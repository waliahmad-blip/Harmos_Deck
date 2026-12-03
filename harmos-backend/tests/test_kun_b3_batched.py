"""B3-M2/M3 — batched FRI: round-trip, tamper controls, compression, fold-factor measurement, Rust differential."""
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


def test_roundtrip_verifies_fold2():
    ok, reason = kb.batched_verify(kb.batched_prove(_traces()))
    assert ok, reason


def test_roundtrip_verifies_fold4():
    ok, reason = kb.batched_verify(kb.batched_prove(_traces(), fold_factor=4))
    assert ok, reason


def test_tampered_final_rejected():
    pr = kb.batched_prove(_traces())
    pr.final_values[0] ^= 1
    ok, reason = kb.batched_verify(pr)
    assert not ok


def test_tampered_group_rejected():
    pr = kb.batched_prove(_traces())
    pr.queries[0].group0[0][0] ^= 1
    ok, reason = kb.batched_verify(pr)
    assert not ok


def test_tampered_level_values_rejected():
    pr = kb.batched_prove(_traces())
    pr.queries[0].levels[0].values[0] ^= 1
    ok, reason = kb.batched_verify(pr)
    assert not ok


def test_wrong_rho_rejected():
    pr = kb.batched_prove(_traces())
    pr.rho ^= 1
    ok, reason = kb.batched_verify(pr)
    assert not ok and reason == "rho"


def test_bad_domain_shape_rejected():
    pr = kb.batched_prove(_traces(), fold_factor=4)
    pr.n0 = 128
    ok, reason = kb.batched_verify(pr)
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
    assert len(rp) == 2  # log2(16) - log2(4)


def test_batched_beats_flat():
    traces = _traces()
    flat = sum(len(kb.serialize(kb.batched_prove([tr]))) for tr in traces)
    batched = len(kb.serialize(kb.batched_prove(traces)))
    assert batched < flat, f"batched={batched} flat={flat}"
    print(f"compression: batched={batched}B flat(T=4)={flat}B ratio={flat / batched:.2f}x")


def test_serialize_deterministic_both_folds():
    for fold in (2, 4):
        a = kb.serialize(kb.batched_prove(_traces(), fold_factor=fold))
        b = kb.serialize(kb.batched_prove(_traces(), fold_factor=fold))
        assert a == b


def test_differential_rust_cli_fold2():
    assert RUST_BIN.exists(), f"build missing: {RUST_BIN}"
    traces = _traces()
    assert _diff(traces, 2) == kb.serialize(kb.batched_prove(traces, fold_factor=2)).hex()


def test_differential_rust_cli_fold4():
    traces = _traces()
    assert _diff(traces, 4) == kb.serialize(kb.batched_prove(traces, fold_factor=4)).hex()


def test_m3_decision_doc_records_measured_verdict():
    assert DECISION_DOC.exists(), "run dev/kun/b3_m3_measure.py first"
    text = DECISION_DOC.read_text()
    assert "VERDICT:" in text
    assert "measured" in text.lower()
