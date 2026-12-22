# v3 regression: pinned to the legacy batched API on purpose (the public API is v4).
"""M4 — hard K6-B1 rho_q binding tests."""
from __future__ import annotations

import copy
import subprocess
from pathlib import Path

from harmos.lib.kun import batched as kb
from harmos.lib.kun import recursion as rc
from harmos.lib.kun.batched_r1cs import build_cs

BACKEND = Path(__file__).resolve().parents[1]
RUST_BIN = BACKEND.parent / "harmos-kun-rs" / "target" / "debug" / "kun_recur_diff"
P = kb.P

def _traces(n0=64, seed=7, t=4):
    return [[(i * 7919 + tr * 104729 + seed * 1299709 + i * i) % P
             for i in range(n0)] for tr in range(t)]

def _proof(n0=64, final_size=8, q=3, fold=2, seed=7):
    return kb.batched_prove_v3(traces=_traces(n0=n0, seed=seed),
                            n0=n0, final_size=final_size, q=q,
                            fold_factor=fold)

def _cert():
    pr = _proof()
    assert kb.batched_verify_v3(pr)[0]
    return pr, rc.prove_inner(pr, pr.queries[0])

def test_honest_certificate_with_hard_rho_q_verifies():
    pr, cert = _cert()
    assert cert.stmt.idx0 == pr.queries[0].idx0
    ok, why = rc.verify_inner(cert)
    assert ok, why
    L, _ = build_cs(cert.stmt.T, cert.stmt.f, cert.stmt.r)
    base_rho = kb._challenge(b"kun/batch/rho", cert.stmt.outer_roots[0])
    rho_q = kb._challenge(
        b"kun/batch/rho",
        cert.stmt.chain_roots[0],
        cert.stmt.idx0.to_bytes(4, "big"),
    )
    assert cert.stmt.rho == base_rho[0]
    for cc in range(4):
        assert cert.witness[L.idx_rho + cc] == rho_q[cc]
    assert rho_q[0] != base_rho[0]

def test_statement_canonical_tail_carries_idx0():
    _, cert = _cert()
    assert cert.stmt.canonical()[-4:] == cert.stmt.idx0.to_bytes(4, "big")

def test_idx0_tamper_rejected():
    _, cert = _cert()
    domain = cert.stmt.final_size * (cert.stmt.f ** cert.stmt.r)
    bad = copy.deepcopy(cert)
    bad.stmt.idx0 = (bad.stmt.idx0 + 1) % domain
    ok, why = rc.verify_inner(bad)
    assert not ok and why == "rho_bind", (ok, why)

def test_base_rho_tamper_rejected():
    _, cert = _cert()
    bad = copy.deepcopy(cert)
    bad.stmt.rho = (bad.stmt.rho + 1) % P
    ok, why = rc.verify_inner(bad)
    assert not ok and why == "rho_outer", (ok, why)

def test_witness_rho_tamper_rejected():
    _, cert = _cert()
    L, _ = build_cs(cert.stmt.T, cert.stmt.f, cert.stmt.r)
    bad = copy.deepcopy(cert)
    bad.witness[L.idx_rho] = (bad.witness[L.idx_rho] + 1) % P
    ok, why = rc.verify_inner(bad)
    assert not ok and why == "rho_bind", (ok, why)

def test_witness_rho_cannot_be_set_to_base_rho():
    _, cert = _cert()
    L, _ = build_cs(cert.stmt.T, cert.stmt.f, cert.stmt.r)
    rho_q = kb._challenge(
        b"kun/batch/rho",
        cert.stmt.chain_roots[0],
        cert.stmt.idx0.to_bytes(4, "big"),
    )
    assert rho_q[0] != cert.stmt.rho
    bad = copy.deepcopy(cert)
    bad.witness[L.idx_rho] = cert.stmt.rho
    ok, why = rc.verify_inner(bad)
    assert not ok and why == "rho_bind", (ok, why)

def test_chain_base_still_rejected_before_rho_checks():
    _, cert = _cert()
    bad = copy.deepcopy(cert)
    bad.stmt.outer_roots[0] = bytes(64)
    ok, why = rc.verify_inner(bad)
    assert not ok and why == "chain_base", (ok, why)

def test_degree_binding_rejects_out_of_domain_idx0():
    _, cert = _cert()
    bad = copy.deepcopy(cert)
    bad.stmt.idx0 = bad.stmt.final_size * (bad.stmt.f ** bad.stmt.r)
    ok, why = rc.verify_degree_binding(bad)
    assert not ok and "idx0" in why, (ok, why)

def test_rust_recur_diff_accepts_hard_bound_statement():
    assert RUST_BIN.exists(), f"build missing: {RUST_BIN}"
    _, cert = _cert()
    blob = cert.serialize()
    out = subprocess.run(
        [str(RUST_BIN)],
        input=blob.hex(),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert out.returncode == 0, out.stderr
    expect = f"verify=1 len={len(blob)}"
    assert out.stdout.strip() == expect, (out.stdout.strip(), expect)
