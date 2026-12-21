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
