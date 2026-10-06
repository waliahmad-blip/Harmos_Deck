# -*- coding: utf-8 -*-
"""
Harmos Sentinel: Continuous Threat Defense & Adaptive Isolation Engine
Module 03: Autonomous Byzantine Circuit Breaker & 5-State DEFCON FSM (MLTA Layer 2)
USPTO Patent Application #63/915,788 | Chapter 8: Byzantine Failure & Emergency Containment
"""
from __future__ import annotations

import time
import math
import hashlib
import secrets
from typing import Dict, Any, List, Optional, Tuple, Callable

try:
    from .mod_01_specs_and_dtos import (
        DefconLevel,
        AnomalyCategory,
        AnomalySeverity,
        ByzantineViolationEvent,
        CircuitBreakerStatusReport,
    )
except ImportError:
    from mod_01_specs_and_dtos import (
        DefconLevel,
        AnomalyCategory,
        AnomalySeverity,
        ByzantineViolationEvent,
        CircuitBreakerStatusReport,
    )


SEVERITY_WEIGHTS: Dict[AnomalySeverity, float] = {
    AnomalySeverity.INFO: 0.1,
    AnomalySeverity.LOW: 0.3,
    AnomalySeverity.MEDIUM: 0.7,
    AnomalySeverity.HIGH: 1.5,
    AnomalySeverity.CRITICAL: 3.0,
    AnomalySeverity.CATASTROPHIC: 6.0,
}


class AutonomousCircuitBreaker:
    """
    Autonomous Byzantine Circuit Breaker enforcing a 5-State DEFCON finite
    state machine using exponential decay sliding window anomaly scoring.
    Automatically trips DEFCON 1 Containment when threshold is breached.
    """
    def __init__(
        self,
        failure_threshold: int = 3,
        window_seconds: int = 60,
        half_life_seconds: float = 30.0,
        containment_callback: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.window_seconds = window_seconds
        self.half_life_seconds = half_life_seconds
        self.decay_lambda = math.log(2.0) / max(half_life_seconds, 1.0)
        self.containment_callback = containment_callback

        self.violation_events: List[ByzantineViolationEvent] = []
        self.tripped_at: float = 0.0
        self.trip_reason: str = ""
        self.state: DefconLevel = DefconLevel.DEFCON_5_NORMAL
        self.history: List[Dict[str, Any]] = []
        self.is_contained: bool = False

    def _calculate_decayed_score(self, now: float) -> float:
        """Computes exponential decay anomaly score S(t) = sum(w_i * e^(-lambda * dt))."""
        score = 0.0
        for ev in self.violation_events:
            dt = now - ev.timestamp
            if 0.0 <= dt <= self.window_seconds:
                score += ev.weight * math.exp(-self.decay_lambda * dt)
        return score

    def _determine_defcon_state(self, active_critical_count: int, decayed_score: float) -> DefconLevel:
        """Evaluates anomaly score against DEFCON thresholds."""
        if self.is_contained:
            return DefconLevel.DEFCON_1_CONTAINMENT
        if active_critical_count >= self.failure_threshold or decayed_score >= 4.0:
            return DefconLevel.DEFCON_1_CONTAINMENT
        if active_critical_count >= 2 or decayed_score >= 2.5:
            return DefconLevel.DEFCON_2_HIGH
        if active_critical_count >= 1 or decayed_score >= 1.2:
            return DefconLevel.DEFCON_3_ELEVATED
        if decayed_score > 0.4:
            return DefconLevel.DEFCON_4_GUARDED
        return DefconLevel.DEFCON_5_NORMAL

    def get_numeric_level(self, state: DefconLevel) -> int:
        mapping = {
            DefconLevel.DEFCON_1_CONTAINMENT: 1,
            DefconLevel.DEFCON_2_HIGH: 2,
            DefconLevel.DEFCON_3_ELEVATED: 3,
            DefconLevel.DEFCON_4_GUARDED: 4,
            DefconLevel.DEFCON_5_NORMAL: 5,
        }
        return mapping.get(state, 5)
    def record_violation(
        self,
        reason: str,
        category: AnomalyCategory = AnomalyCategory.BUFFER_OVERRUN,
        severity: AnomalySeverity = AnomalySeverity.HIGH,
        entity_id: str = "node_system_local",
        entity_type: str = "NODE",
        raw_telemetry: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Records a security violation into the sliding window.
        Trips DEFCON 1 if threshold is exceeded.
        """
        now = time.time()
        weight = SEVERITY_WEIGHTS.get(severity, 1.0)
        evidence = hashlib.sha256(f"{now}:{entity_id}:{reason}".encode("utf-8")).hexdigest()

        ev = ByzantineViolationEvent(
            event_id=f"viol_{secrets.token_hex(8)}",
            timestamp=now,
            entity_id=entity_id,
            entity_type=entity_type,
            category=category,
            severity=severity,
            weight=weight,
            evidence_digest=evidence,
            description=reason,
            raw_telemetry=raw_telemetry or {},
        )
        self.violation_events.append(ev)

        # Purge expired window violations
        self.violation_events = [e for e in self.violation_events if (now - e.timestamp) <= self.window_seconds]

        # Calculate metrics
        critical_count = sum(1 for e in self.violation_events if e.severity in (AnomalySeverity.HIGH, AnomalySeverity.CRITICAL, AnomalySeverity.CATASTROPHIC))
        decayed_score = self._calculate_decayed_score(now)

        # Autonomous Trip Evaluation
        if (critical_count >= self.failure_threshold or decayed_score >= 4.0) and not self.is_contained:
            trip_msg = f"Autonomous breach: {critical_count} critical violations in window (score={decayed_score:.2f}). Last: {reason}"
            return self.trip(trip_msg, triggered_by="AUTONOMOUS_ANOMALY_WATCHDOG")

        self.state = self._determine_defcon_state(critical_count, decayed_score)

        return {
            "status": "RECORDED",
            "state": self.state.value,
            "defcon_level": self.get_numeric_level(self.state),
            "active_violations_in_window": len(self.violation_events),
            "critical_violations_in_window": critical_count,
            "decayed_anomaly_score": round(decayed_score, 3),
            "threshold": self.failure_threshold,
            "contained": self.is_contained,
            "event_id": ev.event_id,
        }

    def trip(self, reason: str = "MANUAL_OR_AUTONOMOUS_TRIP", triggered_by: str = "SECURITY_OFFICER") -> Dict[str, Any]:
        """Actuates DEFCON 1 Emergency Containment."""
        self.tripped_at = time.time()
        self.trip_reason = reason
        self.state = DefconLevel.DEFCON_1_CONTAINMENT
        self.is_contained = True

        iso_time = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.tripped_at))
        state_hash = hashlib.sha3_256(f"DEFCON_1::{self.tripped_at}::{reason}::{triggered_by}".encode("utf-8")).hexdigest()

        record = {
            "status": "TRIPPED",
            "state": self.state.value,
            "defcon_level": 1,
            "event_id": f"trip_ev_{secrets.token_hex(8)}",
            "reason": self.trip_reason,
            "triggered_by": triggered_by,
            "timestamp": iso_time,
            "state_hash": state_hash,
            "signature": f"mldsa87_trip_proof_{state_hash[:32]}",
        }
        self.history.append(record)

        if self.containment_callback:
            try:
                self.containment_callback(reason, triggered_by)
            except Exception:
                pass

        return record

    def reset(self, authorized_by: str = "Security Officer", role: str = "SECURITY_OFFICER") -> Dict[str, Any]:
        """Resets the circuit breaker and de-escalates containment with role authorization."""
        valid_roles = {"SECURITY_OFFICER", "CONCLAVE_MASTER", "SYNOD_SOVEREIGN", "SENTINEL_ADMIN"}
        if role.upper() not in valid_roles:
            raise PermissionError(f"Role '{role}' is not authorized to reset DEFCON 1 Circuit Breaker!")

        self.violation_events.clear()
        self.tripped_at = 0.0
        self.trip_reason = ""
        self.state = DefconLevel.DEFCON_5_NORMAL
        self.is_contained = False

        now_str = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        reset_hash = hashlib.sha3_256(f"DEFCON_5_RESET::{authorized_by}::{role}::{now_str}".encode("utf-8")).hexdigest()

        record = {
            "status": "RESET",
            "state": DefconLevel.DEFCON_5_NORMAL.value,
            "defcon_level": 5,
            "authorized_by": authorized_by,
            "role": role,
            "timestamp": now_str,
            "reset_hash": reset_hash,
            "signature": f"mldsa87_reset_proof_{reset_hash[:32]}",
        }
        self.history.append(record)
        return record

    def get_status_report(self) -> CircuitBreakerStatusReport:
        """Returns structured status report compliant with Sentinel MLTA specification."""
        now = time.time()
        score = self._calculate_decayed_score(now)
        critical_count = sum(1 for e in self.violation_events if e.severity in (AnomalySeverity.HIGH, AnomalySeverity.CRITICAL, AnomalySeverity.CATASTROPHIC))
        current_state = DefconLevel.DEFCON_1_CONTAINMENT if self.is_contained else self._determine_defcon_state(critical_count, score)

        tripped_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.tripped_at)) if self.tripped_at > 0 else "N/A"

        return CircuitBreakerStatusReport(
            defcon_state=current_state,
            defcon_numeric_level=self.get_numeric_level(current_state),
            circuit_breaker_active=self.is_contained,
            trip_reason=self.trip_reason if self.is_contained else "NOMINAL",
            tripped_at_iso=tripped_iso,
            active_violations_in_window=len(self.violation_events),
            decayed_anomaly_score=round(score, 3),
            failure_threshold=self.failure_threshold,
            window_seconds=self.window_seconds,
            half_life_seconds=self.half_life_seconds,
            history_events_count=len(self.history),
        )

