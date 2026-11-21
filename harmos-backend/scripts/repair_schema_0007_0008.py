"""Additive reconcile of half-applied migrations 0007/0008 on the configured DB.

Creates only what is missing (citadel_keys + indexes, genesis_epoch,
execution_receipts.canon_status + backfill). No drops, no ALTER of existing
columns, no alembic stamp change, no data touched. Idempotent.
"""
import asyncio
import os

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

BASE_DDL = [
    """CREATE TABLE IF NOT EXISTS citadel_keys (
        key_id VARCHAR(64) PRIMARY KEY,
        fingerprint VARCHAR(64) NOT NULL,
        public_key_hex TEXT NOT NULL,
        algorithm VARCHAR(32) NOT NULL DEFAULT 'ML-DSA-87',
        created_at DOUBLE PRECISION NOT NULL,
        retired_at DOUBLE PRECISION,
        is_active BOOLEAN NOT NULL DEFAULT TRUE
    )""",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_citadel_keys_fingerprint ON citadel_keys (fingerprint)",
    "CREATE INDEX IF NOT EXISTS ix_citadel_keys_is_active ON citadel_keys (is_active)",
    """CREATE TABLE IF NOT EXISTS genesis_epoch (
        epoch INTEGER PRIMARY KEY,
        fingerprint VARCHAR(16) NOT NULL,
        algorithm VARCHAR(32) NOT NULL,
        public_key_hex TEXT NOT NULL,
        recorded_at VARCHAR(32) NOT NULL,
        receipts_at_genesis INTEGER NOT NULL,
        note TEXT
    )""",
]


async def main() -> None:
    engine = create_async_engine(os.environ["DATABASE_URL"])
    async with engine.begin() as conn:
        for stmt in BASE_DDL:
            await conn.execute(text(stmt))
        tables = {r[0] for r in await conn.execute(text(
            "SELECT tablename FROM pg_tables WHERE schemaname='public'"))}
        if "execution_receipts" in tables:
            await conn.execute(text(
                "ALTER TABLE execution_receipts "
                "ADD COLUMN IF NOT EXISTS canon_status VARCHAR(32) NOT NULL DEFAULT 'canon'"))
            cols = {r[0] for r in await conn.execute(text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name='execution_receipts'"))}
            if {"key_fingerprint", "pqc_signature_hex"} <= cols:
                await conn.execute(text(
                    "UPDATE execution_receipts SET canon_status='pre_genesis_non_canon' "
                    "WHERE length(key_fingerprint)=0 OR length(pqc_signature_hex)<9254"))
    async with engine.connect() as conn:
        have = {r[0] for r in await conn.execute(text(
            "SELECT tablename FROM pg_tables WHERE schemaname='public'"))}
        cols = {r[0] for r in await conn.execute(text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name='execution_receipts'"))}
        print("citadel_keys:", "citadel_keys" in have)
        print("genesis_epoch:", "genesis_epoch" in have)
        print("canon_status:", "canon_status" in cols)
    await engine.dispose()


asyncio.run(main())
