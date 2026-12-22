# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
"""B3-M5 — recursion scaffold: real-proof certificates, bindings, tamper, differential, sizes."""
from __future__ import annotations

import subprocess
from pathlib import Path

from harmos.lib.kun import batched as kb
from harmos.lib.kun import recursion as rc

BACKEND = Path(__file__).resolve().parents[1]
RUST_BIN = BACKEND.parent / "harmos-kun-rs" / "target" / "debug" / "kun_recur_diff"


def _proof(fold=4):
    return kb.batched_prove_v3(
        [[(i * 37 + tr * 11) % kb.P for i in range(256)] for tr in range(4)],
        fold_factor=fold,
    )


def test_certificate_from_real_proof_verifies_fold4():
    pr = _proof(4)
    for qp in pr.queries:
        cert = rc.prove_inner(pr, qp)
        ok, reason = rc.verify_inner(cert)
        assert ok, f"idx0={qp.idx0}: {reason}"


def test_certificate_from_real_proof_verifies_fold2():
    pr = _proof(2)
    cert = rc.prove_inner(pr, pr.queries[0])
    ok, reason = rc.verify_inner(cert)
    assert ok, reason


def test_statement_bound_to_outer_roots():
    pr = _proof(4)
    cert = rc.prove_inner(pr, pr.queries[0])
    cert.stmt.outer_roots[0] = bytes(64)  # transplant attempt
    ok, reason = rc.verify_inner(cert)
    assert not ok and reason == "chain_base"


def test_tampered_witness_rejected():
    pr = _proof(4)
    cert = rc.prove_inner(pr, pr.queries[0])
    cert.witness[rc.Layout and 5 or 5] = (cert.witness[5] + 1) % kb.P
    ok, _ = rc.verify_inner(cert)
    assert not ok


def test_tampered_combined_rejected():
    pr = _proof(4)
    cert = rc.prove_inner(pr, pr.queries[0])
    cert.stmt.cb[0] = (cert.stmt.cb[0] + 1) % kb.P
    ok, reason = rc.verify_inner(cert)
    assert not ok and reason.startswith("cb_bind")


def test_tampered_target_rejected():
    pr = _proof(4)
    cert = rc.prove_inner(pr, pr.queries[0])
    cert.stmt.nv[0] = (cert.stmt.nv[0] + 1) % kb.P
    ok, reason = rc.verify_inner(cert)
    assert not ok and reason.startswith("nv_bind")


def test_certificate_sizes_measured():
    pr = _proof(4)
    rep = rc.certificate_size_report(pr)
    assert rep["certificates"] == pr.q
    print(
        f"outer={rep['outer_proof_bytes']}B "
        f"inner_total={rep['inner_certificates_bytes']}B "
        f"per_cert={rep['per_certificate']}B"
    )


def test_differential_rust_cli():
    assert RUST_BIN.exists(), f"build missing: {RUST_BIN}"
    pr = _proof(4)
    for qp in pr.queries[:2]:
        cert = rc.prove_inner(pr, qp)
        blob = cert.serialize()
        out = subprocess.run(
            [str(RUST_BIN)], input=blob.hex(),
            capture_output=True, text=True, timeout=120,
        )
        assert out.returncode == 0, out.stderr
        expect = f"verify={1 if rc.verify_inner(cert)[0] else 0} len={len(blob)}"
        assert out.stdout.strip() == expect, f"{out.stdout.strip()!r} != {expect!r}"
