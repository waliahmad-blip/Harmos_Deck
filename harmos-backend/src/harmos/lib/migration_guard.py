"""Guards for alembic runs against the live database (decisions B5 and B21).

Two rules apply to every migration run:

1. The live database is refused unless the operator sets both ``HARMOS_ALLOW_LIVE_DB=1``
   and ``HARMOS_LIVE_DB_CONFIRM`` to the live file's name. The name is an identifier check:
   it must be typed, not inherited from a default.
2. A pending migration whose ``upgrade()`` drops a column or a table is refused unless
   ``HARMOS_ALLOW_DESTRUCTIVE=1``. Only ``upgrade()`` is scanned. Destructive calls in
   ``downgrade()`` are expected and are not blocked.

The checks are plain functions so that tests can exercise them without running a migration
against any database.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from pathlib import Path

LIVE_OVERRIDE_ENV = "HARMOS_ALLOW_LIVE_DB"
LIVE_CONFIRM_ENV = "HARMOS_LIVE_DB_CONFIRM"
DESTRUCTIVE_OVERRIDE_ENV = "HARMOS_ALLOW_DESTRUCTIVE"

_SQLITE_PREFIX = "sqlite:///"
_POSTGRES_PREFIXES = ("postgresql://", "postgresql+asyncpg://", "postgresql+psycopg://")
_DESTRUCTIVE_CALL = re.compile(r"\.(drop_column|drop_table)\(")


class MigrationGuardError(RuntimeError):
    """A migration run was refused by a guard."""


def sqlite_file(url: str) -> Path | None:
    """The resolved file path behind a ``sqlite:///`` URL, or None for any other URL."""
    if not url.startswith(_SQLITE_PREFIX):
        return None
    return Path(url[len(_SQLITE_PREFIX):]).resolve()


def postgres_database(url: str) -> str | None:
    """The database name behind a PostgreSQL URL, or None for any other URL.

    Every PostgreSQL target is treated as live: a hosted database has no local
    file to compare against, so there is no safe way to tell a scratch instance
    from the one the gateway serves. The operator names the database explicitly.
    """
    if not url.startswith(_POSTGRES_PREFIXES):
        return None
    without_query = url.split("?", 1)[0]
    scheme_sep = without_query.find("://")
    if scheme_sep == -1:
        return None
    # Everything after "://" is netloc, then optionally "/<database>". Splitting
    # on the LAST slash would treat the netloc itself as the database name when
    # no path is present, so the first slash after the scheme is the boundary.
    remainder = without_query[scheme_sep + 3:]
    if "/" not in remainder:
        return None
    name = remainder.split("/", 1)[1]
    if not name:
        return None
    return name


def assert_not_live(url: str, live_path: Path, environ: Mapping[str, str]) -> None:
    """Refuse a run against the live database unless both confirmations are present.

    SQLite: the target must be the live file, confirmed by file name.
    PostgreSQL: every target is live, confirmed by database name.
    """
    target = sqlite_file(url)
    if target is not None:
        if target != live_path.resolve():
            return
        expected = live_path.name
        label = "live file name"
    else:
        expected = postgres_database(url)
        if expected is None:
            return
        label = "live database name"
    if environ.get(LIVE_OVERRIDE_ENV) != "1":
        raise MigrationGuardError(
            f"refusing to migrate the live database; set {LIVE_OVERRIDE_ENV}=1 and "
            f"{LIVE_CONFIRM_ENV}={expected}"
        )
    if environ.get(LIVE_CONFIRM_ENV) != expected:
        raise MigrationGuardError(
            f"{LIVE_CONFIRM_ENV} must equal the {label}, {expected}"
        )


def upgrade_body(source: str) -> str:
    """The text of ``upgrade()`` in a migration module, without ``downgrade()``."""
    if "def upgrade" not in source:
        return ""
    body = source.split("def upgrade", 1)[1]
    return body.split("def downgrade", 1)[0]


def destructive_revisions(pending: Iterable[tuple[str, str]]) -> list[str]:
    """Revisions among ``(revision, source)`` pairs whose upgrade drops a column or a table."""
    return [rev for rev, source in pending if _DESTRUCTIVE_CALL.search(upgrade_body(source))]


def assert_no_destructive(pending: Iterable[tuple[str, str]], environ: Mapping[str, str]) -> None:
    """Refuse a pending run that contains a destructive upgrade, unless overridden."""
    flagged = destructive_revisions(pending)
    if flagged and environ.get(DESTRUCTIVE_OVERRIDE_ENV) != "1":
        raise MigrationGuardError(
            "pending upgrades drop data: " + ", ".join(flagged)
            + f". Set {DESTRUCTIVE_OVERRIDE_ENV}=1 only after a verified backup."
        )
