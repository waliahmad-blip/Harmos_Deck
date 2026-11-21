"""Waitlist persistence — nine columns the record carries, the table does not.

Portable across SQLite and PostgreSQL. Column presence is read through the
SQLAlchemy inspector, not SQLite's PRAGMA table_info, which PostgreSQL rejects.
REAL is stored as DOUBLE PRECISION on PostgreSQL: PostgreSQL's REAL is a 4-byte
float with about seven significant digits, and invited_at holds epoch seconds
(about ten digits), so REAL would silently truncate the timestamp.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011_waitlist_persistence"
down_revision = "0010_index_parity"
branch_labels = None
depends_on = None

COLUMNS = [
    ("priority_score", "INTEGER"),
    ("referral_code", "TEXT"),
    ("referred_by", "TEXT"),
    ("referral_count", "INTEGER"),
    ("pqc_attestation_seal", "TEXT"),
    ("assigned_batch", "TEXT"),
    ("invited_at", "REAL"),
    ("onboarding_token", "TEXT"),
    ("enterprise_survey", "TEXT"),
]


def _ddl_type(dialect_name: str, declared: str) -> str:
    """Map a declared type to the dialect's exact-precision equivalent."""
    if declared == "REAL" and dialect_name == "postgresql":
        return "DOUBLE PRECISION"
    return declared


def upgrade() -> None:
    bind = op.get_bind()
    existing = {col["name"] for col in sa.inspect(bind).get_columns("waitlist_entries")}
    dialect = bind.dialect.name
    for name, declared in COLUMNS:
        if name not in existing:
            op.execute(
                "ALTER TABLE waitlist_entries ADD COLUMN "
                + name + " " + _ddl_type(dialect, declared)
            )


def downgrade() -> None:
    pass  # SQLite cannot drop columns without a table rebuild
