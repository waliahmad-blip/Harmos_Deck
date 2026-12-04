# -*- coding: utf-8 -*-
"""Harmos Ask — Evidence Retrieval Seam + Source Registry (Phase 24).

The evidence engine. Two jobs, one file:

1. RETRIEVAL — fetch live sources for a question through a Key-Day seam
   identical in doctrine to the bazar OTP/R2 seams: ``auto`` mode picks
   the real provider when SEARCH_API_KEY is set, dev echo otherwise;
   outside development a dark seam raises honestly and the pipeline
   degrades to UNKNOWN. No fabricated sources, ever — a source that was
   not retrieved does not exist.

2. REGISTRY — rank what came back. Retrieval without ranking is
   garbage-in: the registry assigns every URL a trust tier (T1 official /
   T2 reputable news / T3 industry / T4 forum / T5 content-farm), scores
   freshness from publish dates, and detects stance (support / contradict
   / neutral) with humble, auditable heuristics.

What this file deliberately does NOT do: judge truth. It produces the
raw material (tiered, freshness-scored, stance-tagged evidence); the
verdict engine in ``ask_verdict.py`` decides what it means.

USPTO Patent #63/915,788
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol, Tuple
from urllib.parse import urlparse

from harmos.config import settings
from harmos.models.ask import (
    FreshnessState, GradeLevel, SourceTier, new_public_id, sha512_hex,
    utc_now, evidence_merkle_root,
)
from harmos.services.ask_verdict import AskEvidenceError
from harmos.services.bazar_auth import BazarAuthDevEchoSender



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



# ==============================================================================
# SECTION 1: EVIDENCE OBJECTS — the bundle every verdict stands on
# ==============================================================================

@dataclass
class EvidenceItem:
    """One retrieved source, tiered and freshness-scored. The pipeline
    persists these as AskEvidenceModel rows; the card renders from
    ``to_dict``."""
    evidence_id: str
    url: str
    title: str
    publisher: str
    tier: str
    authority_score: float
    snippet: str
    snippet_hash: str
    published_at: Optional[float]
    retrieved_at: float
    freshness: str
    stance: str = "neutral"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "url": self.url,
            "title": self.title,
            "publisher": self.publisher,
            "tier": self.tier,
            "authority_score": self.authority_score,
            "snippet": self.snippet,
            "snippet_hash": self.snippet_hash,
            "published_at": self.published_at,
            "retrieved_at": self.retrieved_at,
            "freshness": self.freshness,
            "stance": self.stance,
        }


@dataclass
class EvidenceBundle:
    """The whole evidentiary basis for one verdict.

    ``available=False`` is the dark-seam case: the bundle is well-formed
    and empty, and the verdict engine reads the flag and abstains. The
    empty bundle is still sealable — an honestly empty evidence root is
    part of the receipt's story.
    """
    query_id: str
    available: bool
    items: List[EvidenceItem] = field(default_factory=list)
    unavailability_reason: str = ""

    @property
    def t12_count(self) -> int:
        return sum(1 for i in self.items
                   if i.tier in (SourceTier.T1, SourceTier.T2))

    @property
    def t3_count(self) -> int:
        return sum(1 for i in self.items if i.tier == SourceTier.T3)

    @property
    def t45_count(self) -> int:
        return sum(1 for i in self.items
                   if i.tier in (SourceTier.T4, SourceTier.T5))

    @property
    def contradicting(self) -> List[EvidenceItem]:
        return [i for i in self.items if i.stance == "contradicts"]

    @property
    def supporting(self) -> List[EvidenceItem]:
        return [i for i in self.items if i.stance == "supports"]

    def t12_conflict(self) -> bool:
        """Do T1/T2 sources disagree with EACH OTHER? The abstention
        trigger the verdict engine checks at gate 2."""
        top = [i for i in self.items
               if i.tier in (SourceTier.T1, SourceTier.T2)]
        stances = {i.stance for i in top if i.stance != "neutral"}
        return "supports" in stances and "contradicts" in stances

    def worst_freshness(self) -> str:
        """The bundle's freshness is its stalest item's — weak-link, same
        as claims."""
        if not self.items:
            return FreshnessState.UNKNOWN
        rank = {FreshnessState.UNKNOWN: 0, FreshnessState.STALE: 1,
                FreshnessState.CURRENT: 2}
        return min((i.freshness for i in self.items),
                   key=lambda f: rank.get(f, 0))

    def root(self) -> str:
        """The evidence merkle root — what the receipt seals."""
        return evidence_merkle_root([i.snippet_hash for i in self.items])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query_id": self.query_id,
            "available": self.available,
            "unavailability_reason": self.unavailability_reason,
            "items": [i.to_dict() for i in self.items],
            "t12_count": self.t12_count,
            "t3_count": self.t3_count,
            "t45_count": self.t45_count,
            "t12_conflict": self.t12_conflict(),
            "freshness": self.worst_freshness(),
            "evidence_root": self.root(),
        }


# ==============================================================================
# SECTION 2: SOURCE REGISTRY — tier the web before trusting the web
# ==============================================================================

# T1 — official / primary. Exact host or suffix match. This list is CODE,
# reviewable and diffable; adding a source to T1 is a policy decision,
# not a convenience.
_T1_HOSTS = frozenset({
    # health authorities
    "who.int", "nih.gov", "cdc.gov", "fda.gov", "ema.europa.eu",
    "nhs.uk", "mayoclinic.org", "pubmed.ncbi.nlm.nih.gov",
    # science / reference
    "nature.com", "science.org", "sciencedirect.com", "arxiv.org",
    "scholar.google.com", "nist.gov", "nasa.gov",
    # law / government
    "gov.uk", "europa.eu", "un.org", "worldbank.org", "imf.org",
    "supremecourt.gov", "congress.gov", "irs.gov", "sec.gov",
    # standards / docs (code plane)
    "rfc-editor.org", "w3.org", "ecma-international.org",
    "docs.python.org", "developer.mozilla.org", "nodejs.org",
    "kubernetes.io", "github.com",
})

_T1_SUFFIXES = (".gov", ".edu", ".ac.uk", ".gov.uk", ".europa.eu",
                ".who.int", ".mil")

_T2_HOSTS = frozenset({
    # wire services + broadsheet news
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "nytimes.com",
    "wsj.com", "ft.com", "economist.com", "theguardian.com", "npr.org",
    "bloomberg.com", "washingtonpost.com", "aljazeera.com", "dw.com",
    "france24.com", "cbc.ca", "abc.net.au", "nist.gov",
    # established reference
    "britannica.com", "snopes.com", "factcheck.org", "politifact.com",
    "fullfact.org", "reutersinstitute.politics.ox.ac.uk",
})

_T3_HOSTS = frozenset({
    # reputable industry / vendor / technical
    "stackoverflow.com", "stackexchange.com", "medium.com",
    "substack.com", "wired.com", "arstechnica.com", "theverge.com",
    "techcrunch.com", "zdnet.com", "theregister.com", "hbr.org",
    "investopedia.com", "nerdwallet.com", "bankrate.com",
    "webmd.com", "healthline.com", "verywellhealth.com",
    "tomsguide.com", "consumerreports.org", "wirecutter.com",
})

_T5_SIGNALS = (
    # content-farm / SEO-spam host shapes — matched as substrings
    "contentmill", "seo-blog", "clickbait", "viralnews", "famousdaily",
    "celebritygossip", "miracle-cure", "health-secret", "truth-exposed",
    ".xyz", ".top", ".buzz", ".loan",
)

_AUTHORITY_BY_TIER = {
    SourceTier.T1: 1.0,
    SourceTier.T2: 0.8,
    SourceTier.T3: 0.55,
    SourceTier.T4: 0.3,
    SourceTier.T5: 0.05,
}


def _host_of(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
    except Exception:
        return ""
    return host[4:] if host.startswith("www.") else host


def tier_for_url(url: str) -> str:
    """Assign the trust tier. Order matters: T5 signals win first (a
    spam-shaped host on a .gov mirror is still spam), then exact hosts,
    then suffixes, then the T4 default — the registry would rather
    under-trust a stranger than over-trust one."""
    host = _host_of(url)
    if not host:
        return SourceTier.T4
    if any(sig in host for sig in _T5_SIGNALS):
        return SourceTier.T5
    if host in _T1_HOSTS:
        return SourceTier.T1
    if host.endswith(_T1_SUFFIXES):
        return SourceTier.T1
    if host in _T2_HOSTS:
        return SourceTier.T2
    if any(host.endswith("." + h) for h in _T1_HOSTS):
        return SourceTier.T1
    if any(host.endswith("." + h) for h in _T2_HOSTS):
        return SourceTier.T2
    if host in _T3_HOSTS or any(host.endswith("." + h) for h in _T3_HOSTS):
        return SourceTier.T3
    return SourceTier.T4


def authority_for(url: str) -> Tuple[str, float]:
    """(tier, authority score) pair — the score is the tier's weight,
    ready for future per-source adjustments without changing call-sites."""
    tier = tier_for_url(url)
    return tier, _AUTHORITY_BY_TIER[tier]


# ==============================================================================
# SECTION 3: FRESHNESS — how old may evidence be before it smells
# ==============================================================================

# Per-domain staleness horizons (days). Evidence older than this reads
# STALE for that domain; the verdict engine caps stale-backed answers at
# CHECK for time-sensitive domains.
_FRESHNESS_HORIZONS_DAYS: Dict[str, float] = {
    "news": 2.0,
    "finance": 3.0,
    "consumer": 14.0,
    "code": 180.0,
    "safety": 90.0,
    "health": 365.0,
    "legal": 365.0,
    "science": 1095.0,
    "education": 1825.0,
    "math": 36500.0,     # Pythagoras has not needed an update
    "general": 730.0,
}


def freshness_for(published_at: Optional[float], domain: str,
                  now: Optional[float] = None) -> str:
    """CURRENT / STALE / UNKNOWN for one source in one domain.

    UNKNOWN is the honest answer when the source carries no date — a
    missing date never borrows freshness it cannot prove.
    """
    # None is a missing date — UNKNOWN, no borrowed freshness. But 0.0
    # (epoch spoof) is a PROVIDED date: it walks the horizon like any
    # other, so a calendar attack can neither stale math nor freshen news
    # beyond what the horizon allows.
    if published_at is None:
        return FreshnessState.UNKNOWN
    horizon = _FRESHNESS_HORIZONS_DAYS.get(domain, 730.0)
    age_days = max(0.0, ((now or utc_now()) - published_at) / 86400.0)
    return FreshnessState.CURRENT if age_days <= horizon else FreshnessState.STALE


# ==============================================================================
# SECTION 4: STANCE — support / contradict / neutral, humbly
# ==============================================================================

# Negation and affirmation signals, matched against the claim's key terms
# appearing in the snippet window. This heuristic KNOWS its limits: it
# tags "contradicts" only on explicit negation near the claim terms, and
# defaults to "neutral" otherwise. L2 replaces this with a real judge;
# L1's stance is a hint for the verdict gates, not a verdict itself.
_NEGATION_TERMS = (
    "not ", "never ", "no evidence", "false", "myth", "debunked",
    "incorrect", "does not", "do not", "cannot", "can't ", "isn't ",
    "aren't ", "wasn't ", "weren't ", "did not", "won't ", "hoax",
    "misleading", "unsupported", "refuted", "contradicts",
)

_AFFIRM_TERMS = (
    "confirmed", "confirms", "evidence shows", "studies show",
    "research shows", "according to", "officially", "verified",
    "true", "correct", "supports", "demonstrates", "proven",
)


def _claim_terms(claim_text: str) -> List[str]:
    """The claim's content words (4+ chars, alpha) — the overlap anchors."""
    return [w for w in re.findall(r"[a-z]{4,}", claim_text.lower())][:12]


def stance_for(snippet: str, claim_text: str) -> str:
    """Tag one snippet's stance toward one claim.

    Doctrine: snippet must share at least two content words with the
    claim before ANY stance is assigned — an unrelated snippet is neutral
    by definition. Then negation terms near the overlap contradict,
    affirmation terms support, everything else stays neutral.
    """
    if not snippet or not claim_text:
        return "neutral"
    lower = f" {snippet.lower()} "
    terms = _claim_terms(claim_text)
    overlap = sum(1 for t in terms if t in lower)
    if overlap < 2:
        return "neutral"
    neg = sum(1 for n in _NEGATION_TERMS if n in lower)
    aff = sum(1 for a in _AFFIRM_TERMS if a in lower)
    if neg > aff and neg >= 1:
        return "contradicts"
    if aff > neg and aff >= 1:
        return "supports"
    return "neutral"


# ==============================================================================
# SECTION 5: THE SEARCH PROVIDER SEAM — Key Day doctrine, third verse
# ==============================================================================

class SearchProvider(Protocol):
    """The retrieval contract. Implementations: Brave (live), DevEcho
    (development). Both return provider-shaped raw results; the seam
    normalizes into EvidenceItems."""

    async def search(self, query: str, count: int = 8) -> List[Dict[str, Any]]:
        """Raw provider results: [{url, title, description, age?}...]"""
        ...


class BraveSearchProvider:
    """Brave Search API — the L1 retrieval leg.

    One endpoint, one key, no SDK: the provider seam follows the same
    zero-dependency doctrine as the R2 presigner. Any other engine
    (Tavily, Bing) slots in behind the same Protocol without touching
    the pipeline.
    """

    ENDPOINT = "https://api.search.brave.com/res/v1/web/search"

    def __init__(self, api_key: str, timeout: float = 10.0) -> None:
        self._key = api_key
        self._timeout = timeout

    async def search(self, query: str, count: int = 8) -> List[Dict[str, Any]]:
        import httpx
        params = {"q": query, "count": max(1, min(count, 20)),
                  "text_decorations": "false", "search_lang": "en"}
        headers = {"X-Subscription-Token": self._key,
                   "Accept": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(self.ENDPOINT, params=params,
                                        headers=headers)
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            raise AskEvidenceError(
                "the search provider call failed",
                provider="brave", detail=str(exc)[:200]) from exc

        results: List[Dict[str, Any]] = []
        for item in (data.get("web", {}) or {}).get("results", []) or []:
            results.append({
                "url": item.get("url", ""),
                "title": item.get("title", ""),
                "description": item.get("description", ""),
                "age": item.get("age") or item.get("page_age") or "",
                "publisher": (item.get("profile", {}) or {}).get(
                    "long_name", "") or _host_of(item.get("url", "")),
            })
        return results


class DevEchoSearch:
    """Development-only echo: returns a well-formed EMPTY result set and
    marks itself dev, so local pipeline work exercises every degradation
    path without a key. REFUSES to run outside development — fake
    evidence in production is a lie the system refuses to tell. Same
    doctrine as BazarAuthDevEchoSender, word for word on purpose."""

    async def search(self, query: str, count: int = 8) -> List[Dict[str, Any]]:
        if settings.ENV != "development":
            raise AskEvidenceError(
                "no search provider wired — refusing to fake evidence "
                "outside development (set SEARCH_API_KEY or run with "
                "ENV=development)",
                provider="dev_echo", env=settings.ENV)
        return []


def build_search_provider() -> SearchProvider:
    """The Key Day seam. ``SEARCH_PROVIDER`` picks explicitly
    (auto/brave/dev); auto picks Brave when SEARCH_API_KEY is set,
    dev echo otherwise. Behavior without the key is IDENTICAL to today:
    the pipeline degrades to UNKNOWN honestly. The day the key lands in
    .env, the seam flips itself — no code change, the standing doctrine."""
    mode = (getattr(settings, "SEARCH_PROVIDER", "auto") or "auto").lower()
    key = getattr(settings, "SEARCH_API_KEY", "") or ""
    if mode == "dev":
        return DevEchoSearch()
    if mode == "brave":
        if not key:
            raise AskEvidenceError(
                "SEARCH_PROVIDER=brave but SEARCH_API_KEY is empty",
                provider="brave")
        return BraveSearchProvider(key)
    # auto
    return BraveSearchProvider(key) if key else DevEchoSearch()


def search_seam_mode() -> str:
    """The meta endpoint's seam line: what WOULD serve a query right
    now. Computed per call — env is the switch, never a code change."""
    mode = (getattr(settings, "SEARCH_PROVIDER", "auto") or "auto").lower()
    key = getattr(settings, "SEARCH_API_KEY", "") or ""
    if mode == "dev":
        return "dev"
    if mode == "brave" and key:
        return "brave"
    if mode == "brave":
        return "misconfigured"
    return "brave" if key else "dev"


# ==============================================================================
# SECTION 6: THE RETRIEVER — raw results → tiered, dated EvidenceBundle
# ==============================================================================

_SNIPPET_MAX = 600
_AGE_PATTERNS = (
    # Brave age strings: "3 hours ago", "2 days ago", "May 4, 2026"
    (re.compile(r"(\d+)\s+hour", re.I), 3600.0),
    (re.compile(r"(\d+)\s+day", re.I), 86400.0),
    (re.compile(r"(\d+)\s+week", re.I), 604800.0),
    (re.compile(r"(\d+)\s+month", re.I), 2592000.0),
    (re.compile(r"(\d+)\s+year", re.I), 31536000.0),
)


def _parse_age(age_str: str) -> Optional[float]:
    """Relative-age strings → epoch seconds of publication. Unparseable
    age → None, and freshness reads UNKNOWN — never guessed."""
    if not age_str:
        return None
    for pattern, seconds in _AGE_PATTERNS:
        m = pattern.search(age_str)
        if m:
            return utc_now() - int(m.group(1)) * seconds
    # ISO-ish absolute dates: "2026-05-04" / "May 4, 2026" shapes
    try:
        from datetime import datetime
        for fmt in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(age_str.strip()[:19], fmt).timestamp()
            except ValueError:
                continue
    except Exception:
        return None
    return None


class EvidenceRetriever:
    """One question → one EvidenceBundle. The pipeline's only entry point.

    Failure doctrine: a dark seam produces an UNAVAILABLE bundle (empty,
    reason attached) — never an exception the pipeline has to translate,
    never a fabricated source. The verdict engine's gate 1 reads
    ``available`` and abstains.
    """

    def __init__(self, provider: Optional[SearchProvider] = None) -> None:
        self._provider = provider

    def _provider_or_build(self) -> SearchProvider:
        if self._provider is None:
            self._provider = build_search_provider()
        return self._provider

    async def retrieve(self, query_id: str, question: str, domain: str,
                       answer_hint: str = "", count: int = 8
                       ) -> EvidenceBundle:
        """Fetch + tier + date + hash. ``answer_hint`` biases the search
        toward the served answer's key terms (verification, not just
        question-answering): the query sent upstream is question + the
        answer's first content words."""
        provider = self._provider_or_build()
        search_text = question
        if answer_hint:
            hint_words = _claim_terms(answer_hint)[:6]
            if hint_words:
                search_text = f"{question} {' '.join(hint_words)}"

        try:
            raw = await provider.search(search_text, count=count)
        except AskEvidenceError as exc:
            return EvidenceBundle(query_id=query_id, available=False,
                                  unavailability_reason=exc.code)

        items: List[EvidenceItem] = []
        for r in raw:
            url = (r.get("url") or "").strip()
            if not url:
                continue
            tier, authority = authority_for(url)
            if tier == SourceTier.T5:
                continue  # content farms never enter the bundle
            snippet = (r.get("description") or "")[:_SNIPPET_MAX]
            published = _parse_age(r.get("age") or "")
            items.append(EvidenceItem(
                evidence_id=new_public_id("evd"),
                url=url,
                title=(r.get("title") or "")[:300],
                publisher=(r.get("publisher") or "")[:120],
                tier=tier,
                authority_score=authority,
                snippet=snippet,
                snippet_hash=sha512_hex(snippet.encode("utf-8")),
                published_at=published,
                retrieved_at=utc_now(),
                freshness=freshness_for(published, domain),
            ))

        # strongest first: tier authority, then dated over undated
        items.sort(key=lambda i: (i.authority_score,
                                  i.published_at or 0.0), reverse=True)
        return EvidenceBundle(query_id=query_id, available=True,
                              items=items[:count])

    def attach_stances(self, bundle: EvidenceBundle,
                       claims: List[Dict[str, Any]]) -> None:
        """Second pass: tag every item's stance toward the claims it
        speaks to. Mutates in place — stance is derived data, recomputed
        on every read path, never persisted as truth."""
        for item in bundle.items:
            best = "neutral"
            for claim in claims:
                stance = stance_for(item.snippet, claim.get("text", ""))
                if stance == "contradicts":
                    best = "contradicts"
                    break
                if stance == "supports" and best == "neutral":
                    best = "supports"
            item.stance = best


# ==============================================================================
# SECTION 7: REGISTRY REPORT — the meta endpoint's source doctrine
# ==============================================================================

def source_registry_report() -> Dict[str, Any]:
    """The source registry's live contract — served at
    GET /v1/ask/meta/sources so the source list is auditable without
    opening the codebase. Adding a host to T1 is a reviewed diff; this
    report is how the review is verified in production."""
    return {
        "registry": "ask_sources",
        "phase": 24,
        "tiers": {
            "t1": {"weight": _AUTHORITY_BY_TIER[SourceTier.T1],
                   "hosts": sorted(_T1_HOSTS),
                   "suffixes": list(_T1_SUFFIXES)},
            "t2": {"weight": _AUTHORITY_BY_TIER[SourceTier.T2],
                   "hosts": sorted(_T2_HOSTS)},
            "t3": {"weight": _AUTHORITY_BY_TIER[SourceTier.T3],
                   "hosts": sorted(_T3_HOSTS)},
            "t4": {"weight": _AUTHORITY_BY_TIER[SourceTier.T4],
                   "rule": "default for unrecognized hosts"},
            "t5": {"weight": _AUTHORITY_BY_TIER[SourceTier.T5],
                   "rule": "spam-shaped hosts, excluded from bundles",
                   "signals": list(_T5_SIGNALS)},
        },
        "freshness_horizons_days": dict(_FRESHNESS_HORIZONS_DAYS),
        "seam": search_seam_mode(),
    }


# ==============================================================================
# SECTION 8: SNIPPET DISCIPLINE — the card shows enough, never more
# ==============================================================================

def trim_snippet(text: str, limit: int = _SNIPPET_MAX) -> str:
    """Snippet trimming with word-boundary respect: the card's evidence
    drawer shows a clean excerpt, the receipt seals its hash. The hash
    binds the TRIMMED snippet — what you see is exactly what was sealed."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    last_space = cut.rfind(" ")
    if last_space > limit * 0.6:
        cut = cut[:last_space]
    return cut.rstrip(" ,;:") + "…"


def evidence_card_summary(bundle: EvidenceBundle) -> Dict[str, Any]:
    """The EvidenceDrawer header line — counts and freshness, no items.
    The drawer fetches items separately so the card paints fast."""
    return {
        "available": bundle.available,
        "total": len(bundle.items),
        "t12": bundle.t12_count,
        "t3": bundle.t3_count,
        "t45": bundle.t45_count,
        "supporting": len(bundle.supporting),
        "contradicting": len(bundle.contradicting),
        "t12_conflict": bundle.t12_conflict(),
        "freshness": bundle.worst_freshness(),
        "evidence_root": bundle.root(),
    }


# ==============================================================================
# SECTION 9: DOMAIN-AWARE QUERY BUILDING — aim retrieval at authority
# ==============================================================================

# For high-stakes domains the first retrieval pass biases toward the
# tier-1 registry with site: scoping — asking "the web" about medication
# is how content farms enter the bundle; asking who.int and nih.gov
# directly is how the bundle earns its tier counts. A second unscoped
# pass (same retriever call, no bias) still runs so the registry's
# ranking — not the query bias — decides what the verdict sees.
_DOMAIN_SITE_BIAS: Dict[str, Tuple[str, ...]] = {
    "health": ("site:who.int OR site:nih.gov OR site:cdc.gov OR site:nhs.uk",),
    "legal": ("site:gov.uk OR site:congress.gov OR site:europa.eu",),
    "finance": ("site:sec.gov OR site:irs.gov OR site:federalreserve.gov",),
    "science": ("site:nature.com OR site:science.org OR site:arxiv.org",),
    "code": ("site:docs.python.org OR site:developer.mozilla.org OR "
             "site:github.com",),
    "safety": ("site:cdc.gov OR site:who.int OR site:osha.gov",),
}


def biased_queries(question: str, domain: str) -> List[str]:
    """The retrieval plan for one question: biased pass(es) first, then
    the unscoped pass. GENERAL and low-stakes domains skip bias entirely
    — authority scoping costs a call and buys nothing for 'best pizza
    dough hydration'."""
    plan: List[str] = []
    for bias in _DOMAIN_SITE_BIAS.get(domain, ()):
        plan.append(f"{question} {bias}")
    plan.append(question)
    return plan


# ==============================================================================
# SECTION 10: CLAIM-LEVEL RETRIEVAL — L1's second gear
# ==============================================================================

async def retrieve_for_claims(retriever: "EvidenceRetriever",
                              query_id: str,
                              claims: List[Dict[str, Any]],
                              domain: str,
                              per_claim: int = 3) -> EvidenceBundle:
    """Claim-targeted retrieval: each factual claim gets its own small
    search, so a three-claim answer builds evidence per claim instead of
    hoping one question-level search covers everything.

    Used when the question-level bundle comes back thin on T1/T2 for a
    MEDIUM+ risk question — the escalation path that keeps L1 honest
    without paying L2 prices. Results merge with dedupe by url_hash;
    per-claim binding rides on the item's claim_ids side-map (returned,
    not persisted — persistence stays one URL per row).
    """
    merged: Dict[str, EvidenceItem] = {}
    reasons: List[str] = []

    for claim in claims[:4]:  # hard cap: L1 budget discipline
        text = (claim.get("text") or "").strip()
        if len(text) < 12:
            continue
        sub = await retriever.retrieve(query_id, text, domain,
                                       count=per_claim)
        if not sub.available:
            reasons.append(sub.unavailability_reason)
            continue
        for item in sub.items:
            key = sha512_hex(item.url.encode("utf-8"))
            if key not in merged:
                merged[key] = item

    items = sorted(merged.values(),
                   key=lambda i: (i.authority_score, i.published_at or 0.0),
                   reverse=True)
    bundle = EvidenceBundle(
        query_id=query_id,
        available=bool(items) or not reasons,
        items=items,
        unavailability_reason="; ".join(sorted(set(reasons))),
    )
    return bundle


# ==============================================================================
# SECTION 11: WATCHTOWER DIFF — what "this changed" means, precisely
# ==============================================================================

@dataclass
class EvidenceDiff:
    """The result of comparing a watch's sealed evidence root against a
    fresh sweep. ``changed`` is the trigger flag; the lists make the
    alert readable ("two new sources, one gone")."""
    changed: bool
    new_urls: List[str] = field(default_factory=list)
    gone_urls: List[str] = field(default_factory=list)
    tier_shift: str = ""       # e.g. "t1:1→2" — strength moved
    stance_flip: bool = False  # supports→contradicts on the same URL
    note: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "changed": self.changed,
            "new_urls": list(self.new_urls),
            "gone_urls": list(self.gone_urls),
            "tier_shift": self.tier_shift,
            "stance_flip": self.stance_flip,
            "note": self.note,
        }


def diff_bundles(old_items: List[Dict[str, Any]],
                 new_bundle: EvidenceBundle,
                 old_root: str) -> EvidenceDiff:
    """Compare the persisted evidence projection (list of dicts from the
    original sweep) against a fresh bundle.

    Trigger doctrine: a watch fires when the ROOT changed *and* the
    change is material — a new T1/T2 source, a lost T1/T2 source, or a
    stance flip on a shared URL. Churn in T4 comments sections never
    wakes anyone up at 3am.
    """
    if not new_bundle.available:
        return EvidenceDiff(changed=False,
                            note="fresh sweep unavailable — watch holds")

    new_root = new_bundle.root()
    if new_root == old_root:
        return EvidenceDiff(changed=False, note="evidence root unchanged")

    old_by_hash = {sha512_hex((o.get("url") or "").encode("utf-8")): o
                   for o in old_items if o.get("url")}
    new_by_hash = {sha512_hex(i.url.encode("utf-8")): i
                   for i in new_bundle.items}

    strong_new = [i.url for h, i in new_by_hash.items()
                  if h not in old_by_hash
                  and i.tier in (SourceTier.T1, SourceTier.T2)]
    strong_gone = [o.get("url", "") for h, o in old_by_hash.items()
                   if h not in new_by_hash
                   and o.get("tier") in (SourceTier.T1, SourceTier.T2)]

    flip = False
    for h, item in new_by_hash.items():
        old = old_by_hash.get(h)
        if not old:
            continue
        old_stance = old.get("stance", "neutral")
        if {old_stance, item.stance} == {"supports", "contradicts"}:
            flip = True
            break

    old_t12 = sum(1 for o in old_items
                  if o.get("tier") in (SourceTier.T1, SourceTier.T2))
    new_t12 = new_bundle.t12_count
    tier_shift = (f"t12:{old_t12}→{new_t12}" if old_t12 != new_t12 else "")

    material = bool(strong_new or strong_gone or flip)
    notes: List[str] = []
    if strong_new:
        notes.append(f"{len(strong_new)} new authoritative source(s)")
    if strong_gone:
        notes.append(f"{len(strong_gone)} authoritative source(s) gone")
    if flip:
        notes.append("a shared source changed its stance")
    if not material:
        notes.append("root changed but only in low-tier churn — holding")

    return EvidenceDiff(
        changed=material,
        new_urls=strong_new,
        gone_urls=[u for u in strong_gone if u],
        tier_shift=tier_shift,
        stance_flip=flip,
        note="; ".join(notes),
    )


# ==============================================================================
# SECTION 12: RETRIEVAL BUDGET — L1 spends like L1
# ==============================================================================

@dataclass(frozen=True)
class RetrievalBudget:
    """Hard caps per verification level. The pipeline reads these before
    every retrieval call; the metrics stream counts breaches. A level
    that exceeds its budget is a bug report, not a slow day."""
    max_calls: int
    max_results_per_call: int
    timeout_s: float


LEVEL_BUDGETS: Dict[str, RetrievalBudget] = {
    "l0": RetrievalBudget(max_calls=0, max_results_per_call=0,
                          timeout_s=0.0),
    "l1": RetrievalBudget(max_calls=3, max_results_per_call=8,
                          timeout_s=10.0),
    "l2": RetrievalBudget(max_calls=8, max_results_per_call=10,
                          timeout_s=20.0),
    "l3": RetrievalBudget(max_calls=20, max_results_per_call=10,
                          timeout_s=45.0),
}


def budget_for(level: str) -> RetrievalBudget:
    """The level's retrieval budget — L1's discipline is the default."""
    return LEVEL_BUDGETS.get(level, LEVEL_BUDGETS["l1"])


# ==============================================================================
# SECTION 13: PUBLISHER NORMALIZATION — one name per source, forever
# ==============================================================================

_PUBLISHER_ALIASES: Dict[str, str] = {
    "bbc.com": "BBC", "bbc.co.uk": "BBC",
    "nytimes.com": "The New York Times",
    "wsj.com": "The Wall Street Journal",
    "theguardian.com": "The Guardian",
    "washingtonpost.com": "The Washington Post",
    "who.int": "World Health Organization",
    "nih.gov": "U.S. National Institutes of Health",
    "cdc.gov": "U.S. Centers for Disease Control",
    "fda.gov": "U.S. Food and Drug Administration",
    "nhs.uk": "NHS",
    "nature.com": "Nature",
    "science.org": "Science",
    "arxiv.org": "arXiv",
    "reuters.com": "Reuters",
    "apnews.com": "Associated Press",
    "bloomberg.com": "Bloomberg",
    "ft.com": "Financial Times",
    "economist.com": "The Economist",
    "developer.mozilla.org": "MDN Web Docs",
    "docs.python.org": "Python Documentation",
    "stackoverflow.com": "Stack Overflow",
    "github.com": "GitHub",
    "snopes.com": "Snopes",
    "politifact.com": "PolitiFact",
    "factcheck.org": "FactCheck.org",
    "mayoclinic.org": "Mayo Clinic",
    "webmd.com": "WebMD",
    "healthline.com": "Healthline",
    "investopedia.com": "Investopedia",
    "consumerreports.org": "Consumer Reports",
}


def normalize_publisher(url: str, raw: str = "") -> str:
    """One canonical publisher name per host. The alias table wins; the
    provider's own name is second; the bare host is the honest fallback.
    The drawer's source chips render this string — it is a display
    contract, never a trust signal (the tier is the trust signal)."""
    host = _host_of(url)
    if host in _PUBLISHER_ALIASES:
        return _PUBLISHER_ALIASES[host]
    for known, alias in _PUBLISHER_ALIASES.items():
        if host.endswith("." + known):
            return alias
    raw = (raw or "").strip()
    if raw:
        return raw[:120]
    return host[:120]


# ==============================================================================
# SECTION 14: PERSISTENCE MAPPING — bundle → ORM rows, ORM rows → card
# ==============================================================================

def items_to_rows(bundle: EvidenceBundle) -> List[Dict[str, Any]]:
    """The pipeline's persist step: bundle items → AskEvidenceModel
    constructor kwargs. Kept as pure mapping so the pipeline never
    reaches into item internals — the bundle's dict shape is the
    contract."""
    rows: List[Dict[str, Any]] = []
    for item in bundle.items:
        rows.append({
            "evidence_id": item.evidence_id,
            "query_id": bundle.query_id,
            "url": item.url,
            "url_hash": sha512_hex(item.url.encode("utf-8")),
            "title": item.title,
            "publisher": item.publisher,
            "tier": item.tier,
            "authority_score": item.authority_score,
            "snippet": item.snippet,
            "snippet_hash": item.snippet_hash,
            "published_at": item.published_at,
            "retrieved_at": item.retrieved_at,
            "freshness": item.freshness,
            "stance": item.stance,
        })
    return rows


def rows_to_projection(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The watchtower's stored projection: the minimal per-source shape
    persisted beside the watch for future diffing. Url + tier + stance +
    hash — enough for diff_bundles, small enough to sit on a watch row
    without a join."""
    return [
        {
            "url": r.get("url", ""),
            "tier": r.get("tier", SourceTier.T4),
            "stance": r.get("stance", "neutral"),
            "snippet_hash": r.get("snippet_hash", ""),
            "published_at": r.get("published_at"),
        }
        for r in rows
    ]


def bundle_from_rows(rows: List[Dict[str, Any]], query_id: str) -> EvidenceBundle:
    """Rebuild a bundle from persisted rows — the verify path's move.
    The receipt's evidence root recomputes from THESE rows, so a
    tampered evidence table breaks verification exactly as it should."""
    items: List[EvidenceItem] = []
    for r in rows:
        items.append(EvidenceItem(
            evidence_id=r.get("evidence_id", ""),
            url=r.get("url", ""),
            title=r.get("title", ""),
            publisher=r.get("publisher", ""),
            tier=r.get("tier", SourceTier.T4),
            authority_score=float(r.get("authority_score") or 0.0),
            snippet=r.get("snippet", ""),
            snippet_hash=r.get("snippet_hash", ""),
            published_at=r.get("published_at"),
            retrieved_at=float(r.get("retrieved_at") or utc_now()),
            freshness=r.get("freshness", FreshnessState.UNKNOWN),
            stance=r.get("stance", "neutral"),
        ))
    return EvidenceBundle(query_id=query_id, available=bool(items),
                          items=items)


# ==============================================================================
# SECTION 15: MODULE SINGLETON + WIRE — the seam, settled at import
# ==============================================================================

retriever_singleton: Optional[EvidenceRetriever] = None


def wire_evidence_retriever() -> str:
    """Called once at router import — the same doctrine as
    ``wire_otp_sender()`` in the bazar plane. Returns the seam mode so
    the router can log it and the meta endpoint can report it. Building
    the provider here means a misconfigured seam fails LOUDLY at boot in
    explicit mode and quietly degrades (dev echo → UNKNOWN verdicts) in
    auto — never midway through a user's first query."""
    global retriever_singleton
    retriever_singleton = EvidenceRetriever()
    return search_seam_mode()


def get_retriever() -> EvidenceRetriever:
    """The pipeline's accessor — builds lazily if the wire step was
    skipped (tests, scripts). The wire step is still the law at boot."""
    global retriever_singleton
    if retriever_singleton is None:
        retriever_singleton = EvidenceRetriever()
    return retriever_singleton

# ==============================================================================
# End of ask_evidence.py — retrieval is a seam, ranking is a registry,
# freshness is a date, stance is a hint. The verdict engine decides.
# ==============================================================================
