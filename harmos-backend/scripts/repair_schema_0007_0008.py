# -*- coding: utf-8 -*-
"""Additive reconcile of half-applied migrations 0007/0008 on the configured DB.

Creates only what is missing (citadel_keys + its two indexes, genesis_epoch,
execution_receipts.canon_status and the 0008 pre-genesis backfill). No drops,
no ALTER of existing columns, no alembic stamp change, no data touched.
Idempotent: every statement is IF NOT EXISTS or a bounded UPDATE.

Why this exists rather than a migration: the alembic chain was interrupted by
a deadlock between two concurrent migration processes and the schema was then
stamped at head while incomplete. 0007 and 0008 were half-applied — the
proxy_receipts ALTERs had run, the citadel_keys and genesis_epoch CREATEs had
not. A fresh database is unaffected: 0007 and 0008 create these objects when
the chain runs from base. This script repairs the one database that was
damaged, and it is recorded in the ledger as an operational action.

Usage (secrets sourced first):
    set -a && . ~/.config/harmos/pqc.env && set +a
    HARMOS_ALLOW_LIVE_DB=1 HARMOS_LIVE_DB_CONFIRM=neondb \
        .venv/bin/python scripts/repair_schema_0007_0008.py

The two confirmations mirror harmos.lib.migration_guard: a live database is
never written without the operator naming it.
"""
from __future__ import annotations

import asyncio
import os
import sys

from sqlalchemy import text

from harmos.database import get_async_engine
from harmos.lib.migration_guard import (
    LIVE_CONFIRM_ENV,
    LIVE_OVERRIDE_ENV,
    MigrationGuardError,
    postgres_database,
)

BASE_DDL: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS citadel_keys (
        key_id VARCHAR(64) PRIMARY KEY,
        fingerprint VARCHAR(64) NOT NULL,
        public_key_hex TEXT NOT NULL,
        algorithm VARCHAR(32) NOT NULL DEFAULT 'ML-DSA-87',
        created_at DOUBLE PRECISION NOT NULL,
        retired_at DOUBLE PRECISION,
        is_active BOOLEAN NOT NULL DEFAULT TRUE
    )""",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_citadel_keys_fingerprint "
    "ON citadel_keys (fingerprint)",
    "CREATE INDEX IF NOT EXISTS ix_citadel_keys_is_active "
    "ON citadel_keys (is_active)",
    """CREATE TABLE IF NOT EXISTS genesis_epoch (
        epoch INTEGER PRIMARY KEY,
        fingerprint VARCHAR(16) NOT NULL,
        algorithm VARCHAR(32) NOT NULL,
        public_key_hex TEXT NOT NULL,
        recorded_at VARCHAR(32) NOT NULL,
        receipts_at_genesis INTEGER NOT NULL,
        note TEXT
    )""",
)

CANON_DDL = (
    "ALTER TABLE execution_receipts "
    "ADD COLUMN IF NOT EXISTS canon_status VARCHAR(32) NOT NULL DEFAULT 'canon'"
)

BACKFILL = (
    "UPDATE execution_receipts SET canon_status = 'pre_genesis_non_canon' "
    "WHERE length(key_fingerprint) = 0 OR length(pqc_signature_hex) < 9254"
)


def _require_live_confirmation() -> None:
    """Refuse to write a live database unless the operator names it.

    Same rule as the migration guard: the database name is typed, never
    inherited from a default. A repair script that runs unattended against
    whatever DATABASE_URL happens to hold is exactly how the original damage
    happened.
    """
    from harmos.config import settings

    url = str(settings.DATABASE_URL or "")
    name = postgres_database(url)
    if name is None:
        raise MigrationGuardError(
            "this repair targets PostgreSQL only; DATABASE_URL is not a "
            "PostgreSQL URL"
        )
    if os.environ.get(LIVE_OVERRIDE_ENV) != "1":
        raise MigrationGuardError(
            f"refusing to repair a live database; set {LIVE_OVERRIDE_ENV}=1 and "
            f"{LIVE_CONFIRM_ENV}={name}"
        )
    if os.environ.get(LIVE_CONFIRM_ENV) != name:
        raise MigrationGuardError(
            f"{LIVE_CONFIRM_ENV} must equal the live database name, {name}"
        )


async def _table_names(conn) -> set[str]:
    rows = await conn.execute(text(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))
    return {row[0] for row in rows}


async def _column_names(conn, table: str) -> set[str]:
    rows = await conn.execute(
        text("SELECT column_name FROM information_schema.columns "
             "WHERE table_schema = 'public' AND table_name = :t"),
        {"t": table},
    )
    return {row[0] for row in rows}


async def main() -> int:
    _require_live_confirmation()

    engine = get_async_engine()
    try:
        async with engine.begin() as conn:
            for statement in BASE_DDL:
                await conn.execute(text(statement))

            tables = await _table_names(conn)
            if "execution_receipts" in tables:
                await conn.execute(text(CANON_DDL))
                columns = await _column_names(conn, "execution_receipts")
                if {"key_fingerprint", "pqc_signature_hex"} <= columns:
                    result = await conn.execute(text(BACKFILL))
                    print(f"backfill: {result.rowcount} row(s) marked "
                          f"pre_genesis_non_canon")
                else:
                    print("backfill: skipped — execution_receipts lacks "
                          "key_fingerprint or pqc_signature_hex")
            else:
                print("canon_status: skipped — execution_receipts absent")

        # Read back in a fresh transaction: the repair must be observable.
        async with engine.connect() as conn:
            tables = await _table_names(conn)
            columns = await _column_names(conn, "execution_receipts")
            citadel = await conn.execute(text("SELECT count(*) FROM citadel_keys"))
            genesis = await conn.execute(text("SELECT count(*) FROM genesis_epoch"))
            print("citadel_keys:", "citadel_keys" in tables,
                  "rows:", citadel.scalar_one())
            print("genesis_epoch:", "genesis_epoch" in tables,
                  "rows:", genesis.scalar_one())
            print("canon_status:", "canon_status" in columns)
    finally:
        await engine.dispose()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except MigrationGuardError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        sys.exit(1)
