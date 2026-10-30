# -*- coding: utf-8 -*-
"""Harmos Bazar — notification outbox (Drop 6 schema).

Creates one table:

  bazar_notifications — one outbound signal to one herald about one
  sealed deal leaf. Status (pending/deferred/sent/failed/dropped),
  retry bookkeeping, the provider receipt (or {"echo": true} on the dev
  sender), and the herald-chain seal (prev_hash + content_hash) that
  makes the outbox tamper-evident — the deal chain proves what happened,
  this chain proves what the herald was told.

Phase-0 locks carried forward:

* The outbox is DERIVED state — it reads the deal chain, never writes
  it. A lost notification row costs a ping, not a fact.
* ``channel = "none"`` and the prefs gates are enforced by the
  dispatcher before a row ever reaches pending; DROPPED rows are kept
  as proof that silence was a decision.
* No PII beyond herald_id — the phone number is resolved at send time
  from the herald record and never stored on the row.

BACK UP THE DATABASE BEFORE RUNNING THIS. (Standing operator rule —
see DROP-4-README §1.)

Revision ID: 0005_notifications_outbox
Revises: 0004_member_verify_note
Create Date: 2026-10-16

USPTO Patent #63/915,788
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0005_notifications_outbox"
down_revision = "0004_member_verify_note"
branch_labels = None
depends_on = None


# ==============================================================================
# TABLE MANIFEST — consumed by contract tests and the Sentinel schema report
# ==============================================================================

OUTBOX_TABLES = [
    "bazar_notifications",
]


# ==============================================================================
# UPGRADE
# ==============================================================================

def upgrade() -> None:
    """One additive table. Fresh CREATE — no existing rows touched."""
    op.create_table(
        "bazar_notifications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("notification_id", sa.String(length=32), nullable=False),
        sa.Column("herald_id", sa.String(length=32), nullable=False),
        sa.Column("deal_id", sa.String(length=64), nullable=True),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("pref_key", sa.String(length=16), nullable=False,
                  server_default="deal_state"),
        sa.Column("channel", sa.String(length=16), nullable=False,
                  server_default="whatsapp"),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False,
                  server_default="pending"),
        sa.Column("deliver_at", sa.Float(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("receipt", sa.JSON(), nullable=True),
        sa.Column("prev_hash", sa.String(length=64), nullable=False,
                  server_default=""),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("sent_at", sa.Float(), nullable=True),
        sa.UniqueConstraint("notification_id",
                            name="uq_bazar_notifications_notification_id"),
    )
    op.create_index("ix_bazar_notifications_herald_id",
                    "bazar_notifications", ["herald_id"])
    op.create_index("ix_bazar_notifications_deal_id",
                    "bazar_notifications", ["deal_id"])
    op.create_index("ix_bazar_notifications_event_type",
                    "bazar_notifications", ["event_type"])
    op.create_index("ix_bazar_notifications_status",
                    "bazar_notifications", ["status"])
    op.create_index("ix_bazar_notifications_deliver_at",
                    "bazar_notifications", ["deliver_at"])
    op.create_index("ix_bazar_notifications_content_hash",
                    "bazar_notifications", ["content_hash"])
    op.create_index("ix_bazar_notifications_notification_id",
                    "bazar_notifications", ["notification_id"], unique=True)
    op.create_index("ix_bazar_notifications_herald_id_id",
                    "bazar_notifications", ["herald_id", "id"])
    op.create_index("ix_bazar_notifications_due",
                    "bazar_notifications", ["status", "deliver_at"])


# ==============================================================================
# DOWNGRADE
# ==============================================================================

def downgrade() -> None:
    """Drop the outbox. The deal chain is untouched — it never depended
    on this table."""
    op.drop_table("bazar_notifications")
