"""add seal_batches table and batch_id on seal_events

S7: append_batch groups N events under one batch identity. Each
individual event carries batch_id (for lookup). One BATCH_SEALED event
per (plane, object_type, epoch_day) carries the batch_root in its
signed payload. seal_batches is the convenience index.

Revision ID: d8e1c4f7a9b2
Revises: c3f9a1d7e2b4
"""
from alembic import op
import sqlalchemy as sa

revision = 'd8e1c4f7a9b2'
down_revision = 'c3f9a1d7e2b4'


def upgrade() -> None:
    with op.batch_alter_table('seal_events') as batch:
        batch.add_column(sa.Column('batch_id', sa.String(128), nullable=True))
    op.create_index('ix_seal_events_batch_id', 'seal_events', ['batch_id'])

    op.create_table(
        'seal_batches',
        sa.Column('batch_id', sa.String(128), primary_key=True),
        sa.Column('plane', sa.String(32), nullable=False),
        sa.Column('object_type', sa.String(48), nullable=False),
        sa.Column('epoch_day', sa.Integer(), nullable=False),
        sa.Column('batch_root', sa.String(128), nullable=False),
        sa.Column('event_count', sa.Integer(), nullable=False),
        sa.Column('stream_id', sa.String(64), nullable=False),
        sa.Column('sealed_at', sa.String(40), nullable=False),
        sa.UniqueConstraint('plane', 'object_type', 'epoch_day', 'batch_id',
                            name='uq_seal_batches_identity'),
    )
    op.create_index('ix_seal_batches_plane_day', 'seal_batches',
                    ['plane', 'object_type', 'epoch_day'])


def downgrade() -> None:
    op.drop_index('ix_seal_batches_plane_day', 'seal_batches')
    op.drop_table('seal_batches')
    op.drop_index('ix_seal_events_batch_id', 'seal_events')
    with op.batch_alter_table('seal_events') as batch:
        batch.drop_column('batch_id')
