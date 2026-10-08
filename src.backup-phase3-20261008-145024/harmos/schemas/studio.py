# -*- coding: utf-8 -*-
"""Pydantic Schemas — Studio"""
from typing import Any, Optional
from pydantic import BaseModel, Field


class CreateStudioAgentRequest(BaseModel):
    name: str
    callsign: str
    archetype: str = "custom"
    tier: str = "TIER_I_COMMS"
    mesh_type: str = "icosahedron"
    description: str = ""
    system_prompt: str = ""
    model_provider: str = "anthropic/claude-3-5-sonnet"
    temperature: float = 0.2
    status: str = "ARMED"
    tools: list[dict[str, Any]] = Field(default_factory=list)
    guardrails: dict[str, Any] = Field(default_factory=dict)

class UpdateStudioAgentRequest(BaseModel):
    name: Optional[str] = None
    callsign: Optional[str] = None
    tier: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    model_provider: Optional[str] = None
    temperature: Optional[float] = None
    status: Optional[str] = None
    tools: Optional[list[dict[str, Any]]] = None
    guardrails: Optional[dict[str, Any]] = None

class ExecuteStudioAgentRequest(BaseModel):
    prompt: str = ""
    tool_name: Optional[str] = None
    parameters: Optional[dict[str, Any]] = None
    scenario: str = "NORMAL"