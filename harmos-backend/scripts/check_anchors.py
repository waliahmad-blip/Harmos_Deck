# -*- coding: utf-8 -*-
"""Hourly read-only monitor for epochs that never reached Bitcoin.

Answers one question: is there an epoch that was submitted to the
OpenTimestamps calendars more than --threshold-hours ago (default 26.0)
and still has not resolved to a Bitcoin block? Every such epoch raises a
sentinel alert -- one WARNING log line per epoch, event name
"epoch_unanchored" -- and the run exits 3.

This script is a read-only monitor: it never writes, never anchors,
never upgrades a proof, never contacts a calendar or a Bitcoin node, and
never claims a proof is anchored; it only reports that a submitted epoch
has not yet resolved.

Exit codes:
    0  nothing stale; an empty epoch_anchors table is a quiet day, not an alarm
    1  configuration error, naming the exact missing slot
    2  database error: table missing, unreadable, or a value of the wrong type
    3  one or more epochs pending beyond the threshold -- the alarm condition
    5  internal error, logged with its traceback

With --json, a completed check prints exactly one object on stdout:
{"stale": [...], "count": N, "threshold_hours": H, "checked_at": <now>};
log lines go to stderr in that mode so stdout stays machine-readable. On
exit codes 1, 2 and 5, stdout stays empty and the reason is on stderr.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import sys
import time
import traceback
from typing import Any, Dict, List, Optional, Sequence, Tuple

import sqlalchemy as sa

from harmos.config import Settings
from harmos.database import engine_for
from harmos.services.sentinel_service import AnomalySeverity, classify_stale_epochs

logger = logging.getLogger("harmos.scripts.check_anchors")

DEFAULT_THRESHOLD_HOURS: float = 26.0

EXIT_OK: int = 0
EXIT_CONFIG: int = 1
EXIT_DATABASE: int = 2
EXIT_STALE_ALERT: int = 3
EXIT_INTERNAL: int = 5


class _ConfigurationError(Exception):
    """A Settings slot the monitor requires is missing or empty."""

    def __init__(self, slot: str, detail: str) -> None:
        super().__init__(f"{slot}: {detail}")
        self.slot: str = slot
        self.detail: str = detail


# 'failed' rows are deliberately outside this query. A failed submission is
# a different failure with a different owner: reporting it as merely
# unanchored would misattribute it, and it is not healthy either -- it is
# simply not this check's question.
_STALE_CANDIDATES_SQL = sa.text(
    "SELECT anchor_id, epoch_day, merkle_root, status, submitted_at "
    "FROM epoch_anchors "
    "WHERE status = 'pending' AND submitted_at < :cutoff "
    "ORDER BY submitted_at ASC"
)


def _parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.check_anchors",
        description=(
            "Read-only monitor: alarm when an epoch submitted to the "
            "OpenTimestamps calendars is still unanchored past the threshold."
        ),
    )
    parser.add_argument(
        "--threshold-hours",
        type=float,
        default=DEFAULT_THRESHOLD_HOURS,
        help="hours after which an unresolved pending epoch is stale (default: %(default)s)",
    )
    parser.add_argument(
        "--now",
        type=float,
        default=None,
        help="pin the clock to this Unix-seconds value (default: the real clock)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print one machine-readable JSON object on stdout; log lines go to stderr",
    )
    return parser.parse_args(list(argv) if argv is not None else None)


def _resolve_database_url(settings: Settings) -> str:
    if bool(settings.USE_SQLITE):
        sqlite_path = str(settings.SQLITE_PATH or "").strip()
        if not sqlite_path:
            raise _ConfigurationError(
                "SQLITE_PATH", "USE_SQLITE is true but SQLITE_PATH is empty"
            )
        return f"sqlite:///{sqlite_path}"
    sync_url = str(settings.DATABASE_URL_SYNC or "").strip()
    if not sync_url:
        raise _ConfigurationError(
            "DATABASE_URL_SYNC", "USE_SQLITE is false but DATABASE_URL_SYNC is empty"
        )
    return sync_url


def _settings_failure_slots(exc: BaseException) -> List[str]:
    """Field names a Settings validation failure complains about -- names only.

    Validation errors carry the offending values alongside the field
    names, and a rejected DATABASE_URL_SYNC can embed credentials, so
    only the locations are surfaced; values never reach a log line.
    """
    errors_method = getattr(exc, "errors", None)
    if not callable(errors_method):
        return []
    try:
        raw_errors = errors_method()
    except Exception:
        # Introspection only: an errors() that itself fails must never
        # mask the original exception, so the caller re-raises it.
        return []
    if not isinstance(raw_errors, (list, tuple)):
        return []
    slots: List[str] = []
    for item in raw_errors:
        if not isinstance(item, dict):
            continue
        location = item.get("loc")
        if not location:
            continue
        slots.append(".".join(str(part) for part in location))
    return slots


def _fetch_stale_candidates(settings: Settings, cutoff: float) -> List[Dict[str, Any]]:
    engine = engine_for(settings)
    try:
        with engine.connect() as connection:
            rows = connection.execute(_STALE_CANDIDATES_SQL, {"cutoff": cutoff})
            # The classifier is pure and knows nothing about SQLAlchemy, so the
            # boundary hands it dicts rather than leaking Row objects into a
            # file that has never touched a database.
            return [dict(row._mapping) for row in rows]
    finally:
        engine.dispose()


def _log_failure_with_traceback(
    summary: str, exc: BaseException, sensitive_strings: Sequence[str]
) -> None:
    """Logs the failure and its traceback at ERROR, masking sensitive values.

    The database URL is the one credential-bearing string this script ever
    touches, and exception text can echo it, so every sensitive string is
    masked before a line is written.
    """
    message = str(exc)
    frames = "".join(traceback.format_tb(exc.__traceback__))
    for sensitive in sensitive_strings:
        if sensitive:
            message = message.replace(sensitive, "<redacted>")
            frames = frames.replace(sensitive, "<redacted>")
    logger.error("%s (%s): %s", summary, type(exc).__name__, message)
    logger.error("traceback:\n%s", frames)


def _alert_sort_key(alert: Dict[str, Any]) -> Tuple[float, int]:
    age = alert.get("age_hours")
    age_value: float = (
        float(age) if isinstance(age, (int, float)) and not isinstance(age, bool) else 0.0
    )
    day = alert.get("epoch_day")
    day_value: int = day if isinstance(day, int) and not isinstance(day, bool) else 0
    return (-age_value, day_value)


def _severity_text(value: Any) -> str:
    if isinstance(value, AnomalySeverity):
        return str(value.value)
    if value is None:
        return ""
    return str(value)


def _rounded_age(value: Any) -> Optional[float]:
    if value is None:
        return None
    return round(float(value), 1)


def _alert_record(alert: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "epoch_day": alert.get("epoch_day"),
        "anchor_id": str(alert.get("anchor_id") or ""),
        "merkle_root": str(alert.get("merkle_root") or ""),
        "age_hours": _rounded_age(alert.get("age_hours")),
        "severity": _severity_text(alert.get("severity")),
    }


def _emit_alert(record: Dict[str, Any]) -> None:
    logger.warning(
        "epoch_unanchored epoch_day=%s anchor_id=%s merkle_root=%s age_hours=%s severity=%s",
        record["epoch_day"],
        record["anchor_id"],
        record["merkle_root"],
        record["age_hours"],
        record["severity"],
    )


def _run(args: argparse.Namespace) -> Tuple[int, Optional[Dict[str, Any]]]:
    threshold_hours: float = args.threshold_hours
    now: float = args.now if args.now is not None else time.time()

    if not math.isfinite(threshold_hours) or threshold_hours <= 0.0:
        logger.error(
            "configuration error: --threshold-hours must be a positive number, got %r",
            threshold_hours,
        )
        return EXIT_CONFIG, None
    if not math.isfinite(now):
        logger.error(
            "configuration error: --now must be a finite Unix timestamp, got %r",
            now,
        )
        return EXIT_CONFIG, None

    try:
        settings = Settings()
        database_url = _resolve_database_url(settings)
    except _ConfigurationError as exc:
        logger.error("configuration error: slot %s -- %s", exc.slot, exc.detail)
        return EXIT_CONFIG, None
    except Exception as exc:
        slots = _settings_failure_slots(exc)
        if not slots:
            # Not a validation failure this script can name; treat it as
            # internal and let main() log the traceback and exit 5.
            raise
        logger.error(
            "configuration error: Settings slot(s) missing or invalid: %s",
            ", ".join(slots),
        )
        return EXIT_CONFIG, None

    # submitted_at is Unix seconds, so the staleness boundary is plain
    # clock arithmetic: now minus threshold-hours worth of seconds. Only
    # rows strictly older than the cutoff can possibly be stale; which of
    # them actually are is the classifier's rule, never this script's.
    cutoff = now - threshold_hours * 3600.0

    try:
        candidate_rows = _fetch_stale_candidates(settings, cutoff)
    except (sa.exc.SQLAlchemyError, OSError) as exc:
        _log_failure_with_traceback(
            "database error reading epoch_anchors", exc, (database_url,)
        )
        return EXIT_DATABASE, None

    # Zero candidates -- an empty table, or a day with nothing past the
    # cutoff -- is a quiet day, not an alarm: rows exist only when an
    # epoch was actually submitted, so absence means absence of
    # submissions, not an unanchored epoch that vanished. An empty list
    # from the classifier is therefore a success.
    try:
        alerts: List[Dict[str, Any]] = classify_stale_epochs(
            candidate_rows, now=now, threshold_hours=threshold_hours
        )
        alerts.sort(key=_alert_sort_key)
        records: List[Dict[str, Any]] = [_alert_record(alert) for alert in alerts]
    except (TypeError, ValueError) as exc:
        _log_failure_with_traceback(
            "database error: a value read from epoch_anchors has the wrong type",
            exc,
            (database_url,),
        )
        return EXIT_DATABASE, None

    for record in records:
        _emit_alert(record)

    payload: Dict[str, Any] = {
        "stale": records,
        "count": len(records),
        "threshold_hours": threshold_hours,
        "checked_at": now,
    }
    if records:
        return EXIT_STALE_ALERT, payload
    return EXIT_OK, payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    args = _parse_args(argv)
    try:
        code, payload = _run(args)
    except Exception:
        logger.exception("internal error in check_anchors")
        return EXIT_INTERNAL
    if args.json and payload is not None:
        print(json.dumps(payload))
    return code


if __name__ == "__main__":
    sys.exit(main())