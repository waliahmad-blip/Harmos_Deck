"""0015 drop three realm columns (6b, founder order 2026-11-08)."""

import sqlalchemy as sa
from alembic import op

revision = "0015_retire_revenue_split"
down_revision = "0014_anchors_proofs"

TABLE = "bazar_realms"


def upgrade() -> None:
    """Drop the three realm split columns.

    Args:
        None.

    Returns:
        None.

    Raises:
        sqlalchemy.exc.OperationalError: If the table cannot be altered.
    """
    with op.batch_alter_table(TABLE) as b:
        b.drop_column("split_owner_pct")
        b.drop_column("split_treasury_pct")
        b.drop_column("split_network_pct")


def downgrade() -> None:
    """Re-add the three realm columns as nullable floats, with no backfill.

    Args:
        None.

    Returns:
        None.

    Raises:
        sqlalchemy.exc.OperationalError: If the table cannot be altered.
    """
    with op.batch_alter_table(TABLE) as b:
        b.add_column(sa.Column("split_owner_pct", sa.Float(), nullable=True))
        b.add_column(sa.Column("split_treasury_pct", sa.Float(), nullable=True))
        b.add_column(sa.Column("split_network_pct", sa.Float(), nullable=True))