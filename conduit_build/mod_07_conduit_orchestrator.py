# -*- coding: utf-8 -*-
"""
Harmos Conduit Service — Module 07: Unified Conduit Pipeline & Orchestrator
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Implements:
1. Sovereign Conduit Pipeline coordinator:
   - Integrates P2P Wire Protocol framing & anti-replay protection.
   - Manages Noise_IK_ML-KEM-1024 post-quantum peer sessions.
   - Orchestrates 160-bit Kademlia DHT overlay and jurisdictional routing.
   - Executes 3-phase Practical Byzantine Fault Tolerance (PBFT).
   - Resolves multi-model CRDT state deltas (OR-Set, PN-Counter, LWW-Register).
   - Enforces Zero-Trust ingress payload sanitization and auditing.
2. Peer registry, topology reporting, and singleton pipeline initialization.
"""

from __future__ import annotations
import time
import hashlib
import secrets
from typing import Dict, Any, List, Optional, Tuple, Set

from .mod_01_specs_and_dtos import (
    P2PMessageType,
    DeviceType,
    SyncStatus,
    BFTPhase,
    CRDTOpType,
    KademliaNodeContact,
    MeshPeerNode,
    ConduitTopologyReport,
    CRDTOperation,
    BFTProposal,
    BFTVote,
    BFTConsensusRecord,
    SanitizerAuditRecord,
)
from .mod_02_wire_protocol_noise import P2PWireProtocol, NoiseKEMSessionManager
from .mod_03_kademlia_dht import KademliaDHTEngine
from .mod_04_pbft_consensus import PBFTFederationEngine
from .mod_05_crdt_delta_resolver import CRDTDeltaResolver
from .mod_06_ingress_sanitizer import ZeroTrustIngressSanitizer


class ConduitPipeline:
    """
    Enterprise-grade sovereign conduit orchestrator.
    Manages end-to-end P2P mesh transport, Byzantine consensus, CRDT replication,
    and zero-trust boundary verification.
    """

    def __init__(
        self,
        node_id: Optional[str] = None,
        jurisdiction: str = "CH-ZURICH",
        device_type: str = DeviceType.CONFIDENTIAL_TEE_NODE.value,
        p2p_endpoint: str = "p2p://node-ch-01.harmos.mesh:8443",
        seed: Optional[str] = None,
    ) -> None:
        self.started_at: float = time.time()
        self.node_id = node_id or hashlib.sha1(secrets.token_bytes(20)).hexdigest()
        self.jurisdiction = jurisdiction
        self.device_type = device_type
        self.p2p_endpoint = p2p_endpoint
        self.seed = seed or secrets.token_hex(32)
        self.public_key_hex = hashlib.sha256(self.seed.encode("utf-8")).hexdigest()

        # Mesh peer registry
        self.peers: Dict[str, MeshPeerNode] = {}

        # Local node DHT contact
        self.local_contact = KademliaNodeContact(
            node_id=self.node_id,
            ip_address="127.0.0.1",
            port=8443,
            jurisdiction=self.jurisdiction,
            public_key_hex=self.public_key_hex,
            device_type=self.device_type,
        )

        # Initialize core sub-engines
        self.wire_codec = P2PWireProtocol()
        self.noise_manager = NoiseKEMSessionManager(local_node_id=self.node_id, local_seed=self.seed)
        self.dht_engine = KademliaDHTEngine(local_contact=self.local_contact)
        self.bft_engine = PBFTFederationEngine(
            local_node_id=self.node_id,
            local_jurisdiction=self.jurisdiction,
            validator_ids=[self.node_id],
            min_jurisdictions=2,
            private_key_hex=self.seed,
        )
        self.crdt_resolver = CRDTDeltaResolver(local_node_id=self.node_id)
        self.sanitizer = ZeroTrustIngressSanitizer()

    # --------------------------------------------------------------------------
    # PEER REGISTRATION & TOPOLOGY
    # --------------------------------------------------------------------------

    def register_peer(
        self,
        node_id: str,
        device_type: str,
        p2p_endpoint: str,
        public_key_hex: str,
        jurisdiction: str = "GLOBAL",
    ) -> MeshPeerNode:
        """Registers or updates a sovereign mesh peer node."""
        peer = MeshPeerNode(
            node_id=node_id,
            device_type=device_type,
            p2p_endpoint=p2p_endpoint,
            public_key_hex=public_key_hex,
            jurisdiction=jurisdiction,
            sync_status=SyncStatus.SYNCHRONIZED.value,
        )
        self.peers[node_id] = peer

        # Update DHT routing table
        contact = KademliaNodeContact(
            node_id=node_id,
            ip_address="10.0.0.1",
            port=8443,
            jurisdiction=jurisdiction,
            public_key_hex=public_key_hex,
            device_type=device_type,
        )
        self.dht_engine.routing_table.update(contact)

        # Include in BFT validators list if validator device type
        if device_type in (DeviceType.CONFIDENTIAL_TEE_NODE.value, DeviceType.AIRGAPPED_VALIDATOR.value):
            if node_id not in self.bft_engine.validators:
                self.bft_engine.validators.append(node_id)
                self.bft_engine.validators.sort()

        return peer

    def list_peers(self) -> List[MeshPeerNode]:
        return list(self.peers.values())

    def get_peer(self, node_id: str) -> Optional[MeshPeerNode]:
        return self.peers.get(node_id)

    def remove_peer(self, node_id: str) -> bool:
        if node_id in self.peers:
            del self.peers[node_id]
            self.dht_engine.routing_table.remove(node_id)
            if node_id in self.bft_engine.validators:
                self.bft_engine.validators.remove(node_id)
            return True
        return False
    # --------------------------------------------------------------------------
    # CRDT & MESH STATE REPLICATION
    # --------------------------------------------------------------------------

    def execute_crdt_operation(
        self,
        op_type: str,
        element_id: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> CRDTOperation:
        """Locally originates and applies a CRDT mutation."""
        return self.crdt_resolver.create_operation(
            op_type=op_type,
            element_id=element_id,
            payload=payload,
        )

    def synchronize_mesh_deltas(
        self,
        peer_node_id: str,
        remote_merkle_tip: str,
        deltas: List[CRDTOperation],
    ) -> Dict[str, Any]:
        """
        Synchronizes causal CRDT deltas with a remote peer.
        Compares Merkle tips, resolves deltas, and updates peer sync status.
        """
        peer = self.peers.get(peer_node_id)
        if not peer:
            raise KeyError(f"Peer node {peer_node_id} is not registered in Conduit mesh")

        applied = self.crdt_resolver.merge_remote_deltas(deltas)
        local_tip = self.crdt_resolver.compute_state_digest()

        peer.merkle_tip_hash = remote_merkle_tip
        peer.last_sync_timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        peer.bytes_transferred += sum(len(str(d.to_dict()).encode("utf-8")) for d in deltas)

        if local_tip == remote_merkle_tip:
            peer.sync_status = SyncStatus.SYNCHRONIZED.value
        else:
            peer.sync_status = SyncStatus.RECONCILING.value

        return {
            "peer_node_id": peer_node_id,
            "applied_deltas": applied,
            "local_merkle_tip": local_tip,
            "remote_merkle_tip": remote_merkle_tip,
            "sync_status": peer.sync_status,
        }

    # --------------------------------------------------------------------------
    # KADEMLIA DISTRIBUTED HASH TABLE
    # --------------------------------------------------------------------------

    def store_dht_record(
        self,
        key: str,
        value: Dict[str, Any],
        ttl_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Stores key-value pair in Kademlia DHT with multi-jurisdiction affinity."""
        item = self.dht_engine.store_value(key=key, value=value, ttl_seconds=ttl_seconds)
        replication_plan = self.dht_engine.replicate_across_jurisdictions(key=key)
        return {
            "key": key,
            "key_hash": self.dht_engine.hash_key(key),
            "stored_at": item.stored_at,
            "ttl_seconds": item.ttl_seconds,
            "replication_plan": replication_plan,
        }

    def find_dht_record(self, key: str) -> Dict[str, Any]:
        """Finds value or closest routing contacts in Kademlia overlay."""
        val, closest = self.dht_engine.get_value(key)
        return {
            "key": key,
            "key_hash": self.dht_engine.hash_key(key),
            "value": val,
            "is_local": val is not None,
            "closest_contacts": [c.to_dict() for c in closest],
        }

    # --------------------------------------------------------------------------
    # BYZANTINE FAULT TOLERANCE CONSENSUS
    # --------------------------------------------------------------------------

    def propose_bft_consensus(self, payload: Dict[str, Any]) -> BFTProposal:
        """Phase 1: Proposes a block / epoch state update."""
        return self.bft_engine.create_proposal(payload)

    def vote_bft_prepare(self, proposal_id: str) -> Optional[BFTVote]:
        """Phase 2: Casts prepare vote on proposal."""
        return self.bft_engine.cast_prepare_vote(proposal_id)

    def vote_bft_commit(self, proposal_id: str) -> Optional[BFTVote]:
        """Phase 3: Casts commit vote once quorum reached."""
        return self.bft_engine.cast_commit_vote(proposal_id)

    # --------------------------------------------------------------------------
    # ZERO-TRUST BOUNDARY SANITIZATION
    # --------------------------------------------------------------------------

    def sanitize_ingress(self, raw_payload: Any) -> Tuple[Any, SanitizerAuditRecord]:
        """Purifies untrusted external payload before ingress processing."""
        return self.sanitizer.sanitize(raw_payload)

    # --------------------------------------------------------------------------
    # TOPOLOGY SNAPSHOT & DIAGNOSTICS
    # --------------------------------------------------------------------------

    def get_topology_report(self) -> ConduitTopologyReport:
        """Returns comprehensive real-time status of the Conduit node and mesh network."""
        now = time.time()
        active_p = sum(1 for p in self.peers.values() if p.sync_status == SyncStatus.SYNCHRONIZED.value)
        finalized_bft = sum(1 for r in self.bft_engine.records.values() if r.state == BFTPhase.COMMITTED_GLOBAL.value)
        violations = sum(1 for a in self.sanitizer.audit_log if not a.is_accepted)

        return ConduitTopologyReport(
            node_id=self.node_id,
            jurisdiction=self.jurisdiction,
            device_type=self.device_type,
            p2p_endpoint=self.p2p_endpoint,
            total_peers=len(self.peers),
            active_peers=active_p,
            dht_contacts_count=self.dht_engine.routing_table.total_contacts_count(),
            dht_keys_count=len(self.dht_engine.storage),
            bft_view=self.bft_engine.current_view,
            bft_sequence=self.bft_engine.sequence_counter,
            bft_proposals_finalized=finalized_bft,
            crdt_active_elements=len(self.crdt_resolver.or_set.read_active_elements()),
            crdt_state_digest=self.crdt_resolver.compute_state_digest(),
            zero_trust_ingress_violations=violations,
            uptime_seconds=round(now - self.started_at, 2),
        )


# Global singleton instance exported for application-wide conduit operations
conduit_pipeline = ConduitPipeline()

