"""Migration 0016: the legacy checkpoint table exists, is unique, and reverses cleanly.

The migration runs against a temporary database. ``migrations/env.py`` reads
``HARMOS_DB_URL``, so the test sets that variable for its own run. The test
refuses to run if the URL would point at the live database.

Both unique constraints are named and asserted in the emitted DDL, each is
exercised separately, and the downgrade is proven to drop the table.
"""

import os
import sqlite3
from pathlib import Path

import pytest
import sqlalchemy as sa

from harmos.models import LegacyReceiptCheckpointModel

BACKEND = Path(__file__).resolve().parents[1]
LIVE_DB = BACKEND.parent / "harmos.db"
TARGET = "0016_legacy_receipt_checkpoints"
PREVIOUS = "0015_retire_revenue_split"
TABLE = "legacy_receipt_checkpoints"

ROW = {
    "checkpoint_id": "legacy-20261116-01",
    "manifest_sha256": "ab" * 32,
    "manifest_path": "docs/collab/legacy_receipts_manifest.json",
    "signer_fingerprint": "cd" * 8,
    "row_count": 16,
    "pqc_verified": 2,
    "legacy_unverified": 14,
    "created_at": 1.0,
}

INSERT = sa.text(
    f"insert into {TABLE} (checkpoint_id, manifest_sha256, manifest_path,"
    " signer_fingerprint, row_count, pqc_verified, legacy_unverified, created_at)"
    " values (:checkpoint_id, :manifest_sha256, :manifest_path, :signer_fingerprint,"
    " :row_count, :pqc_verified, :legacy_unverified, :created_at)")


def _table_names(path: Path) -> set[str]:
    with sqlite3.connect(path) as conn:
        return {row[0] for row in conn.execute("select name from sqlite_master where type='table'")}


def _table_ddl(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        row = conn.execute("select sql from sqlite_master where name=?", (TABLE,)).fetchone()
    return row[0] if row else ""


def _config():
    from alembic.config import Config
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    return cfg


@pytest.fixture()
def keep_loggers_enabled():
    """alembic's env.py loads a logging config that disables existing loggers. Restore them."""
    import logging
    before = {name: lg.disabled for name, lg in logging.root.manager.loggerDict.items()
              if isinstance(lg, logging.Logger)}
    yield
    for name, was_disabled in before.items():
        logging.getLogger(name).disabled = was_disabled


@pytest.fixture()
def migrated(tmp_path, monkeypatch, keep_loggers_enabled):
    from alembic import command

    db = tmp_path / "migrate.db"
    assert db.resolve() != LIVE_DB.resolve(), "refusing to migrate the live database"
    monkeypatch.setenv("HARMOS_DB_URL", f"sqlite:///{db}")
    monkeypatch.setenv("HARMOS_ALLOW_DESTRUCTIVE", "1")  # scratch database only
    command.upgrade(_config(), TARGET)
    yield db
    if db.exists():
        os.remove(db)


def test_model_table_name_and_columns():
    cols = {c.name for c in LegacyReceiptCheckpointModel.__table__.columns}
    assert {"checkpoint_id", "manifest_sha256", "manifest_path", "signer_fingerprint",
            "row_count", "pqc_verified", "legacy_unverified", "created_at"} <= cols


def test_every_column_is_not_nullable():
    for column in LegacyReceiptCheckpointModel.__table__.columns:
        assert column.nullable is False, column.name


def test_migration_creates_the_table(migrated):
    assert TABLE in _table_names(migrated)


def test_migration_declares_both_named_unique_constraints(migrated):
    ddl = _table_ddl(migrated)
    assert "uq_legacy_checkpoint_id" in ddl
    assert "uq_legacy_checkpoint_manifest" in ddl


def test_a_row_round_trips(migrated):
    engine = sa.create_engine(f"sqlite:///{migrated}")
    with engine.begin() as conn:
        conn.execute(INSERT, ROW)
        count = conn.execute(sa.text(f"select count(*) from {TABLE}")).scalar_one()
    engine.dispose()
    assert count == 1


def test_a_duplicate_checkpoint_id_is_refused(migrated):
    engine = sa.create_engine(f"sqlite:///{migrated}")
    with engine.begin() as conn:
        conn.execute(INSERT, ROW)
    with pytest.raises(sa.exc.IntegrityError):
        with engine.begin() as conn:
            conn.execute(INSERT, {**ROW, "manifest_sha256": "ef" * 32})
    engine.dispose()


def test_a_duplicate_manifest_is_refused(migrated):
    engine = sa.create_engine(f"sqlite:///{migrated}")
    with engine.begin() as conn:
        conn.execute(INSERT, ROW)
    with pytest.raises(sa.exc.IntegrityError):
        with engine.begin() as conn:
            conn.execute(INSERT, {**ROW, "checkpoint_id": "legacy-20261116-02"})
    engine.dispose()


def test_downgrade_drops_the_table(migrated):
    from alembic import command
    command.downgrade(_config(), PREVIOUS)
    assert TABLE not in _table_names(migrated)
