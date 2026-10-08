# -*- coding: utf-8 -*-
"""Pydantic Schemas — Genesis"""
from pydantic import BaseModel, Field


class ValidateWASMSandboxRequest(BaseModel):
    agent_id: str
    requested_memory_mb: float = 16.0
    requested_syscalls: list[str] = Field(default_factory=lambda: ["clock_time_get", "random_get"])
    declared_tier: str = "MLTA_L3_FULL_SYNOD"