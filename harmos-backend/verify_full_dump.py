#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Verify a full database dump. This is the L2 gate.

Wraps harmos.cli.verify with --all --require-live-row, so a dump that is not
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
    args = parser.parse_args(argv)
    path = Path(args.dump).resolve()
    code = check_dump(path)
    if code:
        return code
    return cli_main(["--all", "--require-live-row", "--db", str(path)])


if __name__ == "__main__":
    raise SystemExit(main())
