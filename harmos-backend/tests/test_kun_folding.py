"""K1 steps 2.1–2.3 — folded R1CS structure + Python reference + Rust differential.

Governing spec: docs/STACK-STRENGTH.md §6.3. Status: CANDIDATE.
"""
from __future__ import annotations
import json, os, pathlib, random, subprocess
import pytest

from harmos.lib.kun.folding import FoldedInstance, Instance, fold, satisfies
from harmos.lib.kun.folded_prover import fold_n, verify_folded, verify_flat
from harmos.lib.kun.poseidon2_hb import P
from harmos.lib.kun.transcript import Transcript

_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _rust_bin(name):
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / name
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


FOLD_BIN = _rust_bin("kun_fold_diff")


def _valid_instance(n_constraints=4, n_vars=3, seed=0):
    rng = random.Random(seed)
    A = [[rng.randrange(P) for _ in range(n_vars)] for _ in range(n_constraints)]
    B = [[rng.randrange(P) for _ in range(n_vars)] for _ in range(n_constraints)]
    z = [rng.randrange(P) for _ in range(n_vars)]
    az = tuple(sum(A[i][j] * z[j] for j in range(n_vars)) % P for i in range(n_constraints))
    bz = tuple(sum(B[i][j] * z[j] for j in range(n_vars)) % P for i in range(n_constraints))
    # R1CS satisfaction is az[i]*bz[i] == cz[i] per constraint. The old
    # helper computed cz[i] = sum(C[i][j]*z[j]) with C=A*B element-wise,
    # which is NOT the same as (sum A*z)*(sum B*z) unless z is a unit
    # vector. Correct: cz[i] = az[i]*bz[i].
    cz = tuple((az[i] * bz[i]) % P for i in range(n_constraints))
    return Instance(az=az, bz=bz, cz=cz, x=(z[0],))


def test_valid_instance_satisfies():
    assert satisfies(_valid_instance(seed=1))


def test_fold_preserves_satisfaction():
    i1, i2 = _valid_instance(seed=1), _valid_instance(seed=2)
    folded = fold(i1, i2, 12345)
    assert satisfies(folded)


def test_fold_rejects_corrupted():
    i1, i2 = _valid_instance(seed=1), _valid_instance(seed=2)
    bad_cz = list(i2.cz); bad_cz[0] = (bad_cz[0] + 1) % P
    i2_bad = Instance(az=i2.az, bz=i2.bz, cz=tuple(bad_cz), x=i2.x)
    assert not satisfies(fold(i1, i2_bad, 12345))


def test_fold_n_agrees_with_flat():
    instances = [_valid_instance(seed=s) for s in range(5)]
    t = Transcript(b"kun/k1/fold-test/v1")
    folded = fold_n(instances, t)
    assert verify_folded(folded) == verify_flat(instances) == True


def test_fold_n_rejects_when_one_corrupted():
    instances = [_valid_instance(seed=s) for s in range(5)]
    bad = list(instances[2].cz); bad[0] = (bad[0] + 1) % P
    instances[2] = Instance(az=instances[2].az, bz=instances[2].bz,
                            cz=tuple(bad), x=instances[2].x)
    t = Transcript(b"kun/k1/fold-test/v1")
    folded = fold_n(instances, t)
    assert verify_folded(folded) == verify_flat(instances) == False


@pytest.mark.skipif(FOLD_BIN is None, reason="kun_fold_diff not built")
def test_fold_differential():
    i1, i2 = _valid_instance(seed=1), _valid_instance(seed=2)
    r = 12345
    py = fold(i1, i2, r)
    payload = json.dumps({
        "i1": {"az": list(i1.az), "bz": list(i1.bz), "cz": list(i1.cz), "x": list(i1.x)},
        "i2": {"az": list(i2.az), "bz": list(i2.bz), "cz": list(i2.cz), "x": list(i2.x)},
        "r": r,
    })
    out = subprocess.run([str(FOLD_BIN)], input=payload, capture_output=True,
                         text=True, check=True).stdout
    rust = json.loads(out)
    assert rust["az"] == list(py.az)
    assert rust["bz"] == list(py.bz)
    assert rust["cz"] == list(py.cz)
    assert rust["t"] == list(py.t)
    assert rust["satisfies"] == True
