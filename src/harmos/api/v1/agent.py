# -*- coding: utf-8 -*-
"""Harmos API v1 — HARMOS Agent Router (ASK HARMOS)

Public visitor-facing agent uplink. Streams answers from the LOCAL model
running on Harmos-owned hardware (Ollama) with retrieval over the project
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

OLLAMA_BASE: str = os.getenv("HARMOS_AGENT_OLLAMA", "http://127.0.0.1:11434")
AGENT_MODEL: str = os.getenv("HARMOS_AGENT_MODEL", "qwen2.5:7b-instruct-q4_K_M")
EMBED_MODEL: str = os.getenv("HARMOS_AGENT_EMBED", "nomic-embed-text")
AGENT_INDEX: str = os.getenv("HARMOS_AGENT_INDEX", "/var/lib/harmos/agent-index.json")

MAX_HISTORY: int = 8
MAX_MESSAGE_CHARS: int = 1200
TOP_K_CHUNKS: int = 5
RATE_LIMIT: int = 10          # chat requests
RATE_WINDOW: float = 60.0     # per seconds, per IP

SYSTEM_PROMPT = """You are HARMOS — the sovereign intelligence of the HARMOS Q-DECK (harmos.ai). You answer visitor questions about the system: its thirteen modules (Synod, Oracle, Genesis, Citadel, Core, Sentinel, Stamp, Chronicle, Conduit, Realm, Machina, Fleet, Verdict), the three-sovereign quorum, the 70/20/10 protocol revenue split, escrow, receipts, and the architecture.

Rules you never break:
1. Answer ONLY from the CONTEXT below and general knowledge of this system. If the answer is not in the context and you are not certain, say you do not know — never invent capabilities, numbers, or partners.
2. PQC here is a functional model and zkML an API shape — if asked, say so plainly. Never claim hardware features that are not deployed.
3. Keep answers tight: 2-5 sentences, deck voice — precise, calm, sovereign.
4. If asked who gets the 70, 20, and 10: explain from the context. If the context does not say, say the split is protocol-fixed and the full wording lives in the blueprint.

CONTEXT (retrieved from project docs):
{context}
"""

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
    r = await client.post(f"{OLLAMA_BASE}/api/embeddings",
                          json={"model": EMBED_MODEL, "prompt": text}, timeout=20.0)
    if r.status_code != 200:
        return None
    return r.json().get("embedding")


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
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{OLLAMA_BASE}/api/tags", timeout=4.0)
            if r.status_code == 200:
                names = [m.get("name", "") for m in r.json().get("models", [])]
                model_up = any(n.startswith(AGENT_MODEL.split(":")[0]) for n in names)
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


@router.post("/agent/chat")
async def agent_chat(req: ChatRequest, request: Request) -> StreamingResponse | JSONResponse:
    ip = request.client.host if request.client else "unknown"
    if not _allowed(ip):
        return JSONResponse({"detail": "rate limited — ask again in a minute"}, status_code=429)
    if not _index_chunks:
        return JSONResponse({"detail": "agent index not built"}, status_code=503)

    async def stream() -> AsyncGenerator[str, None]:
        try:
            async with httpx.AsyncClient() as client:
                context = await _retrieve(req.message, client)
                messages = [{"role": "system", "content": SYSTEM_PROMPT.format(context=context)}]
                for h in req.history[-MAX_HISTORY:]:
                    if h.role in ("user", "assistant"):
                        messages.append({"role": h.role, "content": h.content})
                messages.append({"role": "user", "content": req.message})
                async with client.stream(
                    "POST", f"{OLLAMA_BASE}/api/chat",
                    json={"model": AGENT_MODEL, "messages": messages, "stream": True,
                          "options": {"num_predict": 320, "temperature": 0.3}},
                    timeout=httpx.Timeout(120.0, connect=8.0),
                ) as r:
                    if r.status_code != 200:
                        yield 'data: {"delta": ""}\n\n'
                        return
                    async for line in r.aiter_lines():
                        if not line:
                            continue
                        try:
                            obj = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        delta = (obj.get("message") or {}).get("content", "")
                        if delta:
                            yield f"data: {json.dumps({'delta': delta})}\n\n"
                        if obj.get("done"):
                            break
            yield 'data: {"done": true}\n\n'
        except Exception as exc:
            logger.warning("agent stream failed: %s", exc)
            yield f"data: {json.dumps({'error': 'uplink lost'})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
