"""Database engine and session setup for harmos-backend."""
from __future__ import annotations

# Assumptions, recorded here because the modules around this one are outside this file:
#
# 1. When USE_SQLITE is true, the database file is named by SQLITE_PATH and the driver
#    prefix is supplied here: "sqlite" for the sync engine, "sqlite+aiosqlite" for the
#    async one. DATABASE_URL_SYNC and DATABASE_URL are read only when USE_SQLITE is
#    false, where they are expected to carry a driver of their own.
# 2. engine_for() returns the process-wide engine when it is given no argument, or the
#    module-level settings object. Given any other settings object it returns a fresh
#    engine that belongs to the caller, and dispose_engines() will not touch it.

import logging
import sqlite3
import threading
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Protocol

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, Engine
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from harmos.config import settings
from harmos.dburl import as_async, as_sync

logger = logging.getLogger(__name__)

# 0 means "fail immediately", which turns ordinary contention between the API and the
# cron anchor job into "database is locked" instead of a wait.
BUSY_TIMEOUT_MS: int = 5000

# No settings field covers pool recycling and none is being added. Thirty minutes keeps a
# pooled connection younger than the idle timeout most managed Postgres front ends apply.
POOL_RECYCLE_SECONDS: int = 1800

# Served by __getattr__ rather than listed here, so that a star import cannot build an
# engine as a side effect of reading __all__.
__all__ = [
    "Base",
    "engine_for",
    "get_sync_engine",
    "get_async_engine",
    "async_session_maker",
    "get_async_session",
    "AsyncSessionLocal",
    "dispose_engines",
    "dispose_engines_async",
]


class _SettingsLike(Protocol):
    USE_SQLITE: bool
    SQLITE_PATH: str
    DATABASE_URL: str
    DATABASE_URL_SYNC: str
    DB_ECHO: bool
    DB_POOL_SIZE: int
    DB_MAX_OVERFLOW: int


class Base(DeclarativeBase):
    """Declarative base shared by every model, and by Alembic's autogenerate."""


# Reentrant because the session factory locks the same guard the async engine does.
_engine_lock = threading.RLock()

_sync_engine: Engine | None = None
_async_engine: AsyncEngine | None = None
_async_session_factory: async_sessionmaker[AsyncSession] | None = None

_wal_warn_lock = threading.Lock()
_wal_warning_logged: bool = False


def _sync_url(config: _SettingsLike) -> str | URL:
    if config.USE_SQLITE:
        return URL.create("sqlite", database=str(config.SQLITE_PATH))
    return as_sync(config.DATABASE_URL_SYNC)


def _async_url(config: _SettingsLike) -> str | URL:
    if config.USE_SQLITE:
        return URL.create("sqlite+aiosqlite", database=str(config.SQLITE_PATH))
    return as_async(config.DATABASE_URL)


def _ensure_wal_journal_mode(dbapi_connection: Any) -> None:
    global _wal_warning_logged

    # The comparison needs a synchronous cursor; under aiosqlite fetchone() is awaitable,
    # so reading it here produces an unawaited coroutine and a "current mode: unknown"
    # warning on every async connection. There the pragma is re-issued instead, which is
    # idempotent for a file already in WAL.
    readable = isinstance(dbapi_connection, sqlite3.Connection)
    current = "unknown"
    cursor = dbapi_connection.cursor()
    try:
        if readable:
            row = cursor.execute("PRAGMA journal_mode").fetchone()
            current = str(row[0]).lower() if row else ""
            if current == "wal":
                return
        # WAL is stored in the database file, not carried per connection: once it is set
        # for this file, every later connection takes the branch above.
        cursor.execute("PRAGMA journal_mode = WAL")
    except Exception as exc:
        # A read-only handle is entitled to refuse, and refusing is not a reason to fail
        # the connection. Any DBAPI error lands here, which is why the catch is broad; the
        # report is bounded to one line per process so a pool of twenty does not repeat it.
        with _wal_warn_lock:
            first_report = not _wal_warning_logged
            _wal_warning_logged = True
        if first_report:
            logger.warning(
                "could not set the SQLite journal mode to WAL (current mode: %s); "
                "continuing on this connection: %s",
                current or "unknown",
                exc,
            )
    finally:
        cursor.close()


def _on_sqlite_connect(dbapi_connection: Any, _connection_record: Any) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        cursor.execute("PRAGMA foreign_keys = ON")
        # Read the pragma back only on a raw sqlite3 handle. Under aiosqlite this is an
        # adapter whose fetchone() is awaitable, and calling it from a synchronous
        # connect listener leaves a coroutine unawaited and corrupts the connection for
        # every caller after it — worse than the silent no-op the check exists to catch.
        if isinstance(dbapi_connection, sqlite3.Connection):
            if cursor.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise RuntimeError(
                    "SQLite foreign key enforcement did not engage on this connection"
                )
    finally:
        cursor.close()
    _ensure_wal_journal_mode(dbapi_connection)


def _attach_sqlite_policy(engine: Engine | AsyncEngine) -> None:
    # Bound to this engine's own connect event, never to the Engine class: a class-level
    # listener would fire inside the Alembic process and interfere with batch_alter_table
    # rebuilds, and it would follow every scratch engine the test suite builds.
    if engine.dialect.name != "sqlite":
        return
    # An AsyncEngine is a wrapper; the event belongs to the sync engine inside it. A plain
    # Engine has no .sync_engine at all, which is why the target is resolved, not assumed.
    event.listen(getattr(engine, "sync_engine", engine), "connect", _on_sqlite_connect)


def _build_sync_engine(config: _SettingsLike) -> Engine:
    url = _sync_url(config)
    if config.USE_SQLITE:
        engine = create_engine(
            url,
            echo=config.DB_ECHO,
            # Pooled connections are used by whichever thread asks for one; sqlite3
            # otherwise refuses to use a connection outside the thread that created it.
            connect_args={"check_same_thread": False},
        )
    else:
        engine = create_engine(
            url,
            echo=config.DB_ECHO,
            pool_size=config.DB_POOL_SIZE,
            max_overflow=config.DB_MAX_OVERFLOW,
            pool_pre_ping=True,
            pool_recycle=POOL_RECYCLE_SECONDS,
        )
    _attach_sqlite_policy(engine)
    return engine


def _build_async_engine(config: _SettingsLike) -> AsyncEngine:
    url = _async_url(config)
    if config.USE_SQLITE:
        engine = create_async_engine(
            url,
            echo=config.DB_ECHO,
            connect_args={"check_same_thread": False},
        )
    else:
        # A PgBouncer-style pooler (Neon's "-pooler" host) runs in transaction
        # mode and cannot keep server-side prepared statements across
        # connections. asyncpg caches them by default, which surfaces as
        # "prepared statement already exists" once more than one connection is
        # in play. The cache is disabled only for pooled hosts; a direct
        # connection keeps it, because the cache is a real performance win.
        connect_args: dict[str, Any] = {}
        if "-pooler" in str(url):
            connect_args["statement_cache_size"] = 0
        engine = create_async_engine(
            url,
            echo=config.DB_ECHO,
            pool_size=config.DB_POOL_SIZE,
            max_overflow=config.DB_MAX_OVERFLOW,
            pool_pre_ping=True,
            pool_recycle=POOL_RECYCLE_SECONDS,
            connect_args=connect_args,
        )
    _attach_sqlite_policy(engine)
    return engine


def get_sync_engine() -> Engine:
    """Return the shared sync engine, building it on first use."""
    global _sync_engine

    engine = _sync_engine
    if engine is not None:
        return engine
    with _engine_lock:
        if _sync_engine is None:
            _sync_engine = _build_sync_engine(settings)
        return _sync_engine


def engine_for(config: _SettingsLike | None = None) -> Engine:
    """Return a sync engine with the connection policy attached.

    Called with nothing, or with the module-level settings, this is the shared engine that
    the application already holds. Called with a distinct settings object it builds one
    that the caller owns, which is what the cron scripts do when they point at another
    file for a dry run.
    """
    if config is None or config is settings:
        return get_sync_engine()
    return _build_sync_engine(config)


def get_async_engine() -> AsyncEngine:
    """Return the shared async engine, building it on first use."""
    global _async_engine

    engine = _async_engine
    if engine is not None:
        return engine
    with _engine_lock:
        if _async_engine is None:
            _async_engine = _build_async_engine(settings)
        return _async_engine


def async_session_maker() -> async_sessionmaker[AsyncSession]:
    """Return the async sessionmaker bound to the shared async engine."""
    global _async_session_factory

    factory = _async_session_factory
    if factory is not None:
        return factory
    with _engine_lock:
        if _async_session_factory is None:
            _async_session_factory = async_sessionmaker(
                bind=get_async_engine(),
                expire_on_commit=False,
            )
        return _async_session_factory


def AsyncSessionLocal() -> AsyncSession:
    """Return a new async session. The name reads like a factory but yields an instance,
    which is how every existing caller uses it."""
    return async_session_maker()()


@asynccontextmanager
async def get_async_session() -> AsyncIterator[AsyncSession]:
    """Yield a session, commit when the block finishes, roll back when it raises."""
    session = AsyncSessionLocal()
    try:
        yield session
        await session.commit()
    except BaseException:
        # BaseException rather than Exception: a cancelled request must not leave a
        # half-applied transaction behind, and cancellation arrives as BaseException.
        await session.rollback()
        raise
    finally:
        await session.close()


def dispose_engines() -> None:
    """Release the shared sync engine. Idempotent, and safe before anything was built.

    The async engine is left standing on purpose: closing an async pool has to be awaited,
    and a close that is started and abandoned leaves connections behind. Use
    dispose_engines_async() when both halves need to go.
    """
    global _sync_engine

    with _engine_lock:
        engine = _sync_engine
        _sync_engine = None
    if engine is not None:
        engine.dispose()


async def dispose_engines_async() -> None:
    """Release the shared async engine and then the sync one. Idempotent."""
    global _async_engine, _async_session_factory

    with _engine_lock:
        engine = _async_engine
        _async_engine = None
        _async_session_factory = None
    if engine is not None:
        await engine.dispose()
    dispose_engines()


def __getattr__(name: str) -> Engine | AsyncEngine:
    # The two historical module attributes. Until now they were property objects, so
    # importing them handed back a descriptor that never called anything.
    if name == "sync_engine":
        return get_sync_engine()
    if name == "async_engine":
        return get_async_engine()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")