"""HARMOS epoch anchors and OpenTimestamps calendar proofs.

``epoch_anchors`` holds one row per sealed daily epoch whose receipt digests
were hashed into a Merkle root and submitted to OpenTimestamps calendars: the
root, its domain-separation convention, the receipt set digest, the calendar
URLs submitted to, and the submission lifecycle. ``anchor_proofs`` holds one
row per calendar response: the exact bytes returned, their digest and length,
the attestations observed at insert time, and the Bitcoin block height the
proof later resolves to.

``status`` and ``block_height`` are separate because resolution is asynchronous:
an anchor is first pending (or failed) with no Bitcoin height, and only a
completed anchor has one. Keeping ``block_height`` nullable avoids overloading
``status`` with a persisted resolution fact; no CHECK constraint is declared
here, so a complete row with a NULL height is allowed by the schema and the
"complete implies height" rule is enforced by the writer, not the table.
"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0014_anchors_proofs"
down_revision = "0012_waitlist_created_epoch"
branch_labels = None
depends_on = None
# 0013 is deliberately skipped: it is reserved for an offline queue. Do not use it.


def upgrade():
    op.create_table(
        "epoch_anchors",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("anchor_id", sa.String(length=40), nullable=False),
        sa.Column("epoch_day", sa.Integer(), nullable=False),
        sa.Column("merkle_root", sa.String(length=64), nullable=False),
        sa.Column("root_domain", sa.String(length=48), nullable=False),
        sa.Column("receipt_count", sa.Integer(), nullable=False),
        sa.Column("leaf_set_digest", sa.String(length=64), nullable=False),
        sa.Column("calendar_urls", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("block_height", sa.Integer(), nullable=True),
        sa.Column("submitted_at", sa.Float(), nullable=False),
        sa.Column("completed_at", sa.Float(), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.UniqueConstraint("anchor_id"),
        sa.UniqueConstraint("epoch_day"),
    )
    op.create_index("ix_epoch_anchors_epoch_day", "epoch_anchors", ["epoch_day"], unique=False)
    op.create_index("ix_epoch_anchors_status", "epoch_anchors", ["status", "submitted_at"], unique=False)

    # The FK below is enforced. harmos.database binds PRAGMA foreign_keys=ON to the connect
    # event of every engine it builds, and scripts/anchor_epoch.py -- the only writer of
    # anchor_proofs -- builds through that factory. Guarded by
    # test_orphan_anchor_proof_is_refused_by_the_database.
    #
    # It is still no substitute for a check in application code: the pragma is per
    # connection, so any future tool that opens its own sqlite3 handle is inert again
    # unless it asks for enforcement.
    op.create_table(
        "anchor_proofs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("proof_id", sa.String(length=40), nullable=False),
        sa.Column(
            "anchor_id",
            sa.String(length=40),
            sa.ForeignKey("epoch_anchors.anchor_id"),
            nullable=False,
        ),
        sa.Column("calendar_url", sa.String(length=255), nullable=False),
        sa.Column("proof_format", sa.String(length=24), nullable=False),
        sa.Column("proof_bytes", sa.LargeBinary(), nullable=False),
        sa.Column("proof_sha256", sa.String(length=64), nullable=False),
        sa.Column("proof_bytes_len", sa.Integer(), nullable=False),
        sa.Column("pending_attestations", sa.Integer(), nullable=False),
        sa.Column("bitcoin_height", sa.Integer(), nullable=True),
        sa.Column("received_at", sa.Float(), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.UniqueConstraint("proof_id"),
        sa.UniqueConstraint("anchor_id", "calendar_url"),
    )
    op.create_index("ix_anchor_proofs_anchor_id", "anchor_proofs", ["anchor_id"], unique=False)


def downgrade():
    # Reverse dependency order: child proofs first, parent anchors second.
    # SQLite drops the ix_* indexes implicitly with their tables.
    op.drop_table("anchor_proofs")
    op.drop_table("epoch_anchors")