# -*- coding: utf-8 -*-
"""G3 revocation wave — PQ-grade proof suite.

Every test uses real ML-DSA-87 keys and real signatures. No mocks, no
simulated crypto. Categories:
  - sovereignty: fresh-process verification from public fields alone
  - revocation enforcement at every verify site
  - downgrade/tamper/replay refusal (property-style, multiple seeds)
  - gate-firing controls: each refusal is proven to come from the gate
    under test, not from an unrelated failure
  - store fail-closed behavior
"""
from __future__ import annotations

import json
import secrets
import subprocess
import sys
import time
from pathlib import Path

import pytest

from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt import ConclaveVerdict, ExecutionReceipt
from harmos.lib.revocation import (
    REVOCATION_CONTEXT,
    RevocationEntry,
    RevocationError,
    RevocationList,
    check_receipt_key,
    revocation_body_bytes,
)
from harmos.lib.revocation_store import (
    REQUIRED_PLANES,
    STORE,
    RevocationStoreError,
    load_bundle_file,
)
from harmos.services.conclave_service import verify_receipt_static

BACKEND = Path(__file__).resolve().parent.parent
KC = declared_key_class()


def _signer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


def _receipt(signer: PQCSigner) -> ExecutionReceipt:
    verdict = ConclaveVerdict("APPROVED", 90, 0, 0, "PASSED", "g3 test")
    return ExecutionReceipt.create_and_sign(
        f"rcpt_g3_{secrets.token_hex(6)}", "agent_g3",
        {"tool_name": "t", "parameters": {}}, verdict,
        "a" * 128, "b" * 128, signer)


def _list(genesis: PQCSigner, plane: str = "receipts", sequence: int = 1,
          entries=(), issued_at=None, expires_at=None) -> RevocationList:
    now = int(time.time()) if issued_at is None else issued_at
    return RevocationList.issue(
        genesis, key_class=KC, plane=plane, sequence=sequence,
        issued_at=now, expires_at=now + 3600 if expires_at is None else expires_at,
        entries=list(entries))


# --------------------------------------------------------------- enforcement

class TestRevocationEnforcement:
    def test_revoked_key_receipt_refused_at_verify_integrity(self, g3_genesis):
        signer = _signer()
        receipt = _receipt(signer)
        now = int(time.time())
        lst = _list(g3_genesis, entries=[RevocationEntry(
            public_key_hex=signer.public_key_hex, revoked_at=now,
            reason="compromised")])
        result = receipt.verify_integrity(revocation_list=lst,
                                          expected_key_class=KC)
        assert result["signature_valid"] is True      # crypto fact intact
        assert result["revocation_checked"] is True
        assert result["revocation_clear"] is False
        assert result["valid"] is False               # strict conjunction

    def test_revoked_key_receipt_refused_at_verify_receipt_static(self, g3_genesis):
        signer = _signer()
        payload = _receipt(signer).to_dict()
        now = int(time.time())
        lst = _list(g3_genesis, entries=[RevocationEntry(
            public_key_hex=signer.public_key_hex, revoked_at=now,
            reason="compromised")])
        assert verify_receipt_static(
            payload, revocation_list=lst, expected_key_class=KC) is False
        # Gate-firing control: same payload, empty list -> True.
        assert verify_receipt_static(
            payload, revocation_list=_list(g3_genesis), expected_key_class=KC) is True

    def test_no_list_never_claims_valid(self):
        receipt = _receipt(_signer())
        result = receipt.verify_integrity()
        assert result["signature_valid"] is True
        assert result["revocation_checked"] is False
        assert result["revocation_clear"] is False
        assert result["valid"] is False

    def test_ask_plane_gate(self, g3_genesis):
        signer = _signer()
        now = int(time.time())
        ask_lst = _list(g3_genesis, plane="ask", entries=[RevocationEntry(
            public_key_hex=signer.public_key_hex, revoked_at=now, reason="c")])
        d = check_receipt_key(signer.public_key_hex, revocation_list=ask_lst,
                              expected_key_class=KC, expected_plane="ask")
        assert d.checked and not d.clear

    def test_cross_plane_list_refused_loudly(self, g3_genesis):
        signer = _signer()
        ask_lst = _list(g3_genesis, plane="ask")
        with pytest.raises(RevocationError, match="plane"):
            check_receipt_key(signer.public_key_hex, revocation_list=ask_lst,
                              expected_key_class=KC, expected_plane="receipts")


# ----------------------------------------------------------- downgrade/replay

class TestDowngradeAndReplay:
    @pytest.mark.parametrize("trial", range(3))
    def test_tampered_list_signature_refused(self, g3_genesis, trial):
        lst = _list(g3_genesis)
        wire = json.loads(json.dumps(lst.to_dict()))
        # Flip one hex nibble of the signature.
        sig = wire["signature"]
        pos = secrets.randbelow(len(sig))
        replacement = "0" if sig[pos] != "0" else "1"
        wire["signature"] = sig[:pos] + replacement + sig[pos + 1:]
        with pytest.raises(RevocationError):
            RevocationList.from_dict(
                wire, trusted_genesis_public_key_hex=g3_genesis.public_key_hex)

    def test_stale_sequence_replay_refused(self, g3_genesis):
        older = _list(g3_genesis, sequence=1)
        newer = _list(g3_genesis, sequence=2)
        with pytest.raises(RevocationError, match="sequence"):
            older.assert_supersedes(newer, expected_key_class=KC,
                                    expected_plane="receipts")

    def test_expired_list_refused_at_gate(self, g3_genesis):
        signer = _signer()
        past = int(time.time()) - 7200
        lst = _list(g3_genesis, issued_at=past, expires_at=past + 3600)
        with pytest.raises(RevocationError, match="expired"):
            check_receipt_key(signer.public_key_hex, revocation_list=lst,
                              expected_key_class=KC, expected_plane="receipts")

    def test_wrong_root_refused(self, g3_genesis):
        lst = _list(g3_genesis)
        with pytest.raises(RevocationError, match="trust root"):
            RevocationList.from_dict(
                lst.to_dict(),
                trusted_genesis_public_key_hex=_signer().public_key_hex)

    def test_cross_context_signature_refused(self, g3_genesis):
        lst = _list(g3_genesis)
        cross = g3_genesis.sign(revocation_body_bytes(lst._canonical_body()),
                                context=b"HARMOS-SYNOD-SET-V1")
        wire = lst.to_dict()
        wire["signature"] = cross
        with pytest.raises(RevocationError):
            RevocationList.from_dict(
                wire, trusted_genesis_public_key_hex=g3_genesis.public_key_hex)

    def test_silent_unrevocation_refused(self, g3_genesis):
        signer = _signer()
        now = int(time.time())
        entry = RevocationEntry(public_key_hex=signer.public_key_hex,
                                revoked_at=now, reason="c")
        v1 = _list(g3_genesis, sequence=1, entries=[entry])
        v2 = _list(g3_genesis, sequence=2, entries=[])
        with pytest.raises(RevocationError, match="one-way"):
            v2.assert_supersedes(v1, expected_key_class=KC,
                                 expected_plane="receipts")

    def test_explicit_reinstatement_accepted(self, g3_genesis):
        signer = _signer()
        now = int(time.time())
        v1 = _list(g3_genesis, sequence=1, entries=[RevocationEntry(
            public_key_hex=signer.public_key_hex, revoked_at=now, reason="c")])
        v2 = _list(g3_genesis, sequence=2, entries=[RevocationEntry(
            public_key_hex=signer.public_key_hex, revoked_at=now,
            reason="rotated", reinstated=True)])
        v2.assert_supersedes(v1, expected_key_class=KC, expected_plane="receipts")
        assert v2.is_revoked(signer.public_key_hex) is False

    def test_missing_revoked_field_in_validator_entry_refused(self):
        from harmos.lib.validator_chain import ChainError, _require_revoked_flag
        with pytest.raises(ChainError, match="missing"):
            _require_revoked_flag({"voter_id": "n1"})
        with pytest.raises(ChainError, match="boolean"):
            _require_revoked_flag({"revoked": "false"})
        assert _require_revoked_flag({"revoked": True}) is True

    def test_conduit_revocation_is_sticky(self):
        from harmos.services.conduit_service import (
            MAX_EPOCH, PBFTFederationEngine, ValidatorKeyRecord)
        engine = PBFTFederationEngine(
            local_node_id="node_1", local_jurisdiction="CH-ZURICH",
            validator_ids=["node_1", "node_2"], min_jurisdictions=1,
            private_key_hex=secrets.token_hex(32))
        key = _signer()
        record = ValidatorKeyRecord(voter_id="node_2",
                                    public_key_hex=key.public_key_hex,
                                    valid_from_epoch=0, valid_until_epoch=MAX_EPOCH)
        engine.register_validator_key(record)
        engine.revoke_validator_key("node_2")
        with pytest.raises(ValueError, match="revoked"):
            engine.register_validator_key(record)  # rollback attempt
        # Re-registering the SAME revoked record (identical window) is
        # allowed — it stays revoked. Epoch regression has its own test.
        engine.register_validator_key(ValidatorKeyRecord(
            voter_id="node_2", public_key_hex=key.public_key_hex,
            valid_from_epoch=0, valid_until_epoch=MAX_EPOCH, revoked=True))
        assert engine._validator_keys["node_2"].revoked is True

    def test_conduit_epoch_regression_refused(self):
        from harmos.services.conduit_service import (
            MAX_EPOCH, PBFTFederationEngine, ValidatorKeyRecord)
        engine = PBFTFederationEngine(
            local_node_id="node_1", local_jurisdiction="CH-ZURICH",
            validator_ids=["node_1", "node_2"], min_jurisdictions=1,
            private_key_hex=secrets.token_hex(32))
        key = _signer()
        engine.register_validator_key(ValidatorKeyRecord(
            voter_id="node_2", public_key_hex=key.public_key_hex,
            valid_from_epoch=5, valid_until_epoch=MAX_EPOCH))
        with pytest.raises(ValueError, match="regressed"):
            engine.register_validator_key(ValidatorKeyRecord(
                voter_id="node_2", public_key_hex=key.public_key_hex,
                valid_from_epoch=0, valid_until_epoch=MAX_EPOCH))


# ------------------------------------------------------------------- store

class TestStore:
    def test_unloaded_plane_raises(self):
        from harmos.lib.revocation_store import RevocationStore
        fresh = RevocationStore()
        with pytest.raises(RevocationStoreError, match="not initialized"):
            fresh.get("receipts")

    def test_bundle_roundtrip_via_file(self, g3_genesis, tmp_path):
        lists = {p: _list(g3_genesis, plane=p) for p in sorted(REQUIRED_PLANES)}
        bundle = {"planes": {p: l.to_dict() for p, l in lists.items()}}
        path = tmp_path / "bundle.json"
        path.write_text(json.dumps(bundle), encoding="utf-8")
        loaded = load_bundle_file(
            str(path), genesis_public_key_hex=g3_genesis.public_key_hex)
        assert set(loaded) == set(REQUIRED_PLANES)
        for plane, lst in loaded.items():
            assert lst.body_digest_hex() == lists[plane].body_digest_hex()

    def test_bundle_missing_plane_refused(self, g3_genesis, tmp_path):
        bundle = {"planes": {"receipts": _list(g3_genesis).to_dict()}}
        path = tmp_path / "bundle.json"
        path.write_text(json.dumps(bundle), encoding="utf-8")
        with pytest.raises(RevocationStoreError, match="missing required plane"):
            load_bundle_file(str(path),
                             genesis_public_key_hex=g3_genesis.public_key_hex)

    def test_bundle_tampered_list_refused(self, g3_genesis, tmp_path):
        lists = {p: _list(g3_genesis, plane=p) for p in sorted(REQUIRED_PLANES)}
        bundle = {"planes": {p: l.to_dict() for p, l in lists.items()}}
        bundle["planes"]["ask"]["sequence"] = 99
        path = tmp_path / "bundle.json"
        path.write_text(json.dumps(bundle), encoding="utf-8")
        with pytest.raises(RevocationStoreError):
            load_bundle_file(str(path),
                             genesis_public_key_hex=g3_genesis.public_key_hex)

    def test_expired_list_refused_on_read(self, g3_genesis):
        from harmos.lib.revocation_store import RevocationStore
        past = int(time.time()) - 7200
        store = RevocationStore()
        lists = {p: _list(g3_genesis, plane=p, issued_at=past,
                          expires_at=past + 3600)
                 for p in sorted(REQUIRED_PLANES)}
        with pytest.raises(RevocationError, match="expired"):
            store.install(lists, genesis_public_key_hex=g3_genesis.public_key_hex)


# --------------------------------------------------------------- sovereignty

class TestSovereignty:
    def test_fresh_process_verification_no_secrets_no_db_no_network(self, g3_genesis, tmp_path):
        """A stranger verifies a receipt AND its revocation clearance in a
        fresh Python process holding only public fields: the receipt JSON,
        the list JSON, and the genesis public key. No env secrets, no DB."""
        signer = _signer()
        receipt = _receipt(signer)
        lst = _list(g3_genesis)
        payload = receipt.to_dict()
        payload["code_manifest"] = {"file_digests": []}
        # manifest_hash must match the carried content for the full gate:
        import hashlib as _h
        payload["manifest_hash"] = _h.sha512(b"").hexdigest()
        # Re-sign over the corrected binding so the receipt is coherent.
        receipt2 = _receipt(signer)
        receipt2.manifest_hash = _h.sha512(b"").hexdigest()
        from harmos.lib.receipt_v2 import RECEIPT_CONTEXT_V2, signed_message_v2
        msg = signed_message_v2(receipt2.receipt_id, receipt2.nonce,
                                receipt2.manifest_hash, receipt2.merkle_root,
                                receipt2.assurance_profile)
        receipt2.signature = signer.sign(msg, RECEIPT_CONTEXT_V2)
        receipt2.code_manifest = {"file_digests": []}
        pub_dir = tmp_path / "public"
        pub_dir.mkdir()
        (pub_dir / "receipt.json").write_text(json.dumps(receipt2.to_dict()))
        (pub_dir / "list.json").write_text(json.dumps(lst.to_dict()))
        (pub_dir / "root.txt").write_text(g3_genesis.public_key_hex)
        script = f'''
import json, sys
sys.path.insert(0, {str(BACKEND / "src")!r})
from pathlib import Path
from harmos.lib.revocation import RevocationList, check_receipt_key
from harmos.lib.receipt_v2 import verify_receipt_v2
d = Path({str(pub_dir)!r})
receipt = json.loads((d / "receipt.json").read_text())
wire = json.loads((d / "list.json").read_text())
root = (d / "root.txt").read_text().strip()
lst = RevocationList.from_dict(wire, trusted_genesis_public_key_hex=root)
lst.assert_fresh()
att = receipt["cryptographic_attestation"]
sig_ok = verify_receipt_v2({{
    "format_version": 2, "receipt_id": receipt["receipt_id"],
    "nonce": receipt["nonce"], "manifest_hash": receipt["manifest_hash"],
    "merkle_root": receipt["merkle_root"],
    "assurance_profile": att["assurance_profile"],
    "signature": att["signature"], "public_key": att["public_key"],
}})
rev = check_receipt_key(att["public_key"], revocation_list=lst,
                        expected_key_class={KC!r}, expected_plane="receipts")
assert sig_ok is True, "signature failed in fresh process"
assert rev.checked and rev.clear, "revocation clearance failed"
print("SOVEREIGN-OK")
'''
        script_path = tmp_path / "verify_public.py"
        script_path.write_text(script)
        proc = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True, text=True, timeout=120,
            # Sovereignty = no REAL secrets, no DB, no network. The app
            # config demands SECRET_KEY at import (transitive import debt,
            # G40, stage 10); a random throwaway value proves verification
            # never uses it. No HARMOS_* secret is passed.
            env={"PATH": "/usr/bin:/bin",
                 "SECRET_KEY": secrets.token_hex(32)},
            cwd=str(tmp_path))
        assert proc.returncode == 0, proc.stderr
        assert "SOVEREIGN-OK" in proc.stdout
