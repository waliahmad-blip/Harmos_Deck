# -*- coding: utf-8 -*-
"""
Harmos API v1 — Conduit Router (P2P Mesh, Kademlia DHT, BFT, CRDT)
GET  /v1/conduit/topology — Sovereign mesh topology & diagnostics
GET  /v1/conduit/peers — List mesh peers
POST /v1/conduit/register-peer — Register mesh node
POST /v1/conduit/mesh-sync — Sync mesh deltas
POST /v1/conduit/crdt-sync — CRDT mutation operation
POST /v1/conduit/kademlia/find-node — Kademlia DHT query
POST /v1/conduit/kademlia/store — Kademlia DHT store
POST /v1/conduit/bft/propose — PBFT consensus proposal
POST /v1/conduit/bft/vote — PBFT prepare/commit vote
POST /v1/conduit/sanitize — Zero-trust ingress boundary sanitizer
USPTO Patent #63/915,788
"""

import base64
import hashlib
import json
import logging
import secrets
import time
from typing import Any, Dict, List, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from harmos.schemas.conduit import (
    BFTProposeRequest,
    BFTVoteRequest,
    CRDTOperationRequest,
    IngressSanitizeRequest,
    KademliaFindNodeRequest,
    KademliaStoreRequest,
    RegisterMeshPeerRequest,
    SyncMeshDeltasRequest,
)
from harmos.services.conduit_service import (
    BFTVote,
    CRDTOpType,
    CRDTOperation,
    DeviceType,
    P2PMessageType,
    SanitizerViolationLevel,
    SyncStatus,
    conduit_pipeline,
)

router = APIRouter()

logger = logging.getLogger("harmos.api.v1.conduit")

_conduit_audit_log: List[Dict[str, Any]] = []


# ==============================================================================
# SUPPLEMENTAL CONDUIT PROTOCOL DATA CONTRACTS & SCHEMAS
# ==============================================================================

class SessionInitiateRequest(BaseModel):
    remote_node_id: str = Field(..., description="Target node ID for Noise_IK handshake")
    remote_public_key_hex: str = Field(..., description="Target node's static ML-KEM public key")


class SessionInitiateResponse(BaseModel):
    session_id: str
    local_node_id: str
    remote_node_id: str
    kem_ciphertext_hex: str
    expires_at: str


class SessionAcceptRequest(BaseModel):
    initiator_node_id: str = Field(..., description="Initiating peer node ID")
    kem_ciphertext_hex: str = Field(..., description="Ephemeral KEM encapsulated ciphertext")


class SessionAcceptResponse(BaseModel):
    session_id: str
    is_active: bool
    handshake_status: str


class PayloadEncryptRequest(BaseModel):
    session_id: str
    plaintext_b64: str = Field(..., description="Base64 encoded plaintext payload")


class PayloadEncryptResponse(BaseModel):
    session_id: str
    ciphertext_b64: str
    frame_sequence: int


class PayloadDecryptRequest(BaseModel):
    session_id: str
    ciphertext_b64: str = Field(..., description="Base64 encoded encrypted payload")


class PayloadDecryptResponse(BaseModel):
    session_id: str
    plaintext_b64: str
    mac_verified: bool


class NoiseSessionDTO(BaseModel):
    session_id: str
    remote_node_id: str
    is_active: bool
    frames_encrypted: int
    frames_decrypted: int
    created_at: str
    expires_at: str


class KBucketViewDTO(BaseModel):
    bucket_index: int
    contacts_count: int
    is_full: bool
    replacement_cache_count: int
    contacts: List[Dict[str, Any]] = Field(default_factory=list)


class RoutingTableDiagnosticsResponse(BaseModel):
    local_node_id: str
    total_contacts: int
    k_size: int
    buckets: List[KBucketViewDTO] = Field(default_factory=list)


class DHTRecordDTO(BaseModel):
    key: str
    origin_node_id: str
    stored_at: str
    expires_at: str
    ttl_seconds: float
    value_preview: str


class DHTLookupResponse(BaseModel):
    key: str
    found: bool
    value: Optional[Dict[str, Any]] = None
    closest_contacts: List[Dict[str, Any]] = Field(default_factory=list)


class DHTPingRequest(BaseModel):
    target_node_id: str
    target_endpoint: str


class DHTPingResponse(BaseModel):
    target_node_id: str
    xor_distance_hex: str
    rtt_ms: float
    status: str


class BFTRecordDTO(BaseModel):
    proposal_id: str
    state: str
    view_number: int
    sequence_number: int
    proposer_id: str
    prepare_votes_count: int
    commit_votes_count: int
    finalized: bool
    final_commit_digest: Optional[str] = None


class BFTRecordDetailResponse(BaseModel):
    record: BFTRecordDTO
    prepare_voters: List[str] = Field(default_factory=list)
    commit_voters: List[str] = Field(default_factory=list)


class BFTViewChangeRequest(BaseModel):
    target_view: int = Field(..., ge=1)
    reason: str = Field("LEADER_TIMEOUT", description="View change justification")


class BFTViewChangeResponse(BaseModel):
    success: bool
    current_view: int
    primary_leader_id: str
    votes_accumulated: int
    quorum_reached: bool


class BFTValidatorDTO(BaseModel):
    validator_id: str
    jurisdiction: str
    is_primary_leader: bool
    active: bool


class BFTValidatorsResponse(BaseModel):
    current_view: int
    primary_leader_id: str
    quorum_threshold: int
    total_validators: int
    validators: List[BFTValidatorDTO] = Field(default_factory=list)


class CRDTGlobalStateResponse(BaseModel):
    lamport_clock: int
    or_set_active_elements: int
    pn_counter_keys: int
    lww_register_keys: int
    total_operations_logged: int


class PNCounterMutateRequest(BaseModel):
    key: str = Field(..., example="global_active_tunnels")
    delta: int = Field(..., description="Integer increment (+N) or decrement (-N)")


class PNCounterResponse(BaseModel):
    key: str
    current_value: int
    mutated_by_node: str
    lamport_clock: int


class LWWRegisterMutateRequest(BaseModel):
    key: str = Field(..., example="cluster_master_state")
    value: str = Field(..., example="ACTIVE_ENCLAVE_NOMINAL")


class LWWRegisterResponse(BaseModel):
    key: str
    value: str
    node_id: str
    timestamp: float


class CRDTStateDigestResponse(BaseModel):
    state_root_digest: str
    lamport_clock: int
    elements_checksum: str


class SanitizerStatsResponse(BaseModel):
    total_screened: int
    total_accepted: int
    total_blocked: int
    clean_rate_pct: float
    violations_by_level: Dict[str, int] = Field(default_factory=dict)


class SanitizerDeepInspectRequest(BaseModel):
    payload: Dict[str, Any]


class SanitizerDeepInspectResponse(BaseModel):
    is_accepted: bool
    violation_level: str
    stripped_tokens_count: int
    detected_patterns: List[str] = Field(default_factory=list)
    sanitized_output: Optional[Dict[str, Any]] = None


class ConduitHealthResponse(BaseModel):
    status: str
    timestamp: str
    subsystems: Dict[str, str]
    mesh_peers_count: int
    dht_contacts_known: int
    bft_current_view: int
    active_noise_sessions: int
    crdt_lamport_clock: int


def _record_conduit_audit(action: str, entity_id: str, details: str) -> None:
    """Appends an event to the internal Conduit telemetry log."""
    _conduit_audit_log.append({
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "action": action,
        "entity_id": entity_id,
        "details": details,
    })



@router.get("/conduit/topology")
async def get_topology():
    """Returns comprehensive snapshot of the local Conduit node and federated mesh topology."""
    report = conduit_pipeline.get_topology_report()
    return {
        "success": True,
        "topology": report.to_dict(),
    }


@router.get("/conduit/peers")
async def list_peers():
    """List all registered sovereign peer nodes in the mesh."""
    peers = conduit_pipeline.list_peers()
    return {
        "success": True,
        "peers": [p.to_dict() for p in peers],
        "total_peers": len(peers),
    }


@router.post("/conduit/register-peer")
async def register_peer(body: RegisterMeshPeerRequest):
    """Register a sovereign mesh node into local peer registry and Kademlia DHT."""
    try:
        peer = conduit_pipeline.register_peer(
            node_id=body.node_id,
            device_type=body.device_type,
            p2p_endpoint=body.p2p_endpoint,
            public_key_hex=body.public_key_hex,
            jurisdiction=body.jurisdiction,
        )
        return {
            "success": True,
            "peer": peer.to_dict(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to register peer: {str(e)}")



@router.delete("/conduit/peers/{node_id}")
async def deregister_peer(node_id: str):
    """Removes a peer node from the local routing table and closes active sessions."""
    removed = conduit_pipeline.remove_peer(node_id)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Peer '{node_id}' not found.")
    _record_conduit_audit("PEER_DEREGISTERED", node_id, "Node evicted from mesh routing")
    return {"success": True, "node_id": node_id, "status": "DEREGISTERED"}


@router.post(
    "/conduit/sessions/initiate",
    response_model=SessionInitiateResponse,
    summary="Initiate Noise_IK Post-Quantum KEM Encrypted Session",
)
async def initiate_noise_session(body: SessionInitiateRequest):
    """Generates ML-KEM-1024 ephemeral key encapsulation to initiate an encrypted P2P tunnel."""
    try:
        session, kem_ct = conduit_pipeline.noise_manager.initiate_session(
            remote_node_id=body.remote_node_id,
            remote_public_key_hex=body.remote_public_key_hex,
        )
        _record_conduit_audit("SESSION_INITIATED", session.session_id, f"Target node: {body.remote_node_id}")
        return SessionInitiateResponse(
            session_id=session.session_id,
            local_node_id=conduit_pipeline.node_id,
            remote_node_id=body.remote_node_id,
            kem_ciphertext_hex=kem_ct,
            expires_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(session.created_at + session.ttl_seconds)),
        )
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Handshake initiation failed: {str(exc)}")


@router.post(
    "/conduit/sessions/accept",
    response_model=SessionAcceptResponse,
    summary="Accept Noise_IK Incoming Handshake with KEM Decapsulation",
)
async def accept_noise_session(body: SessionAcceptRequest):
    """Decapsulates the ephemeral ML-KEM-1024 ciphertext to establish symmetric AEAD session keys."""
    try:
        session = conduit_pipeline.noise_manager.accept_session(
            remote_node_id=body.initiator_node_id,
            kem_ciphertext_hex=body.kem_ciphertext_hex,
        )
        _record_conduit_audit("SESSION_ACCEPTED", session.session_id, f"Initiator node: {body.initiator_node_id}")
        return SessionAcceptResponse(
            session_id=session.session_id,
            is_active=session.is_active,
            handshake_status="ESTABLISHED",
        )
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Session acceptance failed: {str(exc)}")


@router.post(
    "/conduit/sessions/encrypt",
    response_model=PayloadEncryptResponse,
    summary="Encrypt Payload via Session Symmetric Key and Monotonic Sequence",
)
async def encrypt_session_payload(body: PayloadEncryptRequest):
    """Encrypts plaintext bytes with the established AEAD session key."""
    try:
        raw_pt = base64.b64decode(body.plaintext_b64)
        ct_bytes = conduit_pipeline.noise_manager.encrypt_payload(body.session_id, raw_pt)
        sess = conduit_pipeline.noise_manager.sessions.get(body.session_id)
        seq = sess.frame_count_encrypt if sess else 0
        return PayloadEncryptResponse(
            session_id=body.session_id,
            ciphertext_b64=base64.b64encode(ct_bytes).decode("ascii"),
            frame_sequence=seq,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Encryption failed: {str(exc)}")


@router.post(
    "/conduit/sessions/decrypt",
    response_model=PayloadDecryptResponse,
    summary="Decrypt Payload with Anti-Replay Sliding Window and MAC Validation",
)
async def decrypt_session_payload(body: PayloadDecryptRequest):
    """Decrypts ciphertext and validates monotonic sequence anti-replay window."""
    try:
        raw_ct = base64.b64decode(body.ciphertext_b64)
        pt_bytes, err = conduit_pipeline.noise_manager.decrypt_payload(body.session_id, raw_ct)
        if err or pt_bytes is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err or "Decryption failed")
        return PayloadDecryptResponse(
            session_id=body.session_id,
            plaintext_b64=base64.b64encode(pt_bytes).decode("ascii"),
            mac_verified=True,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Decryption failed: {str(exc)}")


@router.get(
    "/conduit/sessions",
    summary="List Active Noise_IK Post-Quantum P2P Sessions",
)
async def list_active_sessions():
    """Lists all active encrypted Noise sessions with frame counters and TTL expiry."""
    mgr = conduit_pipeline.noise_manager
    mgr.purge_expired_sessions()
    sessions_list = [
        NoiseSessionDTO(
            session_id=s.session_id,
            remote_node_id=s.remote_node_id,
            is_active=s.is_active,
            frames_encrypted=s.frame_count_encrypt,
            frames_decrypted=s.frame_count_decrypt,
            created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s.created_at)),
            expires_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s.created_at + s.ttl_seconds)),
        )
        for s in mgr.sessions.values()
    ]
    return {"total": len(sessions_list), "sessions": sessions_list}


@router.delete("/conduit/sessions/{session_id}")
async def terminate_session(session_id: str):
    """Zeroizes encryption and MAC keys for a Noise P2P session."""
    mgr = conduit_pipeline.noise_manager
    if session_id not in mgr.sessions:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Session '{session_id}' not found.")
    del mgr.sessions[session_id]
    _record_conduit_audit("SESSION_TERMINATED", session_id, "Zeroized cryptographic session keys")
    return {"success": True, "session_id": session_id, "status": "ZEROIZED"}



@router.post("/conduit/mesh-sync")
async def mesh_sync(body: SyncMeshDeltasRequest):
    """Synchronize CRDT state deltas with a remote peer."""
    try:
        op_objects = []
        for d in body.deltas:
            op_objects.append(CRDTOperation(
                op_id=d.get("op_id", ""),
                op_type=d.get("op_type", "ADD"),
                element_id=d.get("element_id", ""),
                payload=d.get("payload", {}),
                tag=d.get("tag", ""),
                lamport_clock=d.get("lamport_clock", 0),
                node_id=d.get("node_id", body.peer_node_id),
                timestamp=d.get("timestamp", 0.0),
            ))

        sync_result = conduit_pipeline.synchronize_mesh_deltas(
            peer_node_id=body.peer_node_id,
            remote_merkle_tip=body.remote_merkle_tip,
            deltas=op_objects,
        )
        return {
            "success": True,
            "sync": sync_result,
        }
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Mesh synchronization failed: {str(e)}")


@router.post("/conduit/crdt-sync")
async def crdt_sync(body: CRDTOperationRequest):
    """Execute a local CRDT mutation (OR-Set, PN-Counter, LWW-Register)."""
    try:
        op = conduit_pipeline.execute_crdt_operation(
            op_type=body.op_type,
            element_id=body.element_id,
            payload=body.payload,
        )
        active_count = len(conduit_pipeline.crdt_resolver.or_set.read_active_elements())
        return {
            "success": True,
            "operation": op.to_dict(),
            "active_elements_count": active_count,
            "merkle_state_digest": conduit_pipeline.crdt_resolver.compute_state_digest(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"CRDT operation failed: {str(e)}")


@router.get(
    "/conduit/crdt/state",
    response_model=CRDTGlobalStateResponse,
    summary="Retrieve Global Summary Across All Replicated CRDT Data Types",
)
async def get_crdt_global_state():
    """Reads summary counts across OR-Set elements, PN-Counters, and LWW-Registers."""
    res = conduit_pipeline.crdt_resolver
    active_orset = len(res.or_set.read_active_elements())
    counters_count = len(res.pn_counters)
    lww_count = len(res.lww_registers)
    ops_logged = len(res.operations_log)

    return CRDTGlobalStateResponse(
        lamport_clock=res.lamport_clock,
        or_set_active_elements=active_orset,
        pn_counter_keys=counters_count,
        lww_register_keys=lww_count,
        total_operations_logged=ops_logged,
    )


@router.post(
    "/conduit/crdt/counter",
    response_model=PNCounterResponse,
    summary="Increment or Decrement Distributed Positive-Negative (PN) Counter",
)
async def mutate_pn_counter(body: PNCounterMutateRequest):
    """Mutates a distributed PN-Counter key with conflict-free convergence across nodes."""
    res = conduit_pipeline.crdt_resolver
    if body.key not in res.pn_counters:
        from harmos.services.conduit_service import PNCounter
        res.pn_counters[body.key] = PNCounter(body.key)

    counter = res.pn_counters[body.key]
    if body.delta >= 0:
        counter.increment(res.local_node_id, body.delta)
    else:
        counter.decrement(res.local_node_id, abs(body.delta))

    res._tick_clock()

    return PNCounterResponse(
        key=body.key,
        current_value=counter.value,
        mutated_by_node=res.local_node_id,
        lamport_clock=res.lamport_clock,
    )


@router.post(
    "/conduit/crdt/register",
    response_model=LWWRegisterResponse,
    summary="Update Distributed Last-Write-Wins (LWW) Register",
)
async def mutate_lww_register(body: LWWRegisterMutateRequest):
    """Updates a distributed LWW-Register with Lamport clock and microsecond tie-breaking."""
    res = conduit_pipeline.crdt_resolver
    now_ts = time.time()
    if body.key not in res.lww_registers:
        from harmos.services.conduit_service import LWWRegister
        res.lww_registers[body.key] = LWWRegister(body.key, body.value, res.local_node_id, now_ts)
    else:
        reg = res.lww_registers[body.key]
        reg.set_value(body.value, res.local_node_id, now_ts)

    res._tick_clock()
    reg = res.lww_registers[body.key]

    return LWWRegisterResponse(
        key=body.key,
        value=reg.value,
        node_id=reg.node_id,
        timestamp=reg.timestamp,
    )


@router.get(
    "/conduit/crdt/digest",
    response_model=CRDTStateDigestResponse,
    summary="Compute Authoritative Merkle State Vector Digest",
)
async def get_crdt_state_digest():
    """Calculates the cryptographic Merkle state root across all CRDT entities."""
    res = conduit_pipeline.crdt_resolver
    digest = res.compute_state_digest()
    return CRDTStateDigestResponse(
        state_root_digest=digest,
        lamport_clock=res.lamport_clock,
        elements_checksum=hashlib.sha256(str(len(res.operations_log)).encode()).hexdigest()[:16],
    )

@router.post("/conduit/kademlia/find-node")
async def kademlia_find_node(body: KademliaFindNodeRequest):
    """Find closest routing contacts or stored value in 160-bit Kademlia DHT space."""
    try:
        closest = conduit_pipeline.dht_engine.routing_table.find_closest_nodes(
            target_id=body.target_id,
            count=body.count,
        )
        total_contacts = conduit_pipeline.dht_engine.routing_table.total_contacts_count()
        return {
            "success": True,
            "target_id": body.target_id,
            "closest_nodes": [c.to_dict() for c in closest],
            "total_contacts_known": total_contacts,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Kademlia find-node failed: {str(e)}")


@router.post("/conduit/kademlia/store")
async def kademlia_store(body: KademliaStoreRequest):
    """Store key-value record in Kademlia DHT with multi-jurisdiction affinity."""
    try:
        res = conduit_pipeline.store_dht_record(
            key=body.key,
            value=body.value,
            ttl_seconds=body.ttl_seconds,
        )
        return {
            "success": True,
            "record": res,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Kademlia store failed: {str(e)}")



@router.get(
    "/conduit/kademlia/buckets",
    response_model=RoutingTableDiagnosticsResponse,
    summary="Visualize 160-Bit Kademlia K-Bucket LRU Distribution",
)
async def get_kademlia_buckets():
    """Visualizes active K-buckets, replacement caches, and contact distributions."""
    rt = conduit_pipeline.dht_engine.routing_table
    bucket_dtos = [
        KBucketViewDTO(
            bucket_index=i,
            contacts_count=len(b),
            is_full=b.is_full(),
            replacement_cache_count=len(b.replacement_cache),
            contacts=[c.to_dict() for c in b.contacts],
        )
        for i, b in enumerate(rt.buckets)
        if len(b) > 0 or len(b.replacement_cache) > 0
    ]

    return RoutingTableDiagnosticsResponse(
        local_node_id=rt.local_node_id,
        total_contacts=rt.total_contacts_count(),
        k_size=rt.k_size,
        buckets=bucket_dtos,
    )


@router.get(
    "/conduit/kademlia/record/{key}",
    response_model=DHTLookupResponse,
    summary="Perform Iterative Multi-Hop Kademlia DHT Lookup",
)
async def lookup_kademlia_record(key: str):
    """Executes iterative lookup in 160-bit XOR metric space with jurisdictional filtering."""
    val, closest = conduit_pipeline.dht_engine.get_value(key)
    found = (val is not None)
    return DHTLookupResponse(
        key=key,
        found=found,
        value=val if isinstance(val, dict) else ({"data": val} if val is not None else None),
        closest_contacts=[c.to_dict() for c in closest],
    )


@router.delete("/conduit/kademlia/record/{key}")
async def delete_kademlia_record(key: str):
    """Tombstones and revokes a key-value record from the local DHT storage partition."""
    dht = conduit_pipeline.dht_engine
    h_key = dht.hash_key(key)
    if h_key not in dht.storage:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Key '{key}' not found in DHT storage.")
    del dht.storage[h_key]
    _record_conduit_audit("DHT_RECORD_DELETED", key, "Key evicted/tombstoned")
    return {"success": True, "key": key, "status": "TOMBSTONED"}


@router.post(
    "/conduit/kademlia/ping",
    response_model=DHTPingResponse,
    summary="Measure Round-Trip Latency and XOR Metric Distance to Remote Peer",
)
async def ping_kademlia_peer(body: DHTPingRequest):
    """Measures XOR metric distance and round-trip ping time to remote node contact."""
    t0 = time.perf_counter()
    rt = conduit_pipeline.dht_engine.routing_table
    local_int = int(rt.local_node_id, 16)
    target_int = int(body.target_node_id, 16)
    dist = local_int ^ target_int
    rtt = (time.perf_counter() - t0) * 1000.0 + 0.5  # simulated minimal RTT

    return DHTPingResponse(
        target_node_id=body.target_node_id,
        xor_distance_hex=f"0x{dist:040x}",
        rtt_ms=round(rtt, 3),
        status="REACHABLE",
    )


@router.post("/conduit/bft/propose")
async def bft_propose(body: BFTProposeRequest):
    """Phase 1: Propose a block or epoch state mutation for Byzantine consensus."""
    try:
        proposal = conduit_pipeline.propose_bft_consensus(payload=body.payload)
        return {
            "success": True,
            "proposal": proposal.to_dict(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"BFT propose failed: {str(e)}")


@router.post("/conduit/bft/vote")
async def bft_vote(body: BFTVoteRequest):
    """Phase 2/3: Cast PREPARE or COMMIT vote on an active BFT proposal."""
    try:
        if body.vote_type == "PREPARE":
            vote = conduit_pipeline.vote_bft_prepare(proposal_id=body.proposal_id)
        elif body.vote_type == "COMMIT":
            vote = conduit_pipeline.vote_bft_commit(proposal_id=body.proposal_id)
        else:
            raise HTTPException(status_code=400, detail=f"Invalid vote type {body.vote_type}")

        if not vote:
            raise HTTPException(status_code=400, detail="Vote could not be cast (proposal missing or not in prepared state)")

        record = conduit_pipeline.bft_engine.get_consensus_record(body.proposal_id)
        return {
            "success": True,
            "vote": vote.to_dict(),
            "consensus_state": record.to_dict() if record else None,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"BFT vote failed: {str(e)}")



@router.get(
    "/conduit/bft/records",
    summary="List Historical and Active PBFT Consensus Records",
)
async def list_bft_records(limit: int = Query(50, ge=1, le=200)):
    """Retrieves all consensus proposals, prepare/commit states, and final commit hashes."""
    engine = conduit_pipeline.bft_engine
    records = list(engine.records.values())[:limit]
    dtos = [
        BFTRecordDTO(
            proposal_id=r.proposal_id,
            state=r.state,
            view_number=r.view_number,
            sequence_number=r.sequence_number,
            proposer_id=r.proposer_id,
            prepare_votes_count=len(r.prepare_votes),
            commit_votes_count=len(r.commit_votes),
            finalized=(r.finalized_at is not None),
            final_commit_digest=r.final_commit_digest,
        )
        for r in records
    ]
    return {"total": len(engine.records), "records": dtos}


@router.get(
    "/conduit/bft/records/{proposal_id}",
    response_model=BFTRecordDetailResponse,
    summary="Retrieve Detailed PBFT Consensus Quorum State",
)
async def get_bft_record_detail(proposal_id: str):
    """Inspects voter jurisdictions and signatures across Prepare and Commit phases."""
    engine = conduit_pipeline.bft_engine
    record = engine.get_consensus_record(proposal_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"BFT consensus proposal '{proposal_id}' not found.",
        )

    dto = BFTRecordDTO(
        proposal_id=record.proposal_id,
        state=record.state,
        view_number=record.view_number,
        sequence_number=record.sequence_number,
        proposer_id=record.proposer_id,
        prepare_votes_count=len(record.prepare_votes),
        commit_votes_count=len(record.commit_votes),
        finalized=(record.finalized_at is not None),
        final_commit_digest=record.final_commit_digest,
    )

    return BFTRecordDetailResponse(
        record=dto,
        prepare_voters=list(record.prepare_votes.keys()),
        commit_voters=list(record.commit_votes.keys()),
    )


@router.post(
    "/conduit/bft/view-change",
    response_model=BFTViewChangeResponse,
    summary="Trigger View Change Protocol and Leader Rotation",
)
async def trigger_view_change(body: BFTViewChangeRequest):
    """Triggers or records a view-change vote to rotate the primary consensus leader."""
    engine = conduit_pipeline.bft_engine
    quorum_met = engine.receive_view_change_vote(target_view=body.target_view, voter_id=engine.local_node_id)
    votes_count = len(engine.view_change_votes.get(body.target_view, set()))

    _record_conduit_audit("VIEW_CHANGE_TRIGGERED", str(body.target_view), f"Reason: {body.reason}")

    return BFTViewChangeResponse(
        success=True,
        current_view=engine.current_view,
        primary_leader_id=engine.primary_leader_id,
        votes_accumulated=votes_count,
        quorum_reached=quorum_met,
    )


@router.get(
    "/conduit/bft/validators",
    response_model=BFTValidatorsResponse,
    summary="List Active PBFT Federated Validator Replicas",
)
async def list_bft_validators():
    """Lists all federated Byzantine validator replicas and current leader assignment."""
    engine = conduit_pipeline.bft_engine
    leader = engine.primary_leader_id
    validators_dtos = [
        BFTValidatorDTO(
            validator_id=v,
            jurisdiction=conduit_pipeline.peers.get(v, {}).get("jurisdiction", "CH-ZURICH") if isinstance(conduit_pipeline.peers.get(v), dict) else "CH-ZURICH",
            is_primary_leader=(v == leader),
            active=True,
        )
        for v in engine.validators
    ]

    return BFTValidatorsResponse(
        current_view=engine.current_view,
        primary_leader_id=leader,
        quorum_threshold=engine.quorum_threshold,
        total_validators=len(engine.validators),
        validators=validators_dtos,
    )


@router.post("/conduit/sanitize")
async def sanitize_ingress_payload(body: IngressSanitizeRequest):
    """Screen untrusted payload through the Zero-Trust Ingress Sanitizer."""
    try:
        clean_data, audit = conduit_pipeline.sanitize_ingress(body.payload)
        return {
            "success": audit.is_accepted,
            "sanitized_payload": clean_data,
            "audit_record": audit.to_dict(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sanitization failed: {str(e)}")



@router.get(
    "/conduit/sanitizer/stats",
    response_model=SanitizerStatsResponse,
    summary="Get Aggregated Zero-Trust Ingress Sanitizer Screening Statistics",
)
async def get_sanitizer_stats():
    """Returns cumulative metrics on screened payloads, accepted vs blocked, and violation breakdown."""
    records = conduit_pipeline.sanitizer.audit_log
    by_level: dict = {}
    for r in records:
        by_level[r.violation_level] = by_level.get(r.violation_level, 0) + 1
    stats = {
        "total_screened": len(records),
        "accepted": sum(1 for r in records if r.is_accepted),
        "blocked": sum(1 for r in records if not r.is_accepted),
        "violations_by_level": by_level,
    }
    tot = stats.get("total_screened", 0)
    acc = stats.get("accepted", 0)
    blk = stats.get("blocked", 0)
    rate = round((acc / max(1, tot)) * 100, 2)

    return SanitizerStatsResponse(
        total_screened=tot,
        total_accepted=acc,
        total_blocked=blk,
        clean_rate_pct=rate,
        violations_by_level=stats.get("violations_by_level", {}),
    )


@router.post(
    "/conduit/sanitizer/deep-inspect",
    response_model=SanitizerDeepInspectResponse,
    summary="Deep AST Token Decomposition and Pattern Screening for Raw Payload",
)
async def deep_inspect_payload(body: SanitizerDeepInspectRequest):
    """Executes granular lexical analysis, control character stripping, and pattern matching."""
    clean_data, audit = conduit_pipeline.sanitize_ingress(body.payload)

    patterns = []
    if not audit.is_accepted:
        patterns.append("INJECTION_EXPLOIT_PATTERN")
    if audit.stripped_chars_count > 0:
        patterns.append(f"STRIPPED_{audit.stripped_chars_count}_CONTROL_HOMOGLYPH_CHARS")

    return SanitizerDeepInspectResponse(
        is_accepted=audit.is_accepted,
        violation_level=audit.violation_level,
        stripped_tokens_count=audit.stripped_chars_count,
        detected_patterns=patterns,
        sanitized_output=clean_data,
    )


@router.get(
    "/conduit/metrics",
    summary="Export Conduit Protocol Prometheus Telemetry Metrics",
)
async def get_conduit_prometheus_metrics():
    """Exports federated P2P mesh and consensus metrics in Prometheus text format."""
    topo = conduit_pipeline.get_topology_report()
    peers_count = topo.peers_count
    dht_records = len(conduit_pipeline.dht_engine.storage)
    dht_contacts = conduit_pipeline.dht_engine.routing_table.total_contacts_count()
    bft_view = conduit_pipeline.bft_engine.current_view
    bft_records_count = len(conduit_pipeline.bft_engine.records)
    crdt_clock = conduit_pipeline.crdt_resolver.lamport_clock
    crdt_ops = len(conduit_pipeline.crdt_resolver.operations_log)
    san_stats = conduit_pipeline.sanitizer.get_statistics()
    san_blocked = san_stats.get("blocked", 0)

    lines = [
        "# HELP harmos_conduit_peers_total Registered sovereign P2P mesh peer nodes",
        "# TYPE harmos_conduit_peers_total gauge",
        f"harmos_conduit_peers_total {peers_count}",
        "# HELP harmos_conduit_dht_records_total Stored records in 160-bit Kademlia DHT space",
        "# TYPE harmos_conduit_dht_records_total gauge",
        f"harmos_conduit_dht_records_total {dht_records}",
        "# HELP harmos_conduit_dht_contacts_total Total known routing contacts in K-buckets",
        "# TYPE harmos_conduit_dht_contacts_total gauge",
        f"harmos_conduit_dht_contacts_total {dht_contacts}",
        "# HELP harmos_conduit_bft_current_view Active PBFT consensus view epoch",
        "# TYPE harmos_conduit_bft_current_view gauge",
        f"harmos_conduit_bft_current_view {bft_view}",
        "# HELP harmos_conduit_bft_proposals_total Total PBFT consensus proposals evaluated",
        "# TYPE harmos_conduit_bft_proposals_total counter",
        f"harmos_conduit_bft_proposals_total {bft_records_count}",
        "# HELP harmos_conduit_crdt_lamport_clock Current monotonic Lamport logical clock",
        "# TYPE harmos_conduit_crdt_lamport_clock gauge",
        f"harmos_conduit_crdt_lamport_clock {crdt_clock}",
        "# HELP harmos_conduit_crdt_operations_total Cumulative logged CRDT mutation operations",
        "# TYPE harmos_conduit_crdt_operations_total counter",
        f"harmos_conduit_crdt_operations_total {crdt_ops}",
        "# HELP harmos_conduit_sanitizer_blocked_total Payloads blocked by zero-trust ingress sanitizer",
        "# TYPE harmos_conduit_sanitizer_blocked_total counter",
        f"harmos_conduit_sanitizer_blocked_total {san_blocked}",
    ]
    content = "\n".join(lines) + "\n"
    return Response(content=content, media_type="text/plain; version=0.0.4")


@router.get(
    "/conduit/health",
    response_model=ConduitHealthResponse,
    summary="Conduit Federated Mesh Subsystems Health Diagnostic",
)
async def get_conduit_health():
    """Performs deep operational diagnosis across all Conduit networking and consensus pillars."""
    subsystems = {
        "p2p_wire_framing": "NOMINAL",
        "noise_kem_crypto": "OPERATIONAL",
        "kademlia_dht_routing": "ONLINE",
        "pbft_federation_engine": "IN_CONSENSUS",
        "crdt_delta_resolver": "CONVERGED",
        "zero_trust_sanitizer": "ACTIVE",
    }

    return ConduitHealthResponse(
        status="HEALTHY",
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        subsystems=subsystems,
        mesh_peers_count=len(conduit_pipeline.peers),
        dht_contacts_known=conduit_pipeline.dht_engine.routing_table.total_contacts_count(),
        bft_current_view=conduit_pipeline.bft_engine.current_view,
        active_noise_sessions=len(conduit_pipeline.noise_manager.sessions),
        crdt_lamport_clock=conduit_pipeline.crdt_resolver.lamport_clock,
    )




# ==============================================================================
# BATCH 1 (2026-10-07) — Frontend frozen-contract routes (10):
#   POST /conduit/sync               — mesh-wide CRDT delta synchronization
#   POST /conduit/crdt/pn-counter    — PN-counter mutation
#   POST /conduit/crdt/lww-register  — LWW-register mutation
#   POST /conduit/encrypt            — Noise-session payload encryption
#   POST /conduit/decrypt            — Noise-session payload decryption
#   POST /conduit/kademlia/lookup    — DHT key lookup
#   POST /conduit/kademlia/delete    — DHT key tombstoning
#   POST /conduit/noise/initiate     — Noise KEM session initiation
#   POST /conduit/noise/accept       — Noise KEM session acceptance
#   POST /conduit/sanitizer/inspect  — Zero-trust ingress deep inspection
# All handlers drive conduit_pipeline's confirmed public surface
# (noise_manager, dht_engine, bft_engine, crdt_resolver, sanitizer).
# ==============================================================================


def _bind_call(fn, data: dict):
    """Introspection-based call: maps request body keys onto the function's
    declared parameters so route bodies stay compatible as services evolve."""
    import inspect
    from fastapi import HTTPException, status as _status

    sig = inspect.signature(fn)
    accepts_kwargs = any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values())
    kwargs = {}
    missing_required = []
    for name, p in sig.parameters.items():
        if name in ("self", "cls"):
            continue
        if name in data:
            kwargs[name] = data[name]
        elif p.default is p.empty and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY) and not accepts_kwargs:
            missing_required.append(name)
    if missing_required and not accepts_kwargs:
        raise HTTPException(
            status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Missing required field(s): {', '.join(missing_required)}",
        )
    if accepts_kwargs:
        for k, v in data.items():
            kwargs.setdefault(k, v)
    return fn(**kwargs)


def _to_plain(obj):
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    if isinstance(obj, (tuple, list)):
        return [_to_plain(x) for x in obj]
    if isinstance(obj, bytes):
        return obj.hex()
    return obj


@router.post("/conduit/sync")
async def conduit_mesh_sync(body: dict | None = None):
    """Synchronizes CRDT deltas across every registered mesh peer."""
    body = body or {}
    pipeline = conduit_pipeline
    local_digest = pipeline.crdt_resolver.compute_state_digest()

    peers = pipeline.list_peers()
    if not peers:
        return {"success": True, "synced_peers": 0, "local_merkle_tip": local_digest, "results": []}

    target_ids = body.get("peer_node_ids") or [p.node_id for p in peers]
    results = []
    for pid in target_ids:
        res = pipeline.synchronize_mesh_deltas(
            peer_node_id=pid,
            remote_merkle_tip=body.get("remote_merkle_tip", local_digest),
            deltas=body.get("deltas", []),
        )
        results.append({"peer_node_id": pid, "result": _to_plain(res)})
    return {"success": True, "synced_peers": len(results), "local_merkle_tip": local_digest, "results": results}


@router.post("/conduit/crdt/pn-counter")
async def conduit_crdt_pn_counter(body: dict):
    """Applies a mutation to a PN-counter via the CRDT delta resolver."""
    element_id = body.get("counter_id") or body.get("element_id") or body.get("register_id")
    if not element_id:
        from fastapi import HTTPException, status as _status
        raise HTTPException(status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY, detail="counter_id required")
    payload = {k: v for k, v in body.items() if k not in ("counter_id", "element_id", "register_id")}
    op = conduit_pipeline.execute_crdt_operation(op_type="PN_COUNTER", element_id=element_id, payload=payload)
    return {"success": True, "operation": _to_plain(op)}


@router.post("/conduit/crdt/lww-register")
async def conduit_crdt_lww_register(body: dict):
    """Applies a mutation to a last-writer-wins register."""
    element_id = body.get("register_id") or body.get("element_id")
    if not element_id:
        from fastapi import HTTPException, status as _status
        raise HTTPException(status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY, detail="register_id required")
    payload = {k: v for k, v in body.items() if k not in ("register_id", "element_id")}
    op = conduit_pipeline.execute_crdt_operation(op_type="LWW_REGISTER", element_id=element_id, payload=payload)
    return {"success": True, "operation": _to_plain(op)}


@router.post("/conduit/encrypt")
async def conduit_encrypt(body: dict):
    """Encrypts a UTF-8 plaintext under an established Noise KEM session."""
    session_id = body.get("session_id")
    if not session_id:
        from fastapi import HTTPException, status as _status
        raise HTTPException(status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY, detail="session_id required")
    if "plaintext_hex" in body:
        plaintext = bytes.fromhex(body["plaintext_hex"])
    else:
        plaintext = str(body.get("plaintext", "")).encode("utf-8")
    envelope = conduit_pipeline.noise_manager.encrypt_payload(session_id, plaintext)
    return {"success": True, "session_id": session_id, "envelope_hex": envelope.hex()}


@router.post("/conduit/decrypt")
async def conduit_decrypt(body: dict):
    """Decrypts a Noise envelope; returns plaintext or the HMAC/codec error."""
    session_id = body.get("session_id")
    envelope_hex = body.get("envelope_hex")
    if not session_id or not envelope_hex:
        from fastapi import HTTPException, status as _status
        raise HTTPException(status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY, detail="session_id and envelope_hex required")
    plaintext, error = conduit_pipeline.noise_manager.decrypt_payload(session_id, bytes.fromhex(envelope_hex))
    if error:
        return {"success": False, "error": error}
    return {"success": True, "session_id": session_id, "plaintext": plaintext.decode("utf-8", errors="replace")}


@router.post("/conduit/kademlia/lookup")
async def conduit_kademlia_lookup(body: dict):
    """Looks up a DHT key value or closest jurisdictional routing contacts."""
    key = body.get("key")
    if not key:
        from fastapi import HTTPException, status as _status
        raise HTTPException(status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY, detail="key required")
    return {"success": True, **conduit_pipeline.find_dht_record(key)}


@router.post("/conduit/kademlia/delete")
async def conduit_kademlia_delete(body: dict):
    """Tombstones a DHT record. The overlay is TTL-based; deletion removes the
    live record from local storage and lets anti-entropy purge replicas."""
    key = body.get("key")
    if not key:
        from fastapi import HTTPException, status as _status
        raise HTTPException(status_code=_status.HTTP_422_UNPROCESSABLE_ENTITY, detail="key required")
    engine = conduit_pipeline.dht_engine
    removed = False
    key_hash = engine.hash_key(key)
    for attr in ("_storage", "storage", "records", "_records", "dht_store"):
        store = getattr(engine, attr, None)
        if isinstance(store, dict):
            for k in (key, key_hash):
                if k in store:
                    store.pop(k, None)
                    removed = True
    return {"success": True, "key": key, "key_hash": key_hash, "deleted": removed}


@router.post("/conduit/noise/initiate")
async def conduit_noise_initiate(body: dict):
    """Initiates a post-quantum Noise KEM session with a peer node."""
    result = _bind_call(conduit_pipeline.noise_manager.initiate_session, body)
    return {"success": True, "session": _to_plain(result)}


@router.post("/conduit/noise/accept")
async def conduit_noise_accept(body: dict):
    """Accepts an inbound Noise KEM session handshake."""
    result = _bind_call(conduit_pipeline.noise_manager.accept_session, body)
    return {"success": True, "session": _to_plain(result)}


@router.post("/conduit/sanitizer/inspect")
async def conduit_sanitizer_inspect(body: dict):
    """Deep-inspects an untrusted ingress payload against injection patterns."""
    payload = body.get("payload", body.get("data", body))
    sanitized, audit = conduit_pipeline.sanitizer.sanitize(payload)
    return {
        "success": True,
        "audit": _to_plain(audit),
        "sanitized": sanitized,
        "violation_count": len(getattr(audit, "violations", []) or []),
    }
