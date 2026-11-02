"""Waitlist seal binding: keep created_at as an exact float."""
from __future__ import annotations

from alembic import op

revision = "0012_waitlist_created_epoch"
down_revision = "0011_waitlist_persistence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    existing = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(waitlist_entries)")}
    if "created_at_epoch" not in existing:
        op.execute("ALTER TABLE waitlist_entries ADD COLUMN created_at_epoch REAL")


def downgrade() -> None:
    pass  # SQLite cannot drop columns without a table rebuild
