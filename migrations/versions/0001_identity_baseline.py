# -*- coding: utf-8 -*-
"""Phase 4 Track A — identity plane baseline.

Creates the five identity tables that back the sovereign authentication
engine with durable storage:

  identity_users            tenant accounts (credentials, RBAC, MFA)
  identity_sessions         login sessions bound to JWT jti
  identity_api_keys         programmatic keys (SHA-256 digests at rest)
  identity_audit_events     tamper-evident security audit mirror
  identity_login_attempts   brute-force telemetry timeline

Existing module tables (economy, core, sovereign, studio) predate Alembic on
this deployment and are created by ``Base.metadata.create_all`` in
development; this baseline is intentionally additive so it can run against
both fresh and long-lived databases.

Revision ID: 0001_identity_baseline
Revises:
Create Date: 2026-10-08
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001_identity_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── identity_users ──────────────────────────────────────────────────
    op.create_table(
        "identity_users",
        sa.Column("tenant_id", sa.String(length=256), primary_key=True),
        sa.Column("email", sa.String(length=256), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(length=64), nullable=False, server_default="Operator Tier"),
        sa.Column("plan", sa.String(length=32), nullable=False, server_default="free"),
        sa.Column("clearance", sa.String(length=64), nullable=False, server_default="CONFIDENTIAL"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("mfa_secret", sa.String(length=64), nullable=True),
        sa.Column("backup_codes", sa.JSON(), nullable=True),
        sa.Column("password_reset_token", sa.String(length=128), nullable=True),
        sa.Column("password_reset_expires", sa.Float(), nullable=True),
        sa.Column("elevated_until", sa.Float(), nullable=True),
        sa.Column("elevated_clearance", sa.String(length=64), nullable=True),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.Float(), nullable=True),
        sa.Column("last_login_at", sa.Float(), nullable=True),
        sa.Column("last_login_ip", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
        sa.UniqueConstraint("email", name="uq_identity_users_email"),
    )
    op.create_index("ix_identity_users_email", "identity_users", ["email"])
    op.create_index("ix_identity_users_plan", "identity_users", ["plan"])
    op.create_index("ix_identity_users_is_active", "identity_users", ["is_active"])
    op.create_index("ix_identity_users_active_plan", "identity_users", ["is_active", "plan"])

    # ── identity_sessions ───────────────────────────────────────────────
    op.create_table(
        "identity_sessions",
        sa.Column("session_id", sa.String(length=64), primary_key=True),
        sa.Column("tenant_id", sa.String(length=256), nullable=False),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("client_ip", sa.String(length=64), nullable=False, server_default="unknown"),
        sa.Column("user_agent", sa.String(length=512), nullable=False, server_default="unknown"),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("last_active_at", sa.Float(), nullable=False),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("is_revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_identity_sessions_tenant_id", "identity_sessions", ["tenant_id"])
    op.create_index("ix_identity_sessions_jti", "identity_sessions", ["jti"])
    op.create_index("ix_identity_sessions_is_revoked", "identity_sessions", ["is_revoked"])
    op.create_index(
        "ix_identity_sessions_tenant_active", "identity_sessions", ["tenant_id", "is_revoked"]
    )

    # ── identity_api_keys ───────────────────────────────────────────────
    op.create_table(
        "identity_api_keys",
        sa.Column("key_hash", sa.String(length=128), primary_key=True),
        sa.Column("key_id", sa.String(length=64), nullable=False),
        sa.Column("tenant_id", sa.String(length=256), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("fingerprint", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("scopes", sa.JSON(), nullable=True),
        sa.Column("is_test", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("allowed_ips", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("last_used_at", sa.Float(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_identity_api_keys_key_id", "identity_api_keys", ["key_id"])
    op.create_index("ix_identity_api_keys_tenant_id", "identity_api_keys", ["tenant_id"])
    op.create_index("ix_identity_api_keys_is_test", "identity_api_keys", ["is_test"])
    op.create_index("ix_identity_api_keys_is_active", "identity_api_keys", ["is_active"])
    op.create_index(
        "ix_identity_api_keys_tenant_active", "identity_api_keys", ["tenant_id", "is_active"]
    )

    # ── identity_audit_events ───────────────────────────────────────────
    op.create_table(
        "identity_audit_events",
        sa.Column("event_id", sa.String(length=64), primary_key=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("tenant_id", sa.String(length=256), nullable=False),
        sa.Column("principal_id", sa.String(length=256), nullable=False, server_default=""),
        sa.Column("client_ip", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCESS"),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("prev_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("entry_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_identity_audit_events_event_type", "identity_audit_events", ["event_type"])
    op.create_index("ix_identity_audit_events_tenant_id", "identity_audit_events", ["tenant_id"])
    op.create_index("ix_identity_audit_events_status", "identity_audit_events", ["status"])
    op.create_index("ix_identity_audit_events_entry_hash", "identity_audit_events", ["entry_hash"])
    op.create_index("ix_identity_audit_events_created_at", "identity_audit_events", ["created_at"])
    op.create_index(
        "ix_identity_audit_tenant_time", "identity_audit_events", ["tenant_id", "created_at"]
    )

    # ── identity_login_attempts ─────────────────────────────────────────
    op.create_table(
        "identity_login_attempts",
        sa.Column("attempt_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(length=256), nullable=False),
        sa.Column("client_ip", sa.String(length=64), nullable=False, server_default="unknown"),
        sa.Column("success", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("reason", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_identity_login_attempts_email", "identity_login_attempts", ["email"])
    op.create_index("ix_identity_login_attempts_client_ip", "identity_login_attempts", ["client_ip"])
    op.create_index("ix_identity_login_attempts_success", "identity_login_attempts", ["success"])
    op.create_index("ix_identity_login_attempts_created_at", "identity_login_attempts", ["created_at"])
    op.create_index(
        "ix_identity_login_attempts_email_time", "identity_login_attempts", ["email", "created_at"]
    )
    op.create_index(
        "ix_identity_login_attempts_ip_time", "identity_login_attempts", ["client_ip", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("identity_login_attempts")
    op.drop_table("identity_audit_events")
    op.drop_table("identity_api_keys")
    op.drop_table("identity_sessions")
    op.drop_table("identity_users")
