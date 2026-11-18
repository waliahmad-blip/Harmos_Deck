# -*- coding: utf-8 -*-
"""
Harmos Proxy Plane Models — herald machine keys + sealed proxy receipts
========================================================================
USPTO Patent Application #63/915,788

Phase 23 — Drops 8/9: the public OpenAI-compatible proxy. Two tables:

    proxy_api_keys   — the herald's machine identity (hmk_ keys)
    proxy_receipts   — one sealed receipt per proxied call, hash-chained

Key doctrine (mirrors the OTP code doctrine — never persist the secret):
    The raw key (``hmk_<urlsafe>``) is shown to the herald EXACTLY ONCE
    at mint time. The row stores only its SHA-512 digest plus an 8-char
    display prefix. Losing the key means minting a new one; there is no
    recovery path because there is nothing stored to recover.

Receipt doctrine (the reason the proxy exists):
    Every proxied completion — approved, refused by the firewall, or
    failed upstream — produces ONE receipt row. Receipts are hash-chained
    (``prev_hash`` → the previous row's ``receipt_hash``) and signed with
    the gateway's PQC signer via ExecutionReceipt. The chain makes the
    proxy's history tamper-evident: delete or rewrite a row and every
    later root stops verifying. ``GET /v1/receipts/{id}/verify`` is
    public — anyone holding a receipt id can re-verify it against the
    stored fields without a token, because proof that needs permission
    is not proof.

Derived-state lock (same as the notification outbox):
    The receipts table is a LEDGER, not a cache — rows are written once
    and never updated. There is no UPDATE path in the service; a wrong
    row is refuted by a later row, never edited.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy import Boolean, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from harmos.database import Base
from harmos.models.bazar import new_public_id, utc_now


class HeraldApiKeyModel(Base):
    """One herald's machine key for the public proxy.

    The key authenticates machine traffic ONLY — it can call the proxy
    and read its own receipts. It cannot touch the bazar (deals, court,
    vouches stay behind the herald session bearer): a leaked hmk_ key
    buys an attacker inference calls on the owner's dime, not their
    marketplace. Revocation is one flip of ``is_active``.
    """

    __tablename__ = "proxy_api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True,
                                    autoincrement=True)
    key_id: Mapped[str] = mapped_column(
        String(40), unique=True, default=lambda: new_public_id("key"))

    # ── Ownership ─────────────────────────────────────────────────────
    herald_id: Mapped[str] = mapped_column(String(32), index=True)

    # ── The secret, digested ──────────────────────────────────────────
    # SHA-512 of the raw `hmk_…` key. Unique because collisions would be
    # a broken hash, not a design choice.
    key_sha256: Mapped[str] = mapped_column(String(128), unique=True,
                                            index=True)
    # Display prefix — "hmk_ab12cd34" — so the herald can tell keys apart
    # without the secret ever being recoverable.
    key_prefix: Mapped[str] = mapped_column(String(16))

    # ── Human bookkeeping ─────────────────────────────────────────────
    label: Mapped[str] = mapped_column(String(80), default="default")

    # ── Lifecycle ─────────────────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(Boolean, default=True,
                                            index=True)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    revoked_at: Mapped[Optional[float]] = mapped_column(Float,
                                                        nullable=True)
    last_used_at: Mapped[Optional[float]] = mapped_column(Float,
                                                          nullable=True)

    # ── Usage counters (rendering convenience; the receipts are the
    #    source of truth and can always rebuild these) ──────────────────
    calls_total: Mapped[int] = mapped_column(Integer, default=0)
    tokens_total: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        Index("ix_proxy_keys_herald_active", "herald_id", "is_active"),
    )

    def to_dict(self) -> Dict[str, Any]:
        """Public shape — NEVER carries the digest or any key material."""
        return {
            "key_id": self.key_id,
            "herald_id": self.herald_id,
            "key_prefix": self.key_prefix,
            "label": self.label,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "revoked_at": self.revoked_at,
            "last_used_at": self.last_used_at,
            "calls_total": self.calls_total,
            "tokens_total": self.tokens_total,
        }


class ProxyReceiptModel(Base):
    """One sealed receipt for one proxied call.

    Fields mirror ExecutionReceipt.to_dict() exactly, plus the proxy
    context (herald, key, model, provider, token/cost metering) and the
    hash-chain link (``prev_hash`` → ``receipt_hash``). The row is
    immutable by doctrine: written once at call completion, read by the
    verify endpoint forever.
    """

    __tablename__ = "proxy_receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True,
                                    autoincrement=True)
    receipt_id: Mapped[str] = mapped_column(
        String(40), unique=True, default=lambda: new_public_id("rcpt"))

    # ── Caller context ────────────────────────────────────────────────
    herald_id: Mapped[str] = mapped_column(String(32), index=True)
    key_id: Mapped[str] = mapped_column(String(40), index=True)

    # ── The call ──────────────────────────────────────────────────────
    model_requested: Mapped[str] = mapped_column(String(80))
    model_served: Mapped[str] = mapped_column(String(80))
    provider: Mapped[str] = mapped_column(String(24))
    # approved | firewall_refused | upstream_error
    outcome: Mapped[str] = mapped_column(String(24), index=True)

    # ── The seal ──────────────────────────────────────────────────────
    # manifest_hash — SHA-512 of the canonical request (model + messages
    # + params). response_hash — SHA-512 of the served completion text
    # (empty string hashed for refusals/errors: the refusal IS the
    # response). merkle_root — sha512(manifest_hash | response_hash |
    # prev_hash): the chain link. receipt_hash — sha512 over the full
    # sealed row content; the NEXT row's prev_hash points here.
    manifest_hash: Mapped[str] = mapped_column(String(128))
    response_hash: Mapped[str] = mapped_column(String(128))
    merkle_root: Mapped[str] = mapped_column(String(128))
    prev_hash: Mapped[str] = mapped_column(String(128), default="")
    receipt_hash: Mapped[str] = mapped_column(String(128), unique=True)

    # ── The signature (ExecutionReceipt via the gateway PQC signer) ───
    nonce: Mapped[str] = mapped_column(String(32))
    signature: Mapped[str] = mapped_column(Text)
    public_key: Mapped[str] = mapped_column(Text)
    key_fingerprint: Mapped[str] = mapped_column(String(64), default="")
    signed_at: Mapped[str] = mapped_column(String(32))  # ISO-8601 Z

    # ── Metering ──────────────────────────────────────────────────────
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[float] = mapped_column(Float, default=utc_now,
                                              index=True)

    __table_args__ = (
        Index("ix_proxy_receipts_herald_created", "herald_id",
              "created_at"),
        Index("ix_proxy_receipts_key_created", "key_id", "created_at"),
    )

    def to_dict(self) -> Dict[str, Any]:
        """The full public receipt — everything needed to re-verify."""
        return {
            "receipt_id": self.receipt_id,
            "herald_id": self.herald_id,
            "key_id": self.key_id,
            "model_requested": self.model_requested,
            "model_served": self.model_served,
            "provider": self.provider,
            "outcome": self.outcome,
            "manifest_hash": self.manifest_hash,
            "response_hash": self.response_hash,
            "merkle_root": self.merkle_root,
            "prev_hash": self.prev_hash,
            "receipt_hash": self.receipt_hash,
            "nonce": self.nonce,
            "signature": self.signature,
            "public_key": self.public_key,
            "signed_at": self.signed_at,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "latency_ms": self.latency_ms,
            "cost_usd": self.cost_usd,
            "created_at": self.created_at,
        }


__all__ = ["HeraldApiKeyModel", "ProxyReceiptModel"]
