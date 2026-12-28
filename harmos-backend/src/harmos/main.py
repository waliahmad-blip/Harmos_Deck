# -*- coding: utf-8 -*-
"""Harmos AI Sovereign Verification Gateway — Production App Factory
Slim entrypoint: middleware, router mounting, lifespan management.
USPTO Patent #63/915,788
"""
from __future__ import annotations

import sqlite3
import structlog
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from harmos.lib.seal.exceptions import SignerUnavailableError
from harmos.config import settings
from harmos.database import Base, get_async_engine, get_sync_engine
from harmos.api.v1.router import api_router
from harmos.default_deny import default_deny
from fastapi import Depends as _DefaultDenyDepends
from harmos.api.v1.verify import router as verify_router
from harmos.middleware import limiter
from harmos.middleware_security import SecurityHeadersMiddleware
from harmos.services.identity_service import identity_store

log = structlog.get_logger()


def _log_genesis() -> None:
    """Boot-time master fingerprint. A missing row must not stop the gateway.

    Reads through the ORM model, not raw SQL, so a column rename breaks at
    import rather than at boot. The sync engine is used because this runs
    before the async engine is guaranteed to be up, and the function's whole
    job is one read and one log line.
    """
    try:
        from sqlalchemy import select
        from harmos.database import get_sync_engine
        from harmos.models.core import GenesisEpochModel

        with get_sync_engine().connect() as conn:
            row = conn.execute(
                select(GenesisEpochModel.fingerprint, GenesisEpochModel.algorithm)
                .where(GenesisEpochModel.epoch == 0)
            ).first()
    except Exception as exc:
        log.warning("harmos.genesis.unreadable", error=type(exc).__name__)
        return
    if row:
        log.info("harmos.genesis.epoch0", fingerprint=row[0], algorithm=row[1])

WEB_DIR = Path(__file__).resolve().parent.parent.parent.parent.parent / "harmos-frontend" / "public"


@asynccontextmanager
async def lifespan(app: FastAPI) -> None:
    # Refuse to start with a DEV-class key in the production environment (decision A10).
    from harmos.lib.key_class import enforce_at_startup
    enforce_at_startup()
    # G3: the gateway does not start without a verified, fresh, signed
    # revocation bundle. Missing env/file/signature/expiry refuses here,
    # loudly — there is no silent no-list mode in a running server.
    from harmos.lib.revocation_store import load_from_env as load_revocation
    load_revocation()
    # Initialize database tables (dev mode; use Alembic in production)
    if settings.ENV == "development":
        async with get_async_engine().begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    # Phase 4 Track A — hydrate the identity plane (users/sessions/API keys)
    # from the database, then make sure the seeded admin account is durable.
    await identity_store.hydrate()
    # Genesis signer FIRST. ChainWriter._resolve_signer refuses to seal
    # without an ACTIVE delegated signer matching HARMOS_BAZAR_SIGNER_SEED,
    # and ensure_admin seals the admin row. Signer, then admin, then realm.
    import logging as _logging
    _seed_log = _logging.getLogger("harmos.genesis.seed")
    from harmos.database import AsyncSessionLocal
    from harmos.services.genesis_seed import (
        ensure_genesis_signer, seed_genesis_realm,
    )
    try:
        async with AsyncSessionLocal() as _signer_db:
            await ensure_genesis_signer(_signer_db)
    except Exception as _exc:  # noqa: BLE001
        _seed_log.critical(
            "genesis signer seed failed: %s: %s", type(_exc).__name__, _exc)

    from harmos.api.v1.auth import ADMIN_EMAIL
    await identity_store.ensure_admin(ADMIN_EMAIL)

    # Genesis realm SECOND. A fresh database has no realm, so every route
    # that defaults to GENESIS_REALM_ID has nothing to point at. Idempotent:
    # an existing realm is left untouched.
    try:
        async with AsyncSessionLocal() as _seed_db:
            await seed_genesis_realm(_seed_db)
    except Exception as _exc:  # noqa: BLE001
        _seed_log.critical(
            "genesis realm seed failed: %s: %s", type(_exc).__name__, _exc)
    _log_genesis()
    from harmos.api.v1.waitlist import hydrate_waitlist_from_db
    await hydrate_waitlist_from_db()

    from harmos.services.bazar_engine import bazar_engine   # DROP 3
    await bazar_engine.start()                              # DROP 3
    yield
    await bazar_engine.stop()                               # DROP 3
    await get_async_engine().dispose()


app = FastAPI(
    dependencies=[_DefaultDenyDepends(default_deny)],
    title="Harmos AI — Sovereign Verification Gateway",
    description="Zero-Trust Execution Verification & Post-Quantum Receipt Gateway for Autonomous AI Agents (USPTO #63/915,788)",
    version="2.0.0",
    lifespan=lifespan,
    # The API blueprint is a development convenience, not a public
    # document: outside development the schema, docs and redoc go dark.
    # ENV=development brings them back — env is the switch, never a
    # code change; same doctrine as every other seam.
    docs_url="/docs" if settings.ENV == "development" else None,
    redoc_url="/redoc" if settings.ENV == "development" else None,
    openapi_url="/openapi.json" if settings.ENV == "development" else None,
)


@app.middleware("http")
async def tenant_middleware(request, call_next):
    """Resolve tenant_id from JWT and set on request.state for rate limiting.

    Runs before route handlers. Falls back to None for anonymous requests
    (rate limiter uses IP in that case).
    """
    tenant_id = None
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        try:
            from harmos.deps import decode_token
            payload = decode_token(auth[7:])
            if payload:
                tenant_id = payload.get("sub")
        except Exception:
            pass
    request.state.tenant_id = tenant_id
    return await call_next(request)



# Strip HTTPBearer from genuinely public operations. FastAPI emits the
# scheme because default-deny lives on the app. Route-level
# openapi_extra={"security": []} does not override a parent-level
# dependency — it only appends to the operation. This override reads
# PUBLIC_ROUTES (the single source of truth for default-deny exemptions)
# and clears security on each matching path.
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi
    from harmos.default_deny import PUBLIC_ROUTES

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    for method, template in PUBLIC_ROUTES:
        for candidate in (template, f"/v1{template}"):
            op = schema.get("paths", {}).get(candidate, {}).get(method.lower())
            if op is not None:
                op["security"] = []
    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi


# ── CORS ─────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Retry-After", "X-Request-Id", "Content-Type"],
)

# ── Telemetry Middleware ─────────────────────────────────


@app.exception_handler(SignerUnavailableError)
async def signer_unavailable_handler(request, exc):
    """Seal signer down — 503, retryable. Fail-closed doctrine.

    SealPayloadError and UnsealedMutationError stay 500 (programmer
    errors, not retryable). Only SignerUnavailableError maps here.
    """
    retry_after = 30
    return JSONResponse(
        status_code=503,
        content={
            "detail": "seal signer unavailable — retry",
            "error": "signer_unavailable",
            "retry_after_s": retry_after,
        },
        headers={"Retry-After": str(retry_after)},
    )
@app.middleware("http")
async def telemetry_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-ID", f"trc_{uuid.uuid4().hex[:12]}")
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Trace-ID"] = trace_id
    response.headers["X-Response-Time-Ms"] = f"{(time.perf_counter() - start) * 1000:.2f}"
    return response


# ── Rate Limiting (slowapi) ──────────────────────────────
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
# Security headers, added last so they are the outermost middleware.
app.add_middleware(SecurityHeadersMiddleware)


# ── Prometheus Metrics ───────────────────────────────────
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


# ── Mount API Router ─────────────────────────────────────
app.include_router(api_router)
# Router #22 mounts OUTSIDE the api_router assembly, per EDIT(28) "register
# verify router" (D32). Do not move it into api_router: that changes mount
# topology and is recorded as deliberate in D32 item 4.
app.include_router(verify_router, prefix="/v1")


# ── Health Check ─────────────────────────────────────────
@app.get("/healthz", tags=["System"])
async def healthz():
    return {
        "status": "HEALTHY",
        "version": "2.0.0",
        "patent": "USPTO #63/915,788",
        "auth_enforced": True,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


@app.get("/api", tags=["System"])
@app.get("/api/info", tags=["System"])
async def api_info():
    return {
        "system": "Harmos AI Sovereign Verification Gateway",
        "version": "EXEC-2026-V2.0",
        "patent": "USPTO Application #63/915,788",
        "status": "OPERATIONAL",
        "architecture_board": "Harmos AI Architecture Consortium",
    }


# ── Entrypoint ───────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "harmos.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.ENV == "development",
    )