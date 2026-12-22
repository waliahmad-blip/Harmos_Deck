"""KUN-FL Stage 2-B1: python<->rust component parity for the lifted batched v4.

The rust bin is REQUIRED: a missing bin fails, it never skips.
Covered: the v5 challenge draws, the lifted combine, the lifted fold, leaf0,
leafk. Whole-proof parity (prove/verify fingerprint) is Stage 2-B2.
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

from harmos.lib.kun import batched_v4_lifted as B  # noqa: E402
from harmos.lib.kun import ext_field34 as ef  # noqa: E402

DEG = ef.DEG
_RUST_BIN = os.path.join(_ROOT, "..", "harmos-kun-rs", "target", "debug", "kun_b4_lifted")


def _elem_str(e):
    return ",".join(str(int(c)) for c in e)


def _parse_elem(s):
    parts = s.split(",")
    assert len(parts) == DEG
    return tuple(int(c) for c in parts)


def _run(lines):
    assert os.path.exists(_RUST_BIN), (
        "rust bin missing: cargo build --bin kun_b4_lifted (%s)" % _RUST_BIN)
    proc = subprocess.run([_RUST_BIN], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, "rust bin failed: %s" % proc.stderr
    return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]


def test_component_parity_byte_exact():
    rng = random.Random(5)
    root0 = bytes(rng.randrange(256) for _ in range(192))
    rho = B.draw_rho(root0)
    alpha = B.draw_alpha(root0, 3)
    rho_q = B.draw_rho(root0, 7)
    payload = [rng.randrange(B.P) for _ in range(3)]
    vals = [B._embed(rng.randrange(B.P)) for _ in range(4)]
    vals[1] = rng.randrange(B.P)

    lines = [
        "draw rho %s" % root0.hex(),
        "draw alpha %s 3" % root0.hex(),
        "draw rho_q %s 7" % root0.hex(),
        "combine %s %s" % (_elem_str(rho), ",".join(str(v) for v in payload)),
        "fold 2 %s %s" % (_elem_str(alpha),
                          ";".join(_elem_str(v) if isinstance(v, tuple) else str(v)
                                   for v in vals)),
        "leaf0 %s" % ",".join(str(v) for v in payload),
        "leafk %s" % _elem_str(rho),
    ]
    out = _run(lines)
    assert len(out) == 7, "expected 7 responses, got %d" % len(out)
    assert _parse_elem(out[0]) == rho
    assert _parse_elem(out[1]) == alpha
    assert _parse_elem(out[2]) == rho_q
    assert _parse_elem(out[3]) == B._combine(rho, payload)
    got_fold = [_parse_elem(x) for x in out[4].split(";")]
    assert got_fold == B._fold(vals, alpha, 2)
    assert out[5] == B._leaf0(payload).hex()
    assert out[6] == B._leafk(rho).hex()


def test_rust_emits_full_width_elements():
    rng = random.Random(6)
    root0 = bytes(rng.randrange(256) for _ in range(64))
    rho = B.draw_rho(root0)
    alpha = B.draw_alpha(root0, 1)
    vals = [B._embed(rng.randrange(B.P)) for _ in range(4)]
    out = _run([
        "combine %s %s" % (_elem_str(rho), "5,6,7"),
        "fold 2 %s %s" % (_elem_str(alpha),
                          ";".join(_elem_str(v) for v in vals)),
    ])
    combined = _parse_elem(out[0])
    assert len(combined) == DEG
    assert combined != B._embed(combined[0])
    for e in [_parse_elem(x) for x in out[1].split(";")]:
        assert len(e) == DEG
