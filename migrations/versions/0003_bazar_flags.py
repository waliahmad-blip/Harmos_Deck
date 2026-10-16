# -*- coding: utf-8 -*-
"""Harmos Bazar — moderation flags plane (Drop 4 schema).

Creates the nineteenth bazar table:

  bazar_moderation_flags   ward-layer observations, deduplicated,
                           resolved exactly once by the sentinel

Drop 4 wires the ward layer end to end: the Synod deliberates against
the local model server (bazar_synod.py) and this table is where the
court hook's pattern observations land (bazar_flags.py). Until a human
acts, a flag is only a file; acting routes to real access mechanics
(passport suspension, roster closure) — never to a Verdict.

Phase-0 locks carried forward:

* ``realm_id`` is present and indexed — multi-tenancy is not
  retrofittable — but NULLABLE here: a platform-scoped observation has
  no roster row to close, and that distinction must be representable.
* No column stores PII, free-text accusations beyond a length-capped
  summary, or anything money-adjacent — structured evidence refs only.
* Resolution columns are written ONCE (open → dismissed|acted); there
  is no reopen path in the service layer, and none in this schema.

This migration is additive: it creates one table and its indexes and
touches nothing else. Mirrors ``models/bazar.py`` field-for-field.

BACK UP THE DATABASE BEFORE RUNNING THIS. (Standing operator rule —
see DROP-4-README §1.)

Revision ID: 0003_bazar_flags
Revises: 0002_bazar_baseline
Create Date: 2026-10-15

USPTO Patent #63/915,788
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0003_bazar_flags"
down_revision = "0002_bazar_baseline"
branch_labels = None
depends_on = None


# ==============================================================================
# TABLE MANIFEST — consumed by contract tests and the Sentinel schema report
# ==============================================================================

FLAGS_TABLES = [
    "bazar_moderation_flags",
]


# ==============================================================================
# UPGRADE
# ==============================================================================

def upgrade() -> None:
    # ── bazar_moderation_flags ──────────────────────────────────────────
    op.create_table(
        "bazar_moderation_flags",
        # Identity — flg_ prefixed public id (models: new_public_id)
        sa.Column("flag_id", sa.String(length=40), primary_key=True),

        # Subject + scope (realm_id nullable: platform-scoped files)
        sa.Column("herald_id", sa.String(length=32), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=True),

        # The observation
        sa.Column("raised_by", sa.String(length=40), nullable=False,
                  server_default="engine"),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False,
                  server_default="medium"),
        sa.Column("status", sa.String(length=16), nullable=False,
                  server_default="open"),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=True),

        # Dedupe — one OPEN file per key; repeats merge (raise_count)
        sa.Column("dedupe_key", sa.String(length=160), nullable=False),
        sa.Column("raise_count", sa.Integer(), nullable=False,
                  server_default="1"),

        # Resolution — written exactly once, never reopened
        sa.Column("resolution_action", sa.String(length=32),
                  nullable=True),
        sa.Column("resolution_reason", sa.Text(), nullable=True),
        sa.Column("resolved_by", sa.String(length=32), nullable=True),
        sa.Column("resolved_at", sa.Float(), nullable=True),

        # Lifecycle
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_moderation_flags_herald_id",
                    "bazar_moderation_flags", ["herald_id"])
    op.create_index("ix_bazar_moderation_flags_realm_id",
                    "bazar_moderation_flags", ["realm_id"])
    op.create_index("ix_bazar_moderation_flags_category",
                    "bazar_moderation_flags", ["category"])
    op.create_index("ix_bazar_moderation_flags_severity",
                    "bazar_moderation_flags", ["severity"])
    op.create_index("ix_bazar_moderation_flags_status",
                    "bazar_moderation_flags", ["status"])
    op.create_index("ix_bazar_moderation_flags_dedupe_key",
                    "bazar_moderation_flags", ["dedupe_key"])
    op.create_index("ix_bazar_flags_status_severity",
                    "bazar_moderation_flags", ["status", "severity"])
    op.create_index("ix_bazar_flags_herald_status",
                    "bazar_moderation_flags", ["herald_id", "status"])


# ==============================================================================
# DOWNGRADE
# ==============================================================================

def downgrade() -> None:
    op.drop_index("ix_bazar_flags_herald_status",
                  table_name="bazar_moderation_flags")
    op.drop_index("ix_bazar_flags_status_severity",
                  table_name="bazar_moderation_flags")
    op.drop_index("ix_bazar_moderation_flags_dedupe_key",
                  table_name="bazar_moderation_flags")
    op.drop_index("ix_bazar_moderation_flags_status",
                  table_name="bazar_moderation_flags")
    op.drop_index("ix_bazar_moderation_flags_severity",
                  table_name="bazar_moderation_flags")
    op.drop_index("ix_bazar_moderation_flags_category",
                  table_name="bazar_moderation_flags")
    op.drop_index("ix_bazar_moderation_flags_realm_id",
                  table_name="bazar_moderation_flags")
    op.drop_index("ix_bazar_moderation_flags_herald_id",
                  table_name="bazar_moderation_flags")
    op.drop_table("bazar_moderation_flags")
