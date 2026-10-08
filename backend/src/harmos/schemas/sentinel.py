# -*- coding: utf-8 -*-
"""Pydantic Schemas — Harmos Sentinel Service
USPTO Patent Application #63/915,788 | MLTA Layer 2
Chapter 8: Enclave Memory Watchdog, Autonomous DEFCON Breaker & Slashing Engine
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field


class CircuitBreakerTripRequest(BaseModel):
    reason: str = Field("Manual operator DEFCON 1 trigger", description="Reason for triggering DEFCON 1 emergency containment")
    authorized_by: str = Field("Security Officer", description="Identity or role of authorized operator")


class CircuitBreakerResetRequest(BaseModel):
    authorized_by: str = Field("Security Officer", description="Identity of operator resetting circuit breaker")
    role: str = Field("SECURITY_OFFICER", description="Cryptographic RBAC role (e.g. SECURITY_OFFICER, CONCLAVE_MASTER)")


class WatchdogScanRequest(BaseModel):
    tamper_simulation: bool = Field(False, description="Flag to inject synthetic memory corruption for audit drills")


class HeartbeatPulseRequest(BaseModel):
    custom_pcr_measurement: Optional[str] = Field(None, description="Optional TPM PCR measurement to extend register")


class PulseVerificationRequest(BaseModel):
    pulse: Dict[str, Any] = Field(..., description="HeartbeatPulseDTO payload to cryptographically verify")


class RecordViolationRequest(BaseModel):
    reason: str = Field(..., description="Detailed description of detected security or protocol violation")
    category: str = Field("BUFFER_OVERRUN", description="AnomalyCategory enum value")
    severity: str = Field("HIGH", description="AnomalySeverity enum value")
    entity_id: str = Field("node_system_local", description="ID of offending node or agent")
    entity_type: str = Field("NODE", description="Entity type: NODE, AGENT, ENCLAVE, or HOST")


class AgentQuarantineRequest(BaseModel):
    agent_id: str = Field(..., description="Unique identifier of agent to isolate")
    reason: str = Field(..., description="Justification for quarantining agent")
    severity: str = Field("CRITICAL", description="Infraction severity")


class AgentChallengeIssueRequest(BaseModel):
    agent_id: str = Field(..., description="Unique identifier of quarantined agent requesting challenge")


class AgentRehabilitateRequest(BaseModel):
    agent_id: str = Field(..., description="Unique identifier of agent attempting rehabilitation")
    challenge_response: str = Field(..., description="Proof or solved challenge response")
    authorized_by: str = Field("Synod Deliberation Council", description="Authorizing authority")


class SlashingExecutionRequest(BaseModel):
    violator_id: str = Field(..., description="Identifier of offending node or agent")
    cause_event_id: str = Field(..., description="Violation or circuit breaker event ID justifying slash")
    tier: str = Field("MODERATE_BYZANTINE_25_PCT", description="Slashing tier percentage")
    violator_type: str = Field("AGENT", description="Entity type (AGENT or NODE)")


class SlashingAppealRequest(BaseModel):
    certificate_id: str = Field(..., description="Slashing certificate ID being appealed")
    justification: str = Field(..., description="Counter-evidence or justification for appeal")
    appellant_id: str = Field(..., description="Identity of entity filing the appeal")


class SlashingArbitrateRequest(BaseModel):
    appeal_id: str = Field(..., description="Unique appeal identifier")
    uphold: bool = Field(..., description="True to uphold slash and forfeit stake, False to overturn and refund")
    arbitrated_by: str = Field("Synod Sovereign Court", description="Name of arbitrating body")


class EmergencyContainmentRequest(BaseModel):
    reason: str = Field(..., description="Reason for initiating emergency containment")
    triggered_by: str = Field("SECURITY_OFFICER", description="Operator identity")
    compromised_nodes: Optional[List[str]] = Field(None, description="Optional list of compromised node IDs")


class EmergencyDeescalateRequest(BaseModel):
    authorized_by: str = Field("Security Officer", description="Authorizing officer")
    role: str = Field("SECURITY_OFFICER", description="Authorized RBAC role")
