# -*- coding: utf-8 -*-
"""Harmos Ask — Pipeline Orchestrator + Cache + Receipt Seal (Phase 24).

Two surfaces, one doctrine: move a question from the user's keyboard to a
sealed Answer Card honestly, and let any stranger re-prove the seal later.

Surface one — the answer pipeline. The flow, in order, with no silent paths:

    validate → L0 guardrail → classify (domain + risk) → cache lookup
      → [hit: serve sealed verdict, count it, done]
      → [miss: route model → generate answer → decompose claims
               → retrieve evidence → attach stances → synthesize verdict
               → repair (if the verdict warrants) → seal receipt
               → store cache (if policy allows) → metrics → respond]

Every terminal path — served, refused, cached, failed — writes exactly one
metrics event and (for served paths) one sealed receipt. A query without a
receipt is a query that never happened.

Surface two — the public verification surface. A stranger enters a receipt
id; the pipeline resolves it, verifies the ML-DSA-87 signature with the key
embedded in the receipt itself, walks the binding path from leaf to root,
and returns a verdict. The answer to a verification is itself sealed with
the gateway's own key, so the answer is a receipt too. Both signatures are
real: the one signer lives in harmos.lib.merkle, reads
HARMOS_PQC_PRIVATE_KEY, and raises KeyNotConfiguredError when the key is
absent. No seed literal, no fallback key, ever — an unsigned receipt is
refused, never minted.

What a verdict means — stated plainly, because a badge that overclaims is a
lie in a status field:

* VERIFIED means exactly this and nothing more: the receipt's signature
  re-proves under its embedded public key, the binding path recomputes the
  recorded root, and the chain link is intact. It certifies the seal —
  provenance and integrity — never the truth of the answer inside it.
* COMPROMISED means at least one of those re-proofs failed. The card names
  which one; a receipt can fail its signature and still recompute its root.
* The daily anchor is reported beside the verdict, never inside it: a
  missing anchor is not a failed signature. It means the day is not yet
  bound to an outside chain, and the card says so instead of inventing a
  block height.
* Cache hits still verify: a cached card carries the same seal it was
  sealed with, its age on its face, and the same /verify math behind it.
  The cache buys speed; it never buys a bypass.

Failure doctrine: any dark seam (no model leg, dark search) produces an
honest UNKNOWN / 502, never a fabricated answer, never a fabricated source,
never a fabricated verdict. The system refuses to bluff.

Quick proof that the pieces work without a database or a signing key:

>>> MerklePathWalker().walk(
...     question_hash="aa" * 32, answer_hash="bb" * 32,
...     evidence_root="cc" * 32, prev_hash="",
...     expected_root=receipt_root("aa" * 32, "bb" * 32, "cc" * 32, ""),
... ).recomputes
True
>>> VerdictAssembler.combine_verdict(signature_valid=False, path_recomputes=True, chain_intact=True)
'COMPROMISED'
>>> SignatureVerifier().check(
...     receipt_id="rcpt_demo", nonce="n1", question_hash="aa" * 32,
...     merkle_root="bb" * 32, signature="00" * 4627, public_key="00" * 2592,
... ).signature_valid
False

USPTO Patent #63/915,788
"""
from __future__ import annotations

import enum
import hashlib
import json
import os
import re
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, Dict, Final, List, Mapping, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.config import settings
from harmos.database import AsyncSessionLocal
from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner
from harmos.lib.receipt import ConclaveVerdict, ExecutionReceipt
from harmos.lib.receipt_v2 import (
    FORMAT_VERSION as RECEIPT_FORMAT_VERSION,
    AssuranceProfile,
    AttestationBacking,
    SignatureScheme,
    signed_message_v2,
    verify_receipt_v2,
)
from harmos.models.ask import (
    AppealStatus, AskAppealModel, AskChannel, AskClaimModel, AskDomain,
    AskEvidenceModel, AskFeedbackModel, AskMetricsEventModel,
    AskQueryCacheModel, AskQueryModel, AskReceiptModel, AskRisk,
    AskVerdictModel, AskWatchModel, CacheScope, ClaimSupport, ClaimType,
    FeedbackKind, FreshnessState, GradeLevel, MetricEvent, PrivacyMode,
    QueryStatus, SourceTier, VerdictState, VerifyLevel, WatchStatus,
    answer_fingerprint, is_valid_feedback, new_public_id,
    question_fingerprint, sha512_hex, utc_now,
)
from harmos.services.ask_evidence import (
    EvidenceBundle, EvidenceRetriever, budget_for, get_retriever,
    items_to_rows, rows_to_projection, search_seam_mode,
)
from harmos.services.ask_repair import (
    RepairRequest, repair_engine, repair_cache_payload, repair_from_cache,
    unknown_guidance,
)
from harmos.services.ask_verdict import (
    AskAuthError, AskError, AskNotFoundError, AskPolicyError,
    AskRateError, AskUpstreamError, ClaimAssessment, VerdictDecision,
    assess_risk, cache_scope_for, cache_ttl_for, classify_domain,
    consensus_from_answers, escalation_note_for, normalized_hash,
    policy_for, run_l0_guardrail, synthesize_verdict, validate_question,
)
from harmos.services.bazar_auth import _OwnedSession

# Logging: structlog when present, the same call shape over stdlib otherwise.

try:
    import structlog

    _log: Any = structlog.get_logger("harmos.ask")
except ImportError:
    import logging as _stdlib_logging

    class _StdlibLog:
        """Keyword-shaped logging over stdlib for installs without structlog."""

        def __init__(self, name: str) -> None:
            self._inner = _stdlib_logging.getLogger(name)

        def _emit(self, level: int, event: str, fields: Dict[str, Any]) -> None:
            if fields:
                self._inner.log(level, "%s %s", event, fields)
            else:
                self._inner.log(level, "%s", event)

        def debug(self, event: str, **fields: Any) -> None:
            self._emit(_stdlib_logging.DEBUG, event, fields)

        def info(self, event: str, **fields: Any) -> None:
            self._emit(_stdlib_logging.INFO, event, fields)

        def warning(self, event: str, **fields: Any) -> None:
            self._emit(_stdlib_logging.WARNING, event, fields)

        def error(self, event: str, **fields: Any) -> None:
            self._emit(_stdlib_logging.ERROR, event, fields)

    _log = _StdlibLog("harmos.ask")

# Prometheus metrics, guarded so a scrape problem never takes a question
# down with it. The DB calibration stream (write_metric, below) stays the
# system of record; these counters are the ops dashboard's live pulse.

try:
    from prometheus_client import Counter as _PromCounter
    from prometheus_client import Histogram as _PromHistogram
except ImportError:
    _PromCounter = None
    _PromHistogram = None


class _NullMetric:
    """Inert stand-in when prometheus_client is absent."""

    def labels(self, *args: Any, **kwargs: Any) -> _NullMetric:
        return self

    def inc(self, amount: float = 1.0) -> None:
        return None

    def observe(self, value: float) -> None:
        return None


def _counter(name: str, doc: str, labels: Tuple[str, ...]) -> Any:
    if _PromCounter is None:
        return _NullMetric()
    try:
        return _PromCounter(name, doc, labelnames=list(labels))
    except ValueError:
        # Already registered in this process by an earlier import.
        return _NullMetric()


def _histogram(name: str, doc: str, buckets: Tuple[float, ...]) -> Any:
    if _PromHistogram is None:
        return _NullMetric()
    try:
        return _PromHistogram(name, doc, buckets=list(buckets))
    except ValueError:
        return _NullMetric()


def _record(counter: Any, **labels: str) -> None:
    try:
        counter.labels(**labels).inc()
    except Exception:
        return


def _observe(histogram: Any, seconds: float) -> None:
    try:
        histogram.observe(seconds)
    except Exception:
        return


_ASK_QUERIES = _counter(
    "harmos_ask_queries_total",
    "Ask queries by outcome",
    ("outcome",),
)

_ASK_CACHE_HITS = _counter(
    "harmos_ask_cache_hits_total",
    "Sealed cache hits served, by domain",
    ("domain",),
)

_ASK_VERIFICATIONS = _counter(
    "harmos_ask_verifications_total",
    "Public receipt verifications by outcome",
    ("outcome",),
)

_ASK_REFUSALS = _counter(
    "harmos_ask_refusals_total",
    "Refusals by reason — every wall counts itself",
    ("reason",),
)

_ASK_LATENCY = _histogram(
    "harmos_ask_latency_seconds",
    "End-to-end ask latency, from arrival to sealed card",
    (0.005, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)


def _refuse(reason: str) -> None:
    """One refusal, one counter — the funnel's honesty tax."""
    _record(_ASK_REFUSALS, reason=reason)


# ==============================================================================
# ERROR TAXONOMY — the pipeline's own failures, fail-closed everywhere
# ==============================================================================

class AskPipelineError(Exception):
    """Root of every failure this module raises; message plus a details map."""

    def __init__(self, message: str, **details: Any) -> None:
        super().__init__(message)
        self.message = message
        self.details: Dict[str, Any] = dict(details)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error": type(self).__name__,
            "message": self.message,
            "details": self.details,
        }


class SignatureVerificationError(AskPipelineError):
    """A receipt's ML-DSA-87 signature did not re-prove under its own key."""


class MerklePathError(AskPipelineError):
    """The binding path from leaf to root did not recompute the recorded root."""


class AnchorMissingError(AskPipelineError):
    """The daily fingerprint has no external anchor yet; strict paths refuse."""


class ReceiptNotFoundError(AskPipelineError, AskNotFoundError):
    """A receipt id that does not resolve — missing and private look identical."""

    def __init__(self, message: str, **details: Any) -> None:
        # Cooperative with the legacy plane: the ask router's existing
        # ``except AskNotFoundError`` handlers keep catching this, while the
        # details the router reads (receipt_id and friends) survive intact.
        AskNotFoundError.__init__(self, message, **details)
        self.message = message
        self.details = dict(details)


class RateLimitedError(AskPipelineError, AskRateError):
    """The caller burned their window; retry after the stated seconds."""

    def __init__(self, message: str, **details: Any) -> None:
        AskRateError.__init__(self, message, **details)
        self.message = message
        self.details = dict(details)


class PolicyViolationError(AskPipelineError, AskPolicyError):
    """Policy refused the request; the message says which gate."""

    def __init__(self, message: str, **details: Any) -> None:
        AskPolicyError.__init__(self, message, **details)
        self.message = message
        self.details = dict(details)


# ==============================================================================
# CONSTANTS — sizes, domains, verdict vocabulary, evidence tiers
# ==============================================================================

PQC_SIGNING_KEY_ENV: Final[str] = "HARMOS_PQC_PRIVATE_KEY"

SIGNATURE_HEX_LENGTH: Final[int] = 9254    # 4,627 bytes as hex
PUBLIC_KEY_HEX_LENGTH: Final[int] = 5184   # 2,592 bytes as hex
FINGERPRINT_HEX_LENGTH: Final[int] = 16

# Domain separation. Every hash this module is free to change carries a
# versioned tag ending in NUL; the two formulas pinned by the persisted
# receipt format (receipt_root and the signature binding) are documented
# at their definitions instead — changing those would orphan the ledger.
DOMAIN_ANSWER_SEAL: Final[bytes] = b"harmos/ask/answer-seal/v2-sha512\x00"
DOMAIN_DAILY_ROOT: Final[bytes] = b"harmos/ask/daily-root/v2-sha512\x00"
DOMAIN_RECEIPT_HASH: Final[bytes] = b"harmos/ask/receipt-hash/v2-sha512\x00"

SIG_CONTEXT_ANSWER_SEAL: Final[bytes] = b"harmos/ask/answer-seal/v1"

# Evidence tiers, named once. Strong tiers carry a claim alone; T5 items
# never enter the binding pool at all.
STRONG_SOURCE_TIERS: Final[Tuple[str, ...]] = (SourceTier.T1, SourceTier.T2)
EXCLUDED_FROM_BINDING: Final[Tuple[str, ...]] = (SourceTier.T5,)


class VerifySealVerdict(str, enum.Enum):
    """The public verification answer's vocabulary — two states, no fluff.

    The seal either re-proves or it does not. The daily anchor never enters
    this enum: a day waiting for its outside chain is a fact about the
    anchor, not a fact about the signature.
    """
    VERIFIED = "VERIFIED"
    COMPROMISED = "COMPROMISED"


def _fingerprint_text(value: Any) -> str:
    """KeyFingerprint objects render through their ``hex``; plain strings pass."""
    as_hex = getattr(value, "hex", None)
    if callable(as_hex):
        return str(as_hex())
    return str(value)


def _signing_key_configured() -> bool:
    """True when HARMOS_PQC_PRIVATE_KEY is present.

    An honest probe: this says a key is configured, not that it works —
    loading and checking is the signer's job, on first use.
    """
    return bool(os.environ.get(PQC_SIGNING_KEY_ENV, "").strip())


class _SigningContext:
    """Lazily resolves the one real signer from HARMOS_PQC_PRIVATE_KEY.

    The F9 fix lives here. The seed used to come from a settings literal;
    now the key comes from the environment on first use and a missing key
    raises KeyNotConfiguredError — no fallback, no invented seed. Nothing
    is cached from a failure, so a retry sees a fixed environment at once.
    """

    __slots__ = ("_signer",)

    def __init__(self, signer: Optional[PQCSigner] = None) -> None:
        self._signer = signer

    def resolve(self) -> PQCSigner:
        if self._signer is None:
            self._signer = PQCSigner()
        return self._signer

    @property
    def is_resolved(self) -> bool:
        return self._signer is not None


# ==============================================================================
# SECTION 1: AUTH CONTEXT — who is asking, from where, with what rights
# ==============================================================================

@dataclass
class AskAuthContext:
    """The pipeline's identity input. Three shapes, honestly ranked:

      herald    — bazar session bearer: full rights (history, watch,
                  appeal, L2 on request).
      machine   — hmk_ key: full rights, billed to the key's herald.
      anonymous — no credential: L0/L1 only, no history, rate-limited
                  harder. The funnel matters; the wall does not move.

    >>> AskAuthContext(herald_id="h1").principal
    'herald:h1'
    >>> AskAuthContext(key_id="hmk_demo").principal
    'key:hmk_demo'
    >>> AskAuthContext(client_ip="203.0.113.7").principal
    'anon:203.0.113.7'
    """
    herald_id: Optional[str] = None
    key_id: Optional[str] = None
    channel: str = AskChannel.WEB
    anonymous: bool = True
    client_ip: str = ""

    @property
    def principal(self) -> str:
        """The rate-limit + quota bucket key."""
        if self.herald_id:
            return f"herald:{self.herald_id}"
        if self.key_id:
            return f"key:{self.key_id}"
        return f"anon:{self.client_ip or 'unknown'}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "herald_id": self.herald_id,
            "key_id": self.key_id,
            "channel": self.channel,
            "anonymous": self.anonymous,
        }


# ==============================================================================
# SECTION 2: RATE LIMITS — the anonymous funnel is generous, not free
# ==============================================================================

_RATE_LIMITS: Final[Dict[str, Tuple[int, int]]] = {
    # principal-class → (max queries, window seconds)
    "herald": (120, 3600),
    "key": (600, 3600),
    "anon": (20, 3600),
}


# Stage-7 (H-2/D99/C12): the in-process _SlidingWindow is DELETED.
# One DB-backed store (harmos.lib.rate_window) serves ask, proxy and
# polish — a cross-worker budget cannot live in process memory.
from harmos.lib.rate_window import STORE as _rate_store



_SEAL_ACTOR = None


def _get_seal_actor():
    global _SEAL_ACTOR
    if _SEAL_ACTOR is None:
        from harmos.lib.seal import ActorContext
        _SEAL_ACTOR = ActorContext(
            actor_type="system",
            actor_id="ask-pipeline",
            actor_assertion_digest="0" * 128,
        )
    return _SEAL_ACTOR


def _arm(db, obj) -> None:
    """Register a target for the guard without flushing."""
    from harmos.lib.seal.guard import TARGETS_KEY
    db.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())


async def _seal_ask(session, obj, event_type: str, **extra) -> None:
    """Seal an ask transition. Caller owns the transaction."""
    from harmos.lib.seal import SealWriter
    from harmos.lib.seal.guard import TARGETS_KEY
    from harmos.lib.seal.mixin import SealedEntityMixin
    session.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())
    for instance in list(session.dirty):
        if isinstance(instance, SealedEntityMixin):
            session.info.setdefault(TARGETS_KEY, set()).add(instance.seal_key())
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(session).append(
        obj, event_type=event_type, actor=_get_seal_actor(), payload=payload)



async def check_rate_limit(auth: AskAuthContext) -> None:
    """Raises RateLimitedError with a human retry line. Anonymous callers
    get the funnel limit; heralds and keys get theirs. The error names the
    class, never the exact budget — budgets are not an attacker's map.

    >>> check_rate_limit(AskAuthContext(client_ip="203.0.113.9")) is None
    True
    """
    cls = ("herald" if auth.herald_id else
           "key" if auth.key_id else "anon")
    limit, window = _RATE_LIMITS[cls]
    ok, retry = await _rate_store.check_own_session(
        f"ask:{auth.principal}", limit, window)
    if not ok:
        _refuse("rate-limited")
        raise RateLimitedError(
            "too many questions too quickly — slow down and retry",
            retry_after_s=int(retry), anonymous=auth.anonymous)


# The non-pipeline doors — each writes or serves rows but never
# generates an answer, so they get their own lighter buckets rather
# than the query budget. Without these walls the feedback and
# telemetry doors are anonymous, unthrottled INSERT paths — a quiet
# table-bloat vector even though every field is length-capped.
_SOFT_LIMITS: Final[Dict[str, Tuple[int, int]]] = {
    # bucket kind → (max calls, window seconds)
    "feedback": (60, 3600),
    "telemetry": (240, 3600),
    "verify": (240, 3600),
}


async def check_soft_limit(kind: str, principal: str) -> None:
    """The lighter wall for feedback / telemetry / verify. Same shared
    store as the query budget, separate bucket namespace so a feedback
    burst never eats the caller's question allowance."""
    limit, window = _SOFT_LIMITS[kind]
    ok, retry = await _rate_store.check_own_session(
        f"ask:{kind}:{principal}", limit, window)
    if not ok:
        _refuse(f"rate-limited-{kind}")
        raise RateLimitedError(
            "too many requests too quickly — slow down and retry",
            retry_after_s=int(retry))


# ==============================================================================
# SECTION 3: CLAIM DECOMPOSITION — the answer, atomized
# ==============================================================================

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“])")
_LIST_LINE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+", re.M)

_TYPE_SIGNALS: List[Tuple[str, Tuple[str, ...]]] = [
    (ClaimType.CODE, ("```", "def ", "function ", "import ", "const ",
                      "var ", "let ", "SELECT ", "sudo ", "npm ", "pip ")),
    (ClaimType.MATH, ("=", "≈", "+", "×", "÷", "sqrt", "integral",
                      "percent", "%")),
    (ClaimType.INSTRUCTION, ("step 1", "first,", "then ", "next,",
                             "finally,", "you should", "you can",
                             "do the following", "follow these")),
    (ClaimType.OPINION, ("i think", "in my view", "arguably", "personally",
                         "it seems", "probably best", "i believe")),
    (ClaimType.PREDICTION, ("will ", "by 20", "is expected to",
                            "forecast", "projected", "is likely to")),
]

_MAX_CLAIMS = 12
_MIN_CLAIM_CHARS = 12


def _classify_claim_type(sentence: str) -> str:
    lower = sentence.lower()
    for claim_type, signals in _TYPE_SIGNALS:
        if any(s in lower for s in signals):
            return claim_type
    return ClaimType.FACT


def decompose_claims(answer: str, domain: str, risk: str
                     ) -> List[Dict[str, Any]]:
    """Split the served answer into atomic checkable claims.

    Method: sentence split + bullet-line split, type classification per
    claim, risk inherited from the query (lifted for instruction/code
    claims in high-risk domains — a wrong STEP hurts more than a wrong
    aside). Capped at _MAX_CLAIMS: the L1 budget is real, and an answer
    with 40 claims gets its 12 most checkable, longest first — the
    weakest-link doctrine means dropping short connective tissue loses
    almost nothing.

    >>> claims = decompose_claims(
    ...     "Step 1: preheat the oven. The oven runs at 200 degrees today.",
    ...     "general", "low")
    >>> len(claims)
    2
    >>> any(c["type"] == ClaimType.INSTRUCTION for c in claims)
    True
    >>> all(c["risk"] == "low" for c in claims)
    True
    """
    if not answer or not answer.strip():
        return []

    blocks = _LIST_LINE.split(answer)
    sentences: List[str] = []
    for block in blocks:
        sentences.extend(s for s in _SENTENCE_SPLIT.split(block) if s)

    cleaned: List[str] = []
    for s in sentences:
        s = s.strip().strip("-*• ")
        if len(s) >= _MIN_CLAIM_CHARS:
            cleaned.append(s[:400])

    cleaned.sort(key=len, reverse=True)
    cleaned = cleaned[:_MAX_CLAIMS]

    claims: List[Dict[str, Any]] = []
    for idx, text in enumerate(cleaned):
        ctype = _classify_claim_type(text)
        crisk = risk
        if (ctype in (ClaimType.INSTRUCTION, ClaimType.CODE)
                and risk == AskRisk.LOW
                and domain in (AskDomain.HEALTH, AskDomain.SAFETY,
                               AskDomain.FINANCE)):
            crisk = AskRisk.MEDIUM
        claims.append({
            "idx": idx,
            "text": text,
            "text_hash": sha512_hex(text.encode("utf-8")),
            "type": ctype,
            "risk": crisk,
        })
    return claims


# ==============================================================================
# SECTION 4: CLAIM-EVIDENCE BINDING — which sources back which claims
# ==============================================================================

def bind_claims_to_evidence(claims: List[Dict[str, Any]],
                            bundle: EvidenceBundle
                            ) -> List[Dict[str, Any]]:
    """Attach supporting/contradicting source urls to each claim and set
    its support posture.

    The L1 binding is honest about its method: stance-tagged items from
    the retriever, claim-term overlap, and tier discipline read from the
    named constants — T5 items never enter the binding pool at all, and
    T4-only support reads as MIXED because a weak tier never carries a
    claim alone. A claim with no overlapping evidence is UNKNOWN — and
    UNKNOWN claims drag the verdict toward CHECK, per the aggregation
    doctrine.

    >>> empty = EvidenceBundle(query_id="q-demo", available=False, items=[])
    >>> bound = bind_claims_to_evidence(
    ...     [{"idx": 0, "text": "Roses need water to cross borders.",
    ...       "text_hash": "ab", "type": ClaimType.FACT, "risk": "low"}],
    ...     empty)
    >>> bound[0]["support"] == ClaimSupport.UNKNOWN
    True
    >>> bound[0]["sources"]
    []
    """
    if not bundle.available or not bundle.items:
        for c in claims:
            c.update({"support": ClaimSupport.UNKNOWN,
                      "confidence": GradeLevel.UNKNOWN,
                      "freshness": FreshnessState.UNKNOWN,
                      "sources": [], "contradictions": []})
        return claims

    usable = [i for i in bundle.items if i.tier not in EXCLUDED_FROM_BINDING]

    for c in claims:
        terms = {w for w in re.findall(r"[a-z]{4,}", c["text"].lower())}
        supports: List[str] = []
        contradicts: List[str] = []
        tiers_seen: List[str] = []
        for item in usable:
            snippet_words = set(re.findall(r"[a-z]{4,}",
                                           item.snippet.lower()))
            if len(terms & snippet_words) < 2:
                continue
            tiers_seen.append(item.tier)
            if item.stance == "contradicts":
                contradicts.append(item.url)
            elif item.stance == "supports":
                supports.append(item.url)
            else:
                supports.append(item.url)  # topical overlap without
                                           # negation reads as weak support

        strong = any(t in STRONG_SOURCE_TIERS for t in tiers_seen)
        if contradicts and not supports:
            support = ClaimSupport.UNSUPPORTED
        elif contradicts and supports:
            support = ClaimSupport.MIXED
        elif supports and strong:
            support = ClaimSupport.SUPPORTED
        elif supports:
            support = ClaimSupport.MIXED   # weak-tier-only support
        else:
            support = ClaimSupport.UNKNOWN

        confidence = (GradeLevel.HIGH if support == ClaimSupport.SUPPORTED
                      else GradeLevel.MEDIUM if support == ClaimSupport.MIXED
                      else GradeLevel.LOW if support == ClaimSupport.UNSUPPORTED
                      else GradeLevel.UNKNOWN)

        c.update({
            "support": support,
            "confidence": confidence,
            "freshness": bundle.worst_freshness(),
            "sources": supports[:6],
            "contradictions": contradicts[:6],
        })
    return claims


def claim_assessments(claims: List[Dict[str, Any]]) -> List[ClaimAssessment]:
    """Adapt the persisted claim dicts into the verdict engine's
    assessment objects — the boundary where pipeline shape becomes
    policy shape.

    >>> assessments = claim_assessments([{
    ...     "support": ClaimSupport.SUPPORTED,
    ...     "confidence": GradeLevel.HIGH,
    ...     "freshness": FreshnessState.CURRENT,
    ...     "risk": "low", "type": ClaimType.FACT}])
    >>> len(assessments)
    1
    """
    return [
        ClaimAssessment(
            support=c.get("support", ClaimSupport.UNKNOWN),
            confidence=c.get("confidence", GradeLevel.UNKNOWN),
            freshness=c.get("freshness", FreshnessState.UNKNOWN),
            risk=c.get("risk", AskRisk.LOW),
            claim_type=c.get("type", ClaimType.FACT),
            t12_sources=0,   # per-claim tier counts are in sources[];
            t45_sources=0,   # the bundle-level counts drive the gates
            contradictions=len(c.get("contradictions", [])),
        ) for c in claims
    ]


# ==============================================================================
# SECTION 5: MODEL ROUTING + GENERATION — the answer's origin
# ==============================================================================

@dataclass
class GeneratedAnswer:
    """The upstream leg's output, honestly attributed."""
    text: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: float = 0.0
    cost_usd: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "model": self.model, "provider": self.provider,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "latency_ms": self.latency_ms, "cost_usd": self.cost_usd,
        }


def configured_legs() -> List[str]:
    """Which answer legs are configured RIGHT NOW. The cascade alias in
    the proxy plane shares this doctrine: an unconfigured provider is
    listed nowhere."""
    legs: List[str] = []
    if settings.HARMOS_INFERENCE_BASE and settings.HARMOS_INFERENCE_KEY:
        legs.append("gateway")
    if settings.ANTHROPIC_API_KEY:
        legs.append("anthropic")
    if settings.OPENAI_API_KEY:
        legs.append("openai")
    return legs


async def _generate_anthropic(question: str) -> GeneratedAnswer:
    import httpx
    model = settings.ANTHROPIC_HAIKU_MODEL
    payload = {
        "model": model,
        "max_tokens": 900,
        "system": ("Answer the user's question directly, completely, and "
                   "in plain language. No preamble, no disclaimers about "
                   "being an AI, no bullet-point filler. If you do not "
                   "know, say exactly that."),
        "messages": [{"role": "user", "content": question}],
    }
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.ANTHROPIC_API_KEY,
                     "anthropic-version": "2023-06-01"},
            json=payload)
        resp.raise_for_status()
        data = resp.json()
    text = "".join(b.get("text", "") for b in data.get("content", [])
                   if isinstance(b, dict))
    usage = data.get("usage", {}) or {}
    return GeneratedAnswer(
        text=text.strip(), model=model, provider="anthropic",
        prompt_tokens=int(usage.get("input_tokens") or 0),
        completion_tokens=int(usage.get("output_tokens") or 0),
        latency_ms=round((time.perf_counter() - start) * 1000.0, 2))


async def _generate_openai(question: str) -> GeneratedAnswer:
    import httpx
    model = settings.OPENAI_DEFAULT_MODEL
    payload = {
        "model": model,
        "max_tokens": 900,
        "messages": [
            {"role": "system",
             "content": ("Answer the user's question directly, completely, "
                         "and in plain language. No preamble, no "
                         "disclaimers about being an AI. If you do not "
                         "know, say exactly that.")},
            {"role": "user", "content": question},
        ],
    }
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json=payload)
        resp.raise_for_status()
        data = resp.json()
    choice = (data.get("choices") or [{}])[0]
    text = (choice.get("message") or {}).get("content", "")
    usage = data.get("usage", {}) or {}
    return GeneratedAnswer(
        text=text.strip(), model=model, provider="openai",
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        latency_ms=round((time.perf_counter() - start) * 1000.0, 2))


async def _generate_gateway(question: str) -> GeneratedAnswer:
    """Local inference leg. Base and key are config slots with no default,
    so an unconfigured gateway is absent from configured_legs() instead of
    silently falling back to a vendor (Part 4.1/4.3)."""
    import httpx
    base = settings.HARMOS_INFERENCE_BASE.rstrip("/")
    payload: Dict[str, Any] = {
        "max_tokens": 900,
        "messages": [
            {"role": "system",
             "content": ("Answer the user's question directly, completely, "
                         "and in plain language. No preamble, no "
                         "disclaimers about being an AI. If you do not "
                         "know, say exactly that.")},
            {"role": "user", "content": question},
        ],
    }
    if settings.HARMOS_INFERENCE_MODEL:
        payload["model"] = settings.HARMOS_INFERENCE_MODEL
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            base + "/chat/completions",
            headers={"Authorization": "Bearer " + settings.HARMOS_INFERENCE_KEY},
            json=payload)
        resp.raise_for_status()
        data = resp.json()
    choice = (data.get("choices") or [{}])[0]
    text = (choice.get("message") or {}).get("content", "")
    usage = data.get("usage", {}) or {}
    return GeneratedAnswer(
        text=text.strip(),
        model=str(data.get("model") or settings.HARMOS_INFERENCE_MODEL or "gateway"),
        provider="gateway",
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        latency_ms=round((time.perf_counter() - start) * 1000.0, 2))


# ==============================================================================
# CONSENSUS PANEL — independent legs on consequential asks (D158 §2)
# ==============================================================================

CONSEQUENTIAL_RISKS: Final = frozenset({"medium", "high", "critical"})


def consensus_panel_models() -> List[str]:
    """The configured panel, de-duplicated, order kept."""
    seen: List[str] = []
    for raw in settings.HARMOS_CONSENSUS_MODELS.split(","):
        model = raw.strip()
        if model and model not in seen:
            seen.append(model)
    return seen


async def _generate_panel_leg(question: str, model: str) -> GeneratedAnswer:
    """One independent leg: same question, same instructions, its own model."""
    import httpx
    base = settings.HARMOS_CONSENSUS_BASE.rstrip("/")
    headers = ({"Authorization": "Bearer " + settings.HARMOS_CONSENSUS_KEY}
               if settings.HARMOS_CONSENSUS_KEY else {})
    payload: Dict[str, Any] = {
        "model": model, "max_tokens": 900, "temperature": 0.0,
        "messages": [
            {"role": "system",
             "content": ("Answer the user's question directly, completely, "
                         "and in plain language. No preamble, no "
                         "disclaimers about being an AI. If you do not "
                         "know, say exactly that.")},
            {"role": "user", "content": question},
        ],
    }
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=settings.HARMOS_CONSENSUS_TIMEOUT_S) as client:
        resp = await client.post(base + "/chat/completions", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
    if not text.strip():
        raise AskUpstreamError("consensus leg returned an empty answer", model=model)
    usage = data.get("usage", {}) or {}
    return GeneratedAnswer(
        text=text.strip(), model=str(data.get("model") or model), provider="consensus",
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        latency_ms=round((time.perf_counter() - start) * 1000.0, 2))


_JUDGE_LABELS: Final = ("AGREE", "PARTIAL", "CONFLICT")
# Unit-bearing quantities, normalised to one base unit per dimension.
_UNITS: Final = {
    "mcg": ("mass", 1e-6), "µg": ("mass", 1e-6), "ug": ("mass", 1e-6),
    "mg": ("mass", 1e-3), "milligram": ("mass", 1e-3), "milligrams": ("mass", 1e-3),
    "g": ("mass", 1.0), "gram": ("mass", 1.0), "grams": ("mass", 1.0),
    "kg": ("mass", 1e3), "kilogram": ("mass", 1e3), "kilograms": ("mass", 1e3),
    "ml": ("volume", 1e-3), "millilitre": ("volume", 1e-3), "milliliter": ("volume", 1e-3),
    "millilitres": ("volume", 1e-3), "milliliters": ("volume", 1e-3),
    "l": ("volume", 1.0), "litre": ("volume", 1.0), "liter": ("volume", 1.0),
    "litres": ("volume", 1.0), "liters": ("volume", 1.0),
    "%": ("percent", 1.0), "percent": ("percent", 1.0),
}
_QUANTITY = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(%|[A-Za-zµ]+)")


def _quantities(text: str) -> Dict[str, frozenset]:
    """{dimension: {normalised values}} for every unit-bearing number stated."""
    out: Dict[str, set] = {}
    for raw, unit in _QUANTITY.findall(text):
        spec = _UNITS.get(unit.lower())
        if spec is None:
            continue
        try:
            value = float(raw.replace(",", "")) * spec[1]
        except ValueError:
            continue
        out.setdefault(spec[0], set()).add(round(value, 9))
    return {dim: frozenset(vals) for dim, vals in out.items()}


def _quantity_ruling(first: str, second: str) -> Optional[str]:
    """Deterministic: CONFLICT when both state one value of a dimension and they
    differ by more than 1%; MISMATCH when stated value sets differ otherwise;
    None when nothing comparable is stated."""
    qa, qb = _quantities(first), _quantities(second)
    shared = set(qa) & set(qb)
    if not shared:
        return None
    for dim in shared:
        a_vals, b_vals = qa[dim], qb[dim]
        if len(a_vals) == 1 and len(b_vals) == 1:
            a, b = next(iter(a_vals)), next(iter(b_vals))
            if abs(a - b) > 0.01 * max(abs(a), abs(b)):
                return "CONFLICT"
        elif not (a_vals & b_vals):
            return "MISMATCH"
    return "MATCH"


async def _judge_pair(question: str, first: str, second: str) -> str:
    """One adjudication: do two answers agree on their core claim?"""
    import httpx
    base = settings.HARMOS_CONSENSUS_BASE.rstrip("/")
    headers = ({"Authorization": "Bearer " + settings.HARMOS_CONSENSUS_KEY}
               if settings.HARMOS_CONSENSUS_KEY else {})
    prompt = ("You compare two answers to the same question. Reply with exactly one "
              "word: AGREE if both state the same core facts (wording may differ), "
              "CONFLICT if they contradict each other on any core fact, number or "
              "yes/no, PARTIAL otherwise.\n\n"
              f"QUESTION: {question}\n\nANSWER A: {first}\n\nANSWER B: {second}")
    # Measured 2026-11-15: a judge needs room to reason. gpt-oss:120b at
    # reasoning_effort "low" ruled 4,000 vs 8,000 mg CONFLICT and 4,000 mg vs
    # "4 grams" AGREE; aegis:40b with no reasoning answered neither format.
    payload = {"model": settings.HARMOS_CONSENSUS_JUDGE_MODEL, "temperature": 0.0,
               "max_tokens": 600, "reasoning_effort": "low",
               "messages": [{"role": "user", "content": prompt}]}
    async with httpx.AsyncClient(timeout=settings.HARMOS_CONSENSUS_TIMEOUT_S) as client:
        resp = await client.post(base + "/chat/completions", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
    words = [re.sub(r"[^A-Z]", "", w.upper()) for w in text.split()]
    word = next((w for w in reversed(words) if w in _JUDGE_LABELS), "")
    if word not in _JUDGE_LABELS:
        raise AskUpstreamError("consensus judge gave no label", reply=text[:80])
    return word


async def adjudicate(question: str, answers: List[str]) -> Tuple[str, Dict[str, Any]]:
    """Judge each panel answer against the primary; aggregate strictly.

    Any CONFLICT -> conflict. All AGREE -> agree. Anything else -> partial.
    The quantity guard is deterministic and outranks the judge: two answers
    stating one value each of the same dimension (mass, volume, percent) that
    differ by >1% are CONFLICT whatever the judge said; differing value sets
    downgrade AGREE to PARTIAL. Unit-less numbers are not compared.
    """
    import asyncio
    rulings = await asyncio.gather(*(_judge_pair(question, answers[0], other)
                                     for other in answers[1:]))
    guarded, quantity = [], []
    for other, ruling in zip(answers[1:], rulings):
        q = _quantity_ruling(answers[0], other)
        quantity.append(q)
        if q == "CONFLICT":
            ruling = "CONFLICT"
        elif q == "MISMATCH" and ruling == "AGREE":
            ruling = "PARTIAL"
        guarded.append(ruling)
    if "CONFLICT" in guarded:
        verdict = "conflict"
    elif all(r == "AGREE" for r in guarded):
        verdict = "agree"
    else:
        verdict = "partial"
    return verdict, {"judge_model": settings.HARMOS_CONSENSUS_JUDGE_MODEL,
                     "rulings": list(rulings), "quantity_guard": quantity,
                     "after_quantity_guard": guarded}


async def gather_consensus(question: str, primary: GeneratedAnswer, risk: str
                           ) -> Tuple[str, Dict[str, Any], List[str]]:
    """Run the panel and compare >= 2 independent answers.

    Returns (consensus, detail, models_used). A panel model equal to the
    primary's model is skipped: the same model twice is not independence.
    Legs run concurrently; a failed leg is recorded by model, never faked.
    Below two usable answers, consensus is "" (nothing to compare).
    """
    models_used = [primary.model]
    if risk not in CONSEQUENTIAL_RISKS or not settings.HARMOS_CONSENSUS_BASE:
        return "", {}, models_used
    panel = [m for m in consensus_panel_models() if m != primary.model]
    if not panel:
        return "", {"note": "no independent panel model configured"}, models_used
    import asyncio
    results = await asyncio.gather(*(_generate_panel_leg(question, m) for m in panel),
                                   return_exceptions=True)
    answers = [primary.text]
    errors: Dict[str, str] = {}
    for model, result in zip(panel, results):
        if isinstance(result, BaseException):
            errors[model] = f"{type(result).__name__}: {str(result)[:160]}"
            continue
        answers.append(result.text)
        models_used.append(result.model)
    consensus, detail = consensus_from_answers(answers)
    detail = dict(detail, models=list(models_used))
    judge = settings.HARMOS_CONSENSUS_JUDGE_MODEL
    if len(answers) >= 2 and judge and judge not in models_used:
        try:
            consensus, judged = await adjudicate(question, answers)
            detail = dict(detail, method="judged", token_overlap_verdict=detail.get("method"),
                          **judged)
        except Exception as exc:  # the overlap verdict stands; the failure is recorded
            detail["judge_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
    if errors:
        detail["leg_errors"] = errors
    return consensus, detail, models_used


async def generate_answer(question: str) -> GeneratedAnswer:
    """Route to the first configured leg; fall through honestly. No leg
    configured → AskUpstreamError(502), and the metrics stream counts it.
    The pipeline never answers from its own imagination."""
    legs = configured_legs()
    if not legs:
        _refuse("upstream-unconfigured")
        raise AskUpstreamError(
            "no answer model is configured — set HARMOS_INFERENCE_BASE "
            "and HARMOS_INFERENCE_KEY for the local gateway, or an "
            "explicit cloud key (ANTHROPIC_API_KEY / OPENAI_API_KEY)",
            configured=legs)
    errors: List[str] = []
    for leg in legs:
        try:
            if leg == "gateway":
                return await _generate_gateway(question)
            if leg == "anthropic":
                return await _generate_anthropic(question)
            return await _generate_openai(question)
        except Exception as exc:
            errors.append(f"{leg}: {str(exc)[:120]}")
    _refuse("upstream-failed")
    raise AskUpstreamError(
        "every configured answer leg failed", legs=legs, errors=errors)


# ==============================================================================
# SECTION 6: THE CACHE — lookup, store, honest aging
# ==============================================================================

class QueryCacheService:
    """The cost moat, under policy discipline.

    Lookup order: normalized hash → TTL gate → serve. Store gate:
    policy allows + scope decided + evidence sealed. A cached verdict
    always carries its sealed age on its face — the card shows
    "verified N hours ago" because a cache that hides its age is a
    lie by omission. And cache hits still verify: the card a hit serves
    carries the same seal it was sealed with, and the same /verify math
    re-proves it. The cache buys speed; it never buys a bypass.
    """

    async def lookup(self, normalized: str,
                     db: Optional[AsyncSession] = None
                     ) -> Optional[AskQueryCacheModel]:
        async with _OwnedSession(db) as (s, _):
            row = (await s.execute(
                select(AskQueryCacheModel).where(
                    AskQueryCacheModel.normalized_hash == normalized)
            )).scalar_one_or_none()
            if row is None or not row.is_fresh():
                return None
            return row

    async def record_hit(self, cache_id: str,
                         db: Optional[AsyncSession] = None) -> None:
        async with _OwnedSession(db) as (s, _):
            row = (await s.execute(
                select(AskQueryCacheModel).where(
                    AskQueryCacheModel.cache_id == cache_id)
            )).scalar_one_or_none()
            if row is not None:
                row.hits = int(row.hits or 0) + 1
                row.last_hit_at = utc_now()
                await s.flush()

    async def store(self, *, normalized: str, question: str, domain: str,
                    risk: str, scope: str, answer: str,
                    decision: VerdictDecision, evidence_root: str,
                    receipt_id: str, privacy_mode: str,
                    db: Optional[AsyncSession] = None
                    ) -> Optional[AskQueryCacheModel]:
        """Store a verdict for reuse. Returns None (honestly) when policy
        forbids caching — the metrics stream counts refusals so the
        cache's hit-rate math stays true."""
        ttl = cache_ttl_for(domain)
        if ttl <= 0:
            _log.debug("harmos.ask.cache_store_refused", reason="zero-ttl",
                       domain=domain)
            return None
        if scope != CacheScope.GLOBAL:
            _log.debug("harmos.ask.cache_store_refused", reason="scope",
                       scope=scope)
            return None
        # UNKNOWN verdicts cache briefly at most — an abstention is a
        # state of the world, not a fact about it.
        if decision.state == VerdictState.UNKNOWN:
            ttl = min(ttl, 3600)

        now = utc_now()
        async with _OwnedSession(db) as (s, _):
            existing = (await s.execute(
                select(AskQueryCacheModel).where(
                    AskQueryCacheModel.normalized_hash == normalized)
            )).scalar_one_or_none()
            exemplar = "" if privacy_mode == PrivacyMode.ZERO else question[:500]
            if existing is not None:
                existing.answer_text = answer
                existing.answer_hash = answer_fingerprint(answer)
                existing.verdict_state = decision.state
                existing.trust = decision.trust
                existing.evidence_strength = decision.evidence_strength
                existing.reasons = decision.reasons
                existing.repair_text = decision.policy_snapshot.get(
                    "_repair_text", "")
                existing.escalation_note = decision.escalation_note
                existing.evidence_root = evidence_root
                existing.receipt_id = receipt_id
                existing.ttl_s = ttl
                existing.expires_at = now + ttl
                if exemplar:
                    existing.question_exemplar = exemplar
                await s.flush()
                return existing

            row = AskQueryCacheModel(
                normalized_hash=normalized,
                domain=domain, risk=risk, scope=scope,
                question_exemplar=exemplar,
                answer_text=answer,
                answer_hash=answer_fingerprint(answer),
                verdict_state=decision.state,
                trust=decision.trust,
                evidence_strength=decision.evidence_strength,
                reasons=decision.reasons,
                repair_text=decision.policy_snapshot.get("_repair_text", ""),
                escalation_note=decision.escalation_note,
                evidence_root=evidence_root,
                receipt_id=receipt_id,
                ttl_s=ttl,
                expires_at=now + ttl,
            )
            s.add(row)
            await s.flush()
            return row


query_cache = QueryCacheService()


# ==============================================================================
# SECTION 7: THE PUBLIC VERIFICATION SURFACE — resolve, verify, walk, seal
# ==============================================================================

def receipt_root(question_hash: str, answer_hash: str, evidence_root: str,
                 prev_hash: str) -> str:
    """The receipt binding formula: sha512(question | answer | evidence | prev).

    Pinned by the persisted format — AskReceiptModel.recompute_root mirrors
    it byte-for-byte and every sealed receipt already on disk carries a
    root computed this way, so a domain tag here would orphan the ledger.
    The tags live on the hashes this module is free to change instead.

    >>> root = receipt_root("aa" * 32, "bb" * 32, "cc" * 32, "")
    >>> len(root)
    64
    >>> receipt_root("aa" * 32, "bb" * 32, "cc" * 32, "") == root
    True
    >>> receipt_root("aa" * 32, "bb" * 32, "cc" * 32, "") != receipt_root(
    ...     "aa" * 32, "bb" * 32, "dd" * 32, "")
    True
    """
    return sha512_hex(
        f"{question_hash}|{answer_hash}|{evidence_root}|{prev_hash}".encode())


@dataclass
class ResolvedReceipt:
    """A receipt's signed fields, lifted from the row a stranger asked about.

    Everything here is what the seal covers; nothing here is the question
    or answer text — a public verification sees hashes, verdict and
    attestation, never content.
    """
    receipt_id: str
    query_id: str
    question_hash: str
    answer_hash: str
    evidence_root: str
    merkle_root: str
    prev_hash: str
    nonce: str
    signature: str
    public_key: str
    signed_at: float
    verdict_state: str
    level_served: str
    visibility: str
    domain: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "receipt_id": self.receipt_id,
            "query_id": self.query_id,
            "question_hash": self.question_hash,
            "answer_hash": self.answer_hash,
            "evidence_root": self.evidence_root,
            "merkle_root": self.merkle_root,
            "prev_hash": self.prev_hash,
            "verdict_state": self.verdict_state,
            "level_served": self.level_served,
            "visibility": self.visibility,
            "domain": self.domain,
            "signed_at": self.signed_at,
        }


class ReceiptResolver:
    """Looks up a receipt by id and returns its signed fields.

    The visibility ladder is the resolver's whole politics: a private
    receipt answers exactly like a missing one, because the existence of
    the seal is itself private. Unlisted resolves by link; public
    resolves and lists.
    """

    @staticmethod
    def visibility_allows(visibility: Optional[str]) -> bool:
        """Empty and private both answer like missing — the stranger learns nothing.

        >>> (ReceiptResolver.visibility_allows("public"),
        ...  ReceiptResolver.visibility_allows("unlisted"),
        ...  ReceiptResolver.visibility_allows("private"),
        ...  ReceiptResolver.visibility_allows(""))
        (True, True, False, False)
        """
        if not visibility:
            return False
        return visibility.strip().lower() != "private"

    async def resolve(self, receipt_id: str,
                      db: Optional[AsyncSession] = None
                      ) -> ResolvedReceipt:
        """Lift the receipt row, or refuse. Private and missing refuse identically."""
        async with _OwnedSession(db) as (s, _):
            row = (await s.execute(
                select(AskReceiptModel).where(
                    AskReceiptModel.receipt_id == receipt_id)
            )).scalar_one_or_none()
            if row is None:
                _refuse("receipt-not-found")
                raise ReceiptNotFoundError("receipt not found",
                                           receipt_id=receipt_id)
            if not self.visibility_allows(row.visibility):
                _refuse("receipt-private")
                raise ReceiptNotFoundError("receipt not found",
                                           receipt_id=receipt_id)
            domain = (await s.execute(
                select(AskQueryModel.domain).where(
                    AskQueryModel.query_id == row.query_id)
            )).scalar_one_or_none() or "general"
            return ResolvedReceipt(
                receipt_id=row.receipt_id,
                query_id=row.query_id,
                question_hash=row.question_hash,
                answer_hash=row.answer_hash,
                evidence_root=row.evidence_root,
                merkle_root=row.merkle_root,
                prev_hash=row.prev_hash or "",
                nonce=row.nonce,
                signature=row.signature,
                public_key=row.public_key,
                signed_at=float(row.signed_at or 0.0),
                verdict_state=row.verdict_state,
                level_served=row.level_served,
                visibility=(row.visibility or "private"),
                domain=domain,
            )


@dataclass
class SignatureCheck:
    """The structured outcome of one signature verification.

    A bare boolean cannot say WHY a signature failed; this can — and a
    refusal that names its reason is an answer a court can read.
    """
    signature_valid: bool
    signature_format_ok: bool
    public_key_format_ok: bool
    digest: str
    reason: str
    revocation_checked: bool = False
    revocation_clear: bool = False
    revocation_reason: str = "revocation not checked: no revocation list was supplied"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.signature_valid,
            "signature_format_ok": self.signature_format_ok,
            "public_key_format_ok": self.public_key_format_ok,
            "digest": self.digest,
            "reason": self.reason,
            "revocation_checked": self.revocation_checked,
            "revocation_clear": self.revocation_clear,
            "revocation_reason": self.revocation_reason,
        }


class SignatureVerifier:
    """Wraps PQCSigner.verify_signature_static and returns a structured result.

    The length gates in front are fast-fails, never substitutes: the real
    check is the lattice verification, and it fails closed on every path.
    The digest formula is pinned by the persisted attestation — the
    receipt library signs exactly this binding, and every sealed receipt
    already carries a signature over it.

    >>> verifier = SignatureVerifier()
    >>> forged = verifier.check(
    ...     receipt_id="rcpt_demo", nonce="n1", question_hash="aa" * 32,
    ...     merkle_root="bb" * 32, signature="00" * 4627,
    ...     public_key="00" * 2592)
    >>> (forged.signature_valid, forged.signature_format_ok,
    ...  forged.public_key_format_ok)
    (False, True, True)
    >>> malformed = verifier.check(
    ...     receipt_id="r", nonce="n", question_hash="aa" * 32,
    ...     merkle_root="bb" * 32, signature="tooshort",
    ...     public_key="00" * 2592)
    >>> (malformed.signature_format_ok, malformed.signature_valid)
    (False, False)
    >>> try:
    ...     verifier.require(forged)
    ... except SignatureVerificationError:
    ...     print("unverified artefact refused")
    unverified artefact refused
    """

    # Every Ask receipt is issued through ExecutionReceipt.create_and_sign, which
    # signs the v2 message with this profile: ML-DSA-87, software-modelled
    # attestation. Ask rows do not store the profile yet, so the verifier pins it.
    ASK_ASSURANCE_PROFILE = AssuranceProfile(
        SignatureScheme.MLDSA87, AttestationBacking.SOFTWARE_MODELLED)

    @classmethod
    def signed_message(cls, receipt_id: str, nonce: str, question_hash: str,
                       merkle_root: str) -> bytes:
        """The exact bytes an Ask receipt signature commits to (receipt v2 framing)."""
        return signed_message_v2(receipt_id, nonce, question_hash, merkle_root,
                                 cls.ASK_ASSURANCE_PROFILE)

    def check(self, *, receipt_id: str, nonce: str, question_hash: str,
              merkle_root: str, signature: str,
              public_key: str,
              revocation_list: Any = None,
              expected_key_class: str = "DEV",
              now: Any = None) -> SignatureCheck:
        refusal: str | None = None
        message: bytes | None = None
        try:
            message = self.signed_message(receipt_id, nonce, question_hash, merkle_root)
        except ValueError as exc:
            refusal = f"binding refused: {exc}"
        digest = hashlib.sha512(message).hexdigest() if message is not None else ""
        sig_format_ok = (isinstance(signature, str)
                         and len(signature) == SIGNATURE_HEX_LENGTH)
        pk_format_ok = (isinstance(public_key, str)
                        and len(public_key) == PUBLIC_KEY_HEX_LENGTH)
        if not sig_format_ok:
            return SignatureCheck(
                False, sig_format_ok, pk_format_ok, digest,
                f"signature must be {SIGNATURE_HEX_LENGTH} hex characters")
        if not pk_format_ok:
            return SignatureCheck(
                False, sig_format_ok, pk_format_ok, digest,
                f"public key must be {PUBLIC_KEY_HEX_LENGTH} hex characters")
        if message is None:
            return SignatureCheck(False, sig_format_ok, pk_format_ok, digest, refusal or "")
        ok = verify_receipt_v2({
            "format_version": RECEIPT_FORMAT_VERSION,
            "receipt_id": receipt_id,
            "nonce": nonce,
            "manifest_hash": question_hash,
            "merkle_root": merkle_root,
            "assurance_profile": self.ASK_ASSURANCE_PROFILE.to_dict(),
            "signature": signature,
            "public_key": public_key,
        })
        from harmos.lib.revocation import check_receipt_key
        rev = check_receipt_key(
            public_key, revocation_list=revocation_list,
            expected_key_class=expected_key_class,
            expected_plane="ask", now=now)
        return SignatureCheck(
            bool(ok), sig_format_ok, pk_format_ok, digest,
            "verified" if ok else
            "signature does not verify under the receipt's public key",
            revocation_checked=rev.checked,
            revocation_clear=rev.clear,
            revocation_reason=rev.reason)

    def check_receipt(self, resolved: ResolvedReceipt, *,
                      revocation_list: Any = None,
                      expected_key_class: str = "DEV",
                      now: Any = None) -> SignatureCheck:
        """Verify a resolved receipt against the key embedded in it."""
        return self.check(
            receipt_id=resolved.receipt_id,
            nonce=resolved.nonce,
            question_hash=resolved.question_hash,
            merkle_root=resolved.merkle_root,
            signature=resolved.signature,
            public_key=resolved.public_key,
            revocation_list=revocation_list,
            expected_key_class=expected_key_class,
            now=now)

    @staticmethod
    def require(check: SignatureCheck) -> None:
        """Strict form: an unverified signature stops the line."""
        if not check.signature_valid:
            raise SignatureVerificationError(
                "receipt signature did not verify under its embedded public key",
                reason=check.reason)


@dataclass
class MerkleStep:
    """One labelled binding on the path from leaf to root."""
    label: str
    value_hex: str
    note: str

    def to_dict(self) -> Dict[str, Any]:
        return {"label": self.label, "value": self.value_hex,
                "note": self.note}


@dataclass
class MerklePathWalk:
    """The walked path, every step labelled, and whether it re-proves."""
    steps: List[MerkleStep]
    root_recomputed: str
    root_recorded: str
    recomputes: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "steps": [step.to_dict() for step in self.steps],
            "root_recomputed": self.root_recomputed,
            "root_recorded": self.root_recorded,
            "recomputes": self.recomputes,
        }


class MerklePathWalker:
    """Walks the inclusion proof from leaf to root, labelling every step.

    The receipt's root is one hash over four bindings, so the "path" is
    the ordered bindings themselves — what was answered, what was asked,
    what evidence stood behind it, and the seal of the receipt before it.
    The walker recomputes the root from those four values exactly as the
    sealer computed it, and a mismatch is tamper, not ambiguity.

    >>> walker = MerklePathWalker()
    >>> root = receipt_root("aa" * 32, "bb" * 32, "cc" * 32, "")
    >>> good = walker.walk(question_hash="aa" * 32, answer_hash="bb" * 32,
    ...                    evidence_root="cc" * 32, prev_hash="",
    ...                    expected_root=root)
    >>> good.recomputes
    True
    >>> [step.label for step in good.steps]
    ['leaf:answer_hash', 'bind:question_hash', 'bind:evidence_root', 'bind:chain_prev']
    >>> bad = walker.walk(question_hash="aa" * 32, answer_hash="bb" * 32,
    ...                   evidence_root="cc" * 32, prev_hash="",
    ...                   expected_root="00" * 32)
    >>> bad.recomputes
    False
    >>> try:
    ...     walker.require(bad)
    ... except MerklePathError:
    ...     print("binding path refused")
    binding path refused
    """

    def walk(self, *, question_hash: str, answer_hash: str,
             evidence_root: str, prev_hash: str,
             expected_root: str) -> MerklePathWalk:
        steps = [
            MerkleStep("leaf:answer_hash", answer_hash,
                       "what was answered"),
            MerkleStep("bind:question_hash", question_hash,
                       "what was asked"),
            MerkleStep("bind:evidence_root", evidence_root,
                       "what evidence stood behind it"),
            MerkleStep("bind:chain_prev", prev_hash or "",
                       "the seal of the receipt before this one"),
        ]
        recomputed = receipt_root(question_hash, answer_hash, evidence_root,
                                  prev_hash)
        return MerklePathWalk(
            steps=steps,
            root_recomputed=recomputed,
            root_recorded=expected_root,
            recomputes=recomputed == expected_root)

    def walk_receipt(self, resolved: ResolvedReceipt) -> MerklePathWalk:
        """Walk a resolved receipt's own bindings against its recorded root."""
        return self.walk(
            question_hash=resolved.question_hash,
            answer_hash=resolved.answer_hash,
            evidence_root=resolved.evidence_root,
            prev_hash=resolved.prev_hash,
            expected_root=resolved.merkle_root)

    @staticmethod
    def require(walk: MerklePathWalk) -> None:
        """Strict form: a path that does not re-prove stops the line."""
        if not walk.recomputes:
            raise MerklePathError(
                "the binding path does not recompute the recorded root",
                root_recorded=walk.root_recorded,
                root_recomputed=walk.root_recomputed)


@dataclass
class MerkleAnchorRecord:
    """The daily fingerprint a receipt's day rolls up into."""
    day: str                     # UTC "YYYY-MM-DD"
    daily_root: str
    block_height: Optional[int]  # honestly None until an outside chain answers
    anchored_at: Optional[float]
    source: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "present": True,
            "day": self.day,
            "daily_root": self.daily_root,
            "block_height": self.block_height,
            "anchored_at": self.anchored_at,
            "status": ("ANCHORED" if self.block_height is not None
                       else "PENDING_EXTERNAL_ANCHOR"),
            "source": self.source,
        }


class DailyAnchorLedger:
    """Daily fingerprints over the sealed ledger, in ledger order.

    The root is real work: every receipt sealed that UTC day, id order,
    one domain-separated digest. The block height is honestly None until
    an external anchor provider is wired to this gateway — the record
    says PENDING_EXTERNAL_ANCHOR rather than inventing a height, because
    a missing anchor is not a failed signature and a fake height is a
    lie in a status field.

    >>> ledger = DailyAnchorLedger()
    >>> ledger.day_of(0.0)
    '1970-01-01'
    >>> root = ledger.compute_daily_root("1970-01-01", ["aa", "bb"])
    >>> len(root)
    64
    >>> ledger.compute_daily_root("1970-01-01", ["aa", "bb"]) == root
    True
    >>> ledger.compute_daily_root("1970-01-01", ["bb", "aa"]) == root
    False
    >>> try:
    ...     DailyAnchorLedger.require(None)
    ... except AnchorMissingError:
    ...     print("anchor absent, verdict unaffected")
    anchor absent, verdict unaffected
    """

    @staticmethod
    def day_of(signed_at: float) -> str:
        """The UTC day a seal belongs to."""
        return datetime.fromtimestamp(signed_at, tz=timezone.utc).strftime(
            "%Y-%m-%d")

    def compute_daily_root(self, day: str,
                           receipt_hashes: List[str]) -> str:
        """Domain-separated digest over the day and its receipt hashes, in order.

        Order is part of the root — the same seals in a different order
        are a different day, and the doctest above proves it.
        """
        payload = day + "|" + "|".join(receipt_hashes)
        return hashlib.sha512(
            DOMAIN_DAILY_ROOT + payload.encode("utf-8")).hexdigest()

    async def anchor_for(self, resolved: ResolvedReceipt,
                         db: Optional[AsyncSession] = None
                         ) -> Optional[MerkleAnchorRecord]:
        """Roll up the receipt's UTC day into its daily fingerprint."""
        day = self.day_of(resolved.signed_at)
        start_dt = datetime.strptime(day, "%Y-%m-%d").replace(
            tzinfo=timezone.utc)
        start = start_dt.timestamp()
        end = (start_dt + timedelta(days=1)).timestamp()
        async with _OwnedSession(db) as (s, _):
            rows = (await s.execute(
                select(AskReceiptModel.receipt_hash)
                .where(AskReceiptModel.signed_at >= start,
                       AskReceiptModel.signed_at < end)
                .order_by(AskReceiptModel.id)
            )).scalars().all()
        if not rows:
            return None
        return MerkleAnchorRecord(
            day=day,
            daily_root=self.compute_daily_root(day, list(rows)),
            block_height=None,
            anchored_at=None,
            source="PENDING_EXTERNAL_ANCHOR")

    @staticmethod
    def require(record: Optional[MerkleAnchorRecord]) -> MerkleAnchorRecord:
        """Strict anchor gate: raises while no outside chain has answered."""
        if record is None or record.block_height is None:
            raise AnchorMissingError(
                "the daily fingerprint has no external anchor yet — the "
                "seal stands on its own; the day binds to an outside chain "
                "when an anchor provider answers",
                day=(record.day if record is not None else ""))
        return record


class VerdictAssembler:
    """Builds the answer card for one receipt verification.

    The card carries: the signature status with its reason, the key
    fingerprint of the answering gateway (or an honest None when no key is
    configured), the labelled Merkle path, the daily root, and the anchor
    block height — which is null until an outside chain answers, and the
    card says so instead of pretending.

    >>> VerdictAssembler.combine_verdict(
    ...     signature_valid=True, path_recomputes=True, chain_intact=True)
    'VERIFIED'
    >>> VerdictAssembler.combine_verdict(
    ...     signature_valid=True, path_recomputes=True, chain_intact=False)
    'COMPROMISED'
    >>> resolved = ResolvedReceipt(
    ...     receipt_id="rcpt_demo", query_id="q_demo",
    ...     question_hash="aa" * 32, answer_hash="bb" * 32,
    ...     evidence_root="cc" * 32,
    ...     merkle_root=receipt_root("aa" * 32, "bb" * 32, "cc" * 32, ""),
    ...     prev_hash="", nonce="n1", signature="00" * 4627,
    ...     public_key="00" * 2592, signed_at=0.0, verdict_state="approve",
    ...     level_served="l1", visibility="public", domain="general")
    >>> card = verdict_assembler.assemble(resolved, chain_intact=True,
    ...                                   anchor=None)
    >>> card["verify_verdict"]
    'COMPROMISED'
    >>> card["checks"]["merkle_root_recomputes"]
    True
    >>> card["daily_anchor"]["present"]
    False
    """

    def __init__(self, verifier: Optional[SignatureVerifier] = None,
                 walker: Optional[MerklePathWalker] = None) -> None:
        self.verifier = verifier or signature_verifier
        self.walker = walker or merkle_path_walker

    @staticmethod
    def combine_verdict(*, signature_valid: bool, path_recomputes: bool,
                        chain_intact: bool, revocation_clear: bool = False) -> str:
        """VERIFIED only when every seal check re-proves, revocation included.
        The anchor never enters this — a missing anchor is not a failed
        signature. An unchecked revocation is not a clear one (G3)."""
        if signature_valid and path_recomputes and chain_intact and revocation_clear:
            return VerifySealVerdict.VERIFIED.value
        return VerifySealVerdict.COMPROMISED.value

    def assemble(self, resolved: ResolvedReceipt, *, chain_intact: bool,
                 anchor: Optional[MerkleAnchorRecord],
                 appeal_note: str = "",
                 answering_fingerprint: Optional[str] = None,
                 revocation_list: Any = None,
                 expected_key_class: str = "DEV",
                 now: Any = None
                 ) -> Dict[str, Any]:
        """One place defines the verification card's shape — the same
        doctrine as _result_from_parts on the answer side. Legacy keys
        keep their exact names; the new keys extend, never replace."""
        sig_check = self.verifier.check_receipt(
            resolved, revocation_list=revocation_list,
            expected_key_class=expected_key_class, now=now)
        walk = self.walker.walk_receipt(resolved)
        verdict = self.combine_verdict(
            signature_valid=sig_check.signature_valid,
            path_recomputes=walk.recomputes,
            chain_intact=chain_intact,
            revocation_clear=sig_check.revocation_clear)
        if verdict == VerifySealVerdict.COMPROMISED.value:
            _log.warning("harmos.ask.seal_compromised",
                         receipt_id=resolved.receipt_id,
                         reason=sig_check.reason)
        return {
            # legacy flat keys — byte-for-byte the names the router serves
            "ok": True,
            "receipt_id": resolved.receipt_id,
            "verdict_state": resolved.verdict_state,
            "level_served": resolved.level_served,
            "signed_at": resolved.signed_at,
            "created_at": resolved.signed_at,
            "domain": resolved.domain or "general",
            "merkle_root": resolved.merkle_root,
            "prev_hash": resolved.prev_hash,
            "signature": resolved.signature,
            "signer": resolved.public_key,
            "checks": {
                "merkle_root_recomputes": walk.recomputes,
                "chain_linkage_intact": bool(chain_intact),
                "signature_valid": sig_check.signature_valid,
                "revocation_checked": sig_check.revocation_checked,
                "revocation_clear": sig_check.revocation_clear,
            },
            "all_checks_pass": verdict == VerifySealVerdict.VERIFIED.value,
            "question_hash": resolved.question_hash,
            "answer_hash": resolved.answer_hash,
            "evidence_root": resolved.evidence_root,
            "appeal_note": appeal_note,
            "attestation": {
                "algorithm": "ML-DSA-87",
                "public_key": resolved.public_key,
            },
            # the verification surface, added by this rewrite
            "verify_verdict": verdict,
            "signature_status": sig_check.to_dict(),
            "key_fingerprint": answering_fingerprint,
            "merkle_path": walk.to_dict(),
            "daily_anchor": (anchor.to_dict() if anchor is not None else {
                "present": False,
                "day": "",
                "daily_root": "",
                "block_height": None,
                "status": "NO_LEDGER_ROWS",
            }),
        }


@dataclass
class SealedAnswer:
    """The verification answer's own seal — the answer is a receipt too."""
    digest: str
    signature: str
    public_key: str
    fingerprint: str
    algorithm: str = "ML-DSA-87"
    sealed_at: float = 0.0

    def verify(self) -> Tuple[bool, str]:
        """Real verification of this seal; fails closed, never raises.

        >>> forged = SealedAnswer(digest="ab" * 32, signature="00" * 4627,
        ...                       public_key="00" * 2592,
        ...                       fingerprint="00" * 8)
        >>> forged.verify()[0]
        False
        """
        if not isinstance(self.signature, str) or \
                len(self.signature) != SIGNATURE_HEX_LENGTH:
            return False, f"signature must be {SIGNATURE_HEX_LENGTH} hex characters"
        if not isinstance(self.public_key, str) or \
                len(self.public_key) != PUBLIC_KEY_HEX_LENGTH:
            return False, f"public key must be {PUBLIC_KEY_HEX_LENGTH} hex characters"
        if PQCSigner.verify_signature_static(
                self.digest, self.signature, self.public_key,
                SIG_CONTEXT_ANSWER_SEAL):
            return True, "answer seal verified"
        return False, "signature does not verify under the recorded public key"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "digest": self.digest,
            "signature": self.signature,
            "public_key": self.public_key,
            "fingerprint": self.fingerprint,
            "algorithm": self.algorithm,
            "sealed_at": self.sealed_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SealedAnswer:
        """Parse a sealed answer off the wire, tolerating absent optionals."""
        return cls(
            digest=str(data.get("digest", "")),
            signature=str(data.get("signature", "")),
            public_key=str(data.get("public_key", "")),
            fingerprint=str(data.get("fingerprint", "")),
            algorithm=str(data.get("algorithm", "ML-DSA-87")),
            sealed_at=float(data.get("sealed_at") or 0.0))


class AnswerSealer:
    """Seals the assembled verdict so the answer itself is a receipt.

    Signing is randomized — two seals of the same card differ — so the
    answer's identity lives in the digest, never in byte-comparing
    signatures. The digest commits to the card exactly as assembled,
    before the seal block is attached; strip ``sealed_answer`` and
    ``seal_note`` to re-derive the payload. A missing signing key raises
    KeyNotConfiguredError: the gateway refuses to hand out an unsealed
    answer and pretend it was sealed.

    >>> AnswerSealer.canonical_payload({"b": 2, "a": [1, 2]})
    '{"a":[1,2],"b":2}'
    >>> import os
    >>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
    >>> try:
    ...     AnswerSealer().seal({"ok": True})
    ... except KeyNotConfiguredError:
    ...     print("no signing key configured; answer left unsealed, caller told")
    ... finally:
    ...     if saved is not None:
    ...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
    no signing key configured; answer left unsealed, caller told
    >>> fake = {"ok": True, "sealed_answer": {"digest": "cd" * 32,
    ...         "signature": "00" * 4627, "public_key": "00" * 2592}}
    >>> AnswerSealer().verify_response(fake)[0]
    False
    """

    def __init__(self, signer: Optional[PQCSigner] = None) -> None:
        self._signing = _SigningContext(signer)

    @staticmethod
    def canonical_payload(card: Mapping[str, Any]) -> str:
        """Deterministic serialization — the seal commits to exactly these bytes."""
        return json.dumps(card, sort_keys=True, separators=(",", ":"),
                          default=str)

    @property
    def configured(self) -> bool:
        """True when a signer is injected or HARMOS_PQC_PRIVATE_KEY is set."""
        return self._signing.is_resolved or _signing_key_configured()

    def fingerprint_if_available(self) -> Optional[str]:
        """The answering key's fingerprint, or None when no key is configured."""
        if not self.configured:
            return None
        return _fingerprint_text(self._signing.resolve().fingerprint)

    def seal(self, card: Dict[str, Any]) -> SealedAnswer:
        """Sign the card's canonical payload with the one real signer."""
        payload = self.canonical_payload(card)
        digest = hashlib.sha512(
            DOMAIN_ANSWER_SEAL + payload.encode("utf-8")).digest()
        signer = self._signing.resolve()
        signature = signer.sign(digest, SIG_CONTEXT_ANSWER_SEAL)
        return SealedAnswer(
            digest=digest.hex(),
            signature=signature,
            public_key=signer.public_key_hex,
            fingerprint=_fingerprint_text(signer.fingerprint),
            sealed_at=utc_now())

    @classmethod
    def payload_of(cls, response: Mapping[str, Any]) -> str:
        """Re-derive the canonical payload from a served response — strip
        the seal block first, since the seal never covers itself."""
        stripped = {k: v for k, v in response.items()
                    if k not in ("sealed_answer", "seal_note")}
        return cls.canonical_payload(stripped)

    def verify_response(self, response: Mapping[str, Any]) -> Tuple[bool, str]:
        """Full round-trip check of a served verification answer, no DB needed."""
        sealed = response.get("sealed_answer")
        if not isinstance(sealed, Mapping):
            return False, "the response carries no sealed answer"
        digest = hashlib.sha512(
            DOMAIN_ANSWER_SEAL + self.payload_of(response).encode("utf-8")
        ).hexdigest()
        if not secrets.compare_digest(digest, str(sealed.get("digest", ""))):
            return False, "the seal's digest does not match the response payload"
        return SealedAnswer.from_dict(sealed).verify()


receipt_resolver = ReceiptResolver()
signature_verifier = SignatureVerifier()
merkle_path_walker = MerklePathWalker()
daily_anchor_ledger = DailyAnchorLedger()
verdict_assembler = VerdictAssembler()
answer_sealer = AnswerSealer()


# ==============================================================================
# SECTION 8: THE RECEIPT SEALER — sign, chain, persist, verify
# ==============================================================================

class AskReceiptService:
    """One sealed row per answered query — the proxy plane's receipt
    doctrine extended to verdicts. The chain:

        question_hash = sha512(raw question)
        answer_hash   = sha512(served or repaired answer)
        evidence_root = merkle over the query's evidence snippet hashes
        merkle_root   = sha512(question | answer | evidence | prev_hash)
        receipt_hash  = domain-tagged sha512(id | nonce | root | ts)

    The signature binds receipt_id + nonce + manifest(question_hash) +
    root via the same PQCSigner / ExecutionReceipt pair the proxy uses —
    one signer, one attestation format, two planes. The signer reads
    HARMOS_PQC_PRIVATE_KEY on first use; a missing key refuses the seal
    instead of minting an unsigned receipt.
    """

    def __init__(self, *,
                 signer: Optional[PQCSigner] = None,
                 resolver: Optional[ReceiptResolver] = None,
                 signature_verifier: Optional[SignatureVerifier] = None,
                 path_walker: Optional[MerklePathWalker] = None,
                 anchor_ledger: Optional[DailyAnchorLedger] = None,
                 verdict_assembler: Optional[VerdictAssembler] = None,
                 answer_sealer: Optional[AnswerSealer] = None) -> None:
        # The F9 fix: no settings seed, no fallback. First use resolves
        # HARMOS_PQC_PRIVATE_KEY; an absent key raises KeyNotConfiguredError.
        self._signing = _SigningContext(signer)
        self.resolver = resolver or receipt_resolver
        self.signature_verifier = signature_verifier or signature_verifier
        self.path_walker = path_walker or merkle_path_walker
        self.anchor_ledger = anchor_ledger or daily_anchor_ledger
        self.verdict_assembler = verdict_assembler or verdict_assembler
        self.answer_sealer = answer_sealer or answer_sealer

    @property
    def signer(self) -> PQCSigner:
        """The one real signer; resolves HARMOS_PQC_PRIVATE_KEY on first use."""
        return self._signing.resolve()

    def describe(self) -> Dict[str, Any]:
        """Operational honesty for the ops page: what is wired, what is configured."""
        return {
            "signing_algorithm": "ML-DSA-87",
            "signing_key_configured": (self._signing.is_resolved
                                        or _signing_key_configured()),
            "signing_key_source": PQC_SIGNING_KEY_ENV,
            "resolver": type(self.resolver).__name__,
            "verifier": type(self.signature_verifier).__name__,
            "path_walker": type(self.path_walker).__name__,
            "anchor_ledger": type(self.anchor_ledger).__name__,
            "verdict_assembler": type(self.verdict_assembler).__name__,
            "answer_sealer": type(self.answer_sealer).__name__,
        }

    async def _chain_head(self, s: AsyncSession) -> str:
        row = (await s.execute(
            select(AskReceiptModel.receipt_hash)
            .order_by(desc(AskReceiptModel.id)).limit(1)
        )).scalar_one_or_none()
        return row or ""

    async def seal(self, *, query: AskQueryModel, decision: VerdictDecision,
                   evidence_root: str, answer_text: str,
                   db: Optional[AsyncSession] = None
                   ) -> AskReceiptModel:
        """Write the receipt. Called on every SERVED path — approval,
        abstention, refusal-shaped UNKNOWN. The seal covers what was
        asked, what was answered, what evidence stood behind it, and
        what verdict was given. Nothing else exists — and without a
        signing key, nothing at all exists: the seal is refused."""
        if not self._signing.is_resolved and not _signing_key_configured():
            _refuse("signing-key-missing")
            _log.error("harmos.ask.seal_refused",
                       reason="no signing key configured",
                       query_id=query.query_id)
            raise KeyNotConfiguredError(
                f"{PQC_SIGNING_KEY_ENV} is not set; refusing to mint an "
                f"unsigned receipt")
        async with _OwnedSession(db) as (s, _):
            prev_hash = await self._chain_head(s)
            q_hash = query.question_hash
            a_hash = answer_fingerprint(answer_text)
            merkle_root = receipt_root(q_hash, a_hash, evidence_root,
                                       prev_hash)

            receipt_id = f"rcpt_{secrets.token_hex(12)}"
            verdict = ConclaveVerdict(
                status=decision.state.upper(),
                confidence_score={"high": 90, "medium": 60, "low": 30}.get(
                    decision.trust, 0),
                red_team_risk=0,
                compliance_risk=0,
                reality_check_status="SEALED",
                reasoning="; ".join(decision.reasons[:3])[:500])
            receipt = ExecutionReceipt.create_and_sign(
                receipt_id=receipt_id,
                agent_id=query.herald_id or "anonymous",
                action={
                    "type": "ask_verification",
                    "query_id": query.query_id,
                    "domain": query.domain,
                    "risk": query.risk,
                    "level": query.level_served,
                    "model_served": query.model_served,
                },
                verdict=verdict,
                manifest_hash=q_hash,
                merkle_root=merkle_root,
                signer=self.signer,
            )
            signed = receipt.to_dict()

            row = AskReceiptModel(
                receipt_id=receipt_id,
                query_id=query.query_id,
                herald_id=query.herald_id,
                question_hash=q_hash,
                answer_hash=a_hash,
                evidence_root=evidence_root,
                verdict_state=decision.state,
                level_served=query.level_served,
                merkle_root=merkle_root,
                prev_hash=prev_hash,
                nonce=receipt.nonce,
                signature=signed["cryptographic_attestation"]["signature"],
                public_key=signed["cryptographic_attestation"]["public_key"],
                signed_at=utc_now(),
            )
            # receipt_hash is opaque, stored once and never recomputed, so
            # new rows carry the domain tag while existing rows keep their
            # stored values untouched — the chain links by value, not formula.
            row.receipt_hash = sha512_hex(
                DOMAIN_RECEIPT_HASH
                + f"{receipt_id}|{receipt.nonce}|{merkle_root}"
                  f"|{row.signed_at:.6f}".encode())
            s.add(row)
            await s.flush()
            await _seal_ask(s, row, "ASK_RECEIPT_SEALED",
                            receipt_hash=row.receipt_hash,
                            verdict_state=str(row.verdict_state),
                            level_served=row.level_served)
            return row

    async def get_by_query(self, query_id: str,
                           db: Optional[AsyncSession] = None
                           ) -> Optional[AskReceiptModel]:
        async with _OwnedSession(db) as (s, _):
            return (await s.execute(
                select(AskReceiptModel).where(
                    AskReceiptModel.query_id == query_id)
                .order_by(desc(AskReceiptModel.id)).limit(1)
            )).scalar_one_or_none()

    async def get(self, receipt_id: str,
                  db: Optional[AsyncSession] = None
                  ) -> AskReceiptModel:
        async with _OwnedSession(db) as (s, _):
            row = (await s.execute(
                select(AskReceiptModel).where(
                    AskReceiptModel.receipt_id == receipt_id)
            )).scalar_one_or_none()
            if row is None:
                _refuse("receipt-not-found")
                raise ReceiptNotFoundError("receipt not found",
                                           receipt_id=receipt_id)
            return row

    async def _chain_link_intact(self, prev_hash: str,
                                 db: Optional[AsyncSession] = None) -> bool:
        """The predecessor's seal exists in the ledger — or this is the genesis row."""
        if not prev_hash:
            return True
        async with _OwnedSession(db) as (s, _):
            found = (await s.execute(
                select(AskReceiptModel.receipt_hash).where(
                    AskReceiptModel.receipt_hash == prev_hash)
            )).scalar_one_or_none()
            return found is not None

    async def _appeal_note_for(self, query_id: str,
                               db: Optional[AsyncSession] = None
                               ) -> str:
        """The correction ledger, surfaced on the receipt's face."""
        async with _OwnedSession(db) as (s, _):
            verdict_row = (await s.execute(
                select(AskVerdictModel).where(
                    AskVerdictModel.query_id == query_id)
            )).scalar_one_or_none()
            if verdict_row is None:
                return ""
            overturned = (await s.execute(
                select(func.count(AskAppealModel.id)).where(
                    AskAppealModel.verdict_id == verdict_row.verdict_id,
                    AskAppealModel.status == AppealStatus.OVERTURNED)
            )).scalar_one()
            if overturned:
                return ("This verdict was challenged and overturned on "
                        "appeal — the correction ledger stands beside the "
                        "seal.")
            return ""

    async def verify(self, receipt_id: str,
                     db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Public re-verification — no token, no herald check. Whoever
        holds the receipt id may check the math. Every check is reported
        SEPARATELY: signature, binding path, chain linkage. A receipt can
        fail one and pass others, and the honest answer names which. The
        daily anchor rides beside the verdict — a missing anchor is not
        a failed signature — and the answer itself is sealed when a
        signing key is configured, or the card says why it is not.

        The visibility gate lives in the resolver: a private receipt
        answers exactly like a missing one, because the existence of
        the seal is itself private.
        """
        started = time.perf_counter()
        resolved = await self.resolver.resolve(receipt_id, db=db)
        chain_intact = await self._chain_link_intact(resolved.prev_hash,
                                                     db=db)
        anchor = await self.anchor_ledger.anchor_for(resolved, db=db)
        appeal_note = await self._appeal_note_for(resolved.query_id, db=db)

        # G3: revocation clearance comes from the startup-loaded signed
        # bundle. An absent or expired list fails the revocation gate with
        # the reason on the card — never an unchecked pass, never a crash.
        from harmos.lib.key_class import declared_key_class
        from harmos.lib.revocation import RevocationError
        from harmos.lib.revocation_store import STORE, RevocationStoreError
        try:
            _rev_list = STORE.get("ask")
        except (RevocationStoreError, RevocationError):
            _rev_list = None
        card = self.verdict_assembler.assemble(
            resolved,
            chain_intact=chain_intact,
            anchor=anchor,
            appeal_note=appeal_note,
            answering_fingerprint=self.answer_sealer.fingerprint_if_available(),
            revocation_list=_rev_list,
            expected_key_class=declared_key_class())

        if self.answer_sealer.configured:
            sealed = self.answer_sealer.seal(card)
            card["sealed_answer"] = sealed.to_dict()
            card["seal_note"] = ""
        else:
            # Honest degrade: the checks above are complete without a
            # signing key — only the answer's own seal is absent, and the
            # card says so rather than pretending.
            card["sealed_answer"] = None
            card["seal_note"] = ("answer sealing requires "
                                 f"{PQC_SIGNING_KEY_ENV}; the receipt checks "
                                 "above are complete without it")
            _log.warning("harmos.ask.answer_seal_unavailable",
                         receipt_id=receipt_id)

        _record(_ASK_VERIFICATIONS,
                outcome=str(card["verify_verdict"]).lower())
        _observe(_ASK_LATENCY, time.perf_counter() - started)
        return card

    async def verify_and_seal(self, receipt_id: str,
                             db: Optional[AsyncSession] = None
                             ) -> Dict[str, Any]:
        """Strict form: the answer must itself be a sealed receipt, or the call fails."""
        if not self.answer_sealer.configured:
            raise KeyNotConfiguredError(
                f"{PQC_SIGNING_KEY_ENV} is not set; the answer cannot be "
                f"sealed")
        card = await self.verify(receipt_id, db=db)
        if card.get("sealed_answer") is None:
            raise SignatureVerificationError(
                "the answer seal could not be produced",
                receipt_id=receipt_id)
        return card


receipt_service = AskReceiptService()


# ==============================================================================
# SECTION 9: METRICS — every terminal path writes exactly one event
# ==============================================================================

async def write_metric(event: str, *, query_id: Optional[str] = None,
                       level: str = VerifyLevel.L1,
                       domain: str = AskDomain.GENERAL,
                       verdict_state: str = "", cache_hit: bool = False,
                       abstained: bool = False, latency_ms: float = 0.0,
                       cost_usd: float = 0.0,
                       extra: Optional[Dict[str, Any]] = None,
                       db: Optional[AsyncSession] = None) -> None:
    """The calibration stream's single writer. Fire-and-forget by design:
    a metrics write failure must never fail a user's query — the event
    is worth less than the answer."""
    try:
        async with _OwnedSession(db) as (s, _):
            s.add(AskMetricsEventModel(
                event=event, query_id=query_id, level=level, domain=domain,
                verdict_state=verdict_state, cache_hit=cache_hit,
                abstained=abstained, latency_ms=latency_ms,
                cost_usd=cost_usd, extra=extra or {}))
            await s.flush()
    except Exception as exc:
        _log.warning("harmos.ask.metrics_insert_failed",
                     event=event, query_id=query_id,
                     error=type(exc).__name__)


# ==============================================================================
# SECTION 10: THE PIPELINE — run_verification, the one entry point
# ==============================================================================

@dataclass
class AskResult:
    """The Answer Card's complete payload. The router serializes this
    verbatim; the frontend renders from it and nothing else.

    THE CANONICAL CARD (phase 24 audit fix): the frontend's normalizers
    were written against this spec shape and the live serializers had
    drifted (claims missing, evidence nested, receipt reduced to URLs).
    ``_result_from_parts`` and ``get_query_card`` now both emit exactly
    this shape — one card, two paths, zero drift."""
    card: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return self.card


def claim_card(c: Dict[str, Any]) -> Dict[str, Any]:
    """Project one internal claim dict into the card's claim shape.
    ``claim_id`` prefers the persisted id, falls back to the text hash
    (hex — the constellation's star seed), finally to the index.

    >>> card = claim_card({"idx": 3, "text": "Roses need water.",
    ...                    "text_hash": "ab" * 32, "support": "unknown",
    ...                    "sources": []})
    >>> card["claim_id"]
    'abababababababab'
    >>> card["source_urls"]
    []
    """
    srcs = c.get("sources") or []
    urls: List[str] = []
    for s in srcs:
        u = s.get("url", "") if isinstance(s, dict) else str(s)
        if u:
            urls.append(u)
    return {
        "claim_id": str(c.get("claim_id") or str(c.get("text_hash", ""))[:16]
                        or f"c{int(c.get('idx', 0)):02d}"),
        "text": str(c.get("text", "")),
        "claim_type": str(c.get("claim_type") or c.get("type", "fact")),
        "support": str(c.get("support", "unknown")),
        "source_urls": urls,
        "risk": str(c.get("risk", "low")),
    }


def receipt_card(receipt: Any) -> Dict[str, Any]:
    """The card's receipt block — the full seal, not just the URLs.
    The monolith and the seal footer read hashes straight off the card;
    the verify endpoint re-proves them on demand."""
    vis = (getattr(receipt, "visibility", "") or
           ("public" if getattr(receipt, "is_public", False) else "private"))
    rid = getattr(receipt, "receipt_id", "")
    return {
        "receipt_id": rid,
        "merkle_root": getattr(receipt, "merkle_root", ""),
        "question_hash": getattr(receipt, "question_hash", ""),
        "answer_hash": getattr(receipt, "answer_hash", ""),
        "evidence_root": getattr(receipt, "evidence_root", ""),
        "prev_hash": getattr(receipt, "prev_hash", ""),
        "created_at": getattr(receipt, "signed_at", 0),
        "is_public": vis == "public",
        "visibility": vis,
        "verify_url": f"/v1/ask/verify/{rid}",
        "share_url": f"/#/verify/{rid}",
    }


def cache_card(cache_info: Dict[str, Any]) -> Dict[str, Any]:
    """One canonical cache block for all three assembly paths (fresh,
    cache-hit, check-existing). The badge reads age_seconds/age_label
    and the countdown reads expires_in_s — no per-path dialects."""
    expires_in = 0
    if cache_info.get("expires_at"):
        expires_in = max(0, int(cache_info["expires_at"] - time.time()))
    elif cache_info.get("ttl_s"):
        expires_in = int(cache_info["ttl_s"])
    return {
        "hit": bool(cache_info.get("hit")),
        "scope": str(cache_info.get("scope", "")),
        "age_seconds": int(cache_info.get("sealed_age_s", 0) or 0),
        "age_label": str(cache_info.get("sealed_age_human", "") or ""),
        "expires_in_s": expires_in,
    }


class AskPipeline:
    """The orchestrator. Stateless itself — every collaborator is a
    module singleton, every write goes through _OwnedSession, and the
    whole pipeline runs inside one request-task. Concurrency doctrine
    matches the bazar plane: the database serializes truth, the process
    serializes nothing."""

    async def run_verification(
        self, *, question: str, auth: AskAuthContext,
        level: str = VerifyLevel.L1,
        privacy_mode: str = PrivacyMode.RETAIN,
        lang: str = "en",
    ) -> AskResult:
        """The full L0→L1 flow. See the module docstring for the exact
        stage order; each stage's failure mode is named at its gate."""
        started = time.perf_counter()
        await check_rate_limit(auth)

        q = validate_question(question)
        guard = run_l0_guardrail(q)
        q = guard.stripped_question

        domain = classify_domain(q)
        risk = guard.forced_risk or assess_risk(q, domain)
        policy = policy_for(domain)
        if guard.forced_risk:
            risk = guard.forced_risk

        q_hash = question_fingerprint(q)
        norm = normalized_hash(q)

        query = AskQueryModel(
            herald_id=auth.herald_id, key_id=auth.key_id,
            channel=auth.channel, question_text=q, question_hash=q_hash,
            normalized_hash=norm, lang=lang[:8], domain=domain, risk=risk,
            status=QueryStatus.RECEIVED, level_requested=level,
            level_served=VerifyLevel.L0, privacy_mode=privacy_mode,
        )

        # ── cache gate ────────────────────────────────────────────────
        scope = cache_scope_for(domain, q, privacy_mode)
        cached = await query_cache.lookup(norm) if scope == CacheScope.GLOBAL \
            else None
        if cached is not None:
            return await self._serve_cache_hit(
                query=query, cached=cached, auth=auth, started=started)

        # ── generation gate ───────────────────────────────────────────
        query.status = QueryStatus.GENERATING
        generated = await generate_answer(q)
        query.answer_text = generated.text
        query.answer_hash = answer_fingerprint(generated.text)
        query.model_served = generated.model
        query.provider = generated.provider
        query.prompt_tokens = generated.prompt_tokens
        query.completion_tokens = generated.completion_tokens
        query.cost_usd = generated.cost_usd

        # ── decomposition + evidence ──────────────────────────────────
        query.status = QueryStatus.CHECKING
        claims = decompose_claims(generated.text, domain, risk)
        retriever = get_retriever()
        budget = budget_for(VerifyLevel.L1)
        bundle = await retriever.retrieve(
            query.query_id, q, domain, answer_hint=generated.text,
            count=budget.max_results_per_call)
        retriever.attach_stances(bundle, claims)
        claims = bind_claims_to_evidence(claims, bundle)

        # ── verdict ───────────────────────────────────────────────────
        consensus, consensus_detail, models_used = await gather_consensus(
            q, generated, risk)
        decision = synthesize_verdict(
            domain=domain, risk=risk, claims=claim_assessments(claims),
            t12_sources=bundle.t12_count, t3_sources=bundle.t3_count,
            model_consensus=consensus,
            evidence_available=bundle.available,
            freshness=bundle.worst_freshness(),
            source_conflict_t12=bundle.t12_conflict())

        # ── repair (policy-gated, verdict-warranted) ──────────────────
        repair_result = None
        if decision.repair_wanted:
            failed = [c for c in claims
                      if c.get("support") in (ClaimSupport.UNSUPPORTED,
                                              ClaimSupport.MIXED)]
            snippets = [i.to_dict() for i in bundle.items[:6]]
            repair_result = await repair_engine.repair(RepairRequest(
                query_id=query.query_id, question=q,
                answer=generated.text, verdict_state=decision.state,
                verdict_reasons=decision.reasons, domain=domain, risk=risk,
                failed_claims=failed, evidence_snippets=snippets,
                escalation_note=decision.escalation_note))
            if repair_result and repair_result.offered:
                decision.policy_snapshot["_repair_text"] = \
                    repair_result.corrected_answer[:2000]

        # ── persist + seal ────────────────────────────────────────────
        query.status = QueryStatus.SEALED
        query.level_served = VerifyLevel.L1
        query.completed_at = utc_now()
        query.latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

        verdict_row = AskVerdictModel(
            query_id=query.query_id, state=decision.state,
            trust=decision.trust, evidence_strength=decision.evidence_strength,
            risk=risk, freshness=decision.freshness,
            reasons=decision.reasons, explanation=decision.explanation,
            models_used=models_used, model_consensus=consensus,
            disagreement=consensus_detail, abstained=decision.abstained,
            abstain_reason=decision.abstain_reason,
            policy_snapshot=decision.policy_snapshot,
            repair_offered=bool(repair_result and repair_result.offered),
            repair_text=(repair_result.corrected_answer
                         if repair_result and repair_result.offered else ""),
            repair_hash=(repair_result.repair_hash
                         if repair_result and repair_result.offered else ""),
            escalation_note=decision.escalation_note)

        async with _OwnedSession(None) as (s, _):
            if privacy_mode == PrivacyMode.ZERO:
                query.wipe_text()
            s.add(query)
            claim_objs = []
            for c in claims:
                claim = AskClaimModel(
                    query_id=query.query_id, idx=c["idx"], text=c["text"],
                    text_hash=c["text_hash"], claim_type=c["type"],
                    risk=c["risk"], support=c.get("support", ClaimSupport.UNKNOWN),
                    confidence=c.get("confidence", GradeLevel.UNKNOWN),
                    freshness=c.get("freshness", FreshnessState.UNKNOWN),
                    sources=c.get("sources", []),
                    contradictions=c.get("contradictions", []))
                s.add(claim)
                claim_objs.append(claim)
            evidence_objs = []
            for row_kwargs in items_to_rows(bundle):
                ev = AskEvidenceModel(**row_kwargs)
                s.add(ev)
                evidence_objs.append(ev)
            s.add(verdict_row)

            # Seal every created object. First _seal_ask arms all dirty
            # sealed entities; subsequent calls arm their specific object.
            # Guard passes on each internal flush.
            await _seal_ask(s, query, "ASK_QUERY_SEALED",
                            status=str(query.status),
                            level_served=query.level_served,
                            domain=query.domain,
                            risk=query.risk)
            for claim in claim_objs:
                await _seal_ask(s, claim, "ASK_CLAIM_EXTRACTED",
                                idx=claim.idx,
                                claim_type=str(claim.claim_type),
                                text_hash=claim.text_hash)
            for ev in evidence_objs:
                await _seal_ask(s, ev, "ASK_EVIDENCE_ATTACHED",
                                url_hash=ev.url_hash,
                                tier=ev.tier,
                                stance=str(ev.stance))
            await _seal_ask(s, verdict_row, "ASK_VERDICT_RULED",
                            state=str(verdict_row.state),
                            trust=verdict_row.trust,
                            evidence_strength=verdict_row.evidence_strength)

            receipt = await receipt_service.seal(
                query=query, decision=decision,
                evidence_root=bundle.root(),
                answer_text=generated.text, db=s)

        # ── cache store (policy gate inside) ──────────────────────────
        cache_row = await query_cache.store(
            normalized=norm, question=q, domain=domain, risk=risk,
            scope=scope, answer=generated.text, decision=decision,
            evidence_root=bundle.root(), receipt_id=receipt.receipt_id,
            privacy_mode=privacy_mode)

        await write_metric(
            MetricEvent.QUERY_SERVED, query_id=query.query_id,
            level=VerifyLevel.L1, domain=domain,
            verdict_state=decision.state, cache_hit=False,
            abstained=decision.abstained, latency_ms=query.latency_ms,
            cost_usd=query.cost_usd,
            extra={"provider": generated.provider,
                   "evidence_items": len(bundle.items),
                   "claims": len(claims),
                   "repair_offered": bool(
                       repair_result and repair_result.offered)})
        _record(_ASK_QUERIES, outcome="served")
        _observe(_ASK_LATENCY, query.latency_ms / 1000.0)

        return self._result_from_parts(
            query=query, answer_text=generated.text, decision=decision,
            bundle=bundle, repair_result=repair_result,
            receipt=receipt, claims=claims,
            evidence_items=[i.to_dict() for i in bundle.items],
            evidence_available=bundle.available,
            evidence_unavailable_reason=bundle.unavailability_reason,
            cache_info={
                "hit": False,
                "stored": cache_row is not None,
                "scope": scope,
                "ttl_s": cache_ttl_for(domain),
            })

    async def _serve_cache_hit(self, *, query: AskQueryModel,
                               cached: AskQueryCacheModel,
                               auth: AskAuthContext,
                               started: float) -> AskResult:
        """The cheap path: serve the sealed verdict, count everything,
        show the seal's age on the card's face. Cache hits still verify —
        the card carries the original receipt id and the same /verify
        math re-proves it; the cache never buys a bypass."""
        await query_cache.record_hit(cached.cache_id)
        now = utc_now()
        age_s = max(0.0, now - cached.created_at)

        query.status = QueryStatus.SEALED
        query.cache_hit = True
        query.cache_id = cached.cache_id
        query.domain = cached.domain
        query.risk = cached.risk
        query.answer_text = cached.answer_text
        query.answer_hash = cached.answer_hash
        query.level_served = VerifyLevel.L1
        query.completed_at = now
        query.latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

        async with _OwnedSession(None) as (s, _):
            if query.privacy_mode == PrivacyMode.ZERO:
                query.wipe_text()
            s.add(query)
            await s.flush()

        await write_metric(
            MetricEvent.CACHE_HIT, query_id=query.query_id,
            level=VerifyLevel.L1, domain=cached.domain,
            verdict_state=cached.verdict_state, cache_hit=True,
            latency_ms=query.latency_ms)
        _record(_ASK_CACHE_HITS, domain=cached.domain or "general")
        _record(_ASK_QUERIES, outcome="cache-hit")
        _observe(_ASK_LATENCY, query.latency_ms / 1000.0)

        repair_result = repair_from_cache(
            {"repair_offered": bool(cached.repair_text),
             "repair_path": "cached",
             "corrected_answer": cached.repair_text,
             "issue_line": "",
             "next_step": "",
             "repair_hash": ""},
            escalation_note=cached.escalation_note)

        decision = VerdictDecision(
            state=cached.verdict_state, trust=cached.trust,
            evidence_strength=cached.evidence_strength,
            freshness=FreshnessState.CURRENT if age_s < 86400
            else FreshnessState.UNKNOWN,
            risk=cached.risk, reasons=cached.reasons or [],
            escalation_note=cached.escalation_note,
            abstained=cached.verdict_state == VerdictState.UNKNOWN,
            policy_snapshot={"served_from_cache": True,
                             "cache_id": cached.cache_id})

        bundle = EvidenceBundle(query_id=query.query_id, available=True,
                                items=[])
        # The cache stores the verdict, not the proof — but the card shows
        # both. Reload the persisted claims, evidence and seal so a cached
        # card carries exactly the truth a fresh one would.
        async with _OwnedSession(None) as (s, _):
            receipt_row = (await s.execute(
                select(AskReceiptModel)
                .where(AskReceiptModel.receipt_id == cached.receipt_id))
            ).scalar_one_or_none()
            claim_rows = (await s.execute(
                select(AskClaimModel)
                .where(AskClaimModel.query_id == query.query_id)
                .order_by(AskClaimModel.idx))).scalars().all()
            evidence_rows = (await s.execute(
                select(AskEvidenceModel)
                .where(AskEvidenceModel.query_id == query.query_id))
            ).scalars().all()
        return self._result_from_parts(
            query=query, answer_text=cached.answer_text, decision=decision,
            bundle=bundle, repair_result=repair_result,
            receipt=receipt_row or SimpleNamespace(
                receipt_id=cached.receipt_id),
            claims=[r.to_dict() for r in claim_rows],
            evidence_items=[r.to_dict() for r in evidence_rows],
            evidence_available=bool(evidence_rows),
            cache_info={
                "hit": True,
                "cache_id": cached.cache_id,
                "sealed_age_s": int(age_s),
                "sealed_age_human": _human_age(age_s),
                "scope": cached.scope,
                "expires_at": cached.expires_at,
                "hits_total": int(cached.hits or 0) + 1,
            })

    def _result_from_parts(self, *, query: AskQueryModel, answer_text: str,
                           decision: VerdictDecision, bundle: EvidenceBundle,
                           repair_result: Any, receipt: Any,
                           claims: List[Dict[str, Any]],
                           evidence_items: List[Dict[str, Any]],
                           evidence_available: bool,
                           evidence_unavailable_reason: str = "",
                           cache_info: Dict[str, Any]) -> AskResult:
        """Assemble the card payload — the ONLY place the response shape
        is defined. Emits the canonical card (see AskResult): claims and
        the full seal travel with every card, on every path."""
        repair_block: Dict[str, Any]
        if repair_result is not None and getattr(
                repair_result, "offered", False):
            repair_block = {
                "offered": True,
                "path": repair_result.path,
                "issue_line": repair_result.issue_line,
                "corrected_answer": repair_result.corrected_answer,
                "next_step": repair_result.next_step,
                "escalation_note": repair_result.escalation_note,
            }
        elif decision.abstained:
            repair_block = {"offered": False,
                            "guidance": unknown_guidance(
                                query.domain, decision.abstain_reason)}
        else:
            repair_block = {"offered": False}

        verdict_block = decision.to_dict()
        verdict_block["repair_wanted"] = bool(
            getattr(decision, "repair_wanted", False))

        return AskResult(card={
            "ok": True,
            "query_id": query.query_id,
            "question": (query.question_text
                         if query.privacy_mode != PrivacyMode.ZERO else ""),
            "answer": answer_text,
            "domain": query.domain,
            "risk": query.risk,
            "level": query.level_served,
            "channel": query.channel,
            "verdict": verdict_block,
            "claims": [claim_card(c) for c in claims],
            "evidence": evidence_items,
            "evidence_available": bool(evidence_available),
            "evidence_unavailable_reason": evidence_unavailable_reason,
            "repair": repair_block,
            "receipt": receipt_card(receipt),
            "cache": cache_card(cache_info),
            "model_legs": [m for m in (query.models_compared or [])]
                          or ([query.model_served] if query.model_served
                              else []),
            "created_at": query.created_at,
            "latency_ms": query.latency_ms,
            "meta": {
                "domain": query.domain,
                "risk": query.risk,
                "level_served": query.level_served,
                "model_served": query.model_served,
                "provider": query.provider,
                "latency_ms": query.latency_ms,
                "search_seam": search_seam_mode(),
            },
        })


pipeline = AskPipeline()


def _human_age(seconds: float) -> str:
    """"verified 3 hours ago" — the cache badge's honest age line.

    >>> _human_age(30)
    'just now'
    >>> _human_age(5400)
    '1 hour ago'
    >>> _human_age(7200)
    '2 hours ago'
    >>> _human_age(172800)
    '2 days ago'
    """
    if seconds < 90:
        return "just now"
    minutes = int(seconds // 60)
    if minutes < 60:
        return f"{minutes} min ago"
    hours = int(minutes // 60)
    if hours < 48:
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    days = int(hours // 24)
    return f"{days} day{'s' if days != 1 else ''} ago"


# ==============================================================================
# SECTION 11: HISTORY — the sealed memory list
# ==============================================================================

async def list_history(auth: AskAuthContext, limit: int = 25,
                       db: Optional[AsyncSession] = None
                       ) -> List[Dict[str, Any]]:
    """The herald's own past verifications, newest first. Anonymous
    callers have no history — the funnel's memory is the receipt id they
    chose to keep. Herald-less key callers list by the key's herald."""
    if not auth.herald_id:
        raise AskAuthError(
            "history needs a passport — sign in to see past checks")
    async with _OwnedSession(db) as (s, _):
        rows = (await s.execute(
            select(AskQueryModel, AskVerdictModel, AskReceiptModel)
            .join(AskVerdictModel,
                  AskVerdictModel.query_id == AskQueryModel.query_id)
            .join(AskReceiptModel,
                  AskReceiptModel.query_id == AskQueryModel.query_id)
            .where(AskQueryModel.herald_id == auth.herald_id)
            .order_by(desc(AskQueryModel.created_at))
            .limit(max(1, min(int(limit), 100)))
        )).all()
        out: List[Dict[str, Any]] = []
        for query, verdict, receipt in rows:
            out.append({
                "query_id": query.query_id,
                "question": query.question_text[:200],
                "domain": query.domain,
                "risk": query.risk,
                "channel": query.channel,
                "verdict_state": verdict.state,
                "trust": verdict.trust,
                "cache_hit": bool(query.cache_hit),
                "receipt_id": receipt.receipt_id,
                "created_at": query.created_at,
                "latency_ms": query.latency_ms,
            })
        return out


async def get_query_card(query_id: str, auth: AskAuthContext,
                         db: Optional[AsyncSession] = None
                         ) -> Dict[str, Any]:
    """Re-open one past card. Ownership rule: the asking herald, the
    owning key's herald, or nobody — anonymous cards are reachable only
    by whoever holds the query_id (it is an unguessable token; that IS
    the access model, same as the deal-link preview doctrine)."""
    async with _OwnedSession(db) as (s, _):
        query = (await s.execute(
            select(AskQueryModel).where(
                AskQueryModel.query_id == query_id)
        )).scalar_one_or_none()
        if query is None:
            raise AskNotFoundError("query not found", query_id=query_id)
        if query.herald_id and auth.herald_id != query.herald_id:
            raise AskAuthError("this verification belongs to another "
                               "passport")
        verdict = (await s.execute(
            select(AskVerdictModel).where(
                AskVerdictModel.query_id == query_id)
        )).scalar_one_or_none()
        evidence_rows = (await s.execute(
            select(AskEvidenceModel).where(
                AskEvidenceModel.query_id == query_id)
        )).scalars().all()
        claim_rows = (await s.execute(
            select(AskClaimModel).where(
                AskClaimModel.query_id == query_id)
            .order_by(AskClaimModel.idx))).scalars().all()
        receipt = await receipt_service.get_by_query(query_id, db=s)

        # THE CANONICAL CARD — the same shape _result_from_parts emits,
        # rebuilt from the persisted rows. One card, two paths, zero drift.
        verdict_block: Dict[str, Any] = (
            verdict.to_dict() if verdict else {})
        verdict_block["repair_wanted"] = bool(
            verdict_block.get("repair_offered", False))
        repair_block: Dict[str, Any] = {"offered": False}
        if verdict and verdict.repair_offered and verdict.repair_text:
            repair_block = {
                "offered": True,
                "path": "corrected",
                "issue_line": "",
                "corrected_answer": verdict.repair_text,
                "next_step": "",
                "escalation_note": verdict.escalation_note or "",
            }

        return {
            "ok": True,
            "query_id": query.query_id,
            "question": (query.question_text
                         if query.privacy_mode != PrivacyMode.ZERO else ""),
            "answer": (query.answer_text
                       if query.privacy_mode != PrivacyMode.ZERO else ""),
            "domain": query.domain,
            "risk": query.risk,
            "level": query.level_served,
            "channel": query.channel,
            "verdict": verdict_block,
            "claims": [claim_card(r.to_dict()) for r in claim_rows],
            "evidence": [r.to_dict() for r in evidence_rows],
            "evidence_available": bool(evidence_rows),
            "evidence_unavailable_reason": "",
            "repair": repair_block,
            "receipt": receipt_card(receipt) if receipt else {},
            "cache": cache_card({"hit": False}),
            "model_legs": list(query.models_compared or [])
                          or ([query.model_served] if query.model_served
                              else []),
            "created_at": query.created_at,
            "latency_ms": query.latency_ms,
        }


# ==============================================================================
# SECTION 12: FEEDBACK — calibration intake, never verdict edits
# ==============================================================================

async def record_feedback(query_id: str, kind: str, note: str,
                          auth: AskAuthContext,
                          db: Optional[AsyncSession] = None
                          ) -> Dict[str, Any]:
    """One user signal. Feedback feeds the calibration curve; it never
    edits a sealed verdict — only an overturned appeal writes the
    correction ledger. That separation is the integrity story."""
    if not is_valid_feedback(kind):
        _refuse("feedback-kind")
        raise PolicyViolationError("unknown feedback kind", kind=kind)
    await check_soft_limit("feedback", auth.principal)
    async with _OwnedSession(db) as (s, _):
        verdict = (await s.execute(
            select(AskVerdictModel).where(
                AskVerdictModel.query_id == query_id)
        )).scalar_one_or_none()
        if verdict is None:
            raise AskNotFoundError("no verdict exists for this query",
                                   query_id=query_id)
        s.add(AskFeedbackModel(
            query_id=query_id, verdict_id=verdict.verdict_id,
            herald_id=auth.herald_id, kind=kind, note=(note or "")[:500]))
        await s.flush()
    return {"ok": True, "recorded": kind}


# ==============================================================================
# SECTION 13: APPEALS — the correction ledger's front door
# ==============================================================================

async def open_appeal(query_id: str, reason: str, auth: AskAuthContext,
                      db: Optional[AsyncSession] = None) -> Dict[str, Any]:
    """"I disagree." One open appeal per verdict per herald — repeat
    appeals on the same verdict join the open one as context, they do
    not stack rows. Appeals need a passport: accountable disagreement,
    not anonymous heckling."""
    if not auth.herald_id:
        raise AskAuthError("appeals need a passport — sign in to "
                           "challenge a verdict")
    reason = (reason or "").strip()
    if len(reason) < 10:
        _refuse("appeal-reason")
        raise PolicyViolationError(
            "tell us why you disagree — ten characters minimum")

    async with _OwnedSession(db) as (s, _):
        verdict = (await s.execute(
            select(AskVerdictModel).where(
                AskVerdictModel.query_id == query_id)
        )).scalar_one_or_none()
        if verdict is None:
            raise AskNotFoundError("no verdict exists for this query",
                                   query_id=query_id)

        existing = (await s.execute(
            select(AskAppealModel).where(
                AskAppealModel.verdict_id == verdict.verdict_id,
                AskAppealModel.herald_id == auth.herald_id,
                AskAppealModel.status.in_([AppealStatus.OPEN,
                                           AppealStatus.REVIEWING]))
        )).scalar_one_or_none()
        if existing is not None:
            return {"ok": True, "appeal_id": existing.appeal_id,
                    "status": existing.status, "joined": True}

        row = AskAppealModel(
            query_id=query_id, verdict_id=verdict.verdict_id,
            herald_id=auth.herald_id, reason=reason[:2000])
        s.add(row)
        await s.flush()
        return {"ok": True, "appeal_id": row.appeal_id,
                "status": row.status, "joined": False}


# ==============================================================================
# SECTION 14: WATCHES — "alert me if this changes"
# ==============================================================================

async def create_watch(query_id: str, auth: AskAuthContext,
                       notify_channel: str = AskChannel.WEB,
                       notify_target: str = "",
                       db: Optional[AsyncSession] = None) -> Dict[str, Any]:
    """Subscribe to a verdict's evidence root. One active watch per
    query per herald. The watch row is the contract; the sweep (Phase
    27) is the fulfilment — the row reports ACTIVE honestly from the
    moment it exists, because the subscription is real even before the
    scheduler ships."""
    if not auth.herald_id:
        raise AskAuthError("watching a check needs a passport — sign in "
                           "to get alerts")
    async with _OwnedSession(db) as (s, _):
        receipt = await receipt_service.get_by_query(query_id, db=s)
        if receipt is None:
            raise AskNotFoundError("no sealed receipt for this query — "
                                   "watch what exists", query_id=query_id)
        existing = (await s.execute(
            select(AskWatchModel).where(
                AskWatchModel.query_id == query_id,
                AskWatchModel.herald_id == auth.herald_id,
                AskWatchModel.status == WatchStatus.ACTIVE)
        )).scalar_one_or_none()
        if existing is not None:
            return {"ok": True, "watch_id": existing.watch_id,
                    "status": existing.status, "already_active": True}

        evidence_rows = (await s.execute(
            select(AskEvidenceModel).where(
                AskEvidenceModel.query_id == query_id)
        )).scalars().all()
        projection = rows_to_projection([r.to_dict() for r in evidence_rows])

        row = AskWatchModel(
            query_id=query_id, herald_id=auth.herald_id,
            notify_channel=notify_channel,
            notify_target=(notify_target or "")[:120],
            last_evidence_root=receipt.evidence_root,
            last_checked_at=utc_now(),
        )
        s.add(row)
        await s.flush()
        # the projection rides on the row's JSON shadow via the receipt's
        # query linkage — the sweep re-reads evidence rows at check time
        _ = projection  # persisted in Phase 27 watch_sweeps table
        return {"ok": True, "watch_id": row.watch_id,
                "status": row.status, "already_active": False}


async def list_watches(auth: AskAuthContext,
                       db: Optional[AsyncSession] = None
                       ) -> List[Dict[str, Any]]:
    """The watchlist screen's feed — the herald's active and triggered
    watches with the question's first line for context."""
    if not auth.herald_id:
        raise AskAuthError("watchlist needs a passport")
    async with _OwnedSession(db) as (s, _):
        rows = (await s.execute(
            select(AskWatchModel, AskQueryModel)
            .join(AskQueryModel,
                  AskQueryModel.query_id == AskWatchModel.query_id)
            .where(AskWatchModel.herald_id == auth.herald_id,
                   AskWatchModel.status.in_([WatchStatus.ACTIVE,
                                             WatchStatus.TRIGGERED]))
            .order_by(desc(AskWatchModel.created_at))
            .limit(100)
        )).all()
        return [{
            **watch.to_dict(),
            "question": (query.question_text or "")[:160],
        } for watch, query in rows]


# ==============================================================================
# SECTION 15: CHECK-EXISTING — the extension/proxy capture path
# ==============================================================================

class CheckExistingMixin:
    """Mixin on the pipeline: verify an answer that ALREADY EXISTS —
    captured by the browser extension from the user's own AI page, or
    intercepted inline by the proxy plane. The user never pastes; the
    surface captures. Generation is skipped entirely; every other stage
    (decompose → evidence → verdict → repair → seal) runs unchanged,
    so an inline-captured verdict carries the same rigor as a native
    one."""

    async def run_check_existing(
        self, *, question: str, answer: str, auth: AskAuthContext,
        source_surface: str = AskChannel.EXTENSION,
        privacy_mode: str = PrivacyMode.RETAIN,
    ) -> AskResult:
        started = time.perf_counter()
        await check_rate_limit(auth)

        q = validate_question(question)
        a = (answer or "").strip()
        if len(a) < 10:
            _refuse("capture-too-short")
            raise PolicyViolationError(
                "the captured answer is too short to verify — capture "
                "the model's full answer")
        if len(a) > 12000:
            _refuse("capture-too-long")
            raise PolicyViolationError(
                "the captured answer is too long — capture the answer "
                "body, not the whole page", max_chars=12000)

        guard = run_l0_guardrail(q)
        q = guard.stripped_question
        domain = classify_domain(q)
        risk = guard.forced_risk or assess_risk(q, domain)

        query = AskQueryModel(
            herald_id=auth.herald_id, key_id=auth.key_id,
            channel=source_surface, question_text=q,
            question_hash=question_fingerprint(q),
            normalized_hash=normalized_hash(q), domain=domain, risk=risk,
            status=QueryStatus.CHECKING, level_requested=VerifyLevel.L1,
            level_served=VerifyLevel.L1, privacy_mode=privacy_mode,
            answer_text=a, answer_hash=answer_fingerprint(a),
            model_served="external", provider=source_surface,
        )

        claims = decompose_claims(a, domain, risk)
        retriever = get_retriever()
        budget = budget_for(VerifyLevel.L1)
        bundle = await retriever.retrieve(
            query.query_id, q, domain, answer_hint=a,
            count=budget.max_results_per_call)
        retriever.attach_stances(bundle, claims)
        claims = bind_claims_to_evidence(claims, bundle)

        consensus, consensus_detail = "", {}
        decision = synthesize_verdict(
            domain=domain, risk=risk, claims=claim_assessments(claims),
            t12_sources=bundle.t12_count, t3_sources=bundle.t3_count,
            model_consensus=consensus,
            evidence_available=bundle.available,
            freshness=bundle.worst_freshness(),
            source_conflict_t12=bundle.t12_conflict())

        repair_result = None
        if decision.repair_wanted:
            failed = [c for c in claims
                      if c.get("support") in (ClaimSupport.UNSUPPORTED,
                                              ClaimSupport.MIXED)]
            snippets = [i.to_dict() for i in bundle.items[:6]]
            repair_result = await repair_engine.repair(RepairRequest(
                query_id=query.query_id, question=q, answer=a,
                verdict_state=decision.state,
                verdict_reasons=decision.reasons, domain=domain,
                risk=risk, failed_claims=failed,
                evidence_snippets=snippets,
                escalation_note=decision.escalation_note))

        query.status = QueryStatus.SEALED
        query.completed_at = utc_now()
        query.latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

        verdict_row = AskVerdictModel(
            query_id=query.query_id, state=decision.state,
            trust=decision.trust,
            evidence_strength=decision.evidence_strength,
            risk=risk, freshness=decision.freshness,
            reasons=decision.reasons, explanation=decision.explanation,
            models_used=[], model_consensus="",
            disagreement=consensus_detail, abstained=decision.abstained,
            abstain_reason=decision.abstain_reason,
            policy_snapshot=decision.policy_snapshot,
            repair_offered=bool(repair_result and repair_result.offered),
            repair_text=(repair_result.corrected_answer
                         if repair_result and repair_result.offered else ""),
            repair_hash=(repair_result.repair_hash
                         if repair_result and repair_result.offered else ""),
            escalation_note=decision.escalation_note)

        async with _OwnedSession(None) as (s, _):
            if privacy_mode == PrivacyMode.ZERO:
                query.wipe_text()
            s.add(query)
            for c in claims:
                s.add(AskClaimModel(
                    query_id=query.query_id, idx=c["idx"], text=c["text"],
                    text_hash=c["text_hash"], claim_type=c["type"],
                    risk=c["risk"],
                    support=c.get("support", ClaimSupport.UNKNOWN),
                    confidence=c.get("confidence", GradeLevel.UNKNOWN),
                    freshness=c.get("freshness", FreshnessState.UNKNOWN),
                    sources=c.get("sources", []),
                    contradictions=c.get("contradictions", [])))
            for row_kwargs in items_to_rows(bundle):
                s.add(AskEvidenceModel(**row_kwargs))
            s.add(verdict_row)
            await s.flush()
            receipt = await receipt_service.seal(
                query=query, decision=decision,
                evidence_root=bundle.root(), answer_text=a, db=s)

        await write_metric(
            MetricEvent.QUERY_SERVED, query_id=query.query_id,
            level=VerifyLevel.L1, domain=domain,
            verdict_state=decision.state, cache_hit=False,
            abstained=decision.abstained, latency_ms=query.latency_ms,
            extra={"capture": source_surface,
                   "evidence_items": len(bundle.items)})
        _record(_ASK_QUERIES, outcome="capture-served")
        _observe(_ASK_LATENCY, query.latency_ms / 1000.0)

        return self._result_from_parts(
            query=query, answer_text=a, decision=decision, bundle=bundle,
            repair_result=repair_result, receipt=receipt, claims=claims,
            evidence_items=[i.to_dict() for i in bundle.items],
            evidence_available=bundle.available,
            evidence_unavailable_reason=bundle.unavailability_reason,
            cache_info={"hit": False, "stored": False,
                        "scope": "uncached",
                        "note": "captured answers are never cached — "
                                "the answer belongs to another model's "
                                "session"})


# bind: the pipeline gains the capture path as a first-class method —
# explicit assignment, no MRO games, greppable and honest
AskPipeline.run_check_existing = CheckExistingMixin.run_check_existing


# ==============================================================================
# SECTION 16: WATCH CONTROL + APPEAL LEDGER + PUBLIC TRUST COUNTERS
# ==============================================================================

async def close_watch(watch_id: str, auth: AskAuthContext,
                      db: Optional[AsyncSession] = None) -> Dict[str, Any]:
    """Unwatch. Owner-only; closing is a status flip, never a delete —
    the watch row is part of the herald's audit trail."""
    if not auth.herald_id:
        raise AskAuthError("watch control needs a passport")
    async with _OwnedSession(db) as (s, _):
        row = (await s.execute(
            select(AskWatchModel).where(
                AskWatchModel.watch_id == watch_id,
                AskWatchModel.herald_id == auth.herald_id)
        )).scalar_one_or_none()
        if row is None:
            raise AskNotFoundError("watch not found on this passport",
                                   watch_id=watch_id)
        if row.status != WatchStatus.CLOSED:
            row.status = WatchStatus.CLOSED
            await s.flush()
        return {"ok": True, "watch_id": watch_id, "status": row.status}


async def list_appeals(auth: AskAuthContext,
                       db: Optional[AsyncSession] = None
                       ) -> List[Dict[str, Any]]:
    """The herald's own appeal ledger — every challenge they have filed,
    with outcomes. The correction record is the user's property too."""
    if not auth.herald_id:
        raise AskAuthError("the appeal ledger needs a passport")
    async with _OwnedSession(db) as (s, _):
        rows = (await s.execute(
            select(AskAppealModel, AskQueryModel)
            .join(AskQueryModel,
                  AskQueryModel.query_id == AskAppealModel.query_id)
            .where(AskAppealModel.herald_id == auth.herald_id)
            .order_by(desc(AskAppealModel.created_at))
            .limit(100)
        )).all()
        return [{
            **appeal.to_dict(),
            "question": (query.question_text or "")[:160],
        } for appeal, query in rows]


async def public_trust_stats(db: Optional[AsyncSession] = None
                             ) -> Dict[str, Any]:
    """Aggregate-only public counters — the deck tape's trust feed and
    the landing page's proof strip. No questions, no heralds, no model
    names: distribution and volume only. These are global counters over
    a fixed four-key verdict vocabulary — there is no per-user slice a
    small bucket could re-identify, so no bucket is ever suppressed."""
    async with _OwnedSession(db) as (s, _):
        total = int((await s.execute(
            select(func.count(AskQueryModel.id))
            .where(AskQueryModel.status == QueryStatus.SEALED)
        )).scalar_one())

        verdict_rows = (await s.execute(
            select(AskVerdictModel.state, func.count(AskVerdictModel.id))
            .group_by(AskVerdictModel.state)
        )).all()
        distribution = {state: int(n) for state, n in verdict_rows}

        abstained = int((await s.execute(
            select(func.count(AskVerdictModel.id))
            .where(AskVerdictModel.abstained.is_(True))
        )).scalar_one())

        cache_hits = int((await s.execute(
            select(func.count(AskMetricsEventModel.id))
            .where(AskMetricsEventModel.event == MetricEvent.CACHE_HIT)
        )).scalar_one())

        appeals_overturned = int((await s.execute(
            select(func.count(AskAppealModel.id))
            .where(AskAppealModel.status == AppealStatus.OVERTURNED)
        )).scalar_one())

        verdicted = sum(distribution.values()) or 1
        return {
            "ok": True,
            "verifications_sealed": total,
            "verdict_distribution": distribution,
            "abstention_rate": round(abstained / verdicted, 4),
            "cache_hit_share": round(cache_hits / max(1, total), 4),
            "appeals_overturned": appeals_overturned,
            "doctrine": ("aggregates only — global categorical counters "
                         "over fixed verdict keys; no per-herald slices, "
                         "no questions, no model names, nothing a "
                         "counter could re-identify"),
        }


# ==============================================================================
# SECTION 17: RECEIPT VISIBILITY — public sharing is an explicit act
# ==============================================================================

async def set_receipt_visibility(query_id: str, make_public: bool,
                                 auth: AskAuthContext,
                                 db: Optional[AsyncSession] = None,
                                 visibility: str = ""
                                 ) -> Dict[str, Any]:
    """Flip a receipt's visibility. Owner-only, and deliberately a
    two-step door: private is the default because a receipt's question
    hash is harmless but its CONTEXT (who asked, when) is not. Making
    a receipt public never exposes question/answer TEXT — the public
    verify payload carries hashes, verdict, and attestation only; the
    card's share page renders from the verdict row with text gated by
    ownership, exactly like get_query_card."""
    if not auth.herald_id:
        raise AskAuthError("sharing a receipt needs a passport")
    async with _OwnedSession(db) as (s, _):
        query = (await s.execute(
            select(AskQueryModel).where(
                AskQueryModel.query_id == query_id)
        )).scalar_one_or_none()
        if query is None:
            raise AskNotFoundError("query not found", query_id=query_id)
        if query.herald_id != auth.herald_id:
            raise AskAuthError("only the asking passport may share this "
                               "receipt")
        receipt = await receipt_service.get_by_query(query_id, db=s)
        if receipt is None:
            raise AskNotFoundError("no sealed receipt for this query",
                                   query_id=query_id)
        # three honest states — an explicit ``visibility`` argument wins
        # over the legacy boolean door (existing callers unchanged)
        from harmos.models.ask import RECEIPT_VISIBILITIES  # local: no cycle
        target = visibility.strip().lower() if visibility else (
            "public" if make_public else "private")
        if target not in RECEIPT_VISIBILITIES:
            _refuse("visibility-unknown")
            raise PolicyViolationError(
                f"unknown receipt visibility '{target}' — must be one "
                f"of {', '.join(RECEIPT_VISIBILITIES)}")
        receipt.visibility = target
        await s.flush()
        return {
            "ok": True,
            "receipt_id": receipt.receipt_id,
            "visibility": receipt.visibility,
            "share_url": (f"/#/verify/{receipt.receipt_id}"
                          if make_public else None),
        }


__all__: List[str] = [
    # pipeline entry points and models the router imports
    "AskPipeline",
    "pipeline",
    "AskResult",
    "AskAuthContext",
    "GeneratedAnswer",
    "CheckExistingMixin",
    # receipt plane
    "AskReceiptService",
    "receipt_service",
    "receipt_root",
    "ResolvedReceipt",
    "ReceiptResolver",
    "receipt_resolver",
    "SignatureCheck",
    "SignatureVerifier",
    "signature_verifier",
    "MerkleStep",
    "MerklePathWalk",
    "MerklePathWalker",
    "merkle_path_walker",
    "MerkleAnchorRecord",
    "DailyAnchorLedger",
    "daily_anchor_ledger",
    "VerdictAssembler",
    "verdict_assembler",
    "SealedAnswer",
    "AnswerSealer",
    "answer_sealer",
    "VerifySealVerdict",
    # error taxonomy
    "AskPipelineError",
    "ReceiptNotFoundError",
    "SignatureVerificationError",
    "MerklePathError",
    "AnchorMissingError",
    "RateLimitedError",
    "PolicyViolationError",
    # cache
    "QueryCacheService",
    "query_cache",
    # functional surface
    "check_rate_limit",
    "check_soft_limit",
    "decompose_claims",
    "bind_claims_to_evidence",
    "claim_assessments",
    "configured_legs",
    "generate_answer",
    "write_metric",
    "claim_card",
    "receipt_card",
    "cache_card",
    "list_history",
    "get_query_card",
    "record_feedback",
    "open_appeal",
    "create_watch",
    "list_watches",
    "close_watch",
    "list_appeals",
    "public_trust_stats",
    "set_receipt_visibility",
]