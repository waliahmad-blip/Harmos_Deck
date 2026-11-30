"""realm owner_tenant_id — link a login account to the realm it owns

Revision ID: c3f1a7d94e20
Revises: 08ad8229d34b
Create Date: 2026-11-29

Ownership belongs on the realm: a realm has exactly one owner, a tenant may
own several realms. owner_herald_id stays (trading identity, phone);
owner_tenant_id is the login account (email). Both are real, both documented.

Backfill: the genesis realm is assigned to the founder tenant. Any other realm
is assigned to its oldest admin if one exists, else left NULL and reported —
never guessed.

Dialect note: Postgres refuses `boolean_column = 1`; SQLite refuses `= TRUE`
before 3.23. The true literal is chosen per dialect rather than assumed.
"""
from alembic import op
import sqlalchemy as sa

revision = "c3f1a7d94e20"
down_revision = "08ad8229d34b"
branch_labels = None
depends_on = None

GENESIS_REALM = "rlm_bazar_genesis"
FOUNDER_TENANT = "core@harmos.ai"


def _true_literal(conn) -> str:
    """The dialect's own true literal. Neither spelling is portable."""
    return "TRUE" if conn.dialect.name == "postgresql" else "1"


def upgrade() -> None:
    op.add_column(
        "bazar_realms",
        sa.Column("owner_tenant_id", sa.String(length=256), nullable=True),
    )
    op.create_index(
        "ix_bazar_realms_owner_tenant_id",
        "bazar_realms",
        ["owner_tenant_id"],
        unique=False,
    )

    conn = op.get_bind()
    true_lit = _true_literal(conn)

    # 1. genesis realm -> founder tenant (explicit, never inferred)
    conn.execute(
        sa.text("UPDATE bazar_realms SET owner_tenant_id = :t WHERE realm_id = :r"),
        {"t": FOUNDER_TENANT, "r": GENESIS_REALM},
    )

    # 2. any other realm -> its oldest active admin, if one exists
    conn.execute(
        sa.text(
            f"""
            UPDATE bazar_realms
               SET owner_tenant_id = (
                   SELECT u.tenant_id
                     FROM bazar_realm_members m
                     JOIN identity_users u ON u.tenant_id = m.herald_id
                    WHERE m.realm_id = bazar_realms.realm_id
                      AND LOWER(m.role) = 'admin'
                      AND m.is_active = {true_lit}
                    ORDER BY m.joined_at ASC
                    LIMIT 1
               )
             WHERE owner_tenant_id IS NULL
               AND EXISTS (
                   SELECT 1
                     FROM bazar_realm_members m
                     JOIN identity_users u ON u.tenant_id = m.herald_id
                    WHERE m.realm_id = bazar_realms.realm_id
                      AND LOWER(m.role) = 'admin'
                      AND m.is_active = {true_lit}
               )
            """
        )
    )

    # 3. report anything still unowned — a human decision, not a default
    orphans = conn.execute(
        sa.text("SELECT realm_id FROM bazar_realms WHERE owner_tenant_id IS NULL")
    ).fetchall()
    if orphans:
        print(
            "WARNING: realms left without an owner (assign manually): "
            + ", ".join(r[0] for r in orphans)
        )


def downgrade() -> None:
    op.drop_index("ix_bazar_realms_owner_tenant_id", table_name="bazar_realms")
    op.drop_column("bazar_realms", "owner_tenant_id")
