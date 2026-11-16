"""0016 legacy receipt checkpoints (decision A4).

A checkpoint row records the signed migration manifest that labels the pre-envelope receipts.
It is a record of the manifest, not a copy of the receipts. The receipts themselves are not
changed by this migration.
"""

import sqlalchemy as sa
from alembic import op

revision = "0016_legacy_receipt_checkpoints"
down_revision = "0015_retire_revenue_split"

TABLE = "legacy_receipt_checkpoints"


def _exists(bind) -> bool:
    return TABLE in sa.inspect(bind).get_table_names()


def upgrade() -> None:
    """Create the checkpoint table, unless an earlier attempt already created it.

    Args:
        None.

    Returns:
        None.

    Raises:
        sqlalchemy.exc.OperationalError: If the table cannot be created.
    """
    bind = op.get_bind()
    if _exists(bind):
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("checkpoint_id", sa.String(40), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("manifest_path", sa.String(256), nullable=False),
        sa.Column("signer_fingerprint", sa.String(64), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("pqc_verified", sa.Integer(), nullable=False),
        sa.Column("legacy_unverified", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.UniqueConstraint("checkpoint_id", name="uq_legacy_checkpoint_id"),
        sa.UniqueConstraint("manifest_sha256", name="uq_legacy_checkpoint_manifest"),
    )


def downgrade() -> None:
    """Drop the checkpoint table.

    Args:
        None.

    Returns:
        None.

    Raises:
        sqlalchemy.exc.OperationalError: If the table cannot be dropped.
    """
    bind = op.get_bind()
    if _exists(bind):
        op.drop_table(TABLE)
