"""0022 signed bazar deal state transitions (stage 7b, advisor ruling).

Additive: append-only transition table + two pointer columns on bazar_deals.
The signed record is evidence; the G43 row lock remains the concurrency
control. Downgrade refuses if any signed transition exists.
"""

import sqlalchemy as sa
from alembic import op

revision = "0022_bazar_state_transitions"
down_revision = "0021_escrow_cosignatures"

TABLE = "bazar_state_transitions"


def _tables(bind) -> set[str]:
    return set(sa.inspect(bind).get_table_names())


def _cols(bind, table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if TABLE not in _tables(bind):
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
    cols = _cols(bind, "bazar_deals")
    if "state_sequence" not in cols:
        op.add_column("bazar_deals", sa.Column("state_sequence", sa.Integer(),
                                              nullable=False, server_default="0"))
    if "latest_state_hash" not in cols:
        op.add_column("bazar_deals", sa.Column("latest_state_hash", sa.String(128),
                                              nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    if TABLE in _tables(bind):
        count = bind.execute(sa.text(f"SELECT COUNT(*) FROM {TABLE}")).scalar()
        if count:
            raise RuntimeError(
                f"downgrade refused: {count} signed transition(s) exist — evidence cannot be dropped")
        op.drop_table(TABLE)
    cols = _cols(bind, "bazar_deals")
    for col in ("latest_state_hash", "state_sequence"):
        if col in cols:
            op.drop_column("bazar_deals", col)
