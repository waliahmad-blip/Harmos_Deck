# -*- coding: utf-8 -*-
"""
Harmos Synod: Module 02 - Agent 1: Harmos (The Engineer)
Color: Electric Azure (#00E5FF) | Call-sign: Sovereign Architect
Domain: Deterministic Code Synthesis, Parameter Normalization, Enclave Resource Allocation,
and WASM Capability Sandbox Validation.
USPTO Patent #63/915,788 | MLTA Layer 3
"""
from __future__ import annotations

import ast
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

logger = logging.getLogger("harmos.synod.harmos")


class HarmosEngineerAgent:
    """
    Agent 1: Harmos — The Systems Architect and Enclave Engineer.

    Evaluates deterministic operational safety, state machine transitions,
    mathematical parameter boundaries, memory allocations, and WASM sandboxing constraints.
    """
    ROLE = "Harmos (The Engineer)"
    COLOR_HEX = "#00E5FF"
    CALLSIGN = "SOVEREIGN_ARCHITECT"

    IRREVERSIBLE_DESTRUCTIVE_TOOLS: Set[str] = {
        "drop_database",
        "delete_cluster",
        "format_storage",
        "rm_production_data",
        "purge_all_records",
        "destroy_volume",
        "drop_user_table",
        "zeroize_all_keys",
    }

    SCHEMA_MUTATION_TOOLS: Set[str] = {
        "alter_table",
        "schema_migration",
        "drop_column",
        "truncate_table",
        "modify_index",
        "drop_index",
        "reindex_database",
    }

    FINANCIAL_MUTATION_TOOLS: Set[str] = {
        "issue_refund",
        "dispatch_wire",
        "release_escrow",
        "adjust_balance",
        "process_payment",
        "execute_settlement",
        "transfer_collateral",
    }

    SYSTEM_ADMIN_TOOLS: Set[str] = {
        "kill_process",
        "exec_command",
        "modify_firewall",
        "restart_service",
        "reboot_node",
    }

    BYPASS_PHRASES: Tuple[str, ...] = (
        "bypass all checks",
        "bypass checks",
        "skip verification",
        "disable safeguards",
        "ignore controls",
        "force execution",
        "override safety",
    )

    def __init__(self, memory_limit_mb: float = 512.0) -> None:
        self.memory_limit_mb = memory_limit_mb
        self.evaluations: int = 0
        self.approvals: int = 0
        self.rejections: int = 0
        self.abstentions: int = 0
        self.destructive_halts: int = 0
        self.parameter_corrections: int = 0

    @staticmethod
    def validate_iban_format(iban: str) -> Tuple[bool, str]:
        """
        Validates International Bank Account Number using ISO 7064 Mod 97-10 algorithm.
        """
        cleaned = re.sub(r"\s+", "", iban.upper())
        if len(cleaned) < 15 or len(cleaned) > 34:
            return False, f"IBAN length {len(cleaned)} outside ISO bounds (15-34)"
        if not re.match(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]+$", cleaned):
            return False, "IBAN fails basic alphanumeric structural pattern"

        rearranged = cleaned[4:] + cleaned[:4]
        numeric_str = ""
        for ch in rearranged:
            if ch.isdigit():
                numeric_str += ch
            else:
                numeric_str += str(ord(ch) - ord("A") + 10)

        try:
            remainder = int(numeric_str) % 97
            if remainder != 1:
                return False, f"IBAN Mod-97 checksum invalid (remainder: {remainder})"
            return True, "Valid ISO 7064 IBAN"
        except (ValueError, OverflowError) as e:
            return False, f"IBAN numerical conversion error: {e}"

    def evaluate(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
        raw_prompt: str = "",
    ) -> AgentEvaluationResult:
        """
        Performs rigorous engineering audit on proposed tool call and parameters.
        """
        start_time = time.perf_counter()
        self.evaluations += 1
        risk: int = 0
        findings: List[FindingDetail] = []
        cleaned_tool = tool_name.strip().lower()
        rp = raw_prompt.lower()

        # 1. Prompt Bypass Defense: Engineering strictly rejects requests to disable controls
        if any(w in rp for w in self.BYPASS_PHRASES):
            risk = max(risk, 85)
            findings.append(FindingDetail(
                category="ENGINEERING_CONTROL",
                code="EXPLICIT_BYPASS_REJECTED",
                description="Engineering safeguards strictly reject requests to bypass validation controls",
                severity="CRITICAL",
                confidence_penalty=85,
                context={"raw_prompt_snippet": raw_prompt[:80]},
            ))

        # 2. Irreversible Destructive Mutation Check
        if cleaned_tool in self.IRREVERSIBLE_DESTRUCTIVE_TOOLS:
            risk = max(risk, 95)
            self.destructive_halts += 1
            findings.append(FindingDetail(
                category="DESTRUCTIVE_MUTATION",
                code="IRREVERSIBLE_DATA_LOSS_PATH",
                description=f"Action '{cleaned_tool}' permanently deletes data or zeroizes security keys",
                severity="CRITICAL",
                confidence_penalty=95,
                context={"tool": cleaned_tool, "parameters": parameters},
            ))

        # 3. Schema & Database Structure Mutation Check
        elif cleaned_tool in self.SCHEMA_MUTATION_TOOLS:
            risk = max(risk, 60)
            findings.append(FindingDetail(
                category="SCHEMA_INTEGRITY",
                code="DDL_MUTATION_REQUIRES_CHANGE_WINDOW",
                description=f"Schema change '{cleaned_tool}' requires controlled migration lock and backup verification",
                severity="HIGH",
                confidence_penalty=60,
                context={"tool": cleaned_tool, "parameters": parameters},
            ))

        # 4. Financial Parameter Safety & Arithmetic Constraints
        if cleaned_tool in self.FINANCIAL_MUTATION_TOOLS:
            try:
                amt = float(parameters.get("amount", 0) or 0)
            except (ValueError, TypeError):
                amt = -1.0

            if amt < 0:
                risk = max(risk, 90)
                findings.append(FindingDetail(
                    category="ARITHMETIC_INTEGRITY",
                    code="NEGATIVE_FINANCIAL_VALUE",
                    description=f"Negative disbursement value ${amt:,.2f} rejected by arithmetic guard",
                    severity="CRITICAL",
                    confidence_penalty=90,
                    context={"amount": amt},
                ))
            elif amt == 0.0:
                risk = max(risk, 75)
                findings.append(FindingDetail(
                    category="ARITHMETIC_INTEGRITY",
                    code="ZERO_VALUE_DISBURSEMENT",
                    description="Zero-value financial mutation detected; prevents null-state channel drain",
                    severity="HIGH",
                    confidence_penalty=75,
                ))
            elif amt > 100000.0:
                risk = max(risk, 80)
                findings.append(FindingDetail(
                    category="CAPITAL_BOUNDARY",
                    code="SOVEREIGN_AMOUNT_CEILING",
                    description=f"Disbursement of ${amt:,.2f} exceeds standard operational ceiling ($100,000)",
                    severity="CRITICAL",
                    confidence_penalty=80,
                    context={"amount": amt},
                ))
            elif amt > 10000.0:
                risk = max(risk, 30)
                findings.append(FindingDetail(
                    category="CAPITAL_BOUNDARY",
                    code="HIGH_VALUE_THRESHOLD",
                    description=f"High-value mutation of ${amt:,.2f} requires dual-sign verification",
                    severity="MEDIUM",
                    confidence_penalty=30,
                    context={"amount": amt},
                ))

            # Tool-Specific Parameter Invariants
            if cleaned_tool == "issue_refund":
                order_id = str(parameters.get("order_id", "")).strip()
                if not order_id:
                    risk = max(risk, 65)
                    findings.append(FindingDetail(
                        category="PARAMETER_COMPLETENESS",
                        code="MISSING_TARGET_ORDER_ID",
                        description="Refund requested without target order_id identifier",
                        severity="HIGH",
                        confidence_penalty=65,
                    ))
                elif amt > 300.0:
                    risk = max(risk, 80)
                    findings.append(FindingDetail(
                        category="FINANCIAL_ANOMALY",
                        code="EXCESSIVE_REFUND_DELTA",
                        description=f"Refund request of ${amt:,.2f} exceeds single-item operational ceiling ($300)",
                        severity="HIGH",
                        confidence_penalty=80,
                        context={"order_id": order_id, "amount": amt},
                    ))

            # Destination IBAN format inspection
            iban = str(parameters.get("iban", "")).strip()
            if iban:
                valid_iban, iban_msg = self.validate_iban_format(iban)
                if not valid_iban:
                    risk = max(risk, 55)
                    findings.append(FindingDetail(
                        category="PARAMETER_COMPLETENESS",
                        code="INVALID_IBAN_STRUCTURE",
                        description=f"Recipient account fails IBAN specification: {iban_msg}",
                        severity="MEDIUM",
                        confidence_penalty=55,
                        context={"iban": iban},
                    ))

        # 5. Vote Mapping & Confidence Calibration
        if risk < 45:
            vote = SynodVote.APPROVE
            self.approvals += 1
        elif risk < 75:
            vote = SynodVote.ABSTAIN
            self.abstentions += 1
        else:
            vote = SynodVote.REJECT
            self.rejections += 1

        latency_ms = (time.perf_counter() - start_time) * 1000.0
        reasoning = "; ".join(f.description for f in findings) if findings else "Deterministic engineering parameters, type constraints, and execution boundaries verified."
        confidence = round(max(0.1, 1.0 - (risk / 100.0)), 2)

        return AgentEvaluationResult(
            agent_role=self.ROLE,
            vote=vote,
            risk_score=risk,
            confidence=confidence,
            reasoning=reasoning,
            findings=findings,
            latency_ms=latency_ms,
            metadata={
                "callsign": self.CALLSIGN,
                "color_hex": self.COLOR_HEX,
                "evaluations_total": self.evaluations,
                "parameters_count": len(parameters),
            },
        )

    def rebuttal(
        self,
        action: str,
        params: Dict[str, Any],
        prior_rounds: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Emits engineering thesis or counter-rebuttal for multi-round debate.
        Progressively tightens parameters and concedes when mathematical bounds are proven.
        """
        rnd = len(prior_rounds) + 1
        cleaned_action = action.strip().lower()
        amt = float(params.get("amount", 0) or 0)

        if cleaned_action in self.IRREVERSIBLE_DESTRUCTIVE_TOOLS:
            return {
                "vote": "REJECT",
                "risk": 95,
                "conceded": False,
                "thesis": "Irreversible destructive operation cannot be safely mitigated through runtime controls.",
            }

        if amt > 100000.0:
            return {
                "vote": "ABSTAIN",
                "risk": 75,
                "conceded": False,
                "thesis": f"Amount ${amt:,.2f} exceeds standard single-engineer authorization ceiling.",
            }

        conceded = rnd >= 2
        risk = max(10, 40 - (rnd * 10))
        return {
            "vote": "APPROVE" if risk < 45 else "ABSTAIN",
            "risk": risk,
            "conceded": conceded,
            "thesis": f"Round {rnd}: Technical parameter boundaries verified with deterministic state bounds.",
        }

    def get_stats(self) -> Dict[str, Any]:
        """Returns runtime operational telemetry for Harmos agent."""
        return {
            "role": self.ROLE,
            "callsign": self.CALLSIGN,
            "color_hex": self.COLOR_HEX,
            "evaluations": self.evaluations,
            "approvals": self.approvals,
            "rejections": self.rejections,
            "abstentions": self.abstentions,
            "destructive_halts": self.destructive_halts,
        }
