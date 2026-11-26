"""add escrow_actions resolution columns

resolve_escrow writes resolved_at, resolved_by, resolution_notes but
the model never had them. Setting a Python attribute on a SQLAlchemy
instance succeeds silently; the DB row never got the value. This
migration makes the write real.

Revision ID: c3f9a1d7e2b4
Revises: b41d7c2e5a93
"""
from alembic import op
import sqlalchemy as sa

revision = 'c3f9a1d7e2b4'
down_revision = 'b41d7c2e5a93'


def upgrade() -> None:
    with op.batch_alter_table('escrow_actions') as batch:
        batch.add_column(sa.Column('resolved_at', sa.String(40), nullable=True))
        batch.add_column(sa.Column('resolved_by', sa.String(128), nullable=True))
        batch.add_column(sa.Column('resolution_notes', sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('escrow_actions') as batch:
        batch.drop_column('resolution_notes')
        batch.drop_column('resolved_by')
        batch.drop_column('resolved_at')
