"""identity_auth_assertions

Revision ID: 4b7d1c9a2f30
Revises: c8261ccbc439
Create Date: 2026-11-25

A recorded authentication assertion, so a seal event's actor can be bound to
real authentication instead of a service-principal default.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "4b7d1c9a2f30"
down_revision = "c8261ccbc439"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "identity_auth_assertions",
        sa.Column("assertion_id", sa.String(128), primary_key=True),
        sa.Column("tenant_id", sa.String(256), nullable=False),
        sa.Column("assertion_digest", sa.String(128), nullable=False),
        sa.Column("source", sa.String(64), nullable=False, server_default=""),
        sa.Column("issued_at", sa.Float(), nullable=False, server_default="0"),
        sa.Column("expires_at", sa.Float(), nullable=False, server_default="0"),
        sa.Column("consumed", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_identity_auth_assertions_tenant_id",
                    "identity_auth_assertions", ["tenant_id"])
    op.create_index("ix_identity_auth_assertions_assertion_digest",
                    "identity_auth_assertions", ["assertion_digest"])
    op.create_index("ix_identity_auth_assertions_consumed",
                    "identity_auth_assertions", ["consumed"])


def downgrade() -> None:
    op.drop_index("ix_identity_auth_assertions_consumed",
                  table_name="identity_auth_assertions")
    op.drop_index("ix_identity_auth_assertions_assertion_digest",
                  table_name="identity_auth_assertions")
    op.drop_index("ix_identity_auth_assertions_tenant_id",
                  table_name="identity_auth_assertions")
    op.drop_table("identity_auth_assertions")
