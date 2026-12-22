# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
"""B3-M6 — chained accumulator: real-proof chain, cascade, wire, differential, report pin."""
from __future__ import annotations

import subprocess
from pathlib import Path

from harmos.lib.kun import accumulate as am
from harmos.lib.kun import batched as kb
from harmos.lib.kun import recursion as rc

BACKEND = Path(__file__).resolve().parents[1]
RUST_BIN = BACKEND.parent / "harmos-kun-rs" / "target" / "debug" / "kun_accum_diff"
REPORT = BACKEND / "docs" / "DECISIONS" / "B3-FINAL-REPORT.md"


def _proof(fold=4):
    return kb.batched_prove_v3(
        [[(i * 37 + tr * 11) % kb.P for i in range(256)] for tr in range(4)],
        fold_factor=fold,
    )


def _chain():
    pr = _proof()
    certs = [rc.prove_inner(pr, qp) for qp in pr.queries]
    return certs, am.accumulate(certs)


def test_chain_real_certificates_verifies():
    certs, acc = _chain()
    ok, reason = am.verify_accumulated(acc, certs)
    assert ok, reason


def test_chain_links_are_chained_not_independent():
    certs, _acc = _chain()
    links = am.chain_links(certs)
    # link_i must depend on link_{i-1}: recompute with a perturbed earlier
    # statement and confirm every later link shifts
    import copy
    perturbed = copy.deepcopy(certs)
    perturbed[0].stmt.cb[0] = (perturbed[0].stmt.cb[0] + 1) % kb.P
    alt = am.chain_links(perturbed)
    assert alt[0] != links[0]
    for i in range(1, len(links)):
        assert alt[i] != links[i], f"cascade broken at link{i}"


def test_statement_tamper_cascades():
    certs, acc = _chain()
    certs[1].stmt.cb[0] = (certs[1].stmt.cb[0] + 1) % kb.P
    ok, reason = am.verify_accumulated(acc, certs)
    assert not ok and reason == "link1"


def test_witness_tamper_passes_chain_fails_cert():
    certs, acc = _chain()
    certs[0].witness[5] = (certs[0].witness[5] + 1) % kb.P
    ok, reason = am.verify_accumulated(acc, certs)
    assert not ok and reason.startswith("cert0:")


def test_order_swap_rejected():
    certs, acc = _chain()
    ok, _ = am.verify_accumulated(acc, list(reversed(certs)))
    assert not ok


def test_tampered_tip_rejected():
    certs, acc = _chain()
    acc.tip = bytes(64)
    ok, reason = am.verify_accumulated(acc, certs)
    assert not ok and reason == "tip"


def test_tampered_link_rejected():
    certs, acc = _chain()
    acc.links[0] = bytes(64)
    ok, reason = am.verify_accumulated(acc, certs)
    assert not ok and reason == "link0"


def test_empty_chain_refused():
    try:
        am.accumulate([])
    except ValueError:
        return
    raise AssertionError("empty chain must raise")


def test_wire_parse_roundtrip_and_strictness():
    certs, acc = _chain()
    blob = acc.serialize()
    back = am.parse(blob)
    assert back.tip == acc.tip and back.links == acc.links and back.count == acc.count
    # count field disagreement refused
    bad = bytearray(blob)
    bad[-1] ^= 0xFF
    try:
        am.parse(bytes(bad))
    except ValueError:
        return
    raise AssertionError("count mismatch must raise")


def test_serialize_deterministic():
    _certs, acc = _chain()
    assert acc.serialize() == am.accumulate(
        [rc.prove_inner(_proof(), qp) for qp in _proof().queries]
    ).serialize()


def test_wire_differential_rust_cli():
    assert RUST_BIN.exists(), f"build missing: {RUST_BIN}"
    _certs, acc = _chain()
    blob = acc.serialize()
    out = subprocess.run(
        [str(RUST_BIN)], input=blob.hex(),
        capture_output=True, text=True, timeout=120,
    )
    assert out.returncode == 0, out.stderr
    expect = f"parse=1 consistent=1 reserialize={blob.hex()}"
    assert out.stdout.strip() == expect, f"{out.stdout.strip()!r} != {expect!r}"


def test_final_report_exists_and_measured():
    assert REPORT.exists(), "run dev/kun/b3_final_report.py first"
    text = REPORT.read_text()
    assert "all numbers measured this run" in text
    assert "ADOPTED" in text
    assert "does NOT fold verifier work" in text
