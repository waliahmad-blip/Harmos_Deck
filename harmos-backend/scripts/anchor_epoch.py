"""Anchor one HARMOS daily receipt epoch to OpenTimestamps calendars.

CLI
    python -m scripts.anchor_epoch [--epoch-day YYYYMMDD] [--dry-run]
                                   [--timeout SECONDS] [--attempts N] [--json]

--epoch-day defaults to yesterday in UTC; today's epoch is not sealed.
--dry-run computes and prints the Merkle root and leaf count, submits nothing
and writes nothing. --json prints one machine-readable object on stdout and
nothing else; all log output goes to stderr.

Exit codes
    0  anchored, or nothing to anchor this day (empty epoch / dry-run)
    1  configuration error -- a missing or unconfirmed slot, named exactly
    2  database error -- unreadable table or malformed stored hash
    3  no calendar accepted the root
    4  already anchored -- this epoch_day already has a row
    5  internal error -- anything unexpected

Guarantee
    This script never claims a proof is complete: every anchor is written with
    status="pending", block_height NULL and completed_at NULL, and no code path
    sets status="complete" or writes bitcoin_height. Resolution to a Bitcoin
    block height is the upgrade path's job, against the node, later. The script
    never writes to crontab, starts or stops a service, or calls the Bitcoin RPC.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import logging
import os
import secrets
import sys
import time
from collections.abc import Mapping

import sqlalchemy as sa

from harmos.config import Settings
from harmos.database import engine_for
from harmos.lib.epoch import (
    epoch_root,
    inclusion_path,
    normalise_digest,
    EmptyEpochError,
    EpochError,
)
from harmos.lib.anchors_ots import (
    submit_root,
    load_config,
    OtsConfig,
    Submission,
    CalendarVerdict,
    NoCalendarAccepted,
    UnconfirmedResource,
    MalformedRoot,
    AnchorsOtsError,
)

logger = logging.getLogger(__name__)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m scripts.anchor_epoch")
    parser.add_argument("--epoch-day", type=str, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def _configure_logging() -> None:
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        logger.addHandler(handler)
        logger.propagate = False
    logger.setLevel(logging.INFO)


def _resolve_epoch_day(raw: str | None) -> int:
    if raw is None:
        yesterday = dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)
        return int(yesterday.strftime("%Y%m%d"))
    return int(raw)


def _utc_bounds(epoch_day: int) -> tuple[float, float]:
    # UTC day boundary: midnight-to-midnight in UTC, computed from the YYYYMMDD day index.
    day = dt.datetime.strptime(f"{epoch_day:08d}", "%Y%m%d").replace(
        tzinfo=dt.timezone.utc
    )
    start = day.timestamp()
    return start, start + 86400.0


def _log_state(
    event: str,
    epoch_day: int,
    receipt_count: int,
    root: str | None,
    exit_code: int,
    detail: str = "",
) -> None:
    logger.info(
        "state=%s epoch_day=%d receipt_count=%d root=%s exit_code=%d %s",
        event,
        epoch_day,
        receipt_count,
        root if root is not None else "-",
        exit_code,
        detail,
    )


def _redact(detail: str, *secrets: str) -> str:
    for secret in secrets:
        if secret and secret in detail:
            detail = detail.replace(secret, "<redacted>")
    return detail


def _config_calendars(config: OtsConfig) -> list[str]:
    raw = getattr(config, "calendars", None)
    if raw is None and isinstance(config, Mapping):
        raw = config.get("calendars")
    if raw is None:
        raise AnchorsOtsError("config has no calendars")
    return [str(url) for url in raw]


def _extract_verdicts(submission: Submission) -> list[CalendarVerdict]:
    raw = getattr(submission, "verdicts", None)
    if raw is None:
        raw = getattr(submission, "accepted", None)
    if raw is None:
        return []
    return list(raw)


def _no_calendar_reasons(exc: NoCalendarAccepted) -> list[str]:
    raw = getattr(exc, "verdicts", None)
    if raw is None:
        sub = getattr(exc, "submission", None)
        if sub is not None:
            raw = getattr(sub, "verdicts", None)
    if not raw:
        return [str(exc)]
    return [
        f"{getattr(v, 'calendar_url', '?')}: {getattr(v, 'reason', str(v))}"
        for v in raw
    ]


def _print_human(payload: dict[str, object]) -> None:
    if "root" in payload and payload["root"] is not None:
        print(f"merkle_root={payload['root']}")
    if "receipt_count" in payload:
        print(f"receipt_count={payload['receipt_count']}")
    if "leaf_set_digest" in payload:
        print(f"leaf_set_digest={payload['leaf_set_digest']}")
    if "anchor_id" in payload:
        print(f"anchor_id={payload['anchor_id']}")
    if "status" in payload:
        print(f"status={payload['status']}")
    if "error" in payload:
        print(f"error={payload['error']}")
    if "slot" in payload:
        print(f"slot={payload['slot']}")
    if "receipt_id" in payload:
        print(f"receipt_id={payload['receipt_id']}")
    if "detail" in payload:
        print(f"detail={payload['detail']}")
    reasons = payload.get("reasons")
    if isinstance(reasons, list):
        for reason in reasons:
            print(f"calendar={reason}")
    print(f"exit_code={payload.get('exit_code')}")


def _run(args: argparse.Namespace) -> tuple[int, dict[str, object]]:
    epoch_day = _resolve_epoch_day(args.epoch_day)
    start, end = _utc_bounds(epoch_day)
    receipt_count = 0
    root_hex: str | None = None
    _log_state(
        "day_resolved",
        epoch_day,
        receipt_count,
        root_hex,
        0,
        detail=f"start={start} end={end}",
    )

    def emit(
        code: int,
        payload: dict[str, object],
        event: str,
        detail: str = "",
    ) -> tuple[int, dict[str, object]]:
        _log_state(event, epoch_day, receipt_count, root_hex, code, detail)
        return code, payload

    settings = Settings()
    # Built through harmos.database so the connection carries the SQLite pragmas. A bare
    # sa.create_engine here runs with foreign keys off, which is how an anchor_proofs
    # orphan became writable in the first place.
    engine = engine_for(settings)
    try:
        receipt_sql = sa.text(
            "SELECT receipt_id, receipt_hash FROM ask_receipts "
            "WHERE created_at >= :start AND created_at < :end ORDER BY receipt_hash"
        )
        idempotency_sql = sa.text(
            "SELECT anchor_id FROM epoch_anchors WHERE epoch_day = :day"
        )
        try:
            with engine.connect() as conn:
                rows = conn.execute(
                    receipt_sql, {"start": start, "end": end}
                ).fetchall()
                existing = conn.execute(
                    idempotency_sql, {"day": epoch_day}
                ).fetchone()
        except sa.exc.SQLAlchemyError as exc:
            detail = _redact(
                str(exc),
                engine.url.render_as_string(hide_password=True),
                settings.DATABASE_URL_SYNC,
            )
            logger.exception("database error: %s", detail)
            return emit(
                2,
                {"error": "database error", "detail": detail},
                "database_error",
            )

        receipt_count = len(rows)
        _log_state("receipts_fetched", epoch_day, receipt_count, root_hex, 0)

        leaves: list[bytes] = []
        for row in rows:
            receipt_id = str(row.receipt_id)
            try:
                leaves.append(normalise_digest(str(row.receipt_hash)))
            except (EpochError, ValueError) as exc:
                return emit(
                    2,
                    {
                        "error": "malformed stored hash",
                        "receipt_id": receipt_id,
                        "detail": str(exc),
                    },
                    "malformed_hash",
                    detail=f"receipt_id={receipt_id}",
                )
        _log_state("hashes_validated", epoch_day, receipt_count, root_hex, 0)

        if receipt_count < 1:
            return emit(
                0,
                {
                    "status": "empty",
                    "epoch_day": epoch_day,
                    "receipt_count": 0,
                    "root": None,
                },
                "empty_epoch",
            )

        if existing is not None:
            anchor_id_existing = str(existing.anchor_id)
            return emit(
                4,
                {
                    "error": "already anchored",
                    "epoch_day": epoch_day,
                    "anchor_id": anchor_id_existing,
                },
                "already_anchored",
                detail=f"anchor_id={anchor_id_existing}",
            )

        leaves.sort()
        try:
            root_hex = epoch_root(leaves)
        except EmptyEpochError:
            return emit(
                0,
                {
                    "status": "empty",
                    "epoch_day": epoch_day,
                    "receipt_count": receipt_count,
                    "root": None,
                },
                "empty_epoch",
            )
        except EpochError as exc:
            return emit(
                2,
                {"error": "malformed stored hash", "detail": str(exc)},
                "malformed_hash",
            )
        leaf_set_digest = hashlib.sha512(b"".join(leaves)).hexdigest()
        # External-rail adapter (founder-approved): OTS/Bitcoin commits 32-byte
        # SHA-256 digests. The PQ epoch root stays the internal commitment; the
        # rail commitment below is EXTERNAL_RECORDED evidence of existence only.
        ots_commitment_hex = hashlib.sha256(
            b"harmos/epoch/ots-rail/v1\x00" + bytes.fromhex(root_hex)
        ).hexdigest()
        _log_state(
            "root_computed",
            epoch_day,
            receipt_count,
            root_hex,
            0,
            detail=f"leaf_set_digest={leaf_set_digest}",
        )

        if args.dry_run:
            return emit(
                0,
                {
                    "status": "dry-run",
                    "epoch_day": epoch_day,
                    "receipt_count": receipt_count,
                    "root": root_hex,
                    "leaf_set_digest": leaf_set_digest,
                    "ots_commitment": ots_commitment_hex,
                },
                "dry_run",
            )

        try:
            config = load_config(os.environ)
        except UnconfirmedResource as exc:
            slot = str(exc)
            logger.info("configuration error slot=%s", slot)
            return emit(
                1,
                {"error": "configuration error", "slot": slot, "detail": slot},
                "config_error",
                detail=f"slot={slot}",
            )
        except KeyError as exc:
            slot = str(exc.args[0]) if exc.args else str(exc)
            return emit(
                1,
                {"error": "configuration error", "slot": slot, "detail": slot},
                "config_error",
                detail=f"slot={slot}",
            )
        except AnchorsOtsError as exc:
            detail = _redact(str(exc), "")
            return emit(
                1,
                {"error": "configuration error", "detail": detail},
                "config_error",
            )

        try:
            calendars = _config_calendars(config)
        except AnchorsOtsError as exc:
            return emit(
                1,
                {"error": "configuration error", "detail": str(exc)},
                "config_error",
            )

        _log_state(
            "config_loaded",
            epoch_day,
            receipt_count,
            root_hex,
            0,
            detail=f"calendars={len(calendars)}",
        )

        _log_state("submitting", epoch_day, receipt_count, root_hex, 0)
        try:
            submission: Submission = submit_root(
                ots_commitment_hex,
                calendars,
                timeout=args.timeout,
                attempts=args.attempts,
            )
        except NoCalendarAccepted as exc:
            reasons = _no_calendar_reasons(exc)
            for reason in reasons:
                _log_state(
                    "calendar_verdict",
                    epoch_day,
                    receipt_count,
                    root_hex,
                    3,
                    detail=f"reason={reason}",
                )
            return emit(
                3,
                {
                    "error": "no calendar accepted the root",
                    "reasons": reasons,
                    "epoch_day": epoch_day,
                    "receipt_count": receipt_count,
                    "root": root_hex,
                },
                "no_calendar_accepted",
            )
        except MalformedRoot:
            logger.exception("internal error: malformed root")
            return emit(
                5,
                {"error": "internal error", "detail": "malformed root"},
                "internal_error",
            )
        except AnchorsOtsError as exc:
            detail = _redact(
                str(exc),
                engine.url.render_as_string(hide_password=True),
                settings.DATABASE_URL_SYNC,
            )
            logger.exception("internal error from submit_root: %s", detail)
            return emit(
                5,
                {"error": "internal error", "detail": detail},
                "internal_error",
            )

        verdicts = _extract_verdicts(submission)
        for v in verdicts:
            url = str(getattr(v, "calendar_url", "?"))
            accepted_flag = bool(getattr(v, "accepted", False))
            reason = str(getattr(v, "reason", ""))
            _log_state(
                "calendar_verdict",
                epoch_day,
                receipt_count,
                root_hex,
                0,
                detail=(
                    f"calendar_url={url} accepted={accepted_flag} reason={reason}"
                ),
            )
        accepted = [
            v for v in verdicts if bool(getattr(v, "accepted", False))
        ]
        if not accepted:
            reasons = [
                f"{getattr(v, 'calendar_url', '?')}: {getattr(v, 'reason', '')}"
                for v in verdicts
            ]
            return emit(
                3,
                {
                    "error": "no calendar accepted the root",
                    "reasons": reasons,
                    "epoch_day": epoch_day,
                    "receipt_count": receipt_count,
                    "root": root_hex,
                },
                "no_calendar_accepted",
            )

        now = time.time()
        anchor_id = secrets.token_hex(20)
        anchor_insert = (
            "INSERT INTO epoch_anchors (anchor_id, epoch_day, merkle_root, "
            "root_domain, receipt_count, leaf_set_digest, calendar_urls, status, "
            "block_height, submitted_at, completed_at, created_at) VALUES "
            "(:anchor_id, :epoch_day, :merkle_root, :root_domain, :receipt_count, "
            ":leaf_set_digest, :calendar_urls, :status, :block_height, "
            ":submitted_at, :completed_at, :created_at)"
        )
        proof_insert = (
            "INSERT INTO anchor_proofs (proof_id, anchor_id, calendar_url, "
            "proof_format, proof_bytes, proof_sha256, proof_bytes_len, "
            "pending_attestations, received_at, created_at) VALUES "
            "(:proof_id, :anchor_id, :calendar_url, :proof_format, :proof_bytes, "
            ":proof_sha256, :proof_bytes_len, :pending_attestations, "
            ":received_at, :created_at)"
        )
        # Foreign keys are declared but NOT enforced (PRAGMA foreign_keys is 0 on plain connections); insert the anchor row before any proof row and never rely on the FK to reject a write.
        # status starts at pending because resolution to a Bitcoin block height is asynchronous and belongs to the upgrade path, never here.
        try:
            with engine.begin() as conn:
                conn.execute(
                    sa.text(anchor_insert),
                    {
                        "anchor_id": anchor_id,
                        "epoch_day": epoch_day,
                        "merkle_root": root_hex,
                        "root_domain": "rfc6962-sha512/v2+ots-sha256-rail/v1",
                        "receipt_count": receipt_count,
                        "leaf_set_digest": leaf_set_digest,
                        "calendar_urls": json.dumps(list(calendars)),
                        "status": "pending",
                        "block_height": None,
                        "submitted_at": now,
                        "completed_at": None,
                        "created_at": now,
                    },
                )
                # One row per accepting calendar. anchor_proofs is UNIQUE(anchor_id,
                # calendar_url), so the schema is shaped for this; storing only the
                # first proof would protect against a calendar being down, not
                # against one being wrong later.
                for verdict in accepted:
                    proof_bytes = verdict.proof
                    if not proof_bytes:
                        continue
                    conn.execute(
                        sa.text(proof_insert),
                        {
                            "proof_id": secrets.token_hex(20),
                            "anchor_id": anchor_id,
                            "calendar_url": verdict.url,
                            "proof_format": "ots-detached",
                            "proof_bytes": proof_bytes,
                            "proof_sha256": hashlib.sha256(proof_bytes).hexdigest(),
                            "proof_bytes_len": len(proof_bytes),
                            # Observed from the stored proof at upgrade time; a
                            # count written here that nothing measured is a
                            # claim, not a reading.
                            "pending_attestations": 0,
                            "received_at": now,
                            "created_at": now,
                        },
                    )
        except sa.exc.SQLAlchemyError as exc:
            detail = _redact(
                str(exc),
                engine.url.render_as_string(hide_password=True),
                settings.DATABASE_URL_SYNC,
            )
            logger.exception("write failure: %s", detail)
            return emit(
                5,
                {"error": "write failure", "detail": detail},
                "write_failure",
            )

        return emit(
            0,
            {
                "status": "pending",
                "epoch_day": epoch_day,
                "receipt_count": receipt_count,
                "root": root_hex,
                "leaf_set_digest": leaf_set_digest,
                "ots_commitment": ots_commitment_hex,
                "anchor_id": anchor_id,
                "proofs": len(accepted),
            },
            "anchored",
        )
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    _configure_logging()
    try:
        code, payload = _run(args)
    except Exception as exc:
        logger.exception("internal error: %s", exc.__class__.__name__)
        code = 5
        payload = {
            "error": "internal error",
            "detail": exc.__class__.__name__,
        }
        _log_state(
            "exit", -1, 0, None, 5, detail="unexpected exception"
        )
    payload = dict(payload)
    payload["exit_code"] = code
    if args.json:
        sys.stdout.write(json.dumps(payload, sort_keys=True) + "\n")
    else:
        _print_human(payload)
    return code


if __name__ == "__main__":
    sys.exit(main())
