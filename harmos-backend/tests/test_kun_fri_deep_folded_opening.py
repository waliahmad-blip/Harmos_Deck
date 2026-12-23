"""Section 14: full opening of the folded size-s column.

The paired last-round check misses even nonconstant terminals
(e.g. x^(2*n0) folds to z^2). verify_deep now requires the proof's
folded_values to open roots[-2] and to be constant across all s
positions.
"""
from dataclasses import replace

from harmos.lib.kun import fri as F


def _honest():
    n0, s, q = 16, 16, 2
    evals = F.poly_evals([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9, 3], n0)
    return F.prove_deep(evals, q, s=s)


def test_folded_values_carried_and_constant():
    proof = _honest()
    assert len(proof.folded_values) == 16
    assert len(set(proof.folded_values)) == 1
    assert F.merkle_root([F.leaf_hash(v) for v in proof.folded_values]) == proof.roots[-2]
    assert F.verify_deep(proof)


def test_folded_nonconstant_rejected():
    proof = _honest()
    bad = list(proof.folded_values)
    bad[1] = (bad[1] + 1) % F.FP
    assert F.verify_deep(replace(proof, folded_values=tuple(bad))) is False


def test_folded_wrong_root_rejected():
    proof = _honest()
    # constant but not the committed column: shift every value by 1
    bad = tuple((v + 1) % F.FP for v in proof.folded_values)
    assert F.verify_deep(replace(proof, folded_values=bad)) is False


def test_folded_truncated_rejected():
    proof = _honest()
    assert F.verify_deep(replace(proof, folded_values=proof.folded_values[:-1])) is False


def test_folded_missing_rejected():
    proof = _honest()
    assert F.verify_deep(replace(proof, folded_values=())) is False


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
