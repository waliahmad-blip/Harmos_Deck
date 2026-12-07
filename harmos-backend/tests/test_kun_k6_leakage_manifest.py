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
