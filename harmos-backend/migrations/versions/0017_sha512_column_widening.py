"""0017 SHA-512 column widening (stage 8, founder-approved 2026-11-18).

54 columns across 28 tables carried String(64) while their writers produce
SHA-512 128-hex. SQLite ignores VARCHAR lengths and hid the defect; Postgres
rejects the inserts. This migration widens those columns to String(128).

Additive only: widening a VARCHAR is metadata-only on Postgres (no rewrite,
no data loss). Two client-declared upload hashes (bazar content_sha256 /
payload_sha256) convert to SHA-512 at the schema boundary in the same wave;
their columns widen here. Columns that legitimately hold 64-hex SHA-256
(OTS proof_sha256, legacy manifest_sha256) or short identifiers are NOT
touched.

Downgrade refuses when any row already carries a value longer than 64 —
shrinking would truncate evidence. That is a deliberate one-way door for
data safety, not an oversight.
"""

import sqlalchemy as sa
from alembic import op

revision = "0017_sha512_column_widening"
down_revision = "0016_legacy_receipt_checkpoints"

# table -> columns widened to 128
WIDEN: dict[str, list[str]] = {
    "ask_queries": ["question_hash", "normalized_hash", "answer_hash"],
    "ask_claims": ["text_hash"],
    "ask_evidence": ["url_hash", "snippet_hash"],
    "ask_verdicts": ["repair_hash"],
    "ask_receipts": ["question_hash", "answer_hash", "evidence_root",
                     "merkle_root", "prev_hash", "receipt_hash"],
    "ask_watches": ["last_evidence_root"],
    "ask_query_cache": ["normalized_hash", "answer_hash", "evidence_root"],
    "epoch_anchors": ["merkle_root", "leaf_set_digest"],
    "synod_transcripts": ["merkle_leaf_hash"],
    "chronicle_audit_events": ["previous_leaf_hash", "leaf_hash"],
    "execution_receipts": ["code_manifest_hash", "merkle_leaf_hash"],
    "proxy_api_keys": ["key_sha256"],
    "proxy_receipts": ["manifest_hash", "response_hash", "merkle_root",
                       "prev_hash", "receipt_hash"],
    "bazar_heralds": ["phone_sha256"],
    "bazar_otp_codes": ["code_sha256"],
    "bazar_listings": ["manifest_hash"],
    "bazar_listing_photos": ["content_sha256"],
    "bazar_deals": ["chain_head"],
    "bazar_deal_events": ["prev_leaf_hash", "leaf_hash"],
    "bazar_deal_messages": ["body_sha256", "leaf_hash"],
    "bazar_payment_proofs": ["content_sha256", "leaf_hash"],
    "bazar_digital_deliveries": ["payload_sha256", "delivered_leaf_hash"],
    "bazar_dispute_rulings": ["transcript_hash", "ruling_hash"],
    "bazar_vouches": ["note_sha256"],
    "bazar_notifications": ["prev_hash", "content_hash"],
    "verdict_evidence": ["evidence_hash"],
    "verdict_records": ["evidence_merkle", "prev_chain_hash", "chain_hash"],
    "custody_ledger": ["prev_entry_hash", "entry_hash"],
}


def _tables(bind) -> set[str]:
    return set(sa.inspect(bind).get_table_names())


def _columns(bind, table: str) -> dict:
    return {c["name"]: c for c in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    """Widen every listed column to VARCHAR(128). Idempotent, additive.

    SQLite ignores VARCHAR lengths and cannot ALTER COLUMN TYPE; on SQLite
    this migration is a correct no-op (the widened models already govern
    new databases via create_all). Postgres gets the real metadata-only
    ALTERs. Dialect-awareness, not a fallback.
    """
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        return
    existing = _tables(bind)
    for table, columns in WIDEN.items():
        if table not in existing:
            # Table absent (fresh DB created by create_all already has the
            # widened models). Nothing to alter.
            continue
        present = _columns(bind, table)
        for column in columns:
            if column not in present:
                continue
            coltype = present[column]["type"]
            length = getattr(coltype, "length", None)
            if length is not None and length >= 128:
                continue
            op.alter_column(
                table, column,
                existing_type=sa.String(length or 64),
                type_=sa.String(128),
                existing_nullable=present[column]["nullable"],
            )


def downgrade() -> None:
    """Shrink back to VARCHAR(64) ONLY when no value would be truncated.

    No-op on SQLite (lengths are not enforced there; nothing to shrink).
    """
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        return
    existing = _tables(bind)
    for table, columns in WIDEN.items():
        if table not in existing:
            continue
        present = _columns(bind, table)
        for column in columns:
            if column not in present:
                continue
            long_rows = bind.execute(
                sa.text(f"SELECT COUNT(*) FROM {table} WHERE LENGTH({column}) > 64")
            ).scalar()
            if long_rows:
                raise RuntimeError(
                    f"downgrade refused: {table}.{column} holds {long_rows} "
                    "value(s) longer than 64 — shrinking would truncate evidence"
                )
            op.alter_column(
                table, column,
                existing_type=sa.String(128),
                type_=sa.String(64),
                existing_nullable=present[column]["nullable"],
            )
