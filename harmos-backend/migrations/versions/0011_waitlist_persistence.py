"""Waitlist persistence — nine columns the record carries, the table does not."""
from __future__ import annotations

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


def upgrade() -> None:
    conn = op.get_bind()
    existing = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(waitlist_entries)")}
    for name, ddl in COLUMNS:
        if name not in existing:
            op.execute("ALTER TABLE waitlist_entries ADD COLUMN " + name + " " + ddl)


def downgrade() -> None:
    pass  # SQLite cannot drop columns without a table rebuild
