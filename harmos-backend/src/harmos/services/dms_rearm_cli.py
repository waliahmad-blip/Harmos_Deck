# -*- coding: utf-8 -*-
"""Containment officer tool: sign a dead man's switch re-arm record.

The officer runs this with their own seed file. The seed file must be readable
only by its owner: any group or other permission bit is refused. The record is
written with mode 0600, never overwrites an existing file, and the seed is never
printed or written into the record.

Usage:
    python -m harmos.services.dms_rearm_cli --seed-file ~/.config/harmos/dms_officer.seed \
        --actor officer-1 --sequence 1 --out ~/rearm-1.json
Then POST the file to the watchdog listener:
    curl -s -X POST http://127.0.0.1:8765/v1/dms/rearm -H 'Content-Type: application/json' \
        --data-binary @~/rearm-1.json
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

from harmos.lib.merkle import PQCSigner, PQCSignerError
from harmos.services.dms_rearm import build_rearm_record

SEED_HEX_LEN: int = 64


class RearmToolError(RuntimeError):
    """The tool refused to sign. Nothing was written."""


def sign_record(*, seed_file: str, actor: str, sequence: int) -> dict[str, Any]:
    path = Path(seed_file).expanduser()
    if not path.is_file():
        raise RearmToolError(f"seed file not found: {path}")
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        raise RearmToolError(
            f"seed file {path} has mode {oct(mode)}; refusing unless only its owner can read it (0600)")
    seed = path.read_text(encoding="utf-8").strip()
    if len(seed) != SEED_HEX_LEN:
        raise RearmToolError(f"seed must be {SEED_HEX_LEN} hex characters")
    try:
        bytes.fromhex(seed)
        signer = PQCSigner(seed)
    except (ValueError, PQCSignerError) as exc:
        raise RearmToolError("seed is not a valid signing seed") from exc
    try:
        return build_rearm_record(signer, actor=actor, sequence=sequence)
    except ValueError as exc:
        raise RearmToolError(str(exc)) from exc


def write_record(record: dict[str, Any], out: str) -> None:
    path = Path(out).expanduser()
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    os.chmod(path, 0o600)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sign a dead man's switch re-arm record.")
    parser.add_argument("--seed-file", required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--sequence", type=int, required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        record = sign_record(seed_file=args.seed_file, actor=args.actor, sequence=args.sequence)
        write_record(record, args.out)
    except RearmToolError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1
    print(f"re-arm record written: {Path(args.out).expanduser()} (mode 0600)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
