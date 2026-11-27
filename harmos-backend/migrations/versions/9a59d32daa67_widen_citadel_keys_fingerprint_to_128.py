"""widen citadel_keys fingerprint to 128

Widening migrations 0017/0026 hit identity_api_keys.key_id and
ask_claims.text_hash but missed citadel_keys.fingerprint. A SHA-512
fingerprint is 128 hex chars; at 64 it truncates or fails on write.

Revision ID: 9a59d32daa67
Revises: d8e1c4f7a9b2
"""
from alembic import op
import sqlalchemy as sa

revision = '9a59d32daa67'
down_revision = 'd8e1c4f7a9b2'


def upgrade() -> None:
    with op.batch_alter_table('citadel_keys') as batch:
        batch.alter_column('fingerprint',
                           existing_type=sa.String(64),
                           type_=sa.String(128),
                           existing_nullable=True)


def downgrade() -> None:
    with op.batch_alter_table('citadel_keys') as batch:
        batch.alter_column('fingerprint',
                           existing_type=sa.String(128),
                           type_=sa.String(64),
                           existing_nullable=True)
