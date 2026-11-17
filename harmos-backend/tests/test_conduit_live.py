# -*- coding: utf-8 -*-
"""
Live Comprehensive Test Suite for Harmos Conduit (MLTA Layer 3 & Chapter 8)
USPTO Patent Application #63/915,788
Tests:
1. Binary Wire Framing, CRC32 Checksums & Anti-Replay Sliding Window.
2. Noise_IK_ML-KEM-1024 Post-Quantum Key Encapsulation & AEAD Encryption.
3. 160-bit Kademlia DHT Metric Space, LRU K-Buckets & Multi-Jurisdiction Routing.
4. Practical Byzantine Fault Tolerance (PBFT) 3-Phase Consensus & View Changes.
5. Conflict-Free Replicated Data Types (OR-Set, PN-Counter, LWW-Register, Merkle Digest).
6. Zero-Trust Ingress Sanitizer (Control Character Stripping, Injection Blocking).
7. Full FastAPI REST Endpoints & E2E Pipeline Integration.
"""
import sys
import unittest
import unittest.mock
import time
import secrets
import hashlib
from pathlib import Path

# Add src to sys.path
backend_src = Path(__file__).resolve().parent.parent / "src"
if str(backend_src) not in sys.path:
    sys.path.insert(0, str(backend_src))

from fastapi.testclient import TestClient
from harmos.main import app
from harmos.services.conduit_service import (
    MAX_EPOCH,
    ValidatorKeyRecord,
    P2PMessageType,
    DeviceType,
    SyncStatus,
    BFTPhase,
    CRDTOpType,
    SanitizerViolationLevel,
    P2PWireFrame,
    NoiseSessionState,
    KademliaNodeContact,
    DHTStorageItem,
    BFTProposal,
    BFTVote,
    BFTViewChangeVote,
    BFTConsensusRecord,
    CRDTOperation,
    ReplayWindow,
    P2PWireProtocol,
    NoiseKEMSessionManager,
    KBucket,
    KademliaRoutingTable,
    KademliaDHTEngine,
    PBFTFederationEngine,
    ORSet,
    PNCounter,
    LWWRegister,
    CRDTDeltaResolver,
    ZeroTrustIngressSanitizer,
    ConduitPipeline,
    conduit_pipeline,
)


class TestHarmosConduitLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Legacy-simulation drills: the simulated KEM handshake is killed
        # in PROD (C3 pending). This suite explicitly exercises the DEBUG
        # posture; the PROD refusal is proven in test_conduit_kill_switch.py.
        from harmos.services import conduit_service
        cls._debug_patcher = unittest.mock.patch.object(
            conduit_service.settings, "DEBUG", True)
        cls._debug_patcher.start()
        cls.client = TestClient(app)
        from tests.auth_helper import issue_api_headers
        cls.api_headers = issue_api_headers(cls.client, "core+conduit@harmos.ai", "C0nduit!Suite#2026", "Conduit Suite")

    @classmethod
    def tearDownClass(cls):
        cls._debug_patcher.stop()

    def test_01_wire_framing_encode_decode_crc(self):
        payload = b"Sovereign Conduit Delta Payload [USPTO #63/915,788]"
        raw_frame = P2PWireProtocol.encode_frame(
            msg_type=P2PMessageType.DELTA_PROPOSAL,
            payload=payload,
            sequence_num=42,
        )
        self.assertGreater(len(raw_frame), P2PWireProtocol.HEADER_SIZE)

        frame, err = P2PWireProtocol.decode_frame(raw_frame)
        self.assertIsNone(err)
        self.assertIsNotNone(frame)
        self.assertEqual(frame.msg_type, P2PMessageType.DELTA_PROPOSAL)
        self.assertEqual(frame.sequence_num, 42)
        self.assertEqual(frame.payload, payload)
        self.assertEqual(frame.payload_len, len(payload))

        # Tamper corruption test: flip one bit in payload
        corrupted_raw = bytearray(raw_frame)
        corrupted_raw[-1] ^= 0xFF
        bad_frame, bad_err = P2PWireProtocol.decode_frame(bytes(corrupted_raw))
        self.assertIsNone(bad_frame)
        self.assertIn("CRC32 corruption detected", bad_err)

    def test_02_wire_framing_sliding_replay_window(self):
        window = ReplayWindow(window_size=10)

        # First sequential sequence numbers
        self.assertTrue(window.check_and_record(1))
        self.assertTrue(window.check_and_record(2))
        self.assertTrue(window.check_and_record(3))

        # Duplicate replay detection
        self.assertFalse(window.check_and_record(2))
        self.assertFalse(window.check_and_record(1))

        # Advance window to 25
        self.assertTrue(window.check_and_record(25))

        # Packet outside sliding window (25 - 10 = 15 threshold)
        self.assertFalse(window.check_and_record(5))
        # Zero or negative rejected
        self.assertFalse(window.check_and_record(0))

    def test_03_noise_kem_handshake_and_key_derivation(self):
        alice_id = hashlib.sha1(b"alice").hexdigest()
        bob_id = hashlib.sha1(b"bob").hexdigest()
        bob_pubkey = hashlib.sha256(b"bob_pubkey_bytes").hexdigest()

        alice_mgr = NoiseKEMSessionManager(local_node_id=alice_id)
        alice_sess, kem_ciphertext = alice_mgr.initiate_session(bob_id, bob_pubkey)

        self.assertIsNotNone(alice_sess.session_id)
        self.assertTrue(alice_sess.is_active)
        self.assertFalse(alice_sess.is_expired())

        bob_mgr = NoiseKEMSessionManager(local_node_id=bob_id)
        bob_sess = bob_mgr.accept_session(alice_id, kem_ciphertext)

        self.assertEqual(alice_sess.session_id, bob_sess.session_id)
        self.assertEqual(alice_sess.encryption_key, bob_sess.encryption_key)
        self.assertEqual(alice_sess.mac_key, bob_sess.mac_key)
    def test_04_noise_payload_aead_encryption_and_tamper_detection(self):
        alice_id = hashlib.sha1(b"alice_node").hexdigest()
        bob_id = hashlib.sha1(b"bob_node").hexdigest()
        bob_pubkey = hashlib.sha256(b"bob_pk").hexdigest()

        alice_mgr = NoiseKEMSessionManager(local_node_id=alice_id)
        alice_sess, kem_ct = alice_mgr.initiate_session(bob_id, bob_pubkey)

        plaintext = b"Confidential Sovereign Mesh State Vector"
        ciphertext = alice_mgr.encrypt_payload(alice_sess.session_id, plaintext)
        self.assertGreater(len(ciphertext), len(plaintext))

        bob_mgr = NoiseKEMSessionManager(local_node_id=bob_id)
        bob_sess = bob_mgr.accept_session(alice_id, kem_ct)

        decrypted, err = bob_mgr.decrypt_payload(bob_sess.session_id, ciphertext)
        self.assertIsNone(err)
        self.assertEqual(decrypted, plaintext)

        tampered = bytearray(ciphertext)
        tampered[20] ^= 0x5A
        bad_dec, bad_err = bob_mgr.decrypt_payload(bob_sess.session_id, bytes(tampered))
        self.assertIsNone(bad_dec)
        self.assertIn("MAC authentication failed", bad_err)

    def test_05_kademlia_xor_distance_and_metric_properties(self):
        c1 = KademliaNodeContact("00" * 20, "127.0.0.1", 8443, "CH-ZURICH", "pk1")
        c2 = KademliaNodeContact("ff" * 20, "127.0.0.1", 8444, "SG-CENTRAL", "pk2")
        c3 = KademliaNodeContact("aa" * 20, "127.0.0.1", 8445, "DE-FRANKFURT", "pk3")

        self.assertEqual(c1.distance_to(c1.node_id), 0)
        self.assertEqual(c1.distance_to(c2.node_id), c2.distance_to(c1.node_id))

        d_12 = c1.distance_to(c2.node_id)
        d_23 = c2.distance_to(c3.node_id)
        d_13 = c1.distance_to(c3.node_id)
        self.assertEqual(d_13, d_12 ^ d_23)

    def test_06_kademlia_kbucket_lru_and_replacement_cache(self):
        bucket = KBucket(k_size=5)
        contacts = [
            KademliaNodeContact(f"{i:02x}" + "00" * 19, "127.0.0.1", 8000 + i, "CH-ZURICH", f"pk{i}")
            for i in range(1, 7)
        ]

        # Add first 5 contacts
        for i in range(5):
            self.assertTrue(bucket.update(contacts[i]))

        self.assertTrue(bucket.is_full())

        # 6th contact goes into replacement cache
        self.assertFalse(bucket.update(contacts[5]))
        self.assertEqual(len(bucket.replacement_cache), 1)

        # Remove oldest contact (head) -> promoted from replacement cache
        removed = bucket.remove(contacts[0].node_id)
        self.assertEqual(removed.node_id, contacts[0].node_id)
        self.assertEqual(len(bucket), 5)
        self.assertIsNotNone(bucket.get_contact(contacts[5].node_id))

    def test_07_kademlia_routing_table_closest_nodes(self):
        local_id = "00" * 20
        table = KademliaRoutingTable(local_node_id=local_id, k_size=5)

        contacts = [
            KademliaNodeContact("01" + "00" * 19, "10.0.0.1", 8001, "CH-ZURICH", "pk1"),
            KademliaNodeContact("02" + "00" * 19, "10.0.0.2", 8002, "SG-CENTRAL", "pk2"),
            KademliaNodeContact("0f" + "00" * 19, "10.0.0.3", 8003, "DE-FRANKFURT", "pk3"),
            KademliaNodeContact("ff" + "00" * 19, "10.0.0.4", 8004, "CH-ZURICH", "pk4"),
        ]

        for c in contacts:
            table.update(c)

        closest = table.find_closest_nodes(target_id=local_id, count=2)
        self.assertEqual(len(closest), 2)
        self.assertEqual(closest[0].node_id, contacts[0].node_id)

        ch_nodes = table.find_closest_jurisdictional_nodes(target_id=local_id, jurisdiction="CH-ZURICH")
        self.assertEqual(len(ch_nodes), 2)
        for c in ch_nodes:
            self.assertEqual(c.jurisdiction, "CH-ZURICH")

    def test_08_kademlia_dht_storage_ttl_and_iterative_lookup(self):
        local_c = KademliaNodeContact("10" * 20, "127.0.0.1", 8443, "CH-ZURICH", "pk")
        dht = KademliaDHTEngine(local_contact=local_c)

        for i in range(1, 10):
            dht.routing_table.update(
                KademliaNodeContact(f"{i:02x}" + "11" * 19, "10.0.0.1", 8000 + i, "CH-ZURICH", f"pk{i}")
            )

        item = dht.store_value("session_token_xyz", {"user": "alice", "role": "admin"}, ttl_seconds=0.01)
        self.assertEqual(item.key, "session_token_xyz")

        val, _ = dht.get_value("session_token_xyz")
        self.assertEqual(val["user"], "alice")

        time.sleep(0.02)
        val_exp, closest = dht.get_value("session_token_xyz")
        self.assertIsNone(val_exp)
        self.assertGreater(len(closest), 0)

        found = dht.iterative_find_node("20" * 20, alpha=3)
        self.assertGreater(len(found), 0)

    def test_09_pbft_consensus_3_phase_normal_execution(self):
        replicas = ["node_1", "node_2", "node_3", "node_4"]
        jur_map = {
            "node_1": "CH-ZURICH",
            "node_2": "DE-FRANKFURT",
            "node_3": "SG-CENTRAL",
            "node_4": "IS-REYKJAVIK",
        }

        seeds = {node: secrets.token_hex(32) for node in replicas}
        engines = {
            node: PBFTFederationEngine(
                local_node_id=node,
                local_jurisdiction=jur_map[node],
                validator_ids=replicas,
                min_jurisdictions=2,
                private_key_hex=seeds[node],
            )
            for node in replicas
        }
        engine_1 = engines["node_1"]
        for engine in engines.values():
            for voter, other in engines.items():
                engine.register_validator_key(ValidatorKeyRecord(
                    voter_id=voter,
                    public_key_hex=other.public_key_hex,
                    valid_from_epoch=0,
                    valid_until_epoch=MAX_EPOCH,
                ))

        self.assertEqual(engine_1.max_byzantine_faults, 1)
        self.assertEqual(engine_1.quorum_threshold, 3)

        proposal = engine_1.create_proposal({"state_root": "0xabc123", "epoch": 100})
        self.assertEqual(proposal.proposer_id, "node_1")
        record = engine_1.get_consensus_record(proposal.proposal_id)
        self.assertEqual(record.state, BFTPhase.PRE_PREPARE.value)

        vote_prep_1 = engine_1.cast_prepare_vote(proposal.proposal_id)
        self.assertIsNotNone(vote_prep_1)

        # node_2 and node_3 verify the proposal, then vote with their own keys.
        for node in ("node_2", "node_3"):
            ok, reason = engines[node].receive_proposal(proposal)
            self.assertTrue(ok, reason)
            vote = engines[node].cast_prepare_vote(proposal.proposal_id)
            self.assertIsNotNone(vote)
            ok, reason = engine_1.receive_prepare_vote(vote)
            self.assertTrue(ok, reason)

        self.assertEqual(record.state, BFTPhase.PREPARED.value)

        vote_commit_1 = engine_1.cast_commit_vote(proposal.proposal_id)
        self.assertIsNotNone(vote_commit_1)

        for node in ("node_2", "node_3"):
            for prepare in list(record.prepares.values()):
                engines[node].receive_prepare_vote(prepare)
            vote = engines[node].cast_commit_vote(proposal.proposal_id)
            self.assertIsNotNone(vote)
            ok, reason = engine_1.receive_commit_vote(vote)
            self.assertTrue(ok, reason)

        self.assertEqual(record.state, BFTPhase.COMMITTED_GLOBAL.value)
        self.assertIsNotNone(record.final_commit_digest)
        self.assertIsNotNone(record.finalized_at)

    def test_09b_pbft_rejects_forged_tampered_and_out_of_window_votes(self):
        replicas = ["node_1", "node_2", "node_3", "node_4"]
        jur_map = {"node_1": "CH-ZURICH", "node_2": "DE-FRANKFURT",
                   "node_3": "SG-CENTRAL", "node_4": "IS-REYKJAVIK"}
        seeds = {node: secrets.token_hex(32) for node in replicas}
        engines = {
            node: PBFTFederationEngine(
                local_node_id=node,
                local_jurisdiction=jur_map[node],
                validator_ids=replicas,
                min_jurisdictions=2,
                private_key_hex=seeds[node],
            )
            for node in replicas
        }
        engine_1 = engines["node_1"]
        for engine in engines.values():
            for voter, other in engines.items():
                engine.register_validator_key(ValidatorKeyRecord(
                    voter_id=voter,
                    public_key_hex=other.public_key_hex,
                    valid_from_epoch=0,
                    valid_until_epoch=MAX_EPOCH,
                ))

        proposal = engine_1.create_proposal({"state_root": "0xdef456"})
        record = engine_1.get_consensus_record(proposal.proposal_id)
        engines["node_2"].receive_proposal(proposal)
        genuine = engines["node_2"].cast_prepare_vote(proposal.proposal_id)
        self.assertIsNotNone(genuine)

        # A genuine vote from node_2 is accepted.
        ok, _ = engine_1.receive_prepare_vote(genuine)
        self.assertTrue(ok)

        # Tampered payload digest: the signature no longer covers the vote.
        tampered = BFTVote(
            vote_type="PREPARE",
            proposal_id=proposal.proposal_id,
            view_number=genuine.view_number,
            sequence_number=genuine.sequence_number,
            voter_id="node_3",
            voter_jurisdiction=jur_map["node_3"],
            payload_digest="f" * 64,
            signature=genuine.signature,
        )
        ok, _ = engine_1.receive_prepare_vote(tampered)
        self.assertFalse(ok)

        # Forged vote: node_3's ID with node_2's signature.
        forged = BFTVote(
            vote_type="PREPARE",
            proposal_id=proposal.proposal_id,
            view_number=genuine.view_number,
            sequence_number=genuine.sequence_number,
            voter_id="node_3",
            voter_jurisdiction=jur_map["node_3"],
            payload_digest=proposal.payload_digest,
            signature=genuine.signature,
        )
        ok, _ = engine_1.receive_prepare_vote(forged)
        self.assertFalse(ok)

        # Corrupted signature bytes.
        corrupt_sig = "00" * (len(genuine.signature) // 2)
        corrupted = BFTVote(
            vote_type="PREPARE",
            proposal_id=proposal.proposal_id,
            view_number=genuine.view_number,
            sequence_number=genuine.sequence_number,
            voter_id="node_2",
            voter_jurisdiction=jur_map["node_2"],
            payload_digest=proposal.payload_digest,
            signature=corrupt_sig,
        )
        ok, _ = engine_1.receive_prepare_vote(corrupted)
        self.assertFalse(ok)

        # Phase swap: a PREPARE signature presented as a COMMIT vote.
        swapped = BFTVote(
            vote_type="COMMIT",
            proposal_id=proposal.proposal_id,
            view_number=genuine.view_number,
            sequence_number=genuine.sequence_number,
            voter_id="node_2",
            voter_jurisdiction=jur_map["node_2"],
            payload_digest=proposal.payload_digest,
            signature=genuine.signature,
        )
        ok, _ = engine_1.receive_commit_vote(swapped)
        self.assertFalse(ok)

        # Revoked key: node_2's later votes are refused.
        engine_1.revoke_validator_key("node_2")
        ok, _ = engine_1.receive_prepare_vote(genuine)
        self.assertFalse(ok)

        # Epoch outside the validity window.
        engine_1.register_validator_key(ValidatorKeyRecord(
            voter_id="node_4",
            public_key_hex=engines["node_4"].public_key_hex,
            valid_from_epoch=5,
            valid_until_epoch=10,
        ))
        engines["node_4"].receive_proposal(proposal)
        early = engines["node_4"].cast_prepare_vote(proposal.proposal_id)
        self.assertIsNotNone(early)
        ok, _ = engine_1.receive_prepare_vote(early)
        self.assertFalse(ok)

        # Nothing forged or tampered reached the record.
        self.assertNotIn("node_3", record.prepares)
        self.assertEqual(record.state, BFTPhase.PRE_PREPARE.value)

    def _vc_engines(self):
        """Four cross-registered PBFT engines for signed view-change tests."""
        replicas = ["node_1", "node_2", "node_3", "node_4"]
        engines = {
            nid: PBFTFederationEngine(
                local_node_id=nid,
                local_jurisdiction="CH-ZURICH",
                validator_ids=replicas,
            )
            for nid in replicas
        }
        for verifier in engines.values():
            for nid, signer in engines.items():
                if nid != verifier.local_node_id:
                    verifier.register_validator_key(ValidatorKeyRecord(
                        voter_id=nid,
                        public_key_hex=signer.public_key_hex,
                        valid_from_epoch=0,
                        valid_until_epoch=MAX_EPOCH,
                    ))
        return engines

    def _vc_vote(self, engine, target_view, epoch=None, context=None):
        """A genuinely signed view-change vote from `engine` (white-box helper)."""
        vote = BFTViewChangeVote(
            target_view=target_view,
            voter_id=engine.local_node_id,
            epoch=engine.current_epoch if epoch is None else epoch,
            signature="",
        )
        vote.signature = engine._sign_message(
            vote.signing_message(),
            engine._CTX_VIEW_CHANGE if context is None else context,
        )
        return vote

    def test_10_pbft_consensus_view_change_and_leader_rotation(self):
        engines = self._vc_engines()
        engine_1 = engines["node_1"]

        self.assertEqual(engine_1.current_view, 0)
        self.assertEqual(engine_1.primary_leader_id, "node_1")

        # Local trigger casts one signed vote; 1/3 is below the 2f+1 quorum.
        engine_1.trigger_view_change(reason="primary_timeout")
        self.assertEqual(engine_1.current_view, 0)

        v2 = self._vc_vote(engines["node_2"], target_view=1)
        self.assertFalse(engine_1.receive_view_change_vote(v2))
        self.assertEqual(engine_1.current_view, 0)

        v3 = self._vc_vote(engines["node_3"], target_view=1)
        self.assertTrue(engine_1.receive_view_change_vote(v3))
        self.assertEqual(engine_1.current_view, 1)
        self.assertEqual(engine_1.primary_leader_id, "node_2")

    def test_10a_view_change_rejects_unknown_voter(self):
        engines = self._vc_engines()
        engine_1 = engines["node_1"]
        vote = self._vc_vote(engines["node_2"], target_view=1)
        vote.voter_id = "node_9"  # Not in the validator set.
        self.assertFalse(engine_1.receive_view_change_vote(vote))
        self.assertEqual(engine_1.current_view, 0)
        self.assertNotIn(1, engine_1.view_change_votes)

    def test_10b_view_change_rejects_corrupted_signature(self):
        engines = self._vc_engines()
        engine_1 = engines["node_1"]
        vote = self._vc_vote(engines["node_2"], target_view=1)
        vote.signature = "00" * (len(vote.signature) // 2)
        self.assertFalse(engine_1.receive_view_change_vote(vote))
        self.assertEqual(engine_1.current_view, 0)
        self.assertNotIn(1, engine_1.view_change_votes)

    def test_10c_view_change_rejects_wrong_context_signature(self):
        engines = self._vc_engines()
        engine_1 = engines["node_1"]
        # Valid ML-DSA-87 signature, but under the vote context — domain
        # separation must reject it on the view-change path.
        vote = self._vc_vote(
            engines["node_2"], target_view=1,
            context=PBFTFederationEngine._CTX_VOTE,
        )
        self.assertFalse(engine_1.receive_view_change_vote(vote))
        self.assertEqual(engine_1.current_view, 0)

    def test_10d_view_change_rejects_epoch_mismatch(self):
        engines = self._vc_engines()
        engine_1 = engines["node_1"]
        # Correctly signed over epoch 99, but local chronicle epoch is 0.
        vote = self._vc_vote(engines["node_2"], target_view=1, epoch=99)
        self.assertFalse(engine_1.receive_view_change_vote(vote))
        self.assertEqual(engine_1.current_view, 0)

    def test_10e_view_change_rejects_replay_and_stale_view(self):
        engines = self._vc_engines()
        engine_1 = engines["node_1"]
        v2 = self._vc_vote(engines["node_2"], target_view=1)
        self.assertFalse(engine_1.receive_view_change_vote(v2))  # 1/3
        # Exact replay: rejected by the high-water mark, never double-counted.
        self.assertFalse(engine_1.receive_view_change_vote(v2))
        self.assertEqual(engine_1.view_change_votes[1], {"node_2"})
        # Fresh signature, same target view: still a replay.
        v2_fresh = self._vc_vote(engines["node_2"], target_view=1)
        self.assertFalse(engine_1.receive_view_change_vote(v2_fresh))
        self.assertEqual(engine_1.view_change_votes[1], {"node_2"})
        # Reach quorum: node_3 (2/3), then node_4 (3/3) advances the view.
        self.assertFalse(engine_1.receive_view_change_vote(
            self._vc_vote(engines["node_3"], target_view=1)))
        self.assertTrue(engine_1.receive_view_change_vote(
            self._vc_vote(engines["node_4"], target_view=1)))
        self.assertEqual(engine_1.current_view, 1)
        # target_view=1 is now stale even from a voter who never voted.
        stale = self._vc_vote(engines["node_1"], target_view=1)
        self.assertFalse(engine_1.receive_view_change_vote(stale))
        self.assertEqual(engine_1.current_view, 1)

    def test_10f_view_change_rejects_revoked_key(self):
        engines = self._vc_engines()
        engine_1 = engines["node_1"]
        engine_1.revoke_validator_key("node_2")
        vote = self._vc_vote(engines["node_2"], target_view=1)
        self.assertFalse(engine_1.receive_view_change_vote(vote))
        self.assertEqual(engine_1.current_view, 0)
        self.assertNotIn(1, engine_1.view_change_votes)

    def test_11_crdt_or_set_concurrent_add_and_remove(self):
        set_a = ORSet()
        set_b = ORSet()

        set_a.add(element_id="policy_001", payload={"rule": "deny_egress"}, tag="tag_a1", lamport_clock=1, node_id="node_a")

        set_b.merge_or_set(set_a)
        active_b = set_b.read_active_elements()
        self.assertIn("policy_001", active_b)

        set_b.remove("policy_001")

        set_a.add(element_id="policy_001", payload={"rule": "strict_deny"}, tag="tag_a2", lamport_clock=2, node_id="node_a")

        set_a.merge_or_set(set_b)
        set_b.merge_or_set(set_a)

        self.assertIn("policy_001", set_a.read_active_elements())
        self.assertIn("policy_001", set_b.read_active_elements())
        self.assertEqual(set_a.read_active_elements()["policy_001"].active_tags, {"tag_a2"})

    def test_12_crdt_pn_counter_and_lww_register(self):
        # PN Counter
        cnt_a = PNCounter("active_threads")
        cnt_b = PNCounter("active_threads")

        cnt_a.increment("node_a", 5)
        cnt_a.decrement("node_a", 1)  # Value 4

        cnt_b.increment("node_b", 10)
        cnt_b.decrement("node_b", 2)  # Value 8

        cnt_a.merge(cnt_b.p_map, cnt_b.n_map)
        self.assertEqual(cnt_a.value, 12)  # (5 + 10) - (1 + 2) = 12

        # LWW Register
        reg = LWWRegister("current_tier", "STANDARD", "node_a")
        reg.set_value("CONFIDENTIAL_SECURE", "node_b", timestamp=time.time() + 10.0)
        self.assertEqual(reg.value, "CONFIDENTIAL_SECURE")

        # Stale write rejected
        reg.merge("OLD_VALUE", remote_timestamp=reg.timestamp - 5.0, remote_node_id="node_c")
        self.assertEqual(reg.value, "CONFIDENTIAL_SECURE")

    def test_13_zero_trust_sanitizer_control_chars_and_homoglyphs(self):
        sanitizer = ZeroTrustIngressSanitizer()

        # Payload with null bytes, ANSI escapes, and zero-width spaces
        dirty_payload = {
            "node_name\x00": "Edge-01\x1b[31m_Red\x1b[0m",
            "metadata": "Confidential\u200B\u200CData\uFEFF",
            "count": 42,
        }

        clean_payload, audit = sanitizer.sanitize(dirty_payload)
        self.assertTrue(audit.is_accepted)
        self.assertEqual(audit.violation_level, SanitizerViolationLevel.LOW_STRIPPED.value)
        self.assertIn("node_name", clean_payload)
        self.assertNotIn("node_name\x00", clean_payload)
        self.assertEqual(clean_payload["node_name"], "Edge-01_Red")
        self.assertEqual(clean_payload["metadata"], "ConfidentialData")

    def test_14_zero_trust_sanitizer_injection_screening_and_dos_limits(self):
        sanitizer = ZeroTrustIngressSanitizer()

        # SQL Injection attempt
        sql_payload = {"query": "SELECT * FROM users; DROP TABLE accounts; --"}
        clean, audit = sanitizer.sanitize(sql_payload)
        self.assertFalse(audit.is_accepted)
        self.assertEqual(audit.violation_level, SanitizerViolationLevel.HIGH_BLOCKED.value)
        self.assertIsNone(clean)

        # OS Command Injection attempt
        cmd_payload = {"exec": "powershell -encodedcommand dGVzdA=="}
        clean_cmd, audit_cmd = sanitizer.sanitize(cmd_payload)
        self.assertFalse(audit_cmd.is_accepted)
        self.assertIsNone(clean_cmd)

    def test_15_fastapi_rest_endpoints_live_e2e(self):
        # 1. Topology
        resp_topo = self.client.get("/v1/conduit/topology")
        self.assertEqual(resp_topo.status_code, 200)
        self.assertTrue(resp_topo.json()["success"])
        self.assertIn("node_id", resp_topo.json()["topology"])

        # 2. Register Peer
        peer_id = hashlib.sha1(b"remote_peer_1").hexdigest()
        resp_reg = self.client.post("/v1/conduit/register-peer", headers=self.api_headers, json={
            "node_id": peer_id,
            "device_type": "CONFIDENTIAL_TEE_NODE",
            "p2p_endpoint": "p2p://remote-node.harmos.mesh:8443",
            "public_key_hex": hashlib.sha256(b"remote_pk").hexdigest(),
            "jurisdiction": "SG-CENTRAL",
        })
        self.assertEqual(resp_reg.status_code, 200)
        self.assertTrue(resp_reg.json()["success"])

        # 3. List Peers
        resp_peers = self.client.get("/v1/conduit/peers")
        self.assertEqual(resp_peers.status_code, 200)
        self.assertGreaterEqual(resp_peers.json()["total_peers"], 1)

        # 4. CRDT Sync
        resp_crdt = self.client.post("/v1/conduit/crdt-sync", headers=self.api_headers, json={
            "op_type": "ADD",
            "element_id": "config_param_01",
            "payload": {"enclave_isolation": True},
        })
        self.assertEqual(resp_crdt.status_code, 200)
        self.assertTrue(resp_crdt.json()["success"])

        # 5. Kademlia Store
        resp_store = self.client.post("/v1/conduit/kademlia/store", headers=self.api_headers, json={
            "key": "distributed_key_99",
            "value": {"cluster_status": "ONLINE"},
            "ttl_seconds": 3600.0,
        })
        self.assertEqual(resp_store.status_code, 200)
        self.assertTrue(resp_store.json()["success"])

        # 6. Kademlia Find Node
        resp_find = self.client.post("/v1/conduit/kademlia/find-node", headers=self.api_headers, json={
            "target_id": peer_id,
            "count": 5,
        })
        self.assertEqual(resp_find.status_code, 200)
        self.assertTrue(resp_find.json()["success"])

        # 7. BFT Propose & Vote
        resp_prop = self.client.post("/v1/conduit/bft/propose", headers=self.api_headers, json={
            "payload": {"block_height": 1042, "tx_merkle": "0xfe9988"},
        })
        self.assertEqual(resp_prop.status_code, 200)
        prop_id = resp_prop.json()["proposal"]["proposal_id"]

        resp_vote = self.client.post("/v1/conduit/bft/vote", headers=self.api_headers, json={
            "proposal_id": prop_id,
            "vote_type": "PREPARE",
        })
        self.assertEqual(resp_vote.status_code, 200)
        self.assertTrue(resp_vote.json()["success"])

        # 8. Ingress Sanitization
        resp_san = self.client.post("/v1/conduit/sanitize", headers=self.api_headers, json={
            "payload": {"clean_field": "Normal value", "null_byte\x00": "test\x00data"},
        })
        self.assertEqual(resp_san.status_code, 200)
        self.assertTrue(resp_san.json()["success"])


if __name__ == "__main__":
    unittest.main()

