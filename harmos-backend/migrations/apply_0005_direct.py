#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Harmos Bazar — apply migration 0005 WITHOUT alembic (stdlib sqlite3).

The gateway venv ships no alembic module, so this script performs exactly
what ``migrations/versions/0005_notifications_outbox.py`` declares, in
plain SQL, then stamps ``alembic_version`` so the repo record and the
live database agree.

It is safe to re-run: CREATE TABLE/INDEX are IF NOT EXISTS and the
version stamp is rewritten, not appended.

What it does, in order:
  1. Backs up harmos.db → harmos.db.bak_phase15 (standing operator rule)
  2. CREATE TABLE IF NOT EXISTS bazar_notifications (17 columns, 1 unique)
  3. CREATE INDEX IF NOT EXISTS ×9 (the exact set from the migration file)
  4. Stamps alembic_version = 0005_notifications_outbox
  5. Prints the table's columns and indexes as verification

Run from anywhere — the DB path is resolved from this file's location:
  <project root>/harmos-backend/migrations/apply_0005_direct.py
    → parents[2] = <project root>   (harmos.db lives at project ROOT,
      not inside harmos-backend — see SQLITE_PATH in config.py)

USPTO Patent #63/915,788
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
from pathlib import Path

REVISION = "0005_notifications_outbox"

DB_PATH = Path(__file__).resolve().parents[2] / "harmos.db"
BACKUP_PATH = DB_PATH.with_suffix(".db.bak_phase15")

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS bazar_notifications (
    id              INTEGER      PRIMARY KEY AUTOINCREMENT,
    notification_id VARCHAR(32)  NOT NULL,
    herald_id       VARCHAR(32)  NOT NULL,
    deal_id         VARCHAR(64),
    event_type      VARCHAR(48)  NOT NULL,
    pref_key        VARCHAR(16)  NOT NULL DEFAULT 'deal_state',
    channel         VARCHAR(16)  NOT NULL DEFAULT 'whatsapp',
    body            TEXT         NOT NULL DEFAULT '',
    status          VARCHAR(16)  NOT NULL DEFAULT 'pending',
    deliver_at      FLOAT,
    attempts        INTEGER      NOT NULL DEFAULT 0,
    last_error      TEXT,
    receipt         JSON,
    prev_hash       VARCHAR(64)  NOT NULL DEFAULT '',
    content_hash    VARCHAR(64)  NOT NULL,
    created_at      FLOAT        NOT NULL,
    sent_at         FLOAT,
    CONSTRAINT uq_bazar_notifications_notification_id
        UNIQUE (notification_id)
)
"""

INDEXES = [
    ("ix_bazar_notifications_herald_id",
     "herald_id", False),
    ("ix_bazar_notifications_deal_id",
     "deal_id", False),
    ("ix_bazar_notifications_event_type",
     "event_type", False),
    ("ix_bazar_notifications_status",
     "status", False),
    ("ix_bazar_notifications_deliver_at",
     "deliver_at", False),
    ("ix_bazar_notifications_content_hash",
     "content_hash", False),
    ("ix_bazar_notifications_notification_id",
     "notification_id", True),
    ("ix_bazar_notifications_herald_id_id",
     "herald_id, id", False),
    ("ix_bazar_notifications_due",
     "status, deliver_at", False),
]


def main() -> int:
    if not DB_PATH.is_file():
        print(f"FAIL  database not found at {DB_PATH}")
        print("      (expected harmos.db at the project ROOT — check the path)")
        return 1

    shutil.copy2(DB_PATH, BACKUP_PATH)
    print(f"BACKUP  {BACKUP_PATH}")

    conn = sqlite3.connect(str(DB_PATH))
    try:
        conn.execute(CREATE_TABLE)
        for name, cols, unique in INDEXES:
            conn.execute(
                f"CREATE {'UNIQUE ' if unique else ''}INDEX IF NOT EXISTS "
                f"{name} ON bazar_notifications ({cols})")
        conn.execute("DELETE FROM alembic_version")
        conn.execute("INSERT INTO alembic_version (version_num) VALUES (?)",
                     (REVISION,))
        conn.commit()

        cols = [r[1] for r in conn.execute(
            "PRAGMA table_info(bazar_notifications)")]
        idx = [r[1] for r in conn.execute(
            "PRAGMA index_list(bazar_notifications)")]
        ver = [r[0] for r in conn.execute(
            "SELECT version_num FROM alembic_version")]
        print(f"DONE  columns({len(cols)}): {cols}")
        print(f"DONE  indexes({len(idx)}): {idx}")
        print(f"DONE  alembic_version: {ver}")
        expected = 17
        if len(cols) != expected:
            print(f"FAIL  expected {expected} columns, got {len(cols)}")
            return 1
        print("OK  bazar_notifications live, version stamped 0005")
        return 0
    except Exception as exc:  # noqa: BLE001 — operator script, print all
        conn.rollback()
        print(f"FAIL  {type(exc).__name__}: {exc}")
        print(f"      the database was NOT modified; backup at {BACKUP_PATH}")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
