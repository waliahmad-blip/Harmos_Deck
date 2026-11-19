"""0021 persistent escrow cosignatures (stage 7b).

Additive: one table for verified ML-DSA-87 escrow cosignatures. Unique
(escrow_id, signer_id) prevents duplicate cosigns by one registered signer.
Downgrade drops the table; cosignatures are evidence, so downgrade refuses
if any row exists.
"""

import sqlalchemy as sa
from alembic import op

revision = "0021_escrow_cosignatures"
down_revision = "0020_custody_cosigners"

TABLE = "escrow_cosignatures"


def _exists(bind) -> bool:
    return TABLE in sa.inspect(bind).get_table_names()


def upgrade() -> None:
    bind = op.get_bind()
    if _exists(bind):
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("escrow_id", sa.String(64), nullable=False),
        sa.Column("signer_id", sa.String(128), nullable=False),
        sa.Column("role", sa.String(64), nullable=False),
        sa.Column("signature_hex", sa.String(9254), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("escrow_id", "signer_id", name="uq_escrow_cosignature_signer"),
    )
    op.create_index("ix_escrow_cosignatures_escrow", TABLE, ["escrow_id"])
    op.create_index("ix_escrow_cosignatures_signer", TABLE, ["signer_id"])


def downgrade() -> None:
    bind = op.get_bind()
    if not _exists(bind):
        return
    count = bind.execute(sa.text(f"SELECT COUNT(*) FROM {TABLE}")).scalar()
    if count:
        raise RuntimeError(
            f"downgrade refused: {count} escrow cosignature(s) exist — evidence cannot be dropped")
    op.drop_table(TABLE)
