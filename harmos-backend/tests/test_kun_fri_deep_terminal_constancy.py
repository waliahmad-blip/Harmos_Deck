"""Section 4A: the terminal folded column is constant (degree < 1 after
log2(n0) folds). A proof whose terminal column is non-constant, with
valid Merkle paths for two different openings, must be rejected."""
from dataclasses import replace

from harmos.lib.kun import fri as F


def _fold_column(evals, n0, s):
    """Recompute the honest folded column of size s from evals."""
    coeffs = F._lagrange_coeffs(list(evals), n0)
    dom_e = F.domain(s * n0)
    cur = [F._horner(coeffs, w) for w in dom_e]
    roots = []
    while len(cur) > s:
        i = len(roots) + 1
        alpha = F.fs_alpha(i, roots[-1]) if roots else None
        # first fold uses fs_alpha(1, root0) in the prover's sequencing
        if not roots:
            leaves = [F.leaf_hash(v) for v in cur]
            roots.append(F.merkle_root(leaves))
            alpha = F.fs_alpha(1, roots[-1])
        half = len(cur) // 2
        dom = F.domain(len(cur))
        cur = [F._fold(cur[j], cur[j + half], dom[j], alpha) for j in range(half)]
        roots.append(F.merkle_root([F.leaf_hash(v) for v in cur]))
    return cur, roots


def _tampered_terminal_proof():
    n0, s, q = 16, 2, 1
    evals = [(i * i + 3 * i + 1) % F.FP for i in range(n0)]
    honest = F.prove_deep(evals, q, s=s)
    assert F.verify_deep(honest)
    # Rebuild the terminal (size-s) folded column from the honest evals.
    column, _ = _fold_column(evals, n0, s)
    assert len(set(column)) == 1, "honest terminal column must be constant"
    last = honest.queries[0][-1]
    # Non-constant terminal column: keep v1, change the paired value.
    bad_value = (last.v1 + 1) % F.FP
    bad_column = list(column)
    bad_column[last.idx2] = bad_value
    leaves = [F.leaf_hash(v) for v in bad_column]
    bad_root = F.merkle_root(leaves)
    roots = list(honest.roots)
    roots[-2] = bad_root  # last E root is the terminal folded column
    bad_qr = replace(
        last,
        v2=bad_value,
        path2=F.merkle_path(leaves, last.idx2),
    )
    chain = list(honest.queries[0])
    chain[-1] = bad_qr
    return replace(honest, roots=tuple(roots), queries=[chain])


def test_terminal_column_constancy_enforced():
    proof = _tampered_terminal_proof()
    assert F.verify_deep(proof) is False
