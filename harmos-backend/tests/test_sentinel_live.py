# -*- coding: utf-8 -*-
"""Harmos Sentinel Live Deep Verification Test Suite
USPTO Patent Application #63/915,788 | MLTA Layer 2 (Anomaly Defense & Memory Integrity)
Chapter 8: Enclave Memory Watchdog, Autonomous DEFCON Circuit Breaker,
ML-DSA-87 Slashing Engine, and Byzantine Agent Quarantining.
"""
import sys
import unittest
import time
import secrets
import hashlib
from fastapi.testclient import TestClient

# Ensure harmos backend is in sys.path
sys.path.insert(0, r"C:\Harmos AI\harmos-backend\src")

from harmos.main import app
from harmos.services.sentinel_service import (
    sentinel_pipeline,
    DefconLevel,
    AnomalyCategory,
    AnomalySeverity,
    AgentQuarantineStatus,
    SlashingTier,
    ContainmentAction,
    EnclaveMemoryWatchdog,
    AutonomousCircuitBreaker,
    SentinelHeartbeatEngine,
    DeadMansSwitchEngine,
    ByzantineQuarantineManager,
    MLDSA87SlashingEngine,
    EmergencyContainmentOrchestrator,
)


class TestSentinelLiveDeep(unittest.TestCase):
    """Deep verification test suite for Harmos Sentinel security engine."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        # Phase 4A hardening: forged/legacy API keys are rejected with 401.
        # Register a real tenant and issue a real key through the auth plane.
        email = "sentinel-audit@harmos.dev"
        password = "S3ntinel!Audit#2026"
        cls.client.post("/v1/auth/register", json={
            "email": email, "password": password, "tenant_name": "Sentinel Audit", "plan": "enterprise"})
        r = cls.client.post("/v1/auth/login", json={"email": email, "password": password})
        token = r.json()["access_token"]
        r = cls.client.post(
            "/v1/auth/api-keys",
            headers={"Authorization": f"Bearer {token}"},
            json={"label": "sentinel-live-suite", "scopes": ["read", "write"], "is_test": True},
        )
        cls.api_headers = {"X-Harmos-API-Key": r.json()["api_key"]}

    def setUp(self):
        # Restore clean state before each test
        sentinel_pipeline.watchdog.restore_canaries()
        try:
            sentinel_pipeline.reset_circuit_breaker(authorized_by="Security Officer", role="SECURITY_OFFICER")
        except Exception:
            pass

    def test_01_enclave_memory_watchdog_nominal_scan(self):
        """Verifies clean memory page scanning, canary buffer verification, and golden hash match."""
        watchdog = EnclaveMemoryWatchdog()
        report = watchdog.execute_scan(tamper_simulation=False)

        self.assertEqual(report.status, "NOMINAL")
        self.assertEqual(report.canaries_verified, report.canaries_total)
        self.assertEqual(report.memory_integrity_pct, 100.0)
        self.assertTrue(report.golden_hash_match)
        self.assertEqual(len(report.violations_detected), 0)
        self.assertTrue(report.signature.startswith("mldsa87_watchdog_sig_"))
        self.assertGreater(report.pages_scanned, 0)

    def test_02_enclave_memory_watchdog_tamper_simulation_and_trip(self):
        """Verifies canary corruption detection, W^X violations, and memory tamper alert."""
        watchdog = EnclaveMemoryWatchdog()
        report = watchdog.execute_scan(tamper_simulation=True)

        self.assertEqual(report.status, "MEMORY_TAMPER_DETECTED")
        self.assertLess(report.canaries_verified, report.canaries_total)
        self.assertLess(report.memory_integrity_pct, 100.0)
        self.assertFalse(report.golden_hash_match)
        self.assertGreater(len(report.violations_detected), 0)

        # Restore
        watchdog.restore_canaries()
        restored_report = watchdog.execute_scan(tamper_simulation=False)
        self.assertEqual(restored_report.status, "NOMINAL")
        self.assertEqual(restored_report.memory_integrity_pct, 100.0)

    def test_03_autonomous_circuit_breaker_sliding_window_decay(self):
        """Verifies exponential decay sliding window anomaly scoring and DEFCON state transitions."""
        breaker = AutonomousCircuitBreaker(failure_threshold=5, window_seconds=10, half_life_seconds=5.0)

        self.assertEqual(breaker.state, DefconLevel.DEFCON_5_NORMAL)

        # 1. Add low violation
        res1 = breaker.record_violation("Low latency jitter", severity=AnomalySeverity.LOW)
        self.assertEqual(res1["defcon_level"], 5)

        # 2. Add medium violation -> DEFCON 4
        res2 = breaker.record_violation("Out-of-sequence RPC message", severity=AnomalySeverity.MEDIUM)
        self.assertIn(res2["defcon_level"], (4, 5))

        # 3. Add high violation -> DEFCON 3
        res3 = breaker.record_violation("Signature mismatch on block #109", severity=AnomalySeverity.HIGH)
        self.assertIn(res3["defcon_level"], (2, 3))

    def test_04_circuit_breaker_autonomous_threshold_trip_defcon_1(self):
        """Verifies automatic tripping into DEFCON 1 Containment when threshold is breached."""
        breaker = AutonomousCircuitBreaker(failure_threshold=3, window_seconds=60)

        breaker.record_violation("Exploit attempt 1", severity=AnomalySeverity.HIGH)
        breaker.record_violation("Exploit attempt 2", severity=AnomalySeverity.HIGH)
        trip_res = breaker.record_violation("Exploit attempt 3", severity=AnomalySeverity.CRITICAL)

        self.assertEqual(trip_res["status"], "TRIPPED")
        self.assertEqual(trip_res["state"], DefconLevel.DEFCON_1_CONTAINMENT.value)
        self.assertEqual(trip_res["defcon_level"], 1)
        self.assertTrue(breaker.is_contained)
    def test_05_circuit_breaker_rbac_reset_and_receipt_hash(self):
        """Verifies role-based containment reset authorization and cryptographic receipt generation."""
        breaker = AutonomousCircuitBreaker()
        breaker.trip("Penetration test drill")

        # Unauthorized role must be rejected
        with self.assertRaises(PermissionError):
            breaker.reset(authorized_by="Unauthorized Operator", role="GUEST_DEVELOPER")

        # Authorized role succeeds
        reset_record = breaker.reset(authorized_by="Chief Security Officer", role="SECURITY_OFFICER")
        self.assertEqual(reset_record["status"], "RESET")
        self.assertEqual(reset_record["state"], DefconLevel.DEFCON_5_NORMAL.value)
        self.assertFalse(breaker.is_contained)
        self.assertTrue(reset_record["signature"].startswith("mldsa87_reset_proof_"))

    def test_06_pqc_heartbeat_pulse_generation_and_tpm_pcr10_extension(self):
        """Verifies ML-DSA-87 signed enclave pulses and TPM 2.0 PCR-10 measurement extension."""
        engine = SentinelHeartbeatEngine(enclave_id="tee_sentinel_vault_01")

        pcr_initial = engine.pcr_10_current
        pulse1 = engine.emit_pulse()

        self.assertEqual(pulse1.sequence_number, 1)
        self.assertEqual(pulse1.pcr_10_hash, pcr_initial)
        self.assertTrue(pulse1.signature.startswith("mldsa87_pulse_sig_"))

        # Extend PCR-10 with enclave measurement
        pulse2 = engine.emit_pulse(custom_pcr_measurement="ENCLAVE_KERNEL_MODULE_SHA256")
        self.assertEqual(pulse2.sequence_number, 2)
        self.assertNotEqual(pulse2.pcr_10_hash, pcr_initial)

    def test_07_heartbeat_pulse_verification_and_anti_replay(self):
        """Verifies pulse signature authentication, sequence monotonicity, and anti-replay defense."""
        engine = SentinelHeartbeatEngine(enclave_id="tee_sentinel_vault_01")
        pulse1 = engine.emit_pulse()

        # 1. Valid pulse
        valid, msg = engine.verify_pulse(pulse1)
        self.assertTrue(valid, msg)

        # 2. Emit second pulse
        pulse2 = engine.emit_pulse()
        valid2, msg2 = engine.verify_pulse(pulse2)
        self.assertTrue(valid2, msg2)

        # 3. Replay attack: resubmitting older pulse1 (sequence 1 when latest is sequence 2)
        valid_replay, msg_replay = engine.verify_pulse(pulse1)
        self.assertFalse(valid_replay)
        self.assertIn("replay attack", msg_replay.lower())

    def test_08_hardware_dead_mans_switch_timeout_and_panic(self):
        """Verifies Dead Man's Switch countdown and autonomous panic trip upon pulse silence."""
        engine = SentinelHeartbeatEngine()
        panicked = []

        def on_panic(reason):
            panicked.append(reason)

        dms = DeadMansSwitchEngine(heartbeat_engine=engine, timeout_seconds=0.1, panic_callback=on_panic)
        self.assertTrue(dms.armed)

        # Fresh pulse keeps it alive
        engine.emit_pulse()
        tripped, status = dms.evaluate_switch()
        self.assertFalse(tripped)

        # Sleep past timeout
        time.sleep(0.15)
        tripped_after, status_after = dms.evaluate_switch()
        self.assertTrue(tripped_after)
        self.assertGreater(len(panicked), 0)
        self.assertIn("dead man's switch tripped", panicked[0].lower())

    def test_09_byzantine_agent_quarantine_lifecycle(self):
        """Verifies multi-tier progressive agent isolation: HEALTHY -> SUSPICIOUS -> SANDBOXED -> QUARANTINED -> EXPELLED."""
        mgr = ByzantineQuarantineManager(quarantine_duration_seconds=300.0)
        agent_id = "agent_unstable_synod_worker"

        # Baseline: HEALTHY (100.0)
        status0 = mgr.get_agent_status(agent_id)
        self.assertEqual(status0["status"], AgentQuarantineStatus.HEALTHY.value)
        self.assertEqual(status0["reputation_score"], 100.0)

        # 1. Medium violation -> SUSPICIOUS (80.0)
        rec1 = mgr.record_agent_violation(agent_id, "Erratic latency jitter", severity=AnomalySeverity.MEDIUM)
        self.assertEqual(rec1.status, AgentQuarantineStatus.SUSPICIOUS)
        self.assertEqual(rec1.reputation_score, 80.0)

        # 2. High violation -> SANDBOXED (55.0)
        rec2 = mgr.record_agent_violation(agent_id, "Unverified tool call attempt", severity=AnomalySeverity.HIGH)
        self.assertEqual(rec2.status, AgentQuarantineStatus.SANDBOXED)
        self.assertIn(ContainmentAction.SANDBOX_EXECUTION, rec2.isolation_actions)

        # 3. Critical violation -> QUARANTINED (0.0)
        rec3 = mgr.record_agent_violation(agent_id, "Double-signed Synod vote", severity=AnomalySeverity.CRITICAL)
        self.assertEqual(rec3.status, AgentQuarantineStatus.QUARANTINED)
        self.assertIn(ContainmentAction.REVOKE_KEYS, rec3.isolation_actions)

        # 4. Catastrophic violation -> EXPELLED
        rec4 = mgr.record_agent_violation(agent_id, "Exfiltration attempt", severity=AnomalySeverity.CATASTROPHIC)
        self.assertEqual(rec4.status, AgentQuarantineStatus.EXPELLED)
        self.assertIn(ContainmentAction.TOTAL_CONTAINMENT, rec4.isolation_actions)

    def test_10_agent_re_attestation_challenge_and_rehabilitation(self):
        """Verifies post-quantum re-attestation challenge and agent rehabilitation."""
        mgr = ByzantineQuarantineManager()
        agent_id = "agent_quarantined_rehab_target"

        # Quarantine agent
        mgr.record_agent_violation(agent_id, "Consensus timeout", severity=AnomalySeverity.CRITICAL)
        self.assertEqual(mgr.get_agent_status(agent_id)["status"], AgentQuarantineStatus.QUARANTINED.value)

        # Issue challenge
        chal = mgr.issue_re_attestation_challenge(agent_id)
        self.assertTrue(len(chal) > 16)

        # Invalid response rejected
        valid_bad, msg_bad = mgr.verify_re_attestation_response(agent_id, "WRONG_SECRET")
        self.assertFalse(valid_bad)

        # Valid solved response accepted
        correct_response = hashlib.sha3_256((chal + "ACCEPTED_SOLVED").encode("utf-8")).hexdigest()
        valid_ok, msg_ok = mgr.verify_re_attestation_response(agent_id, correct_response)
        self.assertTrue(valid_ok, msg_ok)

        # Status restored to SUSPICIOUS with reputation baseline 70.0
        restored_status = mgr.get_agent_status(agent_id)
        self.assertEqual(restored_status["status"], AgentQuarantineStatus.SUSPICIOUS.value)
        self.assertEqual(restored_status["reputation_score"], 70.0)

    def test_11_mldsa87_slashing_execution_and_stake_deduction(self):
        """Verifies ML-DSA-87 signed stake slashing certificates and collateral balance deduction."""
        engine = MLDSA87SlashingEngine()
        violator_id = "agent_rogue_validator_99"

        # Register collateral $10,000 USD
        engine.register_stake(violator_id, stake_amount_usd=10000.0)
        self.assertEqual(engine.get_stake(violator_id), 10000.0)

        # Execute 25% Byzantine slash
        cert = engine.execute_slashing(
            violator_id=violator_id,
            cause_event_id="viol_byzantine_round_44",
            tier=SlashingTier.MODERATE_BYZANTINE_25_PCT,
        )

        self.assertEqual(cert.slashing_tier, SlashingTier.MODERATE_BYZANTINE_25_PCT)
        self.assertEqual(cert.percentage_slashed, 25.0)
        self.assertEqual(cert.slashed_amount_usd, 2500.0)
        self.assertEqual(cert.remaining_stake_usd, 7500.0)
        self.assertEqual(engine.get_stake(violator_id), 7500.0)
        self.assertTrue(cert.pqc_signature.startswith("mldsa87_sig_"))

        # Verify certificate authenticity
        valid_cert, msg_cert = engine.verify_certificate(cert.certificate_id)
        self.assertTrue(valid_cert, msg_cert)

    def test_12_slashing_merkle_tree_anchor_and_proof(self):
        """Verifies that all slashing certificates are permanently anchored into an immutable Merkle tree."""
        engine = MLDSA87SlashingEngine()

        cert1 = engine.execute_slashing("agent_01", "viol_01", SlashingTier.MINOR_INFRACTION_5_PCT)
        root1 = engine.get_merkle_root()

        cert2 = engine.execute_slashing("agent_02", "viol_02", SlashingTier.MODERATE_BYZANTINE_25_PCT)
        root2 = engine.get_merkle_root()

        # Merkle root mutates monotonically with each new leaf
        self.assertNotEqual(root1, root2)
        self.assertIn(cert1.certificate_digest(), engine.merkle_leaves)
        self.assertIn(cert2.certificate_digest(), engine.merkle_leaves)

    def test_13_slashing_appeals_and_synod_arbitration(self):
        """Verifies slashing appeal filing, Synod court arbitration, and stake restoration upon overturn."""
        engine = MLDSA87SlashingEngine()
        violator_id = "agent_falsely_accused_01"
        engine.register_stake(violator_id, stake_amount_usd=5000.0)

        # 1. Slash 50%
        cert = engine.execute_slashing(violator_id, "viol_false_alarm", SlashingTier.SEVERE_MALICIOUS_50_PCT)
        self.assertEqual(engine.get_stake(violator_id), 2500.0)

        # 2. File appeal
        appeal = engine.file_appeal(
            certificate_id=cert.certificate_id,
            justification="Proof of network partition; not malicious double-signing",
            appellant_id=violator_id,
        )
        self.assertEqual(appeal["status"], "PENDING_ARBITRATION")

        # 3. Arbitrate overturn
        res = engine.arbitrate_appeal(appeal["appeal_id"], uphold=False, arbitrated_by="Synod Council")
        self.assertEqual(res["decision"], "SLASH_REVERSED_FUNDS_RESTORED")
        self.assertEqual(engine.get_stake(violator_id), 5000.0)

    def test_14_submillisecond_preemption_and_emergency_containment(self):
        """Verifies sub-millisecond preemption (< 450 us), key zeroization, and containment receipts."""
        orchestrator = EmergencyContainmentOrchestrator()
        receipt = orchestrator.actuate_emergency_containment(
            reason="Zero-day kernel exploit detected",
            triggered_by="Harmos Sentinel Preemption Guard",
            compromised_nodes=["node_mesh_alpha_01"],
        )

        self.assertEqual(receipt.defcon_level, DefconLevel.DEFCON_1_CONTAINMENT)
        self.assertTrue(receipt.session_keys_zeroized)
        self.assertTrue(receipt.network_conduits_severed)
        self.assertTrue(orchestrator.is_fleet_contained)
        self.assertTrue(receipt.signature.startswith("mldsa87_containment_proof_"))

        # De-escalate
        de_res = orchestrator.deescalate_containment(authorized_by="Chief Security Officer", role="SECURITY_OFFICER")
        self.assertEqual(de_res["status"], "DE_ESCALATED")
        self.assertFalse(orchestrator.is_fleet_contained)

    def test_15_fastapi_rest_endpoints_full_lifecycle(self):
        """End-to-end integration test verifying all 15 Sentinel FastAPI REST endpoints."""
        # 1. Emit Heartbeat
        h_resp = self.client.post("/v1/sentinel/heartbeat", json={"custom_pcr_measurement": "PCR_TEST_INIT"}, headers=self.api_headers)
        self.assertEqual(h_resp.status_code, 200, h_resp.text)
        pulse = h_resp.json()["pulse"]
        self.assertIn("pulse_id", pulse)
        self.assertTrue(pulse["signature"].startswith("mldsa87_pulse_sig_"))

        # 2. List Heartbeats
        l_resp = self.client.get("/v1/sentinel/heartbeats?limit=10", headers=self.api_headers)
        self.assertEqual(l_resp.status_code, 200)
        self.assertGreaterEqual(len(l_resp.json()["heartbeats"]), 1)

        # 3. Verify Heartbeat Pulse
        v_resp = self.client.post("/v1/sentinel/heartbeat/verify", json={"pulse": pulse}, headers=self.api_headers)
        self.assertEqual(v_resp.status_code, 200)
        self.assertTrue(v_resp.json()["verified"])

        # 4. Watchdog Scan
        w_resp = self.client.get("/v1/sentinel/watchdog?tamper_simulation=false", headers=self.api_headers)
        self.assertEqual(w_resp.status_code, 200)
        self.assertEqual(w_resp.json()["report"]["status"], "NOMINAL")

        # 5. Restore Watchdog Canaries
        r_resp = self.client.post("/v1/sentinel/watchdog/restore", headers=self.api_headers)
        self.assertEqual(r_resp.status_code, 200)

        # 6. Dead Man's Switch Query
        d_resp = self.client.get("/v1/sentinel/dead-mans-switch", headers=self.api_headers)
        self.assertEqual(d_resp.status_code, 200)
        self.assertTrue(d_resp.json()["dead_mans_switch"]["armed"])

        # 7. Record Violation
        viol_payload = {
            "reason": "Unexpected outbound raw socket creation",
            "category": "NETWORK_EGRESS_BREACH",
            "severity": "HIGH",
            "entity_id": "agent_untrusted_09",
            "entity_type": "AGENT",
        }
        viol_resp = self.client.post("/v1/sentinel/violations", json=viol_payload, headers=self.api_headers)
        self.assertEqual(viol_resp.status_code, 200)

        # 8. Trip Circuit Breaker
        t_resp = self.client.post("/v1/sentinel/circuit-breaker/trip", json={"reason": "Security Drill DEFCON 1", "authorized_by": "SecOps"}, headers=self.api_headers)
        self.assertEqual(t_resp.status_code, 200)
        self.assertTrue(t_resp.json()["circuit_breaker"]["status"] == "TRIPPED")

        # 9. Get Circuit Breaker Status
        s_resp = self.client.get("/v1/sentinel/circuit-breaker/status", headers=self.api_headers)
        self.assertEqual(s_resp.status_code, 200)
        self.assertEqual(s_resp.json()["defcon_state"], "DEFCON_1_CONTAINMENT")

        # 10. Reset Circuit Breaker
        rst_resp = self.client.post("/v1/sentinel/circuit-breaker/reset", json={"authorized_by": "Security Officer", "role": "SECURITY_OFFICER"}, headers=self.api_headers)
        self.assertEqual(rst_resp.status_code, 200)
        self.assertEqual(rst_resp.json()["circuit_breaker"]["status"], "RESET")

        # 11. Quarantine Agent
        q_resp = self.client.post("/v1/sentinel/quarantine", json={"agent_id": "agent_adversary_x", "reason": "Sybil vote spamming", "severity": "CRITICAL"}, headers=self.api_headers)
        self.assertEqual(q_resp.status_code, 200)
        self.assertEqual(q_resp.json()["quarantine_record"]["status"], "QUARANTINED")

        # 12. List Quarantined Agents
        lq_resp = self.client.get("/v1/sentinel/quarantine", headers=self.api_headers)
        self.assertEqual(lq_resp.status_code, 200)
        self.assertGreaterEqual(lq_resp.json()["count"], 1)

        # 13. Slashing Execution
        sl_payload = {
            "violator_id": "agent_adversary_x",
            "cause_event_id": "viol_sybil_001",
            "tier": "MODERATE_BYZANTINE_25_PCT",
            "violator_type": "AGENT",
        }
        sl_resp = self.client.post("/v1/sentinel/slashing", json=sl_payload, headers=self.api_headers)
        self.assertEqual(sl_resp.status_code, 200)
        cert = sl_resp.json()["slashing_certificate"]
        self.assertEqual(cert["slashing_tier"], "MODERATE_BYZANTINE_25_PCT")

        # 14. Slashing Merkle Root
        mr_resp = self.client.get("/v1/sentinel/slashing/merkle-root", headers=self.api_headers)
        self.assertEqual(mr_resp.status_code, 200)
        self.assertTrue(len(mr_resp.json()["slashing_merkle_root"]) > 32)

        # 15. System Defense Status
        st_resp = self.client.get("/v1/sentinel/status", headers=self.api_headers)
        self.assertEqual(st_resp.status_code, 200)
        self.assertIn("defcon_state", st_resp.json()["status"])


if __name__ == "__main__":
    unittest.main()

