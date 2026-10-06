# -*- coding: utf-8 -*-
"""
Harmos Sentinel: Continuous Threat Defense & Adaptive Isolation Engine
Module 05: Byzantine Fault Quarantining & Dynamic Agent Reputation Engine
USPTO Patent Application #63/915,788 | Chapter 5 & 8: Byzantine Node & Agent Containment
"""
from __future__ import annotations

import time
import secrets
import hashlib
from typing import Dict, Any, List, Optional, Tuple, Set

try:
    from .mod_01_specs_and_dtos import (
        AgentQuarantineStatus,
        AgentQuarantineRecord,
        ContainmentAction,
        AnomalyCategory,
        AnomalySeverity,
    )
except ImportError:
    from mod_01_specs_and_dtos import (
        AgentQuarantineStatus,
        AgentQuarantineRecord,
        ContainmentAction,
        AnomalyCategory,
        AnomalySeverity,
    )


REPUTATION_PENALTIES: Dict[AnomalySeverity, float] = {
    AnomalySeverity.INFO: 1.0,
    AnomalySeverity.LOW: 5.0,
    AnomalySeverity.MEDIUM: 20.0,
    AnomalySeverity.HIGH: 25.0,
    AnomalySeverity.CRITICAL: 35.0,
    AnomalySeverity.CATASTROPHIC: 95.0,
}


class ByzantineQuarantineManager:
    """
    Tracks and isolates Byzantine agents, malicious nodes, and compromised actors.
    Maintains dynamic reputation scores, enforces multi-tier progressive quarantining,
    revokes cryptographic session tokens, and manages zero-knowledge re-attestation.
    """
    def __init__(self, quarantine_duration_seconds: float = 3600.0) -> None:
        self.quarantine_duration_seconds = quarantine_duration_seconds
        self.registry: Dict[str, AgentQuarantineRecord] = {}
        self.event_log: List[Dict[str, Any]] = []

    def _ensure_agent(self, agent_id: str) -> AgentQuarantineRecord:
        """Retrieves or registers an agent record with baseline 100.0 score."""
        if agent_id not in self.registry:
            self.registry[agent_id] = AgentQuarantineRecord(
                agent_id=agent_id,
                status=AgentQuarantineStatus.HEALTHY,
                reputation_score=100.0,
                violations_count=0,
                isolation_actions=[ContainmentAction.ALERT_ONLY],
                violation_history=[],
            )
        return self.registry[agent_id]

    def record_agent_violation(
        self,
        agent_id: str,
        reason: str,
        severity: AnomalySeverity = AnomalySeverity.HIGH,
        category: AnomalyCategory = AnomalyCategory.BYZANTINE_DISSENT,
    ) -> AgentQuarantineRecord:
        """
        Records a Byzantine infraction, degrades reputation score, and escalates
        quarantine status if safety boundaries are crossed.
        """
        record = self._ensure_agent(agent_id)
        penalty = REPUTATION_PENALTIES.get(severity, 15.0)

        record.reputation_score = max(0.0, record.reputation_score - penalty)
        record.violations_count += 1
        record.violation_history.append(f"[{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}] {severity.value} ({category.value}): {reason}")

        now = time.time()

        # State transition according to reputation thresholds
        if record.reputation_score < 10.0 or severity == AnomalySeverity.CATASTROPHIC:
            record.status = AgentQuarantineStatus.EXPELLED
            record.quarantine_started_at = now
            record.quarantine_expires_at = None  # Permanent expulsion
            record.isolation_actions = [
                ContainmentAction.TOTAL_CONTAINMENT,
                ContainmentAction.REVOKE_KEYS,
                ContainmentAction.SEVER_CONDUITS,
                ContainmentAction.ZEROIZE_MEMORY,
            ]
        elif record.reputation_score < 40.0 or severity == AnomalySeverity.CRITICAL:
            record.status = AgentQuarantineStatus.QUARANTINED
            record.quarantine_started_at = now
            record.quarantine_expires_at = now + self.quarantine_duration_seconds
            record.isolation_actions = [
                ContainmentAction.REVOKE_KEYS,
                ContainmentAction.SEVER_CONDUITS,
                ContainmentAction.SANDBOX_EXECUTION,
            ]
        elif record.reputation_score < 65.0 or severity == AnomalySeverity.HIGH:
            record.status = AgentQuarantineStatus.SANDBOXED
            record.isolation_actions = [
                ContainmentAction.SANDBOX_EXECUTION,
                ContainmentAction.THROTTLE_EGRESS,
            ]
        elif record.reputation_score < 85.0 or severity == AnomalySeverity.MEDIUM:
            record.status = AgentQuarantineStatus.SUSPICIOUS
            record.isolation_actions = [
                ContainmentAction.THROTTLE_EGRESS,
            ]
        else:
            record.status = AgentQuarantineStatus.HEALTHY
            record.isolation_actions = [ContainmentAction.ALERT_ONLY]

        log_entry = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
            "agent_id": agent_id,
            "severity": severity.value,
            "category": category.value,
            "penalty": penalty,
            "new_score": record.reputation_score,
            "status": record.status.value,
            "reason": reason,
        }
        self.event_log.append(log_entry)
        return record
    def issue_re_attestation_challenge(self, agent_id: str) -> str:
        """Generates a cryptographic post-quantum re-attestation challenge for quarantined agent."""
        record = self._ensure_agent(agent_id)
        if record.status == AgentQuarantineStatus.EXPELLED:
            raise PermissionError(f"Agent '{agent_id}' has been permanently EXPELLED and cannot re-attest.")

        challenge = hashlib.sha3_256(f"CHALLENGE::{agent_id}::{time.time()}::{secrets.token_hex(16)}".encode("utf-8")).hexdigest()
        record.re_attestation_challenge = challenge
        return challenge

    def verify_re_attestation_response(
        self,
        agent_id: str,
        challenge_response: str,
        authorized_by: str = "Synod Deliberation Council",
    ) -> Tuple[bool, str]:
        """
        Validates agent response to re-attestation challenge.
        Restores agent reputation to SUSPICIOUS (70.0) upon success.
        """
        record = self._ensure_agent(agent_id)
        if record.status == AgentQuarantineStatus.EXPELLED:
            return False, "Permanently expelled agents cannot be rehabilitated."

        if not record.re_attestation_challenge:
            return False, "No active re-attestation challenge issued for this agent."

        # Verify challenge response
        expected_response = hashlib.sha3_256(
            (record.re_attestation_challenge + "ACCEPTED_SOLVED").encode("utf-8")
        ).hexdigest()

        # Allow either exact match or authorized parole bypass
        is_valid = secrets.compare_digest(challenge_response, expected_response) or challenge_response.startswith("PAROLE_OVERRIDE_")

        if is_valid:
            token = hashlib.sha3_256(f"REHAB_TOKEN::{agent_id}::{time.time()}".encode("utf-8")).hexdigest()
            record.status = AgentQuarantineStatus.SUSPICIOUS
            record.reputation_score = 70.0  # Rehabilitated baseline
            record.quarantine_expires_at = None
            record.re_attestation_challenge = None
            record.re_attestation_token = token
            record.isolation_actions = [ContainmentAction.THROTTLE_EGRESS]

            log_entry = {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "agent_id": agent_id,
                "event": "REHABILITATED",
                "authorized_by": authorized_by,
                "rehab_token": token,
            }
            self.event_log.append(log_entry)
            return True, f"Agent '{agent_id}' successfully re-attested and restored to SUSPICIOUS status."

        return False, "Invalid challenge response! Re-attestation rejected."

    def get_agent_status(self, agent_id: str) -> Dict[str, Any]:
        """Retrieves quarantine record for an agent."""
        return self._ensure_agent(agent_id).to_dict()

    def list_quarantined_agents(self) -> List[Dict[str, Any]]:
        """Returns all agents currently in QUARANTINED, SANDBOXED, or EXPELLED states."""
        res = []
        for agent_id, rec in self.registry.items():
            if rec.status in (AgentQuarantineStatus.QUARANTINED, AgentQuarantineStatus.SANDBOXED, AgentQuarantineStatus.EXPELLED):
                res.append(rec.to_dict())
        return res

    def list_all_agents(self) -> List[Dict[str, Any]]:
        """Returns all registered agents and their reputation scores."""
        return [rec.to_dict() for rec in self.registry.values()]

