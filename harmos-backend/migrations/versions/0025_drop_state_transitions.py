# -*- coding: utf-8 -*-
"""Drop the retired bazar_state_transitions table (founder ruling: delete entirely).

Revision ID: 0025_drop_bazar_state_transitions
Revises: 0024_conduit_membership
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0025_drop_state_transitions"
down_revision = "0024_conduit_membership"
branch_labels = None
depends_on = None

TABLE = "bazar_state_transitions"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    
    # Only drop if table exists
    if TABLE in inspector.get_table_names():
        # Only drop index if it exists
        indexes = inspector.get_indexes(TABLE)
        if any(idx['name'] == 'ix_bazar_state_transitions_row' for idx in indexes):
            op.drop_index("ix_bazar_state_transitions_row", table_name=TABLE)
        op.drop_table(TABLE)


def downgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("row_id", sa.String(64), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("body_json", sa.Text(), nullable=False),
        sa.Column("signature_hex", sa.String(9254), nullable=False),
        sa.Column("public_key_hex", sa.String(5184), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("row_id", "sequence", name="uq_bazar_state_transition_seq"),
    )
    op.create_index("ix_bazar_state_transitions_row", TABLE, ["row_id"])
