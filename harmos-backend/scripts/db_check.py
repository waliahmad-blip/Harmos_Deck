
#!/usr/bin/env python3
"""HARMOS db_check.py — one command, the whole database posture (Stage 4 support).
Prints: alembic head · journal mode · FK enforcement default · table count ·
direct-apply bypass scripts present · every *.db file in the project.
Usage: .venv/bin/python scripts/db_check.py"""
from __future__ import annotations

import os
from harmos.lib.migration_guard import LIVE_CONFIRM_ENV, LIVE_OVERRIDE_ENV, MigrationGuardError, postgres_database
from harmos.config import settings

def _refuse_live_without_confirmation() -> None:
    url = str(settings.DATABASE_URL or "")
    name = postgres_database(url)
    if name is None:
        return
    if os.environ.get(LIVE_OVERRIDE_ENV) != "1" or os.environ.get(LIVE_CONFIRM_ENV) != name:
        raise MigrationGuardError(
            f"refusing to read the live database; set {LIVE_OVERRIDE_ENV}=1 and {LIVE_CONFIRM_ENV}={name}")

_refuse_live_without_confirmation()
import sqlite3, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[0]
DB = PROJECT / "harmos.db"

print("=== HARMOS DB CHECK ===")
dbs = sorted(PROJECT.rglob("*.db"))
print(f"db files in project: {[str(d.relative_to(PROJECT)) for d in dbs]}")
if not DB.exists():
    sys.exit("harmos.db not found at project root")
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
print(f"alembic head : {c.execute('SELECT version_num FROM alembic_version').fetchone()[0]}")
print(f"journal_mode : {c.execute('PRAGMA journal_mode').fetchone()[0]}  (Stage 4 target: wal)")
print(f"foreign_keys : {c.execute('PRAGMA foreign_keys').fetchone()[0]}  (0 = INERT until listener fixes; Stage 4 G1)")
table_count = len(c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall())
print(f"tables       : {table_count}")
bypass = sorted((ROOT / "migrations").glob("apply_*_direct.py"))
print(f"bypass scripts: {[p.name for p in bypass] or 'NONE (good — Stage 4 deletes them)'}")
rec = c.execute("SELECT COUNT(*), MAX(length(pqc_signature_hex)) FROM execution_receipts").fetchone()
print(f"receipts     : count={rec[0]}, longest sig={rec[1]} hex (>=9254 expected post-Genesis)")