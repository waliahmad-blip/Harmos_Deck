import pytest

from harmos.lib.kun import fri as F


def _wrong(root: bytes) -> bytes:
    return bytes([root[0] ^ 1]) + root[1:]


def test_bound_proof_verifies_only_with_statement():
    evals = F.poly_evals([1, 2, 3, 5], 16)
    root = F.deep_statement_commitment(evals)
    proof = F.prove_deep(evals, 8, s=2, statement_root=root)
    assert proof.deep_statement == root
    assert F.verify_deep(proof, statement_root=root)
    assert F.verify_deep(proof) is False
    assert F.verify_deep(proof, statement_root=_wrong(root)) is False


def test_prover_rejects_lying_statement_root():
    evals = F.poly_evals([1, 2, 3, 5], 16)
    root = F.deep_statement_commitment(evals)
    with pytest.raises(ValueError):
        F.prove_deep(evals, 8, s=2, statement_root=_wrong(root))


def test_legacy_unbound_proof_still_verifies_without_statement():
    evals = F.poly_evals([1, 2, 3, 5], 16)
    proof = F.prove_deep(evals, 8, s=2)
    assert proof.deep_statement == b""
    assert F.verify_deep(proof)
    assert F.verify_deep(proof, statement_root=F.deep_statement_commitment(evals)) is False
