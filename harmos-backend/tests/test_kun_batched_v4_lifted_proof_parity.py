"""KUN-FL Stage 2-B2: whole-proof parity between the python oracle and the rust prover.

The fingerprint covers root0, the FULL rho element, the round roots, the final
values, and per query the index, the group0 payloads, the level values, the last
level and the terminal values - so agreement is structural, not a spot check.
The rust bin is REQUIRED: a missing bin fails, it never skips.
"""
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
for _p in (os.path.join(_ROOT, "src"), _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from harmos.lib.kun import batched_v4_lifted as B  # noqa: E402
from harmos.lib.kun import ext_field34 as ef  # noqa: E402
from harmos.lib.kun.kun_digest import hash_digest as hash1536  # noqa: E402

DEG = ef.DEG
_RUST_BIN = os.path.join(_ROOT, "..", "harmos-kun-rs", "target", "debug", "kun_b4_lifted")


def _traces(n0=64, t=2):
    return [[(tt + 1) * (i * i % 97) % B.P for i in range(n0)] for tt in range(t)]


def _u32(v):
    return (int(v) % (1 << 32)).to_bytes(4, "big")


def _fingerprint(pr):
    """Byte-identical mirror of harmos_kun_rs::batched_v4_lifted::fingerprint."""
    d = bytearray()
    d += pr.root0
    d += B.encode_elem(pr.rho)
    for rt in pr.round_roots:
        d += rt
    for v in pr.final_values:
        d += B.encode_elem(v)
    for qp in pr.queries:
        d += _u32(qp.idx0)
        for g in qp.group0:
            for v in g:
                d += _u32(v)
        for lq in qp.levels:
            for e in lq.values:
                d += B.encode_elem(e)
        for e in qp.last_level:
            d += B.encode_elem(e)
        for e in qp.terminal_values:
            d += B.encode_elem(e)
    return hash1536(bytes(d), B.HASH_DOMAIN)


def _run(lines):
    assert os.path.exists(_RUST_BIN), (
        "rust bin missing: cargo build --bin kun_b4_lifted (%s)" % _RUST_BIN)
    proc = subprocess.run([_RUST_BIN], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, "rust bin failed: %s" % proc.stderr
    return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]


def test_whole_proof_fingerprint_and_verdict_match():
    traces = _traces()
    pr = B.batched_prove_v4_lifted(traces, n0=64, final_size=8, q=2, fold_factor=2)
    ok, why = B.batched_verify_v4_lifted(pr)
    assert ok is True and why == "ok"
    py_fp = _fingerprint(pr).hex()

    line = "prove 64 8 2 2 %s" % ";".join(",".join(str(v) for v in tr) for tr in traces)
    out = _run([line])
    assert len(out) == 2, "expected 2 response lines, got %d: %r" % (len(out), out)
    assert out[0].startswith("fp "), out[0]
    assert out[0][3:] == py_fp, "proof fingerprint drift"
    parts = out[1].split(" ")
    assert parts[0] == "verify" and parts[1] == "true" and parts[2] == "ok", out[1]


def test_proof_carries_full_elements_and_the_python_side_agrees():
    traces = _traces()
    pr = B.batched_prove_v4_lifted(traces, n0=64, final_size=8, q=2, fold_factor=2)
    assert len(pr.rho) == DEG
    assert all(len(v) == DEG for v in pr.final_values)
    for qp in pr.queries:
        assert all(len(e) == DEG for e in qp.terminal_values)
        assert all(len(e) == DEG for e in qp.last_level)
    assert pr.rho != B._embed(pr.rho[0])



# --- KUN-FL L4: wire v5 byte parity (python serialize_v5 vs rust serialize_v5) ---
_RUST_WIRE_BIN = os.path.join(_ROOT, "..", "harmos-kun-rs", "target", "debug", "kun_b4_wire")


def _run_wire(lines):
    assert os.path.exists(_RUST_WIRE_BIN), (
        "rust wire bin missing: cargo build --bin kun_b4_wire (%s)" % _RUST_WIRE_BIN)
    proc = subprocess.run([_RUST_WIRE_BIN], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, "rust wire bin failed: %s" % proc.stderr
    return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]


def test_wire_v5_byte_parity_python_vs_rust():
    traces = _traces()
    pr = B.batched_prove_v4_lifted(traces, n0=64, final_size=8, q=2, fold_factor=2)
    py_hex = B.serialize_v5(pr).hex()
    line = "wire 64 8 2 2 %s" % ";".join(",".join(str(v) for v in tr) for tr in traces)
    out = _run_wire([line])
    assert len(out) == 2, "expected 2 response lines, got %r" % (out,)
    assert out[0].startswith("wire "), out[0]
    assert out[0][5:] == py_hex, "wire v5 byte drift between python and rust"
    parts = out[1].split(" ")
    assert parts[0] == "verify" and parts[1] == "true" and parts[2] == "ok", out[1]
