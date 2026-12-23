"""KUN-FL Stage A2: python<->rust parity for the lifted DEEP path.

Covers the statement commitment, and a whole lifted deep proof: fingerprint over
n0, s, all roots, deep_evals, final values, the folded column and every opening,
plus the verdict. The rust bin is REQUIRED: a missing bin fails, it never skips.
"""
import os
import random
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
for _p in (os.path.join(_ROOT, "src"), _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from harmos.lib.kun import ext_field34 as ef  # noqa: E402
from harmos.lib.kun import fri as F  # noqa: E402
from harmos.lib.kun import fri_ext as X  # noqa: E402
from harmos.lib.kun import fri_lifted_deep as M  # noqa: E402
from harmos.lib.kun.kun_digest import hash_digest as hash1536  # noqa: E402

DEG = ef.DEG
FP = ef.FP
_RUST_BIN = os.path.join(_ROOT, "..", "harmos-kun-rs", "target", "debug", "kun_fri_lifted_deep")


def _u32(v):
    return (int(v) % (1 << 32)).to_bytes(4, "big")


def _fingerprint(pr):
    """Byte-identical mirror of harmos_kun_rs::fri_lifted_deep::fingerprint."""
    d = bytearray()
    d += _u32(pr.n0)
    d += _u32(pr.deep_s)
    for r in pr.roots:
        d += r
    for v in pr.deep_evals:
        d += _u32(v)
    for v in pr.final_values:
        d += _u32(v)
    for e in pr.folded_values:
        d += M._L.encode_elem(e)
    for chain in pr.queries:
        for qr in chain:
            d += _u32(qr.idx)
            d += _u32(qr.idx2)
            d += M._L.encode_elem(qr.v1)
            d += M._L.encode_elem(qr.v2)
    return hash1536(bytes(d), M.DIGEST_DOMAIN)


def _run(lines):
    assert os.path.exists(_RUST_BIN), (
        "rust bin missing: cargo build --bin kun_fri_lifted_deep (%s)" % _RUST_BIN)
    proc = subprocess.run([_RUST_BIN], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, "rust bin failed: %s" % proc.stderr
    return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]


def _evals(n0=8, seed=7):
    rng = random.Random(seed)
    return F.poly_evals([rng.randrange(FP) for _ in range(n0)], n0)


def test_statement_commitment_parity():
    ev = _evals()
    out = _run(["commit %s" % ",".join(str(v) for v in ev)])
    assert len(out) == 1
    assert out[0] == M.deep_statement_commitment_ext(ev).hex()


def test_whole_deep_proof_fingerprint_and_verdict_match():
    ev = _evals()
    sr = M.deep_statement_commitment_ext(ev)
    pr = M.prove_deep_ext(ev, 3, s=4, statement_root=sr)
    assert M.verify_deep_ext(pr, statement_root=sr) is True
    py_fp = _fingerprint(pr).hex()
    out = _run(["prove_deep 8 4 3 %s %s" % (",".join(str(v) for v in ev), sr.hex())])
    assert len(out) == 2, out
    assert out[0].startswith("fp ")
    assert out[0][3:] == py_fp, "deep proof fingerprint drift"
    assert out[1] == "verify true", out[1]


def test_unbound_deep_proof_parity():
    ev = _evals()
    pr = M.prove_deep_ext(ev, 3, s=4)
    assert M.verify_deep_ext(pr) is True
    py_fp = _fingerprint(pr).hex()
    out = _run(["prove_deep 8 4 3 %s" % ",".join(str(v) for v in ev)])
    assert len(out) == 2, out
    assert out[0][3:] == py_fp, "unbound deep proof fingerprint drift"
    assert out[1] == "verify true", out[1]


def test_deep_proof_carries_full_elements():
    ev = _evals()
    pr = M.prove_deep_ext(ev, 3, s=4)
    assert all(len(e) == DEG for e in pr.folded_values)
    for chain in pr.queries:
        for i, qr in enumerate(chain):
            assert len(qr.v1) == DEG and len(qr.v2) == DEG
            if i > 0:
                assert qr.v1 != X.embed(qr.v1[0])
