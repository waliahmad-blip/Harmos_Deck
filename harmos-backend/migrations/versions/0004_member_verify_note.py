# -*- coding: utf-8 -*-
"""Harmos Bazar — roster verification notes (Drop 5 schema).

Adds one column to the roster table:

  bazar_realm_members.verify_note   VARCHAR(256) NULL — a verification
                           note pinned onto a membership row. Written
                           by the owner console today (set_role and
                           verify_note wire in Drop 5); the ward layer
                           will raise its own notes when that machinery
                           lands, and the same column carries both.

Phase-0 locks carried forward:

* The note is an ANNOTATION, never an outcome — it cannot move a
  Verdict, close a roster row, or touch a passport. Moderation
  controls access; the chain controls truth.
* Length-capped free text (256), no PII by contract — same discipline
  as ``removed_reason`` two columns up.
* Nullable: existing rosters upgrade with NULL and lose nothing.

This migration is additive: one column, nothing else touched.
Mirrors ``models/bazar.py`` field-for-field.

BACK UP THE DATABASE BEFORE RUNNING THIS. (Standing operator rule —
see DROP-4-README §1.)

Revision ID: 0004_member_verify_note
Revises: 0003_bazar_flags
Create Date: 2026-10-16

USPTO Patent #63/915,788
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0004_member_verify_note"
down_revision = "0003_bazar_flags"
branch_labels = None
depends_on = None


# ==============================================================================
# TABLE MANIFEST — consumed by contract tests and the Sentinel schema report
# ==============================================================================

FLAGS_TABLES = [
    "bazar_realm_members",
]


# ==============================================================================
# UPGRADE
# ==============================================================================

def upgrade() -> None:
    """One additive column. SQLite supports ALTER TABLE … ADD COLUMN for
    a nullable column without a table rebuild, so no batch mode is
    needed here — the simplest migration is the honest one."""
    op.add_column(
        "bazar_realm_members",
        sa.Column("verify_note", sa.String(length=256), nullable=True),
    )


# ==============================================================================
# DOWNGRADE
# ==============================================================================

def downgrade() -> None:
    """Drop the column. SQLite needs batch mode (table rebuild) for
    DROP COLUMN on older versions; batch mode is the portable answer."""
    with op.batch_alter_table("bazar_realm_members") as batch:
        batch.drop_column("verify_note")
