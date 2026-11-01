# -*- coding: utf-8 -*-
"""Citadel key registry + honest signature column sizing (Stage 1 / T16).

Three changes, one reason: the ledger must be able to hold a real ML-DSA-87
signature without lying about its size.

  citadel_keys    — registry of signing keys. One row per key the gateway has
                    ever held. `fingerprint` is the SHA-256 of the public key,
                    hex; receipts cite it so a verifier can name the key
                    without dragging 5,184 hex characters around.
  proxy_receipts  — signature VARCHAR(128) -> TEXT, public_key VARCHAR(80) ->
                    TEXT. Real sizes: signature 4,627 B (9,254 hex), public
                    key 2,592 B (5,184 hex). The old widths were inherited
                    from the simulated signer, whose "signature" was a 32-byte
                    hash rendered as 72 chars. SQLite never enforced the
                    width, so nothing was truncated — the declaration was
                    simply false, and Postgres would have rejected the first
                    real row.
  key_fingerprint — added to both receipt tables so every row names the key
                    that signed it. Empty on legacy rows: the 14 pre-Genesis
                    receipts were signed by a key that never existed.

BACK UP THE DATABASE BEFORE RUNNING THIS.

Revision ID: 0007_citadel_keys
Revises: 0006_proxy_plane
Create Date: 2026-11-01
USPTO Patent #63/915,788
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0007_citadel_keys"
down_revision = "0006_proxy_plane"
branch_labels = None
depends_on = None


def _has_table(name: str) -> bool:
    return name in sa.inspect(op.get_bind()).get_table_names()


def upgrade() -> None:
    op.create_table(
        "citadel_keys",
        sa.Column("key_id", sa.String(64), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("public_key_hex", sa.Text(), nullable=False),
        sa.Column("algorithm", sa.String(32), nullable=False,
                  server_default="ML-DSA-87"),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("retired_at", sa.Float(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False,
                  server_default=sa.text("1")),
    )
    op.create_index("ix_citadel_keys_fingerprint", "citadel_keys",
                    ["fingerprint"], unique=True)
    op.create_index("ix_citadel_keys_is_active", "citadel_keys", ["is_active"])

    # SQLite has no ALTER COLUMN; batch mode rebuilds the table.
    with op.batch_alter_table("proxy_receipts") as batch:
        batch.alter_column("signature", type_=sa.Text(),
                           existing_type=sa.String(128), existing_nullable=False)
        batch.alter_column("public_key", type_=sa.Text(),
                           existing_type=sa.String(80), existing_nullable=False)
        batch.add_column(sa.Column("key_fingerprint", sa.String(64),
                                   nullable=False, server_default=""))

    # execution_receipts comes from Base.metadata.create_all, not from any
    # migration in this chain — a fresh DB has no such table here yet.
    if _has_table("execution_receipts"):
        with op.batch_alter_table("execution_receipts") as batch:
            batch.add_column(sa.Column("key_fingerprint", sa.String(64),
                                       nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("execution_receipts") as batch:
        batch.drop_column("key_fingerprint")

    with op.batch_alter_table("proxy_receipts") as batch:
        batch.drop_column("key_fingerprint")
        batch.alter_column("public_key", type_=sa.String(80),
                           existing_type=sa.Text(), existing_nullable=False)
        batch.alter_column("signature", type_=sa.String(128),
                           existing_type=sa.Text(), existing_nullable=False)

    op.drop_index("ix_citadel_keys_is_active", table_name="citadel_keys")
    op.drop_index("ix_citadel_keys_fingerprint", table_name="citadel_keys")
    op.drop_table("citadel_keys")
