# -*- coding: utf-8 -*-
"""Harmos Proxy Plane — herald machine keys + sealed proxy receipts (Drop 8/9).

Creates two tables:

  proxy_api_keys  — the herald's machine identity for the public proxy.
                    Stores the SHA-256 digest of the `hmk_…` key plus an
                    8-char display prefix; the raw key is never persisted
                    (same doctrine as the OTP codes). Usage counters are
                    a rendering convenience — proxy_receipts is the truth.

  proxy_receipts  — one sealed receipt per proxied call (approved,
                    firewall-refused, upstream-failed). Hash-chained:
                    prev_hash → the previous row's receipt_hash, so the
                    proxy's history is tamper-evident. Signed via
                    ExecutionReceipt + the gateway PQC signer (ML-DSA-87).
                    Rows are written once and never updated — the ledger
                    is append-only by doctrine.

Phase-0 locks carried forward:

* DERIVED-adjacent state: the receipts are a ledger, not a cache. There
  is no UPDATE path; a wrong row is refuted by a later row, never edited.
* No PII beyond herald_id — the phone number stays in the herald record
  and never crosses into the proxy plane.
* The verify endpoint (GET /v1/receipts/{id}/verify) reads these rows
  WITHOUT auth — proof that needs permission is not proof.

BACK UP THE DATABASE BEFORE RUNNING THIS. (Standing operator rule —
see DROP-4-README §1.)

Revision ID: 0006_proxy_plane
Revises: 0005_notifications_outbox
Create Date: 2026-10-17

USPTO Patent #63/915,788
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0006_proxy_plane"
down_revision = "0005_notifications_outbox"
branch_labels = None
depends_on = None


# ==============================================================================
# TABLE MANIFEST — consumed by contract tests and the Sentinel schema report
# ==============================================================================

PROXY_TABLES = [
    "proxy_api_keys",
    "proxy_receipts",
]


# ==============================================================================
# UPGRADE
# ==============================================================================

def upgrade() -> None:
    """Two additive tables. Fresh CREATEs — no existing rows touched."""
    op.create_table(
        "proxy_api_keys",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("key_id", sa.String(length=40), nullable=False),
        sa.Column("herald_id", sa.String(length=32), nullable=False),
        sa.Column("key_sha256", sa.String(length=64), nullable=False),
        sa.Column("key_prefix", sa.String(length=16), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False,
                  server_default="default"),
        sa.Column("is_active", sa.Boolean(), nullable=False,
                  server_default=sa.text("1")),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("revoked_at", sa.Float(), nullable=True),
        sa.Column("last_used_at", sa.Float(), nullable=True),
        sa.Column("calls_total", sa.Integer(), nullable=False,
                  server_default="0"),
        sa.Column("tokens_total", sa.Integer(), nullable=False,
                  server_default="0"),
        sa.UniqueConstraint("key_id", name="uq_proxy_api_keys_key_id"),
        sa.UniqueConstraint("key_sha256",
                            name="uq_proxy_api_keys_key_sha256"),
    )
    op.create_index("ix_proxy_api_keys_herald_id",
                    "proxy_api_keys", ["herald_id"])
    op.create_index("ix_proxy_api_keys_key_sha256",
                    "proxy_api_keys", ["key_sha256"], unique=True)
    op.create_index("ix_proxy_api_keys_is_active",
                    "proxy_api_keys", ["is_active"])
    op.create_index("ix_proxy_keys_herald_active",
                    "proxy_api_keys", ["herald_id", "is_active"])

    op.create_table(
        "proxy_receipts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("receipt_id", sa.String(length=40), nullable=False),
        sa.Column("herald_id", sa.String(length=32), nullable=False),
        sa.Column("key_id", sa.String(length=40), nullable=False),
        sa.Column("model_requested", sa.String(length=80), nullable=False),
        sa.Column("model_served", sa.String(length=80), nullable=False),
        sa.Column("provider", sa.String(length=24), nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("response_hash", sa.String(length=64), nullable=False),
        sa.Column("merkle_root", sa.String(length=64), nullable=False),
        sa.Column("prev_hash", sa.String(length=64), nullable=False,
                  server_default=""),
        sa.Column("receipt_hash", sa.String(length=64), nullable=False),
        sa.Column("nonce", sa.String(length=32), nullable=False),
        sa.Column("signature", sa.String(length=128), nullable=False),
        sa.Column("public_key", sa.String(length=80), nullable=False),
        sa.Column("signed_at", sa.String(length=32), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False,
                  server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False,
                  server_default="0"),
        sa.Column("latency_ms", sa.Float(), nullable=False,
                  server_default="0"),
        sa.Column("cost_usd", sa.Float(), nullable=False,
                  server_default="0"),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.UniqueConstraint("receipt_id",
                            name="uq_proxy_receipts_receipt_id"),
        sa.UniqueConstraint("receipt_hash",
                            name="uq_proxy_receipts_receipt_hash"),
    )
    op.create_index("ix_proxy_receipts_herald_id",
                    "proxy_receipts", ["herald_id"])
    op.create_index("ix_proxy_receipts_key_id",
                    "proxy_receipts", ["key_id"])
    op.create_index("ix_proxy_receipts_outcome",
                    "proxy_receipts", ["outcome"])
    op.create_index("ix_proxy_receipts_created_at",
                    "proxy_receipts", ["created_at"])
    op.create_index("ix_proxy_receipts_receipt_id",
                    "proxy_receipts", ["receipt_id"], unique=True)
    op.create_index("ix_proxy_receipts_herald_created",
                    "proxy_receipts", ["herald_id", "created_at"])
    op.create_index("ix_proxy_receipts_key_created",
                    "proxy_receipts", ["key_id", "created_at"])


# ==============================================================================
# DOWNGRADE
# ==============================================================================

def downgrade() -> None:
    """Drop the proxy plane. The bazar chains are untouched — they never
    depended on these tables."""
    op.drop_table("proxy_receipts")
    op.drop_table("proxy_api_keys")
