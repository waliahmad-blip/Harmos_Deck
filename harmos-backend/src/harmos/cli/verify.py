# -*- coding: utf-8 -*-
"""Verify seal streams by recomputation. Never trust the stored head.

    HARMOS_DB_URL=sqlite+aiosqlite:///dump.db python -m harmos.cli.verify --all
    python -m harmos.cli.verify --plane identity --json

Every stream is rebuilt from its stored columns, each leaf is recomputed,
chain continuity and global order are checked, and each signature is
verified against the key on file out of band. The head's new_state_hash is
then compared to the live row, which is the only check that catches a write
done outside SQLAlchemy.

Exit codes:
    0  every stream verified, and at least one was checked
    1  a stream is TAMPERED, or could not be checked
    2  nothing to verify
    3  refused: the target is the live database, unconfirmed
    4  bad usage
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os

import harmos.models  # noqa: F401  populates the sealed registry
import sys
from pathlib import Path
from typing import Any, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.config import settings
from harmos.lib.migration_guard import MigrationGuardError, assert_not_live
from harmos.lib.seal import (
    LEGACY_UNSEALED,
    TAMPERED,
    VERIFIED,
    SealStreamModel,
    SealVerifier,
    VerificationResult,
    sealed_classes,
)

EXIT_OK = 0
EXIT_RED = 1
EXIT_VACUOUS = 2
EXIT_REFUSED = 3
EXIT_USAGE = 4

LIVE_PATH = Path(settings.SQLITE_PATH)
_ASYNC_PREFIX = "sqlite+aiosqlite:///"
_SYNC_PREFIX = "sqlite:///"


def _resolve_url(db: str | None) -> str | None:
    """An explicit --db, else HARMOS_DB_URL, else None for the shared engine."""
    raw = db or os.environ.get("HARMOS_DB_URL") or ""
    if not raw:
        return None
    if "://" in raw:
        return raw
    return _ASYNC_PREFIX + str(Path(raw).resolve())


def _guard(url: str | None) -> None:
    if url is None:
        return
    assert_not_live(url.replace(_ASYNC_PREFIX, _SYNC_PREFIX, 1), LIVE_PATH, os.environ)


def _models_by_target() -> dict[tuple[str, str], Any]:
    return {(m.__seal_plane__, m.__seal_object_type__): m for m in sealed_classes()}


async def _live_row(session: AsyncSession, model: Any, object_id: str) -> Any:
    pk = model.__mapper__.primary_key[0]
    try:
        value: Any = pk.type.python_type(object_id)
    except (TypeError, ValueError):
        value = object_id
    return await session.get(model, value)


def _emit(args: argparse.Namespace, rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    if args.json:
        print(json.dumps({"summary": summary, "streams": rows}, indent=2, sort_keys=True))
        return
    for row in rows:
        live = "" if row["live_row"] else "  [no live row]"
        print(f"{row['status']:<15} {row['plane']}/{row['object_type']}/{row['object_id']}"
              f"  events={row['events']}{live}{('  ' + row['reason']) if row['reason'] else ''}")
    print(f"\n{summary['verified']} verified, {summary['legacy']} legacy, "
          f"{summary['tampered']} tampered, {summary['errors']} errors, "
          f"{summary['total']} streams")


async def _run(session: AsyncSession, args: argparse.Namespace) -> int:
    models = _models_by_target()
    stmt = select(SealStreamModel).order_by(
        SealStreamModel.plane, SealStreamModel.object_type, SealStreamModel.object_id)
    if args.plane:
        stmt = stmt.where(SealStreamModel.plane.in_(args.plane))
    streams = (await session.execute(stmt)).scalars().all()
    if not streams:
        print("VACUOUS: no streams matched", file=sys.stderr)
        return EXIT_VACUOUS

    verifier = SealVerifier(session)
    rows: list[dict[str, Any]] = []
    for stream in streams:
        model = models.get((stream.plane, stream.object_type))
        live = await _live_row(session, model, stream.object_id) if model else None
        try:
            result = await verifier.verify_stream(
                stream.plane, stream.object_type, stream.object_id, live_entity=live)
        except Exception as exc:  # a stream that cannot be checked is not a pass
            result = VerificationResult(TAMPERED, stream.stream_id, 0,
                                        f"error: {type(exc).__name__}: {exc}")
        rows.append({
            "status": result.status, "plane": stream.plane,
            "object_type": stream.object_type, "object_id": stream.object_id,
            "stream_id": stream.stream_id, "events": result.events_checked,
            "reason": result.reason, "live_row": live is not None,
        })

    summary = {
        "total": len(rows),
        "verified": sum(r["status"] == VERIFIED for r in rows),
        "legacy": sum(r["status"] == LEGACY_UNSEALED for r in rows),
        "tampered": sum(r["status"] == TAMPERED for r in rows),
        "errors": sum(r["reason"].startswith("error:") for r in rows),
        "missing_live_row": sum(not r["live_row"] for r in rows),
    }
    _emit(args, rows, summary)

    if summary["tampered"]:
        return EXIT_RED
    if args.require_live_row and summary["missing_live_row"]:
        return EXIT_RED
    if args.strict and summary["legacy"]:
        return EXIT_RED
    return EXIT_OK


async def _amain(args: argparse.Namespace) -> int:
    url = _resolve_url(args.db)
    _guard(url)
    if url is None:
        from harmos.database import async_session_maker
        async with async_session_maker()() as session:
            return await _run(session, args)
    engine = create_async_engine(url)
    try:
        maker = async_sessionmaker(bind=engine, expire_on_commit=False)
        async with maker() as session:
            return await _run(session, args)
    finally:
        await engine.dispose()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="harmos.cli.verify", description=__doc__)
    parser.add_argument("--all", action="store_true", help="verify every stream (default scope)")
    parser.add_argument("--plane", action="append", metavar="PLANE",
                        help="restrict to a plane; repeatable")
    parser.add_argument("--db", metavar="PATH_OR_URL",
                        help="dump to verify; defaults to HARMOS_DB_URL, else the live settings")
    parser.add_argument("--strict", action="store_true", help="LEGACY_UNSEALED is a failure")
    parser.add_argument("--require-live-row", action="store_true",
                        help="a stream with no resolvable live row is a failure")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if not args.all and not args.plane:
        print("usage: --all or --plane PLANE is required", file=sys.stderr)
        return EXIT_USAGE
    try:
        return asyncio.run(_amain(args))
    except MigrationGuardError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return EXIT_REFUSED


if __name__ == "__main__":
    raise SystemExit(main())
