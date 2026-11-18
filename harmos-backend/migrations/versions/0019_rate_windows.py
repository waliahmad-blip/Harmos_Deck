"""0019 shared rate-window table (stage 7, H-2 / D99 / C12).

Replaces three in-process limiters with one DB-backed store. Additive:
one new table + index. Downgrade drops it (rate state is ephemeral by
design — dropping loses throttles, never evidence).
"""

import sqlalchemy as sa
from alembic import op

revision = "0019_rate_windows"
down_revision = "0018_custody_exact_arithmetic"

TABLE = "rate_windows"


def _exists(bind) -> bool:
    return TABLE in sa.inspect(bind).get_table_names()


def upgrade() -> None:
    bind = op.get_bind()
    if _exists(bind):
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("bucket", sa.String(191), nullable=False),
        sa.Column("served_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_rate_windows_bucket_ts", TABLE, ["bucket", "served_at"])


def downgrade() -> None:
    bind = op.get_bind()
    if _exists(bind):
        op.drop_table(TABLE)
