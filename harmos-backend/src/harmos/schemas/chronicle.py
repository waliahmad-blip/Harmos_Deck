# -*- coding: utf-8 -*-
"""Pydantic Schemas — Chronicle"""
from typing import Any, Optional
from pydantic import BaseModel, Field


class ChronicleRecordEventRequest(BaseModel):
    channel: str
    event_type: str
    actor: str
    payload: dict[str, Any] = Field(default_factory=dict)


class DAGInclusionProofRequest(BaseModel):
    target_node_id: str

class CrossChainAnchorRequest(BaseModel):
    epoch_index: int
    state_root_hash: str
    target_chain: str = "ETHEREUM_EVM"
    attestor_quorum_root: Optional[str] = None
    jurisdiction_mask: int = 3
