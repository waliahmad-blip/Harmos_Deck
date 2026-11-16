"""Public proxy to the presenter (voice and answers).

The presenter binds loopback only. These three routes are the only way in:
ask, speak, transcribe. They are public on purpose (D-V1 (a)); the guards are
a per-IP rate limit, a body-size cap, and a loopback-only target URL.
"""

import time
from collections import defaultdict, deque
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from harmos.config import settings

router = APIRouter()

RATE_LIMIT = 30
RATE_WINDOW = 60.0
MAX_BODY_BYTES = 15 * 1024 * 1024
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})

_hits: dict[str, deque] = defaultdict(deque)


def _allowed(ip: str) -> bool:
    now = time.monotonic()
    q = _hits[ip]
    while q and now - q[0] > RATE_WINDOW:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return False
    q.append(now)
    return True


def _presenter_base() -> str:
    url = (settings.PRESENTER_URL or "").rstrip("/")
    if not url:
        raise HTTPException(status_code=503, detail="presenter not configured")
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS:
        raise HTTPException(status_code=503, detail="presenter URL must be loopback http")
    return url


async def _bounded_body(request: Request) -> bytes:
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="request body exceeds the 15 MiB limit")
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_BODY_BYTES:
            raise HTTPException(status_code=413, detail="request body exceeds the 15 MiB limit")
        chunks.append(chunk)
    return b"".join(chunks)


async def _forward(request: Request, route: str, timeout: float) -> JSONResponse:
    base = _presenter_base()
    ip = request.client.host if request.client else "unknown"
    if not _allowed(ip):
        return JSONResponse({"detail": "rate limited - ask again in a minute"}, status_code=429)
    raw = await _bounded_body(request)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            reply = await client.post(f"{base}/{route}", content=raw,
                                      headers={"Content-Type": "application/json"})
    except httpx.HTTPError:
        return JSONResponse({"detail": "presenter unreachable"}, status_code=503)
    return _passthrough(reply)


def _passthrough(reply: httpx.Response) -> JSONResponse:
    try:
        payload = reply.json()
    except ValueError:
        return JSONResponse({"detail": "presenter returned a non-JSON reply"}, status_code=502)
    return JSONResponse(payload, status_code=reply.status_code)


@router.post("/presenter/ask", response_model=None)
async def presenter_ask(request: Request):
    return await _forward(request, "ask", timeout=120.0)


@router.post("/presenter/speak", response_model=None)
async def presenter_speak(request: Request):
    return await _forward(request, "speak", timeout=60.0)


@router.post("/presenter/transcribe", response_model=None)
async def presenter_transcribe(request: Request):
    return await _forward(request, "transcribe", timeout=60.0)


@router.get("/presenter/health", response_model=None)
async def presenter_health():
    base = _presenter_base()
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            reply = await client.get(f"{base}/health")
    except httpx.HTTPError:
        return JSONResponse({"detail": "presenter unreachable"}, status_code=503)
    return _passthrough(reply)
