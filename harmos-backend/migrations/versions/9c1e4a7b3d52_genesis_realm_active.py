"""genesis realm present and active

Revision ID: 9c1e4a7b3d52
Revises: 4b7d1c9a2f30
Create Date: 2026-11-25

0002 seeded rlm_bazar_genesis as ``draft`` for "Phase-1 launch" and the flip
never ran, so a fresh database cannot create a listing. This revision makes
the row exist and active, idempotently: a database that already has it is
only flipped, never duplicated.

Downgrade returns it to draft and leaves the row, because 0002 owns the row.
"""
from __future__ import annotations

import time

import sqlalchemy as sa
from alembic import op

revision = "9c1e4a7b3d52"
down_revision = "4b7d1c9a2f30"
branch_labels = None
depends_on = None

REALM = "rlm_bazar_genesis"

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


def upgrade() -> None:
    bind = op.get_bind()
    now = time.time()
    present = bind.execute(
        sa.text("select 1 from bazar_realms where realm_id = :r"), {"r": REALM}
    ).first()
    if not present:
        op.bulk_insert(realms, [{
            "realm_id": REALM, "slug": "bazar", "name": "Harmos Bazar",
            "tagline": "The global sealed market — from our Facebook group",
            "realm_type": "p2p", "status": "active",
            "owner_herald_id": "HLD-BOOT-STRAP-PK", "accent": "#00E5FF",
            "inspection_hours": 72, "ship_within_hours": 48,
            "tier2_escalation_usd": 500.0, "dispute_bond_usd": 5.0,
            "digital_auto_complete": True, "fees_enabled": False,
            "fee_seal_usd": 0.10, "free_seals_per_month": 5,
            "fee_escrow_pct": 1.5, "split_owner_pct": 70.0,
            "split_treasury_pct": 20.0, "split_network_pct": 10.0,
            "realm_score": 50, "member_count": 0, "sealed_deal_count": 0,
            "dispute_rate_bps": 0,
            "settings": {"seeded_by": "9c1e4a7b3d52", "pilot": True,
                         "allowed_payment_methods": ["wise", "crypto", "paypal",
                                                     "bank", "other"],
                         "auto_owner_on_first_signup": True},
            "created_at": now, "updated_at": now,
        }])
    bind.execute(sa.text(
        "update bazar_realms set status = 'active', updated_at = :now "
        "where realm_id = :r and status <> 'active'"),
        {"r": REALM, "now": now})


def downgrade() -> None:
    op.get_bind().execute(sa.text(
        "update bazar_realms set status = 'draft' where realm_id = :r"), {"r": REALM})
