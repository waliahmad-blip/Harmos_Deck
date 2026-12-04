# -*- coding: utf-8 -*-
"""Harmos API v1 — BAZAR Router (Market Square Plane)
USPTO Patent #63/915,788

Drop 3 — the whole Bazar surface, bound. Forty-eight registry routes
(SCHEMA_REGISTRY in schemas/bazar.py is the contract) plus the seams the
pilot needs around them: dev upload byte routes, integration status, and
the engine health read.

Architecture in one breath:
  the Facebook group is the market square; HARMOS is the notary. Money
  moves bank-to-bank, wallet-to-wallet, hand-to-hand — HARMOS never
  touches it, never holds it, never refunds it. What HARMOS seals is the
  PROOF: every deal event a hash-chained leaf, every Verdict recomputed
  from those chains, every dispute ruled by the three-tier automated
  court. This router is how the frontend talks to that notary.

Auth doctrine:
  Bazar has its own auth plane, deliberately separate from the tenant
  plane the other twenty-one routers use. OTP over WhatsApp → passport
  → 30-day bearer session. Protected routes take
  ``Authorization: Bearer <token>`` and resolve it through
  ``auth_service.authenticate`` — the exact dependency Drop 2 designed
  for Drop 3. Public routes are the funnel: deal-link preview, listing
  browse and cards, realm pages, badge payloads, telemetry, and the
  schema report. Everything else requires a passport.

Error doctrine:
  every service exception carries ``.http_status`` and ``.to_dict()``.
  One decorator, ``@bazar_route``, maps them onto HTTPException with the
  service's own payload — the frontend reads ``detail.error`` for the
  machine code and ``detail.message`` for the human line. Nothing is
  re-worded here; the router transports errors, it does not invent them.

Response doctrine:
  routes return the service-shaped dicts directly (no response_model
  filter) so sealed extras — dev_code in development, is_new_human on
  login, tier1 on dispute open — reach the frontend intact. The registry
  remains the contract of record; ``GET /v1/bazar/meta/schema-report``
  serves it live.

Seams (Key Day — no code changes, only env):
  OTP sender   : wired at import by ``wire_otp_sender()`` — auto mode
                 picks WhatsApp when WHATSAPP_TOKEN + WHATSAPP_PHONE_ID
                 are set, dev echo otherwise.
  Upload signer: decided per call by ``build_upload_signer()`` — R2
                 presigned PUTs when the five R2_* vars are set, dev
                 in-memory byte store otherwise.

Endpoints (48 registry + 4 seam/meta):
  ── Auth ─────────────────────────────────────────────────────────────
  POST   /bazar/auth/otp                       request a WhatsApp code
  POST   /bazar/auth/otp/verify                verify → passport + session
  ── Herald ───────────────────────────────────────────────────────────
  GET    /bazar/herald/me                      own passport + quotas
  PUT    /bazar/herald/profile                 cosmetic profile edits
  GET    /bazar/heralds/{herald_id}            public passport
  POST   /bazar/heralds/{herald_id}/vouch      stake reputation on them
  ── Listings ─────────────────────────────────────────────────────────
  GET    /bazar/listings                       search the square (public)
  POST   /bazar/listings                       post + publish a listing
  POST   /bazar/listings/polish                AI draft from pasted text
  GET    /bazar/listings/{listing_id}          listing card (public)
  PATCH  /bazar/listings/{listing_id}          edit (re-seals manifest)
  ── Uploads ──────────────────────────────────────────────────────────
  POST   /bazar/uploads/sign                   presign a photo/proof PUT
  PUT    /bazar/uploads/dev/{key}              dev seam: store bytes
  GET    /bazar/uploads/dev/{key}              dev seam: serve bytes
  ── Deals ────────────────────────────────────────────────────────────
  GET    /bazar/d/{deal_id}/preview            invite card (public)
  POST   /bazar/deals                          open a deal room
  GET    /bazar/deals                          my inbox — buying + selling
  GET    /bazar/deals/{deal_id}                the deal room projection
  POST   /bazar/deals/{deal_id}/terms          negotiate (re-seals)
  POST   /bazar/deals/{deal_id}/agree          seller agrees → AGREED
  POST   /bazar/deals/{deal_id}/proof          seal payment proof
  POST   /bazar/deals/{deal_id}/shipment       add tracking
  POST   /bazar/deals/{deal_id}/deliver-digital  seal a digital delivery
  POST   /bazar/deals/{deal_id}/confirm        buyer confirms receipt
  POST   /bazar/deals/{deal_id}/cancel         cancel (moves nobody)
  POST   /bazar/deals/{deal_id}/messages       sealed room message
  GET    /bazar/deals/{deal_id}/verify-chain   recompute + compare
  GET    /bazar/deals/{deal_id}/evidence       export the sealed pack
  POST   /bazar/deals/{deal_id}/dispute        open a dispute
  ── Disputes ─────────────────────────────────────────────────────────
  GET    /bazar/disputes/{dispute_id}          dispute room
  POST   /bazar/disputes/{dispute_id}/appeal   appeal the last ruling
  ── Realms ───────────────────────────────────────────────────────────
  GET    /bazar/realms/{slug}                  public realm page
  POST   /bazar/realms                         found a realm
  PATCH  /bazar/realms/{slug}/rules            rule engine config
  PATCH  /bazar/realms/{slug}/branding         name/tagline/accent/banner
  POST   /bazar/realms/{slug}/fees/arm         the sealed 30-day covenant
  GET    /bazar/realms/{slug}/dashboard        owner console dashboard
  GET    /bazar/realms/{slug}/members          roster (owner/mod)
  POST   /bazar/realms/{slug}/members/{herald_id}/action  suspend/etc.
  GET    /bazar/realms/{slug}/disputes         dispute monitor
  POST   /bazar/realms/{slug}/widgets          mint an embed badge
  ── Widgets ──────────────────────────────────────────────────────────
  GET    /bazar/w/{embed_key}                  public badge payload
  ── Settings ─────────────────────────────────────────────────────────
  PUT    /bazar/settings/notifications         notification preferences
  GET    /bazar/notifications                   my signal log (the outbox, sealed)
  ── Telemetry ────────────────────────────────────────────────────────
  POST   /bazar/telemetry                      funnel events (public)
  ── Sentinel ─────────────────────────────────────────────────────────
  GET    /bazar/sentinel/realms                all realms, health-flagged
  GET    /bazar/sentinel/treasury              treasury projection
  GET    /bazar/sentinel/wards                 ward layer health
  GET    /bazar/sentinel/flags                 the console's file cabinet
  GET    /bazar/sentinel/flags/{flag_id}       one flag, full detail
  POST   /bazar/sentinel/moderation/{flag_id}/action  the one hammer
  ── Meta ─────────────────────────────────────────────────────────────
  GET    /bazar/meta/schema-report             live route contract report
  GET    /bazar/meta/engine                    bazar engine health
  ── Square stats (Phase 21) ────────────────────────────────────────────
  GET    /bazar/stats/public                   public floor counters
                                               (the deck tape's feed)
"""
from __future__ import annotations

import functools
import logging
from typing import Any, Callable, Dict, Final, Optional, Tuple

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import Response

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.deps import get_db
from harmos.lib.bazar_event_seal import delegation_bundle_entry
from harmos.lib.rate_window import STORE as _rate_store
from harmos.models.bazar import (
    BazarHeraldModel, BazarSessionModel, BazarSignerModel, utc_now)
from harmos.schemas.bazar import (
    SCHEMA_REGISTRY,
    BazarAppealIn,
    BrandingUpdateIn,
    DealMessageIn,
    DealOpenIn,
    DealTermsIn,
    DigitalDeliveryIn,
    DisputeOpenIn,
    FeeFlipIn,
    FunnelEventIn,
    HeraldProfileIn,
    ListingCreateIn,
    ListingUpdateIn,
    MemberModerateIn,
    ModerationActionIn,
    NotificationPrefsIn,
    OtpRequestIn,
    OtpVerifyIn,
    PaymentProofIn,
    PolishListingIn,
    RealmCreateIn,
    RealmRulesIn,
    ShipmentIn,
    UploadUrlIn,
    VouchIn,
    WidgetCreateIn,
)
from harmos.services.bazar_auth import (
    BazarAuthError,
    auth_service,
    herald_service,
)
from harmos.services.bazar_court import BazarCourtError, court_service
from harmos.services.bazar_deals import (
    BazarDealError,
    deal_service,
    listing_service,
)
from harmos.services.bazar_engine import bazar_engine
from harmos.services.bazar_flags import BazarFlagError, flag_service
from harmos.services.bazar_integrations import (
    IntegrationConfigError,
    PolishError,
    build_upload_signer,
    dev_upload_store,
    integration_status,
    polish_listing_draft,
    wire_otp_sender,
)
from harmos.services.bazar_realm import (
    BazarRealmError,
    dashboard_service,
    link_preview_service,
    prefs_service,
    realm_service,
    sentinel_service,
    telemetry_service,
)
# Drop 6: importing bazar_notify self-registers the dispatcher onto the
# deal chain's listener bus (register() runs at import). No import, no
# notifications — the wiring IS the import.
from harmos.services import bazar_notify as _bazar_notify  # noqa: F401
from harmos.services.bazar_notify import dispatcher as notify_dispatcher
from harmos.services.bazar_reputation import (
    BazarReputationError,
    leaderboard_service,
    moderation_service,
    roster_service,
    stats_service,
    vouch_service,
    widget_service,
)
# Phase 22 — the trust vocabulary: the self-view carries the same trust
# block the public surfaces show about you.
from harmos.services.bazar_trust import herald_trust

logger = logging.getLogger("harmos.api.bazar")

router = APIRouter(prefix="/bazar", tags=["Bazar"])

GENESIS_REALM_ID = "rlm_bazar_genesis"


# ==============================================================================
# SECTION 0: THE OTP SEAM — wired once, at import, from env
# ==============================================================================
#
# Before Key Day this is the dev echo sender (codes surface in the OTP
# response as dev_code, only when ENV=development). On Key Day the four
# WHATSAPP_* variables land in the gateway env, the process restarts, and
# this one line is the entire code delta between pilot and live delivery.

_OTP_MODE = wire_otp_sender()
logger.info("bazar router loaded — OTP seam mode: %s", _OTP_MODE)


# ==============================================================================
# SECTION 1: ERROR TRANSPORT — service exceptions become HTTP answers
# ==============================================================================

_SERVICE_ERRORS = (
    BazarAuthError,
    BazarDealError,
    BazarCourtError,
    BazarReputationError,
    BazarRealmError,
    BazarFlagError,
    IntegrationConfigError,
    PolishError,
)


def _http(exc: Exception) -> HTTPException:
    """Transport a service exception onto the wire unchanged.

    Status comes from the exception's own ``http_status`` (503 when the
    integration seam is the one complaining); the detail payload is the
    exception's own ``to_dict()`` — machine code, human message, context.
    """
    status_code = int(getattr(exc, "http_status", 503))
    if hasattr(exc, "to_dict"):
        detail = exc.to_dict()  # type: ignore[union-attr]
    else:
        detail = {"ok": False, "error": "integration_not_configured",
                  "message": str(exc)}
    return HTTPException(status_code=status_code, detail=detail)


def bazar_route(fn: Callable) -> Callable:
    """Decorator: every route body runs inside the error transporter.

    HTTPException passes through untouched (routes raise it themselves for
    auth failures); the six service error families map through ``_http``;
    anything else is a bug and re-raises so the logs keep it honest.
    """

    @functools.wraps(fn)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return await fn(*args, **kwargs)
        except HTTPException:
            raise
        except _SERVICE_ERRORS as exc:
            raise _http(exc) from exc

    return wrapper


# ==============================================================================
# SECTION 2: AUTH DEPENDENCIES — bearer → passport
# ==============================================================================

def _bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


async def require_herald(
    authorization: Optional[str] = Header(None),
) -> Tuple[BazarHeraldModel, BazarSessionModel]:
    """The gate. Resolves a bearer token to (herald, session) — the exact
    pair every deal/court/reputation service expects. No token or a dead
    one is a 401 with the auth plane's own error payload."""
    token = _bearer_token(authorization)
    if token is None:
        raise HTTPException(status_code=401, detail={
            "ok": False, "error": "missing_token",
            "message": "this route needs a passport — "
                       "Authorization: Bearer <token>",
            "context": {}})
    try:
        return await auth_service.authenticate(token)
    except BazarAuthError as exc:
        raise _http(exc) from exc


async def maybe_herald(
    authorization: Optional[str] = Header(None),
) -> Optional[BazarHeraldModel]:
    """Optional auth for the funnel surfaces (telemetry today). A bad or
    absent token means anonymous, never an error — a stranger pasting a
    deal link is the top of the funnel, not a 401."""
    token = _bearer_token(authorization)
    if token is None:
        return None
    try:
        herald, _session = await auth_service.authenticate(token)
        return herald
    except BazarAuthError:
        return None


def _client_ip(request: Request) -> Optional[str]:
    """Behind cloudflared the real client is one header away."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip() or None
    return request.client.host if request.client else None


# ==============================================================================
# SECTION 3: RESPONSE BUILDERS — service shapes → registry shapes
# ==============================================================================

async def _deal_out(deal_id: str,
                    viewer: BazarHeraldModel) -> Dict[str, Any]:
    """DealOut: the flat deal row plus everything the room renders —
    parties (masked), listing, latest proof/shipment/delivery, and the
    sealed timeline. One shape for every deal-mutating route so the
    frontend always re-renders from the same projection."""
    room = await deal_service.get_deal_room(deal_id, viewer)
    deal = dict(room["deal"])
    deal.update({
        "inspection_remaining_s": room["inspection_remaining_s"],
        "listing": room["listing"],
        "seller": room["seller"],
        "buyer": room["buyer"],
        "events": room["timeline"],
        "proof": room["proof"],
        "shipment": room["shipment"],
        "digital_delivery": room["digital_delivery"],
        "you_are": room["you_are"],
    })
    return deal


def _api_ok(deal: Any) -> Dict[str, Any]:
    """ApiOk for the state-flip routes — the new state plus the chain
    head the flip sealed, so the client can verify without a refetch."""
    return {
        "ok": True,
        "leaf_hash": deal.chain_head,
        "chain_head": deal.chain_head,
        "state": deal.state,
    }


def _avatar_url(herald: BazarHeraldModel) -> Optional[str]:
    """Avatar public URL when an avatar key exists and the upload seam
    can mint one. Dev mode returns the dev-serving URL; R2 mode the
    public base; a broken seam means no avatar, never a 500."""
    key = getattr(herald, "avatar_r2_key", None)
    if not key:
        return None
    try:
        return build_upload_signer().public_url_for(key)
    except Exception:  # noqa: BLE001 — cosmetics never sink the route
        return None


async def _herald_me_out(herald: BazarHeraldModel) -> Dict[str, Any]:
    """HeraldMeOut: the full passport (unmasked — it's yours) plus the
    seal quota and notification channel the settings screen renders."""
    data = herald.to_dict(masked=False)
    quota = await roster_service.seal_quota(herald.herald_id)
    prefs = await prefs_service.get_prefs(herald.herald_id)
    data.update({
        "avatar_url": _avatar_url(herald),
        "seals_used_this_month": quota["used"],
        "free_seals_per_month": quota["allowance"],
        "seals_remaining_this_month": quota["remaining"],
        "notification_channel": prefs.get("channel"),
        # Phase 22 — your own trust tags, unflinching: the same block the
        # square shows a counterparty, so you see what they see.
        "trust": await herald_trust(herald),
    })
    return data


def _page_from_cursor(cursor: Optional[str]) -> int:
    """Cursor pagination, pilot-honest: cursors are page numbers as
    strings. An unparseable cursor restarts at page one — the square is
    browsed, not scraped."""
    if not cursor:
        return 1
    try:
        return max(1, int(cursor))
    except (TypeError, ValueError):
        return 1


def _paged(service_result: Dict[str, Any]) -> Dict[str, Any]:
    """{items,total,page,per_page,has_more} → {items,next_cursor,...}."""
    page = int(service_result.get("page", 1))
    has_more = bool(service_result.get("has_more"))
    return {
        "items": service_result.get("items", []),
        "next_cursor": str(page + 1) if has_more else None,
        "total_estimate": service_result.get("total"),
        "page": page,
        "per_page": service_result.get("per_page"),
        "has_more": has_more,
    }


async def _realm_id_for(slug: Optional[str]) -> str:
    """Resolve a realm slug to its id; absent slug means genesis — the
    market square everything defaults to in the pilot."""
    if not slug:
        return GENESIS_REALM_ID
    realm = await realm_service.get_public(slug)
    return realm["realm_id"]


# ==============================================================================
# SECTION 4: AUTH ROUTES — OTP in, session out
# ==============================================================================

@router.post("/auth/otp", summary="Request a WhatsApp OTP",
             response_description="Challenge metadata; dev_code only in dev.")
@bazar_route
async def request_otp(body: OtpRequestIn, request: Request) -> Dict[str, Any]:
    """Normalize → OFAC screen → rate-limit → mint digest → deliver.

    OFAC-blocked prefixes get 451 and no code is ever generated. In
    development with the dev seam the response carries ``dev_code`` so
    the flow is testable with no WhatsApp account; that field never
    exists outside development.
    """
    result = await auth_service.request_code(
        body.phone_e164, ip=_client_ip(request))
    return {
        "challenge_id": None,  # the phone number IS the challenge handle
        "channel": result.get("channel", "whatsapp"),
        "expires_in_s": result.get("expires_in_s"),
        "resend_after_s": result.get("cooldown_s"),
        "dev_note": result.get("dev_code"),
        "delivery": result.get("delivery"),
        "attempts_allowed": result.get("attempts_allowed"),
        "ok": result.get("ok", True),
    }


@router.post("/auth/otp/verify", summary="Verify OTP, mint session",
             response_description="Bearer session + passport.")
@bazar_route
async def verify_otp(body: OtpVerifyIn, request: Request) -> Dict[str, Any]:
    """Verify → mint-or-load the passport → maybe adopt genesis ownership
    (first human only) → mint the 30-day bearer session.

    ``is_new_human`` and ``became_realm_owner`` drive the onboarding
    funnel (m02-m05) — the frontend routes on them directly.
    """
    session = await auth_service.login_with_otp(
        body.phone_e164, body.code,
        device_label=request.headers.get("x-device-label"),
        user_agent=request.headers.get("user-agent"),
        ip=_client_ip(request))
    return {
        "access_token": session["token"],
        "token_type": session.get("token_type", "bearer"),
        "expires_in_s": session.get("expires_in_s"),
        "herald": session.get("herald"),
        "is_new_herald": bool(session.get("is_new_human")),
        "is_new_human": bool(session.get("is_new_human")),
        "became_realm_owner": bool(session.get("became_realm_owner")),
        "ok": True,
    }


# ==============================================================================
# SECTION 5: HERALD ROUTES — passports and vouching
# ==============================================================================

@router.get("/herald/me", summary="My passport",
            response_description="Full passport + seal quota + prefs.")
@bazar_route
async def herald_me(
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The m05/m15 self-view: unmasked passport (it's yours), seal quota
    ('3 of 5 free seals left'), notification channel."""
    herald, _session = auth
    return await _herald_me_out(herald)


@router.put("/herald/profile", summary="Edit my profile",
            response_description="The updated passport.")
@bazar_route
async def update_profile(
    body: HeraldProfileIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Cosmetic edits only — display name, trade focus, bio, currency,
    locale. Verdict, tier, and counts are NOT settable here by design;
    they move only via sealed events."""
    herald, _session = auth
    updated = await herald_service.update_profile(
        herald.herald_id,
        display_name=body.display_name,
        trade_focus=body.trade_focus,
        bio=body.bio,
        display_currency=body.display_currency,
        locale=body.locale)
    return await _herald_me_out(updated)


@router.get("/heralds/{herald_id}", summary="Public passport",
            response_description="Masked, sealed-numbers-only passport.")
@bazar_route
async def public_passport(herald_id: str) -> Dict[str, Any]:
    """What a counterparty sees before opening a room (m03): Verdict,
    sealed deal count, kept-word percentage, vouch stakes — masked, no
    PII, no phone. Public by design: trust precedes signup."""
    return await leaderboard_service.passport(herald_id)


@router.post("/heralds/{herald_id}/vouch", summary="Stake a vouch",
             response_description="The staked vouch.")
@bazar_route
async def vouch_for(
    herald_id: str,
    body: VouchIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Stake your Verdict on another herald: +1 when their deals seal,
    −3 if they lose a dispute while you hold the stake. One stake per
    pair, ever — vouching is a vow, not a button."""
    herald, _session = auth
    vouchee = body.vouchee_herald_id or herald_id  # path is canonical
    row = await vouch_service.vouch(
        voucher=herald, vouchee_herald_id=vouchee,
        realm_id=GENESIS_REALM_ID, note=body.note)
    return row.to_dict() if hasattr(row, "to_dict") else dict(row)


# ==============================================================================
# SECTION 6: LISTING ROUTES — the market square's shelves
# ==============================================================================

@router.get("/listings", summary="Search the square",
            response_description="Paged listing cards.")
@bazar_route
async def search_listings(
    q: Optional[str] = Query(None, description="title/description search"),
    category: Optional[str] = Query(None),
    listing_type: Optional[str] = Query(None),
    currency: Optional[str] = Query(None),
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    realm_slug: Optional[str] = Query(None),
    cursor: Optional[str] = Query(None),
    limit: int = Query(24, ge=1, le=50),
) -> Dict[str, Any]:
    """Browse before signup — the funnel's second step after the deal
    link. Filters stack; pagination is cursor-shaped (page numbers in
    disguise, honest at pilot scale)."""
    realm_id = await _realm_id_for(realm_slug)
    result = await listing_service.search(
        realm_id=realm_id, query=q, category=category,
        listing_type=listing_type, min_price=min_price,
        max_price=max_price, currency=currency,
        page=_page_from_cursor(cursor), per_page=limit)
    return _paged(result)


@router.post("/listings", summary="Post a listing", status_code=201,
             response_description="The published listing.")
@bazar_route
async def create_listing(
    body: ListingCreateIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Post to the square. The pilot publishes immediately (draft →
    active in one action) because the registry carries no separate
    publish route and the square's UX is 'post it and it's live'. The
    manifest is sealed at create and re-sealed on every later edit."""
    herald, _session = auth
    await herald_service.assert_trading_allowed(herald)
    listing = await listing_service.create_listing(
        seller=herald, title=body.title, price=body.price,
        currency=body.currency,
        realm_id=herald.home_realm_id or GENESIS_REALM_ID,
        description=body.description, category=body.category,
        listing_type=body.listing_type, country=body.country,
        city=body.city, ships_worldwide=body.ships_worldwide,
        inspection_hours=body.inspection_hours,
        accepted_methods=body.accepted_methods)
    listing = await listing_service.publish(listing.listing_id, herald)
    return listing.to_dict()


# NOTE: declared BEFORE /listings/{listing_id} so "polish" can never be
# captured as a path parameter by the card route.
@router.post("/listings/polish", summary="Polish a pasted draft with AI",
             response_description="A reviewable draft — nothing published.")
async def polish_listing(
    body: PolishListingIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The Facebook-group paste flow (Groups API is gone — this is the
    honest replacement). The seller pastes the raw post; the local agent
    model (HARMOS_AGENT_NOORIX_GATEWAY / HARMOS_AGENT_MODEL, read at call time)
    returns a strict-JSON draft; the seller reviews and edits it in the
    form before anything is published. Rate-limited 12 drafts/herald/hour.
    Offline model → 503 saying so; garbage answer → 502 saying so. The
    response always names the model that wrote the draft."""
    herald, _session = auth
    try:
        return await polish_listing_draft(herald.herald_id, body.raw_text)
    except PolishError as exc:
        raise _http(exc) from exc


@router.get("/listings/{listing_id}", summary="Listing card",
            response_description="The m04 card: listing + masked seller.")
@bazar_route
async def listing_card(listing_id: str) -> Dict[str, Any]:
    """The public card a shared link lands on. View count increments for
    non-owners; drafts and removed listings are 404 to strangers."""
    return await listing_service.get_public_card(listing_id, viewer=None)


@router.patch("/listings/{listing_id}", summary="Edit a listing",
              response_description="The updated listing.")
@bazar_route
async def edit_listing(
    listing_id: str,
    body: ListingUpdateIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Seller-only edit. Any content change bumps the version and
    re-seals the manifest hash — a buyer who engaged against version 3
    can prove what version 3 said. A RESERVED listing refuses edits:
    content is sealed while a deal room is open against it."""
    herald, _session = auth
    fields = body.model_dump(exclude_none=True)
    listing = await listing_service.update_listing(
        listing_id, herald, **fields)
    return listing.to_dict()


# ==============================================================================
# SECTION 7: UPLOAD ROUTES — presigned PUTs and the dev seam
# ==============================================================================

@router.post("/uploads/sign", summary="Presign an upload",
             response_description="PUT URL + exact headers + public URL.")
@bazar_route
async def sign_upload(
    body: UploadUrlIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """One presign covers every Bazar upload — listing photos, payment
    proofs, digital payloads, avatars. The seam decides: R2 creds in env
    → SigV4 presigned PUT against the bucket; no creds → the dev byte
    store served from this same gateway. The frontend's flow is
    identical either way: sign → PUT bytes → reference the key.

    KEY DAY: set the five R2_* variables and restart. Nothing here
    changes; the signed URL just starts pointing at Cloudflare.
    """
    herald, _session = auth
    signer = build_upload_signer()  # IntegrationConfigError → 503 w/ vars
    key = signer.new_object_key(herald.herald_id, body.filename, body.mime)
    presigned = signer.presign_put(key, body.mime)
    return {
        "upload_url": presigned.upload_url,
        "r2_key": presigned.object_key,
        "expires_in_s": presigned.expires_in,
        "required_headers": presigned.headers,
        "public_url": presigned.public_url,
        "ok": True,
    }


@router.put("/uploads/dev/{key:path}", summary="Dev seam: store bytes",
            include_in_schema=False)
@bazar_route
async def dev_upload_put(key: str, request: Request) -> Dict[str, Any]:
    """The dev signer signs URLs pointing here. Only answers when the
    upload seam is actually in dev mode — with R2 configured this route
    is a 404, because a shadow byte store beside a real bucket is how
    files get lost."""
    import os as _os
    if _os.environ.get("ENV", "development").lower() not in ("development", "dev", "test"):
        raise HTTPException(
            status_code=404,
            detail="dev upload disabled in production")

    store = dev_upload_store()
    if store is None:
        raise HTTPException(status_code=404, detail={
            "ok": False, "error": "dev_store_off",
            "message": "the dev upload store is off — R2 is configured",
            "context": {}})
    data = await request.body()
    if not data:
        raise HTTPException(status_code=422, detail={
            "ok": False, "error": "empty_upload",
            "message": "no bytes in the PUT body", "context": {}})
    store.store(key, data,
                request.headers.get("content-type", "application/octet-stream"))
    return {"ok": True, "r2_key": key, "bytes": len(data)}


@router.get("/uploads/dev/{key:path}", summary="Dev seam: serve bytes",
            include_in_schema=False)
@bazar_route
async def dev_upload_get(key: str) -> Response:
    store = dev_upload_store()
    if store is None:
        raise HTTPException(status_code=404, detail={
            "ok": False, "error": "dev_store_off",
            "message": "the dev upload store is off", "context": {}})
    found = store.fetch(key)
    if found is None:
        raise HTTPException(status_code=404, detail={
            "ok": False, "error": "not_found",
            "message": "no bytes under that key", "context": {}})
    data, content_type = found
    return Response(content=data, media_type=content_type)


# ==============================================================================
# SECTION 8: DEAL ROUTES — the notary's rooms
# ==============================================================================

@router.get("/d/{deal_id}/preview", summary="Deal invite preview",
            response_description="The minimal public invite card.")
@bazar_route
async def deal_preview(deal_id: str) -> Dict[str, Any]:
    """What a stranger sees when a deal link is pasted into the Facebook
    group: item, price, realm, and the seller's sealed numbers. Public,
    deliberately minimal — enough to trust the invite, nothing that
    leaks PII."""
    return await link_preview_service.deal_preview(deal_id)


@router.post("/deals", summary="Open a deal room", status_code=201,
             response_description="DealOut — the room projection.")
@bazar_route
async def open_deal(
    body: DealOpenIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Open a deal room against an ACTIVE listing. The listing flips to
    RESERVED — one room per listing, first come first served, no bidding
    wars inside the notary. The free-seal quota is consumed here."""
    herald, _session = auth
    await herald_service.assert_trading_allowed(herald)
    notes = body.terms_notes or ""
    if body.payment_method:
        notes = (f"preferred method: {body.payment_method}"
                 + (f" — {notes}" if notes else ""))
    deal = await deal_service.open_deal(
        body.listing_id, buyer=herald, notes=notes or None)
    return await _deal_out(deal.deal_id, herald)


@router.get("/deals", summary="My deal inbox",
            response_description="Buying and selling in one feed.")
@bazar_route
async def my_deal_inbox(
    state: Optional[str] = Query(
        None, description="filter by deal state (DRAFT, AGREED, …)"),
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(
        require_herald),
) -> Dict[str, Any]:
    """The m06 list: every room where you are buyer or seller, newest
    activity first. Drop 5 wires the route onto the service method that
    shipped with Drop 2 — the inbox screen reads exactly this."""
    herald, _session = auth
    items = await deal_service.my_deals(herald, state=state)
    return {"items": items, "total": len(items), "ok": True}


@router.get("/deals/{deal_id}", summary="Deal room",
            response_description="DealOut — the full room projection.")
@bazar_route
async def deal_room(
    deal_id: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Everything m08 renders in one call: deal, masked parties, listing,
    latest proof/shipment/delivery, and the sealed timeline. Party-only:
    a deal room belongs to its buyer and seller."""
    herald, _session = auth
    return await _deal_out(deal_id, herald)


@router.post("/deals/{deal_id}/terms", summary="Negotiate terms",
             response_description="DealOut after the re-seal.")
@bazar_route
async def negotiate_terms(
    deal_id: str,
    body: DealTermsIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Negotiation inside DRAFT — notes, courier preference, license
    hints. Price and currency are the listing's sealed manifest, not
    terms; they are deliberately not editable here. Every edit re-seals:
    the other party sees exactly what changed."""
    herald, _session = auth
    terms: Dict[str, Any] = {}
    if body.notes is not None:
        terms["notes"] = body.notes
    await deal_service.update_terms(deal_id, actor=herald, terms=terms)
    return await _deal_out(deal_id, herald)


@router.post("/deals/{deal_id}/agree", summary="Agree to terms",
             response_description="ApiOk with the new chain head.")
@bazar_route
async def agree_terms(
    deal_id: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The seller's signature. DRAFT → AGREED, the ship-by clock starts,
    and the agreement seals onto the chain. From here the buyer seals
    proof of payment."""
    herald, _session = auth
    deal = await deal_service.agree_terms(deal_id, seller=herald)
    return _api_ok(deal)


@router.post("/deals/{deal_id}/proof", summary="Seal payment proof",
             response_description="The sealed proof leaf.")
@bazar_route
async def seal_proof(
    deal_id: str,
    body: PaymentProofIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Option A, made mechanical: the money moved bank-to-bank (or hand
    to hand) — HARMOS never touched it, never holds it. What seals here
    is the PROOF: content hash, masked metadata, method, amount. The
    seller's acknowledgement flips the deal to its next state."""
    herald, _session = auth
    result = await deal_service.seal_payment_proof(
        deal_id, buyer=herald, method=body.method, r2_key=body.r2_key,
        content_sha256=body.content_sha256, amount=body.amount,
        currency=body.currency, masked_meta=body.masked_meta)
    proof = dict(result["proof"])
    proof["deal_state"] = result["deal"]["state"]
    proof["ok"] = True
    return proof


@router.post("/deals/{deal_id}/shipment", summary="Add tracking",
             response_description="The shipment record.")
@bazar_route
async def add_shipment(
    deal_id: str,
    body: ShipmentIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Courier + tracking number, sealed. The inspection clock starts
    when delivery lands — from here the engine's sweep watches the
    deadlines, not support tickets."""
    herald, _session = auth
    result = await deal_service.add_tracking(
        deal_id, seller=herald, courier=body.courier,
        tracking_no=body.tracking_no)
    shipment = dict(result["shipment"])
    shipment["deal_state"] = result["deal"]["state"]
    shipment["ok"] = True
    return shipment


@router.post("/deals/{deal_id}/deliver-digital",
             summary="Seal a digital delivery",
             response_description="The delivery record.")
@bazar_route
async def deliver_digital(
    deal_id: str,
    body: DigitalDeliveryIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """For digital goods the payload itself seals: hash, kind, label,
    size. Realms with digital_auto_complete let the engine close these
    after the buyer's access window; disputed ones still go to court."""
    herald, _session = auth
    result = await deal_service.deliver_digital(
        deal_id, seller=herald, payload_sha256=body.payload_sha256,
        payload_kind=body.payload_kind, payload_r2_key=body.payload_r2_key,
        payload_label=body.payload_label, payload_bytes=body.payload_bytes)
    delivery = dict(result["delivery"])
    delivery["deal_state"] = result["deal"]["state"]
    delivery["ok"] = True
    return delivery


@router.post("/deals/{deal_id}/confirm", summary="Confirm receipt",
             response_description="ApiOk — the deal seals COMPLETED.")
@bazar_route
async def confirm_receipt(
    deal_id: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The buyer's word, sealed: item received, as described. The deal
    completes, both Verdicts move (+1 each), vouch stakes resolve, the
    realm score absorbs the seal. This is the moment the notary exists
    for.

    One-tap receipt: the registry carries no separate 'mark delivered'
    route — courier webhooks are Drop 4 territory — so for a physical
    deal still in 'shipped', the buyer's tap IS the delivery declaration:
    the router seals 'delivered' (source=buyer_confirm) and then the
    receipt, two leaves, one tap. A deal that never shipped still
    refuses, honestly."""
    herald, _session = auth
    room = await deal_service.get_deal_room(deal_id, herald)
    if room["deal"]["state"] == "shipped":
        await deal_service.mark_delivered(
            deal_id, source="buyer_confirm", actor=herald)
    deal = await deal_service.confirm_receipt(deal_id, buyer=herald)
    return _api_ok(deal)


@router.post("/deals/{deal_id}/cancel", summary="Cancel the deal",
             response_description="ApiOk — state CANCELLED.")
@bazar_route
async def cancel_deal(
    deal_id: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """A clean walk-away, sealed as exactly that. Cancellation moves
    NOBODY's Verdict — it is not a dispute, not a win, not a mark. Only
    winner/loser rulings move the number; the audit gate in
    bazar_reputation enforces it."""
    herald, _session = auth
    deal = await deal_service.cancel_deal(
        deal_id, actor=herald, reason=None)
    return _api_ok(deal)


@router.post("/deals/{deal_id}/messages", summary="Room message",
             response_description="The sealed message leaf.")
@bazar_route
async def post_message(
    deal_id: str,
    body: DealMessageIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """In-room chat, sealed on write: body hash onto the chain at send
    time. If a dispute opens, the court reads the same bytes the parties
    saw — no edits, no deletions, no 'he said'."""
    herald, _session = auth
    return await deal_service.post_message(
        deal_id, sender=herald, body=body.body)


@router.get("/deals/{deal_id}/verify-chain", summary="Verify the chain",
            response_description="Recomputed head vs stored head.")
@bazar_route
async def verify_chain(
    deal_id: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Tamper detection as an API: recompute every leaf hash from the
    stored events and compare against the deal's chain head. A broken
    link names its sequence number; a rewritten history fails the head
    comparison. Party-only."""
    herald, _session = auth
    result = await deal_service.verify_deal_chain(deal_id, herald)
    return {
        "deal_id": result["deal_id"],
        "chain_length": result["chain_length"],
        "verified": result["verified"],
        "first_broken_seq": result.get("broken_at_seq"),
        "chain_head": result.get("computed_head"),
        "recomputed_head": result.get("computed_head"),
        "head_matches_projection": result.get("head_matches_projection"),
        "checked_at": result.get("verified_at"),
        # Evidence accounting. These four were computed by verify_chain and
        # then dropped here, so a client could not tell a fully signed chain
        # from a legacy unsigned one. evidence_label is MLDSA87 only when
        # every event is signed AND verified; freshness is "unestablished"
        # until a trusted checkpoint exists.
        "signed_events": result.get("signed_events", 0),
        "legacy_unsigned_events": result.get("legacy_unsigned_events", 0),
        "evidence_label": result.get("evidence_label", "NONE"),
        "freshness": result.get("freshness", "unestablished"),
        "ok": True,
    }


@router.get("/deals/{deal_id}/evidence", summary="Export the evidence pack",
            response_description="Chain + proofs + rulings + verify recipe.")
@bazar_route
async def evidence_pack(
    deal_id: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The sealed pack, portable: every chain event with its hashes, the
    payment proofs, any rulings, and the recipe to verify it all offline.
    This is what a party carries if they ever need to prove the deal
    outside HARMOS — the notary's records belong to the parties.

    Composed from the room projection, the chain verifier, and the
    dispute record — all party-gated reads, so the pack can never leak
    across a room wall.
    """
    from harmos.models.bazar import utc_now

    herald, _session = auth
    room = await deal_service.get_deal_room(deal_id, herald)
    chain = await deal_service.verify_deal_chain(deal_id, herald)

    rulings: list = []
    deal_row = room["deal"]
    dispute_id = None
    # The dispute id rides the deal row when one exists (open or ruled).
    # get_deal_room keeps the projection lean, so the id is read from the
    # raw model through the party-gated deal load.
    from harmos.database import AsyncSessionLocal
    from harmos.models.bazar import BazarDealModel
    async with AsyncSessionLocal() as s:
        model = await s.get(BazarDealModel, deal_id)
        dispute_id = model.open_dispute_id if model else None
    if dispute_id:
        dispute = await court_service.get_dispute(dispute_id, viewer=herald)
        rulings = dispute.get("rulings", [])

    return {
        "deal_id": deal_id,
        "exported_at": utc_now(),
        "exporter_herald_id": herald.herald_id,
        "chain": room["timeline"],
        "chain_verification": chain,
        "proofs": [room["proof"]] if room.get("proof") else [],
        "shipment": room.get("shipment"),
        "digital_delivery": room.get("digital_delivery"),
        "rulings": rulings,
        "deal_state": deal_row.get("state"),
        "verify_recipe": (
            "leaf = SHA-512(prev_leaf_hash | event_type | "
            "canonical_json(payload) | created_at:.6f). "
            "Start from prev='' (genesis), fold leaves in seq order, "
            "compare the final value with chain_head. Signed events "
            "(envelope_version present) additionally verify ML-DSA-87 "
            "under HARMOS-SIG-V2:bazar:deal-event against the registered "
            "delegated signer, checked for key class and G3 bazar-plane "
            "revocation. Legacy unsigned events carry evidence_label "
            "NONE. Freshness is unestablished without a trusted "
            "checkpoint."),
        "ok": True,
    }


@router.post("/deals/{deal_id}/dispute", summary="Open a dispute",
             response_description="The dispute, Tier-1 ruling attached.")
@bazar_route
async def open_dispute(
    deal_id: str,
    body: DisputeOpenIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Into court. Tier-1 (the sealed rule engine) rules immediately from
    the chain; the response carries that first ruling. Value above the
    realm's auto-cap escalates to the Synod wards instead — the response
    says which path the case took. No human arbiters, ever."""
    herald, _session = auth
    result = await court_service.open_dispute(
        deal_id, opener=herald, reason=body.reason,
        statement=body.statement)
    dispute = dict(result["dispute"])
    dispute["tier1"] = result.get("tier1")
    dispute["ok"] = True
    return dispute


# ==============================================================================
# SECTION 9: DISPUTE ROUTES — the court's rooms
# ==============================================================================

@router.get("/disputes/{dispute_id}", summary="Dispute room",
            response_description="Dispute + deal + rulings + window.")
@bazar_route
async def dispute_room(
    dispute_id: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The m12/m13 room: dispute, the deal it grew from, every ruling in
    order, and whether the appeal window is still open. Party-only."""
    herald, _session = auth
    result = await court_service.get_dispute(dispute_id, viewer=herald)
    out = dict(result["dispute"])
    out.update({
        "deal": result.get("deal"),
        "rulings": result.get("rulings", []),
        "evidence": result.get("evidence", []),
        "appeal_window_open": result.get("appeal_window_open"),
        "ok": True,
    })
    return out


@router.post("/disputes/{dispute_id}/appeal", summary="Appeal the ruling",
             response_description="The dispute after escalation.")
@bazar_route
async def appeal_dispute(
    dispute_id: str,
    body: BazarAppealIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """One appeal per ruling, inside the window, party-only. Tier-2 is
    the Synod's ward quorum; Tier-3 is final. The response is the fresh
    dispute projection — the new ruling rides in ``rulings``."""
    herald, _session = auth
    await court_service.appeal(
        dispute_id, appellant=herald, statement=body.grounds)
    result = await court_service.get_dispute(dispute_id, viewer=herald)
    out = dict(result["dispute"])
    out.update({
        "deal": result.get("deal"),
        "rulings": result.get("rulings", []),
        "evidence": result.get("evidence", []),
        "appeal_window_open": result.get("appeal_window_open"),
        "ok": True,
    })
    return out


# ==============================================================================
# SECTION 10: REALM ROUTES — the squares and their owners
# ==============================================================================

@router.get("/realms/{slug}", summary="Public realm page",
            response_description="The realm's public projection.")
@bazar_route
async def realm_page(slug: str) -> Dict[str, Any]:
    """The realm's storefront: rules, fee state, sealed numbers, score.
    Public — a realm recruits from the open web."""
    return await realm_service.get_public(slug)


@router.post("/realms", summary="Found a realm", status_code=201,
             response_description="The new realm.")
@bazar_route
async def found_realm(
    body: RealmCreateIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Spin up a square. The founder becomes owner (owner member row) and
    the realm starts ACTIVE — a square you just built should open for
    business. Slugs are global and lowercase; clashes answer 409."""
    herald, _session = auth
    return await realm_service.create_realm(
        owner=herald, slug=body.slug, name=body.name,
        tagline=body.tagline, realm_type=body.realm_type,
        accent=body.accent,
        owner_tenant_id=getattr(_session, "tenant_id", None))


@router.patch("/realms/{slug}/rules", summary="Edit realm rules",
              response_description="The realm with new rules.")
@bazar_route
async def edit_rules(
    slug: str,
    body: RealmRulesIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Owner-only rule engine config: inspection window, ship-by hours,
    Tier-2 escalation cap, dispute bond, digital auto-complete. The
    Tier-1 court reads these per realm, so a change here changes FUTURE
    rulings — sealed rulings of yesterday keep the rules of yesterday."""
    herald, _session = auth
    fields = body.model_dump(exclude_none=True)
    return await realm_service.update_rules(slug, owner=herald,
                                            fields=fields)


@router.patch("/realms/{slug}/branding", summary="Edit realm branding",
              response_description="The realm with new branding.")
@bazar_route
async def edit_branding(
    slug: str,
    body: BrandingUpdateIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Owner-only cosmetics: name, tagline, accent, banner. Accent is
    free choice; protocol glyphs stay cyan — that rule lives in the
    frontend, not here."""
    herald, _session = auth
    fields = body.model_dump(exclude_none=True)
    return await realm_service.update_branding(slug, owner=herald,
                                               fields=fields)


@router.post("/realms/{slug}/fees/arm", summary="Arm the fee covenant",
             response_description="Phase report: notice sealed or fees live.")
@bazar_route
async def arm_fees(
    slug: str,
    body: FeeFlipIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The Covenant, made mechanical. Phase A seals the proposed fee
    table and starts the 30-day notice. Phase B — thirty days later, to
    the second — applies it. Before the wait elapses this endpoint
    reports the countdown and changes nothing. No admin, owner, or
    platform process can shorten the wait; that is the whole point."""
    herald, _session = auth
    return await realm_service.arm_fee_flip(
        slug, owner=herald, fee_seal_usd=body.fee_seal_usd,
        free_seals_per_month=body.free_seals_per_month,
        fee_escrow_pct=body.fee_escrow_pct)


@router.get("/realms/{slug}/dashboard", summary="Owner dashboard",
            response_description="RealmDashboardOut — the console's head.")
@bazar_route
async def realm_dashboard(
    slug: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The o16 console: sealed deals and volume over 30 days, member
    pulse, Verdict distribution, and the live deal tape. Owner and
    moderators only — a realm's pulse is its owner's business."""
    herald, _session = auth
    return await dashboard_service.dashboard(slug, viewer=herald)


@router.get("/realms/{slug}/members", summary="Realm roster",
            response_description="RosterOut — paged member rows.")
@bazar_route
async def realm_members(
    slug: str,
    q: Optional[str] = Query(None, description="display-name contains"),
    tier: Optional[str] = Query(None),
    min_verdict: Optional[int] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    sort: Optional[str] = Query(None, description="verdict|joined"),
    cursor: Optional[str] = Query(None),
    limit: int = Query(25, ge=1, le=100),
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The o18 roster, owner/moderator gated. The service pages; the
    router post-filters the page by name/Verdict/tier so every query
    parameter the registry promises actually does something at pilot
    scale. Sort 'verdict' ranks the page by standing; default is join
    order."""
    herald, _session = auth
    realm = await dashboard_service.require_console(slug, herald)
    result = await roster_service.roster(
        realm_id=realm["realm_id"],
        active_only=(status_filter != "all"),
        page=_page_from_cursor(cursor), per_page=limit)

    items = result.get("items", [])
    if q:
        needle = q.strip().lower()
        items = [it for it in items
                 if needle in str(
                     (it.get("herald") or {}).get("display_name") or ""
                 ).lower()]
    if tier:
        items = [it for it in items
                 if str((it.get("herald") or {}).get("tier") or "")
                 .lower() == tier.lower()]
    if min_verdict is not None:
        items = [it for it in items
                 if int((it.get("herald") or {}).get("verdict") or 0)
                 >= min_verdict]
    if sort and sort.lower() == "verdict":
        items.sort(key=lambda it: int(
            (it.get("herald") or {}).get("verdict") or 0), reverse=True)

    return {
        "items": items,
        "next_cursor": (str(int(result.get("page", 1)) + 1)
                        if result.get("has_more") else None),
        "total": result.get("total"),
        "page": result.get("page"),
        "per_page": result.get("per_page"),
        "ok": True,
    }


@router.post("/realms/{slug}/members/{herald_id}/action",
             summary="Moderate a member",
             response_description="ApiOk — the action taken.")
@bazar_route
async def member_action(
    slug: str,
    herald_id: str,
    body: MemberModerateIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The owner's hammer, deliberately dull: remove a member from THIS
    realm's roster, reinstate a suspended passport, appoint or relieve a
    moderator, or pin a verification note onto a roster row. Moderation
    controls access, never outcomes — it cannot move a Verdict, delete a
    deal, or reverse a ruling. ``set_role`` and ``verify_note`` wire in
    with Drop 5: owner-only role changes between ``moderator`` and
    ``member`` (the owner's own crown is untouchable), and notes the
    console writes until the ward layer raises them itself."""
    herald, _session = auth
    realm = await dashboard_service.require_console(slug, herald)
    action = (body.action or "").strip().lower()
    reason = (body.note or "").strip()

    if action == "remove":
        result = await moderation_service.remove_realm_member(
            realm["realm_id"], herald_id, removed_by=herald,
            reason=reason)
    elif action == "reinstate":
        result = await moderation_service.reinstate_herald(
            herald_id, reason=reason)
    elif action == "set_role":
        result = await moderation_service.set_member_role(
            realm["realm_id"], herald_id, role=body.role or "",
            actor=herald)
    else:  # verify_note
        result = await moderation_service.write_verify_note(
            realm["realm_id"], herald_id, note=reason, actor=herald)
    return {"ok": True, "action": action, "herald_id": herald_id,
            "result": result}


@router.get("/realms/{slug}/disputes", summary="Dispute monitor",
            response_description="DisputeMonitorOut — paged cases.")
@bazar_route
async def realm_disputes(
    slug: str,
    state: Optional[str] = Query(None),
    tier: Optional[int] = Query(None, ge=1, le=3),
    cursor: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=50),
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The o19/p24 monitor: the realm's cases, newest first, state and
    tier filtered. The 30-day court statistics ride as nulls until the
    ward layer lands with the Synod (Drop 4) — the pilot shows counts,
    not pretend percentages."""
    herald, _session = auth
    realm = await dashboard_service.require_console(slug, herald)
    result = await court_service.realm_disputes(
        realm_id=realm["realm_id"], state=state,
        page=_page_from_cursor(cursor), per_page=limit)

    items = result.get("items", [])
    if tier is not None:
        items = [it for it in items if int(it.get("tier") or 0) == tier]

    return {
        "items": items,
        "next_cursor": (str(int(result.get("page", 1)) + 1)
                        if result.get("has_more") else None),
        "auto_resolved_pct_30d": None,
        "median_ruling_hours_30d": None,
        "appeal_flip_rate_pct_30d": None,
        "stats_note": "court statistics wire in with the Synod (Drop 4)",
        "total": result.get("total"),
        "ok": True,
    }


@router.post("/realms/{slug}/widgets", summary="Mint an embed badge",
             status_code=201, response_description="The widget + snippet.")
@bazar_route
async def mint_widget(
    slug: str,
    body: WidgetCreateIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Mint an embeddable badge — the sealed Verdict, rendered for the
    open web. The console gate applies: owners mint badges for their
    realm's members; the badge herald defaults to the minter."""
    herald, _session = auth
    realm = await dashboard_service.require_console(slug, herald)
    widget = await widget_service.create_widget(
        herald=herald, realm_id=realm["realm_id"], kind=body.kind,
        theme=body.theme, size=body.size,
        herald_badge=body.herald_id or herald.herald_id)
    return widget.to_dict() if hasattr(widget, "to_dict") else dict(widget)


# ==============================================================================
# SECTION 11: WIDGET ROUTES — badges on the open web
# ==============================================================================

@router.get("/w/{embed_key}", summary="Public badge payload",
            response_description="WidgetBadgeOut — what the embed renders.")
@bazar_route
async def badge_payload(embed_key: str) -> Dict[str, Any]:
    """What an embedded badge renders: label, Verdict, realm, theme. No
    auth, no PII — a badge is a public vow. Views and clicks arrive
    through POST /bazar/telemetry, not here, so rendering stays pure."""
    return await widget_service.badge_payload(embed_key)


# ==============================================================================
# SECTION 12: SETTINGS ROUTES — notification preferences
# ==============================================================================

@router.put("/settings/notifications", summary="Set notification prefs",
            response_description="NotificationPrefsOut.")
@bazar_route
async def set_notification_prefs(
    body: NotificationPrefsIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Channel, event toggles, quiet hours, display currency, locale.
    One field is not a setting: ``marketing`` is forced False on every
    write — a promise, not a preference."""
    herald, _session = auth
    fields = body.model_dump(exclude_none=True)
    return await prefs_service.update_prefs(herald.herald_id, fields)


@router.get("/notifications", summary="My signal log",
            response_description="The herald's own notification outbox, newest first.")
@bazar_route
async def my_notifications(
    limit: int = Query(20, ge=1, le=100),
    cursor: Optional[int] = Query(None),
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """What the marketplace told you, and whether it arrived — every row
    with its status (SENT / QUEUED / DROPPED / FAILED) and its seal. The
    read also sweeps due deferred rows first, so opening the log after a
    quiet window flushes what slept."""
    herald, _session = auth
    await notify_dispatcher.sweep_outbox(limit=50)
    return await notify_dispatcher.history(herald.herald_id, limit=limit,
                                           cursor=cursor)


# ==============================================================================
# SECTION 13: TELEMETRY — the funnel's pulse
# ==============================================================================

@router.post("/telemetry", summary="Record a funnel event",
             response_description="ApiOk.")
@bazar_route
async def record_telemetry(
    body: FunnelEventIn,
    herald: Optional[BazarHeraldModel] = Depends(maybe_herald),
) -> Dict[str, Any]:
    """Anonymous-first funnel telemetry — a stranger's badge view counts
    before they ever sign up. badge_view/badge_click with an embed_key
    route onto the widget counters; everything else is a structured log
    line. The property allowlist lives in the service: deal_id,
    embed_key, listing_id, realm_slug, ref, source — nothing else gets
    through, whoever sends it."""
    props: Dict[str, Any] = {}
    if body.ref:
        props["ref"] = body.ref
    if body.realm_slug:
        props["realm_slug"] = body.realm_slug
    if isinstance(body.meta, dict):
        props.update(body.meta)
    if herald is not None:
        props["source"] = "member"
    return await telemetry_service.record(body.event, props)


# ==============================================================================
# SECTION 14: SENTINEL ROUTES — the operator's console
# ==============================================================================
#
# Pilot access rule: the genesis realm owner (the first human — the
# operator) or the herald named by BAZAR_SENTINEL_HERALD. When the
# operator plane lands, this gate is replaced by its auth.

@router.get("/sentinel/realms", summary="All realms, health-flagged",
            response_description="list[RealmSummaryOut].")
@bazar_route
async def sentinel_realms(
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Any:
    """p22: every realm with its 30-day sealed count, dispute rate, and a
    healthy flag (ACTIVE and dispute rate under 1000 bps)."""
    herald, _session = auth
    return await sentinel_service.realm_summaries(herald)


@router.get("/sentinel/treasury", summary="Treasury projection",
            response_description="TreasuryOut.")
@bazar_route
async def sentinel_treasury(
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """p23: 30-day sealed volume projection. While fees are disabled the
    figures are arithmetic over sealed volume — clearly labelled
    projection, never booked revenue."""
    herald, _session = auth
    return await sentinel_service.treasury(herald)


@router.get("/sentinel/wards", summary="Ward layer health",
            response_description="WardHealthOut.")
@bazar_route
async def sentinel_wards(
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """p24: ruling counts and timings from the sealed record, and the
    ward fleet's uplink state. Where a ward has not reported yet the
    console shows honest gray, not pretend green."""
    herald, _session = auth
    return await sentinel_service.ward_health(herald)


@router.get("/sentinel/flags", summary="The moderation file cabinet",
            response_description="Paged flags, newest first.")
@bazar_route
async def sentinel_flags(
    status: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    herald_id: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(
        require_herald),
) -> Dict[str, Any]:
    """Drop 5 wires the console's cabinet onto the service that shipped
    with Drop 4. Sentinel-gated; filters compose; the default is the
    full cabinet, paged, newest first — a queue, not an archive."""
    herald, _session = auth
    return await flag_service.list_flags(
        herald, status=status, category=category, severity=severity,
        herald_id=herald_id, page=page, per_page=per_page)


@router.get("/sentinel/flags/{flag_id}", summary="One flag, full detail",
            response_description="The flag — or an honest 404.")
@bazar_route
async def sentinel_flag_detail(
    flag_id: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(
        require_herald),
) -> Dict[str, Any]:
    """One file out of the cabinet. Sentinel-gated. 404 when the flag
    genuinely does not exist — the honest answer, never a pretend one."""
    herald, _session = auth
    return await flag_service.get_flag(flag_id, herald)


@router.post("/sentinel/moderation/{flag_id}/action",
             summary="Act on a moderation flag",
             response_description="ApiOk — or an honest 404.")
@bazar_route
async def sentinel_moderation(
    flag_id: str,
    body: ModerationActionIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The one human hammer over machine flags. Flags are raised by the
    ward layer into ``bazar_moderation_flags`` (Drop 4); acting on one
    resolves it exactly once — dismiss or act, with a public reason, and
    there is no reopen path. A flag that does not exist gets an honest
    404, not a pretend action on a pretend flag."""
    herald, _session = auth
    return await sentinel_service.moderation_action(
        flag_id, herald, action=body.action, reason=body.reason)


# ==============================================================================
# SECTION 15: META ROUTES — the contract, served live
# ==============================================================================

@router.get("/meta/schema-report", summary="Live route contract report",
            response_description="Every registry route + seam status.")
@bazar_route
async def schema_report() -> Dict[str, Any]:
    """SCHEMA_REGISTRY, served live, next to what this process actually
    mounted — drift between contract and code becomes a diff anyone can
    read. Also the integration seam status: which external services are
    configured, by NAME ONLY — values never leave the env."""
    mounted = []
    for route in router.routes:
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None)
        if path and methods:
            for method in sorted(methods):
                if method in ("GET", "POST", "PUT", "PATCH", "DELETE"):
                    mounted.append(f"{method:<6} /v1{path}")
    registry_routes = sorted(SCHEMA_REGISTRY.keys())
    mounted_set = set(mounted)
    registry_set = set(registry_routes)
    missing = sorted(registry_set - mounted_set)
    extra = sorted(mounted_set - registry_set)

    return {
        "ok": True,
        "registry_routes": len(registry_routes),
        "mounted_routes": len(mounted),
        "registry": registry_routes,
        "mounted": sorted(mounted_set),
        "missing_from_mount": missing,
        "mounted_beyond_registry": sorted(
            e for e in extra
            if "/uploads/dev/" not in e and "/meta/" not in e
            and "/stats/" not in e),
        "seam_routes": sorted(e for e in extra
                              if "/uploads/dev/" in e or "/meta/" in e
                              or "/stats/" in e),
        "contract_drift": not missing,
        "integrations": integration_status(),
        "otp_seam_mode": _OTP_MODE,
    }


@router.get("/meta/engine", summary="Bazar engine health",
            response_description="Sweep counters and state.")
@bazar_route
async def engine_health() -> Dict[str, Any]:
    """The scheduler's pulse: running/stopped/degraded, sweep counters,
    last auto-completions and deadline hits. The engine starts and stops
    with the gateway lifespan (main.py wires it); this route is how the
    status page — and the operator — know the sweeps are alive."""
    return {"ok": True, "engine": bazar_engine.engine_status()}


# ==============================================================================
# SECTION 15b: PUBLIC DELEGATION BUNDLE — offline verifier input
# ==============================================================================

#: Public read endpoint. One IP may ask 60 times a minute; the limiter is the
#: shared DB-backed store, so the cap holds across every worker and node.
SIGNERS_RATE_LIMIT: Final[int] = 60
SIGNERS_RATE_WINDOW_S: Final[float] = 60.0
#: Hard ceiling on the response. A delegation row is ~14 KB of hex; 500 rows
#: is ~7 MB, which is already more than any verifier needs and more than a
#: public endpoint should ever emit in one response.
SIGNERS_MAX_ROWS: Final[int] = 500


@router.get("/signers", summary="Public delegation bundle",
            response_description="Every delegated signer, portable, no secrets.")
@bazar_route
async def public_signers(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """The delegation records an OFFLINE verifier needs, and nothing else.

    Sovereignty doctrine: verification must run from public fields alone, in a
    fresh process, with no secrets, no database and no network back to us. A
    party-only endpoint cannot serve that, so this one is public.

    What is here: key_id, public key, key class, realm scope, sequence,
    validity window, status, the signed delegation body and its signature.
    What is NOT here: the Genesis root. The verifier pins that out of band —
    a bundle that carries its own root proves nothing, because anyone can mint
    a keypair and sign a delegation with it.

    No PII, no deal data, no herald identities. Public keys are not secrets.
    Rate-limited through the shared store so the cap survives multiple workers.
    """
    client_ip = (request.client.host if request.client else "") or "unknown"
    allowed, retry_after = await _rate_store.check(
        db, f"bazar:signers:{client_ip}",
        SIGNERS_RATE_LIMIT, SIGNERS_RATE_WINDOW_S)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="too many requests for the delegation bundle",
            headers={"Retry-After": str(int(retry_after) + 1)},
        )

    rows = (await db.execute(
        select(BazarSignerModel)
        .order_by(BazarSignerModel.sequence.desc(), BazarSignerModel.key_id)
        .limit(SIGNERS_MAX_ROWS)
    )).scalars().all()

    return {
        "signers": [
            delegation_bundle_entry(
                key_id=row.key_id,
                public_key_hex=row.public_key_hex,
                key_class=row.key_class,
                realm_scope=row.realm_scope,
                sequence=int(row.sequence),
                valid_from=row.valid_from,
                valid_until=row.valid_until,
                delegation_body_json=row.delegation_body_json,
                delegation_signature_hex=row.delegation_signature_hex,
                status=row.status,
            )
            for row in rows
        ],
        "count": len(rows),
        "truncated": len(rows) >= SIGNERS_MAX_ROWS,
        "served_at": utc_now(),
        "note": (
            "Pin the Genesis root out of band and verify each delegation "
            "signature against it. A bundle that carries its own root is "
            "self-attestation and proves nothing."
        ),
    }


# ==============================================================================
# SECTION 16: SQUARE STATS — the public floor counters (Phase 21)
# ==============================================================================

@router.get("/stats/public", summary="Public square counters",
            response_description="Live floor counts — no auth, no PII.")
@bazar_route
async def square_stats_public(
    realm_slug: Optional[str] = Query(None),
) -> Dict[str, Any]:
    """The deck's Square Tape feed — and anyone else's. Browse-before-
    signup is the funnel, and the funnel's strongest line is a live
    number: how many listings are sealed on the floor right now, how
    many passports exist, how many deals the notary has closed.

    Doctrine: every field is a COUNT over real rows (StatsService is
    read-only; there is nothing here to cache or fake). Zero is a
    honest answer — the tape renders EMPTY SHELF at pilot scale and
    that is the truth, not an embarrassment. No PII: counters and one
    freshness timestamp, never a herald row."""
    realm_id = await _realm_id_for(realm_slug) if realm_slug else None
    return await stats_service.public_square(realm_id=realm_id)
