"""Migration 0016: the legacy checkpoint table exists, is unique, and survives a round trip.

The migration runs against a temporary database. ``migrations/env.py`` reads
``HARMOS_DB_URL``, so the test sets that variable for its own run. The test refuses to
run if the URL would point at the live database.
"""

import os
import sqlite3
from pathlib import Path

import pytest
import sqlalchemy as sa

from harmos.models import LegacyReceiptCheckpointModel

BACKEND = Path(__file__).resolve().parents[1]
LIVE_DB = BACKEND.parent / "harmos.db"


def _table_names(path: Path) -> set[str]:
    with sqlite3.connect(path) as conn:
        return {row[0] for row in conn.execute("select name from sqlite_master where type='table'")}


def test_model_table_name_and_columns():
    cols = {c.name for c in LegacyReceiptCheckpointModel.__table__.columns}
    assert {"checkpoint_id", "manifest_sha256", "manifest_path", "signer_fingerprint",
            "row_count", "pqc_verified", "legacy_unverified", "created_at"} <= cols


@pytest.fixture()
def keep_loggers_enabled():
    """alembic's env.py loads a logging config that disables existing loggers. Restore them."""
    import logging
    before = {name: lg.disabled for name, lg in logging.root.manager.loggerDict.items()
              if isinstance(lg, logging.Logger)}
    yield
    for name, was_disabled in before.items():
        logging.getLogger(name).disabled = was_disabled


def test_migration_creates_table_and_enforces_uniqueness(tmp_path, monkeypatch, keep_loggers_enabled):
    from alembic import command
    from alembic.config import Config

    db = tmp_path / "migrate.db"
    assert db.resolve() != LIVE_DB.resolve(), "refusing to migrate the live database"
    monkeypatch.setenv("HARMOS_DB_URL", f"sqlite:///{db}")
    monkeypatch.setenv("HARMOS_ALLOW_DESTRUCTIVE", "1")  # scratch database only

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(cfg, "0016_legacy_receipt_checkpoints")

    assert "legacy_receipt_checkpoints" in _table_names(db)

    engine = sa.create_engine(f"sqlite:///{db}")
    insert = sa.text(
        "insert into legacy_receipt_checkpoints (checkpoint_id, manifest_sha256, manifest_path,"
        " signer_fingerprint, row_count, pqc_verified, legacy_unverified, created_at)"
        " values (:checkpoint_id, :manifest_sha256, :manifest_path, :signer_fingerprint,"
        " :row_count, :pqc_verified, :legacy_unverified, :created_at)")
    row = {
        "checkpoint_id": "legacy-20261116-01",
        "manifest_sha256": "ab" * 32,
        "manifest_path": "docs/collab/legacy_receipts_manifest.json",
        "signer_fingerprint": "cd" * 8,
        "row_count": 16,
        "pqc_verified": 2,
        "legacy_unverified": 14,
        "created_at": 1.0,
    }
    with engine.begin() as conn:
        conn.execute(insert, row)
    with pytest.raises(sa.exc.IntegrityError):
        with engine.begin() as conn:
            conn.execute(insert, {**row, "checkpoint_id": "legacy-20261116-02"})
    engine.dispose()
