"""identity principals, credentials, capabilities

Revision ID: 7d2e9b4c8f61
Revises: 3f8b2c6d1a94
Create Date: 2026-11-25

Provider-free identity: a principal is a human, authentication is a passkey
assertion, admission is a single-use post-quantum capability.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "7d2e9b4c8f61"
down_revision = "3f8b2c6d1a94"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "identity_principals",
        sa.Column("principal_id", sa.String(64), primary_key=True),
        sa.Column("phone_e164", sa.String(32), nullable=True, unique=True),
        sa.Column("email", sa.String(256), nullable=True, unique=True),
        sa.Column("display_name", sa.String(128), nullable=False, server_default=""),
        sa.Column("status", sa.String(24), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.Float(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.Float(), nullable=False, server_default="0"),
    )
    op.create_index("ix_identity_principals_status", "identity_principals", ["status"])

    op.create_table(
        "identity_credentials",
        sa.Column("credential_id", sa.String(256), primary_key=True),
        sa.Column("principal_id", sa.String(64), nullable=False),
        sa.Column("public_key", sa.Text(), nullable=False),
        sa.Column("sign_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("transports", sa.String(64), nullable=False, server_default=""),
        sa.Column("aaguid", sa.String(64), nullable=False, server_default=""),
        sa.Column("created_at", sa.Float(), nullable=False, server_default="0"),
        sa.Column("last_used_at", sa.Float(), nullable=True),
        sa.Column("revoked_at", sa.Float(), nullable=True),
        sa.Column("is_revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_identity_credentials_principal_id",
                    "identity_credentials", ["principal_id"])
    op.create_index("ix_identity_credentials_is_revoked",
                    "identity_credentials", ["is_revoked"])

    op.create_table(
        "identity_capabilities",
        sa.Column("capability_id", sa.String(64), primary_key=True),
        sa.Column("realm_id", sa.String(128), nullable=False),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("nonce", sa.String(64), nullable=False, unique=True),
        sa.Column("issued_by", sa.String(64), nullable=False, server_default=""),
        sa.Column("envelope_json", sa.Text(), nullable=False, server_default=""),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("consumed_at", sa.Float(), nullable=True),
        sa.Column("consumed_by", sa.String(64), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False, server_default="0"),
    )
    op.create_index("ix_identity_capabilities_realm_id",
                    "identity_capabilities", ["realm_id"])
    op.create_index("ix_identity_capabilities_purpose",
                    "identity_capabilities", ["purpose"])
    op.create_index("ix_identity_capabilities_consumed_at",
                    "identity_capabilities", ["consumed_at"])
    op.create_index("ix_identity_capabilities_realm_consumed",
                    "identity_capabilities", ["realm_id", "consumed_at"])


def downgrade() -> None:
    op.drop_table("identity_capabilities")
    op.drop_table("identity_credentials")
    op.drop_table("identity_principals")
