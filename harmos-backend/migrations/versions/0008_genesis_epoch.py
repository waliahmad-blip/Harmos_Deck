"""Genesis Epoch 0: canon_status on execution_receipts, plus the genesis_epoch table.

Revision ID: 0008_genesis_epoch
Revises: 0007_citadel_keys
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_genesis_epoch"
down_revision = "0007_citadel_keys"


def upgrade() -> None:
    if "execution_receipts" in sa.inspect(op.get_bind()).get_table_names():
        op.add_column("execution_receipts", sa.Column("canon_status", sa.String(32), nullable=False, server_default="canon"))
    if "execution_receipts" in sa.inspect(op.get_bind()).get_table_names():
        op.get_bind().execute(sa.text("UPDATE execution_receipts SET canon_status = :flag WHERE length(key_fingerprint) = 0 OR length(pqc_signature_hex) < :n"), {"flag": "pre_genesis_non_canon", "n": 9254})
    op.create_table("genesis_epoch",
        sa.Column("epoch", sa.Integer(), primary_key=True),
        sa.Column("fingerprint", sa.String(16), nullable=False),
        sa.Column("algorithm", sa.String(32), nullable=False),
        sa.Column("public_key_hex", sa.Text(), nullable=False),
        sa.Column("recorded_at", sa.String(32), nullable=False),
        sa.Column("receipts_at_genesis", sa.Integer(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("genesis_epoch")
    with op.batch_alter_table("execution_receipts") as batch:
        batch.drop_column("canon_status")
