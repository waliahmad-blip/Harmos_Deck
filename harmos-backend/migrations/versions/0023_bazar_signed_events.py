"""0023 signed bazar deal events + signer registry (stage 7c).

Additive: envelope columns on bazar_deal_events (NULL = legacy unsigned),
bazar_signers registry table. Legacy rows are never backfilled — NULL
envelope means NONE evidence, honestly. Downgrade refuses if any signed
event or registered signer exists.
"""

import sqlalchemy as sa
from alembic import op

revision = "0023_bazar_signed_events"
down_revision = "0022_bazar_state_transitions"

EVENTS = "bazar_deal_events"
SIGNERS = "bazar_signers"

ENVELOPE_COLS = (
    ("envelope_version", sa.String(48)),
    ("algorithm_id", sa.String(16)),
    ("digest_algorithm", sa.String(16)),
    ("key_class", sa.String(8)),
    ("key_id", sa.String(128)),
    ("actor_type", sa.String(16)),
    ("actor_assertion_digest", sa.String(128)),
    ("occurred_at", sa.String(40)),
    ("recorded_at", sa.String(40)),
    ("payload_digest", sa.String(128)),
    ("state_schema_version", sa.Integer()),
    ("old_state_hash", sa.String(128)),
    ("new_state_hash", sa.String(128)),
    ("signature_hex", sa.String(9254)),
)


def _cols(bind, table):
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def _tables(bind):
    return set(sa.inspect(bind).get_table_names())


def upgrade() -> None:
    bind = op.get_bind()
    present = _cols(bind, EVENTS)
    for name, coltype in ENVELOPE_COLS:
        if name not in present:
            op.add_column(EVENTS, sa.Column(name, coltype, nullable=True))
    if SIGNERS not in _tables(bind):
        op.create_table(
            SIGNERS,
            sa.Column("key_id", sa.String(128), primary_key=True),
            sa.Column("public_key_hex", sa.String(5184), nullable=False),
            sa.Column("key_class", sa.String(8), nullable=False),
            sa.Column("realm_scope", sa.String(64), nullable=False),
            sa.Column("sequence", sa.Integer(), nullable=False),
            sa.Column("valid_from", sa.String(40), nullable=False),
            sa.Column("valid_until", sa.String(40), nullable=False),
            sa.Column("delegation_body_json", sa.Text(), nullable=False),
            sa.Column("delegation_signature_hex", sa.String(9254), nullable=False),
            sa.Column("status", sa.String(16), nullable=False, server_default="ACTIVE"),
            sa.Column("created_at", sa.Float(), nullable=False),
        )
        op.create_index("ix_bazar_signers_status", SIGNERS, ["status"])


def downgrade() -> None:
    bind = op.get_bind()
    signed = bind.execute(sa.text(
        f"SELECT COUNT(*) FROM {EVENTS} WHERE signature_hex IS NOT NULL")).scalar()
    signers = bind.execute(sa.text(
        f"SELECT COUNT(*) FROM {SIGNERS}")).scalar() if SIGNERS in _tables(bind) else 0
    if signed or signers:
        raise RuntimeError(
            f"downgrade refused: {signed} signed event(s), {signers} signer(s) — "
            "evidence and trust registrations cannot be dropped")
    if SIGNERS in _tables(bind):
        op.drop_table(SIGNERS)
    present = _cols(bind, EVENTS)
    for name, _ in reversed(ENVELOPE_COLS):
        if name in present:
            op.drop_column(EVENTS, name)
