"""Contract and negative-path tests for the KUN-2000 H2a order lemma."""
import pytest

from harmos.lib.kun import ext_field128 as E128
from harmos.lib.kun import fri2000
from harmos.lib.kun import h2a_order_2000 as H2A
from harmos.lib.kun import kun2000_verifier_path as VP
from harmos.lib.kun import profile_kun2000 as P
from harmos.lib.kun import wide_digest6144 as W6144


def _canonical_dummy_proof():
    roots = [bytes([i % 256]) * W6144.OUT_BYTES for i in range(VP.MAX_ROOTS)]
    pair = ((0,) * E128.DEG, (0,) * E128.DEG)
    idxs = fri2000._indices(roots, P.N0, P.Q_PROOF)
    queries = [(idx, [(idx >> level, pair, []) for level in range(VP.MAX_CHAIN)])
               for idx in idxs]
    return {"roots": roots, "final": (0,) * E128.DEG, "queries": queries, "q": P.Q_PROOF}


def test_order_record_matches_disk_and_is_enforced():
    rec = H2A.order_record()
    assert H2A.read_order_record() == rec
    assert rec["enforced_at_verification"] is True
    assert rec["domain_tags_disjoint_from_legacy"] is True
    assert rec["claimable"] is False
    assert rec["branch"] == "B"


def test_draw_sites_read_only_committed_prefix():
    sites = H2A.draw_sites()
    assert set(sites) == {"rho_base", "rho_q", "alpha", "fri_alpha", "query_indices"}
    assert sites["query_indices"]["inputs"] == ["roots", "n0", "q"]


def test_canonical_order_held_on_shape_valid_proof():
    assert H2A.check_order(_canonical_dummy_proof())["order_held"] is True


def test_swapped_query_indices_fail_closed():
    proof = _canonical_dummy_proof()
    proof["queries"][0], proof["queries"][1] = proof["queries"][1], proof["queries"][0]
    with pytest.raises(VP.VerifierPathError, match="non_canonical_query_indices"):
        H2A.check_order(proof)


def test_tampered_root_changes_expected_indices_and_fails_closed():
    proof = _canonical_dummy_proof()
    root0 = bytearray(proof["roots"][0])
    root0[0] ^= 1
    proof["roots"][0] = bytes(root0)
    with pytest.raises(VP.VerifierPathError, match="non_canonical_query_indices"):
        H2A.check_order(proof)


def test_manifest_rejects_non_canonical_indices():
    proof = _canonical_dummy_proof()
    proof["queries"][0], proof["queries"][1] = proof["queries"][1], proof["queries"][0]
    with pytest.raises(VP.VerifierPathError, match="non_canonical_query_indices"):
        VP.verify_kun2000_manifest(proof, verify_fn=lambda p: True)
