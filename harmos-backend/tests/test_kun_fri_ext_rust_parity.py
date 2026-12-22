"""KUN-FL Stage 1b: python<->rust parity for the lifted primitive.

The rust bin is REQUIRED: a missing bin fails the test, it never skips.
Parity is byte-exact on the challenge draw, the fold, the leaf payload, the
leaf digest and the Merkle root.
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

FP = ef.FP
DEG = ef.DEG
_RUST_BIN = os.path.join(_ROOT, "..", "harmos-kun-rs", "target", "debug", "kun_fri_ext")


def _elem_str(e):
    return ",".join(str(int(c)) for c in e)


def _parse_elem(s):
    parts = s.split(",")
    assert len(parts) == DEG
    return tuple(int(c) for c in parts)


def _rand_elem(rng):
    return tuple(rng.randrange(FP) for _ in range(DEG))


def _run(lines):
    assert os.path.exists(_RUST_BIN), (
        "rust bin missing: cargo build --bin kun_fri_ext (%s)" % _RUST_BIN)
    proc = subprocess.run([_RUST_BIN], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, "rust bin failed: %s" % proc.stderr
    return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]


def test_python_and_rust_agree_byte_for_byte():
    rng = random.Random(20261222)
    root = bytes(rng.randrange(256) for _ in range(64))
    alphas = [X.fs_alpha_ext34(k, root) for k in range(3)]

    lines = ["alpha %d %s" % (k, root.hex()) for k in range(3)]

    cases = []
    for i in range(4):
        if i % 2 == 0:
            v1, v2 = rng.randrange(FP), rng.randrange(FP)
            s1, s2 = str(v1), str(v2)
        else:
            v1, v2 = _rand_elem(rng), _rand_elem(rng)
            s1, s2 = _elem_str(v1), _elem_str(v2)
        x = rng.randrange(1, FP)
        alpha = alphas[i % 3]
        cases.append((v1, v2, x, alpha))
        lines.append("fold %s %s %d %s" % (s1, s2, x, _elem_str(alpha)))

    elems = [X.embed(rng.randrange(FP)), _rand_elem(rng), alphas[1]]
    for e in elems:
        lines.append("leaf %s" % _elem_str(e))
        lines.append("payload %s" % _elem_str(e))

    root_elems = [_rand_elem(rng) for _ in range(4)]
    lines.append("root %s" % ";".join(_elem_str(e) for e in root_elems))

    out = _run(lines)
    assert len(out) == 3 + len(cases) + 2 * len(elems) + 1, (
        "expected %d response lines, got %d" % (3 + len(cases) + 2 * len(elems) + 1, len(out)))

    for i in range(3):
        assert _parse_elem(out[i]) == alphas[i], "alpha %d drift" % i

    base = 3
    for j, (v1, v2, x, alpha) in enumerate(cases):
        assert _parse_elem(out[base + j]) == X.fold_ext(v1, v2, x, alpha), "fold %d drift" % j

    idx = base + len(cases)
    for e in elems:
        assert out[idx] == X.leaf_hash(e).hex(), "leaf digest drift"
        idx += 1
        assert out[idx] == X.leaf_payload(e).hex(), "leaf payload drift"
        idx += 1

    assert out[idx] == X.merkle_root([X.leaf_hash(e) for e in root_elems]).hex(), "root drift"
