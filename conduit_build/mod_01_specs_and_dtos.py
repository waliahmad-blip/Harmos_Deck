# -*- coding: utf-8 -*-
"""
Harmos Conduit Service — Module 01: Specifications, Enums & Immutable DTOs
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Defines:
- Sovereign wire protocol message opcodes and framing specifications.
- Kademlia DHT node contacts and XOR distance calculations.
- Practical Byzantine Fault Tolerance (PBFT) states, proposals, and votes.
- Conflict-Free Replicated Data Types (CRDT) operations (OR-Set, PN-Counter, LWW-Register).
- Zero-trust ingress boundary audit and mesh peer topology structures.
"""

from __future__ import annotations
import enum
import time
import json
import hashlib
import struct
import zlib
import secrets
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List, Optional, Set, Tuple, Union


# ==============================================================================
# ENUMERATIONS
# ==============================================================================

class P2PMessageType(enum.IntEnum):
    """Sovereign wire protocol message type opcodes."""
    HANDSHAKE_INIT = 1
    HANDSHAKE_ACK = 2
    DELTA_PROPOSAL = 3
    DELTA_ACK = 4
    HEARTBEAT_PING = 5
    HEARTBEAT_PONG = 6
    DISCOVERY_QUERY = 7
    DISCOVERY_RESPONSE = 8
    DHT_FIND_NODE = 9
    DHT_FIND_VALUE = 10
    DHT_STORE = 11
    BFT_PRE_PREPARE = 12
    BFT_PREPARE = 13
    BFT_COMMIT = 14
    BFT_VIEW_CHANGE = 15
    CRDT_SYNC_PULL = 16
    CRDT_SYNC_PUSH = 17


class DeviceType(str, enum.Enum):
    """Categorization of sovereign mesh nodes participating in the network."""
    CONFIDENTIAL_TEE_NODE = "CONFIDENTIAL_TEE_NODE"
    EDGE_SERVER = "EDGE_SERVER"
    OPERATOR_WORKSTATION = "OPERATOR_WORKSTATION"
    MOBILE_SOVEREIGN_CLIENT = "MOBILE_SOVEREIGN_CLIENT"
    AIRGAPPED_VALIDATOR = "AIRGAPPED_VALIDATOR"


class SyncStatus(str, enum.Enum):
    """State synchronization lifecycle status for a peer."""
    SYNCHRONIZED = "SYNCHRONIZED"
    DESYNCHRONIZED = "DESYNCHRONIZED"
    OFFLINE = "OFFLINE"
    QUARANTINED = "QUARANTINED"
    RECONCILING = "RECONCILING"


class BFTPhase(str, enum.Enum):
    """Phases of Practical Byzantine Fault Tolerance (PBFT)."""
    PRE_PREPARE = "PRE_PREPARE"
    PREPARED = "PREPARED"
    COMMITTED_GLOBAL = "COMMITTED_GLOBAL"
    VIEW_CHANGE = "VIEW_CHANGE"
    REJECTED = "REJECTED"


class CRDTOpType(str, enum.Enum):
    """Conflict-Free Replicated Data Type operation types."""
    ADD = "ADD"
    REMOVE = "REMOVE"
    INCREMENT = "INCREMENT"
    DECREMENT = "DECREMENT"
    LWW_SET = "LWW_SET"


class SanitizerViolationLevel(str, enum.Enum):
    """Severity level of zero-trust ingress violations."""
    CLEAN = "CLEAN"
    LOW_STRIPPED = "LOW_STRIPPED"
    HIGH_BLOCKED = "HIGH_BLOCKED"
    CRITICAL_PAYLOAD_REJECTED = "CRITICAL_PAYLOAD_REJECTED"


# ==============================================================================
# DATA TRANSFER OBJECTS (DTOs)
# ==============================================================================

@dataclass
class P2PWireFrame:
    """
    Sovereign P2P binary wire frame structure.
    Framing layout:
      - 4 bytes: Magic header b'HARM' (0x4841524D)
      - 2 bytes: Protocol version (uint16)
      - 2 bytes: Message type opcode (uint16)
      - 4 bytes: Monotonic frame sequence counter (uint32)
      - 4 bytes: Payload byte length (uint32)
      - 4 bytes: CRC32 checksum (uint32)
      - N bytes: Payload bytes
    """
    version: int
    msg_type: P2PMessageType
    sequence_num: int
    payload_len: int
    crc32_checksum: int
    payload: bytes
    timestamp_ns: int = field(default_factory=time.time_ns)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "msg_type": self.msg_type.name,
            "sequence_num": self.sequence_num,
            "payload_len": self.payload_len,
            "crc32_checksum": hex(self.crc32_checksum),
            "timestamp_ns": self.timestamp_ns,
        }


@dataclass
class NoiseSessionState:
    """
    Ephemeral cryptographic session derived via Noise_IK_ML-KEM-1024 simulation.
    Secures point-to-point transit channels between mesh peers.
    """
    session_id: str
    local_node_id: str
    remote_node_id: str
    encryption_key: str
    mac_key: str
    cipher_suite: str
    created_at: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + 3600.0)
    frames_exchanged: int = 0
    is_active: bool = True

    def is_expired(self) -> bool:
        return time.time() > self.expires_at or not self.is_active

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "local_node_id": self.local_node_id,
            "remote_node_id": self.remote_node_id,
            "cipher_suite": self.cipher_suite,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "frames_exchanged": self.frames_exchanged,
            "is_active": self.is_active,
        }


@dataclass
class KademliaNodeContact:
    """Represents a peer contact within the 160-bit Kademlia DHT overlay."""
    node_id: str  # 40-character hex string representing 160-bit integer
    ip_address: str
    port: int
    jurisdiction: str  # Sovereign territorial code: 'CH-ZURICH', 'SG-CENTRAL', 'DE-FRANKFURT', 'IS-REYKJAVIK'
    public_key_hex: str
    device_type: str = DeviceType.CONFIDENTIAL_TEE_NODE.value
    last_seen_ts: float = field(default_factory=time.time)
    failed_pings: int = 0

    @property
    def int_id(self) -> int:
        return int(self.node_id, 16)

    def distance_to(self, other_id: Union[str, int]) -> int:
        """Calculates 160-bit XOR metric distance d(x, y) = x ^ y."""
        o_int = int(other_id, 16) if isinstance(other_id, str) else int(other_id)
        return self.int_id ^ o_int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "ip_address": self.ip_address,
            "port": self.port,
            "jurisdiction": self.jurisdiction,
            "public_key_hex": self.public_key_hex,
            "device_type": self.device_type,
            "last_seen_ts": self.last_seen_ts,
            "failed_pings": self.failed_pings,
        }


@dataclass
class DHTStorageItem:
    """Represents a key-value record stored in the distributed hash table."""
    key: str
    value: Dict[str, Any]
    publisher_node_id: str
    signature: str
    stored_at: float = field(default_factory=time.time)
    ttl_seconds: float = 86400.0  # 24 hours default TTL
    version: int = 1

    @property
    def is_expired(self) -> bool:
        return time.time() > (self.stored_at + self.ttl_seconds)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "value": self.value,
            "publisher_node_id": self.publisher_node_id,
            "signature": self.signature,
            "stored_at": self.stored_at,
            "ttl_seconds": self.ttl_seconds,
            "version": self.version,
            "is_expired": self.is_expired,
        }


@dataclass
class BFTProposal:
    """Practical Byzantine Fault Tolerance block / epoch consensus proposal."""
    proposal_id: str
    view_number: int
    sequence_number: int
    proposer_id: str
    proposer_jurisdiction: str
    payload: Dict[str, Any]
    payload_digest: str
    proposer_signature: str
    created_at: float = field(default_factory=time.time)

    def canonical_digest(self) -> str:
        s = f"{self.proposal_id}:{self.view_number}:{self.sequence_number}:{self.proposer_id}:{self.payload_digest}"
        return hashlib.sha256(s.encode("utf-8")).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "view_number": self.view_number,
            "sequence_number": self.sequence_number,
            "proposer_id": self.proposer_id,
            "proposer_jurisdiction": self.proposer_jurisdiction,
            "payload": self.payload,
            "payload_digest": self.payload_digest,
            "proposer_signature": self.proposer_signature,
            "created_at": self.created_at,
        }


@dataclass
class BFTVote:
    """PBFT vote (PREPARE or COMMIT) from a participating sovereign attestor replica."""
    vote_type: str  # 'PREPARE' or 'COMMIT'
    proposal_id: str
    view_number: int
    sequence_number: int
    voter_id: str
    voter_jurisdiction: str
    payload_digest: str
    signature: str
    voted_at: float = field(default_factory=time.time)

    def canonical_digest(self) -> str:
        s = f"{self.vote_type}:{self.proposal_id}:{self.view_number}:{self.sequence_number}:{self.voter_id}:{self.payload_digest}"
        return hashlib.sha256(s.encode("utf-8")).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "vote_type": self.vote_type,
            "proposal_id": self.proposal_id,
            "view_number": self.view_number,
            "sequence_number": self.sequence_number,
            "voter_id": self.voter_id,
            "voter_jurisdiction": self.voter_jurisdiction,
            "payload_digest": self.payload_digest,
            "signature": self.signature,
            "voted_at": self.voted_at,
        }


@dataclass
class BFTConsensusRecord:
    """Historical and live status of a BFT proposal traversing the 3 phases."""
    proposal_id: str
    view_number: int
    sequence_number: int
    state: str  # BFTPhase string
    prepares: Dict[str, BFTVote] = field(default_factory=dict)
    commits: Dict[str, BFTVote] = field(default_factory=dict)
    jurisdictions_represented: Set[str] = field(default_factory=set)
    final_commit_digest: Optional[str] = None
    finalized_at: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "view_number": self.view_number,
            "sequence_number": self.sequence_number,
            "state": self.state,
            "prepares_count": len(self.prepares),
            "commits_count": len(self.commits),
            "jurisdictions_represented": sorted(list(self.jurisdictions_represented)),
            "final_commit_digest": self.final_commit_digest,
            "finalized_at": self.finalized_at,
        }


@dataclass
class CRDTOperation:
    """Single atomic CRDT mutation operation broadcast across the mesh."""
    op_id: str
    op_type: str  # CRDTOpType: ADD, REMOVE, INCREMENT, DECREMENT, LWW_SET
    element_id: str
    payload: Dict[str, Any]
    tag: str
    lamport_clock: int
    node_id: str
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CRDTElement:
    """OR-Set active element with observed tag set."""
    element_id: str
    payload: Dict[str, Any]
    active_tags: Set[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "element_id": self.element_id,
            "payload": self.payload,
            "active_tags": sorted(list(self.active_tags)),
        }


@dataclass
class PNCounterState:
    """Positive-Negative Counter replicated state across nodes."""
    counter_id: str
    positive_increments: Dict[str, int] = field(default_factory=dict)
    negative_decrements: Dict[str, int] = field(default_factory=dict)

    @property
    def value(self) -> int:
        p = sum(self.positive_increments.values())
        n = sum(self.negative_decrements.values())
        return p - n

    def to_dict(self) -> Dict[str, Any]:
        return {
            "counter_id": self.counter_id,
            "value": self.value,
            "positive_increments": self.positive_increments,
            "negative_decrements": self.negative_decrements,
        }


@dataclass
class LWWRegisterState:
    """Last-Write-Wins Register with timestamp and tie-breaking."""
    register_id: str
    value: Any
    timestamp: float
    node_id: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class MeshPeerNode:
    """Registered peer in the sovereign mesh network."""
    node_id: str
    device_type: str
    p2p_endpoint: str
    public_key_hex: str
    jurisdiction: str = "GLOBAL"
    last_sync_timestamp: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    sync_status: str = SyncStatus.SYNCHRONIZED.value
    merkle_tip_hash: str = "0" * 64
    active_session_id: Optional[str] = None
    bytes_transferred: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SanitizerAuditRecord:
    """Audit report generated by the zero-trust ingress boundary sanitizer."""
    audit_id: str
    sanitized_at: float
    original_size_bytes: int
    sanitized_size_bytes: int
    stripped_keys_count: int
    stripped_values_count: int
    violation_level: str
    violations: List[str]
    is_accepted: bool

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ConduitTopologyReport:
    """Comprehensive snapshot of the local Conduit node and federated mesh topology."""
    node_id: str
    jurisdiction: str
    device_type: str
    p2p_endpoint: str
    total_peers: int
    active_peers: int
    dht_contacts_count: int
    dht_keys_count: int
    bft_view: int
    bft_sequence: int
    bft_proposals_finalized: int
    crdt_active_elements: int
    crdt_state_digest: str
    zero_trust_ingress_violations: int
    uptime_seconds: float
    system_version: str = "Harmos Conduit v2.0 (USPTO Patent #63/915,788)"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
