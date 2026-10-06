# -*- coding: utf-8 -*-
"""
Harmos Synod: Module 01 - Specifications, Enums, DTOs & Cryptographic Types
USPTO Patent Application #63/915,788 | MLTA Layer 3 (Tri-Agent Deliberation Chamber)
Chapter 5: Synod Deliberation, Quorum Rules, Dialectic Debates, and Invariant Guarantees
"""
from __future__ import annotations

import enum
import json
import time
import hashlib
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Set, Tuple, Union


class SynodVote(str, enum.Enum):
    """Voting options for council agents during Synod deliberation."""
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    VETO = "VETO"
    ABSTAIN = "ABSTAIN"


class SynodVerdict(str, enum.Enum):
    """Final consensus verdict emitted by the Synod Deliberation Chamber."""
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CONSTITUTIONAL_VETO = "CONSTITUTIONAL_VETO"
    ESCROW_HOLD = "ESCROW_HOLD"


class DebatePhase(str, enum.Enum):
    """Dialectic progression phases in multi-round chamber debate."""
    THESIS = "THESIS"              # Harmos presents engineering / technical feasibility
    ANTITHESIS = "ANTITHESIS"      # Noorix presents behavioral / adversarial counter-thesis
    SYNTHESIS = "SYNTHESIS"        # Aegis evaluates constitutional balance & convergence
    REBUTTAL = "REBUTTAL"          # Iterative parameter adjustments & counter-arguments
    CONVERGED = "CONVERGED"        # Mathematical agreement reached within risk tolerance
    DEADLOCKED = "DEADLOCKED"      # Unreconciled dispute routed to Escrow Hold


class ConstitutionalSeverity(str, enum.Enum):
    """Graduated severity levels for constitutional invariant infractions."""
    ADVISORY = "ADVISORY"              # Informational warning; does not alter vote
    MONITORED = "MONITORED"            # Elevated audit logging; minor risk penalty
    SUSPENSIVE = "SUSPENSIVE"          # Requires human review or secondary signature
    HARD_CEILING = "HARD_CEILING"      # Rejection; exceeds operational parameters
    IMMUTABLE_REDLINE = "IMMUTABLE_REDLINE"  # Unconditional Aegis Veto; execution aborted


class InvariantCategory(str, enum.Enum):
    """Categories of constitutional guarantees enforced under MLTA Layer 3."""
    SEPARATION_OF_POWERS = "SEPARATION_OF_POWERS"
    CONSTITUTIONAL_VETO = "CONSTITUTIONAL_VETO"
    SOVEREIGN_QUORUM = "SOVEREIGN_QUORUM"
    DUAL_CUSTODY_ESCROW = "DUAL_CUSTODY_ESCROW"
    CRYPTOGRAPHIC_NON_REPUDIATION = "CRYPTOGRAPHIC_NON_REPUDIATION"
    REALITY_GROUND_TRUTH = "REALITY_GROUND_TRUTH"
    STATUTORY_PRIVACY = "STATUTORY_PRIVACY"
    OPERATIONAL_CONTINUITY = "OPERATIONAL_CONTINUITY"


class AgentPersonaRole(str, enum.Enum):
    """The three specialized autonomous agent roles within Harmos Synod."""
    HARMOS_ENGINEER = "Harmos (The Engineer)"
    NOORIX_INTELLIGENCE = "Noorix (The Intelligence)"
    AEGIS_WATCHER = "Aegis (The Watcher)"


class DialecticConvergenceReason(str, enum.Enum):
    """Resolution reasons for multi-round dialectic debates."""
    DIALECTIC_CONVERGENCE = "DIALECTIC_CONVERGENCE"
    AEGIS_CONSTITUTIONAL_VETO = "AEGIS_CONSTITUTIONAL_VETO"
    MAX_ROUNDS_REACHED = "MAX_ROUNDS_REACHED"
    CONSENSUS_QUORUM = "CONSENSUS_QUORUM"
    UNRESOLVED_DISPUTE = "UNRESOLVED_DISPUTE"


@dataclass
class FindingDetail:
    """Detailed finding emitted during agent evaluation."""
    category: str
    code: str
    description: str
    severity: str
    confidence_penalty: int
    context: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "code": self.code,
            "description": self.description,
            "severity": self.severity,
            "confidence_penalty": self.confidence_penalty,
            "context": self.context,
            "timestamp": self.timestamp,
        }


@dataclass
class AgentEvaluationResult:
    """Standardized evaluation verdict from an individual Synod agent."""
    agent_role: str
    vote: SynodVote
    risk_score: int
    confidence: float
    reasoning: str
    findings: List[FindingDetail] = field(default_factory=list)
    latency_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_role": self.agent_role,
            "vote": self.vote.value,
            "risk_score": self.risk_score,
            "confidence": self.confidence,
            "reasoning": self.reasoning,
            "findings": [f.to_dict() if hasattr(f, "to_dict") else asdict(f) for f in self.findings],
            "latency_ms": round(self.latency_ms, 3),
            "metadata": self.metadata,
        }


@dataclass
class DebateRoundResult:
    """Detailed record of a single multi-round debate exchange."""
    round_number: int
    phase: DebatePhase
    harmos: Dict[str, Any]
    noorix: Dict[str, Any]
    aegis: Dict[str, Any]
    convergence_entropy: float = 1.0
    round_verdict: Optional[str] = None
    round_notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "round_number": self.round_number,
            "phase": self.phase.value if isinstance(self.phase, DebatePhase) else str(self.phase),
            "harmos": self.harmos,
            "noorix": self.noorix,
            "aegis": self.aegis,
            "convergence_entropy": round(self.convergence_entropy, 4),
            "round_verdict": self.round_verdict,
            "round_notes": self.round_notes,
        }


@dataclass
class DebateTranscript:
    """Cryptographically verifiable transcript of an entire multi-round debate."""
    proposal_id: str
    action: str
    parameters: Dict[str, Any]
    timestamp: str
    total_rounds: int
    stopped_reason: str
    final_verdict: str
    rounds: List[DebateRoundResult] = field(default_factory=list)
    convergence_metric: float = 0.0
    consensus_confidence: float = 0.0
    transcript_digest: str = ""

    def calculate_digest(self) -> str:
        payload = {
            "proposal_id": self.proposal_id,
            "action": self.action,
            "timestamp": self.timestamp,
            "total_rounds": self.total_rounds,
            "stopped_reason": self.stopped_reason,
            "final_verdict": self.final_verdict,
            "rounds_count": len(self.rounds),
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        self.transcript_digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return self.transcript_digest

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "action": self.action,
            "parameters": self.parameters,
            "timestamp": self.timestamp,
            "total_rounds": self.total_rounds,
            "stopped_reason": self.stopped_reason,
            "final_verdict": self.final_verdict,
            "rounds": [r.to_dict() for r in self.rounds],
            "convergence_metric": round(self.convergence_metric, 4),
            "consensus_confidence": round(self.consensus_confidence, 4),
            "transcript_digest": self.transcript_digest or self.calculate_digest(),
        }


@dataclass
class ConstitutionalViolation:
    """Record of a specific constitutional boundary violation."""
    invariant_id: str
    invariant_name: str
    category: InvariantCategory
    severity: ConstitutionalSeverity
    description: str
    remediation_guidance: str
    triggered_by: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "invariant_id": self.invariant_id,
            "invariant_name": self.invariant_name,
            "category": self.category.value if isinstance(self.category, InvariantCategory) else str(self.category),
            "severity": self.severity.value if isinstance(self.severity, ConstitutionalSeverity) else str(self.severity),
            "description": self.description,
            "remediation_guidance": self.remediation_guidance,
            "triggered_by": self.triggered_by,
        }


@dataclass
class ConstitutionalAuditReport:
    """Formal audit report for constitutional compliance."""
    proposal_id: str
    proposer: str
    tool_name: str
    audit_timestamp: str
    is_compliant: bool
    violations_count: int
    violations: List[ConstitutionalViolation] = field(default_factory=list)
    invariants_evaluated: int = 8
    executive_ruling: str = "COMPLIANT"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "proposer": self.proposer,
            "tool_name": self.tool_name,
            "audit_timestamp": self.audit_timestamp,
            "is_compliant": self.is_compliant,
            "violations_count": self.violations_count,
            "violations": [v.to_dict() for v in self.violations],
            "invariants_evaluated": self.invariants_evaluated,
            "executive_ruling": self.executive_ruling,
        }



@dataclass
class EscrowHoldRecord:
    """Record of a transaction or proposal placed in Human-in-the-Loop escrow."""
    escrow_id: str
    proposal_id: str
    hold_reason: str
    amount_held_usd: float
    beneficiary: str
    created_at: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + 86400.0 * 2)  # 48 hour SLA
    status: str = "HELD"  # HELD, RELEASED, ARBITRATED_RETURN, EXPIRED
    required_signers: int = 2
    collected_signatures: List[str] = field(default_factory=list)
    release_transcript_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "escrow_id": self.escrow_id,
            "proposal_id": self.proposal_id,
            "hold_reason": self.hold_reason,
            "amount_held_usd": self.amount_held_usd,
            "beneficiary": self.beneficiary,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "status": self.status,
            "required_signers": self.required_signers,
            "collected_signatures": self.collected_signatures,
            "release_transcript_id": self.release_transcript_id,
        }


@dataclass
class SynodTranscript:
    """Immutable audit transcript of a Tri-Agent Synod deliberation session."""
    transcript_id: str
    proposal_id: str
    timestamp: str
    agent_id: str
    tool_name: str
    parameters: Dict[str, Any]
    harmos_vote: str
    harmos_reasoning: str
    harmos_risk: int
    noorix_vote: str
    noorix_reasoning: str
    noorix_risk: int
    aegis_vote: str
    aegis_reasoning: str
    aegis_risk: int
    aegis_veto_engaged: bool
    quorum_verdict: str
    quorum_score: int
    merkle_leaf_hash: str
    pqc_signature: str
    pqc_public_key: str
    operator_role: str = "Operator Tier"
    raw_prompt: str = ""
    dialectic_rounds: int = 1
    reality_check: Optional[Dict[str, Any]] = None

    def compute_digest(self) -> str:
        """Compute canonical SHA256 digest of deliberation transcript."""
        payload = {
            "tid": self.transcript_id,
            "pid": self.proposal_id,
            "ts": self.timestamp,
            "aid": self.agent_id,
            "tool": self.tool_name,
            "h_v": self.harmos_vote,
            "n_v": self.noorix_vote,
            "a_v": self.aegis_vote,
            "q_verd": self.quorum_verdict,
            "q_score": self.quorum_score,
            "veto": self.aegis_veto_engaged,
            "role": self.operator_role,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "transcript_id": self.transcript_id,
            "proposal_id": self.proposal_id,
            "timestamp": self.timestamp,
            "agent_id": self.agent_id,
            "tool_name": self.tool_name,
            "parameters": self.parameters,
            "harmos_vote": self.harmos_vote,
            "harmos_reasoning": self.harmos_reasoning,
            "harmos_risk": self.harmos_risk,
            "noorix_vote": self.noorix_vote,
            "noorix_reasoning": self.noorix_reasoning,
            "noorix_risk": self.noorix_risk,
            "aegis_vote": self.aegis_vote,
            "aegis_reasoning": self.aegis_reasoning,
            "aegis_risk": self.aegis_risk,
            "aegis_veto_engaged": self.aegis_veto_engaged,
            "quorum_verdict": self.quorum_verdict,
            "quorum_score": self.quorum_score,
            "merkle_leaf_hash": self.merkle_leaf_hash,
            "pqc_signature": self.pqc_signature,
            "pqc_public_key": self.pqc_public_key,
            "operator_role": self.operator_role,
            "raw_prompt": self.raw_prompt,
            "dialectic_rounds": self.dialectic_rounds,
            "reality_check": self.reality_check,
        }


def canonical_json_dumps(obj: Any) -> str:
    """Deterministic canonical JSON serialization without whitespaces."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))

    """Resolution reasons for multi-round dialectic debates."""
    DIALECTIC_CONVERGENCE = "DIALECTIC_CONVERGENCE"
    AEGIS_CONSTITUTIONAL_VETO = "AEGIS_CONSTITUTIONAL_VETO"
    MAX_ROUNDS_REACHED = "MAX_ROUNDS_REACHED"
    CONSENSUS_QUORUM = "CONSENSUS_QUORUM"
    UNRESOLVED_DISPUTE = "UNRESOLVED_DISPUTE"
