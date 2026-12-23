"""Python<->Rust parity for HARMOS-W2048 (the primitive), BYTE EXACT.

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
from harmos.lib.kun import wide_digest2048 as W  # noqa: E402

_RUST_BIN = os.path.join(_ROOT, "..", "harmos-kun-rs", "target", "debug",
                         "kun_wide_digest2048_benchmark")


def _run(args):
    assert os.path.exists(_RUST_BIN), (
        "rust bin missing: cargo build --bin kun_wide_digest2048_benchmark (%s)" % _RUST_BIN)
    proc = subprocess.run([_RUST_BIN] + args, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, "rust bin failed: %s" % proc.stderr
    return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]


def test_kat_parity_byte_exact():
    got = dict(ln.split(" ", 1) for ln in _run(["kat"]))
    assert got["kat_empty"] == W.hash2048(b"", b"kat").hex(), "empty KAT drift"
    assert got["kat_abc"] == W.hash2048(b"abc", b"kat").hex(), "abc KAT drift"


def test_random_vectors_byte_exact():
    rng = random.Random(11)
    for i in range(12):
        n = rng.randrange(0, 200)
        data = bytes(rng.randrange(256) for _ in range(n))
        dom = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 12)))
        got = _run(["hash", dom.hex(), data.hex()])
        assert len(got) == 1 and got[0].startswith("hash "), got
        assert got[0][5:] == W.hash2048(data, dom).hex(), "drift at vector %d" % i


def test_output_width_is_256_bytes_on_both_sides():
    got = _run(["hash", b"leaf".hex(), b"hello".hex()])
    assert len(got[0][5:]) == 512, "rust output must be 256 bytes (512 hex chars)"
    assert len(W.hash2048(b"hello", b"leaf")) == 256
