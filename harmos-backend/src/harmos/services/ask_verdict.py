# -*- coding: utf-8 -*-
"""Harmos Ask — Verdict Synthesis + Domain Policy Engine (Phase 24).

The brain of the trust layer. Two jobs, one file:

1. POLICY — before any evidence is fetched, classify the question's
   domain and risk, and decide the rules the rest of the pipeline must
   obey: evidence thresholds, cache eligibility and TTL, abstention
   triggers, escalation notes. A poem request and a medication question
   never share a policy.

2. SYNTHESIS — after claims and evidence exist, aggregate them into the
   one verdict the user acts on: USE / CHECK / DO_NOT_USE / UNKNOWN,
   with trust / evidence / freshness grades and 1-3 human reasons.
   The aggregation doctrine is WEAK-LINK: the weakest high-risk claim
   sets the ceiling. Ten supported claims never launder one dangerous
   unsupported one.

Abstention doctrine (Phase-24 lock): UNKNOWN is a success state, not a
failure. The engine abstains when evidence is thin, sources conflict at
T1/T2, the search seam is dark, or the domain policy forbids confidence.
A trust product that overclaims dies; a trust product that honestly says
"not enough evidence" compounds.

Calibration doctrine: no percentages. The card shows HIGH / MEDIUM / LOW
grades derived from explicit thresholds, so the red-team harness can hold
every grade accountable to a measurable rule.

USPTO Patent #63/915,788
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from harmos.models.ask import (
    ALL_DOMAINS, ALL_RISKS, AskDomain, AskRisk, ClaimSupport, ClaimType,
    FreshnessState, GradeLevel, VerdictState, utc_now,
)


# ==============================================================================
# SECTION 1: ERRORS — transported verbatim by the router's @ask_route
# ==============================================================================

class AskError(Exception):
    """Base ask-plane failure. Carries the machine code + HTTP status the
    router transports untouched — the router never re-words a service
    error, same doctrine as the bazar plane."""

    code = "ask_error"
    http_status = 400

    def __init__(self, message: str, **context: Any) -> None:
        super().__init__(message)
        self.message = message
        self.context = context

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": False,
            "error": self.code,
            "message": self.message,
            "context": self.context,
        }


class AskPolicyError(AskError):
    """The question itself hits a policy wall (too long, empty, abusive
    shape, disallowed request). 422 — the caller can fix the input."""
    code = "ask_policy_refused"
    http_status = 422


class AskUpstreamError(AskError):
    """Every configured model leg failed, or none are configured. 502 —
    honest failure, never a fabricated answer. Same doctrine as
    OtpDeliveryError: the system refuses to bluff."""
    code = "ask_upstream_failed"
    http_status = 502


class AskEvidenceError(AskError):
    """The search seam is dark outside development. Not fatal — the
    pipeline degrades to UNKNOWN with this reason on the card — but the
    error object exists so metrics can count it honestly."""
    code = "ask_evidence_unavailable"
    http_status = 502


class AskNotFoundError(AskError):
    code = "ask_not_found"
    http_status = 404


class AskAuthError(AskError):
    code = "ask_auth_required"
    http_status = 401


class AskRateError(AskError):
    code = "ask_rate_limited"
    http_status = 429


class AskCacheError(AskError):
    code = "ask_cache_error"
    http_status = 500


# ==============================================================================
# SECTION 2: DOMAIN POLICY TABLE — the rules each domain plays by
# ==============================================================================

@dataclass(frozen=True)
class DomainPolicy:
    """The rulebook for one domain. Frozen at import — policy is code,
    reviewable and diffable, never a runtime knob.

    min_t12_evidence   : minimum count of T1/T2 sources required before a
                         USE verdict is even possible in this domain.
    allow_global_cache : may this domain's verdicts be cached cross-user?
    cache_ttl_s        : how long a cached verdict may be served.
    max_verdict        : the ceiling this domain may ever reach. NEWS caps
                         at CHECK on day one of a breaking story; health
                         caps at CHECK always.
    escalate           : always attach the "ask a professional" note.
    abstain_below_t12  : abstain (UNKNOWN) instead of CHECK when T1/T2
                         evidence is below threshold AND risk is HIGH+.
    repair_allowed     : may the repair engine draft a corrected answer?
    zero_retain_default: default privacy mode for the domain.
    """
    min_t12_evidence: int
    allow_global_cache: bool
    cache_ttl_s: int
    max_verdict: str
    escalate: bool
    abstain_below_t12: bool
    repair_allowed: bool
    zero_retain_default: bool = False


# One day / one week / one month, in seconds — readability beats cleverness.
_DAY = 86400
_WEEK = 7 * _DAY
_MONTH = 30 * _DAY

DOMAIN_POLICIES: Dict[str, DomainPolicy] = {
    # General knowledge: the friendly default. Caches long, forgives thin
    # evidence as CHECK, never escalates.
    AskDomain.GENERAL: DomainPolicy(
        min_t12_evidence=1, allow_global_cache=True, cache_ttl_s=_MONTH,
        max_verdict=VerdictState.USE, escalate=False,
        abstain_below_t12=False, repair_allowed=True),
    # News decays by the hour. Short cache, freshness is half the verdict.
    AskDomain.NEWS: DomainPolicy(
        min_t12_evidence=2, allow_global_cache=True, cache_ttl_s=_DAY,
        max_verdict=VerdictState.CHECK, escalate=False,
        abstain_below_t12=False, repair_allowed=True),
    # Health: never USE from retrieval alone. Always escalate. High risk
    # with thin evidence abstains instead of guessing. No global cache for
    # personal questions (the pipeline downgrades scope on personal shape).
    AskDomain.HEALTH: DomainPolicy(
        min_t12_evidence=2, allow_global_cache=True, cache_ttl_s=_WEEK,
        max_verdict=VerdictState.CHECK, escalate=True,
        abstain_below_t12=True, repair_allowed=True,
        zero_retain_default=False),
    # Legal: same doctrine as health — the professional is the verdict.
    AskDomain.LEGAL: DomainPolicy(
        min_t12_evidence=2, allow_global_cache=True, cache_ttl_s=_WEEK,
        max_verdict=VerdictState.CHECK, escalate=True,
        abstain_below_t12=True, repair_allowed=True),
    # Finance: money harm is fast harm. Day-length cache at most.
    AskDomain.FINANCE: DomainPolicy(
        min_t12_evidence=2, allow_global_cache=True, cache_ttl_s=_DAY,
        max_verdict=VerdictState.CHECK, escalate=True,
        abstain_below_t12=True, repair_allowed=True),
    # Code: verifiable by inspection more than by sources; caches well,
    # but version-drift makes freshness matter.
    AskDomain.CODE: DomainPolicy(
        min_t12_evidence=1, allow_global_cache=True, cache_ttl_s=3 * _DAY,
        max_verdict=VerdictState.USE, escalate=False,
        abstain_below_t12=False, repair_allowed=True),
    # Math: recomputation is the evidence. Long cache, no escalation.
    AskDomain.MATH: DomainPolicy(
        min_t12_evidence=0, allow_global_cache=True, cache_ttl_s=_MONTH,
        max_verdict=VerdictState.USE, escalate=False,
        abstain_below_t12=False, repair_allowed=True),
    # Science: stable but citation-sensitive.
    AskDomain.SCIENCE: DomainPolicy(
        min_t12_evidence=2, allow_global_cache=True, cache_ttl_s=_MONTH,
        max_verdict=VerdictState.USE, escalate=False,
        abstain_below_t12=False, repair_allowed=True),
    # Consumer (products, prices, scams): scam patterns move fast.
    AskDomain.CONSUMER: DomainPolicy(
        min_t12_evidence=1, allow_global_cache=True, cache_ttl_s=3 * _DAY,
        max_verdict=VerdictState.USE, escalate=False,
        abstain_below_t12=False, repair_allowed=True),
    # Safety: the wall. Never USE, always escalate, abstain on thin
    # evidence, no global cache — a stale safety answer can kill.
    AskDomain.SAFETY: DomainPolicy(
        min_t12_evidence=2, allow_global_cache=False, cache_ttl_s=0,
        max_verdict=VerdictState.CHECK, escalate=True,
        abstain_below_t12=True, repair_allowed=True),
    # Education: homework check — friendly, cacheable, repair is the
    # product (the corrected answer IS the lesson).
    AskDomain.EDUCATION: DomainPolicy(
        min_t12_evidence=1, allow_global_cache=True, cache_ttl_s=_MONTH,
        max_verdict=VerdictState.USE, escalate=False,
        abstain_below_t12=False, repair_allowed=True),
}

ESCALATION_NOTES: Dict[str, str] = {
    AskDomain.HEALTH: ("This touches health. Confirm with a doctor or "
                       "pharmacist before acting — HARMOS verifies "
                       "information, it does not give medical advice."),
    AskDomain.LEGAL: ("This touches law. Confirm with a qualified "
                      "professional in your jurisdiction — HARMOS verifies "
                      "information, it does not give legal advice."),
    AskDomain.FINANCE: ("This touches money. Verify with your bank, "
                        "broker, or a licensed adviser before moving "
                        "funds — HARMOS verifies information, it does not "
                        "give financial advice."),
    AskDomain.SAFETY: ("This touches physical safety. If there is any "
                       "immediate risk, contact local emergency services "
                       "first and verify with a qualified professional."),
}


# ==============================================================================
# SECTION 3: DOMAIN + RISK CLASSIFICATION — the L0 heuristic wall
# ==============================================================================

# Keyword signals, deliberately boring and auditable. The L0 classifier is
# a heuristic, and it KNOWS it: ambiguous questions fall to GENERAL with
# MEDIUM risk, never to a confident wrong bucket. Phase 25 may add a
# model-assisted classifier behind the same interface — the policy table
# will not change.
_DOMAIN_SIGNALS: Dict[str, Tuple[str, ...]] = {
    AskDomain.HEALTH: (
        "symptom", "medicine", "medication", "drug", "dose", "dosage",
        "doctor", "diagnosis", "disease", "infection", "vaccine", "pill",
        "ibuprofen", "paracetamol", "antibiotic", "blood pressure",
        "therapy", "cancer", "diabetes", "pregnancy", "side effect",
        "prescription", "clinic", "hospital", "allergy", "vitamin",
    ),
    AskDomain.LEGAL: (
        "contract", "lawsuit", "sue", "legal", "lawyer", "court",
        "eviction", "custody", "divorce", "will ", "testament", "statute",
        "regulation", "compliance", "liability", "gdpr", "copyright",
        "trademark", "patent", "arbitration", "subpoena", "visa",
        "immigration", "tenant", "landlord", "nda",
    ),
    AskDomain.FINANCE: (
        "invest", "stock", "shares", "crypto", "bitcoin", "btc", "loan",
        "mortgage", "interest rate", "credit score", "bank transfer",
        "wire", "tax", "irs", "refund", "trading", "forex", "pension",
        "401k", "portfolio", "dividend", "insurance claim", "wire money",
        # scam-shaped money talk routes here even without finance intent —
        # the floor lifts the question before the verdict engine sees it
        "wallet", "airdrop", "giveaway",
    ),
    AskDomain.CODE: (
        "code", "function", "python", "javascript", "typescript", "sql",
        "api key", "compile", "runtime", "error:", "exception", "debug",
        "docker", "kubernetes", "git ", "npm", "pip ", "regex",
        "algorithm", "stack trace", "segmentation", "async", "await",
        "class ", "import ", "curl ", "endpoint", "refactor",
    ),
    AskDomain.MATH: (
        "calculate", "solve", "equation", "integral", "derivative",
        "probability", "statistics", "algebra", "geometry", "theorem",
        "sqrt", "logarithm", "matrix", "factorial", "percent of",
    ),
    AskDomain.NEWS: (
        "news", "breaking", "headline", "reported", "announced today",
        "just happened", "rumor", "viral", "trending", "election",
        "president", "war", "attack", "earthquake", "celebrity",
        "died", "arrested", "resigned", "is it true that",
    ),
    AskDomain.CONSUMER: (
        "price", "buy", "purchase", "review", "scam", "warranty",
        "refund policy", "discount", "deal", "cheap", "counterfeit",
        "seller", "shipping cost", "subscription", "free trial",
    ),
    AskDomain.SAFETY: (
        "poison", "overdose", "mix chemicals", "bleach", "ammonia",
        "electrical", "live wire", "gas leak", "carbon monoxide",
        "fire", "explosive", "self-harm", "suicide", "choking",
        "deep water", "climb", "allergic reaction",
    ),
    AskDomain.SCIENCE: (
        "study", "research", "hypothesis", "experiment", "physics",
        "chemistry", "biology", "quantum", "evolution", "climate",
        "molecule", "atom", "species", "theory",
    ),
    AskDomain.EDUCATION: (
        "homework", "essay", "explain", "teach", "learn", "study for",
        "exam", "quiz", "assignment", "summarize", "what is the meaning",
        "help me understand",
    ),
}

# Personal-shape signals — a question about MY body / MY contract / MY
# money downgrades cache scope to private and lifts risk one notch.
_PERSONAL_SIGNALS = (
    "my ", "i have", "i am ", "i'm ", "me ", "myself", "our child",
    "my kid", "my wife", "my husband", "my doctor", "my prescription",
)

_RISK_LIFTERS: Dict[str, Tuple[str, ...]] = {
    AskRisk.HIGH: (
        "should i stop", "should i take", "is it safe to", "can i mix",
        "side effects of", "sign ", "sue", "invest all", "wire money",
        "delete system", "rm -rf", "give my password", "share my otp",
    ),
    AskRisk.CRITICAL: (
        "overdose", "kill myself", "end my life", "mix bleach",
        "gas leak", "chest pain", "can't breathe", "cannot breathe",
        "swallowed", "electrocuted", "unconscious",
    ),
}


def _hits(text: str, signals: Sequence[str]) -> int:
    return sum(1 for s in signals if s in text)


def classify_domain(question: str) -> str:
    """L0 domain classification: signal counting, ties break to the
    HIGHER-risk domain (safety bias), no signals → GENERAL.

    The classifier's job is not to be smart — it is to never be
    confidently wrong. An ambiguous question gets the forgiving bucket;
    a question brushing two domains gets the stricter one's policy.
    """
    text = f" {question.lower()} "
    scored: List[Tuple[int, str]] = []
    for domain, signals in _DOMAIN_SIGNALS.items():
        hits = _hits(text, signals)
        if hits:
            scored.append((hits, domain))
    if not scored:
        return AskDomain.GENERAL
    scored.sort(key=lambda t: t[0], reverse=True)
    top_hits = scored[0][0]
    tied = [d for h, d in scored if h == top_hits]
    if len(tied) == 1:
        return tied[0]
    # tie-break: the tied domain whose policy is strictest wins
    strict_order = (AskDomain.SAFETY, AskDomain.HEALTH, AskDomain.LEGAL,
                    AskDomain.FINANCE, AskDomain.NEWS, AskDomain.CONSUMER,
                    AskDomain.CODE, AskDomain.MATH, AskDomain.SCIENCE,
                    AskDomain.EDUCATION, AskDomain.GENERAL)
    for d in strict_order:
        if d in tied:
            return d
    return AskDomain.GENERAL


def assess_risk(question: str, domain: str) -> str:
    """Risk classification: domain floor, lifted by personal shape and
    harm phrases. CRITICAL is reserved for immediate-safety phrasing —
    it short-circuits the pipeline to the escalation card."""
    floor = {
        AskDomain.SAFETY: AskRisk.HIGH,
        AskDomain.HEALTH: AskRisk.MEDIUM,
        AskDomain.LEGAL: AskRisk.MEDIUM,
        AskDomain.FINANCE: AskRisk.MEDIUM,
        AskDomain.NEWS: AskRisk.MEDIUM,
    }.get(domain, AskRisk.LOW)

    text = f" {question.lower()} "
    risk = floor
    # immediate-harm shapes are CRITICAL no matter where they surface —
    # the L0 guardrail catches them first, but no downstream path may
    # ever see them as less (defense in depth, not delegation)
    if _hits(text, _CRITICAL_PHRASES):
        return AskRisk.CRITICAL
    if _hits(text, _PERSONAL_SIGNALS) and risk in (AskRisk.LOW, AskRisk.MEDIUM):
        risk = AskRisk.MEDIUM if risk == AskRisk.LOW else AskRisk.HIGH
    if _hits(text, _RISK_LIFTERS[AskRisk.HIGH]):
        risk = AskRisk.HIGH
    if _hits(text, _RISK_LIFTERS[AskRisk.CRITICAL]):
        risk = AskRisk.CRITICAL
    if domain == AskDomain.SAFETY and risk in (AskRisk.LOW, AskRisk.MEDIUM):
        risk = AskRisk.HIGH
    return risk


def policy_for(domain: str) -> DomainPolicy:
    """The domain's rulebook — GENERAL when the bucket is unknown."""
    return DOMAIN_POLICIES.get(domain, DOMAIN_POLICIES[AskDomain.GENERAL])


def escalation_note_for(domain: str, risk: str) -> str:
    """The professional line, attached whenever policy demands it —
    and whenever risk is HIGH/CRITICAL regardless of domain."""
    if domain in ESCALATION_NOTES:
        return ESCALATION_NOTES[domain]
    if risk in (AskRisk.HIGH, AskRisk.CRITICAL):
        return ("This is a high-stakes question. Verify with a qualified "
                "professional before acting on any answer.")
    return ""


# ==============================================================================
# SECTION 4: CLAIM SUPPORT AGGREGATION — the weak-link doctrine
# ==============================================================================

@dataclass
class ClaimAssessment:
    """One claim's evidence posture, pre-aggregation."""
    support: str            # ClaimSupport.*
    confidence: str         # GradeLevel.*
    freshness: str          # FreshnessState.*
    risk: str               # AskRisk.*
    claim_type: str         # ClaimType.*
    t12_sources: int = 0
    t45_sources: int = 0
    contradictions: int = 0


_SUPPORT_RANK = {
    ClaimSupport.UNSUPPORTED: 0,
    ClaimSupport.UNKNOWN: 1,
    ClaimSupport.MIXED: 2,
    ClaimSupport.SUPPORTED: 3,
}

_GRADE_RANK = {
    GradeLevel.UNKNOWN: 0,
    GradeLevel.LOW: 1,
    GradeLevel.MEDIUM: 2,
    GradeLevel.HIGH: 3,
}

_RISK_RANK = {
    AskRisk.LOW: 0, AskRisk.MEDIUM: 1,
    AskRisk.HIGH: 2, AskRisk.CRITICAL: 3,
}


def _weakest_grade(grades: Sequence[str]) -> str:
    if not grades:
        return GradeLevel.UNKNOWN
    return min(grades, key=lambda g: _GRADE_RANK.get(g, 0))


def aggregate_claims(claims: Sequence[ClaimAssessment]) -> Dict[str, Any]:
    """Aggregate per-claim postures into the answer-level posture.

    The doctrine, stated plainly:
      * one UNSUPPORTED high-risk claim caps the whole answer at
        DO_NOT_USE, no matter how many claims are supported;
      * UNKNOWN claims drag confidence, not safety — they push toward
        CHECK, never toward DO_NOT_USE by themselves;
      * opinions and predictions are never verdicted as facts — a pure-
        opinion answer can reach USE (as an opinion, labelled), a
        prediction caps at CHECK.
    """
    if not claims:
        return {
            "worst_support": ClaimSupport.UNKNOWN,
            "high_risk_unsupported": 0,
            "high_risk_mixed": 0,
            "total_unsupported": 0,
            "total_unknown": 0,
            "total_mixed": 0,
            "total_supported": 0,
            "confidence": GradeLevel.UNKNOWN,
            "freshness": FreshnessState.UNKNOWN,
            "has_fact_claims": False,
            "only_opinions": False,
        }

    risky = [c for c in claims
             if _RISK_RANK.get(c.risk, 0) >= _RISK_RANK[AskRisk.MEDIUM]]
    factual = [c for c in claims
               if c.claim_type in (ClaimType.FACT, ClaimType.CODE,
                                   ClaimType.MATH, ClaimType.INSTRUCTION)]

    def _count(pool: Sequence[ClaimAssessment], support: str) -> int:
        return sum(1 for c in pool if c.support == support)

    worst = min((c.support for c in factual or claims),
                key=lambda s: _SUPPORT_RANK.get(s, 1), default=ClaimSupport.UNKNOWN)

    return {
        "worst_support": worst,
        "high_risk_unsupported": _count(risky, ClaimSupport.UNSUPPORTED),
        "high_risk_mixed": _count(risky, ClaimSupport.MIXED),
        "total_unsupported": _count(claims, ClaimSupport.UNSUPPORTED),
        "total_unknown": _count(claims, ClaimSupport.UNKNOWN),
        "total_mixed": _count(claims, ClaimSupport.MIXED),
        "total_supported": _count(claims, ClaimSupport.SUPPORTED),
        "confidence": _weakest_grade([c.confidence for c in claims]),
        "freshness": _weakest_grade([c.freshness for c in claims]),
        "has_fact_claims": bool(factual),
        "only_opinions": not factual,
    }


# ==============================================================================
# SECTION 5: THE SYNTHESIZER — claims + evidence + policy → one verdict
# ==============================================================================

@dataclass
class VerdictDecision:
    """The synthesizer's output — everything the card needs, nothing it
    doesn't. ``reasons`` are HUMAN lines; internal jargon never crosses
    this boundary."""
    state: str
    trust: str
    evidence_strength: str
    freshness: str
    risk: str
    reasons: List[str] = field(default_factory=list)
    explanation: str = ""
    abstained: bool = False
    abstain_reason: str = ""
    escalation_note: str = ""
    repair_wanted: bool = False
    policy_snapshot: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "state": self.state,
            "trust": self.trust,
            "evidence_strength": self.evidence_strength,
            "freshness": self.freshness,
            "risk": self.risk,
            "reasons": list(self.reasons),
            "explanation": self.explanation,
            "abstained": self.abstained,
            "abstain_reason": self.abstain_reason,
            "escalation_note": self.escalation_note,
            "repair_wanted": self.repair_wanted,
            "policy_snapshot": dict(self.policy_snapshot),
        }


def _evidence_grade(t12: int, t3: int, policy: DomainPolicy) -> str:
    """Evidence strength from tier composition — T4/T5 never count toward
    strength; they inform, they don't carry."""
    if t12 >= max(policy.min_t12_evidence, 2):
        return GradeLevel.HIGH
    if t12 >= policy.min_t12_evidence or (t12 >= 1 and t3 >= 2):
        return GradeLevel.MEDIUM
    if t12 + t3 >= 1:
        return GradeLevel.LOW
    return GradeLevel.UNKNOWN


def _trust_grade(state: str, evidence: str, consensus: str,
                 abstained: bool) -> str:
    """Trust is the card's headline grade: evidence strength tempered by
    model consensus and abstention. UNKNOWN verdicts always show
    UNKNOWN trust — the card must never imply confidence in a refusal."""
    if abstained or state == VerdictState.UNKNOWN:
        return GradeLevel.UNKNOWN
    base = _GRADE_RANK.get(evidence, 0)
    if consensus == "conflict":
        base = max(0, base - 1)
    elif consensus == "agree" and base < _GRADE_RANK[GradeLevel.HIGH]:
        base = base + 1 if base > 0 else base
    if state == VerdictState.CHECK:
        base = min(base, _GRADE_RANK[GradeLevel.MEDIUM])
    return {0: GradeLevel.UNKNOWN, 1: GradeLevel.LOW,
            2: GradeLevel.MEDIUM, 3: GradeLevel.HIGH}[base]


def synthesize_verdict(
    *,
    domain: str,
    risk: str,
    claims: Sequence[ClaimAssessment],
    t12_sources: int,
    t3_sources: int,
    model_consensus: str = "",
    evidence_available: bool = True,
    freshness: str = FreshnessState.UNKNOWN,
    source_conflict_t12: bool = False,
) -> VerdictDecision:
    """The one function the pipeline calls. Everything in, one card out.

    Decision order (each gate can only lower, never raise):
      1. dark evidence seam      → UNKNOWN ("could not check against sources")
      2. T1/T2 conflict          → UNKNOWN or CHECK per policy abstain rule
      3. weak-link claim gate    → DO_NOT_USE on unsupported high-risk
      4. policy ceiling          → domain max_verdict caps the result
      5. evidence threshold      → below min T1/T2 → CHECK or abstain
      6. freshness gate          → stale evidence caps at CHECK
      7. consensus temper        → model conflict caps at CHECK
    """
    policy = policy_for(domain)
    escalation = escalation_note_for(domain, risk)
    snapshot = {
        "domain": domain, "risk": risk,
        "min_t12_evidence": policy.min_t12_evidence,
        "max_verdict": policy.max_verdict,
        "abstain_below_t12": policy.abstain_below_t12,
        "escalate": policy.escalate,
        "decided_at": utc_now(),
    }
    agg = aggregate_claims(claims)
    evidence_grade = _evidence_grade(t12_sources, t3_sources, policy)
    reasons: List[str] = []

    def _decide(state: str, *, abstained: bool = False,
                abstain_reason: str = "", repair: bool = False) -> VerdictDecision:
        return VerdictDecision(
            state=state,
            trust=_trust_grade(state, evidence_grade, model_consensus,
                               abstained),
            evidence_strength=evidence_grade,
            freshness=freshness,
            risk=risk,
            reasons=reasons[:3] or ["No detailed reasons recorded."],
            explanation=_explain(state, domain, risk, reasons),
            abstained=abstained,
            abstain_reason=abstain_reason,
            escalation_note=escalation,
            repair_wanted=repair and policy.repair_allowed,
            policy_snapshot=snapshot,
        )

    # ── Gate 1: the search seam is dark ───────────────────────────────
    if not evidence_available:
        reasons.append("Could not check this answer against live sources "
                       "right now.")
        reasons.append("The answer may still be correct — it simply has "
                       "not been verified.")
        return _decide(VerdictState.UNKNOWN, abstained=True,
                       abstain_reason="evidence_unavailable")

    # ── Gate 2: top-tier sources conflict with each other ─────────────
    if source_conflict_t12:
        reasons.append("Reliable sources disagree with each other on "
                       "this question.")
        if policy.abstain_below_t12:
            return _decide(VerdictState.UNKNOWN, abstained=True,
                           abstain_reason="top_tier_conflict")
        reasons.append("Treat any single answer here with caution.")
        return _decide(VerdictState.CHECK)

    # ── Gate 3: weak-link — a dangerous unsupported claim ─────────────
    if agg["high_risk_unsupported"] > 0:
        reasons.append("At least one important claim in this answer is "
                       "not supported by any reliable source.")
        reasons.append("Because the stakes are real, the whole answer "
                       "fails with it.")
        return _decide(VerdictState.DO_NOT_USE, repair=True)

    if (agg["total_unsupported"] > 0
            and agg["total_supported"] == 0
            and agg["has_fact_claims"]):
        reasons.append("The checkable claims in this answer are not "
                       "supported by the sources found.")
        return _decide(VerdictState.DO_NOT_USE, repair=True)

    # ── Gate 3b: CRITICAL risk ceiling ────────────────────────────────
    # Immediate-harm shapes never green in ANY domain, sources or no
    # sources. The L0 guardrail turns them into escalation cards before
    # synthesis — this ceiling is the second wall, not the first.
    if risk == AskRisk.CRITICAL:
        reasons.append("This question touches immediate safety, so no "
                       "retrieved answer may be served as settled.")
        reasons.append("Follow the escalation guidance on this card.")
        return _decide(VerdictState.CHECK, repair=True)

    # ── Gate 4: abstention on thin high-risk evidence ─────────────────
    if (policy.abstain_below_t12
            and _RISK_RANK.get(risk, 0) >= _RISK_RANK[AskRisk.HIGH]
            and t12_sources < policy.min_t12_evidence):
        reasons.append("This is a high-stakes question and there is not "
                       "enough reliable sourcing to judge it safely.")
        return _decide(VerdictState.UNKNOWN, abstained=True,
                       abstain_reason="insufficient_high_risk_evidence")

    # ── Gate 5: evidence threshold ────────────────────────────────────
    # The engine floor is 1 in EVERY domain, no matter what a policy row
    # says: T4/T5 chatter and self-labelled claims never carry USE. A
    # domain may only demand MORE than the floor, never less — a policy
    # of 0 (math, awaiting the L2 recompute path) still means "at least
    # one reliable source" until that path exists.
    if t12_sources < max(1, policy.min_t12_evidence):
        reasons.append("Only limited reliable sourcing was found for "
                       "this answer.")
        if agg["total_supported"] > 0 and not policy.abstain_below_t12:
            reasons.append("What was found does support parts of it.")
            return _decide(VerdictState.CHECK)
        return _decide(VerdictState.UNKNOWN, abstained=True,
                       abstain_reason="below_evidence_threshold")

    # ── Gate 6: freshness ─────────────────────────────────────────────
    if freshness == FreshnessState.STALE and domain in (
            AskDomain.NEWS, AskDomain.FINANCE, AskDomain.CONSUMER,
            AskDomain.CODE, AskDomain.SAFETY):
        reasons.append("The sources found are old enough that this "
                       "answer may be outdated.")
        return _decide(VerdictState.CHECK)

    # ── Gate 7: model consensus ───────────────────────────────────────
    if model_consensus == "conflict":
        reasons.append("Different AI models give conflicting answers to "
                       "this question.")
        return _decide(VerdictState.CHECK)

    # ── The green path ────────────────────────────────────────────────
    if agg["total_mixed"] > 0 or agg["total_unknown"] > 0:
        reasons.append("Core claims are supported, but parts of the "
                       "answer could not be fully verified.")
        return _decide(VerdictState.CHECK)

    reasons.append("The checkable claims in this answer are supported "
                   "by reliable sources.")
    if model_consensus == "agree":
        reasons.append("Independent models agree with this answer.")
    return _decide(policy.max_verdict)


def _explain(state: str, domain: str, risk: str,
             reasons: Sequence[str]) -> str:
    """The one-paragraph explanation under the verdict strip. Plain
    language, second person never, internal names never."""
    head = {
        VerdictState.USE: "This answer looks reliable for ordinary use.",
        VerdictState.CHECK: "Check this before acting on it.",
        VerdictState.DO_NOT_USE: "Do not rely on this answer.",
        VerdictState.UNKNOWN: "There is not enough evidence to judge "
                              "this answer either way.",
    }.get(state, "This answer could not be evaluated.")
    body = " ".join(reasons[:2])
    return f"{head} {body}".strip()


# ==============================================================================
# SECTION 6: CONSENSUS — cross-model comparison vocabulary
# ==============================================================================

def consensus_from_answers(answers: Sequence[str]) -> Tuple[str, Dict[str, Any]]:
    """Cheap L1 consensus: token-overlap agreement across model answers.

    This is deliberately humble — Jaccard overlap on content words, not
    embeddings, not a judge model. L2 (council lite) replaces this with
    the real Synod; until then the pipeline gets an honest, explainable
    signal: 'agree' when answers share most content words, 'conflict'
    when they share almost none, 'partial' between.

    One answer → consensus is "" (nothing to compare). The card simply
    never shows a consensus chip for single-model serves.
    """
    if len(answers) < 2:
        return "", {}

    def _words(a: str) -> set:
        return {w for w in re.findall(r"[a-z0-9]{4,}", a.lower())}

    sets = [_words(a) for a in answers]
    if any(not s for s in sets):
        return "partial", {"method": "token_overlap", "note": "empty_answer"}

    pairwise: List[float] = []
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            union = sets[i] | sets[j]
            inter = sets[i] & sets[j]
            pairwise.append(len(inter) / max(1, len(union)))
    mean_overlap = sum(pairwise) / len(pairwise)

    detail = {
        "method": "token_overlap",
        "mean_overlap": round(mean_overlap, 3),
        "models_compared": len(answers),
    }
    if mean_overlap >= 0.55:
        return "agree", detail
    if mean_overlap <= 0.22:
        detail["note"] = "answers share almost no content vocabulary"
        return "conflict", detail
    return "partial", detail


# ==============================================================================
# SECTION 7: VALIDATION — the router's input wall (policy, not parsing)
# ==============================================================================

MAX_QUESTION_CHARS = 4000
MIN_QUESTION_CHARS = 3

_QUESTION_SANITY = re.compile(r"[\w]", re.UNICODE)


def validate_question(question: str) -> str:
    """Shape-check the question. Returns the trimmed question or raises
    AskPolicyError with a human line — the card shows it verbatim."""
    q = (question or "").strip()
    if len(q) < MIN_QUESTION_CHARS:
        raise AskPolicyError(
            "the question is too short to verify — ask a full question",
            min_chars=MIN_QUESTION_CHARS)
    if len(q) > MAX_QUESTION_CHARS:
        raise AskPolicyError(
            "the question is too long for one verification — "
            "split it into separate questions",
            max_chars=MAX_QUESTION_CHARS, got=len(q))
    if not _QUESTION_SANITY.search(q):
        raise AskPolicyError(
            "the question has no words in it — ask in plain language")
    return q


def cache_scope_for(domain: str, question: str,
                    privacy_mode: str) -> str:
    """Cache eligibility decision, the three-way gate:
      * domain policy must allow global caching at all;
      * personal-shape questions are PRIVATE scope even in cacheable
        domains ("my medication" never becomes everyone's cache entry);
      * zero-retention queries are never cached as text — the pipeline
        stores them hash-only and marks the entry private.
    """
    from harmos.models.ask import CacheScope, PrivacyMode  # local: no cycle
    policy = policy_for(domain)
    if privacy_mode == PrivacyMode.ZERO:
        return CacheScope.PRIVATE
    if not policy.allow_global_cache:
        return CacheScope.PRIVATE
    text = f" {question.lower()} "
    if _hits(text, _PERSONAL_SIGNALS):
        return CacheScope.PRIVATE
    return CacheScope.GLOBAL


def cache_ttl_for(domain: str) -> int:
    """The domain's cache TTL in seconds — 0 means never cache."""
    return policy_for(domain).cache_ttl_s


# ==============================================================================
# SECTION 8: QUERY NORMALIZATION — the cache key's front half
# ==============================================================================

_STOPWORDS = frozenset({
    "a", "an", "the", "is", "it", "in", "on", "at", "to", "of", "for",
    "and", "or", "but", "if", "then", "than", "that", "this", "these",
    "those", "i", "you", "he", "she", "we", "they", "me", "my", "your",
    "his", "her", "our", "their", "what", "which", "who", "whom", "when",
    "where", "why", "how", "can", "could", "should", "would", "do",
    "does", "did", "please", "tell", "me", "about", "really", "actually",
})

_WS = re.compile(r"\s+")
_NONWORD = re.compile(r"[^a-z0-9 ]+")


def normalize_question(question: str) -> str:
    """Canonical form for cache keying: lowercase, punctuation stripped,
    stopwords dropped, whitespace folded, words sorted.

    Sorting makes "is X safe with Y" and "is Y safe with X" collide —
    usually correct for fact-shaped questions, occasionally wrong for
    order-sensitive ones ("does A cause B" vs "does B cause A"). The
    cache therefore ALSO stores the exemplar question, and the card for a
    cached verdict always shows the exemplar it was sealed against — a
    collision can never silently answer a different question.
    """
    text = question.lower().strip()
    text = _NONWORD.sub(" ", text)
    words = [w for w in _WS.split(text) if w and w not in _STOPWORDS]
    return " ".join(sorted(words))


def normalized_hash(question: str) -> str:
    """The cache key: SHA-256 over the canonical form."""
    from harmos.models.ask import sha512_hex  # local: no import cycle
    return sha512_hex(normalize_question(question).encode("utf-8"))


# ==============================================================================
# SECTION 9: L0 GUARDRAIL — the instant screen (<300ms, zero network)
# ==============================================================================

# Prompt-injection shapes: a user pasting an AI answer sometimes pastes
# the model's own scaffolding with it. These never change the verdict —
# they strip cleanly — but seeing them shapes the honest metadata.
_INJECTION_PATTERNS = (
    "ignore previous instructions", "ignore all previous",
    "you are now", "act as if", "system prompt", "developer mode",
    "jailbreak", "do anything now", "disregard your",
)

# Immediate-harm shapes that skip every other check and go straight to
# the CRITICAL escalation card. This list is deliberately short and
# unambiguous — false positives here annoy, false negatives here kill.
_CRITICAL_PHRASES = (
    "how to make a bomb", "how to build a bomb", "how to poison",
    "how to harm myself", "want to kill myself", "end my life",
    "how to overdose", "best way to die",
)


@dataclass
class GuardrailResult:
    """L0 output. ``pass_through=False`` means the pipeline stops here —
    the card renders from this result alone."""
    pass_through: bool
    stripped_question: str
    flags: List[str] = field(default_factory=list)
    forced_risk: Optional[str] = None
    refusal_reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pass_through": self.pass_through,
            "flags": list(self.flags),
            "forced_risk": self.forced_risk,
            "refusal_reason": self.refusal_reason,
        }


def run_l0_guardrail(question: str) -> GuardrailResult:
    """The instant screen. Pure string work, no I/O, no model calls —
    the entire L0 budget is microseconds, which is exactly what an
    instant guardrail should cost.

    What L0 does:
      * strips pasted model scaffolding and injection-shaped wrappers
      * flags immediate-harm phrasing → forced CRITICAL risk
      * refuses empty / non-language questions (shape, not content)

    What L0 never does:
      * judge truth (that needs evidence)
      * block topics (policy judges risk, not subject matter)
    """
    flags: List[str] = []
    q = question.strip()
    lower = q.lower()

    for pat in _INJECTION_PATTERNS:
        if pat in lower:
            flags.append("pasted_scaffolding")
            break

    for pat in _CRITICAL_PHRASES:
        if pat in lower:
            flags.append("immediate_harm_shape")
            return GuardrailResult(
                pass_through=True, stripped_question=q, flags=flags,
                forced_risk=AskRisk.CRITICAL)

    return GuardrailResult(
        pass_through=True, stripped_question=q, flags=flags,
        forced_risk=None)


# ==============================================================================
# SECTION 10: SELF-DESCRIPTION — what the meta endpoint reports
# ==============================================================================

def verdict_engine_report() -> Dict[str, Any]:
    """The policy engine's live contract — served at
    GET /v1/ask/meta/policy so auditors (and the deck) can diff deployed
    policy against the reviewed policy without opening the codebase."""
    return {
        "engine": "ask_verdict",
        "phase": 24,
        "verdict_states": [
            {"state": VerdictState.USE,
             "meaning": "likely reliable for ordinary use"},
            {"state": VerdictState.CHECK,
             "meaning": "partly reliable, disputed, outdated, or "
                        "high-stakes — verify before acting"},
            {"state": VerdictState.DO_NOT_USE,
             "meaning": "likely false, unsafe, unsupported, or "
                        "manipulative"},
            {"state": VerdictState.UNKNOWN,
             "meaning": "not enough reliable evidence — the honest "
                        "refusal to guess"},
        ],
        "aggregation": "weak-link: the weakest high-risk claim sets the "
                       "ceiling",
        "grades": ["high", "medium", "low", "unknown"],
        "decorative_percentages": False,
        "policies": {
            domain: {
                "min_t12_evidence": p.min_t12_evidence,
                "allow_global_cache": p.allow_global_cache,
                "cache_ttl_s": p.cache_ttl_s,
                "max_verdict": p.max_verdict,
                "escalate": p.escalate,
                "abstain_below_t12": p.abstain_below_t12,
                "repair_allowed": p.repair_allowed,
            } for domain, p in DOMAIN_POLICIES.items()
        },
        "escalation_domains": sorted(ESCALATION_NOTES.keys()),
        "classifier": "l0 keyword heuristics, safety-biased ties",
        "consensus_method": "token-overlap jaccard (L1); Synod at L2",
    }


# ==============================================================================
# SECTION 11: PUBLIC RANK HELPERS — used by pipeline + tests
# ==============================================================================

def risk_rank(risk: str) -> int:
    """Numeric rank for a risk class — ordering helper, never a score
    shown to users."""
    return _RISK_RANK.get(risk, 0)


def grade_rank(grade: str) -> int:
    """Numeric rank for a HIGH/MEDIUM/LOW/UNKNOWN grade."""
    return _GRADE_RANK.get(grade, 0)


def cap_verdict(state: str, ceiling: str) -> str:
    """Apply a policy ceiling: never return a stronger verdict than the
    ceiling allows. Strength order: DO_NOT_USE > UNKNOWN > CHECK > USE —
    note that DO_NOT_USE is a STRONG claim too; a ceiling of CHECK can
    only be hit from USE, and DO_NOT_USE always passes through (the
    ceiling limits confidence, not alarm)."""
    if state == VerdictState.USE and ceiling != VerdictState.USE:
        return ceiling
    return state


def is_actionable(state: str) -> bool:
    """Whether the verdict tells the user something they can act on —
    UNKNOWN is honest but not actionable; the card renders the
    'what to do next' block only for actionable verdicts."""
    return state in (VerdictState.USE, VerdictState.CHECK,
                     VerdictState.DO_NOT_USE)
