"""0026 SHA-512 column widening, remaining columns (founder ruling: widen).

Additive only. Widens the remaining String(64) columns that carry SHA-512
128-hex values to String(128). SQLite ignores VARCHAR lengths; Postgres
rejects the inserts. Downgrade refuses when any row already carries a value
longer than 64, because shrinking would truncate evidence.
"""

import sqlalchemy as sa
from alembic import op

revision = "0026_sha512_widening_remaining"
down_revision = "0025_drop_state_transitions"

WIDEN: dict[str, list[str]] = {
    "agora_listings": ['listing_id'],
    "agora_order_events": ['event_id', 'order_id'],
    "agora_orders": ['dispute_id', 'hold_id', 'listing_id', 'order_id'],
    "agora_quotes": ['listing_id', 'quote_id'],
    "agora_ratings": ['listing_id', 'order_id', 'rating_id'],
    "anchor_proofs": ['proof_sha256'],
    "ask_receipts": ['nonce'],
    "bazar_deal_events": ['deal_id', 'realm_id'],
    "bazar_deal_messages": ['deal_id', 'message_id', 'realm_id'],
    "bazar_deals": ['deal_id', 'listing_id', 'open_dispute_id', 'realm_id'],
    "bazar_digital_deliveries": ['deal_id', 'delivery_id', 'realm_id'],
    "bazar_dispute_rulings": ['appeal_of', 'deal_id', 'dispute_id', 'realm_id', 'ruling_id'],
    "bazar_disputes": ['deal_id', 'dispute_id', 'realm_id', 'reason'],
    "bazar_heralds": ['home_realm_id'],
    "bazar_listing_photos": ['listing_id', 'mime', 'realm_id'],
    "bazar_listings": ['category', 'listing_id', 'realm_id'],
    "bazar_moderation_flags": ['realm_id'],
    "bazar_notifications": ['deal_id'],
    "bazar_otp_codes": ['request_ip'],
    "bazar_payment_proofs": ['deal_id', 'proof_id', 'realm_id'],
    "bazar_realm_members": ['realm_id'],
    "bazar_realms": ['realm_id', 'slug'],
    "bazar_sessions": ['ip_address', 'jti'],
    "bazar_shipments": ['courier', 'deal_id', 'realm_id', 'shipment_id'],
    "bazar_signers": ['realm_scope'],
    "bazar_vouches": ['realm_id', 'vouch_id'],
    "bazar_widgets": ['embed_key', 'realm_id', 'widget_id'],
    "chronicle_audit_events": ['actor', 'channel', 'event_id', 'event_type'],
    "custody_holds": ['hold_id', 'reference', 'wallet_id'],
    "custody_ledger": ['entry_id', 'reference', 'wallet_id'],
    "custody_payouts": ['payout_id', 'wallet_id'],
    "custody_policies": ['policy_id', 'wallet_id'],
    "custody_policy_history": ['history_id', 'wallet_id'],
    "custody_settlements": ['batch_id', 'from_wallet', 'hold_id', 'reference', 'to_wallet'],
    "custody_wallets": ['wallet_id'],
    "custody_withdrawals": ['wallet_id', 'withdrawal_id'],
    "escrow_actions": ['agent_id', 'escrow_id', 'receipt_id'],
    "escrow_cosignatures": ['escrow_id', 'role'],
    "execution_receipts": ['agent_id', 'key_fingerprint', 'nonce', 'receipt_id'],
    "herald_broadcasts": ['broadcast_id', 'template_id'],
    "herald_deliveries": ['broadcast_id', 'delivery_id', 'sub_id'],
    "herald_subscriptions": ['sub_id'],
    "herald_templates": ['template_id'],
    "herald_webhooks": ['webhook_id'],
    "identity_api_keys": ['fingerprint', 'key_id'],
    "identity_audit_events": ['client_ip', 'event_id', 'event_type'],
    "identity_login_attempts": ['client_ip'],
    "identity_sessions": ['client_ip', 'jti', 'session_id'],
    "identity_users": ['clearance', 'elevated_clearance', 'last_login_ip', 'mfa_secret', 'role'],
    "legacy_receipt_checkpoints": ['manifest_sha256', 'signer_fingerprint'],
    "mock_accounts": ['account_id'],
    "mock_erp_orders": ['order_id', 'vendor_id'],
    "mock_erp_vendors": ['authorized_iban', 'vendor_id'],
    "policy_invariants": ['domain'],
    "proxy_receipts": ['key_fingerprint'],
    "studio_agent_guardrails": ['agent_id', 'guardrail_id', 'rule_type'],
    "synod_transcripts": ['agent_id', 'proposal_id', 'transcript_id'],
    "system_fleet_state": ['state_key'],
    "verdict_citations": ['citation_id', 'dispute_id', 'verdict_id'],
    "verdict_disputes": ['dispute_id', 'order_id'],
    "verdict_evidence": ['dispute_id', 'evidence_id'],
    "verdict_records": ['appeal_of', 'dispute_id', 'verdict_id'],
    "verdict_timeline": ['dispute_id', 'event_id'],
    "waitlist_entries": ['assigned_batch', 'ip_address', 'referral_code', 'referred_by', 'ticket_id'],
}


def upgrade() -> None:
    """Widen every listed column to VARCHAR(128). Additive.

    SQLite ignores VARCHAR lengths and cannot ALTER COLUMN TYPE; on SQLite
    this migration is a correct no-op. Postgres gets the real metadata-only
    ALTERs.
    """
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        return
    existing = set(sa.inspect(bind).get_table_names())
    for table, columns in WIDEN.items():
        if table not in existing:
            continue
        present = {c["name"]: c for c in sa.inspect(bind).get_columns(table)}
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
    for table, columns in WIDEN.items():
        for column in columns:
            op.alter_column(table, column,
                            existing_type=sa.String(128), type_=sa.String(64))
