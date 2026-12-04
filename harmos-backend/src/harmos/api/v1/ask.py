# -*- coding: utf-8 -*-
"""Harmos API v1 — ASK Router (Trust Decision Layer, Phase 24, Lane 2)

The consumer plane's only door. One question in, one Answer Card out:
answer, verdict (USE / CHECK / DO_NOT_USE / UNKNOWN), evidence bundle,
repair block when the answer failed, sealed receipt, cache badge. What
the Bazar is to deals, Ask is to answers — the notary of belief.

Auth doctrine — three doors, one card:
  1. Herald bearer (bazar session JWT): full rights — history, watch,
     appeal, feedback, private-by-default receipts.
  2. hmk_ machine key: full rights, billed to the key's herald — the
     API surface developers and the browser extension build on.
  3. Anonymous: L0/L1 only, no history, no watch, no appeal, harder
     rate limits. The funnel is first-class; the wall never moves.

Resolution order is BEARER-SNIFFED: ``hmk_`` prefix → machine key;
anything else → herald session attempt; failure of both → anonymous
(for public routes) or 401 (for passport routes). A malformed hmk_
key never silently degrades to anonymous — an invalid credential is
a 401, exactly the deps.py doctrine.

Error doctrine:
  every service exception carries ``.http_status`` and ``.to_dict()``;
  one decorator, ``@ask_route``, maps them onto HTTPException with the
  service's own payload — the frontend reads ``detail.error`` for the
  machine code and ``detail.message`` for the human line. The router
  transports errors; it never invents them.

Response doctrine:
  routes return service-shaped dicts directly — the Answer Card payload
  is assembled ONCE (``AskResult.to_dict``) and passes through untouched.

Seams (Key Day — no code changes, only env):
  Search provider: decided per call by ``build_search_provider()`` —
  Brave when SEARCH_API_KEY is set, dev echo otherwise; a dark seam in
  production yields honest UNKNOWN verdicts, never fabricated evidence.
  Answer legs: ANTHROPIC_API_KEY / OPENAI_API_KEY; with neither, the
  pipeline 502s honestly. Receipts seal regardless — an abstention is
  sealed with the same rigor as a green.

Endpoints:
  ── The card ─────────────────────────────────────────────────────────
  POST   /ask/query                    ask anything → Answer Card
  GET    /ask/query/{query_id}         re-open a past card
  ── Calibration intake ───────────────────────────────────────────────
  POST   /ask/query/{query_id}/feedback   thumbs / repair-accept
  POST   /ask/query/{query_id}/appeal     "I disagree" (passport)
  POST   /ask/query/{query_id}/watch      alert me if this changes
  ── Herald surfaces ──────────────────────────────────────────────────
  GET    /ask/history                  my past checks (passport)
  GET    /ask/watchlist                my watched checks (passport)
  ── Public proof ─────────────────────────────────────────────────────
  GET    /ask/verify/{receipt_id}      receipt re-verification (public)
  ── Meta ─────────────────────────────────────────────────────────────
  GET    /ask/meta/policy              live policy + registry contract
  GET    /ask/meta/health              plane health + seam modes
  GET    /ask/meta/verdict-legend      the strip's words, contract-served
  GET    /ask/meta/schema-report       this router's live route registry

One header of note: surfaces set ``X-Harmos-Channel`` (web / extension /
whatsapp / api / proxy) so the metrics stream can attribute cards to the
surface that served them; unknown channels fall back to ``web``, honestly
recorded. Responses carry ``X-Ask-Rate-Class`` so clients can render
honest quota hints without a second call.

USPTO Patent #63/915,788
"""
from __future__ import annotations

import functools
import json
import logging
import time
from typing import Any, Callable, Dict, Optional, Tuple

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from harmos.models.ask import (
    AskChannel, PrivacyMode, VerifyLevel, is_valid_level,
)
from harmos.models.bazar import BazarHeraldModel
from harmos.services.ask_evidence import (
    search_seam_mode, source_registry_report, wire_evidence_retriever,
)
from harmos.services.ask_pipeline import (
    AskAuthContext, check_soft_limit, create_watch, get_query_card,
    list_history, list_watches, open_appeal, pipeline, record_feedback,
    receipt_service,
)
from harmos.services.ask_repair import repair_engine_report
from harmos.services.ask_verdict import (
    AskAuthError, AskError, verdict_engine_report,
)
from harmos.services.bazar_auth import BazarAuthError, auth_service
from harmos.services.proxy_service import ProxyError, key_service

logger = logging.getLogger("harmos.api.ask")


# ==============================================================================
# RESPONSE HYGIENE — declared before the router so the router can wear it
# ==============================================================================

ASK_RESPONSE_HEADERS: Dict[str, str] = {
    # answers and verdicts are personal moments — never CDN-cached,
    # never framed by strangers. The verify page is the one public
    # surface and it carries the same no-store discipline: a receipt
    # check should always hit the chain, not a cache.
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
}


async def _apply_response_hygiene(response: Response) -> None:
    """Router-level dependency: every ask response carries the hygiene
    set. Honest edge: raised HTTPExceptions build their own response in
    FastAPI's handler, so error payloads (which carry no personal
    content) are not guaranteed the header — the answer paths are."""
    for key, value in ASK_RESPONSE_HEADERS.items():
        response.headers[key] = value


router = APIRouter(prefix="/ask", tags=["ask"],
                   dependencies=[Depends(_apply_response_hygiene)])


# ==============================================================================
# SECTION 1: ERROR TRANSPORT — the decorator, same doctrine as bazar_route
# ==============================================================================

def _http(exc: AskError) -> HTTPException:
    """Service error → HTTPException with the service's own payload."""
    return HTTPException(status_code=exc.http_status, detail=exc.to_dict())


def ask_route(fn: Callable) -> Callable:
    """Transport decorator: AskError family → mapped HTTPException;
    BazarAuthError / ProxyError from the borrowed auth planes → their
    own payloads; anything else → 500, logged, generic. The router
    transports errors; it does not invent them."""
    @functools.wraps(fn)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return await fn(*args, **kwargs)
        except HTTPException:
            raise
        except (AskError,) as exc:
            raise _http(exc) from exc
        except BazarAuthError as exc:
            raise HTTPException(status_code=exc.http_status,
                                detail=exc.to_dict()) from exc
        except ProxyError as exc:
            raise HTTPException(status_code=401,
                                detail=exc.to_dict()) from exc
        except Exception:
            logger.exception("ask route failed: %s", fn.__name__)
            raise HTTPException(status_code=500, detail={
                "ok": False, "error": "ask_internal_error",
                "message": "something failed inside the verification "
                           "engine — the failure is logged, not hidden",
                "context": {}})
    return wrapper


# ==============================================================================
# SECTION 2: AUTH — the three doors
# ==============================================================================

def _bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


def _client_ip(request: Request) -> str:
    """Behind cloudflared the real client is one header away."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


async def ask_auth(
    request: Request,
    authorization: Optional[str] = Header(None),
) -> AskAuthContext:
    """Resolve the caller to an AskAuthContext — herald, machine, or
    anonymous. Channel comes from the X-Harmos-Channel header the
    surfaces set (web / extension / whatsapp / api); unknown channels
    fall back to web, honestly recorded."""
    token = _bearer_token(authorization)
    channel = (request.headers.get("x-harmos-channel")
               or AskChannel.WEB).lower()
    if channel not in (AskChannel.WEB, AskChannel.EXTENSION,
                       AskChannel.WHATSAPP, AskChannel.API,
                       AskChannel.PROXY):
        channel = AskChannel.WEB
    ip = _client_ip(request)

    if token and token.startswith("hmk_"):
        key = await key_service.authenticate(token)
        return AskAuthContext(herald_id=key.herald_id, key_id=key.key_id,
                              channel=AskChannel.API, anonymous=False,
                              client_ip=ip)

    if token:
        try:
            herald, _session = await auth_service.authenticate(token)
            return AskAuthContext(herald_id=herald.herald_id,
                                  channel=channel, anonymous=False,
                                  client_ip=ip)
        except BazarAuthError:
            # a presented-but-dead token is a 401, not a silent
            # downgrade — the invalid-credential doctrine from deps.py
            raise HTTPException(status_code=401, detail={
                "ok": False, "error": "invalid_token",
                "message": "the session token is invalid or expired — "
                           "sign in again",
                "context": {}})

    return AskAuthContext(channel=channel, anonymous=True, client_ip=ip)


async def ask_auth_required(
    auth: AskAuthContext = Depends(ask_auth),
) -> AskAuthContext:
    """The passport wall for history / watch / appeal surfaces."""
    if auth.anonymous:
        raise HTTPException(status_code=401, detail={
            "ok": False, "error": "passport_required",
            "message": "this surface needs a passport or a machine key",
            "context": {}})
    return auth


# ==============================================================================
# SECTION 3: REQUEST BODIES — pydantic at the door, service shape inside
# ==============================================================================

class AskQueryIn(BaseModel):
    """The one-box ask. ``level`` requests the verification depth —
    L2/L3 accept the request and mark it queued honestly (the council
    wrap lands in Phase 27; the card says so). ``privacy_mode=zero``
    keeps only hashes."""
    question: str = Field(..., min_length=3, max_length=4000)
    level: str = Field(default=VerifyLevel.L1)
    privacy_mode: str = Field(default=PrivacyMode.RETAIN)
    lang: str = Field(default="en", max_length=8)


class FeedbackIn(BaseModel):
    kind: str = Field(..., max_length=20)
    note: str = Field(default="", max_length=500)


class BazarAppealIn(BaseModel):
    reason: str = Field(..., min_length=10, max_length=2000)


class WatchIn(BaseModel):
    notify_channel: str = Field(default=AskChannel.WEB, max_length=16)
    notify_target: str = Field(default="", max_length=120)


class ShareIn(BaseModel):
    """Optional share body. ``public`` — the link verifies AND the
    receipt is eligible for public surfaces. ``unlisted`` — the link
    verifies for whoever holds it, but the receipt touches no public
    surface, counter, or feed. Omitting the body shares public, exactly
    as the share card has always behaved."""
    visibility: str = Field(default="public", max_length=8)


class CheckAnswerIn(BaseModel):
    """The inline capture body — the extension or the proxy sends the
    question AND the answer the user's own model produced. The user
    never pastes; the surface captures. ``source_surface`` records where
    the capture happened (extension / proxy / whatsapp)."""
    question: str = Field(..., min_length=3, max_length=4000)
    answer: str = Field(..., min_length=10, max_length=12000)
    source_surface: str = Field(default=AskChannel.EXTENSION,
                                max_length=16)
    privacy_mode: str = Field(default=PrivacyMode.RETAIN)


# ==============================================================================
# SECTION 4: THE CARD — ask anything
# ==============================================================================

@router.post("/query", summary="Ask anything → Answer Card",
             response_description="The full card: answer, verdict, "
                                  "evidence, repair, receipt, cache.")
@ask_route
async def ask_query(
    body: AskQueryIn,
    auth: AskAuthContext = Depends(ask_auth),
) -> Dict[str, Any]:
    """The product. One call runs the whole pipeline: guardrail →
    classify → cache → generate → decompose → evidence → verdict →
    repair → seal. Anonymous callers get the same card with the funnel's
    limits; heralds and keys get the same card plus history/watch
    rights on it afterwards.

    Latency contract: L1 targets p50 < 2.5s with a warm cache and
    < 4s cold. The card's meta block carries the measured latency_ms so
    the frontend can show "verified in 2.1s" — a trust product that
    hides its own speed is asking for trust it has not earned.

    Cache contract: a cache HIT serves the sealed verdict with its age
    on its face ("verified 3 hours ago"); a MISS runs the full pipeline
    and stores only what policy allows. High-risk domains and personal-
    shape questions are never globally cached; zero-retention queries
    are never cached as text.

    Privacy contract: privacy_mode=zero wipes question and answer text
    before commit — the row keeps hashes, the verdict, and the receipt,
    and the card the caller gets back is the ONLY place the text
    exists. There is no admin backdoor into a zero-retention query;
    that is the point of the mode.
    """
    level = body.level if is_valid_level(body.level) else VerifyLevel.L1
    if level in (VerifyLevel.L2, VerifyLevel.L3):
        # L2/L3 wrap the existing Synod/Conclave in Phase 27. Until then
        # the request is honored at L1 and the card's meta says so —
        # a promised-deep check that silently ran shallow would be a
        # lie; an honest downgrade note is not.
        level = VerifyLevel.L1

    privacy = (body.privacy_mode if body.privacy_mode
               in (PrivacyMode.RETAIN, PrivacyMode.ZERO)
               else PrivacyMode.RETAIN)

    result = await pipeline.run_verification(
        question=body.question, auth=auth, level=level,
        privacy_mode=privacy, lang=body.lang)
    payload = result.to_dict()
    if body.level in (VerifyLevel.L2, VerifyLevel.L3):
        payload["meta"]["level_note"] = (
            "deeper council checks arrive in Phase 27 — this card was "
            "verified at L1 and says so")
        payload["meta"]["level_requested"] = body.level
    return payload


@router.get("/query/{query_id}", summary="Re-open a past card")
@ask_route
async def get_card(
    query_id: str,
    auth: AskAuthContext = Depends(ask_auth),
) -> Dict[str, Any]:
    """Re-open one verification. Owned cards open for their herald;
    anonymous cards open for whoever holds the unguessable query_id —
    the deal-link doctrine, one plane over."""
    return await get_query_card(query_id, auth)


# ==============================================================================
# SECTION 4b: INLINE CAPTURE — verdict on an answer that already exists
# ==============================================================================

@router.post("/check-answer", summary="Verify a captured answer (extension "
                                      "/ proxy inline path)",
             response_description="The same Answer Card, for an answer "
                                  "HARMOS did not write.")
@ask_route
async def check_answer(
    body: CheckAnswerIn,
    auth: AskAuthContext = Depends(ask_auth),
) -> Dict[str, Any]:
    """The "user never pastes" route. The browser extension captures the
    answer off the user's own AI page; the proxy plane captures answers
    flowing through it. Both land here. Generation is skipped — the
    answer under judgment is the one supplied — and every other stage
    runs unchanged, so an inline verdict carries the same seal as a
    native one. Captured answers are never cached (they belong to
    another model's session); the VERDICT structure may still serve
    from cache when the question itself was seen before."""
    surface = body.source_surface if body.source_surface in (
        AskChannel.EXTENSION, AskChannel.PROXY, AskChannel.WHATSAPP,
    ) else AskChannel.EXTENSION
    privacy = (body.privacy_mode if body.privacy_mode
               in (PrivacyMode.RETAIN, PrivacyMode.ZERO)
               else PrivacyMode.RETAIN)
    result = await pipeline.run_check_existing(
        question=body.question, answer=body.answer, auth=auth,
        source_surface=surface, privacy_mode=privacy)
    return result.to_dict()


# ==============================================================================
# SECTION 5: CALIBRATION INTAKE — feedback, appeal, watch
# ==============================================================================

@router.post("/query/{query_id}/feedback", summary="Thumbs / repair-accept")
@ask_route
async def post_feedback(
    query_id: str,
    body: FeedbackIn,
    auth: AskAuthContext = Depends(ask_auth),
) -> Dict[str, Any]:
    """One signal. Feedback feeds calibration; it never edits a sealed
    verdict. Anonymous feedback counts too — a stranger's thumb is data,
    just quieter data."""
    return await record_feedback(query_id, body.kind, body.note, auth)


@router.post("/query/{query_id}/appeal", summary="Challenge the verdict")
@ask_route
async def post_appeal(
    query_id: str,
    body: BazarAppealIn,
    auth: AskAuthContext = Depends(ask_auth_required),
) -> Dict[str, Any]:
    """"I disagree" — formalized. Appeals need a passport: accountable
    disagreement, not anonymous heckling. An overturned appeal joins the
    receipt's public verify payload — the record shows the whole story,
    including the part where HARMOS was wrong."""
    return await open_appeal(query_id, body.reason, auth)


@router.post("/query/{query_id}/watch", summary="Alert me if this changes")
@ask_route
async def post_watch(
    query_id: str,
    body: WatchIn,
    auth: AskAuthContext = Depends(ask_auth_required),
) -> Dict[str, Any]:
    """Watchtower subscription. The row is the contract; the evidence
    sweep (Phase 27) is the fulfilment. The watch reports ACTIVE
    honestly from the moment it exists."""
    return await create_watch(query_id, auth, body.notify_channel,
                              body.notify_target)


@router.post("/query/{query_id}/share", summary="Share the receipt (public or unlisted)")
@ask_route
async def share_receipt(
    query_id: str,
    body: Optional[ShareIn] = None,
    auth: AskAuthContext = Depends(ask_auth_required),
) -> Dict[str, Any]:
    """The share card's door. Owner-only. Default flips visibility to
    public; a body of {"visibility": "unlisted"} mints a link-only
    receipt that verifies for its holder but touches no public surface.
    The public payload carries hashes, verdict, and attestation — never
    the question text, unless the viewer also owns the card."""
    from harmos.services.ask_pipeline import set_receipt_visibility
    requested = (body.visibility if body else "public")
    return await set_receipt_visibility(query_id, True, auth,
                                        visibility=requested)


@router.delete("/query/{query_id}/share", summary="Unshare the receipt")
@ask_route
async def unshare_receipt(
    query_id: str,
    auth: AskAuthContext = Depends(ask_auth_required),
) -> Dict[str, Any]:
    """Take the receipt back to private. Holders of the id can still
    re-verify the math (a seal, once given, cannot be un-given); the
    receipt simply leaves every public surface."""
    from harmos.services.ask_pipeline import set_receipt_visibility
    return await set_receipt_visibility(query_id, False, auth)



# ==============================================================================
# SECTION 6: HERALD SURFACES — history + watchlist
# ==============================================================================

@router.get("/history", summary="My past checks")
@ask_route
async def get_history(
    limit: int = 25,
    auth: AskAuthContext = Depends(ask_auth_required),
) -> Dict[str, Any]:
    """The sealed memory list — newest first, capped at 100."""
    items = await list_history(auth, limit=limit)
    return {"ok": True, "rows": items, "total": len(items),
            "has_more": len(items) >= limit}


@router.get("/watchlist", summary="My watched checks")
@ask_route
async def get_watchlist(
    auth: AskAuthContext = Depends(ask_auth_required),
) -> Dict[str, Any]:
    items = await list_watches(auth)
    return {"ok": True, "rows": items, "total": len(items),
            "has_more": False}


@router.delete("/watch/{watch_id}", summary="Stop watching")
@ask_route
async def delete_watch(
    watch_id: str,
    auth: AskAuthContext = Depends(ask_auth_required),
) -> Dict[str, Any]:
    """Unwatch — a status flip, never a delete. The row stays in the
    herald's audit trail."""
    from harmos.services.ask_pipeline import close_watch
    return await close_watch(watch_id, auth)


@router.get("/appeals", summary="My appeal ledger")
@ask_route
async def get_appeals(
    auth: AskAuthContext = Depends(ask_auth_required),
) -> Dict[str, Any]:
    """Every challenge the herald has filed, with outcomes. The
    correction record belongs to the user too."""
    from harmos.services.ask_pipeline import list_appeals
    items = await list_appeals(auth)
    return {"ok": True, "rows": items, "total": len(items),
            "has_more": False}


@router.get("/stats/public", summary="Public trust counters")
@ask_route
async def get_public_stats() -> Dict[str, Any]:
    """Aggregate-only: volume, verdict distribution, abstention rate,
    cache share, overturned appeals. The Model Reliability Index grows
    from this table later — aggregate and anonymized from day one."""
    from harmos.services.ask_pipeline import public_trust_stats
    return await public_trust_stats()


# ==============================================================================
# SECTION 7: PUBLIC PROOF — the verify page's data
# ==============================================================================

@router.get("/verify/{receipt_id}", summary="Public receipt verification")
@ask_route
async def verify_receipt(receipt_id: str, request: Request) -> Dict[str, Any]:
    """No token, no herald. Whoever holds the receipt id may check the
    math — that is the point of a receipt. A per-IP soft wall keeps the
    door from being hammered; each check is reported separately; an
    overturned appeal shows on the receipt's face."""
    await check_soft_limit("verify", f"ip:{_client_ip(request)}")
    return await receipt_service.verify(receipt_id)


@router.get("/query/{query_id}/evidence", summary="The evidence drawer")
@ask_route
async def get_evidence(
    query_id: str,
    auth: AskAuthContext = Depends(ask_auth),
) -> Dict[str, Any]:
    """The drawer's lazy fetch — the card paints with counts, the drawer
    pulls items on open. Same ownership rule as the card itself."""
    card = await get_query_card(query_id, auth)
    items = card.get("evidence", [])
    return {
        "ok": True,
        "query_id": query_id,
        "items": items,
        "count": len(items),
    }


class TelemetryIn(BaseModel):
    """Funnel events from the surfaces — card viewed, drawer opened,
    receipt shared, watch tapped. Anonymous by design; the funnel's
    shape matters more than any one user."""
    event: str = Field(..., max_length=40)
    query_id: str = Field(default="", max_length=40)
    extra: Dict[str, Any] = Field(default_factory=dict)


# The funnel vocabulary. Events outside this list are dropped — an open
# event name field is an invitation to garbage metrics and, worse, a
# covert channel (event names as smuggled strings). The funnel measures
# the product, not the caller's imagination.
TELEMETRY_EVENTS = frozenset({
    "ask_view",                 # the ask screen painted
    "query_submitted",          # the user hit ask
    "card_viewed",              # a verdict card painted
    "verdict_legend_opened",    # the user asked what the colors mean
    "evidence_opened",          # the drawer was pulled
    "evidence_source_clicked",  # a source link was followed
    "repair_viewed",            # the repair block painted
    "repair_accepted",          # the user took the corrected answer
    "receipt_shared",           # share sheet opened / link copied
    "watch_tapped",             # the watch button was pressed
    "deeper_check_tapped",      # L2 request intent (Phase 27 demand signal)
    "appeal_started",           # the challenge form opened
    "history_opened",           # the sealed memory list painted
    "onboarding_completed",     # the first-run tour finished
    "simple_mode_toggled",      # plain-language mode flipped
    "offline_chip_seen",        # the gateway-offline honest state showed
    # ── the screens' completion events (phase 24 audit union — the
    # whitelist and the client vocabulary drifted apart; both halves
    # are the funnel, so both halves are whitelisted) ────────────────
    "feedback_given",           # a thumb or repair verdict was sent
    "watch_created",            # the watch subscription completed
    "appeal_opened",            # the appeal was filed
    "receipt_verify_viewed",    # a public receipt page painted
    "check_answer_used",        # the inline capture path ran
    "copy_answer",              # the answer text was copied
})


@router.post("/telemetry", summary="Funnel events (public)")
@ask_route
async def post_telemetry(
    body: TelemetryIn,
    auth: AskAuthContext = Depends(ask_auth),
) -> Dict[str, Any]:
    """The bazar plane's telemetry doctrine, one plane over: events are
    counted, never judged. The metrics stream absorbs them beside the
    pipeline's own events so the calibration dashboard sees product and
    trust in one place. Events outside the whitelist return ok=false —
    silently dropping them would hide client bugs."""
    if body.event not in TELEMETRY_EVENTS:
        return {"ok": False, "error": "unknown_event",
                "known": sorted(TELEMETRY_EVENTS)}
    # the extra bag is caller-controlled JSON — cap it before it becomes
    # a storage vector; oversized bags are refused honestly, not trimmed
    if len(json.dumps(body.extra)) > 2000:
        return {"ok": False, "error": "extra_too_large",
                "message": "the extra bag must serialize under 2000 "
                           "bytes"}
    await check_soft_limit("telemetry", auth.principal)
    from harmos.services.ask_pipeline import write_metric
    await write_metric(
        f"ui_{body.event[:32]}", query_id=body.query_id or None,
        extra={"surface": auth.channel, **body.extra})
    return {"ok": True}



# ==============================================================================
# SECTION 8: META — the deployed contract, served live
# ==============================================================================

@router.get("/meta/policy", summary="Live policy + source registry contract")
@ask_route
async def meta_policy() -> Dict[str, Any]:
    """The policy engine + source registry + repair doctrine, served
    from the running code. Auditors diff THIS against the reviewed
    values; drift between code and contract is visible, not rumored."""
    return {
        "ok": True,
        "verdict_engine": verdict_engine_report(),
        "source_registry": source_registry_report(),
        "repair_engine": repair_engine_report(),
    }


@router.get("/meta/health", summary="Ask plane health + seam modes")
@ask_route
async def meta_health() -> Dict[str, Any]:
    """What Key Day needs: which seams are live, which are dark, and
    what the plane will honestly do about each."""
    from harmos.config import settings
    return {
        "ok": True,
        "plane": "ask",
        "phase": 24,
        "seams": {
            "search": search_seam_mode(),
            "answer_anthropic": bool(settings.ANTHROPIC_API_KEY),
            "answer_openai": bool(settings.OPENAI_API_KEY),
        },
        "honest_behavior": {
            "no_search_key": "verdicts degrade to UNKNOWN with the "
                             "reason on the card — never fabricated "
                             "evidence",
            "no_answer_key": "the pipeline 502s honestly — never a "
                             "fabricated answer",
            "receipts": "seal on every served path including "
                        "abstentions",
        },
    }


# ==============================================================================
# SECTION 9: THE WIRE — seam settled at import, like the bazar plane
# ==============================================================================

_SEARCH_SEAM_MODE = wire_evidence_retriever()
logger.info("ask plane wired: search seam=%s", _SEARCH_SEAM_MODE)


# ==============================================================================
# SECTION 10: SCHEMA REGISTRY — the route contract of record
# ==============================================================================
#
# Same doctrine as the bazar plane's SCHEMA_REGISTRY: the contract is
# code, served live, diffable by auditors and the deck without opening
# the source. Each entry names the route's auth door, its input body,
# the payload's top-level keys, and the machine errors a caller may
# meet. If the code and this table ever disagree, the table is stale —
# fix the table, never the other way around.

SCHEMA_REGISTRY: Dict[str, Dict[str, Any]] = {
    "POST /ask/query": {
        "auth": "optional — herald bearer, hmk_ key, or anonymous",
        "body": {"question": "str 3..4000", "level": "l0|l1|l2|l3",
                 "privacy_mode": "retain|zero", "lang": "str ≤8"},
        "returns": ["query_id", "question", "answer", "verdict",
                    "evidence", "repair", "receipt", "cache", "meta"],
        "errors": ["ask_policy_refused", "ask_rate_limited",
                   "ask_upstream_failed", "invalid_token"],
        "notes": ("L2/L3 requests are honored at L1 with an honest "
                  "level_note until the council wrap lands in Phase 27."),
    },
    "POST /ask/check-answer": {
        "auth": "optional — same three doors",
        "body": {"question": "str 3..4000", "answer": "str 10..12000",
                 "source_surface": "extension|proxy|whatsapp",
                 "privacy_mode": "retain|zero"},
        "returns": "same card shape as POST /ask/query",
        "errors": ["ask_policy_refused", "ask_rate_limited"],
        "notes": ("the 'user never pastes' route — extension/proxy "
                  "capture path; captured answers are never cached."),
    },
    "GET /ask/query/{query_id}": {
        "auth": "ownership — herald owner, or holder of the unguessable id",
        "returns": ["query", "verdict", "evidence", "receipt"],
        "errors": ["ask_not_found", "ask_auth_required"],
        "notes": "zero-retention cards return hashes, never text.",
    },
    "GET /ask/query/{query_id}/evidence": {
        "auth": "same ownership rule as the card",
        "returns": ["items", "count"],
        "errors": ["ask_not_found", "ask_auth_required"],
        "notes": "the EvidenceDrawer's lazy fetch.",
    },
    "POST /ask/query/{query_id}/feedback": {
        "auth": "optional — anonymous thumbs count, quieter",
        "body": {"kind": "thumb_up|thumb_down|repair_accepted|"
                         "repair_rejected|override", "note": "str ≤500"},
        "returns": ["recorded"],
        "errors": ["ask_not_found", "ask_policy_refused"],
        "notes": "feeds calibration; never edits a sealed verdict.",
    },
    "POST /ask/query/{query_id}/appeal": {
        "auth": "required — accountable disagreement, no anonymous "
                "heckling",
        "body": {"reason": "str 10..2000"},
        "returns": ["appeal_id", "status", "joined"],
        "errors": ["passport_required", "ask_not_found",
                   "ask_policy_refused"],
        "notes": ("one open appeal per verdict per herald; repeats join "
                  "the open one. Overturned appeals surface on the "
                  "receipt's public verify payload."),
    },
    "POST /ask/query/{query_id}/watch": {
        "auth": "required",
        "body": {"notify_channel": "web|whatsapp", "notify_target": "str"},
        "returns": ["watch_id", "status", "already_active"],
        "errors": ["passport_required", "ask_not_found"],
        "notes": ("the row is the contract; the Phase 27 sweep is the "
                  "fulfilment. ACTIVE is honest from creation."),
    },
    "DELETE /ask/watch/{watch_id}": {
        "auth": "required — owner only",
        "returns": ["watch_id", "status"],
        "errors": ["passport_required", "ask_not_found"],
        "notes": "status flip, never a delete — audit trail preserved.",
    },
    "GET /ask/history": {
        "auth": "required",
        "params": {"limit": "int ≤100, default 25"},
        "returns": ["items", "count"],
        "errors": ["passport_required"],
        "notes": "newest first; the sealed memory list.",
    },
    "GET /ask/watchlist": {
        "auth": "required",
        "returns": ["items", "count"],
        "errors": ["passport_required"],
        "notes": "active + triggered watches with question context.",
    },
    "GET /ask/appeals": {
        "auth": "required",
        "returns": ["items", "count"],
        "errors": ["passport_required"],
        "notes": "the herald's own correction ledger.",
    },
    "GET /ask/verify/{receipt_id}": {
        "auth": "none — public by design",
        "returns": ["checks", "all_checks_pass", "verdict_state",
                    "attestation", "appeal_note"],
        "errors": ["ask_not_found"],
        "notes": ("whoever holds the id may check the math; each check "
                  "reported separately; overturned appeals show on the "
                  "receipt's face."),
    },
    "GET /ask/stats/public": {
        "auth": "none",
        "returns": ["verifications_sealed", "verdict_distribution",
                    "abstention_rate", "cache_hit_share",
                    "appeals_overturned"],
        "errors": [],
        "notes": ("aggregate-only — no questions, no heralds, no model "
                  "names. The Model Reliability Index grows from this."),
    },
    "POST /ask/telemetry": {
        "auth": "none — funnel events, anonymous by design",
        "body": {"event": "str ≤40", "query_id": "str ≤40",
                 "extra": "dict"},
        "returns": ["ok"],
        "errors": [],
        "notes": "counted, never judged.",
    },
    "GET /ask/meta/policy": {
        "auth": "none",
        "returns": ["verdict_engine", "source_registry",
                    "repair_engine"],
        "errors": [],
        "notes": "the deployed contract, served from running code.",
    },
    "GET /ask/meta/health": {
        "auth": "none",
        "returns": ["seams", "honest_behavior"],
        "errors": [],
        "notes": "Key Day's ask-plane checklist.",
    },
    "POST /ask/query/{query_id}/share": {
        "auth": "required — owner only",
        "returns": ["receipt_id", "visibility", "share_url"],
        "errors": ["passport_required", "ask_not_found",
                   "ask_auth_required"],
        "notes": ("public sharing is an explicit act; the public payload "
                  "carries hashes + verdict + attestation, never query "
                  "text."),
    },
    "DELETE /ask/query/{query_id}/share": {
        "auth": "required — owner only",
        "returns": ["receipt_id", "visibility"],
        "errors": ["passport_required", "ask_not_found",
                   "ask_auth_required"],
        "notes": "unshare — the verify page keeps working for holders of "
                 "the id, but the receipt leaves every public listing.",
    },
}


@router.get("/meta/schema-report", summary="Live route contract report",
            include_in_schema=False)
@ask_route
async def meta_schema_report() -> Dict[str, Any]:
    """The registry, served. Every route claims live here; the deck's
    own diagnostics diff served vs. expected. Drift is visible, not
    rumored — same doctrine as /v1/bazar/meta/schema-report."""
    return {
        "ok": True,
        "plane": "ask",
        "phase": 24,
        "routes": [
            {"route": route, **spec}
            for route, spec in SCHEMA_REGISTRY.items()
        ],
        "auth_doctrine": ("bearer-sniffed: hmk_ prefix → machine key; "
                          "else herald session; failure → anonymous on "
                          "public routes, 401 on passport routes; a "
                          "malformed credential never silently degrades"),
        "error_doctrine": ("service errors carry .http_status + "
                           ".to_dict(); the router transports, never "
                           "re-words"),
    }


# ==============================================================================
# SECTION 11: VERDICT LEGEND — the UI's words, contract-served
# ==============================================================================
#
# The verdict strip's labels, colors-as-roles, and one-line explanations
# are PRODUCT COPY, and copy that explains a trust system is part of the
# trust system. Serving it from the backend means the app, the
# extension, WhatsApp, and the verify page can never drift into four
# dialects of what CHECK means. Frontends may restyle; they may not
# re-word.

VERDICT_LEGEND: Dict[str, Dict[str, Any]] = {
    "use": {
        "label": "USE",
        "role": "safe",
        "headline": "This answer looks reliable for ordinary use.",
        "detail": ("The checkable claims are supported by reliable "
                   "sources. Ordinary care still applies — a green "
                   "verdict is confidence, not a guarantee."),
        "simple": "Looks good. You can use this.",
    },
    "check": {
        "label": "CHECK",
        "role": "caution",
        "headline": "Check this before acting on it.",
        "detail": ("Parts of this answer are unverified, disputed, "
                   "possibly outdated, or high-stakes. Read the reasons, "
                   "open the evidence, or run a deeper check."),
        "simple": "Be careful. Check this first.",
    },
    "do_not_use": {
        "label": "DO NOT USE",
        "role": "danger",
        "headline": "Do not rely on this answer.",
        "detail": ("Key claims failed verification or the answer is "
                   "unsafe as given. The repair block shows the safer "
                   "version when one exists."),
        "simple": "Do not use this. See the safer answer below.",
    },
    "unknown": {
        "label": "UNKNOWN",
        "role": "neutral",
        "headline": "Not enough evidence to judge this either way.",
        "detail": ("HARMOS refuses to guess. The question may be too "
                   "new, too contested, or sources may be unreachable "
                   "right now. The guidance block shows the next move."),
        "simple": "We could not check this. See what to do next.",
    },
}

GRADE_LEGEND: Dict[str, str] = {
    "high": "Strong — multiple reliable, current sources agree.",
    "medium": "Moderate — some reliable support, with gaps.",
    "low": "Thin — little reliable support found.",
    "unknown": "No reliable signal — nothing to grade.",
}


@router.get("/meta/verdict-legend", summary="The verdict strip's words")
@ask_route
async def meta_verdict_legend() -> Dict[str, Any]:
    """Every surface's verdict language, served once. The app's strip,
    the extension's badge, the WhatsApp card, and the public verify page
    all render THESE strings — four surfaces, one dialect."""
    return {
        "ok": True,
        "verdicts": VERDICT_LEGEND,
        "grades": GRADE_LEGEND,
        "doctrine": ("frontends may restyle; they may not re-word — "
                     "trust copy is part of the trust system"),
    }


# ==============================================================================
# SECTION 12: RESPONSE HYGIENE — the accessor (the constant itself lives
# above the router, which wears it as a dependency on every route)
# ==============================================================================


def ask_response_headers() -> Dict[str, str]:
    """The router's header set, as a function so main.py (or a future
    middleware) can apply it without importing a mutable dict."""
    return dict(ASK_RESPONSE_HEADERS)


__all__ = [
    "router", "ask_route", "ask_auth", "ask_auth_required",
    "SCHEMA_REGISTRY", "VERDICT_LEGEND", "GRADE_LEGEND",
    "TELEMETRY_EVENTS", "ask_response_headers", "format_whatsapp_reply",
]


# ==============================================================================
# SECTION 13: RATE-CLASS HEADER — the caller always knows its door
# ==============================================================================

async def attach_rate_class(
    request: Request,
    auth: AskAuthContext = Depends(ask_auth),
) -> AskAuthContext:
    """Dependency variant that stamps the caller's rate class onto the
    response headers (X-Ask-Rate-Class: herald|key|anon). Clients use it
    to render honest quota hints; the class name leaks nothing an
    attacker could not infer from their own key shape."""
    request.state.ask_rate_class = (
        "herald" if auth.herald_id else "key" if auth.key_id else "anon")
    return auth


# ==============================================================================
# SECTION 14: WHATSAPP FORMATTER — the chat surface's card shape
# ==============================================================================
#
# WhatsApp is the low-friction trust SMS layer: one question in, one
# short verdict card out, links for depth. The chat reply is formatted
# HERE — at the router, from the same card payload — so the WhatsApp
# webhook (Phase 26) is transport-only and the wording stays in one
# dialect with every other surface. Replies stay under ~700 chars: chat
# is not the drawer.

_WA_STATE_GLYPH = {
    "use": "🟢 USE",
    "check": "🟡 CHECK",
    "do_not_use": "🔴 DO NOT USE",
    "unknown": "⚪ UNKNOWN",
}

_WA_MAX_BODY = 280


def format_whatsapp_reply(card: Dict[str, Any],
                          base_url: str = "https://harmos.ai"
                          ) -> str:
    """Card payload → one WhatsApp message. The shape:

        HARMOS verdict: 🟡 CHECK
        <one-line reason>
        <best answer / repair summary, trimmed>
        Evidence: <verify link>
        Reply WATCH = alert me · DEEP = second opinion · HELP = simpler

    Wording law: the legend's labels are the only verdict words allowed;
    the reason line is the verdict's own first reason; no internal names
    (Conclave, Synod) ever cross into chat."""
    verdict = card.get("verdict", {}) or {}
    state = verdict.get("state", "unknown")
    glyph = _WA_STATE_GLYPH.get(state, _WA_STATE_GLYPH["unknown"])
    reasons = verdict.get("reasons") or []
    reason_line = reasons[0] if reasons else ""

    repair = card.get("repair", {}) or {}
    if repair.get("offered") and repair.get("corrected_answer"):
        body_src = repair["corrected_answer"]
    else:
        body_src = card.get("answer", "") or ""
    body = body_src.strip().replace("\n", " ")
    if len(body) > _WA_MAX_BODY:
        body = body[:_WA_MAX_BODY].rsplit(" ", 1)[0].rstrip() + "…"

    receipt = card.get("receipt", {}) or {}
    receipt_id = receipt.get("receipt_id", "")
    verify_link = (f"{base_url}/#/verify/{receipt_id}"
                   if receipt_id else "")

    lines = [f"HARMOS verdict: {glyph}"]
    if reason_line:
        lines.append(reason_line.rstrip(".") + ".")
    if body:
        lines.append("")
        lines.append(body)
    if verify_link:
        lines.append("")
        lines.append(f"Proof: {verify_link}")
    lines.append("")
    lines.append("Reply WATCH = alert me if this changes · "
                 "HELP = explain simpler")
    return "\n".join(lines)

# ==============================================================================
# End of api/v1/ask.py — the router transports; services decide; the
# registry remembers. USPTO Patent #63/915,788 · HARMOS Ask · Phase 24
# ==============================================================================


