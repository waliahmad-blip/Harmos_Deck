# tests/test_kun_fri_deep_verifier_regression.py
from dataclasses import replace

from harmos.lib.kun import fri as F


def _poly_mul(left: list[int], right: list[int]) -> list[int]:
    out = [0] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            out[i + j] = F.fp_add(out[i + j], F.fp_mul(a, b))
    return out


def _deep_regression_fixture():
    n0 = 16
    s = 2
    m = n0 * s
    dom_e = F.domain(m)
    dom_s = F.domain(s)

    for salt in range(64):
        evals = [(i * i + 3 * i + 1 + salt) % F.FP for i in range(n0)]
        proof = F.prove_deep(evals, 1, s=s)
        qr0 = proof.queries[0][0]
        z, idx2 = qr0.idx, qr0.idx2
        if dom_e[z] not in dom_s and dom_e[idx2] not in dom_s:
            break
    else:
        raise RuntimeError("no suitable query pair found")

    # Vanish on D_s and at the sole queried z, but not at its paired point.
    delta = [1]
    for root in list(dom_s) + [dom_e[z]]:
        delta = _poly_mul(delta, [F.fp_sub(0, root), 1])
    if len(delta) - 1 >= n0:
        raise RuntimeError("delta degree is too high")
    if F._horner(delta, dom_e[idx2]) == 0:
        raise RuntimeError("delta vanishes at the paired point")

    new_evals = [
        F.fp_add(value, F._horner(delta, x))
        for value, x in zip(evals, F.domain(n0))
    ]
    tampered = replace(proof, deep_evals=tuple(new_evals))
    empty = replace(proof, queries=[[]])
    return proof, tampered, empty


def test_verify_deep_rejects_empty_query_chain_without_raising() -> None:
    proof, _, empty = _deep_regression_fixture()
    assert F.verify_deep(proof)
    assert F.verify_deep(empty) is False


def test_verify_deep_binds_round_zero_paired_value_to_interpolant() -> None:
    proof, tampered, _ = _deep_regression_fixture()
    assert F.verify_deep(proof)
    assert F.verify_deep(tampered) is False
