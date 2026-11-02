# -*- coding: utf-8 -*-
"""Harmos Async Database Engine — Lazy Initialization
USPTO Patent #63/915,788
"""
from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from harmos.config import settings


class Base(DeclarativeBase):
    pass


_async_engine = None
_sync_engine = None
_async_session_local = None


def _build_async_url() -> str:
    if settings.USE_SQLITE:
        return "sqlite+aiosqlite:///" + settings.SQLITE_PATH
    return settings.DATABASE_URL


def _build_sync_url() -> str:
    if settings.USE_SQLITE:
        return "sqlite:///" + settings.SQLITE_PATH
    return settings.DATABASE_URL_SYNC


def _engine_kwargs() -> dict:
    if settings.USE_SQLITE:
        return {"echo": settings.DB_ECHO}
    return {
        "pool_size": settings.DB_POOL_SIZE,
        "max_overflow": settings.DB_MAX_OVERFLOW,
        "echo": settings.DB_ECHO,
    }


def _attach_sqlite_pragmas(engine) -> None:
    """SQLite enforces foreign keys per connection; every engine needs this."""
    if not settings.USE_SQLITE:
        return

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()


def get_async_engine():
    global _async_engine
    if _async_engine is None:
        _async_engine = create_async_engine(_build_async_url(), **_engine_kwargs())
        _attach_sqlite_pragmas(_async_engine)
    return _async_engine


def get_sync_engine():
    global _sync_engine
    if _sync_engine is None:
        engine = create_engine(_build_sync_url(), **_engine_kwargs())
        _attach_sqlite_pragmas(engine)
        _sync_engine = engine
    return _sync_engine


def AsyncSessionLocal():
    global _async_session_local
    if _async_session_local is None:
        _async_session_local = async_sessionmaker(
            bind=get_async_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _async_session_local()


# Backward-compatible accessors
async_engine = property(lambda self: get_async_engine())
sync_engine = property(lambda self: get_sync_engine())