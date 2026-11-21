"""Waitlist seal binding: keep created_at as an exact float.

Portable across SQLite and PostgreSQL. created_at_epoch must hold a full
double-precision epoch, so PostgreSQL gets DOUBLE PRECISION, never REAL
(see 0011 for the precision argument).
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0012_waitlist_created_epoch"
down_revision = "0011_waitlist_persistence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = {col["name"] for col in sa.inspect(bind).get_columns("waitlist_entries")}
    if "created_at_epoch" not in existing:
        column_type = "DOUBLE PRECISION" if bind.dialect.name == "postgresql" else "REAL"
        op.execute(
            "ALTER TABLE waitlist_entries ADD COLUMN created_at_epoch " + column_type
        )


def downgrade() -> None:
    pass  # SQLite cannot drop columns without a table rebuild
