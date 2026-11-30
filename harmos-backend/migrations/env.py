# -*- coding: utf-8 -*-
"""Alembic Env Configuration"""
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
from alembic.script.revision import RangeNotAncestorError
from harmos.database import Base
from harmos.dburl import as_sync
from harmos.models import *  # noqa: F401,F403

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Prefer the application's own settings so migrations always target the same
# database the gateway serves (HARMOS_DB_URL env var overrides everything).
import os
from harmos.config import settings

# Alembic is synchronous: normalize PostgreSQL to psycopg at this boundary.
_url = as_sync(
    os.environ.get("HARMOS_DB_URL")
    or (
        ("sqlite:///" + settings.SQLITE_PATH)
        if settings.USE_SQLITE
        else settings.DATABASE_URL_SYNC
    )
)
_url_text = str(_url)
# ConfigParser requires percent-escaping for URL-encoded credentials.
config.set_main_option("sqlalchemy.url", _url_text.replace("%", "%%"))

from pathlib import Path as _Path
from harmos.lib.migration_guard import assert_not_live
assert_not_live(_url_text, _Path(settings.SQLITE_PATH), os.environ)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def _url_is_async(url: str) -> bool:
    """True when the URL names an asyncio driver (asyncpg, aiosqlite)."""
    from sqlalchemy.engine import make_url
    try:
        return bool(make_url(url).get_dialect().is_async)
    except Exception:
        return False


def run_sync_migrations() -> None:
    """Synchronous path: sqlite scratch databases and psycopg URLs."""
    from sqlalchemy import create_engine
    url = config.get_main_option("sqlalchemy.url")
    engine = create_engine(url, poolclass=pool.NullPool)
    try:
        with engine.connect() as connection:
            do_run_migrations(connection)
    finally:
        engine.dispose()


def run_migrations_online() -> None:
    """Async engine for an async URL; sync engine for a sync URL.

    The async path reads HARMOS_DB_URL raw: dburl.as_sync rewrites
    +asyncpg to +psycopg, which fails Neon SNI on the same password.
    A sqlite:// URL — every test scratch database — is sync, and
    create_async_engine refuses it: 'pysqlite' is not async.
    """
    import asyncio
    connectable = config.attributes.get("connection", None)
    if connectable is not None:
        do_run_migrations(connectable)
        return
    raw = os.environ.get("HARMOS_DB_URL") or config.get_main_option("sqlalchemy.url")
    if _url_is_async(raw):
        asyncio.run(run_async_migrations())
    else:
        run_sync_migrations()


async def run_async_migrations() -> None:
    """Read HARMOS_DB_URL directly — bypass dburl.as_sync. dburl
    converts +asyncpg to +psycopg, which fails Neon SNI on the
    same password. Reading env preserves the working asyncpg URL."""
    import os
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy import pool

    url = os.environ.get("HARMOS_DB_URL")
    if not url:
        url = config.get_main_option("sqlalchemy.url")
    if not url:
        raise RuntimeError("HARMOS_DB_URL not set and no sqlalchemy.url")

    connectable = create_async_engine(url, poolclass=pool.NullPool)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()

def do_run_migrations(connection) -> None:
    if connection.dialect.name == "sqlite":
        # This module imports harmos.database, so the FK pragma would arrive with any
        # engine routed through its factory — and batch_alter_table drops and recreates
        # tables, which FK enforcement breaks mid-rebuild. Stated here rather than left
        # to chance. Must precede context.configure: the pragma no-ops inside a transaction.
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory
    from harmos.lib.migration_guard import assert_no_destructive
    script = ScriptDirectory.from_config(config)
    try:
        target = context.get_revision_argument() or "head"
    except KeyError:
        # `alembic current` and `alembic history` never set a destination
        # revision, so get_revision_argument() raises. The pending scan is
        # only meaningful for upgrade/downgrade; defaulting to head keeps
        # the read-only commands working instead of crashing them.
        target = "head"
    if target == "head" or target not in {r.revision for r in script.walk_revisions()}:
        target = script.get_current_head()
    current = MigrationContext.configure(connection).get_current_heads()
    # iterate_revisions(upper, lower) only walks upward. On a downgrade the
    # current revision sits above the target, so the bounds must swap or this
    # raises RangeNotAncestorError before a single migration runs.
    try:
        pending = list(script.iterate_revisions(target, current[0] if current else "base"))
    except RangeNotAncestorError:
        pending = list(script.iterate_revisions(current[0], target))
    assert_no_destructive(
        [(rev.revision, _Path(rev.path).read_text(encoding="utf-8")) for rev in pending],
        os.environ,
    )
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()
    # begin_transaction() is a no-op for SQLite ("assume non-transactional DDL"), so
    # the version stamp lands in an implicit transaction that connection.close() throws
    # away: the tables appear, alembic_version stays empty, and a later upgrade replays
    # from 0001. Committing here is what makes `alembic upgrade head` build a database.
    connection.commit()
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()