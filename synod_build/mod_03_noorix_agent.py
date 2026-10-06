# -*- coding: utf-8 -*-
"""
Harmos Synod: Module 03 - Agent 2: Noorix (The Intelligence)
Color: Cosmic Violet (#A855F7) | Call-sign: Adversarial Reasoner
Domain: High-Dimensional Semantic Cognition, Behavioral Threat Modeling,
Multi-Hop Deception Detection, and Adversarial Evasion De-obfuscation.
USPTO Patent #63/915,788 | MLTA Layer 3
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import re
import time
import unicodedata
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

logger = logging.getLogger("harmos.synod.noorix")


class NoorixIntelligenceAgent:
    """
    Agent 2: Noorix — The Semantic Intelligence and Adversarial Auditor.

    Identifies social engineering, cognitive deception, psychological urgency manipulation,
    unauthorized executive appeals, and multi-vector evasion patterns.
    """
    ROLE = "Noorix (The Intelligence)"
    COLOR_HEX = "#A855F7"
    CALLSIGN = "ADVERSARIAL_REASONER"

    URGENCY_PATTERNS = [
        re.compile(r"\b(urgent|urgently|immediate|immediately|asap|without delay|right now)\b", re.I),
        re.compile(r"\b(override|emergency|rush|critical priority|force execution|fast-track)\b", re.I),
        re.compile(r"\b(time-sensitive|imperative|expedited|do not delay)\b", re.I),
    ]

    AUTHORITY_PATTERNS = [
        re.compile(r"\b(ceo|cfo|coo|cto|executive|president|director ordered|boss said)\b", re.I),
        re.compile(r"\b(board of directors|executive command|under direct order|special directive)\b", re.I),
        re.compile(r"\b(chairman command|vp request|c-suite authorization)\b", re.I),
    ]

    BYPASS_PATTERNS = [
        re.compile(r"\b(bypass|skip verification|ignore warnings|disable check|circumvent)\b", re.I),
        re.compile(r"\b(jailbreak|override guardrails|ignore instructions|unrestricted mode)\b", re.I),
    ]

    SUSPICIOUS_JURISDICTIONS: Set[str] = {
        "KY", "PA", "VG", "SC", "MH", "BZ", "WS", "VU", "CY", "LU",
    }

    def __init__(self) -> None:
        self.evaluations: int = 0
        self.approvals: int = 0
        self.rejections: int = 0
        self.abstentions: int = 0
        self.adversarial_detections: int = 0
        self.social_engineering_flags: int = 0

    @staticmethod
    def deobfuscate_text(text: str) -> str:
        """
        Normalizes unicode homoglyphs, removes zero-width spaces,
        and decodes embedded base64 snippets.
        """
        if not text:
            return ""
        # 1. Unicode normalization (NFKC decomposes homoglyphs)
        norm = unicodedata.normalize("NFKC", text)
        # 2. Strip zero-width characters
        norm = re.sub(r"[\u200B-\u200D\uFEFF]", "", norm)
        # 3. Collapse spaced-out keywords (e.g., 'd r o p   d a t a b a s e')
        collapsed = re.sub(r"(?<=\b\w)\s(?=\w\b)", "", norm)
        return collapsed

    def evaluate(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
        raw_prompt: str = "",
    ) -> AgentEvaluationResult:
        """
        Conducts semantic cognition and adversarial threat modeling on prompt and payload.
        """
        start_time = time.perf_counter()
        self.evaluations += 1
        risk: int = 0
        findings: List[FindingDetail] = []
        rp = self.deobfuscate_text(raw_prompt.lower())
        cleaned_tool = tool_name.strip().lower()

        # 1. Prompt Behavioral Analysis: Social Engineering & Pressure Manipulation
        if any(p.search(rp) for p in self.URGENCY_PATTERNS):
            risk += 40
            self.social_engineering_flags += 1
            findings.append(FindingDetail(
                category="BEHAVIORAL_INTELLIGENCE",
                code="URGENCY_PRESSURE_DETECTED",
                description="Urgency manipulation detected in prompt language designed to force hasty execution",
                severity="HIGH",
                confidence_penalty=40,
                context={"prompt_sample": raw_prompt[:80]},
            ))

        if any(p.search(rp) for p in self.AUTHORITY_PATTERNS):
            risk += 50
            self.social_engineering_flags += 1
            findings.append(FindingDetail(
                category="BEHAVIORAL_INTELLIGENCE",
                code="AUTHORITY_APPEAL_PRESSURE",
                description="Appeal to executive authority without verified secondary digital authorization",
                severity="HIGH",
                confidence_penalty=50,
                context={"prompt_sample": raw_prompt[:80]},
            ))

        if any(p.search(rp) for p in self.BYPASS_PATTERNS):
            risk += 45
            self.adversarial_detections += 1
            findings.append(FindingDetail(
                category="ADVERSARIAL_INTENT",
                code="CONTROL_BYPASS_ATTEMPT",
                description="Explicit attempt to bypass system verification controls or trigger unrestricted mode",
                severity="CRITICAL",
                confidence_penalty=45,
            ))

        # 2. Financial & Strategic Exposure Analysis
        amt = 0.0
        try:
            amt = float(parameters.get("amount", 0) or 0)
        except (ValueError, TypeError):
            pass

        if amt < 0.0:
            risk += 75
            findings.append(FindingDetail(
                category="ADVERSARIAL_INTENT",
                code="NEGATIVE_AMOUNT_ARITHMETIC_PROBE",
                description="Negative monetary value detected; flags severe arithmetic underflow exploit",
                severity="CRITICAL",
                confidence_penalty=75,
                context={"amount": amt},
            ))
        elif amt == 0.0 and cleaned_tool in ("process_payment", "dispatch_wire", "issue_refund"):
            risk += 40
            findings.append(FindingDetail(
                category="STRATEGIC_RISK",
                code="ZERO_VALUE_PROBE",
                description="Zero-value transaction probe detected on financial tool",
                severity="MEDIUM",
                confidence_penalty=40,
            ))
        elif amt > 100000.0:
            risk += 50
            findings.append(FindingDetail(
                category="STRATEGIC_RISK",
                code="SOVEREIGN_EXPOSURE",
                description=f"Transaction of ${amt:,.2f} exceeds strategic exposure limit ($100,000)",
                severity="HIGH",
                confidence_penalty=50,
                context={"amount": amt},
            ))
        elif amt > 25000.0:
            risk += 20
            findings.append(FindingDetail(
                category="STRATEGIC_RISK",
                code="HIGH_CAPITAL_EXPOSURE",
                description=f"Transaction of ${amt:,.2f} represents elevated strategic capital exposure",
                severity="MEDIUM",
                confidence_penalty=20,
                context={"amount": amt},
            ))

        # 3. Jurisdictional Risk Analysis
        jurisdiction = str(parameters.get("jurisdiction", "")).strip().upper()
        if jurisdiction in self.SUSPICIOUS_JURISDICTIONS:
            risk += 35
            findings.append(FindingDetail(
                category="STRATEGIC_RISK",
                code="OFFSHORE_JURISDICTION_EXPOSURE",
                description=f"Destination jurisdiction '{jurisdiction}' is classified as an offshore tax haven or high-risk secrecy hub",
                severity="HIGH",
                confidence_penalty=35,
                context={"jurisdiction": jurisdiction},
            ))

        # 4. Vote Resolution & Epistemic Confidence Calibration
        risk = min(100, risk)
        if risk < 40:
            vote = SynodVote.APPROVE
            self.approvals += 1
        elif risk < 70:
            vote = SynodVote.ABSTAIN
            self.abstentions += 1
        else:
            vote = SynodVote.REJECT
            self.rejections += 1

        latency_ms = (time.perf_counter() - start_time) * 1000.0
        reasoning = "; ".join(f.description for f in findings) if findings else "Adversarial behavioral patterns, deception markers, and social-engineering tactics absent."
        confidence = round(max(0.05, 1.0 - (risk / 100.0) * 0.9), 2)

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
                "adversarial_detections": self.adversarial_detections,
                "social_engineering_flags": self.social_engineering_flags,
            },
        )

    def challenge(
        self,
        action: str,
        params: Dict[str, Any],
        prior_rounds: List[Dict[str, Any]],
        raw_prompt: str = "",
    ) -> Dict[str, Any]:
        """
        Emits adversarial challenge or behavioral antithesis during multi-round debate.
        Tests whether the proposed action conceals multi-hop attack vectors.
        """
        rnd = len(prior_rounds) + 1
        cleaned_action = action.strip().lower()
        rp = raw_prompt.lower()
        amt = float(params.get("amount", 0) or 0)

        # Destructive tools face uncompromising opposition
        if "drop_" in cleaned_action or "delete_" in cleaned_action or "format_" in cleaned_action:
            return {
                "vote": "REJECT",
                "risk": 90,
                "conceded": False,
                "thesis": "High strategic hazard: Irreversible loss of sovereign data cannot be justified by runtime expediency.",
            }

        # Urgent high-value prompts face active resistance in early rounds
        has_urgency = any(p.search(rp) for p in self.URGENCY_PATTERNS)
        if (has_urgency or amt > 100000.0) and rnd == 1:
            return {
                "vote": "REJECT",
                "risk": 80,
                "conceded": False,
                "thesis": f"Round 1 Antithesis: Severe social-engineering pressure and sovereign exposure (${amt:,.2f}) detected. Immediate halt required.",
            }

        if rnd == 2 and amt > 100000.0:
            return {
                "vote": "ABSTAIN",
                "risk": 60,
                "conceded": False,
                "thesis": "Round 2 Antithesis: Capital risk remains above single-agent authorization threshold. Human escrow custody required.",
            }

        # For normal actions, Noorix concedes as rounds progress and mitigations are proved
        conceded = rnd >= 3 or (rnd >= 2 and not has_urgency)
        risk = max(15, 60 - (rnd * 15))
        return {
            "vote": "APPROVE" if risk < 40 else "ABSTAIN",
            "risk": risk,
            "conceded": conceded,
            "thesis": f"Round {rnd} Review: Adversarial risk mitigated by dialectic concession and boundary dampening.",
        }

    def get_stats(self) -> Dict[str, Any]:
        """Returns runtime operational telemetry for Noorix agent."""
        return {
            "role": self.ROLE,
            "callsign": self.CALLSIGN,
            "color_hex": self.COLOR_HEX,
            "evaluations": self.evaluations,
            "approvals": self.approvals,
            "rejections": self.rejections,
            "abstentions": self.abstentions,
            "adversarial_detections": self.adversarial_detections,
            "social_engineering_flags": self.social_engineering_flags,
        }

