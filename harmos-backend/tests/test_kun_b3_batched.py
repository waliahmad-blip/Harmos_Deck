"""B3-M2 — batched FRI: round-trip, tamper controls, compression, Rust differential."""
from __future__ import annotations

import subprocess
from pathlib import Path

from harmos.lib.kun import batched as kb

BACKEND = Path(__file__).resolve().parents[1]
RUST_BIN = BACKEND.parent / "harmos-kun-rs" / "target" / "debug" / "kun_batched_diff"


def _traces(t=4, n0=256):
    return [[(i * 37 + tr * 11) % kb.P for i in range(n0)] for tr in range(t)]


def test_roundtrip_verifies():
    ok, reason = kb.batched_verify(kb.batched_prove(_traces()))
    assert ok, reason


def test_tampered_final_rejected():
    pr = kb.batched_prove(_traces())
    pr.final_values[0] ^= 1
    ok, reason = kb.batched_verify(pr)
    assert not ok and reason in ("final_root", "fold3")


def test_tampered_payload_rejected():
    pr = kb.batched_prove(_traces())
    pr.queries[0].payload_a[0] ^= 1
    ok, reason = kb.batched_verify(pr)
    assert not ok


def test_wrong_rho_rejected():
    pr = kb.batched_prove(_traces())
    pr.rho ^= 1
    ok, reason = kb.batched_verify(pr)
    assert not ok and reason == "rho"


def test_merkle_promotion_odd_leaf_count():
    leaves = [kb._h(f"leaf{i}".encode()) for i in range(5)]
    stack = kb.merkle_levels(leaves)
    root = stack[-1][0]
    for idx in range(5):
        path = kb._auth_path(stack, idx)
        assert kb._verify_path(leaves[idx], path, root), f"idx={idx}"
    bad = kb._h(b"other")
    assert not kb._verify_path(bad, kb._auth_path(stack, 2), root)


def test_batched_beats_flat():
    traces = _traces()
    flat = sum(len(kb.serialize(kb.batched_prove([tr]))) for tr in traces)
    batched = len(kb.serialize(kb.batched_prove(traces)))
    assert batched < flat, f"batched={batched} flat={flat}"
    print(f"compression: batched={batched}B flat(T=4)={flat}B ratio={flat / batched:.2f}x")


def test_serialize_deterministic():
    a = kb.serialize(kb.batched_prove(_traces()))
    b = kb.serialize(kb.batched_prove(_traces()))
    assert a == b


def test_differential_rust_cli():
    assert RUST_BIN.exists(), f"build missing: {RUST_BIN}"
    traces = _traces()
    inp = "4 256 16 8\n" + "\n".join(",".join(str(v) for v in tr) for tr in traces) + "\n"
    out = subprocess.run([str(RUST_BIN)], input=inp, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == kb.serialize(kb.batched_prove(traces)).hex()
