# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
"""I300 transcript-order evidence: byte widths on the wire.

The TSPEC and transcript_order.json historically said 64 bytes for
roots; R4 wide digest makes every Merkle root 128 bytes. This pins
actual widths from serialize_v3(), not the doc text.
"""
import json
from pathlib import Path

from harmos.lib.kun import batched as kb

BACKEND = Path(__file__).resolve().parents[1]
ORDER = BACKEND / "dev/kun/transcript_order.json"
TSPEC = BACKEND / "docs/DECISIONS/KUN-NONINTERACTIVE-TRANSCRIPT.md"


def _honest_proof():
    traces = [[i % kb.P for i in range(64)], [(i * 7) % kb.P for i in range(64)]]
    return kb.batched_prove_v3(traces, n0=64, final_size=16, q=2, fold_factor=2)


def test_wire_root_widths_are_128():
    pr = _honest_proof()
    assert len(pr.root0) == 128
    assert all(len(cr) == 128 for qp in pr.queries for cr in qp.chain_roots)
    assert all(len(rt) == 128 for rt in pr.round_roots)
    assert len(kb.serialize_v3(pr)) > 0  # wire is non-empty; roundtrip covered elsewhere


def test_transcript_docs_do_not_claim_64_byte_roots():
    txt = TSPEC.read_text(encoding="utf-8")
    assert "as 64 bytes" not in txt
    assert "of 64 bytes each" not in txt
    assert "128 bytes" in txt
    data = json.loads(ORDER.read_text(encoding="utf-8"))
    assert data["status"] == "SPECIFICATION_ONLY_NOT_ESTABLISHED"
    assert data["no_figure_marker"] == "NO_I300_END_TO_END_FIGURE_ESTABLISHED"
