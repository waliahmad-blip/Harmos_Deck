# -*- coding: utf-8 -*-
"""Harmos Ask ORM Models — Trust Decision Layer (Phase 24, Lane 2).

Persistent backing store for Harmos Ask, the consumer trust plane that sits
ABOVE every frontier model and answers the only question a normal user
actually has: "can I act on this answer?" One query in, one Answer Card
out — answer, verdict (USE / CHECK / DO_NOT_USE / UNKNOWN), evidence
bundle, repaired answer when the first one fails, and a sealed receipt
proving the check happened.

Lane doctrine (Phase-24 lock): Ask is a NEW plane beside Bazar, not inside
it. The Bazar keeps its herald passport, its sessions, its hmk_ machine
keys; Ask borrows all three as AUTHENTICATION, never as identity. A query
can also arrive anonymously (rate-limited, L0/L1 only, no history) — the
funnel matters more than the passport here.

Truth doctrine (Phase-24 lock): no verdict is ever invented. Every verdict
row is derived from persisted claims + persisted evidence; every receipt
recomputes from those rows. If the search seam is dark, the verdict is
UNKNOWN with the reason on its face — the system refuses to bluff, exactly
the BazarAuthDevEchoSender doctrine from the bazar plane.

Cache doctrine (Phase-24 lock): the query cache is a cost moat, not a
truth source. Only GLOBAL-scope, low-risk, non-personal queries may be
cached; every cached verdict carries a domain TTL and the evidence root it
was sealed against. High-risk domains (health / legal / finance / safety)
are served fresh or served UNKNOWN — never served stale.

Privacy doctrine (Phase-24 lock): ``privacy_mode=zero`` means the question
text and answer text are never persisted — only hashes, the verdict, and
the receipt. The calibration engine measures trust from outcomes, not from
reading people's mail.

Tables
------
ask_queries            one row per asked question (the spine)
ask_claims             atomic claims decomposed from the served answer
ask_evidence           retrieved sources (tier, freshness, snippet hash)
ask_verdicts           the synthesized verdict (one per query)
ask_receipts           sealed receipt chain (ML-DSA-87, merkle-chained)
ask_watches            Watchtower subscriptions (alert if this changes)
ask_feedback           thumbs / repair-accept / override signals
ask_appeals            "I disagree" — the correction ledger's front door
ask_query_cache        normalized-query verdict cache (the cost moat)
ask_metrics_events     calibration + cost + latency event stream

Design notes
------------
* All timestamps are epoch-seconds floats, matching ``models/bazar.py``
  exactly, so cross-plane hydration (herald lookup, receipt chains) is
  lossless.
* JSON columns keep structured payloads (reasons, disagreements, source
  lists) portable across SQLite (live) and PostgreSQL (cloud graduation).
* Secrets are never stored: the cache keys on a SHA-512 of the normalized
  question, evidence stores snippet HASHES with snippets trimmed, and
  zero-retention queries persist digests only.
* The receipt chain mirrors ``ProxyReceiptModel``: ``prev_hash`` links
  every receipt to the one before it — delete or edit any row and every
  later root stops recomputing. The chain is the truth.

USPTO Patent #63/915,788
"""
from __future__ import annotations

import hashlib
import secrets
import time
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from harmos.lib.seal.mixin import SealedEntityMixin
from harmos.database import Base


# ==============================================================================
# SHARED PRIMITIVES — same shapes the bazar plane uses, local to the plane
# ==============================================================================

def utc_now() -> float:
    """Epoch-seconds timestamp used across the ask plane."""
    return time.time()


def new_public_id(prefix: str) -> str:
    """URL-safe, unguessable public identifier (never the row PK in URLs)."""
    return f"{prefix}_{secrets.token_urlsafe(12)}"


# The leaf formula lives in one place; re-exported for existing importers.
from harmos.lib.leaf import merkle_leaf, sha512_hex  # noqa: F401
from harmos.services.bazar_auth import BazarAuthDevEchoSender


# ==============================================================================
# ENUM VOCABULARIES (stored as String for SQLite/PostgreSQL portability)
# ==============================================================================

class AskDomain:
    """Query domain — the policy engine's first classification.

    The domain decides everything downstream: evidence thresholds, cache
    TTL, abstention rules, escalation notes. A joke and a medication
    question never share a policy.
    """
    GENERAL = "general"
    NEWS = "news"
    HEALTH = "health"
    LEGAL = "legal"
    FINANCE = "finance"
    CODE = "code"
    MATH = "math"
    SCIENCE = "science"
    CONSUMER = "consumer"      # products, prices, scams, reviews
    SAFETY = "safety"          # immediate physical-safety questions
    EDUCATION = "education"    # homework, learning, explanations


ALL_DOMAINS = (
    AskDomain.GENERAL, AskDomain.NEWS, AskDomain.HEALTH, AskDomain.LEGAL,
    AskDomain.FINANCE, AskDomain.CODE, AskDomain.MATH, AskDomain.SCIENCE,
    AskDomain.CONSUMER, AskDomain.SAFETY, AskDomain.EDUCATION,
)


class AskRisk:
    """Risk class — how badly a wrong answer hurts."""
    LOW = "low"                # wrong = mild inconvenience
    MEDIUM = "medium"          # wrong = wasted money, embarrassment
    HIGH = "high"              # wrong = health, legal, financial harm
    CRITICAL = "critical"      # wrong = immediate safety harm


ALL_RISKS = (AskRisk.LOW, AskRisk.MEDIUM, AskRisk.HIGH, AskRisk.CRITICAL)


class VerdictState:
    """The action verdict — what the user should DO, not what truth IS.

    USE        — likely reliable for ordinary use; evidence supports it.
    CHECK      — partly reliable, disputed, outdated, or high-stakes;
                 verify before acting.
    DO_NOT_USE — likely false, unsafe, unsupported, or manipulative.
    UNKNOWN    — not enough reliable evidence; the system refuses to
                 guess. The honest state, not a failure state.
    """
    USE = "use"
    CHECK = "check"
    DO_NOT_USE = "do_not_use"
    UNKNOWN = "unknown"


ALL_VERDICT_STATES = (
    VerdictState.USE, VerdictState.CHECK,
    VerdictState.DO_NOT_USE, VerdictState.UNKNOWN,
)


class GradeLevel:
    """Three-position grade used for trust / evidence / freshness.

    Decorative percentages are banned (calibration doctrine): a user sees
    HIGH / MEDIUM / LOW, never a fake "92% accurate".
    """
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class FreshnessState:
    """How current the underlying evidence is."""
    CURRENT = "current"
    STALE = "stale"
    UNKNOWN = "unknown"


class ClaimType:
    """What kind of statement a claim is — each checks differently."""
    FACT = "fact"              # verifiable against sources
    INSTRUCTION = "instruction"  # do-X steps; checked for safety + sanity
    CODE = "code"              # checked for syntax/deprecation/insecurity
    MATH = "math"              # checked by recomputation where possible
    OPINION = "opinion"        # not verifiable — never verdicted alone
    PREDICTION = "prediction"  # future claims — capped at CHECK


class ClaimSupport:
    """How the evidence landed on one claim."""
    SUPPORTED = "supported"
    MIXED = "mixed"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


class QueryStatus:
    """Pipeline state machine for one query.

    RECEIVED → ROUTING → GENERATING → CHECKING → SEALED
                       ↘ REFUSED (policy wall) / FAILED (honest error)
    """
    RECEIVED = "received"
    ROUTING = "routing"
    GENERATING = "generating"
    CHECKING = "checking"
    SEALED = "sealed"
    REFUSED = "refused"
    FAILED = "failed"


class VerifyLevel:
    """Progressive verification ladder — cost follows stakes."""
    L0 = "l0"   # instant guardrail (<300ms): policy, injection, sanity
    L1 = "l1"   # fast evidence check (1-3s): retrieval + verdict
    L2 = "l2"   # council lite (5-15s): wraps the existing Synod/Conclave
    L3 = "l3"   # full trial (20-60s): wraps the existing engine


class AskChannel:
    """Where the query arrived from — distribution surfaces."""
    WEB = "web"
    EXTENSION = "extension"
    WHATSAPP = "whatsapp"
    API = "api"                # hmk_ machine key
    PROXY = "proxy"            # inline capture via /v1/proxy


class PrivacyMode:
    """Retention class for one query."""
    RETAIN = "retain"          # normal: question + answer persist
    ZERO = "zero"              # hashes only; text never touches the DB


class SourceTier:
    """Source trust tiers — retrieval without ranking is garbage-in."""
    T1 = "t1"   # official docs, regulators, peer-reviewed, primary
    T2 = "t2"   # reputable news, established institutions
    T3 = "t3"   # reputable blogs, vendor docs, industry sources
    T4 = "t4"   # forums, user-generated content
    T5 = "t5"   # SEO farms, anonymous pages, low-trust sources


class WatchStatus:
    ACTIVE = "active"
    PAUSED = "paused"
    TRIGGERED = "triggered"    # evidence changed — alert dispatched
    CLOSED = "closed"


class FeedbackKind:
    THUMB_UP = "thumb_up"
    THUMB_DOWN = "thumb_down"
    REPAIR_ACCEPTED = "repair_accepted"
    REPAIR_REJECTED = "repair_rejected"
    OVERRIDE = "override"      # user acted against the verdict


class AppealStatus:
    OPEN = "open"
    REVIEWING = "reviewing"
    UPHELD = "upheld"          # original verdict stands
    OVERTURNED = "overturned"  # HARMOS was wrong — the ledger says so


class CacheScope:
    GLOBAL = "global"          # shareable across users (low-risk only)
    PRIVATE = "private"        # this herald only — never cross-user


class MetricEvent:
    """Calibration stream vocabulary — the trust dashboard's raw feed."""
    QUERY_SERVED = "query_served"
    QUERY_REFUSED = "query_refused"
    QUERY_FAILED = "query_failed"
    CACHE_HIT = "cache_hit"
    CACHE_STORE = "cache_store"
    VERDICT_OVERTURNED = "verdict_overturned"
    WATCH_TRIGGERED = "watch_triggered"
    REPAIR_SERVED = "repair_served"


# ==============================================================================
# TABLE 1: ask_queries — the spine
# ==============================================================================

class AskQueryModel(Base, SealedEntityMixin):
    __seal_plane__ = "ask"
    __seal_object_type__ = "ASK_QUERY"

    def seal_object_id(self) -> str:
        return self.query_id

    def seal_realm_id(self) -> str:
        """Ask has no realm — platform genesis realm."""
        return "rlm_ask_plane"
    """One asked question. The row every other ask table hangs off.

    Privacy: when ``privacy_mode=zero``, ``question_text`` and
    ``answer_text`` hold "" and only the hashes persist — the pipeline
    wipes them before commit. The verdict still seals normally: proof
    without exposure.
    """

    __tablename__ = "ask_queries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query_id: Mapped[str] = mapped_column(String(40), unique=True, index=True,
                                          default=lambda: new_public_id("ask"))

    # ── Auth context (all nullable — anonymous funnel is first-class) ──
    herald_id: Mapped[Optional[str]] = mapped_column(String(24), index=True)
    key_id: Mapped[Optional[str]] = mapped_column(String(40))   # hmk_ row id
    channel: Mapped[str] = mapped_column(String(16), default=AskChannel.WEB)

    # ── The question ──────────────────────────────────────────────────
    question_text: Mapped[str] = mapped_column(Text, default="")
    question_hash: Mapped[str] = mapped_column(String(128), index=True)
    normalized_hash: Mapped[str] = mapped_column(String(128), index=True)
    lang: Mapped[str] = mapped_column(String(8), default="en")

    # ── Classification (written by the policy engine, never by callers) ──
    domain: Mapped[str] = mapped_column(String(16), default=AskDomain.GENERAL,
                                        index=True)
    risk: Mapped[str] = mapped_column(String(12), default=AskRisk.LOW)

    # ── The served answer ─────────────────────────────────────────────
    answer_text: Mapped[str] = mapped_column(Text, default="")
    answer_hash: Mapped[str] = mapped_column(String(128), default="")
    model_served: Mapped[str] = mapped_column(String(80), default="")
    provider: Mapped[str] = mapped_column(String(24), default="")
    models_compared: Mapped[Optional[list]] = mapped_column(JSON)

    # ── Pipeline bookkeeping ──────────────────────────────────────────
    status: Mapped[str] = mapped_column(String(12), default=QueryStatus.RECEIVED,
                                        index=True)
    level_requested: Mapped[str] = mapped_column(String(4), default=VerifyLevel.L1)
    level_served: Mapped[str] = mapped_column(String(4), default=VerifyLevel.L1)
    privacy_mode: Mapped[str] = mapped_column(String(8),
                                              default=PrivacyMode.RETAIN)
    error_code: Mapped[str] = mapped_column(String(40), default="")

    # ── Cache linkage ─────────────────────────────────────────────────
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    cache_id: Mapped[Optional[str]] = mapped_column(String(40))

    # ── Cost + latency (the calibration feed) ─────────────────────────
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[float] = mapped_column(Float, default=utc_now, index=True)
    completed_at: Mapped[Optional[float]] = mapped_column(Float)

    def wipe_text(self) -> None:
        """Zero-retention path: keep hashes, drop the words. Idempotent."""
        self.question_text = ""
        self.answer_text = ""

    def to_dict(self, include_text: bool = True) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "query_id": self.query_id,
            "herald_id": self.herald_id,
            "channel": self.channel,
            "question_hash": self.question_hash,
            "lang": self.lang,
            "domain": self.domain,
            "risk": self.risk,
            "answer_hash": self.answer_hash,
            "model_served": self.model_served,
            "provider": self.provider,
            "models_compared": self.models_compared or [],
            "status": self.status,
            "level_requested": self.level_requested,
            "level_served": self.level_served,
            "privacy_mode": self.privacy_mode,
            "cache_hit": bool(self.cache_hit),
            "latency_ms": self.latency_ms,
            "cost_usd": self.cost_usd,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }
        if include_text and self.privacy_mode != PrivacyMode.ZERO:
            d["question"] = self.question_text
            d["answer"] = self.answer_text
        return d


# ==============================================================================
# TABLE 2: ask_claims — the answer, decomposed
# ==============================================================================

class AskClaimModel(Base, SealedEntityMixin):
    __seal_plane__ = "ask"
    __seal_object_type__ = "ASK_CLAIM"

    def seal_object_id(self) -> str:
        return self.claim_id

    def seal_realm_id(self) -> str:
        """Ask has no realm — platform genesis realm."""
        return "rlm_ask_plane"
    """One atomic claim extracted from the served answer.

    The verdict never judges the answer as a blob — it judges claims and
    aggregates honestly: the weakest high-risk claim sets the ceiling.
    """

    __tablename__ = "ask_claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    claim_id: Mapped[str] = mapped_column(String(40), unique=True,
                                          default=lambda: new_public_id("clm"))
    query_id: Mapped[str] = mapped_column(String(40), index=True)
    idx: Mapped[int] = mapped_column(Integer, default=0)  # order in answer

    text: Mapped[str] = mapped_column(Text, default="")
    text_hash: Mapped[str] = mapped_column(String(128), default="")
    claim_type: Mapped[str] = mapped_column(String(14), default=ClaimType.FACT)
    risk: Mapped[str] = mapped_column(String(12), default=AskRisk.LOW)

    support: Mapped[str] = mapped_column(String(12),
                                         default=ClaimSupport.UNKNOWN)
    confidence: Mapped[str] = mapped_column(String(10),
                                            default=GradeLevel.UNKNOWN)
    freshness: Mapped[str] = mapped_column(String(10),
                                           default=FreshnessState.UNKNOWN)

    # source urls backing / contradicting (JSON string lists)
    sources: Mapped[Optional[list]] = mapped_column(JSON)
    contradictions: Mapped[Optional[list]] = mapped_column(JSON)

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "query_id": self.query_id,
            "idx": self.idx,
            "text": self.text,
            "type": self.claim_type,
            "risk": self.risk,
            "support": self.support,
            "confidence": self.confidence,
            "freshness": self.freshness,
            "sources": self.sources or [],
            "contradictions": self.contradictions or [],
        }


# ==============================================================================
# TABLE 3: ask_evidence — where the claims met the world
# ==============================================================================

class AskEvidenceModel(Base, SealedEntityMixin):
    __seal_plane__ = "ask"
    __seal_object_type__ = "ASK_EVIDENCE"

    def seal_object_id(self) -> str:
        return self.evidence_id

    def seal_realm_id(self) -> str:
        """Ask has no realm — platform genesis realm."""
        return "rlm_ask_plane"
    """One retrieved source bound to a query (and optionally one claim).

    Snippets are trimmed and hashed — enough to show the user why, never
    a content mirror. The ``tier`` is assigned by the source registry at
    retrieval time; T4/T5 evidence can inform but can never carry a USE
    verdict alone (policy engine enforces).
    """

    __tablename__ = "ask_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evidence_id: Mapped[str] = mapped_column(String(40), unique=True,
                                             default=lambda: new_public_id("evd"))
    query_id: Mapped[str] = mapped_column(String(40), index=True)
    claim_id: Mapped[Optional[str]] = mapped_column(String(40), index=True)

    url: Mapped[str] = mapped_column(Text, default="")
    url_hash: Mapped[str] = mapped_column(String(128), index=True, default="")
    title: Mapped[str] = mapped_column(String(300), default="")
    publisher: Mapped[str] = mapped_column(String(120), default="")

    tier: Mapped[str] = mapped_column(String(4), default=SourceTier.T4,
                                      index=True)
    authority_score: Mapped[float] = mapped_column(Float, default=0.0)

    snippet: Mapped[str] = mapped_column(Text, default="")       # ≤ 600 chars
    snippet_hash: Mapped[str] = mapped_column(String(128), default="")

    published_at: Mapped[Optional[float]] = mapped_column(Float)
    retrieved_at: Mapped[float] = mapped_column(Float, default=utc_now)
    freshness: Mapped[str] = mapped_column(String(10),
                                           default=FreshnessState.UNKNOWN)

    # stance relative to the claim it was fetched for
    stance: Mapped[str] = mapped_column(String(12), default="neutral")

    def age_days(self, now: Optional[float] = None) -> Optional[float]:
        if not self.published_at:
            return None
        return max(0.0, ((now or utc_now()) - self.published_at) / 86400.0)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "query_id": self.query_id,
            "claim_id": self.claim_id,
            "url": self.url,
            "title": self.title,
            "publisher": self.publisher,
            "tier": self.tier,
            "authority_score": self.authority_score,
            "snippet": self.snippet,
            "published_at": self.published_at,
            "retrieved_at": self.retrieved_at,
            "freshness": self.freshness,
            "stance": self.stance,
        }


# ==============================================================================
# TABLE 4: ask_verdicts — one per query, the product
# ==============================================================================

class AskVerdictModel(Base, SealedEntityMixin):
    __seal_plane__ = "ask"
    __seal_object_type__ = "ASK_VERDICT"

    def seal_object_id(self) -> str:
        return self.verdict_id

    def seal_realm_id(self) -> str:
        """Ask has no realm — platform genesis realm."""
        return "rlm_ask_plane"
    """The synthesized verdict. Derived, always recomputable from claims
    + evidence — the rows below it are the proof, this row is the card.

    ``abstained`` is a first-class citizen: an UNKNOWN produced by policy
    (insufficient evidence, dark search seam, conflicting T1 sources) is a
    SUCCESS of the honesty engine, not a failure of the pipeline.
    """

    __tablename__ = "ask_verdicts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    verdict_id: Mapped[str] = mapped_column(String(40), unique=True,
                                            default=lambda: new_public_id("vrd"))
    query_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)

    state: Mapped[str] = mapped_column(String(12),
                                       default=VerdictState.UNKNOWN, index=True)
    trust: Mapped[str] = mapped_column(String(10), default=GradeLevel.UNKNOWN)
    evidence_strength: Mapped[str] = mapped_column(String(10),
                                                   default=GradeLevel.UNKNOWN)
    risk: Mapped[str] = mapped_column(String(12), default=AskRisk.LOW)
    freshness: Mapped[str] = mapped_column(String(10),
                                           default=FreshnessState.UNKNOWN)

    # 1-3 human lines: why this verdict. Never internal jargon.
    reasons: Mapped[Optional[list]] = mapped_column(JSON)
    explanation: Mapped[str] = mapped_column(Text, default="")

    # cross-model comparison (L1+); empty when one model served
    models_used: Mapped[Optional[list]] = mapped_column(JSON)
    model_consensus: Mapped[str] = mapped_column(String(12), default="")
    disagreement: Mapped[Optional[dict]] = mapped_column(JSON)

    abstained: Mapped[bool] = mapped_column(Boolean, default=False)
    abstain_reason: Mapped[str] = mapped_column(String(200), default="")

    # the policy snapshot that produced this verdict — audit gold
    policy_snapshot: Mapped[Optional[dict]] = mapped_column(JSON)

    # repair linkage (the corrected answer lives on the query row's card)
    repair_offered: Mapped[bool] = mapped_column(Boolean, default=False)
    repair_text: Mapped[str] = mapped_column(Text, default="")
    repair_hash: Mapped[str] = mapped_column(String(128), default="")

    # escalation: high-risk domains always carry the professional line
    escalation_note: Mapped[str] = mapped_column(String(300), default="")

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "verdict_id": self.verdict_id,
            "query_id": self.query_id,
            "state": self.state,
            "trust": self.trust,
            "evidence_strength": self.evidence_strength,
            "risk": self.risk,
            "freshness": self.freshness,
            "reasons": self.reasons or [],
            "explanation": self.explanation,
            "models_used": self.models_used or [],
            "model_consensus": self.model_consensus,
            "disagreement": self.disagreement or {},
            "abstained": bool(self.abstained),
            "abstain_reason": self.abstain_reason,
            "repair_offered": bool(self.repair_offered),
            "repair_text": self.repair_text,
            "escalation_note": self.escalation_note,
            "created_at": self.created_at,
        }


# ==============================================================================
# TABLE 5: ask_receipts — the sealed chain
# ==============================================================================

# Receipt visibility — the three honest states.
#   private  : sealed, never shared (the default — sharing is an act).
#   unlisted : the link verifies for whoever holds it, but the receipt
#              touches no public surface, counter, or feed.
#   public   : link verifies AND the receipt is eligible for public
#              surfaces (trust feed, future digest).
# The column is String(8): all three fit. Validation lives here in code
# (policy is code, reviewable and diffable), not in a DB constraint.
RECEIPT_VISIBILITIES = ("private", "unlisted", "public")


class AskReceiptModel(Base, SealedEntityMixin):
    __seal_plane__ = "ask"
    __seal_object_type__ = "ASK_RECEIPT"

    def seal_object_id(self) -> str:
        return self.receipt_id

    def seal_realm_id(self) -> str:
        """Ask has no realm — platform genesis realm."""
        return "rlm_ask_plane"
    """One sealed receipt per answered query. The chain:

        question_hash = sha256(normalized question)
        answer_hash   = sha256(served answer — or repaired answer)
        evidence_root = merkle over the query's evidence ids + hashes
        merkle_root   = sha256(question | answer | evidence | prev_hash)
        receipt_hash  = sha256(receipt_id | nonce | merkle_root | ts)

    ``prev_hash`` is the previous row's receipt_hash — the proxy plane's
    doctrine, extended: delete or edit any receipt and every later root
    stops recomputing. The signature binds receipt_id + nonce + root via
    the same PQCSigner / ExecutionReceipt the proxy receipts use.
    """

    __tablename__ = "ask_receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    receipt_id: Mapped[str] = mapped_column(String(40), unique=True, index=True,
                                            default=lambda: "rcpt_" + secrets.token_hex(12))
    query_id: Mapped[str] = mapped_column(String(40), index=True)
    herald_id: Mapped[Optional[str]] = mapped_column(String(24), index=True)

    question_hash: Mapped[str] = mapped_column(String(128), default="")
    answer_hash: Mapped[str] = mapped_column(String(128), default="")
    evidence_root: Mapped[str] = mapped_column(String(128), default="")
    verdict_state: Mapped[str] = mapped_column(String(12),
                                               default=VerdictState.UNKNOWN)
    level_served: Mapped[str] = mapped_column(String(4), default=VerifyLevel.L1)

    merkle_root: Mapped[str] = mapped_column(String(128), default="")
    prev_hash: Mapped[str] = mapped_column(String(128), default="")
    receipt_hash: Mapped[str] = mapped_column(String(128), default="")

    nonce: Mapped[str] = mapped_column(String(128), default="")
    signature: Mapped[str] = mapped_column(Text, default="")
    public_key: Mapped[str] = mapped_column(Text, default="")
    signed_at: Mapped[float] = mapped_column(Float, default=utc_now)

    # receipts default PRIVATE — public sharing is an explicit user act
    visibility: Mapped[str] = mapped_column(String(8), default="private")
    snapshot_key: Mapped[str] = mapped_column(String(200), default="")  # R2

    created_at: Mapped[float] = mapped_column(Float, default=utc_now, index=True)

    def recompute_root(self) -> str:
        """The merkle root this row SHOULD have — verify compares, never
        trusts. Any field edit breaks the recomputation."""
        return sha512_hex(
            f"{self.question_hash}|{self.answer_hash}|{self.evidence_root}"
            f"|{self.prev_hash}".encode())

    def to_dict(self, public: bool = False) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "receipt_id": self.receipt_id,
            "query_id": None if public else self.query_id,
            "verdict_state": self.verdict_state,
            "level_served": self.level_served,
            "question_hash": self.question_hash,
            "answer_hash": self.answer_hash,
            "evidence_root": self.evidence_root,
            "merkle_root": self.merkle_root,
            "receipt_hash": self.receipt_hash,
            "nonce": self.nonce,
            "signature": self.signature,
            "public_key": self.public_key,
            "signed_at": self.signed_at,
            "visibility": self.visibility,
        }
        if not public:
            d["herald_id"] = self.herald_id
            d["prev_hash"] = self.prev_hash
            d["snapshot_key"] = self.snapshot_key
        return d


# ==============================================================================
# TABLE 6: ask_watches — Watchtower subscriptions
# ==============================================================================

class AskWatchModel(Base, SealedEntityMixin):
    __seal_plane__ = "ask"
    __seal_object_type__ = "ASK_WATCH"

    def seal_object_id(self) -> str:
        return self.watch_id

    def seal_realm_id(self) -> str:
        """Ask has no realm — platform genesis realm."""
        return "rlm_ask_plane"
    """"Alert me if this changes." The retention engine's table.

    The scheduler (Phase 27) re-runs the evidence sweep against
    ``last_evidence_root``; a changed root flips status to TRIGGERED and
    the notice sender (bazar_notify seam) carries the alert. Until the
    scheduler ships, watches persist and report ACTIVE honestly — the row
    is the contract, the sweep is the fulfilment.
    """

    __tablename__ = "ask_watches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    watch_id: Mapped[str] = mapped_column(String(40), unique=True,
                                          default=lambda: new_public_id("wtc"))
    query_id: Mapped[str] = mapped_column(String(40), index=True)
    herald_id: Mapped[Optional[str]] = mapped_column(String(24), index=True)

    # where the alert goes: herald session channel or a raw WhatsApp number
    notify_channel: Mapped[str] = mapped_column(String(16), default=AskChannel.WEB)
    notify_target: Mapped[str] = mapped_column(String(120), default="")

    status: Mapped[str] = mapped_column(String(12), default=WatchStatus.ACTIVE,
                                        index=True)
    check_interval_s: Mapped[int] = mapped_column(Integer, default=86400)
    last_checked_at: Mapped[Optional[float]] = mapped_column(Float)
    last_evidence_root: Mapped[str] = mapped_column(String(128), default="")
    triggered_at: Mapped[Optional[float]] = mapped_column(Float)
    trigger_note: Mapped[str] = mapped_column(String(300), default="")

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "watch_id": self.watch_id,
            "query_id": self.query_id,
            "notify_channel": self.notify_channel,
            "status": self.status,
            "check_interval_s": self.check_interval_s,
            "last_checked_at": self.last_checked_at,
            "triggered_at": self.triggered_at,
            "trigger_note": self.trigger_note,
            "created_at": self.created_at,
        }


# ==============================================================================
# TABLE 7: ask_feedback — the calibration intake
# ==============================================================================

class AskFeedbackModel(Base, SealedEntityMixin):
    __seal_plane__ = "ask"
    __seal_object_type__ = "ASK_FEEDBACK"

    def seal_object_id(self) -> str:
        return f"{self.query_id}:{self.herald_id}:{self.kind}"

    def seal_realm_id(self) -> str:
        """Ask has no realm — platform genesis realm."""
        return "rlm_ask_plane"
    """One user signal against one verdict.

    Feedback is calibration DATA, not truth — a thumb down lowers
    confidence in the calibration curve; it never edits the sealed
    verdict. Only an overturned APPEAL writes the correction ledger.
    """

    __tablename__ = "ask_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query_id: Mapped[str] = mapped_column(String(40), index=True)
    verdict_id: Mapped[str] = mapped_column(String(40), index=True)
    herald_id: Mapped[Optional[str]] = mapped_column(String(24), index=True)

    kind: Mapped[str] = mapped_column(String(20), default=FeedbackKind.THUMB_UP)
    note: Mapped[str] = mapped_column(String(500), default="")

    created_at: Mapped[float] = mapped_column(Float, default=utc_now, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query_id": self.query_id,
            "verdict_id": self.verdict_id,
            "kind": self.kind,
            "note": self.note,
            "created_at": self.created_at,
        }


# ==============================================================================
# TABLE 8: ask_appeals — "I disagree", formalized
# ==============================================================================

class AskAppealModel(Base, SealedEntityMixin):
    __seal_plane__ = "ask"
    __seal_object_type__ = "ASK_APPEAL"

    def seal_object_id(self) -> str:
        return self.appeal_id

    def seal_realm_id(self) -> str:
        """Ask has no realm — platform genesis realm."""
        return "rlm_ask_plane"
    """The correction ledger's front door.

    An OVERTURNED appeal is the most valuable row in the plane: it is
    proof the system can be wrong, seen, and corrected. The original
    verdict row is never edited — the appeal's outcome joins it in the
    public verify payload so the record shows the whole story.
    """

    __tablename__ = "ask_appeals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    appeal_id: Mapped[str] = mapped_column(String(40), unique=True,
                                           default=lambda: new_public_id("apl"))
    query_id: Mapped[str] = mapped_column(String(40), index=True)
    verdict_id: Mapped[str] = mapped_column(String(40), index=True)
    herald_id: Mapped[Optional[str]] = mapped_column(String(24), index=True)

    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(12), default=AppealStatus.OPEN,
                                        index=True)
    resolution_note: Mapped[str] = mapped_column(Text, default="")
    resolved_at: Mapped[Optional[float]] = mapped_column(Float)

    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "appeal_id": self.appeal_id,
            "query_id": self.query_id,
            "verdict_id": self.verdict_id,
            "reason": self.reason,
            "status": self.status,
            "resolution_note": self.resolution_note,
            "resolved_at": self.resolved_at,
            "created_at": self.created_at,
        }


# ==============================================================================
# TABLE 9: ask_query_cache — the cost moat
# ==============================================================================

class AskQueryCacheModel(Base):
    """Normalized-question verdict cache.

    A cache hit serves the sealed verdict + evidence root instantly and
    CHEAPLY — but only when the policy engine has marked the domain
    cacheable, the entry is inside its TTL, and the evidence root it was
    sealed against is still the freshest known. High-risk domains are
    never served from cache past their short TTL; the freshness of a
    cached answer is always shown on its face.

    ``question_exemplar`` keeps ONE example question for debugging the
    normalization; it is wiped for any query that arrived with
    privacy_mode=zero.
    """

    __tablename__ = "ask_query_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cache_id: Mapped[str] = mapped_column(String(40), unique=True,
                                          default=lambda: new_public_id("cch"))
    normalized_hash: Mapped[str] = mapped_column(String(128), unique=True,
                                                 index=True)
    domain: Mapped[str] = mapped_column(String(16), default=AskDomain.GENERAL,
                                        index=True)
    risk: Mapped[str] = mapped_column(String(12), default=AskRisk.LOW)
    scope: Mapped[str] = mapped_column(String(8), default=CacheScope.GLOBAL)

    question_exemplar: Mapped[str] = mapped_column(Text, default="")
    answer_text: Mapped[str] = mapped_column(Text, default="")
    answer_hash: Mapped[str] = mapped_column(String(128), default="")

    verdict_state: Mapped[str] = mapped_column(String(12),
                                               default=VerdictState.UNKNOWN)
    trust: Mapped[str] = mapped_column(String(10), default=GradeLevel.UNKNOWN)
    evidence_strength: Mapped[str] = mapped_column(String(10),
                                                   default=GradeLevel.UNKNOWN)
    reasons: Mapped[Optional[list]] = mapped_column(JSON)
    repair_text: Mapped[str] = mapped_column(Text, default="")
    escalation_note: Mapped[str] = mapped_column(String(300), default="")

    evidence_root: Mapped[str] = mapped_column(String(128), default="")
    receipt_id: Mapped[str] = mapped_column(String(40), default="")

    ttl_s: Mapped[int] = mapped_column(Integer, default=604800)  # 7d default
    expires_at: Mapped[float] = mapped_column(Float, default=0.0, index=True)

    hits: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    last_hit_at: Mapped[Optional[float]] = mapped_column(Float)

    def is_fresh(self, now: Optional[float] = None) -> bool:
        """TTL check — the ONLY freshness gate. No TTL, no cache."""
        if not self.expires_at:
            return False
        return (now or utc_now()) < self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cache_id": self.cache_id,
            "normalized_hash": self.normalized_hash,
            "domain": self.domain,
            "risk": self.risk,
            "scope": self.scope,
            "verdict_state": self.verdict_state,
            "trust": self.trust,
            "evidence_strength": self.evidence_strength,
            "reasons": self.reasons or [],
            "repair_text": self.repair_text,
            "escalation_note": self.escalation_note,
            "evidence_root": self.evidence_root,
            "receipt_id": self.receipt_id,
            "ttl_s": self.ttl_s,
            "expires_at": self.expires_at,
            "hits": self.hits,
            "created_at": self.created_at,
            "last_hit_at": self.last_hit_at,
            # the card needs the words too — cache is a serving layer
            "answer": self.answer_text,
        }


# ==============================================================================
# TABLE 10: ask_metrics_events — the calibration stream
# ==============================================================================

class AskMetricsEventModel(Base):
    """One calibration/cost/latency event.

    This table is the trust dashboard's raw feed and the red-team
    harness's scoreboard. Every terminal pipeline path writes exactly one
    QUERY_* event; the verdict distribution, abstention rate, cache
    economics, and false-green proxies all derive from these rows.

    Prometheus scrapes the live gauges; THIS table is the durable record
    that survives restarts and feeds weekly calibration reviews.
    """

    __tablename__ = "ask_metrics_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event: Mapped[str] = mapped_column(String(24), index=True)
    query_id: Mapped[Optional[str]] = mapped_column(String(40), index=True)

    level: Mapped[str] = mapped_column(String(4), default=VerifyLevel.L1)
    domain: Mapped[str] = mapped_column(String(16), default=AskDomain.GENERAL)
    verdict_state: Mapped[str] = mapped_column(String(12), default="")
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    abstained: Mapped[bool] = mapped_column(Boolean, default=False)

    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)

    extra: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event": self.event,
            "query_id": self.query_id,
            "level": self.level,
            "domain": self.domain,
            "verdict_state": self.verdict_state,
            "cache_hit": bool(self.cache_hit),
            "abstained": bool(self.abstained),
            "latency_ms": self.latency_ms,
            "cost_usd": self.cost_usd,
            "extra": self.extra or {},
            "created_at": self.created_at,
        }


# ==============================================================================
# INDEXES — the query shapes the plane actually serves
# ==============================================================================

Index("ix_ask_queries_herald_created",
      AskQueryModel.herald_id, AskQueryModel.created_at)
Index("ix_ask_queries_status_created",
      AskQueryModel.status, AskQueryModel.created_at)
Index("ix_ask_claims_query_idx",
      AskClaimModel.query_id, AskClaimModel.idx)
Index("ix_ask_evidence_query_tier",
      AskEvidenceModel.query_id, AskEvidenceModel.tier)
Index("ix_ask_receipts_herald_created",
      AskReceiptModel.herald_id, AskReceiptModel.created_at)
Index("ix_ask_watches_status_check",
      AskWatchModel.status, AskWatchModel.last_checked_at)
Index("ix_ask_cache_domain_expiry",
      AskQueryCacheModel.domain, AskQueryCacheModel.expires_at)
Index("ix_ask_metrics_event_created",
      AskMetricsEventModel.event, AskMetricsEventModel.created_at)


# ==============================================================================
# TABLE REGISTRY — schema-report parity with the bazar plane
# ==============================================================================

ASK_TABLES: Dict[str, str] = {
    "ask_queries": "one row per asked question (the spine)",
    "ask_claims": "atomic claims decomposed from the served answer",
    "ask_evidence": "retrieved sources (tier, freshness, snippet hash)",
    "ask_verdicts": "the synthesized verdict (one per query)",
    "ask_receipts": "sealed receipt chain (ML-DSA-87, merkle-chained)",
    "ask_watches": "Watchtower subscriptions (alert if this changes)",
    "ask_feedback": "thumbs / repair-accept / override signals",
    "ask_appeals": "the correction ledger's front door",
    "ask_query_cache": "normalized-query verdict cache (the cost moat)",
    "ask_metrics_events": "calibration + cost + latency event stream",
}

ASK_MODELS: List[type] = [
    AskQueryModel, AskClaimModel, AskEvidenceModel, AskVerdictModel,
    AskReceiptModel, AskWatchModel, AskFeedbackModel, AskAppealModel,
    AskQueryCacheModel, AskMetricsEventModel,
]


# ==============================================================================
# VALIDATION HELPERS — the router's first wall, kept beside the schema
# ==============================================================================

def is_valid_domain(value: str) -> bool:
    """Domain whitelist check — the policy engine only classifies into
    known buckets; an unknown domain string is a bug, not a bucket."""
    return value in ALL_DOMAINS


def is_valid_risk(value: str) -> bool:
    return value in ALL_RISKS


def is_valid_verdict_state(value: str) -> bool:
    return value in ALL_VERDICT_STATES


def is_valid_level(value: str) -> bool:
    return value in (VerifyLevel.L0, VerifyLevel.L1,
                     VerifyLevel.L2, VerifyLevel.L3)


def is_valid_channel(value: str) -> bool:
    return value in (AskChannel.WEB, AskChannel.EXTENSION,
                     AskChannel.WHATSAPP, AskChannel.API, AskChannel.PROXY)


def is_valid_feedback(value: str) -> bool:
    return value in (FeedbackKind.THUMB_UP, FeedbackKind.THUMB_DOWN,
                     FeedbackKind.REPAIR_ACCEPTED,
                     FeedbackKind.REPAIR_REJECTED, FeedbackKind.OVERRIDE)


def question_fingerprint(question: str) -> str:
    """SHA-512 of the RAW question — the receipt's question_hash.

    The receipt chain binds the exact words the user asked; normalization
    is a cache concern, never a sealing concern.
    """
    return sha512_hex(question.strip().encode("utf-8"))


def answer_fingerprint(answer: str) -> str:
    """SHA-512 of the served (or repaired) answer — the receipt's
    answer_hash. Empty answers hash honestly: the empty-string digest is
    itself evidence that nothing was served."""
    return sha512_hex((answer or "").encode("utf-8"))


def evidence_merkle_root(evidence_hashes: List[str]) -> str:
    """Merkle root over one query's evidence snippet hashes.

    Simple pairwise reduction — the same doctrine as the deal chain:
    order-fixed, deterministic, recomputation-only verification. An empty
    evidence set hashes the empty string, so an UNKNOWN verdict sealed
    without evidence still carries a well-formed (and honestly empty)
    root.
    """
    if not evidence_hashes:
        return sha512_hex(b"")
    layer = sorted(h for h in evidence_hashes if h)
    while len(layer) > 1:
        nxt: List[str] = []
        for i in range(0, len(layer), 2):
            left = layer[i]
            right = layer[i + 1] if i + 1 < len(layer) else left
            nxt.append(sha512_hex(f"{left}|{right}".encode("utf-8")))
        layer = nxt
    return layer[0]


def schema_report() -> Dict[str, Any]:
    """The meta endpoint's payload — table inventory with doctrine notes,
    served live so the deck (and Key Day auditors) can diff the deployed
    schema against the contract without opening the database."""
    return {
        "plane": "ask",
        "phase": 24,
        "tables": [
            {"name": name, "doctrine": note}
            for name, note in ASK_TABLES.items()
        ],
        "verdict_states": list(ALL_VERDICT_STATES),
        "domains": list(ALL_DOMAINS),
        "risks": list(ALL_RISKS),
        "levels": [VerifyLevel.L0, VerifyLevel.L1,
                   VerifyLevel.L2, VerifyLevel.L3],
        "channels": [AskChannel.WEB, AskChannel.EXTENSION,
                     AskChannel.WHATSAPP, AskChannel.API, AskChannel.PROXY],
        "privacy_modes": [PrivacyMode.RETAIN, PrivacyMode.ZERO],
    }
