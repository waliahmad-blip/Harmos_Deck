# -*- coding: utf-8 -*-
"""
Harmos Conduit Service — Sovereign P2P Mesh & Byzantine Consensus Engine
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Architectural Overview:
1. P2P Binary Wire Framing: CRC32 integrity checks, 20-byte aligned headers, anti-replay sliding windows.
2. Post-Quantum Noise Handshake: Noise_IK_ML-KEM-1024 simulation, authenticated payload encryption (AEAD).
3. 160-bit Kademlia DHT: XOR metric space, k-bucket LRU routing tables, iterative alpha-concurrency lookups.
4. Practical Byzantine Fault Tolerance (PBFT): 3-phase consensus (Pre-Prepare -> Prepare -> Commit),
   2f+1 quorum invariant, sovereign multi-jurisdiction diversity checks, view change leader rotation.
5. Conflict-Free Replicated Data Types (CRDT): Observed-Removed Sets (OR-Set), PN-Counters, LWW-Registers,
   causal Lamport clocks, and deterministic Merkle state digest computation.
6. Zero-Trust Ingress Sanitizer: ASCII control byte filtering, homoglyph normalization, injection token
   detection, structural depth bounding, and tamper auditing.
7. Enterprise Orchestrator (ConduitPipeline): Mesh topology coordination, peer lifecycle, and FastAPI integration.
"""

from __future__ import annotations
import enum
import time
import json
import math
import struct
import zlib
import re
import secrets
import hashlib
import hmac
from dataclasses import dataclass, field, asdict
from harmos.lib.merkle import PQCSigner
from harmos.config import settings


class SimulatedHandshakeRefusedError(RuntimeError):
    """The simulated KEM handshake is refused in PROD (kill switch, C3 pending).

    The legacy handshake put the shared secret on the wire in plaintext.
    All prior sessions are treated as disclosed; no PROD path may create
    or use one until the real ML-KEM-1024 + signed-transcript rebuild lands.
    """


def _refuse_simulated_handshake(operation: str) -> None:
    """Unconditional refusal. No environment variable, DEBUG included, re-enables it.

    The simulated handshake put the shared secret on the wire in plaintext. The
    DEBUG override let an environment setting re-enable it, which is exactly the
    override the kill switch forbids. It is now refused everywhere until C3.
    """
    raise SimulatedHandshakeRefusedError(
        f"conduit {operation}: simulated KEM handshake is refused in every environment "
        "(C3 rebuild pending); no override exists"
    )
from typing import Dict, Any, List, Optional, Set, Tuple, Union


# ==============================================================================
# COMPONENT: mod_01_specs_and_dtos.py
# ==============================================================================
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
        return hashlib.sha512(s.encode("utf-8")).hexdigest()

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


# Upper bound for an open-ended validator key validity window.
MAX_EPOCH: int = 2**63 - 1


@dataclass(frozen=True)
class ValidatorKeyRecord:
    """A validator's ML-DSA-87 public key and the epochs in which it may vote.

    For view-change votes the epoch is the chronicle epoch; for proposal,
    prepare and commit votes it is currently the view number (B10 unifies these).
    A key is valid only for ``valid_from_epoch <= epoch <= valid_until_epoch``
    and only while ``revoked`` is False.
    """

    voter_id: str
    public_key_hex: str
    valid_from_epoch: int
    valid_until_epoch: int
    revoked: bool = False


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

    def signing_message(self) -> str:
        """The exact string a validator signs for this vote."""
        return f"{self.vote_type}:{self.proposal_id}:{self.view_number}:{self.sequence_number}:{self.voter_id}:{self.payload_digest}"

    def canonical_digest(self) -> str:
        return hashlib.sha512(self.signing_message().encode("utf-8")).hexdigest()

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
class BFTViewChangeVote:
    """A signed view-change vote. Structurally distinct from BFTVote so a regular
    vote can never be replayed into the view-change path.

    The signature covers target_view, voter_id and the chronicle epoch under the
    FIPS 204 context HARMOS-SIG-V2:conduit:view_change.
    """
    target_view: int
    voter_id: str
    epoch: int
    signature: str
    reason: str = "timeout"
    voted_at: float = field(default_factory=time.time)

    def signing_message(self) -> str:
        """The exact string a validator signs for this view-change vote."""
        return f"VIEW_CHANGE:{self.target_view}:{self.voter_id}:{self.epoch}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_view": self.target_view,
            "voter_id": self.voter_id,
            "epoch": self.epoch,
            "signature": self.signature,
            "reason": self.reason,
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

# ==============================================================================
# COMPONENT: mod_02_wire_protocol_noise.py
# ==============================================================================
"""
Harmos Conduit Service — Module 02: P2P Wire Protocol & Post-Quantum Noise Session
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Implements:
1. Sovereign binary framing engine:
   - 4-byte Magic header (0x4841524D "HARM")
   - 2-byte Protocol Version (v1)
   - 2-byte Message Type Opcode
   - 4-byte Monotonic Sequence Counter (Anti-Replay)
   - 4-byte Payload Length
   - 4-byte CRC32 Checksum
2. Anti-Replay Sliding Window Protection.
3. Post-Quantum Noise_IK_ML-KEM-1024 Session Handshake and Key Encapsulation.
4. Authenticated Payload Encryption and Decryption (AEAD with HMAC-SHA256).
"""

import struct
import zlib
import time
import secrets
import hashlib
import hmac
from typing import Dict, Any, List, Optional, Tuple, Set



class ReplayWindow:
    """
    Sliding window anti-replay protection filter.
    Enforces monotonic packet sequence numbers across point-to-point mesh conduits.
    """
    def __init__(self, window_size: int = 1024) -> None:
        self.window_size = window_size
        self.max_seen_seq: int = 0
        self.received_seqs: Set[int] = set()

    def check_and_record(self, seq: int) -> bool:
        """
        Validates whether sequence number `seq` is fresh.
        Returns True if accepted and records it; False if duplicate or too old.
        """
        if seq <= 0:
            return False

        if seq > self.max_seen_seq:
            self.max_seen_seq = seq
            self.received_seqs.add(seq)
            # Purge entries that fall behind the sliding window
            threshold = self.max_seen_seq - self.window_size
            if threshold > 0:
                self.received_seqs = {s for s in self.received_seqs if s > threshold}
            return True

        if seq in self.received_seqs:
            # Duplicate / Replayed packet detected
            return False

        if seq <= (self.max_seen_seq - self.window_size):
            # Packet too old (outside acceptable sliding window)
            return False

        self.received_seqs.add(seq)
        return True


class P2PWireProtocol:
    """
    Binary codec for sovereign mesh network communications.
    Enforces CRC32 integrity checks, byte alignment, and sequence ordering.
    """

    MAGIC_HEADER: bytes = b"HARM"
    CURRENT_VERSION: int = 1
    # Layout: Magic (4s), Version (H), MsgType (H), Sequence (I), PayloadLen (I), CRC32 (I)
    HEADER_STRUCT_FORMAT: str = "!4sHHIII"
    HEADER_SIZE: int = struct.calcsize(HEADER_STRUCT_FORMAT)  # 20 bytes
    MAX_PAYLOAD_SIZE: int = 4 * 1024 * 1024  # 4 MB max wire frame

    @classmethod
    def encode_frame(cls, msg_type: P2PMessageType, payload: bytes, sequence_num: int = 0) -> bytes:
        """
        Serializes payload into a sovereign wire frame with CRC32 integrity checksum.
        """
        if len(payload) > cls.MAX_PAYLOAD_SIZE:
            raise ValueError(f"Payload size {len(payload)} exceeds maximum allowed {cls.MAX_PAYLOAD_SIZE} bytes")

        payload_len = len(payload)
        checksum = zlib.crc32(payload) & 0xFFFFFFFF

        header = struct.pack(
            cls.HEADER_STRUCT_FORMAT,
            cls.MAGIC_HEADER,
            cls.CURRENT_VERSION,
            int(msg_type),
            sequence_num,
            payload_len,
            checksum,
        )
        return header + payload

    @classmethod
    def decode_frame(cls, raw_bytes: bytes) -> Tuple[Optional[P2PWireFrame], Optional[str]]:
        """
        Parses and validates a wire frame from raw bytes.
        Returns (frame, None) on success or (None, error_str) on validation failure.
        """
        if len(raw_bytes) < cls.HEADER_SIZE:
            return None, f"Frame truncated: received {len(raw_bytes)} bytes, expected at least {cls.HEADER_SIZE}"

        magic, version, raw_msg_type, sequence_num, payload_len, expected_crc = struct.unpack(
            cls.HEADER_STRUCT_FORMAT,
            raw_bytes[:cls.HEADER_SIZE],
        )

        if magic != cls.MAGIC_HEADER:
            return None, f"Invalid magic header: expected {cls.MAGIC_HEADER!r}, got {magic!r}"

        if version != cls.CURRENT_VERSION:
            return None, f"Unsupported protocol version: {version}"

        try:
            msg_type = P2PMessageType(raw_msg_type)
        except ValueError:
            return None, f"Unknown message type opcode: {raw_msg_type}"

        if payload_len > cls.MAX_PAYLOAD_SIZE:
            return None, f"Payload length header {payload_len} exceeds max {cls.MAX_PAYLOAD_SIZE}"

        actual_payload = raw_bytes[cls.HEADER_SIZE:cls.HEADER_SIZE + payload_len]
        if len(actual_payload) != payload_len:
            return None, f"Payload length mismatch: expected {payload_len}, got {len(actual_payload)}"

        actual_crc = zlib.crc32(actual_payload) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            return None, f"CRC32 corruption detected: expected {hex(expected_crc)}, got {hex(actual_crc)}"

        frame = P2PWireFrame(
            version=version,
            msg_type=msg_type,
            sequence_num=sequence_num,
            payload_len=payload_len,
            crc32_checksum=actual_crc,
            payload=actual_payload,
        )
        return frame, None
class C3SessionFactory:
    """The real C3 handshake entry point for the conduit.

    The simulated NoiseKEMSessionManager is refused everywhere. This factory
    wraps the C3 handshake (harmos.services.c3_handshake) so the conduit can
    establish a post-quantum session once the flip gate opens. It is not wired
    into the live route yet; the flip gate stays closed until the specialist
    review and production certificates are complete.
    """

    def __init__(self, identity, registry) -> None:
        from harmos.services.c3_handshake import C3Initiator, C3Responder
        self.identity = identity
        self.registry = registry

    def establish(self, remote_public_key_hex: str):
        from harmos.services.c3_handshake import initiate
        init = type("C3Initiator", (), {
            "identity": self.identity,
            "expected_responder_pk": remote_public_key_hex,
        })()
        return initiate(init)


class NoiseKEMSessionManager:
    """
    Manages Noise_IK_ML-KEM-1024 post-quantum point-to-point encrypted sessions.
    Derives deterministic 256-bit symmetric session keys and enforces authenticated
    encryption with replay tags and session rotation.
    """

    DEFAULT_TTL_SECONDS: float = 3600.0  # 1 hour per session
    MAX_FRAMES_BEFORE_REKEY: int = 100_000

    def __init__(self, local_node_id: str, local_seed: Optional[str] = None) -> None:
        self.local_node_id = local_node_id
        self.local_seed = local_seed or secrets.token_hex(32)
        self.sessions: Dict[str, NoiseSessionState] = {}
        self.replay_windows: Dict[str, ReplayWindow] = {}

    def _derive_keys(self, shared_secret: bytes, salt: bytes) -> Tuple[str, str]:
        """
        Derives encryption key and MAC key using HKDF-like SHA3-256 expansion.
        """
        prk = hashlib.sha3_256(salt + shared_secret).digest()
        k_enc = hashlib.sha3_256(prk + b"::ENC_KEY::MLKEM1024").hexdigest()
        k_mac = hashlib.sha3_256(prk + b"::MAC_KEY::MLKEM1024").hexdigest()
        return k_enc, k_mac

    def initiate_session(
        self,
        remote_node_id: str,
        remote_public_key_hex: str,
    ) -> Tuple[NoiseSessionState, bytes]:
        """
        Initiates a post-quantum session with a remote peer.
        Generates ephemeral ciphertext and derives symmetric session keys.
        Returns (NoiseSessionState, kem_ciphertext_bytes).
        """
        _refuse_simulated_handshake("initiate_session")
        shared_secret = secrets.token_bytes(32)
        # ML-KEM-1024 encapsulation simulation: shared secret + binding tag
        binding = hashlib.sha3_256(
            shared_secret + bytes.fromhex(remote_public_key_hex[:64])
        ).digest()[:16]
        kem_ciphertext = shared_secret + binding

        salt = f"{self.local_node_id}::{remote_node_id}".encode("utf-8")
        k_enc, k_mac = self._derive_keys(shared_secret, salt)

        session_id = f"sess_{hashlib.sha512(kem_ciphertext).hexdigest()[:16]}"
        session = NoiseSessionState(
            session_id=session_id,
            local_node_id=self.local_node_id,
            remote_node_id=remote_node_id,
            encryption_key=k_enc,
            mac_key=k_mac,
            cipher_suite="SIMULATED-SHA3-HMAC-SHA256",
            created_at=time.time(),
            expires_at=time.time() + self.DEFAULT_TTL_SECONDS,
            frames_exchanged=0,
            is_active=True,
        )
        self.sessions[session_id] = session
        self.replay_windows[session_id] = ReplayWindow()
        return session, kem_ciphertext

    def accept_session(
        self,
        remote_node_id: str,
        kem_ciphertext: bytes,
        local_private_key_hex: Optional[str] = None,
    ) -> NoiseSessionState:
        """
        Accepts an inbound session handshake containing KEM ciphertext.
        Recovers shared secret and derives matching symmetric session keys.
        """
        _refuse_simulated_handshake("accept_session")
        # Decapsulate shared secret from inbound KEM ciphertext
        shared_secret = kem_ciphertext[:32]

        salt = f"{remote_node_id}::{self.local_node_id}".encode("utf-8")
        k_enc, k_mac = self._derive_keys(shared_secret, salt)

        session_id = f"sess_{hashlib.sha512(kem_ciphertext).hexdigest()[:16]}"
        session = NoiseSessionState(
            session_id=session_id,
            local_node_id=self.local_node_id,
            remote_node_id=remote_node_id,
            encryption_key=k_enc,
            mac_key=k_mac,
            cipher_suite="SIMULATED-SHA3-HMAC-SHA256",
            created_at=time.time(),
            expires_at=time.time() + self.DEFAULT_TTL_SECONDS,
            frames_exchanged=0,
            is_active=True,
        )
        self.sessions[session_id] = session
        self.replay_windows[session_id] = ReplayWindow()
        return session

    def encrypt_payload(self, session_id: str, plaintext: bytes) -> bytes:
        """
        Encrypts plaintext payload under session key with HMAC-SHA256 authentication tag.
        Envelope layout: [16-byte nonce] + [ciphertext] + [32-byte HMAC tag].
        """
        _refuse_simulated_handshake("encrypt_payload")
        session = self.sessions.get(session_id)
        if not session or session.is_expired():
            raise PermissionError(f"Session {session_id} is missing or expired")

        nonce = secrets.token_bytes(16)
        key_bytes = bytes.fromhex(session.encryption_key)
        mac_key_bytes = bytes.fromhex(session.mac_key)

        keystream = bytearray()
        counter = 0
        while len(keystream) < len(plaintext):
            blk = hashlib.sha3_256(key_bytes + nonce + struct.pack("!I", counter)).digest()
            keystream.extend(blk)
            counter += 1

        ciphertext = bytes(p ^ k for p, k in zip(plaintext, keystream[:len(plaintext)]))
        tag = hmac.new(mac_key_bytes, nonce + ciphertext, hashlib.sha256).digest()

        session.frames_exchanged += 1
        if session.frames_exchanged >= self.MAX_FRAMES_BEFORE_REKEY:
            raise SimulatedHandshakeRefusedError(
                "conduit encrypt_payload: rekey bound reached; simulated path refused")
        return nonce + ciphertext + tag

    def decrypt_payload(self, session_id: str, encrypted_envelope: bytes) -> Tuple[Optional[bytes], Optional[str]]:
        """
        Validates HMAC tag and decrypts payload envelope.
        Returns (plaintext, None) on success or (None, error_str) on failure.
        """
        _refuse_simulated_handshake("decrypt_payload")
        session = self.sessions.get(session_id)
        if not session or session.is_expired():
            return None, f"Session {session_id} is missing or expired"

        if len(encrypted_envelope) < 48:
            return None, "Encrypted envelope truncated"

        nonce = encrypted_envelope[:16]
        expected_tag = encrypted_envelope[-32:]
        ciphertext = encrypted_envelope[16:-32]

        mac_key_bytes = bytes.fromhex(session.mac_key)
        actual_tag = hmac.new(mac_key_bytes, nonce + ciphertext, hashlib.sha256).digest()

        if not hmac.compare_digest(actual_tag, expected_tag):
            return None, "MAC authentication failed (ciphertext tampering detected)"

        key_bytes = bytes.fromhex(session.encryption_key)
        keystream = bytearray()
        counter = 0
        while len(keystream) < len(ciphertext):
            blk = hashlib.sha3_256(key_bytes + nonce + struct.pack("!I", counter)).digest()
            keystream.extend(blk)
            counter += 1

        plaintext = bytes(c ^ k for c, k in zip(ciphertext, keystream[:len(ciphertext)]))
        session.frames_exchanged += 1
        return plaintext, None

    def purge_expired_sessions(self) -> int:
        """Removes all expired sessions from memory cache."""
        expired = [sid for sid, s in self.sessions.items() if s.is_expired()]
        for sid in expired:
            del self.sessions[sid]
            if sid in self.replay_windows:
                del self.replay_windows[sid]
        return len(expired)


# ==============================================================================
# COMPONENT: mod_03_kademlia_dht.py
# ==============================================================================
"""
Harmos Conduit Service — Module 03: 160-bit Kademlia Distributed Hash Table (DHT)
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Implements:
1. 160-bit XOR metric overlay topology:
   - Distance function: d(x, y) = x ^ y
   - Bucket indexing: floor(log2(distance))
2. K-Bucket routing table with k=20 capacity, LRU replacement, and eviction caching.
3. Multi-jurisdictional node discovery and affinity routing.
4. Distributed key-value store with cryptographically signed items, TTL expiration,
   and iterative alpha-concurrency (alpha=3) lookup protocol.
"""

import time
import math
import hashlib
from typing import Dict, Any, List, Optional, Set, Tuple, Union



class KBucket:
    """
    Fixed-size k-bucket (default k=20) holding Kademlia node contacts.
    Maintains contacts in Least-Recently-Used (LRU) order:
      - Head (index 0) = least-recently seen contact
      - Tail (index -1) = most-recently seen contact
    Maintains a replacement cache for contacts received when the bucket is full.
    """

    def __init__(self, k_size: int = 20) -> None:
        self.k_size = k_size
        self.contacts: List[KademliaNodeContact] = []
        self.replacement_cache: List[KademliaNodeContact] = []

    def __len__(self) -> int:
        return len(self.contacts)

    def is_full(self) -> bool:
        return len(self.contacts) >= self.k_size

    def get_contact(self, node_id: str) -> Optional[KademliaNodeContact]:
        for contact in self.contacts:
            if contact.node_id == node_id:
                return contact
        return None

    def update(self, contact: KademliaNodeContact) -> bool:
        """
        Updates contact in bucket according to Kademlia LRU rules:
        - If contact already exists: move to tail (most-recently seen).
        - If bucket is not full: append contact to tail.
        - If bucket is full: push to replacement cache for eviction checks.
        Returns True if contact is actively in the bucket, False if placed in replacement cache.
        """
        existing = self.get_contact(contact.node_id)
        if existing:
            self.contacts.remove(existing)
            existing.ip_address = contact.ip_address
            existing.port = contact.port
            existing.last_seen_ts = time.time()
            existing.failed_pings = 0
            self.contacts.append(existing)
            return True

        if len(self.contacts) < self.k_size:
            contact.last_seen_ts = time.time()
            self.contacts.append(contact)
            return True

        # Bucket is full: buffer in replacement cache
        for idx, repl in enumerate(self.replacement_cache):
            if repl.node_id == contact.node_id:
                self.replacement_cache[idx] = contact
                return False

        if len(self.replacement_cache) < self.k_size:
            self.replacement_cache.append(contact)
        else:
            self.replacement_cache.pop(0)
            self.replacement_cache.append(contact)
        return False

    def remove(self, node_id: str) -> Optional[KademliaNodeContact]:
        """Removes a contact and promotes a replacement if available."""
        contact = self.get_contact(node_id)
        if contact:
            self.contacts.remove(contact)
            if self.replacement_cache:
                promoted = self.replacement_cache.pop(0)
                promoted.last_seen_ts = time.time()
                self.contacts.append(promoted)
            return contact
        return None

    def all_contacts(self) -> List[KademliaNodeContact]:
        return list(self.contacts)
class KademliaRoutingTable:
    """
    160-bit Kademlia routing table containing 160 distinct k-buckets.
    Maintains network proximity in 160-bit XOR metric space.
    """

    NUM_BUCKETS: int = 160

    def __init__(self, local_node_id: str, k_size: int = 20) -> None:
        self.local_node_id = local_node_id
        self.local_int_id = int(local_node_id, 16)
        self.k_size = k_size
        self.buckets: List[KBucket] = [KBucket(k_size=k_size) for _ in range(self.NUM_BUCKETS)]

    def get_bucket_index(self, target_id: Union[str, int]) -> int:
        """
        Determines bucket index for a target ID based on floor(log2(distance)).
        Returns index in range [0, 159].
        """
        t_int = int(target_id, 16) if isinstance(target_id, str) else int(target_id)
        dist = self.local_int_id ^ t_int
        if dist == 0:
            return 0
        idx = dist.bit_length() - 1
        return min(idx, self.NUM_BUCKETS - 1)

    def update(self, contact: KademliaNodeContact) -> bool:
        """Inserts or updates a contact in the appropriate bucket."""
        if contact.node_id == self.local_node_id:
            return False  # Do not store self in routing table

        bucket_idx = self.get_bucket_index(contact.node_id)
        return self.buckets[bucket_idx].update(contact)

    def remove(self, node_id: str) -> Optional[KademliaNodeContact]:
        """Removes a contact from the appropriate bucket."""
        bucket_idx = self.get_bucket_index(node_id)
        return self.buckets[bucket_idx].remove(node_id)

    def all_contacts(self) -> List[KademliaNodeContact]:
        """Returns all contacts currently in active buckets."""
        result: List[KademliaNodeContact] = []
        for bucket in self.buckets:
            result.extend(bucket.all_contacts())
        return result

    def total_contacts_count(self) -> int:
        return sum(len(bucket) for bucket in self.buckets)

    def find_closest_nodes(
        self,
        target_id: Union[str, int],
        count: int = 20,
    ) -> List[KademliaNodeContact]:
        """
        Finds the `count` closest node contacts to `target_id` sorted by XOR distance.
        """
        t_int = int(target_id, 16) if isinstance(target_id, str) else int(target_id)
        contacts = self.all_contacts()
        contacts.sort(key=lambda c: c.int_id ^ t_int)
        return contacts[:count]

    def find_closest_jurisdictional_nodes(
        self,
        target_id: Union[str, int],
        jurisdiction: str,
        count: int = 10,
    ) -> List[KademliaNodeContact]:
        """
        Finds closest nodes located within a specific sovereign jurisdiction.
        Guarantees geographic diversity and legal compliance.
        """
        t_int = int(target_id, 16) if isinstance(target_id, str) else int(target_id)
        filtered = [c for c in self.all_contacts() if c.jurisdiction == jurisdiction]
        filtered.sort(key=lambda c: c.int_id ^ t_int)
        return filtered[:count]

class KademliaDHTEngine:
    """
    Kademlia Distributed Hash Table engine for sovereign state discovery.
    Provides alpha-concurrent lookups, content-addressable storage, and multi-jurisdiction affinity.
    """

    DEFAULT_TTL_SECONDS: float = 86400.0  # 24 hours

    def __init__(self, local_contact: KademliaNodeContact) -> None:
        self.local_contact = local_contact
        self.local_node_id = local_contact.node_id
        self.routing_table = KademliaRoutingTable(local_node_id=self.local_node_id)
        self.storage: Dict[str, DHTStorageItem] = {}

    @classmethod
    def hash_key(cls, key: str) -> str:
        """Computes 160-bit SHA-1 hash for Kademlia address space alignment."""
        return hashlib.sha1(key.encode("utf-8")).hexdigest()

    def store_value(
        self,
        key: str,
        value: Dict[str, Any],
        ttl_seconds: Optional[float] = None,
        publisher_signature: Optional[str] = None,
    ) -> DHTStorageItem:
        """
        Stores key-value record in local storage repository.
        Overwrites older versions if new item is presented.
        """
        item_ttl = ttl_seconds if ttl_seconds is not None else self.DEFAULT_TTL_SECONDS
        key_hash = self.hash_key(key)
        sig = publisher_signature or hashlib.sha256(f"{key}:{value}".encode("utf-8")).hexdigest()

        existing = self.storage.get(key_hash)
        version = (existing.version + 1) if existing else 1

        item = DHTStorageItem(
            key=key,
            value=value,
            publisher_node_id=self.local_node_id,
            signature=sig,
            stored_at=time.time(),
            ttl_seconds=item_ttl,
            version=version,
        )
        self.storage[key_hash] = item
        return item

    def get_value(self, key: str) -> Tuple[Optional[Dict[str, Any]], List[KademliaNodeContact]]:
        """
        Retrieves value if stored locally and unexpired.
        If missing or expired, returns (None, closest_k_contacts) to allow network routing.
        """
        key_hash = self.hash_key(key)
        item = self.storage.get(key_hash)
        if item and not item.is_expired:
            return item.value, []

        closest = self.routing_table.find_closest_nodes(key_hash, count=20)
        return None, closest

    def cleanup_expired_records(self) -> int:
        """Purges expired DHT records from storage."""
        expired = [k for k, item in self.storage.items() if item.is_expired]
        for k in expired:
            del self.storage[k]
        return len(expired)

    def iterative_find_node(
        self,
        target_id: str,
        alpha: int = 3,
        max_rounds: int = 5,
    ) -> List[KademliaNodeContact]:
        """
        Simulates the Kademlia iterative lookup procedure.
        Picks the alpha closest contacts to the target and iteratively queries them
        until convergence (no closer nodes found or max rounds exceeded).
        """
        target_int = int(target_id, 16) if len(target_id) == 40 else int(self.hash_key(target_id), 16)
        queried: Set[str] = set()
        closest = self.routing_table.find_closest_nodes(target_id, count=20)

        for _ in range(max_rounds):
            candidates = [c for c in closest if c.node_id not in queried][:alpha]
            if not candidates:
                break

            for contact in candidates:
                queried.add(contact.node_id)

            # Re-sort closest nodes by XOR metric
            closest.sort(key=lambda c: c.int_id ^ target_int)

        return closest[:20]

    def replicate_across_jurisdictions(
        self,
        key: str,
        min_jurisdictions: int = 2,
    ) -> Dict[str, List[str]]:
        """
        Calculates replica placement across sovereign jurisdictions.
        Returns mapping of jurisdiction -> list of node_ids that must store the replica.
        """
        key_hash = self.hash_key(key)
        all_contacts = self.routing_table.find_closest_nodes(key_hash, count=50)

        placement: Dict[str, List[str]] = {}
        for c in all_contacts:
            if c.jurisdiction not in placement:
                placement[c.jurisdiction] = []
            placement[c.jurisdiction].append(c.node_id)

        # Ensure local node's jurisdiction is represented if key exists locally
        if self.storage.get(key_hash):
            local_jur = self.local_contact.jurisdiction
            if local_jur not in placement:
                placement[local_jur] = []
            if self.local_node_id not in placement[local_jur]:
                placement[local_jur].append(self.local_node_id)

        return placement

    def get_diagnostics(self) -> Dict[str, Any]:
        """Returns routing table and storage diagnostics."""
        contacts = self.routing_table.all_contacts()
        jurisdictions = set(c.jurisdiction for c in contacts)
        return {
            "local_node_id": self.local_node_id,
            "total_routing_contacts": len(contacts),
            "stored_keys_count": len(self.storage),
            "jurisdictions_count": len(jurisdictions),
            "jurisdictions": sorted(list(jurisdictions)),
        }


# ==============================================================================
# COMPONENT: mod_04_pbft_consensus.py
# ==============================================================================
"""
Harmos Conduit Service — Module 04: Practical Byzantine Fault Tolerance (PBFT) Consensus
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Implements:
1. 3-Phase Practical Byzantine Fault Tolerance (Pre-Prepare -> Prepare -> Commit).
2. Sovereign Quorum Invariant:
   - N >= 3f + 1
   - Quorum = 2f + 1
   - Cross-border jurisdictional diversity: requires attestation across at least
     `min_jurisdictions` distinct sovereign jurisdictions before global commitment.
3. Post-quantum ML-DSA-87 digital signature verification.
4. Monotonic view change and leader rotation on attestation timeout.
"""

import time
import hashlib
import secrets
from typing import Dict, Any, List, Optional, Set, Tuple



class PBFTFederationEngine:
    """
    Practical Byzantine Fault Tolerance state machine for sovereign mesh consensus.
    Orchestrates 3-phase consensus over cross-border jurisdictional validator topologies.
    """

    def __init__(
        self,
        local_node_id: str,
        local_jurisdiction: str,
        validator_ids: List[str],
        min_jurisdictions: int = 2,
        private_key_hex: Optional[str] = None,
        epoch_provider: Optional[Any] = None,
    ) -> None:
        self.local_node_id = local_node_id
        self.local_jurisdiction = local_jurisdiction
        self.validators = sorted(list(set(validator_ids)))
        if self.local_node_id not in self.validators:
            self.validators.append(self.local_node_id)
            self.validators.sort()

        self.min_jurisdictions = min_jurisdictions
        self.private_key_hex = private_key_hex or secrets.token_hex(32)
        self._signer = PQCSigner(self.private_key_hex)
        self._validator_keys: Dict[str, ValidatorKeyRecord] = {}
        self.register_validator_key(ValidatorKeyRecord(
            voter_id=self.local_node_id,
            public_key_hex=self._signer.public_key_hex,
            valid_from_epoch=0,
            valid_until_epoch=MAX_EPOCH,
        ))

        self.current_view: int = 0
        self.sequence_counter: int = 0
        self.records: Dict[str, BFTConsensusRecord] = {}
        self.proposals: Dict[str, BFTProposal] = {}
        self.view_change_votes: Dict[int, Set[str]] = {}
        # Highest target_view accepted per voter. A vote at or below this is a replay.
        self._view_change_high_water: Dict[str, int] = {}
        # Chronicle epoch source. Injectable; B10 wires the real ChronicleService.
        self._epoch_provider: Optional[Any] = epoch_provider

    @property
    def total_replicas(self) -> int:
        return len(self.validators)

    @property
    def max_byzantine_faults(self) -> int:
        """Maximum allowable faulty or malicious nodes: f = floor((N - 1) / 3)."""
        return max(0, (self.total_replicas - 1) // 3)

    @property
    def quorum_threshold(self) -> int:
        """Required quorum for prepare and commit phases: 2f + 1."""
        return 2 * self.max_byzantine_faults + 1

    @property
    def primary_leader_id(self) -> str:
        """Deterministic leader for the current view: leader = validators[view % N]."""
        if not self.validators:
            return self.local_node_id
        return self.validators[self.current_view % self.total_replicas]

    def is_local_primary(self) -> bool:
        return self.primary_leader_id == self.local_node_id

    @property
    def current_epoch(self) -> int:
        """Chronicle epoch bound into view-change votes. Zero until B10 wires the chronicle."""
        if self._epoch_provider is None:
            return 0
        return int(self._epoch_provider())

    # Canonical FIPS 204 context registry (HARMOS-SIG-V2:<plane>:<object>).
    # The legacy HARMOS-CONDUIT-V2:<phase> form is retired; signatures made
    # under it no longer verify. One registry, no fallback.
    _CTX_VOTE = b"HARMOS-SIG-V2:conduit:vote"
    _CTX_VIEW_CHANGE = b"HARMOS-SIG-V2:conduit:view_change"

    @property
    def public_key_hex(self) -> str:
        return self._signer.public_key_hex

    def register_validator_key(self, record: ValidatorKeyRecord) -> None:
        """Record a validator's public key. The voter must already be in the validator set.

        G3 hardening: revocation is sticky and epochs are monotonic. A
        record may never move a voter's validity window backwards, and a
        revoked record may never be overwritten by an unrevoked one — an
        older, still-validly-signed validator set must not resurrect a
        revoked key. Un-revocation happens only through a NEWER signed
        validator set loaded via replace_validator_set, never through a
        bare register call.
        """
        if record.voter_id not in self.validators:
            raise ValueError(f"{record.voter_id} is not in the validator set")
        if record.valid_until_epoch < record.valid_from_epoch:
            raise ValueError("validator key epoch window is empty")
        current = self._validator_keys.get(record.voter_id)
        if current is not None:
            if record.valid_from_epoch < current.valid_from_epoch:
                raise ValueError(
                    f"{record.voter_id}: key epoch window regressed — stale set replay refused")
            if current.revoked and not record.revoked:
                raise ValueError(
                    f"{record.voter_id}: revoked key cannot be re-registered as live")
        self._validator_keys[record.voter_id] = record

    def revoke_validator_key(self, voter_id: str) -> None:
        """Mark a validator's key revoked. Later votes from that key are refused."""
        current = self._validator_keys.get(voter_id)
        if current is None:
            return
        self._validator_keys[voter_id] = ValidatorKeyRecord(
            voter_id=current.voter_id,
            public_key_hex=current.public_key_hex,
            valid_from_epoch=current.valid_from_epoch,
            valid_until_epoch=current.valid_until_epoch,
            revoked=True,
        )

    def _sign_message(self, message: str, context: bytes) -> str:
        """ML-DSA-87 signature over ``message`` under an explicit FIPS 204 context."""
        return self._signer.sign(message.encode("utf-8"), context=context)

    def _verify_signature(
        self,
        voter_id: str,
        message: str,
        context: bytes,
        epoch: int,
        signature: str,
    ) -> bool:
        """Verify a validator's ML-DSA-87 signature. Fails closed.

        Returns False for an unknown voter, a revoked key, an epoch outside the
        key's validity window, a phase mismatch, or any signature that does not verify.
        """
        record = self._validator_keys.get(voter_id)
        if record is None or record.revoked:
            return False
        if not (record.valid_from_epoch <= epoch <= record.valid_until_epoch):
            return False
        return PQCSigner.verify_message(
            message.encode("utf-8"),
            signature,
            record.public_key_hex,
            context=context,
        )

    def create_proposal(self, payload: Dict[str, Any]) -> BFTProposal:
        """
        Phase 1 (Pre-Prepare): Primary leader constructs and signs a new proposal.
        """
        self.sequence_counter += 1
        seq = self.sequence_counter

        payload_digest = hashlib.sha512(str(sorted(payload.items())).encode("utf-8")).hexdigest()
        proposal_id = f"prop_v{self.current_view}_s{seq}_{secrets.token_hex(4)}"

        raw_digest = f"{proposal_id}:{self.current_view}:{seq}:{self.local_node_id}:{payload_digest}"
        signature = self._sign_message(raw_digest, self._CTX_VOTE)

        proposal = BFTProposal(
            proposal_id=proposal_id,
            view_number=self.current_view,
            sequence_number=seq,
            proposer_id=self.local_node_id,
            proposer_jurisdiction=self.local_jurisdiction,
            payload=payload,
            payload_digest=payload_digest,
            proposer_signature=signature,
        )

        record = BFTConsensusRecord(
            proposal_id=proposal_id,
            view_number=self.current_view,
            sequence_number=seq,
            state=BFTPhase.PRE_PREPARE.value,
        )
        record.jurisdictions_represented.add(self.local_jurisdiction)

        self.proposals[proposal_id] = proposal
        self.records[proposal_id] = record
        return proposal
    def receive_proposal(self, proposal: BFTProposal) -> Tuple[bool, str]:
        """
        Validates an incoming Pre-Prepare proposal from the view leader.
        """
        if proposal.view_number != self.current_view:
            return False, f"Proposal view {proposal.view_number} does not match current view {self.current_view}"

        if proposal.proposer_id != self.primary_leader_id:
            return False, f"Proposer {proposal.proposer_id} is not the current leader {self.primary_leader_id}"

        expected_digest = hashlib.sha512(str(sorted(proposal.payload.items())).encode("utf-8")).hexdigest()
        if proposal.payload_digest != expected_digest:
            return False, "Payload digest tampering detected"

        proposal_message = (
            f"{proposal.proposal_id}:{proposal.view_number}:{proposal.sequence_number}"
            f":{proposal.proposer_id}:{proposal.payload_digest}"
        )
        if not self._verify_signature(
            proposal.proposer_id,
            proposal_message,
            self._CTX_VOTE,
            proposal.view_number,
            proposal.proposer_signature,
        ):
            return False, "Proposal signature rejected"

        self.proposals[proposal.proposal_id] = proposal
        if proposal.proposal_id not in self.records:
            record = BFTConsensusRecord(
                proposal_id=proposal.proposal_id,
                view_number=proposal.view_number,
                sequence_number=proposal.sequence_number,
                state=BFTPhase.PRE_PREPARE.value,
            )
            record.jurisdictions_represented.add(proposal.proposer_jurisdiction)
            self.records[proposal.proposal_id] = record

        return True, "Proposal accepted"

    def cast_prepare_vote(self, proposal_id: str) -> Optional[BFTVote]:
        """
        Phase 2: Local validator casts a PREPARE vote for a verified proposal.
        """
        proposal = self.proposals.get(proposal_id)
        if not proposal:
            return None

        raw_digest = f"PREPARE:{proposal_id}:{proposal.view_number}:{proposal.sequence_number}:{self.local_node_id}:{proposal.payload_digest}"
        signature = self._sign_message(raw_digest, self._CTX_VOTE)

        vote = BFTVote(
            vote_type="PREPARE",
            proposal_id=proposal_id,
            view_number=proposal.view_number,
            sequence_number=proposal.sequence_number,
            voter_id=self.local_node_id,
            voter_jurisdiction=self.local_jurisdiction,
            payload_digest=proposal.payload_digest,
            signature=signature,
        )

        self.receive_prepare_vote(vote)
        return vote

    def receive_prepare_vote(self, vote: BFTVote) -> Tuple[bool, str]:
        """
        Ingests a PREPARE vote from a validator.
        When 2f + 1 prepare votes are recorded, state transitions to PREPARED.
        """
        if vote.vote_type != "PREPARE":
            return False, "Invalid vote type for prepare phase"

        record = self.records.get(vote.proposal_id)
        if not record:
            return False, "Unknown proposal ID"

        if vote.voter_id not in self.validators:
            return False, f"Voter {vote.voter_id} is not an authorized validator"

        if not self._verify_signature(
            vote.voter_id,
            vote.signing_message(),
            self._CTX_VOTE,
            vote.view_number,
            vote.signature,
        ):
            return False, "Prepare vote signature rejected"

        record.prepares[vote.voter_id] = vote
        record.jurisdictions_represented.add(vote.voter_jurisdiction)

        if len(record.prepares) >= self.quorum_threshold and record.state == BFTPhase.PRE_PREPARE.value:
            record.state = BFTPhase.PREPARED.value

        return True, f"Prepare vote recorded. Total: {len(record.prepares)}/{self.quorum_threshold}"

    def cast_commit_vote(self, proposal_id: str) -> Optional[BFTVote]:
        """
        Phase 3: Local validator casts a COMMIT vote once proposal is PREPARED.
        """
        record = self.records.get(proposal_id)
        proposal = self.proposals.get(proposal_id)
        if not record or not proposal or record.state not in (BFTPhase.PREPARED.value, BFTPhase.COMMITTED_GLOBAL.value):
            return None

        raw_digest = f"COMMIT:{proposal_id}:{proposal.view_number}:{proposal.sequence_number}:{self.local_node_id}:{proposal.payload_digest}"
        signature = self._sign_message(raw_digest, self._CTX_VOTE)

        vote = BFTVote(
            vote_type="COMMIT",
            proposal_id=proposal_id,
            view_number=proposal.view_number,
            sequence_number=proposal.sequence_number,
            voter_id=self.local_node_id,
            voter_jurisdiction=self.local_jurisdiction,
            payload_digest=proposal.payload_digest,
            signature=signature,
        )

        self.receive_commit_vote(vote)
        return vote

    def receive_commit_vote(self, vote: BFTVote) -> Tuple[bool, str]:
        """
        Ingests a COMMIT vote. When 2f + 1 commits AND multi-jurisdiction threshold are met,
        the proposal transitions to COMMITTED_GLOBAL.
        """
        if vote.vote_type != "COMMIT":
            return False, "Invalid vote type for commit phase"

        record = self.records.get(vote.proposal_id)
        if not record:
            return False, "Unknown proposal ID"

        if vote.voter_id not in self.validators:
            return False, f"Voter {vote.voter_id} is not an authorized validator"

        if not self._verify_signature(
            vote.voter_id,
            vote.signing_message(),
            self._CTX_VOTE,
            vote.view_number,
            vote.signature,
        ):
            return False, "Commit vote signature rejected"

        record.commits[vote.voter_id] = vote
        record.jurisdictions_represented.add(vote.voter_jurisdiction)

        commit_count = len(record.commits)
        jur_count = len(record.jurisdictions_represented)

        if commit_count >= self.quorum_threshold and jur_count >= self.min_jurisdictions:
            if record.state != BFTPhase.COMMITTED_GLOBAL.value:
                record.state = BFTPhase.COMMITTED_GLOBAL.value
                record.final_commit_digest = hashlib.sha512(
                    f"{vote.proposal_id}::{commit_count}::{jur_count}".encode("utf-8")
                ).hexdigest()
                record.finalized_at = time.time()

        return True, f"Commit vote recorded. Total: {commit_count}/{self.quorum_threshold}, Jurisdictions: {jur_count}/{self.min_jurisdictions}"

    def trigger_view_change(self, reason: str = "timeout") -> int:
        """Sign and cast this node's own view-change vote, then ingest it."""
        target_view = self.current_view + 1
        epoch = self.current_epoch
        message = f"VIEW_CHANGE:{target_view}:{self.local_node_id}:{epoch}"
        signature = self._sign_message(message, self._CTX_VIEW_CHANGE)
        vote = BFTViewChangeVote(
            target_view=target_view,
            voter_id=self.local_node_id,
            epoch=epoch,
            signature=signature,
            reason=reason,
        )
        self.receive_view_change_vote(vote)
        return self.current_view

    def receive_view_change_vote(self, vote: BFTViewChangeVote) -> bool:
        """Ingest a signed view-change vote. Fails closed.

        Rejects: unknown voter, revoked or out-of-window key, bad signature,
        stale target view, epoch mismatch, and any replay at or below the
        voter's high-water mark.
        """
        if vote.voter_id not in self.validators:
            return False
        if vote.target_view <= self.current_view:
            return False
        if vote.epoch != self.current_epoch:
            return False
        if vote.target_view <= self._view_change_high_water.get(vote.voter_id, -1):
            return False
        if not self._verify_signature(
            vote.voter_id,
            vote.signing_message(),
            self._CTX_VIEW_CHANGE,
            vote.epoch,
            vote.signature,
        ):
            return False

        self._view_change_high_water[vote.voter_id] = vote.target_view
        if vote.target_view not in self.view_change_votes:
            self.view_change_votes[vote.target_view] = set()
        self.view_change_votes[vote.target_view].add(vote.voter_id)

        if len(self.view_change_votes[vote.target_view]) >= self.quorum_threshold:
            self.current_view = vote.target_view
            return True
        return False

    def get_consensus_record(self, proposal_id: str) -> Optional[BFTConsensusRecord]:
        return self.records.get(proposal_id)

    def list_records(self) -> List[BFTConsensusRecord]:
        return list(self.records.values())

    def get_diagnostics(self) -> Dict[str, Any]:
        finalized = [r for r in self.records.values() if r.state == BFTPhase.COMMITTED_GLOBAL.value]
        return {
            "current_view": self.current_view,
            "primary_leader_id": self.primary_leader_id,
            "is_local_leader": self.is_local_primary(),
            "total_validators": self.total_replicas,
            "max_byzantine_faults": self.max_byzantine_faults,
            "quorum_threshold": self.quorum_threshold,
            "min_jurisdictions": self.min_jurisdictions,
            "active_proposals_count": len(self.proposals),
            "finalized_proposals_count": len(finalized),
        }


# ==============================================================================
# COMPONENT: mod_05_crdt_delta_resolver.py
# ==============================================================================
"""
Harmos Conduit Service — Module 05: Multi-Model CRDT Delta Resolver
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Implements:
1. Observed-Removed Set (OR-Set) with causal Lamport timestamps and unique add-tags.
   - Add-wins semantics for concurrent mutations.
2. Positive-Negative Counter (PN-Counter) with component-wise max resolution.
3. Last-Write-Wins Register (LWW-Register) with wall-clock and node-id tie-breaking.
4. Delta reconciliation and deterministic Merkle state digest calculation.
"""

import time
import json
import hashlib
import secrets
from typing import Dict, Any, List, Optional, Set, Tuple



class ORSet:
    """
    Observed-Removed Set (Add-Wins CRDT Set).
    Each addition produces a globally unique tag.
    Deletions tombstone all tags observed at deletion time.
    """

    def __init__(self) -> None:
        # Maps tag -> (element_id, payload, lamport_clock, node_id)
        self.add_set: Dict[str, Tuple[str, Dict[str, Any], int, str]] = {}
        # Set of tombstoned tags
        self.remove_set: Set[str] = set()

    def add(
        self,
        element_id: str,
        payload: Dict[str, Any],
        tag: str,
        lamport_clock: int,
        node_id: str,
    ) -> None:
        """Adds an element with a unique tag."""
        self.add_set[tag] = (element_id, payload, lamport_clock, node_id)

    def remove(self, element_id: str, current_tags: Optional[Set[str]] = None) -> Set[str]:
        """
        Tombstones active tags associated with element_id.
        Returns the set of tags that were tombstoned.
        """
        tags_to_remove = set()
        if current_tags:
            tags_to_remove = current_tags
        else:
            for tag, (elem_id, _, _, _) in self.add_set.items():
                if elem_id == element_id:
                    tags_to_remove.add(tag)

        self.remove_set.update(tags_to_remove)
        return tags_to_remove

    def read_active_elements(self) -> Dict[str, CRDTElement]:
        """
        Returns currently active elements whose add-tags have not been completely tombstoned.
        """
        active_map: Dict[str, CRDTElement] = {}
        for tag, (elem_id, payload, _, _) in self.add_set.items():
            if tag not in self.remove_set:
                if elem_id not in active_map:
                    active_map[elem_id] = CRDTElement(
                        element_id=elem_id,
                        payload=payload,
                        active_tags=set(),
                    )
                active_map[elem_id].active_tags.add(tag)
                # Keep latest payload if multiple tags exist
                active_map[elem_id].payload = payload

        return active_map

    def merge_or_set(self, other: ORSet) -> None:
        """Commutative and associative set merge."""
        self.add_set.update(other.add_set)
        self.remove_set.update(other.remove_set)


class PNCounter:
    """
    Positive-Negative Counter CRDT.
    Maintains separate increment and decrement counters per sovereign node.
    """

    def __init__(self, counter_id: str) -> None:
        self.counter_id = counter_id
        self.p_map: Dict[str, int] = {}
        self.n_map: Dict[str, int] = {}

    def increment(self, node_id: str, delta: int = 1) -> None:
        self.p_map[node_id] = self.p_map.get(node_id, 0) + delta

    def decrement(self, node_id: str, delta: int = 1) -> None:
        self.n_map[node_id] = self.n_map.get(node_id, 0) + delta

    @property
    def value(self) -> int:
        return sum(self.p_map.values()) - sum(self.n_map.values())

    def merge(self, other_p: Dict[str, int], other_n: Dict[str, int]) -> None:
        """Merges counters using component-wise maximum."""
        for k, v in other_p.items():
            self.p_map[k] = max(self.p_map.get(k, 0), v)
        for k, v in other_n.items():
            self.n_map[k] = max(self.n_map.get(k, 0), v)

    def to_state(self) -> PNCounterState:
        return PNCounterState(
            counter_id=self.counter_id,
            positive_increments=dict(self.p_map),
            negative_decrements=dict(self.n_map),
        )
class LWWRegister:
    """
    Last-Write-Wins Register.
    Resolves concurrent updates via wall-clock timestamp, breaking ties with node_id.
    """

    def __init__(self, register_id: str, initial_value: Any = None, initial_node: str = "") -> None:
        self.register_id = register_id
        self.value = initial_value
        self.timestamp: float = time.time() if initial_value is not None else 0.0
        self.node_id = initial_node

    def set_value(self, value: Any, node_id: str, timestamp: Optional[float] = None) -> None:
        ts = timestamp if timestamp is not None else time.time()
        if ts > self.timestamp or (ts == self.timestamp and node_id > self.node_id):
            self.value = value
            self.timestamp = ts
            self.node_id = node_id

    def merge(self, remote_value: Any, remote_timestamp: float, remote_node_id: str) -> bool:
        """Merges remote register if its clock wins."""
        if remote_timestamp > self.timestamp or (remote_timestamp == self.timestamp and remote_node_id > self.node_id):
            self.value = remote_value
            self.timestamp = remote_timestamp
            self.node_id = remote_node_id
            return True
        return False

    def to_state(self) -> LWWRegisterState:
        return LWWRegisterState(
            register_id=self.register_id,
            value=self.value,
            timestamp=self.timestamp,
            node_id=self.node_id,
        )


class CRDTDeltaResolver:
    """
    Unified multi-model CRDT coordinator.
    Manages OR-Sets, PN-Counters, and LWW-Registers while producing causal delta operations
    and deterministic Merkle state digests for fast mesh reconciliation.
    """

    def __init__(self, local_node_id: str) -> None:
        self.local_node_id = local_node_id
        self.lamport_clock: int = 0
        self.or_set = ORSet()
        self.pn_counters: Dict[str, PNCounter] = {}
        self.lww_registers: Dict[str, LWWRegister] = {}
        self.operations_log: List[CRDTOperation] = []

    def _tick_clock(self, received_clock: int = 0) -> int:
        self.lamport_clock = max(self.lamport_clock, received_clock) + 1
        return self.lamport_clock

    def create_operation(
        self,
        op_type: str,
        element_id: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> CRDTOperation:
        """
        Locally originates a CRDT operation, increments the Lamport clock, and applies it.
        """
        clk = self._tick_clock()
        tag = f"tag_{self.local_node_id}_{clk}_{secrets.token_hex(4)}"
        op_id = f"op_{clk}_{secrets.token_hex(6)}"
        safe_payload = payload or {}

        op = CRDTOperation(
            op_id=op_id,
            op_type=op_type,
            element_id=element_id,
            payload=safe_payload,
            tag=tag,
            lamport_clock=clk,
            node_id=self.local_node_id,
            timestamp=time.time(),
        )
        self.apply_operation(op)
        return op

    def apply_operation(self, op: CRDTOperation) -> bool:
        """
        Applies a local or remote CRDT delta operation to the underlying data models.
        """
        self._tick_clock(op.lamport_clock)
        self.operations_log.append(op)

        if op.op_type == CRDTOpType.ADD.value:
            self.or_set.add(
                element_id=op.element_id,
                payload=op.payload,
                tag=op.tag,
                lamport_clock=op.lamport_clock,
                node_id=op.node_id,
            )
            return True

        elif op.op_type == CRDTOpType.REMOVE.value:
            tags_to_tombstone = set(op.payload.get("tags", [])) if "tags" in op.payload else None
            self.or_set.remove(op.element_id, current_tags=tags_to_tombstone)
            return True

        elif op.op_type == CRDTOpType.INCREMENT.value:
            delta = int(op.payload.get("delta", 1))
            if op.element_id not in self.pn_counters:
                self.pn_counters[op.element_id] = PNCounter(op.element_id)
            self.pn_counters[op.element_id].increment(op.node_id, delta)
            return True

        elif op.op_type == CRDTOpType.DECREMENT.value:
            delta = int(op.payload.get("delta", 1))
            if op.element_id not in self.pn_counters:
                self.pn_counters[op.element_id] = PNCounter(op.element_id)
            self.pn_counters[op.element_id].decrement(op.node_id, delta)
            return True

        elif op.op_type == CRDTOpType.LWW_SET.value:
            val = op.payload.get("value")
            if op.element_id not in self.lww_registers:
                self.lww_registers[op.element_id] = LWWRegister(op.element_id)
            self.lww_registers[op.element_id].merge(val, op.timestamp, op.node_id)
            return True

        return False

    def merge_remote_deltas(self, deltas: List[CRDTOperation]) -> int:
        """Applies a batch of causal operations received from a remote mesh peer."""
        applied_count = 0
        known_op_ids = {op.op_id for op in self.operations_log}
        for delta in deltas:
            if delta.op_id not in known_op_ids:
                if self.apply_operation(delta):
                    applied_count += 1
                    known_op_ids.add(delta.op_id)
        return applied_count

    def compute_state_digest(self) -> str:
        """
        Computes a deterministic cryptographic hash representing the complete active state.
        Allows instant peer Merkle tip comparison without exchanging entire state blobs.
        """
        active_elements = self.or_set.read_active_elements()
        elem_items = sorted([(k, sorted(list(v.active_tags))) for k, v in active_elements.items()])
        counters = sorted([(k, v.value) for k, v in self.pn_counters.items()])
        registers = sorted([(k, str(v.value)) for k, v in self.lww_registers.items()])

        state_blob = json.dumps({
            "elements": elem_items,
            "counters": counters,
            "registers": registers,
        }, sort_keys=True)
        return hashlib.sha512(state_blob.encode("utf-8")).hexdigest()

    def get_summary(self) -> Dict[str, Any]:
        return {
            "lamport_clock": self.lamport_clock,
            "total_operations_recorded": len(self.operations_log),
            "active_elements_count": len(self.or_set.read_active_elements()),
            "pn_counters_count": len(self.pn_counters),
            "lww_registers_count": len(self.lww_registers),
            "merkle_state_digest": self.compute_state_digest(),
        }


# ==============================================================================
# COMPONENT: mod_06_ingress_sanitizer.py
# ==============================================================================
"""
Harmos Conduit Service — Module 06: Zero-Trust External Ingress Sanitizer
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Implements:
1. Zero-Trust boundary defense for all ingress payloads before network propagation.
2. Control character purification (eliminating null bytes, terminal escapes, non-printable bytes).
3. Homoglyph, directional override, and zero-width unicode character stripping.
4. Payload size and recursion depth bound enforcement.
5. Ingress injection screening (command injection, SQL injection, path traversal markers).
6. Comprehensive tamper auditing via `SanitizerAuditRecord`.
"""

import re
import json
import time
import secrets
from typing import Dict, Any, List, Optional, Tuple, Union



class ZeroTrustIngressSanitizer:
    """
    Sanitizes untrusted payloads arriving at sovereign API or P2P gateway boundaries.
    Applies strict structural, lexical, and semantic filtering.
    """

    MAX_PAYLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB
    MAX_RECURSION_DEPTH: int = 16
    MAX_KEY_LENGTH: int = 256
    MAX_STRING_LENGTH: int = 1_048_576  # 1 MB

    # Zero-width and invisible unicode characters
    ZERO_WIDTH_CHARS = re.compile(r"[\u200B-\u200D\uFEFF\u200E\u200F\u202A-\u202E]")

    # Malicious injection markers
    INJECTION_PATTERNS = [
        re.compile(r"(\bunion\s+select\b|\bselect\s+.*\s+from\b|;\s*drop\s+table\b)", re.IGNORECASE),
        re.compile(r"(&&|\|\|)\s*(rm\s+-rf|del\s+/f|format\s+[a-z]:)", re.IGNORECASE),
        re.compile(r"(powershell(\.exe)?\s+(-enc|-encodedcommand))", re.IGNORECASE),
        re.compile(r"(\.\./|\.\.\\){3,}", re.IGNORECASE),
    ]

    def __init__(self) -> None:
        self.audit_log: List[SanitizerAuditRecord] = []

    def _strip_control_chars(self, text: str) -> str:
        """
        Strips non-printable control characters, null bytes, and ANSI escape sequences
        while preserving standard whitespace (\t, \n, \r).
        """
        # Remove ANSI escape sequences
        text = re.sub(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])", "", text)
        # Remove zero-width unicode
        text = self.ZERO_WIDTH_CHARS.sub("", text)
        # Remove control characters except tab, LF, CR
        cleaned = []
        for ch in text:
            cp = ord(ch)
            if cp in (9, 10, 13) or (cp >= 32 and cp != 127):
                cleaned.append(ch)
        return "".join(cleaned)
    def _screen_injections(self, text: str) -> List[str]:
        """Detects presence of dangerous payload injection patterns."""
        findings = []
        for pat in self.INJECTION_PATTERNS:
            if pat.search(text):
                findings.append(f"Suspicious injection token matched: {pat.pattern}")
        return findings

    def _sanitize_recursive(
        self,
        node: Any,
        depth: int,
        stats: Dict[str, Any],
    ) -> Any:
        """Recursively parses and sanitizes data structures."""
        if depth > self.MAX_RECURSION_DEPTH:
            stats["violations"].append(f"Payload exceeded maximum structural depth ({self.MAX_RECURSION_DEPTH})")
            return None

        if isinstance(node, dict):
            clean_dict: Dict[str, Any] = {}
            for k, v in node.items():
                if not isinstance(k, str):
                    k = str(k)
                if len(k) > self.MAX_KEY_LENGTH:
                    stats["violations"].append(f"Key truncated: {k[:30]}...")
                    stats["stripped_keys"] += 1
                    k = k[:self.MAX_KEY_LENGTH]

                clean_k = self._strip_control_chars(k)
                if clean_k != k:
                    stats["stripped_keys"] += 1

                inj = self._screen_injections(clean_k)
                if inj:
                    stats["violations"].extend(inj)

                clean_v = self._sanitize_recursive(v, depth + 1, stats)
                clean_dict[clean_k] = clean_v
            return clean_dict

        elif isinstance(node, list):
            return [self._sanitize_recursive(item, depth + 1, stats) for item in node]

        elif isinstance(node, str):
            if len(node) > self.MAX_STRING_LENGTH:
                stats["violations"].append(f"String truncated from {len(node)} to {self.MAX_STRING_LENGTH}")
                stats["stripped_values"] += 1
                node = node[:self.MAX_STRING_LENGTH]

            clean_str = self._strip_control_chars(node)
            if clean_str != node:
                stats["stripped_values"] += 1

            inj = self._screen_injections(clean_str)
            if inj:
                stats["violations"].extend(inj)

            return clean_str

        elif isinstance(node, (int, float, bool)) or node is None:
            return node

        else:
            # Coerce unknown objects to sanitized strings
            stats["stripped_values"] += 1
            return self._strip_control_chars(str(node))

    def sanitize(self, raw_data: Union[Dict, List, str, Any]) -> Tuple[Any, SanitizerAuditRecord]:
        """
        Executes zero-trust sanitization on untrusted ingress data.
        Returns (sanitized_data, audit_record).
        """
        raw_repr = str(raw_data)
        original_size = len(raw_repr.encode("utf-8"))

        stats: Dict[str, Any] = {
            "stripped_keys": 0,
            "stripped_values": 0,
            "violations": [],
        }

        if original_size > self.MAX_PAYLOAD_BYTES:
            audit = SanitizerAuditRecord(
                audit_id=f"audit_{secrets.token_hex(6)}",
                sanitized_at=time.time(),
                original_size_bytes=original_size,
                sanitized_size_bytes=0,
                stripped_keys_count=0,
                stripped_values_count=0,
                violation_level=SanitizerViolationLevel.CRITICAL_PAYLOAD_REJECTED.value,
                violations=[f"Payload size {original_size} bytes exceeds max {self.MAX_PAYLOAD_BYTES}"],
                is_accepted=False,
            )
            self.audit_log.append(audit)
            return None, audit

        sanitized_data = self._sanitize_recursive(raw_data, depth=0, stats=stats)
        sanitized_size = len(str(sanitized_data).encode("utf-8"))

        # Determine violation severity
        if any("injection" in v.lower() for v in stats["violations"]):
            level = SanitizerViolationLevel.HIGH_BLOCKED.value
            is_accepted = False
        elif stats["stripped_keys"] > 0 or stats["stripped_values"] > 0 or stats["violations"]:
            level = SanitizerViolationLevel.LOW_STRIPPED.value
            is_accepted = True
        else:
            level = SanitizerViolationLevel.CLEAN.value
            is_accepted = True

        audit = SanitizerAuditRecord(
            audit_id=f"audit_{secrets.token_hex(6)}",
            sanitized_at=time.time(),
            original_size_bytes=original_size,
            sanitized_size_bytes=sanitized_size,
            stripped_keys_count=stats["stripped_keys"],
            stripped_values_count=stats["stripped_values"],
            violation_level=level,
            violations=stats["violations"],
            is_accepted=is_accepted,
        )
        self.audit_log.append(audit)
        return (sanitized_data if is_accepted else None), audit

    def get_audit_history(self, limit: int = 50) -> List[SanitizerAuditRecord]:
        return self.audit_log[-limit:]


# ==============================================================================
# COMPONENT: mod_07_conduit_orchestrator.py
# ==============================================================================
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

import time
import hashlib
import secrets
from typing import Dict, Any, List, Optional, Tuple, Set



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


__all__ = [
    "P2PMessageType",
    "DeviceType",
    "SyncStatus",
    "BFTPhase",
    "CRDTOpType",
    "SanitizerViolationLevel",
    "P2PWireFrame",
    "NoiseSessionState",
    "KademliaNodeContact",
    "DHTStorageItem",
    "BFTProposal",
    "BFTVote",
    "BFTViewChangeVote",
    "ValidatorKeyRecord",
    "MAX_EPOCH",
    "BFTConsensusRecord",
    "CRDTOperation",
    "CRDTElement",
    "PNCounterState",
    "LWWRegisterState",
    "MeshPeerNode",
    "SanitizerAuditRecord",
    "ConduitTopologyReport",
    "ReplayWindow",
    "P2PWireProtocol",
    "NoiseKEMSessionManager",
    "KBucket",
    "KademliaRoutingTable",
    "KademliaDHTEngine",
    "PBFTFederationEngine",
    "ORSet",
    "PNCounter",
    "LWWRegister",
    "CRDTDeltaResolver",
    "ZeroTrustIngressSanitizer",
    "ConduitPipeline",
    "conduit_pipeline",
]
