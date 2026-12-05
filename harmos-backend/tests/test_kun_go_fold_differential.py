"""K2 completion — Go folding layer, byte-identical to Python (E13).

The fold formula is where the r/r2 swap lived (§119.7): Python and Rust
agreed on the wrong answer. A third implementation written from the spec
is the proof the spec is unambiguous.

Skips if the Go binary is not built.
"""
from __future__ import annotations
import json, os, pathlib, random, subprocess
import pytest

from harmos.lib.kun.folding import Instance, fold, satisfies
from harmos.lib.kun.poseidon2_hb import P

_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _go_bin():
    p = _ROOT.parent / "harmos-kun-go" / "kun_hash_diff"
    if p.is_file() and os.access(p, os.X_OK):
        return p
    return None


GO_BIN = _go_bin()


def _valid(seed):
    rng = random.Random(seed)
    n_c, n_v = 4, 3
    A = [[rng.randrange(P) for _ in range(n_v)] for _ in range(n_c)]
    B = [[rng.randrange(P) for _ in range(n_v)] for _ in range(n_c)]
    z = [rng.randrange(P) for _ in range(n_v)]
    az = tuple(sum(A[i][j] * z[j] for j in range(n_v)) % P for i in range(n_c))
    bz = tuple(sum(B[i][j] * z[j] for j in range(n_v)) % P for i in range(n_c))
    cz = tuple((az[i] * bz[i]) % P for i in range(n_c))
    return Instance(az=az, bz=bz, cz=cz, x=(z[0],))


def _payload(i1, i2, r):
    return json.dumps({
        "i1": {"az": list(i1.az), "bz": list(i1.bz), "cz": list(i1.cz), "x": list(i1.x)},
        "i2": {"az": list(i2.az), "bz": list(i2.bz), "cz": list(i2.cz), "x": list(i2.x)},
        "r": r,
    })


def _run(payload):
    return json.loads(subprocess.run(
        [str(GO_BIN)], input=f"fold:{payload}", capture_output=True,
        text=True, check=True).stdout.strip())


@pytest.mark.skipif(GO_BIN is None, reason="Go binary not built")
def test_fold_go_differential():
    for seed in range(10):
        i1, i2 = _valid(seed), _valid(seed + 100)
        r = (seed * 7919 + 12345) % P
        py = fold(i1, i2, r)
        go = _run(_payload(i1, i2, r))
        assert go["az"] == list(py.az)
        assert go["bz"] == list(py.bz)
        assert go["cz"] == list(py.cz)
        assert go["t"] == list(py.t)
        assert go["satisfies"] == satisfies(py)


@pytest.mark.skipif(GO_BIN is None, reason="Go binary not built")
def test_fold_go_rejects_corruption():
    i1, i2 = _valid(1), _valid(2)
    bad = list(i2.cz); bad[0] = (bad[0] + 1) % P
    i2_bad = Instance(az=i2.az, bz=i2.bz, cz=tuple(bad), x=i2.x)
    py = fold(i1, i2_bad, 12345)
    go = _run(_payload(i1, i2_bad, 12345))
    assert satisfies(py) is False
    assert go["satisfies"] is False
