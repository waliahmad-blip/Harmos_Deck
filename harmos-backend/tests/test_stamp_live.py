# -*- coding: utf-8 -*-
"""Harmos Stamp Live Test Suite (MLTA Layer 1 / Layer 2 / Pillar 1-4)
USPTO Patent #63/915,788 | Verifies 100% genuine zero-custody verification,
PUF tamper impedance, 3-of-4 threshold multisig escrow, mirror-statement honesty,
and dual-sovereign customs compliance.
"""
import sys
import unittest
import hashlib
from fastapi.testclient import TestClient
from harmos.lib.merkle import PQCSigner
from harmos.services.stamp_service import _CTX_ESCROW


def _party(seed_byte: int) -> PQCSigner:
    """Deterministic real ML-DSA-87 party key for tests."""
    return PQCSigner(bytes([seed_byte]) * 32 .hex() if False else (bytes([seed_byte]) * 32).hex())


def _party_sig(signer: PQCSigner, digest: str) -> str:
    return signer.sign(digest.encode("utf-8"), context=_CTX_ESCROW)

# Ensure harmos backend is in sys.path
sys.path.insert(0, r"C:\Harmos AI\harmos-backend\src")

from harmos.main import app
from harmos.services.stamp_service import (
from harmos.services.citadel_service import CitadelServicePUFChallengeResponse
    stamp_pipeline,
    AssetType,
    TwinStatus,
    EscrowStatus,
    EscrowRole,
    PUFTamperStatus,
    ImpedanceVector,
    CitadelServicePUFChallengeResponse,
    AssetDisclosureItem,
    HardwarePUFTagEngine,
    DigitalTwinRegistry,
    MultisigEscrowManager,
    MirrorStatementHonestyEngine,
    SovereignFXOracle,
    InstitutionalRateLockEngine,
    CrossBorderComplianceEngine,
)


class TestStampServiceLive(unittest.TestCase):
    """Deep verification test suite for Harmos Stamp zero-custody protocol."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        # Phase 4A hardening: forged/legacy API keys are rejected with 401.
        # Register a real tenant and issue a real key through the auth plane.
        email = "core+stamp@harmos.ai"
        password = "St4mp!Audit#2026"
        cls.client.post("/v1/auth/register", json={
            "email": email, "password": password, "tenant_name": "Stamp Audit", "plan": "enterprise"})
        # /register applies a requested plan only when ALLOW_PLAN_SELF_SELECT is on,
        # and it is off by design: a public form must never grant an unlimited tier.
        # This suite exercises a priced action, so it states the tier it needs on the
        # tenant instead of asking for one in the request body.
        import asyncio

        from harmos.services.identity_service import identity_store

        tenant = identity_store.get_tenant(email)
        assert tenant is not None, "registration did not persist the tenant"
        tenant.plan = "enterprise"
        asyncio.run(identity_store.save_tenant(tenant))
        r = cls.client.post("/v1/auth/login", json={"email": email, "password": password})
        token = r.json()["access_token"]
        r = cls.client.post(
            "/v1/auth/api-keys",
            headers={"Authorization": f"Bearer {token}"},
            json={"label": "stamp-live-suite", "scopes": ["read", "write"], "is_test": True},
        )
        cls.api_headers = {"X-Harmos-API-Key": r.json()["api_key"]}

    def test_01_silicon_puf_tag_enrollment_and_tamper_detection(self):
        """Verifies silicon PUF tag enrollment, RF impedance tolerance, and tamper revocation."""
        engine = HardwarePUFTagEngine()
        cert = engine.enroll_tag(
            twin_id="twin_turbine_alpha_01",
            asset_serial="SN-TURBINE-994821",
            nominal_impedance_ohms=50.0,
            tolerance_pct=5.0,
            nominal_resonance_mhz=13.56,
        )

        self.assertEqual(cert.status, PUFTamperStatus.VERIFIED.value)
        self.assertEqual(cert.nominal_impedance_ohms, 50.0)

        # 1. Normal reading within tolerance
        chal = engine.generate_challenge(cert.tag_id)
        reading_normal = engine.compute_silicon_response(
            tag_id=cert.tag_id,
            challenge_hex=chal,
            impedance=ImpedanceVector(50.5, 2.0, 13.56, 35.0),
            temperature_c=25.0,
        )
        valid, msg, details = engine.verify_reading(cert.certificate_id, reading_normal)
        self.assertTrue(valid, msg)
        self.assertIn("drift_pct", details)

        # 2. Tampered reading (Impedance drift > 5% due to physical detachment / probing)
        reading_tampered = engine.compute_silicon_response(
            tag_id=cert.tag_id,
            challenge_hex=chal,
            impedance=ImpedanceVector(58.0, 2.0, 13.56, 35.0),  # 16% drift
            temperature_c=25.0,
        )
        valid_t, msg_t, details_t = engine.verify_reading(cert.certificate_id, reading_tampered)
        self.assertFalse(valid_t)
        self.assertIn("tampering", msg_t.lower())
        self.assertEqual(cert.status, PUFTamperStatus.TAMPERED_REVOKED.value)

    def test_02_temperature_compensation_silicon_drift(self):
        """Verifies temperature compensation avoids false positives during normal thermal expansion."""
        engine = HardwarePUFTagEngine()
        cert = engine.enroll_tag(
            twin_id="twin_aerospace_02",
            asset_serial="SN-BLADE-4412",
            nominal_impedance_ohms=50.0,
            tolerance_pct=5.0,
        )

        chal = engine.generate_challenge(cert.tag_id)
        # At 55C (+30C above 25C), copper resistance naturally increases by ~11.8%
        reading_hot = engine.compute_silicon_response(
            tag_id=cert.tag_id,
            challenge_hex=chal,
            impedance=ImpedanceVector(50.0, 1.5, 13.56, 35.0),
            temperature_c=55.0,
        )
        valid, msg, details = engine.verify_reading(cert.certificate_id, reading_hot)
        self.assertTrue(valid, msg)
        self.assertLess(details["impedance_drift_pct"], 5.0)

    def test_03_digital_twin_minting_and_pqc_attestation(self):
        """Verifies digital twin minting across physical, IP, and real estate asset classes."""
        reg = DigitalTwinRegistry()
        twin = reg.register_twin(
            asset_name="Patek Philippe Grandmaster Chime #5175",
            asset_type=AssetType.LUXURY_COLLECTIBLE.value,
            puf_fingerprint="puf_patek_gold_die_0x8891a",
            owner_public_key=_party(0xAA).public_key_hex,
            jurisdiction="CH-GENEVA",
            metadata={"caliber": "300 GS AL 36-750 QIS FUS IRM"},
        )

        self.assertEqual(twin.status, TwinStatus.ACTIVE.value)
        self.assertEqual(twin.jurisdiction, "CH-GENEVA")
        self.assertEqual(len(twin.provenance_chain), 1)

        valid, msg, details = reg.verify_twin(twin.twin_id)
        self.assertTrue(valid, msg)

        # Reject duplicate PUF fingerprint
        with self.assertRaises(ValueError):
            reg.register_twin(
                asset_name="Fake Patek",
                asset_type=AssetType.LUXURY_COLLECTIBLE.value,
                puf_fingerprint="puf_patek_gold_die_0x8891a",
                owner_public_key="04" + "bb" * 32,
            )
    def test_04_merkle_provenance_chain_integrity(self):
        """Verifies sequential ownership transfers in immutable Merkle provenance chain."""
        reg = DigitalTwinRegistry()
        owner_a = "04" + "11" * 32
        owner_b = "04" + "22" * 32
        owner_c = "04" + "33" * 32

        twin = reg.register_twin(
            asset_name="Zurich Prime Commercial Real Estate Lot 44",
            asset_type=AssetType.REAL_ESTATE_DEED.value,
            puf_fingerprint="puf_deed_rfid_chip_0x77",
            owner_public_key=owner_a,
            jurisdiction="CH-ZURICH",
        )

        # Transfer A -> B
        succ_ab, msg_ab = reg.record_transfer(twin.twin_id, owner_a, owner_b, transfer_notes="Sale contract #1")
        self.assertTrue(succ_ab, msg_ab)
        self.assertEqual(twin.owner_public_key, owner_b)

        # Transfer B -> C
        succ_bc, msg_bc = reg.record_transfer(twin.twin_id, owner_b, owner_c, transfer_notes="Sale contract #2")
        self.assertTrue(succ_bc, msg_bc)
        self.assertEqual(twin.owner_public_key, owner_c)
        self.assertEqual(len(twin.provenance_chain), 3)

        # Verify chain integrity
        valid, msg, details = reg.verify_twin(twin.twin_id)
        self.assertTrue(valid, msg)

        # Tampering with block hash breaks chain
        twin.provenance_chain[1]["prev_block_hash"] = "deadbeef" * 8
        valid_bad, msg_bad, _ = reg.verify_twin(twin.twin_id)
        self.assertFalse(valid_bad)
        self.assertIn("Merkle chain broken", msg_bad)

    def test_05_multisig_escrow_initialization_and_locks(self):
        """Verifies 3-of-4 multisig escrow non-custodial lock hash creation."""
        mgr = MultisigEscrowManager()
        buyer = _party(0xAA).public_key_hex
        seller = _party(0xBB).public_key_hex
        attestor = _party(0xCC).public_key_hex
        arbitrator = _party(0xDD).public_key_hex

        contract = mgr.create_contract(
            twin_id="twin_supercomputer_cluster",
            amount_usd=120_000.0,
            buyer_pubkey=buyer,
            seller_pubkey=seller,
            attestor_pubkey=attestor,
            arbitrator_pubkey=arbitrator,
        )

        self.assertEqual(contract.status, EscrowStatus.COLLATERAL_LOCKED.value)
        self.assertEqual(contract.amount_usd, 120_000.0)
        self.assertEqual(len(contract.lock_hash), 128)
        self.assertEqual(len(contract.signatures), 0)

    def test_06_multisig_escrow_3_of_4_quorum_settlement(self):
        """Verifies 3-of-4 quorum settlement triggers automated release to seller."""
        mgr = MultisigEscrowManager()
        p_buyer, p_seller, p_attestor, p_arbitrator = _party(0x11), _party(0x22), _party(0x33), _party(0x44)
        buyer, seller, attestor, arbitrator = (p.public_key_hex for p in (p_buyer, p_seller, p_attestor, p_arbitrator))

        contract = mgr.create_contract(
            twin_id="twin_quantum_sensor_node",
            amount_usd=45000.0,
            buyer_pubkey=buyer,
            seller_pubkey=seller,
            attestor_pubkey=attestor,
            arbitrator_pubkey=arbitrator,
        )

        d = contract.contract_digest()
        sig_buyer = _party_sig(p_buyer, d)
        sig_seller = _party_sig(p_seller, d)
        sig_attestor = _party_sig(p_attestor, d)

        # 1st signature (Buyer)
        s1, m1, c1 = mgr.add_signature(contract.escrow_id, EscrowRole.BUYER.value, buyer, sig_buyer)
        self.assertTrue(s1, m1)
        self.assertEqual(c1.status, EscrowStatus.COLLATERAL_LOCKED.value)

        # 2nd signature (Seller)
        s2, m2, c2 = mgr.add_signature(contract.escrow_id, EscrowRole.SELLER.value, seller, sig_seller)
        self.assertTrue(s2, m2)
        self.assertEqual(c2.status, EscrowStatus.COLLATERAL_LOCKED.value)

        # 3rd signature (Attestor) -> Quorum reached!
        s3, m3, c3 = mgr.add_signature(contract.escrow_id, EscrowRole.ATTESTOR.value, attestor, sig_attestor)
        self.assertTrue(s3, m3)
        self.assertEqual(c3.status, EscrowStatus.RELEASED_TO_SELLER.value)
        self.assertIsNotNone(c3.resolved_at)

    def test_07_multisig_escrow_dispute_and_arbitration_award(self):
        """Verifies escrow dispute freeze and binding legal arbitration award execution."""
        mgr = MultisigEscrowManager()
        buyer = _party(0x55).public_key_hex
        seller = _party(0x66).public_key_hex
        p_arbitrator = _party(0x77)
        arbitrator = p_arbitrator.public_key_hex

        contract = mgr.create_contract(
            twin_id="twin_fine_art_monet",
            amount_usd=500_000.0,
            buyer_pubkey=buyer,
            seller_pubkey=seller,
            arbitrator_pubkey=arbitrator,
        )

        # Buyer files dispute
        d_succ, d_msg = mgr.file_dispute(contract.escrow_id, "BUYER", "Canvas provenance gap discovered")
        self.assertTrue(d_succ, d_msg)
        self.assertEqual(contract.status, EscrowStatus.DISPUTED.value)

        # Arbitrator rules 60% buyer refund / 40% seller payout
        award_digest = hashlib.sha3_512(
            f"ARBITRATION_AWARD::{contract.escrow_id}::60.00::40.00".encode("utf-8")
        ).hexdigest()
        arb_sig = _party_sig(p_arbitrator, award_digest)

        succ_award, msg_award, resolved_c = mgr.resolve_arbitration_award(
            escrow_id=contract.escrow_id,
            arbitrator_pubkey=arbitrator,
            arbitrator_signature=arb_sig,
            buyer_share_pct=60.0,
            seller_share_pct=40.0,
        )
        self.assertTrue(succ_award, msg_award)
        self.assertEqual(resolved_c.status, EscrowStatus.ARBITRATED_SPLIT.value)
        self.assertEqual(resolved_c.arbitration_award["buyer_amount_usd"], 300_000.0)
        self.assertEqual(resolved_c.arbitration_award["seller_amount_usd"], 200_000.0)

    def test_08_mirror_statement_creation_and_reputation_stake(self):
        """Verifies mirror-statement epistemic disclosure and reputation stake commitment."""
        engine = MirrorStatementHonestyEngine()
        declarant = "04" + "88" * 32

        disclosures = [
            AssetDisclosureItem(
                item_category="PHYSICAL_CONDITION",
                declared_state="Excellent refurbished condition",
                epistemic_confidence=0.98,
                known_defects=["Micro-scratch on bezel lower left"],
            ),
            AssetDisclosureItem(
                item_category="PROVENANCE_HISTORY",
                declared_state="Single owner since 2018",
                epistemic_confidence=0.95,
                known_defects=[],
            ),
        ]

        stmt = engine.create_mirror_statement(
            twin_id="twin_asset_luxury_watch_09",
            declarant_pubkey=declarant,
            disclosures=disclosures,
            reputation_stake_amount_usd=15_000.0,
        )

        self.assertEqual(stmt.reputation_stake_amount_usd, 15_000.0)
        self.assertEqual(stmt.forfeiture_status, "IN_GOOD_STANDING")
        self.assertEqual(len(stmt.statement_digest), 128)

        # Invalid epistemic confidence > 1.0 rejected
        bad_disclosures = [
            AssetDisclosureItem("LEGAL_TITLE", "Clear title", 1.25, [])
        ]
        with self.assertRaises(ValueError):
            engine.create_mirror_statement("twin_bad", declarant, bad_disclosures)

    def test_09_mirror_statement_audit_discrepancy_and_stake_slashing(self):
        """Verifies automated reputation stake slashing upon proven omission of material defects."""
        engine = MirrorStatementHonestyEngine()
        declarant = "04" + "99" * 32

        stmt = engine.create_mirror_statement(
            twin_id="twin_jet_engine_sn01",
            declarant_pubkey=declarant,
            disclosures=[
                AssetDisclosureItem(
                    item_category="PHYSICAL_CONDITION",
                    declared_state="Turbine rotor in factory-spec operating tolerance",
                    epistemic_confidence=0.99,
                    known_defects=[],
                )
            ],
            reputation_stake_amount_usd=20_000.0,
        )

        # Forensic metallurgical ultrasound audit detects undisclosed hairline crack
        observed_audit = [{
            "item_category": "PHYSICAL_CONDITION",
            "found_defect": "Hairline fatigue fracture on stage-3 blade",
            "severity": "CRITICAL",
        }]

        violation, slashed, reason, details = engine.evaluate_audit_discrepancy(stmt.statement_id, observed_audit)
        self.assertTrue(violation)
        self.assertEqual(slashed, 20_000.0)  # 100% slashed for CRITICAL
        self.assertEqual(stmt.forfeiture_status, "FORFEITED")
        self.assertEqual(stmt.reputation_stake_amount_usd, 0.0)

    def test_10_sovereign_fx_rates_and_pqc_oracle_signatures(self):
        """Verifies post-quantum signed FX rate quotes across sovereign fiat and tokenized gold."""
        oracle = SovereignFXOracle()
        quote = oracle.get_rate("USD/CHF", ttl_seconds=300)

        self.assertEqual(quote.pair, "USD/CHF")
        self.assertGreater(quote.rate, 0.5)
        self.assertGreater(quote.ask, quote.bid)
        self.assertTrue(oracle.verify_quote(quote))

        # Check tokenized gold feed
        gold_quote = oracle.get_rate("XAUT/USD")
        self.assertGreater(gold_quote.rate, 2000.0)
        self.assertTrue(oracle.verify_quote(gold_quote))

    def test_11_institutional_rate_lock_agreement(self):
        """Verifies institutional bounded-slippage rate locking for zero-custody escrows."""
        oracle = SovereignFXOracle()
        lock_engine = InstitutionalRateLockEngine(oracle)

        lock = lock_engine.lock_rate(
            escrow_id="esc_fx_institutional_01",
            base_currency="USD",
            target_currency="EUR",
            base_amount=100_000.0,
            duration_seconds=1800,
            max_slippage_bps=20,
        )

        self.assertEqual(lock.status, "LOCKED")
        self.assertEqual(lock.base_currency, "USD")
        self.assertEqual(lock.target_currency, "EUR")
        self.assertAlmostEqual(lock.target_amount, 100_000.0 * lock.locked_rate, places=2)
        self.assertEqual(len(lock.lock_signature), 9254)

    def test_12_cross_border_customs_and_dual_sovereign_sanctions(self):
        """Verifies bilateral customs manifest hashing and sanctions clearance screening."""
        engine = CrossBorderComplianceEngine()

        # 1. Clean bilateral trade (US -> GB)
        manifest_clean = engine.evaluate_transaction("US", "GB", "8471.50.00", 150_000.0)
        self.assertTrue(manifest_clean.sanctions_clearance)
        self.assertEqual(len(manifest_clean.tariff_schedule_hash), 128)
        self.assertEqual(len(manifest_clean.compliance_certificate_hash), 128)

        # 2. Prohibited sanctions vector (US -> KP)
        manifest_blocked = engine.evaluate_transaction("US", "KP", "8471.50.00", 150_000.0)
        self.assertFalse(manifest_blocked.sanctions_clearance)

    def test_13_rest_api_twins_and_puf_endpoints(self):
        """Verifies digital twin and PUF tag REST API endpoints."""
        owner = _party(0xAA).public_key_hex

        # 1. Register twin
        resp_twin = self.client.post(
            "/v1/stamp/twins",
            headers=self.api_headers,
            json={
                "asset_name": "Quantum Optical Sensor QO-88",
                "asset_type": "AEROSPACE_COMPONENT",
                "puf_fingerprint": "puf_sensor_die_0x123abc",
                "owner_pubkey": owner,
                "jurisdiction": "CH-ZURICH",
                "metadata": {"spec": "MIL-STD-810H"},
            },
        )
        self.assertEqual(resp_twin.status_code, 200, resp_twin.text)
        twin_data = resp_twin.json()["twin"]
        twin_id = twin_data["twin_id"]
        self.assertEqual(twin_data["asset_name"], "Quantum Optical Sensor QO-88")

        # 2. Get twin
        resp_get = self.client.get(f"/v1/stamp/twins/{twin_id}")
        self.assertEqual(resp_get.status_code, 200)
        self.assertEqual(resp_get.json()["twin"]["twin_id"], twin_id)

        # 3. List twins
        resp_list = self.client.get("/v1/stamp/twins")
        self.assertEqual(resp_list.status_code, 200)
        self.assertGreater(len(resp_list.json()["twins"]), 0)

        # 4. Verify twin binding
        resp_ver = self.client.get(f"/v1/stamp/verify/{twin_id}")
        self.assertEqual(resp_ver.status_code, 200)
        self.assertTrue(resp_ver.json()["is_valid"])

        # 5. Enroll PUF tag
        resp_puf = self.client.post(
            "/v1/stamp/puf-enroll",
            headers=self.api_headers,
            json={
                "twin_id": twin_id,
                "asset_serial": "SN-QO-88-2026",
                "nominal_impedance_ohms": 50.0,
                "tolerance_pct": 5.0,
            },
        )
        self.assertEqual(resp_puf.status_code, 200)
        self.assertIn("certificate_id", resp_puf.json()["puf_certificate"])

    def test_14_rest_api_escrow_and_arbitration_lifecycle(self):
        """Verifies complete escrow creation, signing, and dispute REST lifecycle."""
        owner = _party(0x11).public_key_hex
        p_buyer, p_arbitrator = _party(0x22), _party(0x44)
        buyer, arbitrator = p_buyer.public_key_hex, p_arbitrator.public_key_hex
        attestor = _party(0x33).public_key_hex

        # Setup twin first
        twin = stamp_pipeline.register_digital_twin(
            asset_name="Industrial 3D Metal Printer",
            asset_type="PHYSICAL_COMMODITY",
            puf_fingerprint="puf_printer_die_0x99",
            owner_pubkey=owner,
        )

        # 1. Create Escrow
        resp_esc = self.client.post(
            "/v1/stamp/escrow",
            headers=self.api_headers,
            json={
                "twin_id": twin.twin_id,
                "amount_usd": 75_000.0,
                "buyer_pubkey": buyer,
                "seller_pubkey": owner,
                "attestor_pubkey": attestor,
                "arbitrator_pubkey": arbitrator,
            },
        )
        self.assertEqual(resp_esc.status_code, 200, resp_esc.text)
        escrow_id = resp_esc.json()["contract"]["escrow_id"]

        # 2. Get Escrow
        resp_get = self.client.get(f"/v1/stamp/escrow/{escrow_id}")
        self.assertEqual(resp_get.status_code, 200)
        self.assertEqual(resp_get.json()["contract"]["amount_usd"], 75_000.0)

        # 3. Add Buyer signature
        contract = stamp_pipeline.escrow_manager.get_contract(escrow_id)
        d = contract.contract_digest()
        sig_buyer = _party_sig(p_buyer, d)

        resp_sign = self.client.post(
            f"/v1/stamp/escrow/{escrow_id}/sign", headers=self.api_headers,
            json={
                "role": "BUYER",
                "signer_pubkey": buyer,
                "signature": sig_buyer,
            },
        )
        # P0 resolved: real ML-DSA-87 party verification is live.
        self.assertEqual(resp_sign.status_code, 200, resp_sign.text)
        self.assertEqual(len(stamp_pipeline.escrow_manager.get_contract(escrow_id).signatures), 1)

        # 4. File dispute
        resp_disp = self.client.post(
            f"/v1/stamp/escrow/{escrow_id}/dispute", headers=self.api_headers,
            json={
                "plaintiff_role": "BUYER",
                "reason": "Printer extruder damaged during shipping transit",
            },
        )
        self.assertEqual(resp_disp.status_code, 200)

        # 5. Arbitrate dispute
        award_digest = hashlib.sha3_512(
            f"ARBITRATION_AWARD::{escrow_id}::50.00::50.00".encode("utf-8")
        ).hexdigest()
        sig_arb = _party_sig(p_arbitrator, award_digest)

        resp_arb = self.client.post(
            f"/v1/stamp/escrow/{escrow_id}/arbitrate", headers=self.api_headers,
            json={
                "arbitrator_pubkey": arbitrator,
                "arbitrator_signature": sig_arb,
                "buyer_share_pct": 50.0,
                "seller_share_pct": 50.0,
            },
        )
        # P0 resolved: arbitration verifies real ML-DSA-87 arbitrator signatures.
        self.assertEqual(resp_arb.status_code, 200, resp_arb.text)
        self.assertEqual(stamp_pipeline.escrow_manager.get_contract(escrow_id).status, "ARBITRATED_SPLIT")

    def test_15_rest_api_cross_border_mirror_fx_and_status(self):
        """Verifies cross-border customs, mirror-statement, FX rate locking and system status."""
        # 1. Customs compliance manifest
        resp_manifest = self.client.post(
            "/v1/stamp/cross-border/manifest",
            headers=self.api_headers,
            json={
                "export_jurisdiction": "CH",
                "import_jurisdiction": "SG",
                "commodity_hs_code": "8542.31.00",
                "asset_valuation_usd": 250_000.0,
            },
        )
        self.assertEqual(resp_manifest.status_code, 200)
        self.assertTrue(resp_manifest.json()["manifest"]["sanctions_clearance"])

        # 2. Mirror statement & evaluation
        declarant = "04" + "77" * 32
        resp_stmt = self.client.post(
            "/v1/stamp/mirror-statement", headers=self.api_headers,
            json={
                "twin_id": "twin_fx_test_01",
                "declarant_pubkey": declarant,
                "disclosures": [
                    {
                        "item_category": "AUTHENTICITY",
                        "declared_state": "Certified by manufacturer",
                        "epistemic_confidence": 0.99,
                        "known_defects": [],
                    }
                ],
                "reputation_stake_amount_usd": 10_000.0,
            },
        )
        self.assertEqual(resp_stmt.status_code, 200)
        stmt_id = resp_stmt.json()["statement"]["statement_id"]

        # 3. Evaluate mirror honesty
        resp_eval = self.client.post(
            "/v1/stamp/mirror-statement/evaluate", headers=self.api_headers,
            json={
                "statement_id": stmt_id,
                "observed_audits": [
                    {"item_category": "AUTHENTICITY", "found_defect": "Serial number replica etching", "severity": "CRITICAL"}
                ],
            },
        )
        self.assertEqual(resp_eval.status_code, 200)
        self.assertTrue(resp_eval.json()["violation_detected"])

        # 4. FX rates & rate lock
        resp_fx = self.client.get("/v1/stamp/fx/rates")
        self.assertEqual(resp_fx.status_code, 200)
        self.assertIn("USD/EUR", resp_fx.json()["rates"])

        resp_lock = self.client.post(
            "/v1/stamp/fx/lock-rate", headers=self.api_headers,
            json={
                "escrow_id": "esc_test_lock_01",
                "base_currency": "USD",
                "target_currency": "CHF",
                "base_amount": 50_000.0,
                "duration_seconds": 1800,
                "max_slippage_bps": 15,
            },
        )
        self.assertEqual(resp_lock.status_code, 200)
        self.assertEqual(resp_lock.json()["rate_lock"]["status"], "LOCKED")

        # 5. System status
        resp_status = self.client.get("/v1/stamp/status")
        self.assertEqual(resp_status.status_code, 200)
        self.assertEqual(resp_status.json()["pipeline_status"]["status"], "OPERATIONAL")


if __name__ == "__main__":
    unittest.main()

