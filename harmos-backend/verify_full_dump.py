#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Verify a full database dump. This is the L2 gate.

Wraps harmos.cli.verify, defaulting to --all --require-live-row, so a dump that is not
SQLite, an empty dump, a stream with no live row, or any TAMPERED stream is a
non-zero exit. Importing harmos.models registers every sealed model, without
which no live row can be resolved and every stream would read as a gap.

    .venv/bin/python verify_full_dump.py /tmp/harmos-2026-11-25.db
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

import harmos.models  # noqa: F401  registers the sealed models
from harmos.cli.verify import EXIT_OK, EXIT_USAGE, main as cli_main



async def verify_batches(db) -> dict:
    """Verify every seal_batches row against its BATCH_SEALED event.

    Returns {verified: [batch_ids], tampered: [(batch_id, reason)],
             total: int}
    """
    from harmos.lib.seal import SealVerifier, VERIFIED
    from harmos.lib.seal.models import SealBatchModel
    from sqlalchemy import select

    rows = list((await db.execute(
        select(SealBatchModel).order_by(SealBatchModel.batch_id)
    )).scalars().all())

    verifier = SealVerifier(db)
    verified = []
    tampered = []
    for row in rows:
        result = await verifier.verify_batch(row.batch_id)
        if result.status == VERIFIED:
            verified.append(row.batch_id)
        else:
            tampered.append((row.batch_id, result.reason))

    return {
        "verified": verified,
        "tampered": tampered,
        "total": len(rows),
    }

MAGIC = b"SQLite format 3\x00"


def check_dump(path: Path) -> int:
    if not path.is_file():
        print(f"missing dump: {path}", file=sys.stderr)
        return EXIT_USAGE
    with path.open("rb") as handle:
        if handle.read(16) != MAGIC:
            print(f"not a SQLite file: {path}", file=sys.stderr)
            return EXIT_USAGE
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="verify_full_dump.py", description=__doc__)
    parser.add_argument("dump", metavar="SQLITE_FILE")
    parser.add_argument("--plane", action="append", metavar="PLANE",
                        help="restrict to a plane; repeatable (default: every plane)")
    parser.add_argument("--strict", action="store_true",
                        help="treat LEGACY_UNSEALED as a failure")
    args = parser.parse_args(argv)
    path = Path(args.dump).resolve()
    code = check_dump(path)
    if code:
        return code
    argv_cli = ["--require-live-row", "--db", str(path)]
    if args.plane:
        for name in args.plane:
            argv_cli += ["--plane", name]
    else:
        argv_cli.append("--all")
    if args.strict:
        argv_cli.append("--strict")
    return cli_main(argv_cli)


if __name__ == "__main__":
    raise SystemExit(main())
