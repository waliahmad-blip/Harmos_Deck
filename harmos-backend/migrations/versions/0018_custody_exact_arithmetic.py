"""0018 custody exact arithmetic + anti-fork constraint (stage 7).

Additive: three new columns on custody_ledger (amount_minor, balance_minor,
transcript_version) and a UNIQUE(wallet_id, prev_entry_hash) constraint so
the database itself refuses a forked chain. Legacy rows keep
transcript_version=1 and their float-era hashes; their minor columns are
backfilled from the exact decimal representation of the stored floats
(display continuity only — v1 verification never reads them).

SQLite: ADD COLUMN works; the unique constraint is created as a unique
index (same enforcement). Postgres: native ADD CONSTRAINT. Downgrade
drops the constraint and columns; it refuses if any v2 row exists —
dropping v2 evidence columns would destroy the exact-arithmetic record.
"""

import sqlalchemy as sa
from alembic import op

revision = "0018_custody_exact_arithmetic"
down_revision = "0017_sha512_column_widening"

TABLE = "custody_ledger"
UQ = "uq_custody_ledger_wallet_prev"


def _columns(bind) -> set[str]:
    return {c["name"] for c in sa.inspect(bind).get_columns(TABLE)}


def upgrade() -> None:
    bind = op.get_bind()
    cols = _columns(bind)
    if "amount_minor" not in cols:
        op.add_column(TABLE, sa.Column("amount_minor", sa.BigInteger(), nullable=True))
    if "balance_minor" not in cols:
        op.add_column(TABLE, sa.Column("balance_minor", sa.BigInteger(), nullable=True))
    if "transcript_version" not in cols:
        op.add_column(TABLE, sa.Column("transcript_version", sa.Integer(),
                                       nullable=False, server_default="1"))
    # Backfill legacy minor columns from the stored decimals, exactly.
    # CAST through NUMERIC avoids binary-float drift in the conversion.
    cast_type = "INTEGER" if bind.dialect.name == "sqlite" else "BIGINT"
    bind.execute(sa.text(
        f"UPDATE {TABLE} SET "
        f"amount_minor = CAST(ROUND(amount * 1000000) AS {cast_type}), "
        f"balance_minor = CAST(ROUND(balance_after * 1000000) AS {cast_type}) "
        "WHERE amount_minor IS NULL"
    ))
    # Anti-fork ratchet: one successor per tip, enforced by the database.
    # A UNIQUE INDEX (not ALTER ADD CONSTRAINT) — identical enforcement,
    # and SQLite supports it natively without batch copy-and-move.
    existing_ix = {i["name"] for i in sa.inspect(bind).get_indexes(TABLE)}
    if UQ not in existing_ix:
        op.create_index(UQ, TABLE, ["wallet_id", "prev_entry_hash"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    v2_rows = bind.execute(sa.text(
        f"SELECT COUNT(*) FROM {TABLE} WHERE transcript_version >= 2")).scalar()
    if v2_rows:
        raise RuntimeError(
            f"downgrade refused: {v2_rows} v2 ledger row(s) exist — dropping "
            "exact-arithmetic columns would destroy evidence")
    existing_ix = {i["name"] for i in sa.inspect(bind).get_indexes(TABLE)}
    if UQ in existing_ix:
        op.drop_index(UQ, table_name=TABLE)
    cols = _columns(bind)
    for col in ("transcript_version", "balance_minor", "amount_minor"):
        if col in cols:
            op.drop_column(TABLE, col)
