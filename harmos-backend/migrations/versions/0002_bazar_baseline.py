# -*- coding: utf-8 -*-
"""Harmos Bazar — sealed market baseline (Phases 1-6 schema).

Creates the eighteen bazar tables that back the sealed market layer:

  bazar_realms                realm tenants (branding, rules, fee config)
  bazar_realm_members         realm roster (per-realm role, global passport)
  bazar_heralds               global trader identity (Verdict, tier)
  bazar_otp_codes             WhatsApp OTP challenges (SHA-256 digests)
  bazar_sessions              herald sessions (JWT jti binding)
  bazar_listings              items for sale (physical + digital, versioned)
  bazar_listing_photos        listing media (R2 key + content hash)
  bazar_deals                 sealed deal state machine (the heart)
  bazar_deal_events           per-deal merkle chain (sealed leaves)
  bazar_deal_messages         in-deal sealed chat
  bazar_payment_proofs        sealed payment evidence (PII-masked)
  bazar_shipments             courier + tracking timelines
  bazar_digital_deliveries    sealed digital delivery state
  bazar_disputes              dispute cases (3-tier automated court)
  bazar_dispute_rulings       sealed rulings (ward votes, appeals)
  bazar_vouches               reputation staking (+1 / -3)
  bazar_widgets               embeddable Verdict badge keys
  bazar_notification_prefs    per-herald channel + event preferences

Phase-0 locks encoded in this schema:

* ``realm_id`` on EVERY bazar table — multi-tenancy is not retrofittable.
* Fee columns exist but every realm is created with ``fees_enabled=False``;
  the 70/20/10 engine is armed-but-disabled until the sealed flip notice.
* No column stores money movement, raw OTP codes, raw session tokens, or
  unmasked payment PII — hashes and masked projections only.

This baseline is additive: it runs against the existing identity/economy
schema without touching it, and mirrors ``models/bazar.py`` field-for-field.

Revision ID: 0002_bazar_baseline
Revises: 0001_identity_baseline
Create Date: 2026-10-14

USPTO Patent #63/915,788
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0002_bazar_baseline"
down_revision = "0001_identity_baseline"
branch_labels = None
depends_on = None


# ==============================================================================
# TABLE MANIFEST — consumed by contract tests and the Sentinel schema report
# ==============================================================================

BAZAR_TABLES = [
    "bazar_realms",
    "bazar_realm_members",
    "bazar_heralds",
    "bazar_otp_codes",
    "bazar_sessions",
    "bazar_listings",
    "bazar_listing_photos",
    "bazar_deals",
    "bazar_deal_events",
    "bazar_deal_messages",
    "bazar_payment_proofs",
    "bazar_shipments",
    "bazar_digital_deliveries",
    "bazar_disputes",
    "bazar_dispute_rulings",
    "bazar_vouches",
    "bazar_widgets",
    "bazar_notification_prefs",
]

# Tables legitimately without realm_id (global auth plane + keyed-by-herald
# prefs + the realm registry itself). Every other bazar table MUST carry
# realm_id — the invariant check in upgrade() enforces this mechanically.
REALMLESS_TABLES = {
    "bazar_heralds",
    "bazar_otp_codes",
    "bazar_sessions",
    "bazar_notification_prefs",
    "bazar_realms",
}

# Every index this revision creates, as data — the contract test
# ``test_bazar_indexes_present`` walks this manifest after upgrade so a
# silently dropped index fails CI instead of degrading query plans in prod.
BAZAR_INDEXES = [
    "ix_bazar_realms_slug",
    "ix_bazar_realms_realm_type",
    "ix_bazar_realms_status",
    "ix_bazar_realms_owner_herald_id",
    "ix_bazar_realms_type_status",
    "ix_bazar_realm_members_realm_id",
    "ix_bazar_realm_members_herald_id",
    "ix_bazar_realm_members_is_active",
    "ix_bazar_realm_members_unique",
    "ix_bazar_realm_members_herald",
    "ix_bazar_heralds_phone_e164",
    "ix_bazar_heralds_phone_sha256",
    "ix_bazar_heralds_tier",
    "ix_bazar_heralds_verdict",
    "ix_bazar_heralds_ofac_cleared",
    "ix_bazar_heralds_status",
    "ix_bazar_heralds_verdict_active",
    "ix_bazar_otp_codes_phone_e164",
    "ix_bazar_otp_phone_created",
    "ix_bazar_sessions_jti",
    "ix_bazar_sessions_herald_id",
    "ix_bazar_sessions_herald_active",
    "ix_bazar_listings_realm_id",
    "ix_bazar_listings_seller_herald_id",
    "ix_bazar_listings_category",
    "ix_bazar_listings_listing_type",
    "ix_bazar_listings_country",
    "ix_bazar_listings_status",
    "ix_bazar_listings_realm_status",
    "ix_bazar_listings_type_status",
    "ix_bazar_listings_price",
    "ix_bazar_listing_photos_listing_id",
    "ix_bazar_listing_photos_realm_id",
    "ix_bazar_listing_photos_content_sha256",
    "ix_bazar_listing_photos_order",
    "ix_bazar_deals_deal_no",
    "ix_bazar_deals_realm_id",
    "ix_bazar_deals_listing_id",
    "ix_bazar_deals_seller_herald_id",
    "ix_bazar_deals_buyer_herald_id",
    "ix_bazar_deals_state",
    "ix_bazar_deals_realm_state",
    "ix_bazar_deals_seller_state",
    "ix_bazar_deals_buyer_state",
    "ix_bazar_deals_no",
    "ix_bazar_deal_events_deal_id",
    "ix_bazar_deal_events_realm_id",
    "ix_bazar_deal_events_event_type",
    "ix_bazar_deal_events_leaf_hash",
    "ix_bazar_deal_events_chain",
    "ix_bazar_deal_events_type_ts",
    "ix_bazar_deal_messages_message_id",
    "ix_bazar_deal_messages_deal_id",
    "ix_bazar_deal_messages_realm_id",
    "ix_bazar_deal_messages_sender",
    "ix_bazar_deal_messages_deal_ts",
    "ix_bazar_payment_proofs_proof_id",
    "ix_bazar_payment_proofs_deal_id",
    "ix_bazar_payment_proofs_realm_id",
    "ix_bazar_payment_proofs_uploader",
    "ix_bazar_payment_proofs_content_sha256",
    "ix_bazar_payment_proofs_deal",
    "ix_bazar_shipments_shipment_id",
    "ix_bazar_shipments_deal_id",
    "ix_bazar_shipments_realm_id",
    "ix_bazar_shipments_tracking_no",
    "ix_bazar_shipments_status",
    "ix_bazar_shipments_deal_status",
    "ix_bazar_digital_deliveries_delivery_id",
    "ix_bazar_digital_deliveries_deal_id",
    "ix_bazar_digital_deliveries_realm_id",
    "ix_bazar_digital_deliveries_payload_sha256",
    "ix_bazar_disputes_dispute_id",
    "ix_bazar_disputes_deal_id",
    "ix_bazar_disputes_realm_id",
    "ix_bazar_disputes_opened_by",
    "ix_bazar_disputes_tier",
    "ix_bazar_disputes_state",
    "ix_bazar_disputes_realm_state",
    "ix_bazar_disputes_tier_state",
    "ix_bazar_dispute_rulings_ruling_id",
    "ix_bazar_dispute_rulings_dispute_id",
    "ix_bazar_dispute_rulings_deal_id",
    "ix_bazar_dispute_rulings_realm_id",
    "ix_bazar_vouches_vouch_id",
    "ix_bazar_vouches_realm_id",
    "ix_bazar_vouches_voucher",
    "ix_bazar_vouches_vouchee",
    "ix_bazar_vouches_status",
    "ix_bazar_vouches_pair",
    "ix_bazar_vouches_vouchee_status",
    "ix_bazar_widgets_widget_id",
    "ix_bazar_widgets_realm_id",
    "ix_bazar_widgets_herald_id",
    "ix_bazar_widgets_embed_key",
]


def rebuild_listings_fts(bind) -> int:
    """Rebuild the SQLite FTS index from the canonical listings table.

    Used by dev tooling after bulk fixture loads and by the Sentinel
    recovery playbook if the index ever drifts. Returns rows reindexed.
    No-op (returns 0) on PostgreSQL — the cloud path lives in migration
    0003 and never drifts because it is a maintained generated column.
    """
    if bind.dialect.name != "sqlite":
        return 0
    bind.execute(sa.text("DELETE FROM bazar_listings_fts"))
    bind.execute(
        sa.text(
            """
            INSERT INTO bazar_listings_fts
                (listing_id, realm_id, title, description, category)
            SELECT listing_id, realm_id, title,
                   COALESCE(description, ''), COALESCE(category, '')
            FROM bazar_listings
            WHERE status != 'removed'
            """
        )
    )
    return bind.execute(sa.text("SELECT COUNT(*) FROM bazar_listings_fts")).scalar()


def upgrade() -> None:
    # ── bazar_realms ────────────────────────────────────────────────────
    op.create_table(
        "bazar_realms",
        sa.Column("realm_id", sa.String(length=64), primary_key=True),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("tagline", sa.String(length=256), nullable=True),
        sa.Column("realm_type", sa.String(length=16), nullable=False, server_default="p2p"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
        sa.Column("owner_herald_id", sa.String(length=32), nullable=False),
        sa.Column("accent", sa.String(length=8), nullable=False, server_default="#00E5FF"),
        sa.Column("banner_r2_key", sa.String(length=256), nullable=True),
        sa.Column("inspection_hours", sa.Integer(), nullable=False, server_default="72"),
        sa.Column("ship_within_hours", sa.Integer(), nullable=False, server_default="48"),
        sa.Column("tier2_escalation_usd", sa.Float(), nullable=False, server_default="500"),
        sa.Column("dispute_bond_usd", sa.Float(), nullable=False, server_default="5"),
        sa.Column("digital_auto_complete", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("fees_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("fee_seal_usd", sa.Float(), nullable=False, server_default="0.1"),
        sa.Column("free_seals_per_month", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("fee_escrow_pct", sa.Float(), nullable=False, server_default="1.5"),
        sa.Column("split_owner_pct", sa.Float(), nullable=False, server_default="70"),
        sa.Column("split_treasury_pct", sa.Float(), nullable=False, server_default="20"),
        sa.Column("split_network_pct", sa.Float(), nullable=False, server_default="10"),
        sa.Column("fee_flip_notice_at", sa.Float(), nullable=True),
        sa.Column("realm_score", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("member_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sealed_deal_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dispute_rate_bps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("settings", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
        sa.Column("activated_at", sa.Float(), nullable=True),
    )
    op.create_index("ix_bazar_realms_slug", "bazar_realms", ["slug"], unique=True)
    op.create_index("ix_bazar_realms_realm_type", "bazar_realms", ["realm_type"])
    op.create_index("ix_bazar_realms_status", "bazar_realms", ["status"])
    op.create_index("ix_bazar_realms_owner_herald_id", "bazar_realms", ["owner_herald_id"])
    op.create_index("ix_bazar_realms_type_status", "bazar_realms", ["realm_type", "status"])

    # ── bazar_realm_members ─────────────────────────────────────────────
    op.create_table(
        "bazar_realm_members",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("herald_id", sa.String(length=32), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False, server_default="member"),
        sa.Column("realm_deal_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("realm_vouch_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("joined_at", sa.Float(), nullable=False),
        sa.Column("removed_at", sa.Float(), nullable=True),
        sa.Column("removed_reason", sa.String(length=256), nullable=True),
    )
    op.create_index("ix_bazar_realm_members_realm_id", "bazar_realm_members", ["realm_id"])
    op.create_index("ix_bazar_realm_members_herald_id", "bazar_realm_members", ["herald_id"])
    op.create_index("ix_bazar_realm_members_is_active", "bazar_realm_members", ["is_active"])
    op.create_index("ix_bazar_realm_members_unique", "bazar_realm_members",
                    ["realm_id", "herald_id"], unique=True)
    op.create_index("ix_bazar_realm_members_herald", "bazar_realm_members",
                    ["herald_id", "is_active"])

    # ── bazar_heralds ───────────────────────────────────────────────────
    op.create_table(
        "bazar_heralds",
        sa.Column("herald_id", sa.String(length=32), primary_key=True),
        sa.Column("phone_e164", sa.String(length=24), nullable=False),
        sa.Column("phone_sha256", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=False),
        sa.Column("avatar_r2_key", sa.String(length=256), nullable=True),
        sa.Column("trade_focus", sa.JSON(), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("tier", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("tier2_verified_at", sa.Float(), nullable=True),
        sa.Column("home_realm_id", sa.String(length=64), nullable=True),
        sa.Column("country_hint", sa.String(length=2), nullable=False, server_default="XX"),
        sa.Column("verdict", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("sealed_deals", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("disputes_lost", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("disputes_won", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("contested_marks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("vouches_received", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("vouches_given", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("seals_used_this_month", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("seals_month_key", sa.String(length=7), nullable=True),
        sa.Column("display_currency", sa.String(length=3), nullable=False, server_default="USD"),
        sa.Column("locale", sa.String(length=8), nullable=False, server_default="en"),
        sa.Column("ofac_cleared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ofac_checked_at", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
        sa.Column("last_active_at", sa.Float(), nullable=True),
    )
    op.create_index("ix_bazar_heralds_phone_e164", "bazar_heralds", ["phone_e164"], unique=True)
    op.create_index("ix_bazar_heralds_phone_sha256", "bazar_heralds", ["phone_sha256"], unique=True)
    op.create_index("ix_bazar_heralds_tier", "bazar_heralds", ["tier"])
    op.create_index("ix_bazar_heralds_verdict", "bazar_heralds", ["verdict"])
    op.create_index("ix_bazar_heralds_ofac_cleared", "bazar_heralds", ["ofac_cleared"])
    op.create_index("ix_bazar_heralds_status", "bazar_heralds", ["status"])
    op.create_index("ix_bazar_heralds_verdict_active", "bazar_heralds", ["verdict", "status"])

    # ── bazar_otp_codes ─────────────────────────────────────────────────
    op.create_table(
        "bazar_otp_codes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("phone_e164", sa.String(length=24), nullable=False),
        sa.Column("code_sha256", sa.String(length=64), nullable=False),
        sa.Column("salt", sa.String(length=32), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False, server_default="whatsapp"),
        sa.Column("wa_message_id", sa.String(length=128), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("consumed_at", sa.Float(), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("request_ip", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_bazar_otp_codes_phone_e164", "bazar_otp_codes", ["phone_e164"])
    op.create_index("ix_bazar_otp_phone_created", "bazar_otp_codes", ["phone_e164", "created_at"])

    # ── bazar_sessions ──────────────────────────────────────────────────
    op.create_table(
        "bazar_sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("herald_id", sa.String(length=32), nullable=False),
        sa.Column("device_label", sa.String(length=128), nullable=True),
        sa.Column("user_agent", sa.String(length=256), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("last_seen_at", sa.Float(), nullable=True),
        sa.Column("revoked_at", sa.Float(), nullable=True),
        sa.Column("revoke_reason", sa.String(length=128), nullable=True),
    )
    op.create_index("ix_bazar_sessions_jti", "bazar_sessions", ["jti"], unique=True)
    op.create_index("ix_bazar_sessions_herald_id", "bazar_sessions", ["herald_id"])
    op.create_index("ix_bazar_sessions_herald_active", "bazar_sessions",
                    ["herald_id", "revoked_at"])

    # ── bazar_listings ──────────────────────────────────────────────────
    op.create_table(
        "bazar_listings",
        sa.Column("listing_id", sa.String(length=64), primary_key=True),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("seller_herald_id", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=True),
        sa.Column("listing_type", sa.String(length=16), nullable=False, server_default="physical"),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="USD"),
        sa.Column("fx_ref", sa.JSON(), nullable=True),
        sa.Column("country", sa.String(length=2), nullable=False, server_default="XX"),
        sa.Column("city", sa.String(length=128), nullable=True),
        sa.Column("ships_worldwide", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("inspection_hours", sa.Integer(), nullable=True),
        sa.Column("accepted_methods", sa.JSON(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("manifest_hash", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
        sa.Column("view_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("deal_link_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
        sa.Column("published_at", sa.Float(), nullable=True),
        sa.Column("removed_at", sa.Float(), nullable=True),
        sa.Column("removed_reason", sa.String(length=256), nullable=True),
    )
    op.create_index("ix_bazar_listings_realm_id", "bazar_listings", ["realm_id"])
    op.create_index("ix_bazar_listings_seller_herald_id", "bazar_listings", ["seller_herald_id"])
    op.create_index("ix_bazar_listings_category", "bazar_listings", ["category"])
    op.create_index("ix_bazar_listings_listing_type", "bazar_listings", ["listing_type"])
    op.create_index("ix_bazar_listings_country", "bazar_listings", ["country"])
    op.create_index("ix_bazar_listings_status", "bazar_listings", ["status"])
    op.create_index("ix_bazar_listings_realm_status", "bazar_listings", ["realm_id", "status"])
    op.create_index("ix_bazar_listings_type_status", "bazar_listings", ["listing_type", "status"])
    op.create_index("ix_bazar_listings_price", "bazar_listings", ["currency", "price"])

    # ── bazar_listing_photos ────────────────────────────────────────────
    op.create_table(
        "bazar_listing_photos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("listing_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("r2_key", sa.String(length=256), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("mime", sa.String(length=64), nullable=False, server_default="image/jpeg"),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_listing_photos_listing_id", "bazar_listing_photos", ["listing_id"])
    op.create_index("ix_bazar_listing_photos_realm_id", "bazar_listing_photos", ["realm_id"])
    op.create_index("ix_bazar_listing_photos_content_sha256", "bazar_listing_photos",
                    ["content_sha256"])
    op.create_index("ix_bazar_listing_photos_order", "bazar_listing_photos",
                    ["listing_id", "position"])

    # ── bazar_deals ─────────────────────────────────────────────────────
    op.create_table(
        "bazar_deals",
        sa.Column("deal_id", sa.String(length=64), primary_key=True),
        sa.Column("deal_no", sa.Integer(), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("listing_id", sa.String(length=64), nullable=False),
        sa.Column("seller_herald_id", sa.String(length=32), nullable=False),
        sa.Column("buyer_herald_id", sa.String(length=32), nullable=False),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="USD"),
        sa.Column("price_usd_ref", sa.Float(), nullable=True),
        sa.Column("listing_type", sa.String(length=16), nullable=False, server_default="physical"),
        sa.Column("inspection_hours", sa.Integer(), nullable=False, server_default="72"),
        sa.Column("ship_within_hours", sa.Integer(), nullable=False, server_default="48"),
        sa.Column("payment_method", sa.String(length=16), nullable=True),
        sa.Column("terms", sa.JSON(), nullable=True),
        sa.Column("state", sa.String(length=16), nullable=False, server_default="draft"),
        sa.Column("chain_head", sa.String(length=64), nullable=True),
        sa.Column("chain_length", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("agreed_at", sa.Float(), nullable=True),
        sa.Column("proof_sealed_at", sa.Float(), nullable=True),
        sa.Column("shipped_at", sa.Float(), nullable=True),
        sa.Column("delivered_at", sa.Float(), nullable=True),
        sa.Column("inspection_ends_at", sa.Float(), nullable=True),
        sa.Column("completed_at", sa.Float(), nullable=True),
        sa.Column("cancelled_at", sa.Float(), nullable=True),
        sa.Column("disputed_at", sa.Float(), nullable=True),
        sa.Column("resolved_at", sa.Float(), nullable=True),
        sa.Column("ship_deadline_at", sa.Float(), nullable=True),
        sa.Column("open_dispute_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_deals_deal_no", "bazar_deals", ["deal_no"])
    op.create_index("ix_bazar_deals_realm_id", "bazar_deals", ["realm_id"])
    op.create_index("ix_bazar_deals_listing_id", "bazar_deals", ["listing_id"])
    op.create_index("ix_bazar_deals_seller_herald_id", "bazar_deals", ["seller_herald_id"])
    op.create_index("ix_bazar_deals_buyer_herald_id", "bazar_deals", ["buyer_herald_id"])
    op.create_index("ix_bazar_deals_state", "bazar_deals", ["state"])
    op.create_index("ix_bazar_deals_realm_state", "bazar_deals", ["realm_id", "state"])
    op.create_index("ix_bazar_deals_seller_state", "bazar_deals",
                    ["seller_herald_id", "state"])
    op.create_index("ix_bazar_deals_buyer_state", "bazar_deals", ["buyer_herald_id", "state"])
    op.create_index("ix_bazar_deals_no", "bazar_deals", ["realm_id", "deal_no"], unique=True)

    # ── bazar_deal_events ───────────────────────────────────────────────
    op.create_table(
        "bazar_deal_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("deal_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("actor_herald_id", sa.String(length=32), nullable=True),
        sa.Column("actor_kind", sa.String(length=16), nullable=False, server_default="herald"),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("prev_leaf_hash", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("leaf_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_deal_events_deal_id", "bazar_deal_events", ["deal_id"])
    op.create_index("ix_bazar_deal_events_realm_id", "bazar_deal_events", ["realm_id"])
    op.create_index("ix_bazar_deal_events_event_type", "bazar_deal_events", ["event_type"])
    op.create_index("ix_bazar_deal_events_leaf_hash", "bazar_deal_events", ["leaf_hash"])
    op.create_index("ix_bazar_deal_events_chain", "bazar_deal_events",
                    ["deal_id", "seq"], unique=True)
    op.create_index("ix_bazar_deal_events_type_ts", "bazar_deal_events",
                    ["event_type", "created_at"])

    # ── bazar_deal_messages ─────────────────────────────────────────────
    op.create_table(
        "bazar_deal_messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("message_id", sa.String(length=64), nullable=False),
        sa.Column("deal_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("sender_herald_id", sa.String(length=32), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("body_sha256", sa.String(length=64), nullable=False),
        sa.Column("leaf_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_deal_messages_message_id", "bazar_deal_messages",
                    ["message_id"], unique=True)
    op.create_index("ix_bazar_deal_messages_deal_id", "bazar_deal_messages", ["deal_id"])
    op.create_index("ix_bazar_deal_messages_realm_id", "bazar_deal_messages", ["realm_id"])
    op.create_index("ix_bazar_deal_messages_sender", "bazar_deal_messages",
                    ["sender_herald_id"])
    op.create_index("ix_bazar_deal_messages_deal_ts", "bazar_deal_messages",
                    ["deal_id", "created_at"])

    # ── bazar_payment_proofs ────────────────────────────────────────────
    op.create_table(
        "bazar_payment_proofs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("proof_id", sa.String(length=64), nullable=False),
        sa.Column("deal_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("uploader_herald_id", sa.String(length=32), nullable=False),
        sa.Column("method", sa.String(length=16), nullable=False, server_default="wise"),
        sa.Column("amount", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=True),
        sa.Column("r2_key", sa.String(length=256), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("masked_meta", sa.JSON(), nullable=True),
        sa.Column("leaf_hash", sa.String(length=64), nullable=True),
        sa.Column("verified_at", sa.Float(), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_payment_proofs_proof_id", "bazar_payment_proofs",
                    ["proof_id"], unique=True)
    op.create_index("ix_bazar_payment_proofs_deal_id", "bazar_payment_proofs", ["deal_id"])
    op.create_index("ix_bazar_payment_proofs_realm_id", "bazar_payment_proofs", ["realm_id"])
    op.create_index("ix_bazar_payment_proofs_uploader", "bazar_payment_proofs",
                    ["uploader_herald_id"])
    op.create_index("ix_bazar_payment_proofs_content_sha256", "bazar_payment_proofs",
                    ["content_sha256"])
    op.create_index("ix_bazar_payment_proofs_deal", "bazar_payment_proofs",
                    ["deal_id", "created_at"])

    # ── bazar_shipments ─────────────────────────────────────────────────
    op.create_table(
        "bazar_shipments",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("shipment_id", sa.String(length=64), nullable=False),
        sa.Column("deal_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("courier", sa.String(length=64), nullable=False),
        sa.Column("tracking_no", sa.String(length=128), nullable=False),
        sa.Column("courier_ref", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="label_created"),
        sa.Column("checkpoints", sa.JSON(), nullable=True),
        sa.Column("eta", sa.Float(), nullable=True),
        sa.Column("delivered_at", sa.Float(), nullable=True),
        sa.Column("delivered_source", sa.String(length=16), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_shipments_shipment_id", "bazar_shipments",
                    ["shipment_id"], unique=True)
    op.create_index("ix_bazar_shipments_deal_id", "bazar_shipments", ["deal_id"])
    op.create_index("ix_bazar_shipments_realm_id", "bazar_shipments", ["realm_id"])
    op.create_index("ix_bazar_shipments_tracking_no", "bazar_shipments", ["tracking_no"])
    op.create_index("ix_bazar_shipments_status", "bazar_shipments", ["status"])
    op.create_index("ix_bazar_shipments_deal_status", "bazar_shipments", ["deal_id", "status"])

    # ── bazar_digital_deliveries ────────────────────────────────────────
    op.create_table(
        "bazar_digital_deliveries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("delivery_id", sa.String(length=64), nullable=False),
        sa.Column("deal_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("payload_kind", sa.String(length=16), nullable=False, server_default="file"),
        sa.Column("payload_r2_key", sa.String(length=256), nullable=True),
        sa.Column("payload_sha256", sa.String(length=64), nullable=False),
        sa.Column("payload_label", sa.String(length=200), nullable=True),
        sa.Column("payload_bytes", sa.Integer(), nullable=True),
        sa.Column("delivered_at", sa.Float(), nullable=True),
        sa.Column("delivered_leaf_hash", sa.String(length=64), nullable=True),
        sa.Column("first_accessed_at", sa.Float(), nullable=True),
        sa.Column("confirmed_at", sa.Float(), nullable=True),
        sa.Column("auto_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_digital_deliveries_delivery_id", "bazar_digital_deliveries",
                    ["delivery_id"], unique=True)
    op.create_index("ix_bazar_digital_deliveries_deal_id", "bazar_digital_deliveries",
                    ["deal_id"])
    op.create_index("ix_bazar_digital_deliveries_realm_id", "bazar_digital_deliveries",
                    ["realm_id"])
    op.create_index("ix_bazar_digital_deliveries_payload_sha256", "bazar_digital_deliveries",
                    ["payload_sha256"])

    # ── bazar_disputes ──────────────────────────────────────────────────
    op.create_table(
        "bazar_disputes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("dispute_id", sa.String(length=64), nullable=False),
        sa.Column("deal_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("opened_by_herald_id", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=64), nullable=False),
        sa.Column("statement", sa.Text(), nullable=True),
        sa.Column("tier", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("state", sa.String(length=24), nullable=False, server_default="open"),
        sa.Column("rules_outcome", sa.String(length=32), nullable=True),
        sa.Column("evidence_leaves", sa.JSON(), nullable=True),
        sa.Column("bond_amount", sa.Float(), nullable=False, server_default="5"),
        sa.Column("bond_buyer_staked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("bond_seller_staked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("deal_value_usd_ref", sa.Float(), nullable=True),
        sa.Column("within_auto_cap", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("opened_at", sa.Float(), nullable=False),
        sa.Column("ruled_at", sa.Float(), nullable=True),
        sa.Column("final_at", sa.Float(), nullable=True),
    )
    op.create_index("ix_bazar_disputes_dispute_id", "bazar_disputes",
                    ["dispute_id"], unique=True)
    op.create_index("ix_bazar_disputes_deal_id", "bazar_disputes", ["deal_id"])
    op.create_index("ix_bazar_disputes_realm_id", "bazar_disputes", ["realm_id"])
    op.create_index("ix_bazar_disputes_opened_by", "bazar_disputes", ["opened_by_herald_id"])
    op.create_index("ix_bazar_disputes_tier", "bazar_disputes", ["tier"])
    op.create_index("ix_bazar_disputes_state", "bazar_disputes", ["state"])
    op.create_index("ix_bazar_disputes_realm_state", "bazar_disputes", ["realm_id", "state"])
    op.create_index("ix_bazar_disputes_tier_state", "bazar_disputes", ["tier", "state"])

    # ── bazar_dispute_rulings ───────────────────────────────────────────
    op.create_table(
        "bazar_dispute_rulings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ruling_id", sa.String(length=64), nullable=False),
        sa.Column("dispute_id", sa.String(length=64), nullable=False),
        sa.Column("deal_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("tier", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("quorum_size", sa.Integer(), nullable=True),
        sa.Column("ward_votes", sa.JSON(), nullable=True),
        sa.Column("transcript_hash", sa.String(length=64), nullable=True),
        sa.Column("verdict_deltas", sa.JSON(), nullable=True),
        sa.Column("bond_disposition", sa.String(length=32), nullable=True),
        sa.Column("appeal_of", sa.String(length=64), nullable=True),
        sa.Column("is_final", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("ruling_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_dispute_rulings_ruling_id", "bazar_dispute_rulings",
                    ["ruling_id"], unique=True)
    op.create_index("ix_bazar_dispute_rulings_dispute_id", "bazar_dispute_rulings",
                    ["dispute_id"])
    op.create_index("ix_bazar_dispute_rulings_deal_id", "bazar_dispute_rulings", ["deal_id"])
    op.create_index("ix_bazar_dispute_rulings_realm_id", "bazar_dispute_rulings", ["realm_id"])

    # ── bazar_vouches ───────────────────────────────────────────────────
    op.create_table(
        "bazar_vouches",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("vouch_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("voucher_herald_id", sa.String(length=32), nullable=False),
        sa.Column("vouchee_herald_id", sa.String(length=32), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("note_sha256", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="staked"),
        sa.Column("window_deals", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("deals_observed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("staked_at", sa.Float(), nullable=False),
        sa.Column("resolved_at", sa.Float(), nullable=True),
        sa.Column("outcome_delta", sa.Integer(), nullable=True),
    )
    op.create_index("ix_bazar_vouches_vouch_id", "bazar_vouches", ["vouch_id"], unique=True)
    op.create_index("ix_bazar_vouches_realm_id", "bazar_vouches", ["realm_id"])
    op.create_index("ix_bazar_vouches_voucher", "bazar_vouches", ["voucher_herald_id"])
    op.create_index("ix_bazar_vouches_vouchee", "bazar_vouches", ["vouchee_herald_id"])
    op.create_index("ix_bazar_vouches_status", "bazar_vouches", ["status"])
    op.create_index("ix_bazar_vouches_pair", "bazar_vouches",
                    ["voucher_herald_id", "vouchee_herald_id"], unique=True)
    op.create_index("ix_bazar_vouches_vouchee_status", "bazar_vouches",
                    ["vouchee_herald_id", "status"])

    # ── bazar_widgets ───────────────────────────────────────────────────
    op.create_table(
        "bazar_widgets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("widget_id", sa.String(length=64), nullable=False),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("herald_id", sa.String(length=32), nullable=True),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="verdict"),
        sa.Column("theme", sa.String(length=16), nullable=False, server_default="dark"),
        sa.Column("size", sa.String(length=16), nullable=False, server_default="compact"),
        sa.Column("embed_key", sa.String(length=64), nullable=False),
        sa.Column("click_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("view_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_bazar_widgets_widget_id", "bazar_widgets", ["widget_id"], unique=True)
    op.create_index("ix_bazar_widgets_realm_id", "bazar_widgets", ["realm_id"])
    op.create_index("ix_bazar_widgets_herald_id", "bazar_widgets", ["herald_id"])
    op.create_index("ix_bazar_widgets_embed_key", "bazar_widgets", ["embed_key"], unique=True)

    # ── bazar_notification_prefs ────────────────────────────────────────
    op.create_table(
        "bazar_notification_prefs",
        sa.Column("herald_id", sa.String(length=32), primary_key=True),
        sa.Column("channel", sa.String(length=16), nullable=False, server_default="whatsapp"),
        sa.Column("events", sa.JSON(), nullable=True),
        sa.Column("quiet_hours", sa.JSON(), nullable=True),
        sa.Column("display_currency", sa.String(length=3), nullable=False, server_default="USD"),
        sa.Column("locale", sa.String(length=8), nullable=False, server_default="en"),
        sa.Column("updated_at", sa.Float(), nullable=False),
    )

    # ==========================================================================
    # SECTION 2: SEED — REALM #1 "HARMOS BAZAR"
    # ==========================================================================
    # The pilot realm exists from migration time so Phase-1 auth code always
    # has a home realm to bind new Heralds to. The owner_herald_id is the
    # bootstrap sentinel below and is re-pointed to the founder's real
    # Herald automatically at first OTP signup (service-layer rule:
    # "first verified phone in an empty realm becomes its owner").
    #
    # Values deliberately match the Phase-0 decisions lock:
    #   inspection 72h · ship-within 48h · Tier-2 escalation $500 · bond $5
    #   fees DISABLED · split 70/20/10 armed · free seals 5/month
    # ==========================================================================

    realms = sa.table(
        "bazar_realms",
        sa.column("realm_id", sa.String),
        sa.column("slug", sa.String),
        sa.column("name", sa.String),
        sa.column("tagline", sa.String),
        sa.column("realm_type", sa.String),
        sa.column("status", sa.String),
        sa.column("owner_herald_id", sa.String),
        sa.column("accent", sa.String),
        sa.column("inspection_hours", sa.Integer),
        sa.column("ship_within_hours", sa.Integer),
        sa.column("tier2_escalation_usd", sa.Float),
        sa.column("dispute_bond_usd", sa.Float),
        sa.column("digital_auto_complete", sa.Boolean),
        sa.column("fees_enabled", sa.Boolean),
        sa.column("fee_seal_usd", sa.Float),
        sa.column("free_seals_per_month", sa.Integer),
        sa.column("fee_escrow_pct", sa.Float),
        sa.column("split_owner_pct", sa.Float),
        sa.column("split_treasury_pct", sa.Float),
        sa.column("split_network_pct", sa.Float),
        sa.column("realm_score", sa.Integer),
        sa.column("member_count", sa.Integer),
        sa.column("sealed_deal_count", sa.Integer),
        sa.column("dispute_rate_bps", sa.Integer),
        sa.column("settings", sa.JSON),
        sa.column("created_at", sa.Float),
        sa.column("updated_at", sa.Float),
    )

    import time as _time

    _now = _time.time()

    op.bulk_insert(
        realms,
        [
            {
                "realm_id": "rlm_bazar_genesis",
                "slug": "bazar",
                "name": "Harmos Bazar",
                "tagline": "The global sealed market — from our Facebook group",
                "realm_type": "p2p",
                "status": "draft",  # flips to active at Phase-1 launch
                "owner_herald_id": "HLD-BOOT-STRAP-PK",  # re-pointed at first signup
                "accent": "#00E5FF",
                "inspection_hours": 72,
                "ship_within_hours": 48,
                "tier2_escalation_usd": 500.0,
                "dispute_bond_usd": 5.0,
                "digital_auto_complete": True,
                "fees_enabled": False,  # Phase-0 lock: pilot is free
                "fee_seal_usd": 0.10,
                "free_seals_per_month": 5,
                "fee_escrow_pct": 1.5,
                "split_owner_pct": 70.0,
                "split_treasury_pct": 20.0,
                "split_network_pct": 10.0,
                "realm_score": 50,
                "member_count": 0,
                "sealed_deal_count": 0,
                "dispute_rate_bps": 0,
                "settings": {
                    "seeded_by": "0002_bazar_baseline",
                    "pilot": True,
                    "allowed_payment_methods": ["wise", "crypto", "paypal", "bank", "other"],
                    "auto_owner_on_first_signup": True,
                },
                "created_at": _now,
                "updated_at": _now,
            },
        ],
    )

    # ==========================================================================
    # SECTION 3: LISTING FULL-TEXT SEARCH INDEX (dialect-gated)
    # ==========================================================================
    # m05 search must be fast on dev (SQLite) and graduate cleanly to cloud
    # (PostgreSQL). Strategy:
    #
    #   SQLite (dev/pilot)  → FTS5 virtual table + sync triggers (created here)
    #   PostgreSQL (cloud)  → tsvector column + GIN index (separate migration
    #                         0003, written when the cloud graduation happens —
    #                         the service layer calls SEARCH_LISTINGS which
    #                         detects the dialect, so app code never changes)
    #
    # The FTS table mirrors listing_id/title/description/category only —
    # prices, photos and seals stay in the canonical table.
    # ==========================================================================

    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS bazar_listings_fts
            USING fts5(
                listing_id UNINDEXED,
                realm_id UNINDEXED,
                title,
                description,
                category,
                content=''
            )
            """
        )
        # Keep the index in lockstep with the canonical table. These three
        # triggers are the whole sync story — the service never writes to
        # the FTS table directly, so drift is impossible by construction.
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_bazar_listings_ai
            AFTER INSERT ON bazar_listings BEGIN
                INSERT INTO bazar_listings_fts
                    (listing_id, realm_id, title, description, category)
                VALUES (new.listing_id, new.realm_id, new.title,
                        COALESCE(new.description, ''), COALESCE(new.category, ''));
            END
            """
        )
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_bazar_listings_ad
            AFTER DELETE ON bazar_listings BEGIN
                DELETE FROM bazar_listings_fts WHERE listing_id = old.listing_id;
            END
            """
        )
        op.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_bazar_listings_au
            AFTER UPDATE ON bazar_listings BEGIN
                DELETE FROM bazar_listings_fts WHERE listing_id = old.listing_id;
                INSERT INTO bazar_listings_fts
                    (listing_id, realm_id, title, description, category)
                VALUES (new.listing_id, new.realm_id, new.title,
                        COALESCE(new.description, ''), COALESCE(new.category, ''));
            END
            """
        )

    # ==========================================================================
    # SECTION 4: POST-UPGRADE INVARIANT CHECKS
    # ==========================================================================
    # Cheap structural assertions that fail the migration loudly instead of
    # letting a half-applied schema reach the app. Kept portable (works on
    # SQLite and PostgreSQL) by querying through the inspection API only.
    # ==========================================================================

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    expected = set(BAZAR_TABLES)
    missing = expected - tables
    if missing:
        raise RuntimeError(f"bazar baseline incomplete — missing tables: {sorted(missing)}")

    # Phase-0 invariant: realm_id must exist on every bazar_* table that
    # holds realm-scoped data (prefs are keyed by herald, otp/sessions are
    # global auth plane — the only legitimate exceptions).
    for table in sorted(expected - REALMLESS_TABLES):
        cols = {c["name"] for c in inspector.get_columns(table)}
        if "realm_id" not in cols:
            raise RuntimeError(f"Phase-0 invariant violated: {table} lacks realm_id")

    # Seed present?
    seed = bind.execute(
        sa.text("SELECT COUNT(*) FROM bazar_realms WHERE slug = 'bazar'")
    ).scalar()
    if seed != 1:
        raise RuntimeError("bazar genesis realm seed missing after bulk_insert")


def downgrade() -> None:
    """Full teardown in reverse dependency order.

    SAFETY GATE: this downgrade destroys sealed evidence (deal chains,
    rulings, proofs). It therefore refuses to run unless the operator has
    explicitly armed teardown — ``HARMOS_ALLOW_BAZAR_TEARDOWN=1`` in the
    environment — which in practice means: dev resets and leave-and-burn
    realm dissolution AFTER the evidence export has been confirmed. The
    play button for destroying a court record should never be one
    keystroke wide.
    """
    import os

    if os.environ.get("HARMOS_ALLOW_BAZAR_TEARDOWN") != "1":
        raise RuntimeError(
            "bazar downgrade refused: sealed evidence on board. "
            "Export evidence packs first, then re-run with "
            "HARMOS_ALLOW_BAZAR_TEARDOWN=1 to confirm teardown."
        )

    op.execute(
        sa.text("DELETE FROM bazar_realms WHERE realm_id = 'rlm_bazar_genesis'")
    )

    # FTS index + sync triggers (SQLite dev only — Section 3).
    if op.get_bind().dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_bazar_listings_au")
        op.execute("DROP TRIGGER IF EXISTS trg_bazar_listings_ad")
        op.execute("DROP TRIGGER IF EXISTS trg_bazar_listings_ai")
        op.execute("DROP TABLE IF EXISTS bazar_listings_fts")

    op.drop_table("bazar_notification_prefs")

    op.drop_index("ix_bazar_widgets_embed_key", table_name="bazar_widgets")
    op.drop_index("ix_bazar_widgets_herald_id", table_name="bazar_widgets")
    op.drop_index("ix_bazar_widgets_realm_id", table_name="bazar_widgets")
    op.drop_index("ix_bazar_widgets_widget_id", table_name="bazar_widgets")
    op.drop_table("bazar_widgets")

    op.drop_index("ix_bazar_vouches_vouchee_status", table_name="bazar_vouches")
    op.drop_index("ix_bazar_vouches_pair", table_name="bazar_vouches")
    op.drop_index("ix_bazar_vouches_status", table_name="bazar_vouches")
    op.drop_index("ix_bazar_vouches_vouchee", table_name="bazar_vouches")
    op.drop_index("ix_bazar_vouches_voucher", table_name="bazar_vouches")
    op.drop_index("ix_bazar_vouches_realm_id", table_name="bazar_vouches")
    op.drop_index("ix_bazar_vouches_vouch_id", table_name="bazar_vouches")
    op.drop_table("bazar_vouches")

    op.drop_index("ix_bazar_dispute_rulings_realm_id", table_name="bazar_dispute_rulings")
    op.drop_index("ix_bazar_dispute_rulings_deal_id", table_name="bazar_dispute_rulings")
    op.drop_index("ix_bazar_dispute_rulings_dispute_id", table_name="bazar_dispute_rulings")
    op.drop_index("ix_bazar_dispute_rulings_ruling_id", table_name="bazar_dispute_rulings")
    op.drop_table("bazar_dispute_rulings")

    op.drop_index("ix_bazar_disputes_tier_state", table_name="bazar_disputes")
    op.drop_index("ix_bazar_disputes_realm_state", table_name="bazar_disputes")
    op.drop_index("ix_bazar_disputes_state", table_name="bazar_disputes")
    op.drop_index("ix_bazar_disputes_tier", table_name="bazar_disputes")
    op.drop_index("ix_bazar_disputes_opened_by", table_name="bazar_disputes")
    op.drop_index("ix_bazar_disputes_realm_id", table_name="bazar_disputes")
    op.drop_index("ix_bazar_disputes_deal_id", table_name="bazar_disputes")
    op.drop_index("ix_bazar_disputes_dispute_id", table_name="bazar_disputes")
    op.drop_table("bazar_disputes")

    op.drop_index("ix_bazar_digital_deliveries_payload_sha256",
                  table_name="bazar_digital_deliveries")
    op.drop_index("ix_bazar_digital_deliveries_realm_id",
                  table_name="bazar_digital_deliveries")
    op.drop_index("ix_bazar_digital_deliveries_deal_id",
                  table_name="bazar_digital_deliveries")
    op.drop_index("ix_bazar_digital_deliveries_delivery_id",
                  table_name="bazar_digital_deliveries")
    op.drop_table("bazar_digital_deliveries")

    op.drop_index("ix_bazar_shipments_deal_status", table_name="bazar_shipments")
    op.drop_index("ix_bazar_shipments_status", table_name="bazar_shipments")
    op.drop_index("ix_bazar_shipments_tracking_no", table_name="bazar_shipments")
    op.drop_index("ix_bazar_shipments_realm_id", table_name="bazar_shipments")
    op.drop_index("ix_bazar_shipments_deal_id", table_name="bazar_shipments")
    op.drop_index("ix_bazar_shipments_shipment_id", table_name="bazar_shipments")
    op.drop_table("bazar_shipments")

    op.drop_index("ix_bazar_payment_proofs_deal", table_name="bazar_payment_proofs")
    op.drop_index("ix_bazar_payment_proofs_content_sha256",
                  table_name="bazar_payment_proofs")
    op.drop_index("ix_bazar_payment_proofs_uploader", table_name="bazar_payment_proofs")
    op.drop_index("ix_bazar_payment_proofs_realm_id", table_name="bazar_payment_proofs")
    op.drop_index("ix_bazar_payment_proofs_deal_id", table_name="bazar_payment_proofs")
    op.drop_index("ix_bazar_payment_proofs_proof_id", table_name="bazar_payment_proofs")
    op.drop_table("bazar_payment_proofs")

    op.drop_index("ix_bazar_deal_messages_deal_ts", table_name="bazar_deal_messages")
    op.drop_index("ix_bazar_deal_messages_sender", table_name="bazar_deal_messages")
    op.drop_index("ix_bazar_deal_messages_realm_id", table_name="bazar_deal_messages")
    op.drop_index("ix_bazar_deal_messages_deal_id", table_name="bazar_deal_messages")
    op.drop_index("ix_bazar_deal_messages_message_id", table_name="bazar_deal_messages")
    op.drop_table("bazar_deal_messages")

    op.drop_index("ix_bazar_deal_events_type_ts", table_name="bazar_deal_events")
    op.drop_index("ix_bazar_deal_events_chain", table_name="bazar_deal_events")
    op.drop_index("ix_bazar_deal_events_leaf_hash", table_name="bazar_deal_events")
    op.drop_index("ix_bazar_deal_events_event_type", table_name="bazar_deal_events")
    op.drop_index("ix_bazar_deal_events_realm_id", table_name="bazar_deal_events")
    op.drop_index("ix_bazar_deal_events_deal_id", table_name="bazar_deal_events")
    op.drop_table("bazar_deal_events")

    op.drop_index("ix_bazar_deals_no", table_name="bazar_deals")
    op.drop_index("ix_bazar_deals_buyer_state", table_name="bazar_deals")
    op.drop_index("ix_bazar_deals_seller_state", table_name="bazar_deals")
    op.drop_index("ix_bazar_deals_realm_state", table_name="bazar_deals")
    op.drop_index("ix_bazar_deals_state", table_name="bazar_deals")
    op.drop_index("ix_bazar_deals_buyer_herald_id", table_name="bazar_deals")
    op.drop_index("ix_bazar_deals_seller_herald_id", table_name="bazar_deals")
    op.drop_index("ix_bazar_deals_listing_id", table_name="bazar_deals")
    op.drop_index("ix_bazar_deals_realm_id", table_name="bazar_deals")
    op.drop_index("ix_bazar_deals_deal_no", table_name="bazar_deals")
    op.drop_table("bazar_deals")

    op.drop_index("ix_bazar_listing_photos_order", table_name="bazar_listing_photos")
    op.drop_index("ix_bazar_listing_photos_content_sha256",
                  table_name="bazar_listing_photos")
    op.drop_index("ix_bazar_listing_photos_realm_id", table_name="bazar_listing_photos")
    op.drop_index("ix_bazar_listing_photos_listing_id", table_name="bazar_listing_photos")
    op.drop_table("bazar_listing_photos")

    op.drop_index("ix_bazar_listings_price", table_name="bazar_listings")
    op.drop_index("ix_bazar_listings_type_status", table_name="bazar_listings")
    op.drop_index("ix_bazar_listings_realm_status", table_name="bazar_listings")
    op.drop_index("ix_bazar_listings_status", table_name="bazar_listings")
    op.drop_index("ix_bazar_listings_country", table_name="bazar_listings")
    op.drop_index("ix_bazar_listings_listing_type", table_name="bazar_listings")
    op.drop_index("ix_bazar_listings_category", table_name="bazar_listings")
    op.drop_index("ix_bazar_listings_seller_herald_id", table_name="bazar_listings")
    op.drop_index("ix_bazar_listings_realm_id", table_name="bazar_listings")
    op.drop_table("bazar_listings")

    op.drop_index("ix_bazar_sessions_herald_active", table_name="bazar_sessions")
    op.drop_index("ix_bazar_sessions_herald_id", table_name="bazar_sessions")
    op.drop_index("ix_bazar_sessions_jti", table_name="bazar_sessions")
    op.drop_table("bazar_sessions")

    op.drop_index("ix_bazar_otp_phone_created", table_name="bazar_otp_codes")
    op.drop_index("ix_bazar_otp_codes_phone_e164", table_name="bazar_otp_codes")
    op.drop_table("bazar_otp_codes")

    op.drop_index("ix_bazar_heralds_verdict_active", table_name="bazar_heralds")
    op.drop_index("ix_bazar_heralds_status", table_name="bazar_heralds")
    op.drop_index("ix_bazar_heralds_ofac_cleared", table_name="bazar_heralds")
    op.drop_index("ix_bazar_heralds_verdict", table_name="bazar_heralds")
    op.drop_index("ix_bazar_heralds_tier", table_name="bazar_heralds")
    op.drop_index("ix_bazar_heralds_phone_sha256", table_name="bazar_heralds")
    op.drop_index("ix_bazar_heralds_phone_e164", table_name="bazar_heralds")
    op.drop_table("bazar_heralds")

    op.drop_index("ix_bazar_realm_members_herald", table_name="bazar_realm_members")
    op.drop_index("ix_bazar_realm_members_unique", table_name="bazar_realm_members")
    op.drop_index("ix_bazar_realm_members_is_active", table_name="bazar_realm_members")
    op.drop_index("ix_bazar_realm_members_herald_id", table_name="bazar_realm_members")
    op.drop_index("ix_bazar_realm_members_realm_id", table_name="bazar_realm_members")
    op.drop_table("bazar_realm_members")

    op.drop_index("ix_bazar_realms_type_status", table_name="bazar_realms")
    op.drop_index("ix_bazar_realms_owner_herald_id", table_name="bazar_realms")
    op.drop_index("ix_bazar_realms_status", table_name="bazar_realms")
    op.drop_index("ix_bazar_realms_realm_type", table_name="bazar_realms")
    op.drop_index("ix_bazar_realms_slug", table_name="bazar_realms")
    op.drop_table("bazar_realms")
