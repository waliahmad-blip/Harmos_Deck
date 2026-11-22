# -*- coding: utf-8 -*-
"""Conduit membership table (C3 wave C): identity-only registration, born wide.

Revision ID: 0024_conduit_membership
Revises: 0023_bazar_signed_events
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0024_conduit_membership"
down_revision = "0023_bazar_signed_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conduit_membership",
        sa.Column("node_id", sa.String(128), primary_key=True),
        sa.Column("public_key_hex", sa.Text(), nullable=False),
        sa.Column("public_key_digest", sa.String(128), nullable=False),
        sa.Column("key_class", sa.String(8), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("certificate_body_json", sa.Text(), nullable=False),
        sa.Column("certificate_signature_hex", sa.String(9254), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="ACTIVE"),
        sa.UniqueConstraint("key_class", "node_id", name="uq_conduit_membership_class_node"),
    )
    op.create_index("ix_conduit_membership_digest", "conduit_membership",
                    ["public_key_digest"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_conduit_membership_digest", table_name="conduit_membership")
    op.drop_table("conduit_membership")
