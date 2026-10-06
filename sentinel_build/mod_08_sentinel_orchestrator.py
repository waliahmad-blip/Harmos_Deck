# -*- coding: utf-8 -*-
"""
Harmos Sentinel: Continuous Threat Defense & Adaptive Isolation Engine
Module 08: Master Sentinel Orchestrator & Defense Pipeline (MLTA Layer 2)
USPTO Patent Application #63/915,788 | Chapter 8: Unified Sentinel Security Architecture
"""
from __future__ import annotations

import time
import secrets
import hashlib
from typing import Dict, Any, List, Optional, Tuple, Callable

try:
    from .mod_01_specs_and_dtos import (
        DefconLevel,
        AnomalyCategory,
        AnomalySeverity,
        AgentQuarantineStatus,
        SlashingTier,
        ContainmentAction,
        WatchdogScanReport,
        HeartbeatPulseDTO,
        CircuitBreakerStatusReport,
        EmergencyContainmentReceipt,
        SlashingCertificate,
    )
    from .mod_02_memory_watchdog import EnclaveMemoryWatchdog
    from .mod_03_circuit_breaker_fsm import AutonomousCircuitBreaker
    from .mod_04_heartbeat_dms import SentinelHeartbeatEngine, DeadMansSwitchEngine
    from .mod_05_byzantine_quarantine import ByzantineQuarantineManager
    from .mod_06_slashing_engine import MLDSA87SlashingEngine
    from .mod_07_containment_orchestrator import EmergencyContainmentOrchestrator
except ImportError:
    from mod_01_specs_and_dtos import (
        DefconLevel,
        AnomalyCategory,
        AnomalySeverity,
        AgentQuarantineStatus,
        SlashingTier,
        ContainmentAction,
        WatchdogScanReport,
        HeartbeatPulseDTO,
        CircuitBreakerStatusReport,
        EmergencyContainmentReceipt,
        SlashingCertificate,
    )
    from mod_02_memory_watchdog import EnclaveMemoryWatchdog
    from mod_03_circuit_breaker_fsm import AutonomousCircuitBreaker
    from mod_04_heartbeat_dms import SentinelHeartbeatEngine, DeadMansSwitchEngine
    from mod_05_byzantine_quarantine import ByzantineQuarantineManager
    from mod_06_slashing_engine import MLDSA87SlashingEngine
    from mod_07_containment_orchestrator import EmergencyContainmentOrchestrator


class HarmosSentinelPipeline:
    """
    Master Enterprise Security Orchestrator for Harmos Sentinel.
    Integrates Enclave Memory Watchdog, Autonomous DEFCON Circuit Breaker,
    ML-DSA-87 Signed Heartbeat Pulses, Hardware Dead Man's Switch,
    Byzantine Agent Quarantining, Stake Slashing, and Emergency Preemption.
    """
    def __init__(
        self,
        enclave_id: str = "citadel_tee_enclave_01",
        failure_threshold: int = 3,
        window_seconds: int = 60,
        half_life_seconds: float = 30.0,
        dms_timeout_seconds: float = 10.0,
    ) -> None:
        self.enclave_id = enclave_id
        self.start_time = time.time()

        # 1. Initialize Subsystems
        self.watchdog = EnclaveMemoryWatchdog()
        self.heartbeat_engine = SentinelHeartbeatEngine(enclave_id=enclave_id)
        self.quarantine_manager = ByzantineQuarantineManager()
        self.slashing_engine = MLDSA87SlashingEngine()
        self.containment_orchestrator = EmergencyContainmentOrchestrator()

        # 2. Wire callbacks for circuit breaker and dead man's switch
        self.circuit_breaker = AutonomousCircuitBreaker(
            failure_threshold=failure_threshold,
            window_seconds=window_seconds,
            half_life_seconds=half_life_seconds,
            containment_callback=self._handle_breaker_containment,
        )

        self.dead_mans_switch = DeadMansSwitchEngine(
            heartbeat_engine=self.heartbeat_engine,
            timeout_seconds=dms_timeout_seconds,
            panic_callback=self._handle_dms_panic,
        )

    def _handle_breaker_containment(self, reason: str, triggered_by: str) -> None:
        """Invoked when Circuit Breaker trips DEFCON 1."""
        self.containment_orchestrator.actuate_emergency_containment(
            reason=reason,
            triggered_by=triggered_by,
        )

    def _handle_dms_panic(self, reason: str) -> None:
        """Invoked when Dead Man's Switch trips due to heartbeat cessation."""
        self.circuit_breaker.record_violation(
            reason=reason,
            category=AnomalyCategory.DMS_HEARTBEAT_TIMEOUT,
            severity=AnomalySeverity.CATASTROPHIC,
            entity_id=self.enclave_id,
            entity_type="ENCLAVE",
        )

    def run_watchdog_scan(self, tamper_simulation: bool = False) -> Dict[str, Any]:
        """Runs memory watchdog scan and trips circuit breaker if tampering is found."""
        report = self.watchdog.execute_scan(tamper_simulation=tamper_simulation)
        if report.status == "MEMORY_TAMPER_DETECTED":
            self.circuit_breaker.record_violation(
                reason=f"Watchdog detected memory tampering: {'; '.join(report.violations_detected[:2])}",
                category=AnomalyCategory.BUFFER_OVERRUN if report.canaries_verified < report.canaries_total else AnomalyCategory.W_X_VIOLATION,
                severity=AnomalySeverity.CRITICAL,
                entity_id=self.enclave_id,
                entity_type="ENCLAVE",
                raw_telemetry={"scan_id": report.scan_id, "memory_integrity_pct": report.memory_integrity_pct},
            )
        return report.to_dict()

    def emit_heartbeat(self, custom_pcr: Optional[str] = None) -> Dict[str, Any]:
        """Emits post-quantum signed pulse and re-arms Dead Man's Switch timer."""
        pulse = self.heartbeat_engine.emit_pulse(custom_pcr_measurement=custom_pcr)
        return pulse.to_dict()

    def verify_heartbeat_pulse(self, pulse_dict: Dict[str, Any]) -> Tuple[bool, str]:
        """Validates incoming heartbeat pulse."""
        dto = HeartbeatPulseDTO(**pulse_dict)
        return self.heartbeat_engine.verify_pulse(dto)

    def check_dead_mans_switch(self) -> Dict[str, Any]:
        """Evaluates hardware Dead Man's Switch status."""
        tripped, status = self.dead_mans_switch.evaluate_switch()
        return status.to_dict()
    def record_violation(
        self,
        reason: str,
        category: AnomalyCategory = AnomalyCategory.BUFFER_OVERRUN,
        severity: AnomalySeverity = AnomalySeverity.HIGH,
        entity_id: str = "node_system_local",
        entity_type: str = "NODE",
    ) -> Dict[str, Any]:
        """Records violation in Circuit Breaker and degrades agent reputation if entity is an agent."""
        cb_res = self.circuit_breaker.record_violation(
            reason=reason,
            category=category,
            severity=severity,
            entity_id=entity_id,
            entity_type=entity_type,
        )

        agent_res = None
        if entity_type.upper() == "AGENT":
            agent_res = self.quarantine_manager.record_agent_violation(
                agent_id=entity_id,
                reason=reason,
                severity=severity,
                category=category,
            ).to_dict()

        return {
            "circuit_breaker": cb_res,
            "agent_record": agent_res,
        }

    def trip_circuit_breaker(self, reason: str, authorized_by: str = "Security Officer") -> Dict[str, Any]:
        """Manually trips the circuit breaker and actuates emergency containment."""
        trip_res = self.circuit_breaker.trip(reason=reason, triggered_by=authorized_by)
        return trip_res

    def reset_circuit_breaker(self, authorized_by: str = "Security Officer", role: str = "SECURITY_OFFICER") -> Dict[str, Any]:
        """Resets the circuit breaker and de-escalates containment."""
        cb_res = self.circuit_breaker.reset(authorized_by=authorized_by, role=role)
        de_res = self.containment_orchestrator.deescalate_containment(authorized_by=authorized_by, role=role)
        return {
            "circuit_breaker": cb_res,
            "containment_deescalation": de_res,
        }

    def quarantine_agent(self, agent_id: str, reason: str, severity: AnomalySeverity = AnomalySeverity.CRITICAL) -> Dict[str, Any]:
        """Explicitly quarantines a Byzantine agent."""
        rec = self.quarantine_manager.record_agent_violation(
            agent_id=agent_id,
            reason=reason,
            severity=severity,
            category=AnomalyCategory.BYZANTINE_DISSENT,
        )
        return rec.to_dict()

    def execute_slashing(
        self,
        violator_id: str,
        cause_event_id: str,
        tier: SlashingTier = SlashingTier.MODERATE_BYZANTINE_25_PCT,
        violator_type: str = "AGENT",
    ) -> Dict[str, Any]:
        """Executes stake slashing and returns certificate."""
        cert = self.slashing_engine.execute_slashing(
            violator_id=violator_id,
            cause_event_id=cause_event_id,
            tier=tier,
            violator_type=violator_type,
        )
        return cert.to_dict()

    def get_system_defense_status(self) -> Dict[str, Any]:
        """Returns comprehensive defense status across all 7 Sentinel pillars."""
        cb_report = self.circuit_breaker.get_status_report().to_dict()
        _, dms_status = self.dead_mans_switch.evaluate_switch()
        quarantined = self.quarantine_manager.list_quarantined_agents()
        containment = self.containment_orchestrator.get_status()

        return {
            "enclave_id": self.enclave_id,
            "uptime_seconds": round(time.time() - self.start_time, 2),
            "defcon_state": cb_report["defcon_state"],
            "defcon_level": cb_report["defcon_numeric_level"],
            "circuit_breaker_active": cb_report["circuit_breaker_active"],
            "decayed_anomaly_score": cb_report["decayed_anomaly_score"],
            "dead_mans_switch": dms_status.to_dict(),
            "quarantined_agents_count": len(quarantined),
            "quarantined_agents": quarantined,
            "slashing_merkle_root": self.slashing_engine.get_merkle_root(),
            "emergency_containment": containment,
            "last_watchdog_scan": self.watchdog.last_scan_report.to_dict() if self.watchdog.last_scan_report else None,
        }


# Global singleton instance for application lifetime
sentinel_pipeline = HarmosSentinelPipeline()

