"""evidence_class on credentials and capabilities

Revision ID: b41d7c2e5a93
Revises: 7d2e9b4c8f61
Create Date: 2026-11-25

A WebAuthn assertion is classical and protocol-mandated; a capability is ours
and post-quantum. Storing the class keeps a refactor from stamping one as the
other.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "b41d7c2e5a93"
down_revision = "7d2e9b4c8f61"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("identity_credentials", sa.Column(
        "evidence_class", sa.String(24), nullable=False,
        server_default="PROTOCOL_MANDATED"))
    op.add_column("identity_capabilities", sa.Column(
        "evidence_class", sa.String(24), nullable=False,
        server_default="SOVEREIGN_PQ"))
    op.create_index("ix_identity_credentials_evidence_class",
                    "identity_credentials", ["evidence_class"])
    op.create_index("ix_identity_capabilities_evidence_class",
                    "identity_capabilities", ["evidence_class"])


def downgrade() -> None:
    op.drop_index("ix_identity_capabilities_evidence_class",
                  table_name="identity_capabilities")
    op.drop_index("ix_identity_credentials_evidence_class",
                  table_name="identity_credentials")
    op.drop_column("identity_capabilities", "evidence_class")
    op.drop_column("identity_credentials", "evidence_class")
