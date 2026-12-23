"""KUN-FL Stage A1: python<->rust parity for the lifted plain FRI.

Component parity (draw / fold / leaf) plus whole-proof fingerprint and verdict.
The fingerprint covers n0, every root, both final elements and every opening
(index, partner index, v1, v2) - structural agreement, not a spot check.
The rust bin is REQUIRED: a missing bin fails, it never skips.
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
from harmos.lib.kun import fri_ext as X  # noqa: E402
from harmos.lib.kun import fri_lifted as L  # noqa: E402
from harmos.lib.kun.kun_digest import hash_digest as hash1536  # noqa: E402

DEG = ef.DEG
FP = ef.FP
_RUST_BIN = os.path.join(_ROOT, "..", "harmos-kun-rs", "target", "debug", "kun_fri_lifted")


def _elem_str(e):
    return ",".join(str(int(c)) for c in e)


def _parse_elem(s):
    parts = s.split(",")
    assert len(parts) == DEG
    return tuple(int(c) for c in parts)


def _u32(v):
    return (int(v) % (1 << 32)).to_bytes(4, "big")


def _fingerprint(pr):
    """Byte-identical mirror of harmos_kun_rs::fri_lifted::fingerprint."""
    d = bytearray()
    d += _u32(pr.n0)
    for rt in pr.roots:
        d += rt
    for v in pr.final_values:
        d += L.encode_elem(v)
    for chain in pr.queries:
        for qr in chain:
            d += _u32(qr.idx)
            d += _u32(qr.idx2)
            d += L.encode_elem(qr.v1)
            d += L.encode_elem(qr.v2)
    return hash1536(bytes(d), L.DIGEST_DOMAIN)


def _run(lines):
    assert os.path.exists(_RUST_BIN), (
        "rust bin missing: cargo build --bin kun_fri_lifted (%s)" % _RUST_BIN)
    proc = subprocess.run([_RUST_BIN], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, "rust bin failed: %s" % proc.stderr
    return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]


def test_component_parity_byte_exact():
    rng = random.Random(11)
    root = bytes(rng.randrange(256) for _ in range(192))
    alpha = L.fs_alpha(2, root)
    v1 = X.embed(rng.randrange(FP))
    v2 = rng.randrange(FP)
    x = rng.randrange(1, FP)
    out = _run([
        "draw 2 %s" % root.hex(),
        "fold %s %s %s %d" % (_elem_str(alpha), _elem_str(v1), str(v2), x),
        "leaf %s" % _elem_str(v1),
    ])
    assert len(out) == 3
    assert _parse_elem(out[0]) == alpha
    assert _parse_elem(out[1]) == X.fold_ext(v1, v2, x, alpha)
    assert out[2] == X.leaf_hash(v1).hex()


def test_whole_proof_fingerprint_and_verdict_match():
    evals = [(i + 1) * ((i * i) % 97) % FP for i in range(16)]
    pr = L.prove_ext(evals, 4)
    assert L.verify_ext(pr) is True
    py_fp = _fingerprint(pr).hex()
    out = _run(["prove 16 4 %s" % ",".join(str(v) for v in evals)])
    assert len(out) == 2, out
    assert out[0].startswith("fp ")
    assert out[0][3:] == py_fp, "proof fingerprint drift"
    assert out[1] == "verify true", out[1]


def test_openings_are_full_elements_and_derived_layers_are_not_projections():
    """Every opening is a 34-coefficient element. Layer 0 IS the embedded
    statement, so it legitimately equals its projection; only DERIVED layers
    (round >= 1) must differ from a coefficient-0 projection."""
    evals = [(i + 1) * ((i * i) % 97) % FP for i in range(16)]
    pr = L.prove_ext(evals, 4)
    assert len(pr.final_values) == 2 and all(len(v) == DEG for v in pr.final_values)
    for chain in pr.queries:
        for i, qr in enumerate(chain):
            assert len(qr.v1) == DEG and len(qr.v2) == DEG
            if i > 0:
                assert qr.v1 != X.embed(qr.v1[0])
                assert qr.v2 != X.embed(qr.v2[0])
