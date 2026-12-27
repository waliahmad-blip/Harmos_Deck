"""Contract and negative-path tests for the KUN-2000 shipped pipeline."""
import pytest

from harmos.api.v1.kun import kun_claim_status
from harmos.lib.kun import ext_field128 as E128
from harmos.lib.kun import fri2000
from harmos.lib.kun import kun2000_pipeline as KP
from harmos.lib.kun import kun2000_verifier_path as VP
from harmos.lib.kun import profile_kun2000 as P
from harmos.lib.kun import wide_digest6144 as W6144


def _evaluations():
    return [tuple((i * j + 1) % E128.FP for j in range(E128.DEG)) for i in range(P.N0)]


def test_pipeline_record_matches_disk_and_claimable_false():
    rec = KP.pipeline_record()
    assert KP.read_pipeline_record() == rec
    assert rec["verifier_built"] is True
    assert rec["claimable"] is False
    assert rec["branch"] == "B"
    assert list(rec["open_gaps"]) == ["G11", "G12"]


@pytest.mark.parametrize("bad,needle", [
    ([], "evaluation_count_mismatch"),
    ([(0,) * (E128.DEG - 1)] * P.N0, "element_degree_mismatch"),
    ([(-1,) + (0,) * (E128.DEG - 1)] * P.N0, "coefficient_out_of_range"),
    ([(E128.FP,) + (0,) * (E128.DEG - 1)] * P.N0, "coefficient_out_of_range"),
    ([True] * P.N0, "element_not_sequence"),
    ("x" * P.N0, "evaluations_not_sequence"),
])
def test_invalid_evaluations_fail_closed(bad, needle):
    with pytest.raises(KP.PipelineError, match=needle):
        KP.validate_evaluations(bad)


def test_prove_kun2000_emits_deterministic_manifest():
    out1 = KP.prove_kun2000(_evaluations(), verify_fn=lambda p: True)
    out2 = KP.prove_kun2000(_evaluations(), verify_fn=lambda p: True)
    assert out1["manifest"] == out2["manifest"]
    assert out1["manifest"]["verified"] is True
    assert out1["manifest"]["claimable"] is False
    assert out1["manifest"]["proof_queries"] == P.Q_PROOF
    VP.assert_proof_shape(out1["proof"], P.Q_PROOF)


def test_prove_kun2000_rejects_wrong_query_count():
    with pytest.raises(KP.PipelineError, match="proof_query_count_mismatch"):
        KP.prove_kun2000(_evaluations(), q=4, verify_fn=lambda p: True)


def test_verify_kun2000_reports_failed_verifier_without_claiming():
    roots = [bytes([i % 256]) * W6144.OUT_BYTES for i in range(VP.MAX_ROOTS)]
    pair = ((0,) * E128.DEG, (0,) * E128.DEG)
    queries = [(idx, [(idx >> level, pair, []) for level in range(VP.MAX_CHAIN)])
               for idx in fri2000._indices(roots, P.N0, P.Q_PROOF)]
    proof = {"roots": roots, "final": (0,) * E128.DEG, "queries": queries, "q": P.Q_PROOF}
    m = KP.verify_kun2000(proof, verify_fn=lambda p: False)
    assert m["verified"] is False
    assert m["claimable"] is False


def test_underqueried_real_proof_fails_live_verifier():
    proof = fri2000.prove(_evaluations(), q=4)
    assert fri2000.verify(proof) is False


def test_claim_status_reports_shipped_verifier_built_and_claimable_false():
    s = kun_claim_status()
    assert s["claim_512_status"] == "WITHDRAWN"
    k = s["kun_2000"]
    assert k["verifier_built"] is True
    assert k["prototype_verifier"] is False
    assert k["benchmarks_exist"] is True
    assert k["claimable"] is False
