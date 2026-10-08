# -*- coding: utf-8 -*-
"""Pydantic Schemas — Chronicle & ZKML"""
from typing import Any, Optional
from pydantic import BaseModel, Field


class ChronicleRecordEventRequest(BaseModel):
    channel: str
    event_type: str
    actor: str
    payload: dict[str, Any] = Field(default_factory=dict)

class VerifyZKMLRequest(BaseModel):
    proof: dict[str, Any]

class DAGInclusionProofRequest(BaseModel):
    target_node_id: str

class CrossChainAnchorRequest(BaseModel):
    epoch_index: int
    state_root_hash: str
    target_chain: str = "ETHEREUM_EVM"
    attestor_quorum_root: Optional[str] = None
    jurisdiction_mask: int = 3

class AcceleratedZKProofRequest(BaseModel):
    input_digest: str
    output_digest: str
    risk_score: int
    max_risk_allowed: int = 50
    hardware_profile: str = "CPU_SIMD_AVX"