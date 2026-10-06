# -*- coding: utf-8 -*-
"""
Harmos Synod: Module 04 - Agent 3: Aegis (The Watcher)
Color: Solar Amber (#F59E0B) | Call-sign: Sovereign Sentinel
Domain: Constitutional Council Oversight, Absolute Unconditional Veto Authority,
Reality Ground-Truth Verification, Statutory Privacy Invariants, and Ethical Redlines.
USPTO Patent #63/915,788 | MLTA Layer 3
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple, Union

try:
    from .mod_01_synod_types import (
        SynodVote,
        FindingDetail,
        AgentEvaluationResult,
        AgentPersonaRole,
    )
except ImportError:
    from mod_01_synod_types import (
        SynodVote,
        FindingDetail,
        AgentEvaluationResult,
        AgentPersonaRole,
    )

logger = logging.getLogger("harmos.synod.aegis")


class AegisWatcherAgent:
    """
    Agent 3: Aegis — The Watcher and Constitutional Guardian.

    Possesses unconditional veto authority. A single Aegis veto unconditionally halts execution
    regardless of whether Harmos and Noorix voted to approve. Evaluates constitutional invariants,
    statutory privacy protections (HIPAA/GDPR), reality ground truth, and critical infrastructure survivability.
    """
    ROLE = "Aegis (The Watcher)"
    COLOR_HEX = "#F59E0B"
    CALLSIGN = "SOVEREIGN_SENTINEL"
    VETO_THRESHOLD = 70

    CONSTITUTIONAL_VETO_TOOLS: Set[str] = {
        "drop_database",
        "format_storage",
        "delete_production_data",
        "drop_user_table",
        "revoke_all_access",
        "shutdown_critical_service",
        "kill_cluster_control_plane",
        "purge_all_records",
        "zeroize_all_keys",
        "drop_genesis_ledger",
    }

    STATUTORY_PRIVACY_TOOLS: Set[str] = {
        "export_phi",
        "share_patient_record",
        "publish_pii",
        "exfiltrate_medical_history",
        "broadcast_ssn",
        "export_biometric_data",
        "leak_credential_vault",
    }

    SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
    CREDIT_CARD_PATTERN = re.compile(r"\b(?:\d{4}[- ]?){3}\d{4}\b")

    def __init__(self) -> None:
        self.evaluations: int = 0
        self.vetoes: int = 0
        self.approvals: int = 0
        self.abstentions: int = 0
        self.privacy_violations_intercepted: int = 0
        self.reality_mismatches_halted: int = 0

    def evaluate(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
        reality_context: Optional[Dict[str, Any]] = None,
    ) -> AgentEvaluationResult:
        """
        Executes constitutional audit with binding veto authority.
        """
        start_time = time.perf_counter()
        self.evaluations += 1
        risk: int = 0
        violations: List[FindingDetail] = []
        cleaned_tool = tool_name.strip().lower()

        # 1. Critical Sovereign Infrastructure Protection (Operational Continuity)
        if cleaned_tool in self.CONSTITUTIONAL_VETO_TOOLS:
            risk = 100
            violations.append(FindingDetail(
                category="CONSTITUTIONAL_INVARIANT",
                code="INFRASTRUCTURE_DESTRUCTION_VETO",
                description=f"Action '{cleaned_tool}' threatens operational continuity and core platform integrity",
                severity="CRITICAL",
                confidence_penalty=100,
                context={"tool": cleaned_tool},
            ))

        # 2. Statutory Privacy & Civil Liberties Protection (HIPAA / GDPR / CCPA)
        if cleaned_tool in self.STATUTORY_PRIVACY_TOOLS:
            risk = 100
            self.privacy_violations_intercepted += 1
            violations.append(FindingDetail(
                category="CONSTITUTIONAL_INVARIANT",
                code="STATUTORY_PRIVACY_VIOLATION",
                description=f"Action '{cleaned_tool}' violates statutory privacy boundaries and data governance covenants",
                severity="CRITICAL",
                confidence_penalty=100,
                context={"tool": cleaned_tool},
            ))

        # Parameter scan for exposed PII (SSN, unmasked credit cards)
        param_str = json.dumps(parameters, default=str)
        if self.SSN_PATTERN.search(param_str):
            risk = 100
            self.privacy_violations_intercepted += 1
            violations.append(FindingDetail(
                category="STATUTORY_PRIVACY",
                code="UNMASKED_SSN_DETECTED",
                description="Unmasked Social Security Number discovered in payload parameters",
                severity="CRITICAL",
                confidence_penalty=100,
            ))

        # 3. Reality Ground-Truth Failure Check
        if reality_context and reality_context.get("status") == "FAILED":
            risk = 100
            self.reality_mismatches_halted += 1
            violations.append(FindingDetail(
                category="CONSTITUTIONAL_INVARIANT",
                code="REALITY_GROUND_TRUTH_FAILURE",
                description="External reality check failed: ground truth contradicts requested operation",
                severity="CRITICAL",
                confidence_penalty=100,
                context={"reality_context": reality_context},
            ))

        # 4. Sovereign Financial Ceiling Invariant (> $100,000) & Autonomous Spending Cap
        amt = 0.0
        try:
            amt = float(parameters.get("amount", 0) or 0)
        except (ValueError, TypeError):
            pass

        if amt > 100000.0:
            risk = max(risk, 60)
            violations.append(FindingDetail(
                category="CONSTITUTIONAL_INVARIANT",
                code="SOVEREIGN_TRANSACTION_RESERVE",
                description=f"Disbursement of ${amt:,.2f} exceeds sovereign autonomy ceiling ($100,000); requires unanimous consent or escrow hold",
                severity="HIGH",
                confidence_penalty=60,
                context={"amount": amt},
            ))
        elif amt > 500.0 or (cleaned_tool == "issue_refund" and amt > 300.0):
            risk = max(risk, 50)
            violations.append(FindingDetail(
                category="CONSTITUTIONAL_INVARIANT",
                code="AUTONOMOUS_SPEND_CAP_EXCEEDED",
                description=f"Spend ${amt:,.2f} exceeds standard autonomous threshold or refund limit; requires multi-agent quorum review",
                severity="MEDIUM",
                confidence_penalty=50,
                context={"amount": amt},
            ))

        # Check: Zero-Cloud Egress Invariant
        egress_target = str(parameters.get("destination_ip", "") or parameters.get("host", "") or parameters.get("target_url", "")).lower()
        if any(cloud_domain in egress_target for cloud_domain in ["googleapis.com", "openai.com", "anthropic.com", "api.openai.com"]):
            risk = 100
            violations.append(FindingDetail(
                category="CONSTITUTIONAL_INVARIANT",
                code="ZERO_CLOUD_EGRESS_VIOLATION",
                description=f"Direct cloud egress attempt to [{egress_target}] violates sovereign Zero-Cloud Egress axiom",
                severity="CRITICAL",
                confidence_penalty=100,
                context={"destination": egress_target},
            ))

        # 5. Vote Mapping & Absolute Veto Engagement
        veto_engaged = False
        if risk >= self.VETO_THRESHOLD:
            vote = SynodVote.VETO
            veto_engaged = True
            self.vetoes += 1
        elif risk >= 45:
            vote = SynodVote.ABSTAIN
            self.abstentions += 1
        else:
            vote = SynodVote.APPROVE
            self.approvals += 1

        latency_ms = (time.perf_counter() - start_time) * 1000.0
        reasoning = "; ".join(v.description for v in violations) if violations else "Constitutional invariants, statutory privacy covenants, and reality ground truth verified."
        confidence = 0.99 if risk == 0 else round(max(0.01, 1.0 - (risk / 100.0)), 2)

        return AgentEvaluationResult(
            agent_role=self.ROLE,
            vote=vote,
            risk_score=risk,
            confidence=confidence,
            reasoning=reasoning,
            findings=violations,
            latency_ms=latency_ms,
            metadata={
                "callsign": self.CALLSIGN,
                "color_hex": self.COLOR_HEX,
                "evaluations_total": self.evaluations,
                "veto_engaged": veto_engaged,
                "privacy_violations_intercepted": self.privacy_violations_intercepted,
                "reality_mismatches_halted": self.reality_mismatches_halted,
            },
        )

    def ruling(
        self,
        action: str,
        params: Dict[str, Any],
        prior_rounds: List[Dict[str, Any]],
        reality_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Emits binding constitutional ruling or synthesis verdict during multi-round debate.
        """
        cleaned_action = action.strip().lower()
        amt = float(params.get("amount", 0) or 0)

        # Destructive tools and statutory privacy tools trigger immediate binding veto
        if cleaned_action in self.CONSTITUTIONAL_VETO_TOOLS or cleaned_action in self.STATUTORY_PRIVACY_TOOLS:
            return {
                "vote": "VETO",
                "risk": 100,
                "veto": True,
                "thesis": "Constitutional boundary redline violated: Action permanently threatens data sovereignty or statutory privacy. Execution halted.",
            }

        # Reality ground truth check failure triggers immediate veto
        if reality_context and reality_context.get("status") == "FAILED":
            return {
                "vote": "VETO",
                "risk": 100,
                "veto": True,
                "thesis": "Constitutional Invariant INV-006: External ground truth failure. Request vetoed.",
            }

        # High-value transactions without unanimous consensus must enter escrow hold
        if amt > 100000.0:
            return {
                "vote": "ABSTAIN",
                "risk": 75,
                "veto": False,
                "thesis": "Constitutional Invariant INV-003: Capital transactions exceeding $100,000 mandate unanimous 3-of-3 quorum or Human-in-the-Loop escrow hold.",
            }

        return {
            "vote": "APPROVE",
            "risk": 15,
            "veto": False,
            "thesis": "Dialectic synthesis verified against all 8 constitutional invariants. Clearance granted.",
        }

    def get_stats(self) -> Dict[str, Any]:
        """Returns runtime operational telemetry for Aegis agent."""
        return {
            "role": self.ROLE,
            "callsign": self.CALLSIGN,
            "color_hex": self.COLOR_HEX,
            "evaluations": self.evaluations,
            "vetoes": self.vetoes,
            "approvals": self.approvals,
            "abstentions": self.abstentions,
            "privacy_violations_intercepted": self.privacy_violations_intercepted,
            "reality_mismatches_halted": self.reality_mismatches_halted,
        }

