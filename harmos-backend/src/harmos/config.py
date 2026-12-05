# -*- coding: utf-8 -*-
"""Harmos Configuration — Pydantic Settings with environment variable loading.
USPTO Patent #63/915,788
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent

# .env is a file, not an environment. Modules that read os.getenv directly
# (the seal writer, the verify plane) would otherwise never see it.
# override=False keeps real environment variables authoritative.
from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Environment ──────────────────────────────────────
    ENV: Literal["development", "staging", "production"] = "development"
    ADMIN_PASSWORD_HASH: str = ""  # bcrypt hash, loaded from .env; never in source
    # Dead man's switch reconfiguration secret. Env only, never in source.
    # Empty means reconfiguration is refused outright (fail closed).
    HARMOS_DMS_CONFIG_SECRET: str = ""
    GLYPH_HASH: str = ""  # argon2 hash of the sovereign glyph sequence; env-only, never in source
    DEBUG: bool = False
    LOG_LEVEL: Literal["debug", "info", "warning", "error"] = "info"

    # ── Server ───────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8002
    WORKERS: int = 4

    # ── Presenter (loopback only; empty = voice and answers off) ──
    PRESENTER_URL: str = ""

    # ── Database ─────────────────────────────────────────
    DATABASE_URL: str = ""  # empty = fail loudly; no unauthenticated localhost default
    DATABASE_URL_SYNC: str = "postgresql://harmos@localhost:5432/harmos"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_ECHO: bool = False

    # SQLite fallback for development
    USE_SQLITE: bool = False
    SQLITE_PATH: str = str(ROOT_DIR / "harmos.db")

    # ── Redis ────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_PREFIX: str = "harmos:"

    # ── Authentication ───────────────────────────────────
    SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_EXPIRE_DAYS: int = 30
    API_KEY_PREFIX: str = "hrm_"

    # ── Rate Limiting ────────────────────────────────────
    RATE_LIMIT_DEFAULT: str = "100/minute"
    RATE_LIMIT_EVALUATE: str = "30/minute"
    RATE_LIMIT_SYNOD: str = "10/minute"

    # ── LLM Providers ────────────────────────────────────
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_DEFAULT_MODEL: str = "claude-3-5-sonnet-20241022"
    ANTHROPIC_HAIKU_MODEL: str = "claude-3-5-haiku-20241022"
    OPENAI_API_KEY: str = ""
    # Local inference gateway (Part 4.1/4.3): no default, so an unset base
    # means the leg is absent rather than silently pointing elsewhere.
    HARMOS_INFERENCE_BASE: str = ""
    HARMOS_INFERENCE_KEY: str = ""
    HARMOS_INFERENCE_MODEL: str = ""

    # ── ASK consensus panel (ledger D158 §2, 2026-11-15) ──
    # Independent model legs called on every consequential ask (risk >= MEDIUM).
    # Models must be distinct from each other and from the primary answer's
    # model; list different families. Empty = no panel, consensus stays "".
    HARMOS_CONSENSUS_BASE: str = ""          # OpenAI-compatible /v1 root
    HARMOS_CONSENSUS_KEY: str = ""           # bearer, if the base needs one
    HARMOS_CONSENSUS_MODELS: str = ""        # comma-separated model ids
    HARMOS_CONSENSUS_TIMEOUT_S: float = 180.0
    # Adjudicator: a model from a family different from every leg. It rules
    # each panel answer against the primary as AGREE / PARTIAL / CONFLICT.
    HARMOS_CONSENSUS_JUDGE_MODEL: str = ""

    # ── ORACLE semantic retrieval (ledger D158 §6) ──
    # BGE-M3 embeddings and the bge-reranker-v2-m3 runtime, both loopback.
    ORACLE_EMBED_BASE: str = "http://127.0.0.1:8088"
    ORACLE_EMBED_MODEL: str = "embed"     # Noorix embed (Qwen3 Embedding 4B, 2560-dim measured 2026-12-03)
    ORACLE_EMBED_DIM: int = 2560
    # RETIRED 2026-12-03: no rerank route exists on llama-swap; cosine-via-embed
    # replaced it (oracle_semantic.rerank). Empty default means "use cosine".
    ORACLE_RERANK_BASE: str = ""
    ORACLE_RERANK_MODEL: str = "bge-reranker-v2-m3"
    ORACLE_RAG_STORE: str = str(ROOT_DIR / "oracle_rag.sqlite")
    OPENAI_DEFAULT_MODEL: str = "gpt-4o"

    # ── Phase 23: Public Proxy Plane (OpenAI-compatible) ──
    # Herald machine keys carry the `hmk_` prefix; the raw key is never
    # stored — SHA-256 only, exactly like the OTP codes.
    PROXY_KEY_PREFIX: str = "hmk_"
    # Per-key sliding-window rate limit for /v1/proxy/chat/completions.
    PROXY_RATE_PER_MIN: int = 60
    # Hard cap on requested max_tokens — the proxy never lets a
    # caller burn past this in one shot regardless of upstream.
    PROXY_MAX_TOKENS_CAP: int = 4096
    # noorix-gateway, local weights only. This is the ONLY permitted inference
    # route — not one leg of a cascade. There is no cloud fallback, even on
    # failure. Part 4.1: the URL is confirmed by the Founder, never invented.
    PROXY_LOCAL_URL: str = "http://172.28.0.1:8200/v1"
    PROXY_LOCAL_MODEL: str = "llama3.1:8b"
    # Upstream call timeout (seconds) per cascade leg.
    PROXY_UPSTREAM_TIMEOUT: float = 45.0
    # Offline queue: how long a queued inference request stays valid before it
    # is dropped, and the retry backoff once the local model answers again.
    OFFLINE_QUEUE_MAX_AGE_H: int = 24
    OFFLINE_RETRY_BACKOFF_S: int = 30


    # ── Fee Engine (70-20-10 Revenue Model) ──────────────
    FEE_ENGINE_ENABLED: bool = True
    PLATFORM_SLASHING_PCT: float = 10.0       # 10% of SLA slashing → Harmos
    EXCHANGE_COMMISSION_BPS: int = 50          # 0.50% per matched trade
    CHANNEL_OPENING_FEE_USD: float = 0.50      # Per state channel
    TWIN_REGISTRATION_FEE_USD: float = 5.00    # Per digital twin
    ESCROW_CONTRACT_FEE_USD: float = 10.00     # Per escrow contract
    CROSS_BORDER_FEE_USD: float = 25.00        # Per customs manifest
    PASSPORT_ISSUANCE_FEE_USD: float = 10.00   # Per agent passport

    # ── Plans (70% Core Revenue) ────────────────────────
    PLANS: dict = {
        "free":      {"credits": 50,     "price_usd": 0,      "overage_allowed": False},
        "team":      {"credits": 2500,   "price_usd": 499,    "overage_allowed": True},
        "business":  {"credits": 15000,  "price_usd": 2499,   "overage_allowed": True},
        "enterprise": {"credits": None,  "price_usd": None,   "overage_allowed": True},
        "sovereign":  {"credits": None,  "price_usd": None,   "overage_allowed": True},
    }

    # ── Credit Costs ─────────────────────────────────────
    CREDIT_COSTS: dict = {
        "conclave_evaluate":    1,
        "synod_deliberate":     3,
        "twin_register":        10,
        "escrow_create":        25,
        "cross_border_manifest": 50,
        "cross_chain_anchor":   100,
        "passport_register":    20,
        "channel_open":         15,
        "certify_agent":        30,
    }

    # ── CORS ─────────────────────────────────────────────
    # Track D hardening: locked allowlist for the public deck.
    # Override with a JSON list via the CORS_ORIGINS env var
    # if a new operator origin ever ships.
    CORS_ORIGINS: list[str] = [
        "https://harmos.ai",
        "https://www.harmos.ai",
        "https://shiny-chaja-d1a05a.netlify.app",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]

    # ── Track D: registration hardening ─────────────────
    # Self-service signup plan selection. False in production:
    # every public registration lands on the free tier and plan
    # upgrades become an admin/billing action. Tests and local
    # dev set ALLOW_PLAN_SELF_SELECT=1 to keep legacy behavior.
    ALLOW_PLAN_SELF_SELECT: bool = False

    # ── Signing ──────────────────────────────────────────
    # Bridge for the seal writer, which reads the environment
    # directly. Empty means every sealed write fails closed.
    HARMOS_BAZAR_SIGNER_SEED: str = ""
    # Synod pipeline signs at import; without this the app cannot boot.
    HARMOS_PQC_PRIVATE_KEY: str = ""

    # Cloudflare R2 — photo/media storage (PL4). Secrets in .env.
    R2_ACCOUNT_ID: str = ""
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_BUCKET_NAME: str = "harmos-photos"
    R2_ENDPOINT: str = ""



settings = Settings()

if settings.HARMOS_BAZAR_SIGNER_SEED:
    pass
    os.environ.setdefault("HARMOS_BAZAR_SIGNER_SEED",
                          settings.HARMOS_BAZAR_SIGNER_SEED)
if settings.HARMOS_PQC_PRIVATE_KEY:
    os.environ.setdefault("HARMOS_PQC_PRIVATE_KEY",
                          settings.HARMOS_PQC_PRIVATE_KEY)