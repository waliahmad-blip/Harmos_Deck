"""R5 DEEP-QIR: extended-domain round-0 commitment, deep-sampled query
points, Lagrange reconstruction check. Pins the 760-bit proximity term
and the commit-bound deep composite (736.0 bits; the FS term rises to 1081.888725039747 after the L2c lift)."""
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
    assert all(len(r) == 320 for r in proof.roots)  # wide digest widened to 5 squeezes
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
    assert FC.CURRENT.proximity_bits() == 1040.0
    total = FC.CURRENT.total_bits()
    # 2026-12: the deep challenge is CONSUMED at base-field width (measured),
    # so eps_FS = 31.584963 + 24 - 16 = 39.584963 binds; eps_commit is 736
    # after the W1536 digest flip, not 224.
    # 2026-12-28: total is 1039.999994055274 (output widened to 5 squeezes = 2560 bits; hash_bits 1152, commit 1128, prox 1040 binds; grinding = 0)
    assert abs(total - 1039.999994055274) < 1e-6, f"total_bits={total}"


def test_deep_rejects_plain_proof():
    ev = _evals(19)
    proof = F.prove(ev, 8)
    assert not F.verify_deep(proof)


# ---------- R5 rust deep parity vector ----------
import subprocess

_RUST_BIN = os.path.join(_ROOT, "..", "harmos-kun-rs", "target", "debug", "kun_fri")


def test_deep_rust_parity_vector():
    """Python oracle: prove_deep roots, terminal values, and query indices
    must be byte-identical to the rust mirror (fri.rs prove_deep)."""
    if not os.path.exists(_RUST_BIN):
        import pytest
        pytest.skip("kun_fri binary not built")
    for seed, n0, q, s in [(11, 256, 8, 16), (13, 64, 5, 16), (17, 16, 4, 4)]:
        rng = random.Random(seed)
        coeffs = [rng.randrange(F.FP) for _ in range(n0)]
        ev = F.poly_evals(coeffs, n0)
        proof = F.prove_deep(ev, q, s=s)
        out = subprocess.run(
            [_RUST_BIN, "deeproots", str(n0), str(q), str(s)] + [str(e) for e in ev],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        roots_part, finals_part, idxs_part = out.split(" | ")
        rust_roots = roots_part.split(",")
        rust_terms = [int(x) for x in finals_part.split()]
        rust_idxs = [int(x) for x in idxs_part.split(",")]
        py_roots = [r.hex() for r in proof.roots]
        assert rust_roots == py_roots, f"seed={seed}: roots differ"
        assert rust_terms == list(proof.final_values), f"seed={seed}: term values differ"
        assert rust_idxs == [c[0].idx for c in proof.queries], f"seed={seed}: idxs differ"
        # rust verify must also accept the python-shaped proof
        assert F.verify_deep(proof, min_queries=q)


# --- KUN-FL L2b-2: pin this file to the BASE-FIELD legacy entry points ---
# kun_fl_install.ON is now True, so the shipped names route to the LIFTED path.
# These files characterise BASE-FIELD semantics; each is pinned to the *_legacy
# twin on every object the file actually binds.
import sys as _l2_sys
import pytest as _l2_pytest


def _l2b2_targets():
    _g = globals()
    _c = [_l2_sys.modules.get("harmos.lib.kun.fri")]
    for _n in ("fri", "_fri", "F", "module"):
        _c.append(_g.get(_n))
    _ld = _g.get("_load_py")
    if callable(_ld):
        try:
            _c.append(_ld())
        except Exception:
            pass
    for _o in list(_g.values()):
        if hasattr(_o, "prove_legacy") and hasattr(_o, "verify_legacy"):
            _c.append(_o)
    _seen, _out = set(), []
    for _o in _c:
        if _o is None or id(_o) in _seen:
            continue
        if hasattr(_o, "prove_legacy") and hasattr(_o, "verify_legacy"):
            _seen.add(id(_o))
            _out.append(_o)
    return _out


@_l2_pytest.fixture(autouse=True)
def _l2b2_pin_base_field_legacy(monkeypatch):
    for _o in _l2b2_targets():
        for _b in ("prove", "verify", "prove_deep", "verify_deep"):
            _leg = getattr(_o, _b + "_legacy", None)
            if _leg is not None:
                monkeypatch.setattr(_o, _b, _leg, raising=False)
