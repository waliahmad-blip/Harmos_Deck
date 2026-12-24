"""Python<->Rust parity for HARMOS-W2304 (the primitive), BYTE EXACT.
The rust bin is REQUIRED: a missing bin fails, it never skips."""
import os, random, subprocess, sys
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
for _p in (os.path.join(_ROOT, "src"), _ROOT):
    if _p not in sys.path: sys.path.insert(0, _p)
from harmos.lib.kun import wide_digest2304 as W  # noqa: E402
_RUST_BIN = os.path.join(_ROOT, "..", "harmos-kun-rs", "target", "debug",
                         "kun_wide_digest2304_benchmark")

def _run(args):
    assert os.path.exists(_RUST_BIN), (
        "rust bin missing: cargo build --bin kun_wide_digest2304_benchmark (%s)" % _RUST_BIN)
    p = subprocess.run([_RUST_BIN] + args, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, "rust bin failed: %s" % p.stderr
    return [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]

def test_kat_parity_byte_exact():
    got = dict(ln.split(" ", 1) for ln in _run(["kat"]))
    assert got["kat_empty"] == W.hash2304(b"", b"kat").hex()
    assert got["kat_abc"] == W.hash2304(b"abc", b"kat").hex()

def test_random_vectors_byte_exact():
    rng = random.Random(23)
    for i in range(12):
        n = rng.randrange(0, 200)
        data = bytes(rng.randrange(256) for _ in range(n))
        dom = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 12)))
        got = _run(["hash", dom.hex(), data.hex()])
        assert len(got) == 1 and got[0].startswith("hash "), got
        assert got[0][5:] == W.hash2304(data, dom).hex(), "drift at vector %d" % i

def test_output_width_is_256_bytes_on_both_sides():
    got = _run(["hash", b"leaf".hex(), b"hello".hex()])
    assert len(got[0][5:]) == 512
    assert len(W.hash2304(b"hello", b"leaf")) == 256
