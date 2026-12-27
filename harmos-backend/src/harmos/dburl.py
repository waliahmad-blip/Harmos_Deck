"""Database URL resolution (SQLite for CI and tests)."""
from __future__ import annotations

from sqlalchemy.engine import URL, make_url


def _convert(url: str | URL, *, asynchronous: bool) -> URL:
    parsed = make_url(url)
    if parsed.get_backend_name() != "postgresql":
        return parsed

    driver = "postgresql+asyncpg" if asynchronous else "postgresql+psycopg"
    source_ssl = "sslmode" if asynchronous else "ssl"
    target_ssl = "ssl" if asynchronous else "sslmode"
    query = dict(parsed.query)

    if source_ssl in query and target_ssl in query:
        raise ValueError(
            f"URL contains both {source_ssl}= and {target_ssl}=; refusing ambiguity"
        )
    if source_ssl in query:
        query[target_ssl] = query.pop(source_ssl)

    return parsed.set(drivername=driver, query=query)


def as_sync(url: str | URL) -> URL:
    """Return a synchronous SQLAlchemy URL; PostgreSQL uses psycopg."""
    return _convert(url, asynchronous=False)


def as_async(url: str | URL) -> URL:
    """Return an asynchronous SQLAlchemy URL; PostgreSQL uses asyncpg."""
    return _convert(url, asynchronous=True)
