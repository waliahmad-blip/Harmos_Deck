"""rename code_sha256 to code_sha512

Revision ID: 3f8b2c6d1a94
Revises: 9c1e4a7b3d52
Create Date: 2026-11-25

The column has always held SHA-512. Rename it to say so. No data moves and no
second column is kept, so nothing anywhere reads a name that lies.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "3f8b2c6d1a94"
down_revision = "9c1e4a7b3d52"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("bazar_otp_codes", "code_sha256", new_column_name="code_sha512",
                    existing_type=sa.String(128), existing_nullable=False)


def downgrade() -> None:
    op.alter_column("bazar_otp_codes", "code_sha512", new_column_name="code_sha256",
                    existing_type=sa.String(128), existing_nullable=False)
