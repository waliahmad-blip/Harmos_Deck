"""Contract and negative-path tests for the KUN-2000 shipped verifier path."""
import pytest

from harmos.lib.kun import ext_field128 as E128
from harmos.lib.kun import fri2000
from harmos.lib.kun import profile_kun2000 as P
from harmos.lib.kun import wide_digest6144 as W6144
from harmos.lib.kun import kun2000_verifier_path as VP


def _dummy_proof(q: int):
    roots = [bytes([i % 256]) * W6144.OUT_BYTES for i in range(VP.MAX_ROOTS)]
    final = (0,) * E128.DEG
    pair = ((0,) * E128.DEG, (0,) * E128.DEG)
    queries = [
        (idx, [(idx >> level, pair, []) for level in range(VP.MAX_CHAIN)])
        for idx in fri2000._indices(roots, P.N0, q)
    ]
    return {"roots": roots, "final": final, "queries": queries, "q": q}


def test_ledger_budget_is_generator_derived():
    b = VP.ledger_budget(0.0)
    t = P.ledger_terms()
    assert b["quantum"] == t["quantum"]
    assert b["meets_floor"] is True
    assert b["claimable"] is False
    assert b["l_max_for_floor"] == t["fs"] - 2.0 * P.record()["floor_quantum_bits"]


def test_qrom_loss_above_budget_breaks_the_floor():
    l_max = VP.ledger_budget(0.0)["l_max_for_floor"]
    assert VP.ledger_budget(l_max)["meets_floor"] is True
    assert VP.ledger_budget(l_max + 1.0)["meets_floor"] is False


@pytest.mark.parametrize("loss", [-1.0, float("nan"), float("inf"), True, "0"])
def test_invalid_qrom_loss_fails_closed(loss):
    with pytest.raises(VP.VerifierPathError):
        VP.ledger_budget(loss)


def test_grinding_credit_above_implementation_fails_closed():
    with pytest.raises(VP.VerifierPathError, match="grinding_exceeds_implementation"):
        VP.ledger_budget(0.0, P.GRINDING + 1)


def test_real_small_proof_shape_and_underqueried_proof_rejected():
    vals = [tuple((i * j + 1) % E128.FP for j in range(E128.DEG)) for i in range(P.N0)]
    proof = fri2000.prove(vals, q=4)
    VP.assert_proof_shape(proof, 4)
    assert fri2000.verify(proof) is False


def test_manifest_is_deterministic_and_reports_implementation_fact_only():
    proof = _dummy_proof(P.Q_PROOF)
    VP.assert_proof_shape(proof, P.Q_PROOF)
    m1 = VP.verify_kun2000_manifest(proof, verify_fn=lambda p: True)
    m2 = VP.verify_kun2000_manifest(proof, verify_fn=lambda p: True)
    assert m1 == m2
    assert m1["manifest_hash"] == VP.canonical_manifest_hash(m1)
    assert m1["verified"] is True
    assert m1["claimable"] is False
    assert m1["profile_id"] == P.PROFILE_ID


def test_failed_verifier_sets_verified_false_without_silent_accept():
    proof = _dummy_proof(P.Q_PROOF)
    m = VP.verify_kun2000_manifest(proof, verify_fn=lambda p: False)
    assert m["verified"] is False
    assert m["claimable"] is False


@pytest.mark.parametrize("mutate,needle", [
    (lambda p: p.update({"q": P.QUERY_CAP + 1}), "proof_query_count_mismatch"),
    (lambda p: p.update({"roots": p["roots"][:-1]}), "root_count_mismatch"),
    (lambda p: p.update({"final": p["final"][:-1]}), "final_element_degree_mismatch"),
    (lambda p: p["queries"].__setitem__(1, p["queries"][0]), "duplicate_query_index"),
    (lambda p: p["queries"][0][1].__setitem__(0, (999, p["queries"][0][1][0][1], [])), "non_canonical_query_chain"),
])
def test_malformed_proof_fails_closed(mutate, needle):
    proof = _dummy_proof(P.Q_PROOF)
    mutate(proof)
    with pytest.raises(VP.VerifierPathError, match=needle):
        VP.verify_kun2000_manifest(proof, verify_fn=lambda p: True)


def test_verifier_must_return_bool():
    proof = _dummy_proof(P.Q_PROOF)
    with pytest.raises(VP.VerifierPathError, match="verifier_did_not_return_bool"):
        VP.verify_kun2000_manifest(proof, verify_fn=lambda p: None)
