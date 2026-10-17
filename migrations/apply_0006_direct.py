#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Harmos Proxy Plane — apply migration 0006 WITHOUT alembic (stdlib sqlite3).

The gateway venv ships no alembic module (same as 0005), so this script
performs exactly what ``migrations/versions/0006_proxy_plane.py`` declares,
in plain SQL, then stamps ``alembic_version`` so the repo record and the
live database agree.

Safe to re-run: CREATE TABLE/INDEX are IF NOT EXISTS and the version
stamp is rewritten, not appended.

What it does, in order:
  1. CREATE TABLE IF NOT EXISTS proxy_api_keys  (12 columns, 2 unique)
  2. CREATE TABLE IF NOT EXISTS proxy_receipts  (22 columns, 2 unique)
  3. CREATE INDEX IF NOT EXISTS x11 (the exact set from the migration)
  4. Stamps alembic_version = 0006_proxy_plane
  5. Prints both tables' columns and indexes as verification

(No in-script backup: harmos.db.backup_pre_phase23_* was taken minutes
before this run — the standing rule is already satisfied.)

Run from anywhere — the DB path is resolved from this file's location:
  <project root>/harmos-backend/migrations/apply_0006_direct.py
    -> parents[2] = <project root>   (harmos.db lives at project ROOT)

USPTO Patent #63/915,788
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

REVISION = "0006_proxy_plane"
DB_PATH = Path(__file__).resolve().parents[2] / "harmos.db"

DDL = [
    """
    CREATE TABLE IF NOT EXISTS proxy_api_keys (
        id          INTEGER      PRIMARY KEY AUTOINCREMENT,
        key_id      VARCHAR(40)  NOT NULL,
        herald_id   VARCHAR(32)  NOT NULL,
        key_sha256  VARCHAR(64)  NOT NULL,
        key_prefix  VARCHAR(16)  NOT NULL,
        label       VARCHAR(80)  NOT NULL DEFAULT 'default',
        is_active   BOOLEAN      NOT NULL DEFAULT 1,
        created_at  FLOAT        NOT NULL,
        revoked_at  FLOAT,
        last_used_at FLOAT,
        calls_total  INTEGER     NOT NULL DEFAULT 0,
        tokens_total INTEGER     NOT NULL DEFAULT 0,
        CONSTRAINT uq_proxy_api_keys_key_id UNIQUE (key_id),
        CONSTRAINT uq_proxy_api_keys_key_sha256 UNIQUE (key_sha256)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_proxy_api_keys_herald_id  ON proxy_api_keys (herald_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_proxy_api_keys_key_sha256 ON proxy_api_keys (key_sha256)",
    "CREATE INDEX IF NOT EXISTS ix_proxy_api_keys_is_active  ON proxy_api_keys (is_active)",
    "CREATE INDEX IF NOT EXISTS ix_proxy_keys_herald_active  ON proxy_api_keys (herald_id, is_active)",
    """
    CREATE TABLE IF NOT EXISTS proxy_receipts (
        id               INTEGER      PRIMARY KEY AUTOINCREMENT,
        receipt_id       VARCHAR(40)  NOT NULL,
        herald_id        VARCHAR(32)  NOT NULL,
        key_id           VARCHAR(40)  NOT NULL,
        model_requested  VARCHAR(80)  NOT NULL,
        model_served     VARCHAR(80)  NOT NULL,
        provider         VARCHAR(24)  NOT NULL,
        outcome          VARCHAR(24)  NOT NULL,
        manifest_hash    VARCHAR(64)  NOT NULL,
        response_hash    VARCHAR(64)  NOT NULL,
        merkle_root      VARCHAR(64)  NOT NULL,
        prev_hash        VARCHAR(64)  NOT NULL DEFAULT '',
        receipt_hash     VARCHAR(64)  NOT NULL,
        nonce            VARCHAR(32)  NOT NULL,
        signature        VARCHAR(128) NOT NULL,
        public_key       VARCHAR(80)  NOT NULL,
        signed_at        VARCHAR(32)  NOT NULL,
        prompt_tokens     INTEGER     NOT NULL DEFAULT 0,
        completion_tokens INTEGER     NOT NULL DEFAULT 0,
        latency_ms        FLOAT       NOT NULL DEFAULT 0,
        cost_usd          FLOAT       NOT NULL DEFAULT 0,
        created_at        FLOAT       NOT NULL,
        CONSTRAINT uq_proxy_receipts_receipt_id UNIQUE (receipt_id),
        CONSTRAINT uq_proxy_receipts_receipt_hash UNIQUE (receipt_hash)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_proxy_receipts_herald_id   ON proxy_receipts (herald_id)",
    "CREATE INDEX IF NOT EXISTS ix_proxy_receipts_key_id      ON proxy_receipts (key_id)",
    "CREATE INDEX IF NOT EXISTS ix_proxy_receipts_outcome     ON proxy_receipts (outcome)",
    "CREATE INDEX IF NOT EXISTS ix_proxy_receipts_created_at  ON proxy_receipts (created_at)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_proxy_receipts_receipt_id ON proxy_receipts (receipt_id)",
    "CREATE INDEX IF NOT EXISTS ix_proxy_receipts_herald_created ON proxy_receipts (herald_id, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_proxy_receipts_key_created    ON proxy_receipts (key_id, created_at)",
]


def main() -> int:
    if not DB_PATH.exists():
        print(f"DB NOT FOUND: {DB_PATH}")
        return 1
    print(f"applying {REVISION} -> {DB_PATH}")
    conn = sqlite3.connect(str(DB_PATH))
    try:
        cur = conn.cursor()
        for stmt in DDL:
            cur.execute(stmt)
        cur.execute(
            "CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL)")
        cur.execute("DELETE FROM alembic_version")
        cur.execute("INSERT INTO alembic_version (version_num) VALUES (?)",
                    (REVISION,))
        conn.commit()

        for table in ("proxy_api_keys", "proxy_receipts"):
            cols = cur.execute(
                f"PRAGMA table_info({table})").fetchall()
            idxs = cur.execute(
                f"PRAGMA index_list({table})").fetchall()
            print(f"  {table}: {len(cols)} columns, {len(idxs)} indexes")
        stamp = cur.execute(
            "SELECT version_num FROM alembic_version").fetchone()
        print(f"  alembic_version = {stamp[0]}")
    finally:
        conn.close()
    print("APPLIED-CLEAN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
