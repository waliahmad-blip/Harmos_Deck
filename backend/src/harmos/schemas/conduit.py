# -*- coding: utf-8 -*-
"""
Pydantic Schemas — Conduit Service
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits
"""
from typing import Any, List, Optional, Dict
from pydantic import BaseModel, Field


class RegisterMeshPeerRequest(BaseModel):
    node_id: str
    device_type: str = "CONFIDENTIAL_TEE_NODE"
    p2p_endpoint: str
    public_key_hex: str
    jurisdiction: str = "GLOBAL"


class SyncMeshDeltasRequest(BaseModel):
    peer_node_id: str
    remote_merkle_tip: str
    deltas: List[Dict[str, Any]] = Field(default_factory=list)


class CRDTOperationRequest(BaseModel):
    op_type: str = "ADD"
    element_id: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class KademliaFindNodeRequest(BaseModel):
    target_id: str
    count: int = 20


class KademliaStoreRequest(BaseModel):
    key: str
    value: Dict[str, Any]
    ttl_seconds: float = 86400.0


class BFTProposeRequest(BaseModel):
    payload: Dict[str, Any]


class BFTVoteRequest(BaseModel):
    proposal_id: str
    vote_type: str = "PREPARE"
    voter_id: Optional[str] = None
    voter_jurisdiction: Optional[str] = None


class IngressSanitizeRequest(BaseModel):
    payload: Any
