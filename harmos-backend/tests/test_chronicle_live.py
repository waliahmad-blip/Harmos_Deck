# -*- coding: utf-8 -*-
"""Harmos Chronicle Live Deep Verification Test Suite
USPTO Patent Application #63/915,788 | MLTA Layer 4 (Sovereign Audit Ledger & ZKML Engine)
Title: Immutable Cryptographic Flight Recorder, Multi-Parent Merkle-DAG,
       Poseidon-BN254 ZKML Proof System, and Cross-Chain State Anchoring.
"""
import hashlib
import json
import os
import sys
import time
import unittest
from typing import Any, Dict
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

# Ensure harmos backend is in sys.path
sys.path.insert(0, r"C:\Harmos AI\harmos-backend\src")

from harmos.deps import get_db
from harmos.main import app
from harmos.services.chronicle_service import (
    AuditChannel,
    AuditChannelEngine,
    AuditEventRecord,
    BN254ScalarField,
    ChannelNotFoundError,
    ChannelSensitivity,
    ChannelTamperDetectedError,
    ChronicleCryptoEngine,
    ChroniclePipeline,
    CircuitVerificationStatus,
    CrossChainAnchorEngine,
    CrossChainTarget,
    DAGCycleDetectedError,
    EVMAnchorSerializer,
    EpochCheckpointer,
    InclusionProofEngine,
    MerkleDAGEngine,
    ModelRegistry,
    PoseidonSpongeEmulation,
    ZKMLVerificationEngine,
    ZKProofSystem,
    chronicle_pipeline,
)


class TestChronicleLiveDeep(unittest.TestCase):
    """Deep verification test suite for Harmos Chronicle Ledger and ZKML Engine."""

    @classmethod
    def setUpClass(cls):
        """Configure mock database session and FastAPI test client."""
        async def mock_get_db():
            mock_session = AsyncMock()
            mock_session.add = lambda x: None
            mock_session.commit = AsyncMock()
            mock_session.rollback = AsyncMock()
            mock_session.refresh = AsyncMock()
            mock_result = AsyncMock()
            mock_result.scalar = lambda: 0
            mock_result.scalar_one_or_none = lambda: None
            mock_result.scalars = lambda: AsyncMock(all=lambda: [])
            mock_session.execute = AsyncMock(return_value=mock_result)
            yield mock_session

        app.dependency_overrides[get_db] = mock_get_db
        cls.client = TestClient(app)
        # Phase 4A hardening: forged/legacy API keys are rejected with 401.
        # Register a real tenant and issue a real key through the auth plane.
        email = "core+chronicle@harmos.ai"
        password = "Chr0nicle!Audit#2026"
        cls.client.post("/v1/auth/register", json={
            "email": email, "password": password,
            "tenant_name": "Chronicle Audit", "plan": "enterprise"})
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
            json={"label": "chronicle-live-suite", "scopes": ["read", "write"], "is_test": True},
        )
        cls.api_headers = {"X-Harmos-API-Key": r.json()["api_key"]}

    def setUp(self):
        """Instantiate an isolated Chronicle pipeline for unit tests."""
        self.pipeline = ChroniclePipeline(epoch_size=10)

    def test_01_channel_initialization_and_genesis(self):
        """Verifies that all 8 segregated audit streams initialize with distinct genesis seeds."""
        channel_engine = AuditChannelEngine()
        for ch in AuditChannel:
            state = channel_engine.get_channel_state(ch)
            self.assertEqual(state.channel, ch)
            self.assertEqual(state.event_count, 0)
            self.assertTrue(len(state.genesis_hash) == 128)
            self.assertEqual(state.tip_leaf_hash, state.genesis_hash)

        with self.assertRaises(ChannelNotFoundError):
            channel_engine.get_channel_state("INVALID_STREAM")

    def test_02_record_event_and_hash_chaining(self):
        """Verifies atomic event recording, canonical double-SHA256 leaf hashing, and chain linkage."""
        channel_engine = AuditChannelEngine()

        rec1 = channel_engine.record_event(
            channel=AuditChannel.AUTH,
            event_type="SESSION_ESTABLISHED",
            actor="agent_harmos_eval_01",
            payload={"session_id": "sess_abc123", "did": "did:harmos:validator_7"},
        )
        self.assertEqual(rec1.channel, "AUTH")
        self.assertTrue(rec1.leaf_hash)
        self.assertTrue(rec1.pqc_signature)

        rec2 = channel_engine.record_event(
            channel=AuditChannel.AUTH,
            event_type="SESSION_KEY_ROTATED",
            actor="agent_harmos_eval_01",
            payload={"session_id": "sess_abc123", "key_version": 2},
        )
        self.assertEqual(rec2.previous_leaf_hash, rec1.leaf_hash)

        is_valid, count, tip = channel_engine.verify_channel_integrity(AuditChannel.AUTH)
        self.assertTrue(is_valid)
        self.assertEqual(count, 2)
        self.assertEqual(tip, rec2.leaf_hash)

    def test_03_channel_tamper_detection(self):
        """Verifies that retroactive tampering with payload or leaf hash raises ChannelTamperDetectedError."""
        channel_engine = AuditChannelEngine()
        rec1 = channel_engine.record_event(
            channel=AuditChannel.OVERRIDES,
            event_type="EMERGENCY_OVERRIDE",
            actor="operator_dual_01",
            payload={"justification": "Firewall tripwire recovery", "operator_id": "op_9"},
        )
        rec2 = channel_engine.record_event(
            channel=AuditChannel.OVERRIDES,
            event_type="BYPASS_ENGAGED",
            actor="operator_dual_02",
            payload={"justification": "Bypassing escrow timeout", "operator_id": "op_12"},
        )
        state = channel_engine.get_channel_state(AuditChannel.OVERRIDES)
        state.events[0].previous_leaf_hash = "f" * 64
        with self.assertRaises(ChannelTamperDetectedError):
            channel_engine.verify_channel_integrity(AuditChannel.OVERRIDES)

    def test_04_merkle_dag_multi_parent_and_acyclicity(self):
        """Verifies multi-parent linking, topological sort, and cycle detection."""
        dag = MerkleDAGEngine()
        n1 = dag.add_node(event_id="e1", channel="TOOLS", payload_hash="a" * 64, parent_hashes=[dag.genesis_id])
        n2 = dag.add_node(event_id="e2", channel="SYNOD", payload_hash="b" * 64, parent_hashes=[dag.genesis_id])
        n3 = dag.add_node(event_id="e3", channel="ESCROW", payload_hash="c" * 64, parent_hashes=[n1.node_id, n2.node_id])

        self.assertEqual(set(n3.parent_hashes), {n1.node_id, n2.node_id})
        self.assertEqual(n3.height, 2)

        topo = dag.get_topological_order()
        self.assertIn(dag.genesis_id, topo)
        self.assertTrue(topo.index(n1.node_id) < topo.index(n3.node_id))
        self.assertTrue(topo.index(n2.node_id) < topo.index(n3.node_id))

        with self.assertRaises(DAGCycleDetectedError):
            dag._detect_cycle_hazard(candidate_id=n1.node_id, proposed_parents=[n3.node_id])

    def test_05_merkle_dag_lowest_common_ancestor(self):
        """Verifies lowest common ancestor (LCA) resolution between diverging DAG branches."""
        dag = MerkleDAGEngine()
        base = dag.add_node(event_id="base", channel="AUTH", payload_hash="0" * 64)
        branch_a = dag.add_node(event_id="ba", channel="TOOLS", payload_hash="1" * 64, parent_hashes=[base.node_id])
        branch_b = dag.add_node(event_id="bb", channel="SYNOD", payload_hash="2" * 64, parent_hashes=[base.node_id])

        lca = dag.find_lowest_common_ancestor(branch_a.node_id, branch_b.node_id)
        self.assertEqual(lca, base.node_id)

    def test_06_inclusion_and_exclusion_proofs(self):
        """Verifies logarithmic sibling inclusion proofs and sorted exclusion non-membership proofs."""
        leaves = [hashlib.sha256(f"LEAF_{i}".encode("ascii")).hexdigest() for i in range(8)]
        root = InclusionProofEngine.get_merkle_root(leaves)

        proof = InclusionProofEngine.generate_inclusion_proof(leaves, 3)
        self.assertTrue(proof.verified)
        self.assertEqual(proof.target_leaf_hash, leaves[3])
        self.assertEqual(len(proof.audit_path), 3)

        proof.target_leaf_hash = "f" * 64
        self.assertFalse(InclusionProofEngine.verify_inclusion_proof(proof))

        sorted_leaves = sorted(leaves)
        non_existent_hash = "0000000000000000000000000000000000000000000000000000000000000001"
        exclusion_proof = InclusionProofEngine.generate_exclusion_proof(sorted_leaves, non_existent_hash)
        self.assertTrue(exclusion_proof.verified)


    def test_07_tree_consistency_proof(self):
        """Verifies append-only consistency between snapshot M=4 and snapshot N=8."""
        leaves = [hashlib.sha256(f"SNAP_{i}".encode("ascii")).hexdigest() for i in range(8)]
        cons_proof = InclusionProofEngine.generate_consistency_proof(4, 8, leaves)
        self.assertTrue(cons_proof.verified)
        self.assertEqual(cons_proof.tree_size_1, 4)
        self.assertEqual(cons_proof.tree_size_2, 8)

    def test_08_cross_chain_evm_anchor(self):
        """Verifies EIP-712 structured hashing, Solidity ABI calldata, and method selector."""
        anchor_engine = CrossChainAnchorEngine()
        packet = anchor_engine.generate_anchor(
            epoch_index=1,
            state_root_hash="0x" + "a" * 64,
            dag_tip_hash="0x" + "b" * 64,
            target_chain=CrossChainTarget.ETHEREUM_EVM,
            jurisdiction_mask=3,
        )
        self.assertEqual(packet.target_chain, "ETHEREUM_EVM")
        self.assertTrue(packet.commitment_hash.startswith("0x") or len(packet.commitment_hash) == 64)
        self.assertTrue(packet.encoded_payload.startswith("0x"))
        self.assertTrue(packet.pqc_signature)

        selector = packet.rail_details["method_selector"]
        self.assertEqual(len(selector), 10)

    def test_09_cross_chain_bitcoin_taproot_and_cosmos_and_solana(self):
        """Verifies Bitcoin Taproot OP_RETURN, Cosmos ICS-23, and Solana Borsh encoding."""
        anchor_engine = CrossChainAnchorEngine()

        btc_packet = anchor_engine.generate_anchor(
            epoch_index=5,
            state_root_hash="c" * 64,
            dag_tip_hash="d" * 64,
            target_chain=CrossChainTarget.BITCOIN_TAPROOT,
        )
        self.assertTrue(btc_packet.encoded_payload.startswith("6a20"))
        self.assertTrue(btc_packet.rail_details["taproot_output_key_hex"])

        cosmos_packet = anchor_engine.generate_anchor(
            epoch_index=5,
            state_root_hash="c" * 64,
            dag_tip_hash="d" * 64,
            target_chain=CrossChainTarget.COSMOS_IBC,
        )
        self.assertIn("ics23:ExistenceProof", cosmos_packet.encoded_payload)

        sol_packet = anchor_engine.generate_anchor(
            epoch_index=5,
            state_root_hash="c" * 64,
            dag_tip_hash="d" * 64,
            target_chain=CrossChainTarget.SOLANA_ANCHOR,
        )
        self.assertEqual(len(sol_packet.rail_details["account_discriminator_hex"]), 16)

    def test_10_zkml_groth16_and_plonk_verification(self):
        """Verifies neural model registry, Groth16 bilinear pairing checks, and anti-drift quantization."""
        zkml_engine = ZKMLVerificationEngine()

        proof = zkml_engine.generate_accelerated_proof(
            input_digest=hashlib.sha256(b"TENSOR_IN").hexdigest(),
            output_digest=hashlib.sha256(b"TENSOR_OUT").hexdigest(),
            risk_score=20,
            max_risk_allowed=50,
            hardware_profile="CPU_SIMD_AVX",
        )
        res = zkml_engine.verify_zkml_proof(proof)
        self.assertTrue(res.is_valid)
        self.assertEqual(res.verification_status, CircuitVerificationStatus.VALID_CONSTITUTIONAL_CIRCUIT.value)
        self.assertTrue(res.attestation_signature)

        proof["risk_score"] = 85
        res_overflow = zkml_engine.verify_zkml_proof(proof)
        self.assertFalse(res_overflow.is_valid)
        self.assertEqual(res_overflow.verification_status, CircuitVerificationStatus.QUANTIZATION_OVERFLOW.value)


    def test_11_epoch_rolling_checkpoint_and_pqc(self):
        """Verifies discrete epoch rollover, composite root computation, and PQC signatures."""
        checkpointer = EpochCheckpointer(epoch_size=5)
        cp = checkpointer.seal_epoch(
            dag_tip_hash="0x" + "1" * 64,
            channel_tips={"AUTH": "2" * 64, "SYNOD": "3" * 64},
            event_count=5,
            start_block=0,
            end_block=5,
        )
        self.assertEqual(cp.epoch_index, 1)
        self.assertEqual(cp.event_count, 5)
        self.assertTrue(cp.epoch_root_hash)
        self.assertTrue(cp.pqc_signature)

        self.assertTrue(EpochCheckpointer.verify_epoch_signature(cp))

    def test_12_full_pipeline_end_to_end(self):
        """Verifies end-to-end event ingestion, DAG synchronization, proofs, and telemetry."""
        e1 = self.pipeline.record_event(
            channel=AuditChannel.TOOLS,
            event_type="TOOL_CALLED",
            actor="agent_conclave_worker",
            payload={"tool_name": "execute_settlement", "target": "0x1234"},
        )
        e2 = self.pipeline.record_event(
            channel=AuditChannel.SYNOD,
            event_type="QUORUM_DECIDED",
            actor="synod_chamber_01",
            payload={"verdict": "APPROVED", "quorum_score": 98},
        )

        events = self.pipeline.get_channel_events(channel=AuditChannel.TOOLS)
        self.assertGreaterEqual(len(events), 1)

        proof = self.pipeline.generate_channel_inclusion_proof(channel=AuditChannel.TOOLS, event_id=e1.event_id)
        self.assertTrue(self.pipeline.verify_inclusion_proof(proof))

        packet = self.pipeline.generate_cross_chain_anchor(epoch_index=0, target_chain=CrossChainTarget.ETHEREUM_EVM)
        self.assertTrue(packet.anchor_id)

        telemetry = self.pipeline.get_system_telemetry()
        self.assertGreaterEqual(telemetry.total_events_recorded, 2)
        self.assertGreaterEqual(telemetry.total_dag_nodes, 2)
        self.assertEqual(telemetry.pqc_algorithm, "NIST FIPS 204 ML-DSA-87")

    def test_13_rest_api_channels_and_events_recording(self):
        """Verify REST API channels list, event appending, and channel events retrieval."""
        ch_resp = self.client.get("/v1/chronicle/channels", headers=self.api_headers)
        self.assertEqual(ch_resp.status_code, 200)
        self.assertEqual(len(ch_resp.json()["channels"]), 8)

        # Record event on TOOLS channel
        event_payload = {
            "channel": "tools",
            "event_type": "SETTLEMENT_EXECUTED",
            "actor": "settlement_engine",
            "payload": {"order_id": "ORD-7701", "amount": 350.0},
        }
        rec_resp = self.client.post("/v1/chronicle/events", json=event_payload, headers=self.api_headers)
        self.assertEqual(rec_resp.status_code, 200)
        rec_data = rec_resp.json()
        self.assertTrue(rec_data["success"])
        self.assertEqual(rec_data["event"]["event_type"], "SETTLEMENT_EXECUTED")

        # Query channel events
        events_resp = self.client.get("/v1/chronicle/channels/tools", headers=self.api_headers)
        self.assertEqual(events_resp.status_code, 200)
        self.assertGreaterEqual(events_resp.json()["events_count"], 1)

    def test_14_rest_api_zkml_verify_and_accelerated_proof(self):
        """Verify REST API ZKML proof generation and circuit verification endpoints."""
        proof_payload = {
            "input_digest": "0x" + "1" * 64,
            "output_digest": "0x" + "2" * 64,
            "risk_score": 15,
            "max_risk_allowed": 40,
            "hardware_profile": "TPU_V5E",
        }
        acc_resp = self.client.post("/v1/zkml/accelerated-proof", json=proof_payload, headers=self.api_headers)
        self.assertEqual(acc_resp.status_code, 200)
        self.assertTrue(acc_resp.json()["success"])

        proof_data = acc_resp.json()["accelerated_proof"]
        verify_resp = self.client.post("/v1/chronicle/zkml/verify", json={"proof": proof_data}, headers=self.api_headers)
        self.assertEqual(verify_resp.status_code, 200)
        self.assertTrue(verify_resp.json()["is_valid"])

    def test_15_rest_api_dag_inclusion_proof_and_cross_chain_anchors(self):
        """Verify REST API Merkle-DAG topology, inclusion proofs, and cross-chain anchor commitments."""
        dag_resp = self.client.get("/v1/chronicle/merkle-dag", headers=self.api_headers)
        self.assertEqual(dag_resp.status_code, 200)
        dag_data = dag_resp.json()
        self.assertIn("composite_dag_root", dag_data)

        # Inclusion proof for genesis node
        target_id = chronicle_pipeline.dag.genesis_id
        inc_resp = self.client.post(
            "/v1/chronicle/inclusion-proof",
            json={"target_node_id": target_id},
            headers=self.api_headers,
        )
        self.assertEqual(inc_resp.status_code, 200)
        self.assertTrue(inc_resp.json()["success"])

        # Cross-chain anchor generation
        anchor_payload = {
            "epoch_index": 0,
            "state_root_hash": "0x" + "a" * 64,
            "target_chain": "ETHEREUM_EVM",
            "jurisdiction_mask": 3,
        }
        anc_resp = self.client.post("/v1/chronicle/anchors/generate", json=anchor_payload, headers=self.api_headers)
        self.assertEqual(anc_resp.status_code, 200)
        self.assertTrue(anc_resp.json()["success"])
        self.assertIn("anchor_packet", anc_resp.json())


if __name__ == "__main__":
    unittest.main()

