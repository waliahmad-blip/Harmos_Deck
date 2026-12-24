"""The KUN claim-status endpoint reports the registry, and only the registry."""
from harmos.api.v1.kun import kun_claim_status, router
from harmos.lib.kun import profile_registry as pr


def _by_profile():
    return {row["profile"]: row for row in kun_claim_status()["profiles"]}


def test_verified_iff_allowlisted_and_verifier_backed():
    rows = _by_profile()
    for name, row in rows.items():
        allow = pr.PROFILE_STATEMENT_ALLOWLIST.get(name, frozenset())
        gate = pr.PROFILE_VERIFIER_GATE.get(name)
        if allow and gate and name not in pr.WITHDRAWN_CLAIM_PROFILES:
            assert row["status"] == "verified", name
        else:
            assert row["status"] == "NOT_CERTIFIABLE", name
        assert row["allowlist_size"] == len(allow)


def test_q300_claim_is_withdrawn_and_ability_is_retained():
    rows = _by_profile()
    # 2026-12: certification withdrawn, authorization retained.
    assert rows[pr.KUN_Q300_EXP]["status"] == "NOT_CERTIFIABLE"
    assert "claim withdrawn" in rows[pr.KUN_Q300_EXP]["reason"]
    assert rows[pr.KUN_Q300_EXP]["verifier_gate"] == "batched_v4.batched_verify_v4"
    assert rows[pr.KUN_Q300_EXP]["allowlist_size"] > 0
    assert rows[pr.KUN_CONF_EXP]["status"] == "NOT_CERTIFIABLE"
    assert rows[pr.KUN_PQ_V1]["status"] == "NOT_CERTIFIABLE"


def test_ceilings_and_blocker_come_from_the_registry():
    s = kun_claim_status()
    c = s["ceilings"]
    assert c["v4_quantum_ceiling_bits"] == pr.V4_QUANTUM_CEILING_BITS
    assert c["d11_quantum_bits"] == pr.QUANTUM_CEILING_BITS_AT_D11
    assert s["q300_allowlist_blocker"] == pr.q300_allowlist_blocker()
    assert s["q300_allowlist_blocker"] is not None
    assert c["v4_measured_commit_phase_bits"] == pr.V4_MEASURED_COMMIT_PHASE_BITS
    assert c["v4_measured_quantum_ceiling_bits"] == pr.V4_MEASURED_QUANTUM_CEILING_BITS
    assert "verified" in s["labels"] and "NOT_CERTIFIABLE" in s["labels"]


def test_route_is_mounted():
    paths = {r.path for r in router.routes}
    assert "/kun/claim-status" in paths


def test_figure_block_is_computed_live_from_fri_config():
    from harmos.lib.kun import fri_config as fc
    from harmos.lib.kun import kun_digest as kd
    f = kun_claim_status()["figure"]
    assert abs(f["end_to_end_bits"] - fc.CURRENT.total_bits()) < 1e-6
    assert f["num_queries"] == fc.CURRENT.num_queries
    assert f["hash_bits"] == fc.CURRENT.hash_bits
    assert abs(f["challenge_bits"] - fc.CURRENT.challenge_bits) < 1e-9
    assert f["digest"] == kd.DIGEST_ID
    assert f["digest_bytes"] == kd.DIGEST_BYTES
    assert abs(f["proximity_bits"] - fc.CURRENT.proximity_bits()) < 1e-6
    assert abs(f["fs_bits"] - fc.CURRENT.fs_bits()) < 1e-6
    assert abs(f["commit_bits"] - fc.CURRENT.commit_bits()) < 1e-6
    assert f["claim_withdrawn"] is True
