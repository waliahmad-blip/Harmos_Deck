# -*- coding: utf-8 -*-
"""Harmos AI Sovereign Verification Gateway — Production App Factory
Slim entrypoint: middleware, router mounting, lifespan management.
USPTO Patent #63/915,788
"""
from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from harmos.config import settings
from harmos.database import Base, get_async_engine, get_sync_engine
from harmos.api.v1.router import api_router

WEB_DIR = Path(__file__).resolve().parent.parent.parent.parent.parent / "harmos-frontend" / "public"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables (dev mode; use Alembic in production)
    if settings.ENV == "development":
        async with get_async_engine().begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    yield
    await get_async_engine().dispose()


app = FastAPI(
    title="Harmos AI — Sovereign Verification Gateway",
    description="Zero-Trust Execution Verification & Post-Quantum Receipt Gateway for Autonomous AI Agents (USPTO #63/915,788)",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ─────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Telemetry Middleware ─────────────────────────────────
@app.middleware("http")
async def telemetry_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-ID", f"trc_{uuid.uuid4().hex[:12]}")
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Trace-ID"] = trace_id
    response.headers["X-Response-Time-Ms"] = f"{(time.perf_counter() - start) * 1000:.2f}"
    return response


# ── Prometheus Metrics ───────────────────────────────────
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


# ── Mount API Router ─────────────────────────────────────
app.include_router(api_router)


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