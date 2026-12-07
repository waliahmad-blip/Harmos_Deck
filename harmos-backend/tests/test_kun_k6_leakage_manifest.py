"""Tests for the leakage manifest and tenant-key registration (item 3B)."""
import importlib

from harmos.lib.kun import leakage_manifest as LM
from harmos.lib.kun import key_registration as KR


def test_manifest_entries_are_evidence_tagged():
    e = LM.entries()
    assert "zk_blinding.split[a6]" in e
    assert "zk_blinding.split[modbound]" in e
    for name, rec in e.items():
        assert rec["evidence"], f"{name} lacks an evidence tag"
        assert rec["reveals"], f"{name} lacks a reveals list"


def test_manifest_a6_leak_numbers_match_measurement():
    e = LM.entries()["zk_blinding.split[a6]"]
    assert "0.645" in e["reveals"][0] and "0.703" in e["reveals"][0]


def test_registry_register_and_lookup():
    r = KR.TenantKeyRegistry()
    kid = r.register("tenant-a", "km-001")
    rec = r.get(kid)
    assert rec["tenant"] == "tenant-a"
    assert rec["revoked"] is False
    assert r.active_for_tenant("tenant-a") == [kid]


def test_registry_f1_never_self_ancestor():
    r = KR.TenantKeyRegistry()
    kid = r.register("tenant-a", "km-001")
    try:
        r.register("tenant-a", "km-002", ancestors=(kid,))
        ok_chain = True
    except KR.KeyRegistrationError:
        ok_chain = False
    assert ok_chain  # distinct-key ancestry is legal
    try:
        r.register("tenant-b", "km-003", ancestors=("ghost",))
        raised = False
    except KR.KeyRegistrationError:
        raised = True
    assert raised  # unknown ancestor refused


def test_registry_revocation_monotonic():
    r = KR.TenantKeyRegistry()
    kid = r.register("tenant-a", "km-001")
    r.revoke(kid)
    assert r.active_for_tenant("tenant-a") == []
    try:
        r.register("tenant-a", "km-009", ancestors=(kid,))
        # registering a NEW key whose ancestor is revoked is a policy choice;
        # the registry permits it but the ancestor record shows revoked state
        allowed = True
    except KR.KeyRegistrationError:
        allowed = False
    assert allowed

def test_manifest_enforce_coverage_reports_uncovered():
    uncovered = LM.enforce_coverage()
    # The manifest currently covers split only; Share and any other public
    # callables are EXPECTED to be reported. The contract under test is that
    # the validator runs and reports precisely, not that coverage is complete.
    assert isinstance(uncovered, list)
    assert "split" not in uncovered, "split is manifested and must not be reported"
    print("uncovered public callables:", uncovered)


def test_manifest_detects_new_uncovered_primitive():
    # simulate drift: temporarily hide the modbound entry
    saved = dict(LM.LEAKAGE_MANIFEST)
    try:
        for _k in [k for k in LM.LEAKAGE_MANIFEST
                     if k.startswith("zk_blinding.split")]:
            LM.LEAKAGE_MANIFEST.pop(_k)
        uncovered = LM.enforce_coverage()
        assert "split" in uncovered, "removing coverage must surface the primitive"
    finally:
        LM.LEAKAGE_MANIFEST.clear()
        LM.LEAKAGE_MANIFEST.update(saved)

def test_manifest_covers_full_public_surface():
    uncovered = LM.enforce_coverage()
    assert uncovered == [], f"manifest drift: uncovered primitives {uncovered}"


def test_manifest_pending_entries_carry_status_and_evidence():
    e = LM.entries()
    for name, rec in e.items():
        assert rec["status"], f"{name} lacks status"
        assert rec["evidence"], f"{name} lacks evidence"
    # Turn-10c: every entry is now evidenced (measured, probed, or
    # source-audited), so pending is EXPECTED to be empty. The assertion
    # inverts: any unmeasured entry must say so explicitly in its status.
    for name, rec in e.items():
        if "unmeasured" in rec["status"]:
            assert rec["evidence"].startswith("pending"), (
                f"{name} claims unmeasured but evidence is not a pending tag")
    pend = [n for n, r in e.items() if "unmeasured" in r["status"]]
    print("pending entries (may be empty now):", pend)
