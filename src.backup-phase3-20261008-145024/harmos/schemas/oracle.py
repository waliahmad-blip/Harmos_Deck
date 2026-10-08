# -*- coding: utf-8 -*-
"""
Pydantic Schemas — Harmos Oracle (Dynamic Risk Router & Epistemic Calibration)
USPTO Patent Application #63/915,788
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class OracleRiskRouteRequest(BaseModel):
    tool_name: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    adversarial_score: int = Field(default=0, ge=0, le=100)
    amount: float = Field(default=0.0, ge=0.0)
    prompt_context: Optional[str] = None


class OracleEpistemicRequest(BaseModel):
    query: str
    ground_truth_context: Dict[str, Any] = Field(default_factory=dict)
    hypotheses: List[str] = Field(default_factory=list)


class OracleDeepReasoningRequest(BaseModel):
    query: str
    ground_truth_context: Optional[Dict[str, Any]] = None
    max_hops: int = Field(default=3, ge=1, le=8)


class OracleDriftScanRequest(BaseModel):
    prompt: str


class OracleKnowledgeSearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=20)
