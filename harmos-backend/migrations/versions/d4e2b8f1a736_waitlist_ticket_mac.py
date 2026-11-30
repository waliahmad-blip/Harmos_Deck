"""waitlist_entries.ticket_mac — the model declared it, no migration created it

Revision ID: d4e2b8f1a736
Revises: c3f1a7d94e20
Create Date: 2026-11-30

WaitlistEntry.ticket_mac (models/core.py:118) is a nullable Text column that
no migration ever created. Hydration catches the resulting OperationalError and
logs a warning, so the gateway boots — but the waitlist plane is silently dead
on any database built by the chain.
"""
from alembic import op
import sqlalchemy as sa

revision = "d4e2b8f1a736"
down_revision = "c3f1a7d94e20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "waitlist_entries",
        sa.Column("ticket_mac", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("waitlist_entries", "ticket_mac")
