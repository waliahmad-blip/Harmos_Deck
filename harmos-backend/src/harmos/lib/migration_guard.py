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
_DESTRUCTIVE_CALL = re.compile(r"\.(drop_column|drop_table)\(")


class MigrationGuardError(RuntimeError):
    """A migration run was refused by a guard."""


def sqlite_file(url: str) -> Path | None:
    """The resolved file path behind a ``sqlite:///`` URL, or None for any other URL."""
    if not url.startswith(_SQLITE_PREFIX):
        return None
    return Path(url[len(_SQLITE_PREFIX):]).resolve()


def assert_not_live(url: str, live_path: Path, environ: Mapping[str, str]) -> None:
    """Refuse a run against the live database unless both confirmations are present."""
    target = sqlite_file(url)
    if target is None or target != live_path.resolve():
        return
    if environ.get(LIVE_OVERRIDE_ENV) != "1":
        raise MigrationGuardError(
            f"refusing to migrate the live database; set {LIVE_OVERRIDE_ENV}=1 and "
            f"{LIVE_CONFIRM_ENV}={live_path.name}"
        )
    if environ.get(LIVE_CONFIRM_ENV) != live_path.name:
        raise MigrationGuardError(
            f"{LIVE_CONFIRM_ENV} must equal the live file name, {live_path.name}"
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
