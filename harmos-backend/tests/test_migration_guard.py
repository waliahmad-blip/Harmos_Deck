"""Migration guards (decisions B5 and B21). Runs against temporary databases only."""

import importlib
from pathlib import Path

import pytest

from harmos.lib.migration_guard import (
    DESTRUCTIVE_OVERRIDE_ENV,
    LIVE_CONFIRM_ENV,
    LIVE_OVERRIDE_ENV,
    MigrationGuardError,
    assert_no_destructive,
    assert_not_live,
    destructive_revisions,
    postgres_database,
    sqlite_file,
)

BACKEND = Path(__file__).resolve().parents[1]
LIVE = BACKEND.parent / "harmos.db"


def test_live_database_refused_without_both_confirmations(tmp_path):
    url = f"sqlite:///{LIVE}"
    with pytest.raises(MigrationGuardError, match="refusing"):
        assert_not_live(url, LIVE, {})
    with pytest.raises(MigrationGuardError, match="must equal"):
        assert_not_live(url, LIVE, {LIVE_OVERRIDE_ENV: "1", LIVE_CONFIRM_ENV: "wrong.db"})


def test_live_database_allowed_with_both_confirmations():
    url = f"sqlite:///{LIVE}"
    assert_not_live(url, LIVE, {LIVE_OVERRIDE_ENV: "1", LIVE_CONFIRM_ENV: LIVE.name}) is None


def test_scratch_sqlite_is_never_refused(tmp_path):
    assert_not_live(f"sqlite:///{tmp_path / 'scratch.db'}", LIVE, {}) is None


def test_postgres_is_always_live_and_needs_both_confirmations():
    url = "postgresql://u:p@h/neondb"
    with pytest.raises(MigrationGuardError):
        assert_not_live(url, LIVE, {})
    with pytest.raises(MigrationGuardError):
        assert_not_live(url, LIVE, {LIVE_OVERRIDE_ENV: "1", LIVE_CONFIRM_ENV: "wrong"})
    assert assert_not_live(
        url, LIVE, {LIVE_OVERRIDE_ENV: "1", LIVE_CONFIRM_ENV: "neondb"}) is None


def test_postgres_database_name_is_parsed_from_every_driver_form():
    for url in (
        "postgresql://u:p@h/neondb",
        "postgresql://u:p@h/neondb?sslmode=require",
        "postgresql+asyncpg://u:p@h/neondb?ssl=require",
        "postgresql+psycopg://u:p@h/neondb",
    ):
        assert postgres_database(url) == "neondb"
    assert postgres_database("sqlite:///x.db") is None
    assert postgres_database("postgresql://u:p@h") is None


def test_sqlite_file_resolves_absolute_paths(tmp_path):
    assert sqlite_file(f"sqlite:///{tmp_path / 'x.db'}") == (tmp_path / "x.db").resolve()
    assert sqlite_file("postgresql://h/db") is None


def test_destructive_upgrade_is_flagged_and_downgrade_is_not():
    upgrade_drops = "def upgrade():\n    op.drop_table('t')\n\ndef downgrade():\n    pass\n"
    downgrade_drops = "def upgrade():\n    pass\n\ndef downgrade():\n    op.drop_table('t')\n"
    pairs = [("up", upgrade_drops), ("down", downgrade_drops)]
    assert destructive_revisions(pairs) == ["up"]


def test_destructive_pending_run_is_refused_unless_overridden():
    pairs = [("drop_rev", "def upgrade():\n    op.drop_column('t', 'c')\n\ndef downgrade():\n    pass\n")]
    with pytest.raises(MigrationGuardError, match="drop_rev"):
        assert_no_destructive(pairs, {})
    assert assert_no_destructive(pairs, {DESTRUCTIVE_OVERRIDE_ENV: "1"}) is None


def test_the_real_chain_has_exactly_two_destructive_upgrades():
    versions = BACKEND / "migrations" / "versions"
    pairs = [(p.stem, p.read_text(encoding="utf-8")) for p in sorted(versions.glob("*.py"))]
    assert destructive_revisions(pairs) == [
        "0015_retire_revenue_split",
        "0025_drop_state_transitions",
    ]


def test_env_refuses_a_destructive_step_on_a_scratch_database(tmp_path, monkeypatch):
    """End to end: 0014 builds, then 0015 (drops columns) is refused without the override."""
    from alembic import command
    from alembic.config import Config

    db = tmp_path / "scratch.db"
    monkeypatch.setenv("HARMOS_DB_URL", f"sqlite:///{db}")
    monkeypatch.delenv(DESTRUCTIVE_OVERRIDE_ENV, raising=False)
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(cfg, "0014_anchors_proofs")
    with pytest.raises(MigrationGuardError, match="0015_retire_revenue_split"):
        command.upgrade(cfg, "0015_retire_revenue_split")
