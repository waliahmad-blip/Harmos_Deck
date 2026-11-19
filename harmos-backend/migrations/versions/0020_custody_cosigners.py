"""0020 custody cosigner registry + withdrawal signature column (stage 7b).

Additive: one new table and one nullable column. Downgrade drops both;
it refuses if any withdrawal carries a cosign signature — dropping signed
evidence is never allowed.
"""

import sqlalchemy as sa
from alembic import op

revision = "0020_custody_cosigners"
down_revision = "0019_rate_windows"

TABLE = "custody_cosigners"


def _tables(bind) -> set[str]:
    return set(sa.inspect(bind).get_table_names())


def _cols(bind, table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if TABLE not in _tables(bind):
        op.create_table(
            TABLE,
            sa.Column("signer_id", sa.String(128), primary_key=True),
            sa.Column("tenant_id", sa.String(128), nullable=False),
            sa.Column("public_key_hex", sa.String(5184), nullable=False),
            sa.Column("status", sa.String(32), nullable=False, server_default="ACTIVE"),
            sa.Column("created_at", sa.String(40), nullable=False),
            sa.Column("revoked_at", sa.String(40), nullable=True),
        )
        op.create_index("ix_custody_cosigners_tenant", TABLE, ["tenant_id"])
    if "cosign_signature_hex" not in _cols(bind, "custody_withdrawals"):
        op.add_column("custody_withdrawals",
                      sa.Column("cosign_signature_hex", sa.String(9254), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    signed = bind.execute(sa.text(
        "SELECT COUNT(*) FROM custody_withdrawals "
        "WHERE cosign_signature_hex IS NOT NULL")).scalar()
    if signed:
        raise RuntimeError(
            f"downgrade refused: {signed} withdrawal(s) carry cosign signatures")
    if "cosign_signature_hex" in _cols(bind, "custody_withdrawals"):
        op.drop_column("custody_withdrawals", "cosign_signature_hex")
    if TABLE in _tables(bind):
        op.drop_table(TABLE)
