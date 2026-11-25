import pytest

from harmos.dburl import as_async, as_sync


def test_as_sync_maps_asyncpg_and_ssl() -> None:
    url = as_sync(
        "postgresql+asyncpg://user:pass@db.example/app"
        "?ssl=require&application_name=harmos"
    )
    assert url.drivername == "postgresql+psycopg"
    assert url.query["sslmode"] == "require"
    assert "ssl" not in url.query
    assert url.query["application_name"] == "harmos"


def test_as_async_maps_psycopg_and_sslmode() -> None:
    url = as_async(
        "postgresql+psycopg://user:pass@db.example/app?sslmode=require"
    )
    assert url.drivername == "postgresql+asyncpg"
    assert url.query["ssl"] == "require"
    assert "sslmode" not in url.query


def test_driverless_postgres_gets_explicit_sync_driver() -> None:
    assert as_sync("postgresql://db.example/app").drivername == "postgresql+psycopg"


def test_sqlite_urls_are_not_rewritten() -> None:
    url = "sqlite:///tmp/harmos.db"
    assert as_sync(url).drivername == "sqlite"
    assert as_async(url).drivername == "sqlite"


def test_conflicting_ssl_options_are_rejected() -> None:
    with pytest.raises(ValueError, match="refusing ambiguity"):
        as_sync(
            "postgresql+asyncpg://db.example/app"
            "?ssl=require&sslmode=verify-full"
        )
