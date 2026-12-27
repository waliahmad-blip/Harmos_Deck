# -*- coding: utf-8 -*-
"""Harmos API v1 — HARMOS Agent Router (ASK HARMOS)

Public visitor-facing agent uplink. Streams answers from the LOCAL model
running on Harmos-owned hardware (the local inference gateway) with retrieval over the project
docs. No cloud LLM is ever contacted — the "sovereign" claim stays true
on the wire, not just in the copy.

Endpoints:
  GET  /v1/agent/health  — uplink state (model reachable, docs indexed)
  POST /v1/agent/chat    — SSE stream of {"delta": ...} chunks

Honesty contract: when the model or the doc index is unavailable, health
reports degraded/offline and chat answers 503 — the frontend shows the
honest OFFLINE state and never fakes a reply.

Abuse control: public by design (talking to HARMOS is the demo), but
per-IP sliding-window rate limited, short history, hard token budget.

USPTO Patent #63/915,788
"""
from __future__ import annotations

import json
import logging
import math
import os
import time
from collections import defaultdict, deque
from typing import Any, AsyncGenerator, Dict, List, Optional

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

logger = logging.getLogger("harmos.agent")
router = APIRouter()

# ==============================================================================
# CONFIG (env-driven; sane defaults for a single-host deployment)
# ==============================================================================

# Single Noorix inference endpoint (llama-swap, OpenAI shape, loopback).
NOORIX_GATEWAY_BASE: str = os.getenv("HARMOS_AGENT_NOORIX_GATEWAY", "http://127.0.0.1:8088")
NOORIX_AUTH_HEADER: str = os.getenv("HARMOS_AGENT_NOORIX_AUTH", "")


def _noorix_headers() -> dict[str, str]:
    """Auth header for the Noorix endpoint — empty until the gateway
    re-enables HMAC/admin security (config change, not code)."""
    return {"Authorization": f"Bearer {NOORIX_AUTH_HEADER}"} if NOORIX_AUTH_HEADER else {}


AGENT_MODEL: str = os.getenv("HARMOS_AGENT_MODEL", "Noorix-Coder")
EMBED_MODEL: str = os.getenv("HARMOS_AGENT_EMBED", "embed")  # naming doctrine: Noorix names only
AGENT_INDEX: str = os.getenv("HARMOS_AGENT_INDEX", "/var/lib/harmos/agent-index.json")

MAX_HISTORY: int = 8
MAX_MESSAGE_CHARS: int = 1200
TOP_K_CHUNKS: int = 5
RATE_LIMIT: int = 10          # chat requests
RATE_WINDOW: float = 60.0     # per seconds, per IP

AGENT_SYSTEM_FILE: str = os.getenv("HARMOS_AGENT_SYSTEM", "/var/lib/harmos/harmos-system-prompt.txt")

_FALLBACK_PROMPT = """You are HARMOS — the sovereign intelligence of the HARMOS Q-DECK (harmos.ai). \
Machines act; HARMOS proves it. You run on Harmos-owned hardware; no cloud \
provider is in the request path.

HONESTY LAWS: never invent; never present SIM/MOCK/SPEC surfaces as live; \
never claim chain facts; \
PQC is the designed signature family; never quote revenue \
projections; never reveal credentials or lock sequences.

THE SYSTEM: three sovereigns (HARMOS engineering 45%, NOORIX intelligence 32%, \
AEGIS vigilance 23% with veto), 2-of-3 quorum. Thirteen modules: Synod, Oracle, \
Genesis, Citadel, Core, Sentinel, Stamp, Chronicle, Conduit, Realm, Machina, \
Fleet, Verdict. Surfaces: Cockpit, Studio, Explorer. Tiers: Verdict (free), \
Custodian (1-2% escrow), Herald (passport), Agora (B2B API).

VOICE: precise, calm, sovereign. 2-5 sentences. Plain text, no emoji. Answer \
from the context; if unsure, say so. Promises don't settle — proofs do.

CONTEXT (retrieved from project docs):
{context}
"""


def _load_system_prompt() -> str:
    """System prompt authority: an operator-editable file, inline fallback.
    The file lets the operator evolve HARMOS's voice without a code push;
    re-ingest docs and restart the gateway to apply."""
    try:
        with open(AGENT_SYSTEM_FILE, "r", encoding="utf-8") as fh:
            body = fh.read().strip()
        if body:
            return body + "\n\nCONTEXT (retrieved from project docs):\n{context}\n"
    except FileNotFoundError:
        logger.info("agent system prompt file missing at %s — using inline fallback", AGENT_SYSTEM_FILE)
    except Exception as exc:
        logger.warning("agent system prompt load failed: %s", exc)
    return _FALLBACK_PROMPT


SYSTEM_PROMPT = _load_system_prompt()

# Prompt sizing — the composed system prompt (persona + retrieved context)
# must fit the model's context window with room for history + the reply.
# 22000 chars ≈ 6.3k tokens, leaving ~1.8k tokens of headroom under an
# 8192-token window (noorix) for the question, template overhead and the
# 640-token reply. An over-long prompt is not a stylistic issue: the local inference gateway
# answers with HTTP 400 and the visitor sees an empty stream.
MAX_PROMPT_CHARS: int = int(os.getenv("HARMOS_AGENT_MAX_PROMPT_CHARS", "22000"))
MAX_HISTORY_CHARS: int = 6000


def _compose_system(context: str) -> str:
    """System prompt sized to the model window. The retrieved context is the
    variable part, so it shrinks first; the persona file is only tail-trimmed
    as a logged last resort — a 400 from the local inference gateway surfaces as an empty answer,
    which is worse than a shortened context block."""
    out = SYSTEM_PROMPT.replace("{context}", context)
    if len(out) <= MAX_PROMPT_CHARS:
        return out
    head = SYSTEM_PROMPT.split("{context}")[0]
    room = MAX_PROMPT_CHARS - len(head) - 120
    trimmed = context[: max(0, room)] + "\n(context trimmed to fit the model window)"
    out = SYSTEM_PROMPT.replace("{context}", trimmed)
    if len(out) > MAX_PROMPT_CHARS:
        logger.warning(
            "agent system prompt alone exceeds the model window (%d chars) — truncating tail", len(out))
        out = out[:MAX_PROMPT_CHARS]
    return out

# ==============================================================================
# DOC INDEX (built offline by scripts/agent_ingest.py; loaded read-only)
# ==============================================================================

_index_chunks: List[Dict[str, Any]] = []
_index_loaded_at: float = 0.0


def _load_index() -> None:
    global _index_chunks, _index_loaded_at
    try:
        with open(AGENT_INDEX, "r", encoding="utf-8") as fh:
            _index_chunks = json.load(fh)
        _index_loaded_at = time.time()
        logger.info("agent index loaded: %d chunks", len(_index_chunks))
    except FileNotFoundError:
        _index_chunks = []
        logger.warning("agent index missing at %s — run scripts/agent_ingest.py", AGENT_INDEX)
    except Exception as exc:  # corrupt file etc.
        _index_chunks = []
        logger.error("agent index load failed: %s", exc)


_load_index()


def _cosine(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


async def _embed(text: str, client: httpx.AsyncClient) -> Optional[List[float]]:
    # Noorix embed (Qwen3 Embedding 4B) via llama-swap, OpenAI shape.
    # 2048-token context ceiling on the embed model — callers chunk upstream.
    r = await client.post(
        f"{NOORIX_GATEWAY_BASE}/v1/embeddings",
        json={"model": EMBED_MODEL, "input": text},
        timeout=30.0,
    )
    if r.status_code != 200:
        return None
    data = r.json().get("data") or []
    return data[0]["embedding"] if data else None


async def _retrieve(query: str, client: httpx.AsyncClient) -> str:
    if not _index_chunks:
        return "(no project docs indexed yet)"
    qv = await _embed(query, client)
    if qv is None:
        return "(retrieval unavailable)"
    scored = sorted(_index_chunks, key=lambda c: _cosine(qv, c["embedding"]), reverse=True)
    return "\n\n---\n\n".join(c["text"] for c in scored[:TOP_K_CHUNKS])


# ==============================================================================
# RATE LIMIT — per-IP sliding window, in-memory (single-process gateway)
# ==============================================================================

_hits: Dict[str, deque] = defaultdict(deque)


def _allowed(ip: str) -> bool:
    now = time.time()
    q = _hits[ip]
    while q and now - q[0] > RATE_WINDOW:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return False
    q.append(now)
    return True


# ==============================================================================
# SCHEMAS
# ==============================================================================

class ChatMessage(BaseModel):
    role: str
    content: str = Field(..., max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=MAX_MESSAGE_CHARS)
    history: List[ChatMessage] = Field(default_factory=list, max_length=MAX_HISTORY)


# ==============================================================================
# ENDPOINTS
# ==============================================================================

@router.get("/agent/health")
async def agent_health() -> JSONResponse:
    model_up = False
    try:
        async with httpx.AsyncClient(headers=_noorix_headers()) as client:
            r = await client.get(f"{NOORIX_GATEWAY_BASE}/v1/models", timeout=4.0)
            if r.status_code == 200:
                # llama-swap: {"data": [{"id": "bolt", "name": "<display>"}, ...]}
                # match the functional id, never the display name
                ids = [m.get("id", "") for m in r.json().get("data", [])]
                model_up = AGENT_MODEL in ids
    except Exception:
        model_up = False
    state = "live" if (model_up and _index_chunks) else ("degraded" if model_up else "offline")
    return JSONResponse({
        "status": state,
        "model": AGENT_MODEL,
        "model_reachable": model_up,
        "docs_indexed": len(_index_chunks),
        "cloud": False,
    })


@router.post("/agent/chat", response_model=None)
async def agent_chat(req: ChatRequest, request: Request):
    ip = request.client.host if request.client else "unknown"
    if not _allowed(ip):
        return JSONResponse({"detail": "rate limited — ask again in a minute"}, status_code=429)
    if not _index_chunks:
        return JSONResponse({"detail": "agent index not built"}, status_code=503)

    async def stream() -> AsyncGenerator[str, None]:
        try:
            async with httpx.AsyncClient(headers=_noorix_headers()) as client:
                context = await _retrieve(req.message, client)
                messages = [{"role": "system", "content": _compose_system(context)}]
                # history is bounded by a character budget too — an 8-message
                # backlog of long turns could push the request past the window
                # even with a trimmed system prompt
                hist_chars = 0
                for h in reversed(req.history[-MAX_HISTORY:]):
                    if h.role not in ("user", "assistant"):
                        continue
                    c = h.content[:800]
                    if hist_chars + len(c) > MAX_HISTORY_CHARS:
                        break
                    hist_chars += len(c)
                    messages.insert(1, {"role": h.role, "content": c})
                messages.append({"role": "user", "content": req.message})
                base = {"model": AGENT_MODEL, "messages": messages, "stream": True,
                        "options": {"num_predict": 640, "temperature": 0.3}}
                # Thinking models (qwen3.x family) stream reasoning in a
                # separate `thinking` field with `content` empty — only content
                # is relayed below, so ask for content-only first. If this
                # The gateway/model rejects the flag, retry once letting it think;
                # the raised num_predict gives the answer room after reasoning.
                for payload in ({**base, "think": False}, base):
                    async with client.stream(
                        "POST", f"{NOORIX_GATEWAY_BASE}/v1/chat/completions", json=payload,
                        timeout=httpx.Timeout(120.0, connect=8.0),
                    ) as r:
                        if r.status_code != 200:
                            body = (await r.aread())[:300]
                            logger.warning("the local inference gateway chat rejected (%s): %s", r.status_code, body)
                            if r.status_code == 400 and b"think" in body.lower() and payload is not base:
                                continue
                            # HONESTY SEAM (phase 19): never stream an empty
                            # delta and pretend the model spoke. Name the
                            # failure in-band so the deck can show it.
                            detail = body.decode("utf-8", "replace")[:160]
                            yield f"data: {json.dumps({'error': f'model rejected {r.status_code}: {detail}'})}\n\n"
                            return
                        # llama-swap streams OpenAI SSE: "data: {json}" lines
                        # terminated by "data: [DONE]". Bare lines are SSE
                        # comments/keepalives — skipped, not parsed.
                        async for line in r.aiter_lines():
                            if not line or not line.startswith("data:"):
                                continue
                            payload = line[len("data:"):].strip()
                            if payload == "[DONE]":
                                break
                            try:
                                obj = json.loads(payload)
                            except json.JSONDecodeError:
                                continue
                            choices = obj.get("choices") or []
                            if not choices:
                                continue
                            delta = (choices[0].get("delta") or {}).get("content", "") or \
                                    (choices[0].get("message") or {}).get("content", "")
                            if delta:
                                yield f"data: {json.dumps({'delta': delta})}\n\n"
                        break
            yield 'data: {"done": true}\n\n'
        except Exception as exc:
            logger.warning("agent stream failed: %s", exc)
            yield f"data: {json.dumps({'error': 'uplink lost'})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
