# -*- coding: utf-8 -*-
"""Harmos API v1 — PROXY Router (Phase 23 · Drops 8/9)
USPTO Patent #63/915,788

The public OpenAI-compatible inference plane. Any OpenAI SDK pointed at
``https://api.harmos.ai/v1/proxy`` with an ``hmk_`` machine key works:

    POST /v1/proxy/chat/completions   the proxied, receipted call
    GET  /v1/proxy/models             served model list (honest availability)

Key management rides the herald session (bazar bearer), not the machine
key — a leaked hmk_ key can never mint more keys:

    POST   /v1/proxy/keys             mint (raw key shown ONCE)
    GET    /v1/proxy/keys             my keys (prefixes, counters)
    DELETE /v1/proxy/keys/{key_id}    revoke (row kept — audit trail)
    GET    /v1/proxy/receipts         my sealed receipts

The verify surface is public and separate (mounted as /v1/receipts):

    GET    /v1/receipts/{receipt_id}/verify   recompute + chain-check

Error dialects: the completions/models surface answers in the OpenAI
error shape ({"error": {...}}) — OpenAI clients parse exactly that.
The key/receipt management surface answers in the bazar shape
({"ok": false, "error", ...}) — the deck parses exactly that. The
verify surface answers in the bazar shape too (it's a deck read).
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from harmos.models.bazar import BazarHeraldModel, BazarSessionModel
from harmos.models.proxy import HeraldApiKeyModel
from harmos.schemas.proxy import ApiKeyMintIn, ChatCompletionIn
from harmos.services.proxy_service import (
    ProxyError,
    key_service,
    proxy_service,
    receipt_service,
)
# The herald-session dependency: machine keys open the proxy, passports
# open key management. Importing from the bazar router is deliberate —
# one auth plane, one gate, no second implementation.
from harmos.api.v1.bazar import require_herald

logger = logging.getLogger("harmos.api.proxy")

router = APIRouter(prefix="/proxy", tags=["Proxy"])
receipts_router = APIRouter(prefix="/receipts", tags=["Receipts"])


# ==============================================================================
# SECTION 0: ERROR TRANSPORT — two dialects, one exception family
# ==============================================================================

def _openai_http(exc: ProxyError) -> HTTPException:
    """Completions dialect — the OpenAI error envelope."""
    return HTTPException(status_code=exc.http_status,
                         detail=exc.to_openai()["error"])


def _bazar_http(exc: ProxyError) -> HTTPException:
    """Deck dialect — the bazar error envelope."""
    return HTTPException(status_code=exc.http_status,
                         detail=exc.to_dict())


# ==============================================================================
# SECTION 1: MACHINE-KEY AUTH — Bearer hmk_…
# ==============================================================================

def _bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


async def require_proxy_key(
    authorization: Optional[str] = Header(None),
) -> HeraldApiKeyModel:
    """The machine gate: resolves an hmk_ key to its live row. Accepts
    Bearer only — the OpenAI convention every SDK already implements."""
    token = _bearer_token(authorization)
    try:
        return await key_service.authenticate(token or "")
    except ProxyError as exc:
        raise _openai_http(exc) from exc


# ==============================================================================
# SECTION 2: THE OPENAI-COMPATIBLE SURFACE
# ==============================================================================

@router.post("/chat/completions",
             summary="Proxied chat completion, sealed",
             response_description="OpenAI-shaped completion + harmos receipt block.")
async def chat_completions(
    body: ChatCompletionIn,
    key: HeraldApiKeyModel = Depends(require_proxy_key),
) -> Dict[str, Any]:
    """One call, one completion, one sealed receipt. The response is the
    OpenAI chat.completion shape with a ``harmos`` extension carrying
    the receipt id, hashes, and ML-DSA-87 attestation — verify it any
    time at /v1/receipts/{receipt_id}/verify, no token needed.

    Refusals (firewall) and failures (all cascade legs down) are sealed
    with the same rigor and answered in the OpenAI error shape with the
    receipt id attached — the proof of refusal is part of the product."""
    try:
        return await proxy_service.complete(key, body)
    except ProxyError as exc:
        raise _openai_http(exc) from exc


@router.get("/models", summary="Served model list",
            response_description="OpenAI models list with honest availability.")
async def list_models(
    key: HeraldApiKeyModel = Depends(require_proxy_key),
) -> Dict[str, Any]:
    """What this gateway can actually serve right now. ``available`` is
    computed from configured legs at call time — an unconfigured
    provider is listed nowhere, and the cascade alias names its legs."""
    try:
        return await proxy_service.models_list()
    except ProxyError as exc:
        raise _openai_http(exc) from exc


# ==============================================================================
# SECTION 3: KEY MANAGEMENT — herald session, never the machine key
# ==============================================================================

@router.post("/keys", summary="Mint a machine key", status_code=201,
             response_description="The key row + the raw key, shown once.")
async def mint_key(
    body: ApiKeyMintIn,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Mint an hmk_ key on your passport. THE RAW KEY IS IN THIS
    RESPONSE AND NOWHERE ELSE — the row stores its SHA-256 only. Lose it
    and you mint a new one; there is nothing stored to recover."""
    herald, _session = auth
    try:
        row, raw = await key_service.mint(herald, body.label)
    except ProxyError as exc:
        raise _bazar_http(exc) from exc
    out = row.to_dict()
    out["ok"] = True
    out["api_key"] = raw          # shown exactly once, then gone
    out["shown_once"] = True
    return out


@router.get("/keys", summary="My machine keys",
            response_description="Prefix + counters per key — never the secret.")
async def list_keys(
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    herald, _session = auth
    try:
        rows = await key_service.list_mine(herald)
    except ProxyError as exc:
        raise _bazar_http(exc) from exc
    return {"ok": True, "items": [r.to_dict() for r in rows],
            "total": len(rows)}


@router.delete("/keys/{key_id}", summary="Revoke a machine key",
               response_description="The revoked row — kept for audit.")
async def revoke_key(
    key_id: str,
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """Flip is_active. The row stays: your usage history is your audit
    trail, and a deleted row would delete the proof."""
    herald, _session = auth
    try:
        row = await key_service.revoke(herald, key_id)
    except ProxyError as exc:
        raise _bazar_http(exc) from exc
    out = row.to_dict()
    out["ok"] = True
    return out


@router.get("/receipts", summary="My sealed receipts",
            response_description="Newest first, 25 by default.")
async def my_receipts(
    limit: int = Query(25, ge=1, le=100),
    auth: Tuple[BazarHeraldModel, BazarSessionModel] = Depends(require_herald),
) -> Dict[str, Any]:
    """The herald's own receipt ledger — every proxied call the
    passport's keys ever made, sealed."""
    herald, _session = auth
    try:
        rows = await receipt_service.list_for_herald(herald.herald_id,
                                                     limit=limit)
    except ProxyError as exc:
        raise _bazar_http(exc) from exc
    return {"ok": True, "items": [r.to_dict() for r in rows],
            "total": len(rows)}


# ==============================================================================
# SECTION 4: PUBLIC VERIFICATION — proof that needs no permission
# ==============================================================================

@receipts_router.get("/{receipt_id}/verify",
                     summary="Verify a sealed receipt",
                     response_description="Every check reported separately.")
async def verify_receipt(receipt_id: str) -> Dict[str, Any]:
    """Public by design: whoever holds the receipt id may re-verify.
    Recomputes the merkle root from stored fields, recomputes the row
    hash, checks the signature through the ExecutionReceipt machinery,
    and walks the chain link (prev_hash must exist as an earlier row's
    receipt_hash). Each check is named in the answer — a receipt that
    fails one and passes three says exactly which."""
    try:
        return await receipt_service.verify(receipt_id)
    except ProxyError as exc:
        raise _bazar_http(exc) from exc


__all__ = ["router", "receipts_router"]
