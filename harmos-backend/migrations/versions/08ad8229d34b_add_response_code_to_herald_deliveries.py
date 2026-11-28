"""add response_code to herald_deliveries

Revision ID: 08ad8229d34b
Revises: 9a59d32daa67
"""
from alembic import op
import sqlalchemy as sa

revision = '08ad8229d34b'
down_revision = '9a59d32daa67'


def upgrade() -> None:
    with op.batch_alter_table('herald_deliveries') as batch:
        batch.add_column(sa.Column('response_code', sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('herald_deliveries') as batch:
        batch.drop_column('response_code')
