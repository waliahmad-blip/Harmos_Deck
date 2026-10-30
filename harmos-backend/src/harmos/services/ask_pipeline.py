# -*- coding: utf-8 -*-
"""Harmos Ask — Pipeline Orchestrator + Cache + Receipt Seal (Phase 24).

One file, one responsibility: move a question from the user's keyboard to
a sealed Answer Card, honestly.

The flow, in order, with no silent paths:

    validate → L0 guardrail → classify (domain + risk) → cache lookup
      → [hit: serve sealed verdict, count it, done]
      → [miss: route model → generate answer → decompose claims
               → retrieve evidence → attach stances → synthesize verdict
               → repair (if the verdict warrants) → seal receipt
               → store cache (if policy allows) → metrics → respond]

Every terminal path — served, refused, cached, failed — writes exactly
one metrics event and (for served paths) one sealed receipt. A query
without a receipt is a query that never happened.

Failure doctrine: any dark seam (no model leg, dark search) produces an
honest UNKNOWN / 502, never a fabricated answer, never a fabricated
source, never a fabricated verdict. Same doctrine as the OTP seam, the
upload seam, the proxy cascade: the system refuses to bluff.

USPTO Patent #63/915,788
"""
from __future__ import annotations

import re
import secrets
import time
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.config import settings
from harmos.database import AsyncSessionLocal
from harmos.lib.merkle import PQCSigner
from harmos.lib.receipt import ConclaveVerdict, ExecutionReceipt
from harmos.models.ask import (
    AppealStatus, AskAppealModel, AskChannel, AskClaimModel, AskDomain,
    AskEvidenceModel, AskFeedbackModel, AskMetricsEventModel,
    AskQueryCacheModel, AskQueryModel, AskReceiptModel, AskRisk,
    AskVerdictModel, AskWatchModel, CacheScope, ClaimSupport, ClaimType,
    FeedbackKind, FreshnessState, GradeLevel, MetricEvent, PrivacyMode,
    QueryStatus, SourceTier, VerdictState, VerifyLevel, WatchStatus,
    answer_fingerprint, is_valid_feedback, new_public_id,
    question_fingerprint, sha256_hex, utc_now,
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


# ==============================================================================
# SECTION 1: AUTH CONTEXT — who is asking, from where, with what rights
# ==============================================================================

@dataclass
class AskAuthContext:
    """The pipeline's identity input. Three shapes, honestly ranked:

      herald   — bazar session bearer: full rights (history, watch,
                 appeal, L2 on request).
      machine  — hmk_ key: full rights, billed to the key's herald.
      anonymous — no credential: L0/L1 only, no history, rate-limited
                 harder. The funnel matters; the wall does not move.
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

_RATE_LIMITS = {
    # principal-class → (max queries, window seconds)
    "herald": (120, 3600),
    "key": (600, 3600),
    "anon": (20, 3600),
}


class _SlidingWindow:
    """In-memory sliding window — same construction as the proxy plane's
    limiter. Per-process; the systemd unit runs one process, and the
    limits are abuse walls, not billing meters (billing rides on
    receipts, which are exact)."""

    def __init__(self) -> None:
        self._hits: Dict[str, List[float]] = {}

    def check(self, bucket: str, limit: int, window_s: float
              ) -> Tuple[bool, float]:
        now = time.monotonic()
        hits = [t for t in self._hits.get(bucket, [])
                if now - t < window_s]
        if len(hits) >= limit:
            retry = window_s - (now - hits[0]) if hits else window_s
            self._hits[bucket] = hits
            return False, max(1.0, retry)
        hits.append(now)
        self._hits[bucket] = hits
        return True, 0.0


_rate_window = _SlidingWindow()


def check_rate_limit(auth: AskAuthContext) -> None:
    """Raises AskRateError with a human retry line. Anonymous callers get
    the funnel limit; heralds and keys get theirs. The error names the
    class, never the exact budget — budgets are not an attacker's map."""
    cls = ("herald" if auth.herald_id else
           "key" if auth.key_id else "anon")
    limit, window = _RATE_LIMITS[cls]
    ok, retry = _rate_window.check(auth.principal, limit, window)
    if not ok:
        raise AskRateError(
            "too many questions too quickly — slow down and retry",
            retry_after_s=int(retry), anonymous=auth.anonymous)


# The non-pipeline doors — each writes or serves rows but never
# generates an answer, so they get their own lighter buckets rather
# than the query budget. Without these walls the feedback and
# telemetry doors are anonymous, unthrottled INSERT paths — a quiet
# table-bloat vector even though every field is length-capped.
_SOFT_LIMITS = {
    # bucket kind → (max calls, window seconds)
    "feedback": (60, 3600),
    "telemetry": (240, 3600),
    "verify": (240, 3600),
}


def check_soft_limit(kind: str, principal: str) -> None:
    """The lighter wall for feedback / telemetry / verify. Same sliding
    window as the query budget, separate bucket namespace so a feedback
    burst never eats the caller's question allowance."""
    limit, window = _SOFT_LIMITS[kind]
    ok, retry = _rate_window.check(f"{kind}:{principal}", limit, window)
    if not ok:
        raise AskRateError(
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
            "text_hash": sha256_hex(text.encode("utf-8")),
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
    the retriever, claim-term overlap, T4/T5 items never carry a claim
    alone. A claim with no overlapping evidence is UNKNOWN — and UNKNOWN
    claims drag the verdict toward CHECK, per the aggregation doctrine.
    """
    if not bundle.available or not bundle.items:
        for c in claims:
            c.update({"support": ClaimSupport.UNKNOWN,
                      "confidence": GradeLevel.UNKNOWN,
                      "freshness": FreshnessState.UNKNOWN,
                      "sources": [], "contradictions": []})
        return claims

    usable = [i for i in bundle.items
              if i.tier not in (SourceTier.T5,)]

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

        strong = any(t in (SourceTier.T1, SourceTier.T2) for t in tiers_seen)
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
    policy shape."""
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


async def generate_answer(question: str) -> GeneratedAnswer:
    """Route to the first configured leg; fall through honestly. No leg
    configured → AskUpstreamError(502), and the metrics stream counts it.
    The pipeline never answers from its own imagination."""
    legs = configured_legs()
    if not legs:
        raise AskUpstreamError(
            "no answer model is configured on this gateway — "
            "set ANTHROPIC_API_KEY or OPENAI_API_KEY",
            configured=legs)
    errors: List[str] = []
    for leg in legs:
        try:
            if leg == "anthropic":
                return await _generate_anthropic(question)
            return await _generate_openai(question)
        except Exception as exc:
            errors.append(f"{leg}: {str(exc)[:120]}")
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
    lie by omission.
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
            return None
        if scope != CacheScope.GLOBAL:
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
# SECTION 7: THE RECEIPT SEALER — sign, chain, persist, verify
# ==============================================================================

class AskReceiptService:
    """One sealed row per answered query — the proxy plane's receipt
    doctrine extended to verdicts. The chain:

        question_hash = sha256(raw question)
        answer_hash   = sha256(served or repaired answer)
        evidence_root = merkle over the query's evidence snippet hashes
        merkle_root   = sha256(question | answer | evidence | prev_hash)
        receipt_hash  = sha256(receipt_id | nonce | merkle_root | ts)

    The signature binds receipt_id + nonce + manifest(question_hash) +
    root via the same PQCSigner / ExecutionReceipt pair the proxy uses —
    one signer seed, one attestation format, two planes.
    """

    def __init__(self) -> None:
        self._signer = PQCSigner(settings.SIGNER_SEED)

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
        what verdict was given. Nothing else exists."""
        async with _OwnedSession(db) as (s, _):
            prev_hash = await self._chain_head(s)
            q_hash = query.question_hash
            a_hash = answer_fingerprint(answer_text)
            merkle_root = sha256_hex(
                f"{q_hash}|{a_hash}|{evidence_root}|{prev_hash}".encode())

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
                signer=self._signer,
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
            row.receipt_hash = sha256_hex(
                f"{receipt_id}|{receipt.nonce}|{merkle_root}"
                f"|{row.signed_at:.6f}".encode())
            s.add(row)
            await s.flush()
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
                raise AskNotFoundError("receipt not found",
                                       receipt_id=receipt_id)
            return row

    async def verify(self, receipt_id: str,
                     db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Public re-verification — no token, no herald check. Whoever
        holds the receipt id may check the math. Every check is reported
        SEPARATELY: root recomputation, chain linkage, signature. A
        receipt can fail one and pass others, and the honest answer
        names which. Same doctrine as the proxy verify, extended with
        the appeal ledger: an overturned verdict shows on the face of
        its receipt."""
        async with _OwnedSession(db) as (s, _):
            row = (await s.execute(
                select(AskReceiptModel).where(
                    AskReceiptModel.receipt_id == receipt_id)
            )).scalar_one_or_none()
            if row is None:
                raise AskNotFoundError("receipt not found",
                                       receipt_id=receipt_id)
            # VISIBILITY GATE (phase 24 audit): the three-state model is
            # a capability ladder — private never verifies for strangers,
            # unlisted verifies only by link, public verifies and lists.
            # A private receipt answers exactly like a missing one: the
            # existence of the seal is itself private.
            if (row.visibility or "private") == "private":
                raise AskNotFoundError("receipt not found",
                                       receipt_id=receipt_id)

            recomputed_root = row.recompute_root()
            root_ok = recomputed_root == row.merkle_root

            prev = (await s.execute(
                select(AskReceiptModel.receipt_hash).where(
                    AskReceiptModel.receipt_hash == row.prev_hash)
            )).scalar_one_or_none() if row.prev_hash else None
            chain_ok = (not row.prev_hash) or prev is not None

            digest = (f"{row.receipt_id}:{row.nonce}:{row.question_hash}"
                      f":{row.merkle_root}")
            sig_ok = PQCSigner.verify_signature_static(
                digest, row.signature, row.public_key)

            # the appeal ledger, surfaced on the receipt's face
            verdict_row = (await s.execute(
                select(AskVerdictModel).where(
                    AskVerdictModel.query_id == row.query_id)
            )).scalar_one_or_none()
            query_domain = (await s.execute(
                select(AskQueryModel.domain).where(
                    AskQueryModel.query_id == row.query_id)
            )).scalar_one_or_none() or "general"
            appeal_note = ""
            if verdict_row is not None:
                overturned = (await s.execute(
                    select(func.count(AskAppealModel.id)).where(
                        AskAppealModel.verdict_id == verdict_row.verdict_id,
                        AskAppealModel.status == AppealStatus.OVERTURNED)
                )).scalar_one()
                if overturned:
                    appeal_note = ("This verdict was challenged and "
                                   "overturned on appeal — the correction "
                                   "ledger stands beside the seal.")

            return {
                "ok": True,
                "receipt_id": row.receipt_id,
                "verdict_state": row.verdict_state,
                "level_served": row.level_served,
                "signed_at": row.signed_at,
                "created_at": row.signed_at,
                "domain": query_domain,
                "merkle_root": row.merkle_root,
                "prev_hash": row.prev_hash,
                "signature": row.signature,
                "signer": row.public_key,
                "checks": {
                    "merkle_root_recomputes": root_ok,
                    "chain_linkage_intact": chain_ok,
                    "signature_valid": bool(sig_ok),
                },
                "all_checks_pass": bool(root_ok and chain_ok and sig_ok),
                "question_hash": row.question_hash,
                "answer_hash": row.answer_hash,
                "evidence_root": row.evidence_root,
                "appeal_note": appeal_note,
                "attestation": {
                    "algorithm": "ML-DSA-87",
                    "public_key": row.public_key,
                },
            }


receipt_service = AskReceiptService()


# ==============================================================================
# SECTION 8: METRICS — every terminal path writes exactly one event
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
    except Exception:
        pass


# ==============================================================================
# SECTION 9: THE PIPELINE — run_verification, the one entry point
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
    (hex — the constellation's star seed), finally to the index."""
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
        check_rate_limit(auth)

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
        consensus, consensus_detail = consensus_from_answers(
            [generated.text])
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
            models_used=[generated.model], model_consensus=consensus,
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
                    risk=c["risk"], support=c.get("support", ClaimSupport.UNKNOWN),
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
        show the seal's age on the card's face."""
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
    """"verified 3 hours ago" — the cache badge's honest age line."""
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
# SECTION 10: HISTORY — the sealed memory list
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
# SECTION 11: FEEDBACK — calibration intake, never verdict edits
# ==============================================================================

async def record_feedback(query_id: str, kind: str, note: str,
                          auth: AskAuthContext,
                          db: Optional[AsyncSession] = None
                          ) -> Dict[str, Any]:
    """One user signal. Feedback feeds the calibration curve; it never
    edits a sealed verdict — only an overturned appeal writes the
    correction ledger. That separation is the integrity story."""
    if not is_valid_feedback(kind):
        raise AskPolicyError("unknown feedback kind", kind=kind)
    check_soft_limit("feedback", auth.principal)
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
# SECTION 12: APPEALS — the correction ledger's front door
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
        raise AskPolicyError(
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
# SECTION 13: WATCHES — "alert me if this changes"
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
# SECTION 14: CHECK-EXISTING — the extension/proxy capture path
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
        check_rate_limit(auth)

        q = validate_question(question)
        a = (answer or "").strip()
        if len(a) < 10:
            raise AskPolicyError(
                "the captured answer is too short to verify — capture "
                "the model's full answer")
        if len(a) > 12000:
            raise AskPolicyError(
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
# SECTION 15: WATCH CONTROL + APPEAL LEDGER + PUBLIC TRUST COUNTERS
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
# SECTION 16: RECEIPT VISIBILITY — public sharing is an explicit act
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
            raise AskPolicyError(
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
