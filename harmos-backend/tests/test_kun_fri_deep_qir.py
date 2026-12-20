"""R5 DEEP-QIR: extended-domain round-0 commitment, deep-sampled query
points, Lagrange reconstruction check. Pins the 408-bit proximity term
and the ~224 commit-bound composite."""
import os
import random
import sys
from dataclasses import replace

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
for _p in (os.path.join(_ROOT, "src"), _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from src.harmos.lib.kun import fri as F
    from src.harmos.lib.kun import fri_config as FC
except ImportError:
    from harmos.lib.kun import fri as F
    from harmos.lib.kun import fri_config as FC

S = FC.CURRENT.deep_blowup
N0 = 256
M = S * N0


def _evals(seed: int) -> list[int]:
    # Full-degree witness: N0 coefficients -> degree N0-1 polynomial, so
    # the LDE over E is genuinely non-constant. (The old N0//S trace was
    # constant-1 at every E-point: zero-stress, tamper-invisible.)
    rng = random.Random(seed)
    coeffs = [rng.randrange(F.FP) for _ in range(N0)]
    return F.poly_evals(coeffs, N0)


def test_deep_roundtrip():
    ev = _evals(7)
    proof = F.prove_deep(ev, 51, s=S)
    assert proof.deep_s == S
    # root-0 over E + log2(m/s) fold rounds + 1 terminal D_s root
    # = log2(m) - log2(s) + 2 roots
    assert len(proof.roots) == M.bit_length() - S.bit_length() + 2
    assert all(len(r) == 128 for r in proof.roots)  # R4 wide digest intact
    assert F.verify_deep(proof, min_queries=51)


def test_deep_legacy_path_unchanged():
    ev = _evals(3)
    proof = F.prove(ev, 33)
    assert F.verify(proof, min_queries=33)


def test_deep_tamper_evals():
    ev = _evals(5)
    proof = F.prove_deep(ev, 8, s=S)
    # vacuous-pass killer: honest verify must be True BEFORE tampering
    assert F.verify_deep(proof)
    bad = list(proof.deep_evals)
    bad[0] = (bad[0] + 1) % F.FP
    assert not F.verify_deep(replace(proof, deep_evals=tuple(bad)))


def test_deep_tamper_opening():
    ev = _evals(11)
    proof = F.prove_deep(ev, 8, s=S)
    chain = [list(c) for c in proof.queries]
    qr = chain[0][0]
    chain[0][0] = replace(qr, v1=(qr.v1 + 1) % F.FP)
    assert not F.verify_deep(replace(proof, queries=chain))


def test_deep_tamper_index():
    ev = _evals(13)
    proof = F.prove_deep(ev, 8, s=S)
    chain = [list(c) for c in proof.queries]
    qr = chain[0][0]
    chain[0][0] = replace(qr, idx=(qr.idx + 1) % M)
    assert not F.verify_deep(replace(proof, queries=chain))


def test_deep_min_queries_floor():
    ev = _evals(17)
    proof = F.prove_deep(ev, 8, s=S)
    assert not F.verify_deep(proof, min_queries=51)


def test_config_r5_terms():
    assert FC.CURRENT.deep_blowup == 16
    assert FC.CURRENT.proximity_bits() == 408.0
    total = FC.CURRENT.total_bits()
    assert 223.9 <= total <= 224.0, f"total_bits={total}, expected ~224.0 commit-bound"


def test_deep_rejects_plain_proof():
    ev = _evals(19)
    proof = F.prove(ev, 8)
    assert not F.verify_deep(proof)
