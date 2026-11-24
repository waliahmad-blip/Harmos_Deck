"""seal streams events cutovers

Revision ID: c8261ccbc439
Revises: 0026_sha512_widening_remaining
Create Date: 2026-11-24 20:08:53.760120
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'c8261ccbc439'
down_revision = '0026_sha512_widening_remaining'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "seal_streams",
        sa.Column("stream_id", sa.String(64), primary_key=True),
        sa.Column("plane", sa.String(32), nullable=False),
        sa.Column("object_type", sa.String(48), nullable=False),
        sa.Column("object_id", sa.String(128), nullable=False),
        sa.Column("realm_id", sa.String(128), nullable=False,
                  server_default=""),
        sa.Column("genesis_mode", sa.String(16), nullable=False,
                  server_default="NATIVE"),
        sa.Column("chain_head", sa.String(128), nullable=False),
        sa.Column("chain_length", sa.Integer(), nullable=False,
                  server_default="0"),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("plane", "object_type", "object_id",
                            name="uq_seal_streams_target"),
        sa.CheckConstraint("genesis_mode IN ('NATIVE','LEGACY_SNAPSHOT')",
                           name="ck_seal_streams_genesis_mode"),
    )
    op.create_index("ix_seal_streams_plane", "seal_streams", ["plane"])
    op.create_index("ix_seal_streams_object_type", "seal_streams",
                    ["object_type"])

    op.create_table(
        "seal_events",
        sa.Column("global_seq", sa.Integer(), primary_key=True,
                  autoincrement=True),
        sa.Column("event_id", sa.String(64), nullable=False, unique=True),
        sa.Column("stream_id", sa.String(64), nullable=False),
        sa.Column("envelope_version", sa.String(48), nullable=False),
        sa.Column("algorithm_id", sa.String(16), nullable=False),
        sa.Column("digest_algorithm", sa.String(16), nullable=False),
        sa.Column("key_class", sa.String(32), nullable=False),
        sa.Column("key_id", sa.String(128), nullable=False),
        sa.Column("plane", sa.String(32), nullable=False),
        sa.Column("object_type", sa.String(48), nullable=False),
        sa.Column("object_id", sa.String(128), nullable=False),
        sa.Column("realm_id", sa.String(128), nullable=False,
                  server_default=""),
        sa.Column("event_sequence", sa.Integer(), nullable=False),
        sa.Column("chain_length", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("actor_type", sa.String(24), nullable=False),
        sa.Column("actor_id", sa.String(128), nullable=False),
        sa.Column("actor_assertion_digest", sa.String(128), nullable=False),
        sa.Column("occurred_at", sa.String(40), nullable=False),
        sa.Column("recorded_at", sa.String(40), nullable=False),
        sa.Column("payload_digest", sa.String(128), nullable=False),
        sa.Column("state_schema_version", sa.Integer(), nullable=False),
        sa.Column("old_state_hash", sa.String(128), nullable=False),
        sa.Column("new_state_hash", sa.String(128), nullable=False),
        sa.Column("causal_refs_json", sa.Text(), nullable=False,
                  server_default="[]"),
        sa.Column("prev_leaf_hash", sa.String(128), nullable=False),
        sa.Column("leaf_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("signature_hex", sa.String(9254), nullable=False),
        sa.UniqueConstraint("stream_id", "event_sequence",
                            name="uq_seal_events_stream_seq"),
    )
    op.create_index("ix_seal_events_stream_id", "seal_events", ["stream_id"])
    op.create_index("ix_seal_events_event_type", "seal_events", ["event_type"])
    op.create_index("ix_seal_events_plane_type", "seal_events",
                    ["plane", "object_type", "recorded_at"])
    op.create_index("ix_seal_events_key_recorded", "seal_events",
                    ["key_id", "recorded_at"])

    op.create_table(
        "plane_cutovers",
        sa.Column("plane", sa.String(32), primary_key=True),
        sa.Column("cutover_at", sa.String(40), nullable=False),
        sa.Column("legacy_bounds_json", sa.Text(), nullable=False,
                  server_default="{}"),
        sa.Column("seal_event_id", sa.String(64), nullable=True),
        sa.Column("sealed_enabled", sa.Boolean(), nullable=False,
                  server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_table("plane_cutovers")
    for ix in ("ix_seal_events_key_recorded", "ix_seal_events_plane_type",
               "ix_seal_events_event_type", "ix_seal_events_stream_id"):
        op.drop_index(ix, table_name="seal_events")
    op.drop_table("seal_events")
    for ix in ("ix_seal_streams_object_type", "ix_seal_streams_plane"):
        op.drop_index(ix, table_name="seal_streams")
    op.drop_table("seal_streams")
