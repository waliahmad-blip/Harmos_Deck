"""genesis realm present and active

Revision ID: 9c1e4a7b3d52
Revises: 4b7d1c9a2f30
Create Date: 2026-11-25

0002 seeded rlm_bazar_genesis as ``draft`` for "Phase-1 launch" and the flip
never ran, so a fresh database cannot create a listing. This revision makes the
row exist and active, idempotently: a database that already has it is only
flipped, never duplicated.

The live PostgreSQL schema carries no split_*_pct columns, so the insert is
built against the columns that actually exist rather than a fixed list.
"""
from __future__ import annotations

import json
import time

import sqlalchemy as sa
from alembic import op

revision = "9c1e4a7b3d52"
down_revision = "4b7d1c9a2f30"
branch_labels = None
depends_on = None

REALM = "rlm_bazar_genesis"


def upgrade() -> None:
    bind = op.get_bind()
    now = time.time()
    present = bind.execute(
        sa.text("select 1 from bazar_realms where realm_id = :r"), {"r": REALM}
    ).first()
    if not present:
        row = {
            "realm_id": REALM, "slug": "bazar", "name": "Harmos Bazar",
            "tagline": "The global sealed market — from our Facebook group",
            "realm_type": "p2p", "status": "active",
            "owner_herald_id": "HLD-BOOT-STRAP-PK", "accent": "#00E5FF",
            "inspection_hours": 72, "ship_within_hours": 48,
            "tier2_escalation_usd": 500.0, "dispute_bond_usd": 5.0,
            "digital_auto_complete": True, "fees_enabled": False,
            "fee_seal_usd": 0.10, "free_seals_per_month": 5,
            "fee_escrow_pct": 1.5, "realm_score": 50, "member_count": 0,
            "sealed_deal_count": 0, "dispute_rate_bps": 0,
            "settings": json.dumps({"seeded_by": "9c1e4a7b3d52", "pilot": True,
                                    "allowed_payment_methods": ["wise", "crypto",
                                                                "paypal", "bank",
                                                                "other"],
                                    "auto_owner_on_first_signup": True}),
            "created_at": now, "updated_at": now, "activated_at": now,
            "split_owner_pct": 70.0, "split_treasury_pct": 20.0,
            "split_network_pct": 10.0,
        }
        cols = {c["name"] for c in sa.inspect(bind).get_columns("bazar_realms")}
        row = {k: v for k, v in row.items() if k in cols}
        names = ", ".join(row)
        values = ", ".join(f"cast(:{k} as json)" if k == "settings" else f":{k}" for k in row)
        bind.execute(sa.text(f"insert into bazar_realms ({names}) values ({values})"), row)

    bind.execute(sa.text(
        "update bazar_realms set status = 'active', updated_at = :now "
        "where realm_id = :r and status <> 'active'"), {"r": REALM, "now": now})


def downgrade() -> None:
    op.get_bind().execute(sa.text(
        "update bazar_realms set status = 'draft' where realm_id = :r"), {"r": REALM})
