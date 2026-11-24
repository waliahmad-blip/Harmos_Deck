#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CI lint for seal bypasses that SQLAlchemy hooks cannot see.

Two checks, both hard failures:
1. aiosqlite.connect() outside the sanctioned DB layer — bypasses every
   session event, so a sealed row can change without a leaf;
2. raw UPDATE/DELETE/INSERT text() against a table listed in
   dev/seal/sealed_tables.txt.

Usage: check_seal_ast.py [paths...]   (default: src/harmos)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEALED = ROOT / "dev" / "seal" / "sealed_tables.txt"
ALLOW_RAW = {"src/harmos/db/session.py", "src/harmos/database.py"}

RAW_RE = re.compile(
    r"text\(\s*[\"']\s*(?:UPDATE|DELETE\s+FROM|INSERT\s+INTO)\s+(\w+)",
    re.IGNORECASE)


def sealed_tables() -> set[str]:
    if not SEALED.exists():
        return set()
    out = set()
    for line in SEALED.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.add(line)
    return out


def main(argv: list[str]) -> int:
    targets = [Path(a) for a in argv] or [ROOT / "src" / "harmos"]
    tables = sealed_tables()
    problems: list[str] = []

    for target in targets:
        files = [target] if target.is_file() else sorted(target.rglob("*.py"))
        for path in files:
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding="utf-8", errors="replace")
            for n, line in enumerate(text.splitlines(), 1):
                if "aiosqlite.connect(" in line and rel not in ALLOW_RAW:
                    problems.append(f"{rel}:{n}: aiosqlite.connect bypasses the seal")
                m = RAW_RE.search(line)
                if m and m.group(1).lower() in tables:
                    problems.append(
                        f"{rel}:{n}: raw SQL on sealed table {m.group(1)}")

    if problems:
        print("SEAL LINT FAILED")
        for p in problems:
            print(" ", p)
        return 1
    print(f"seal lint clean ({len(tables)} sealed tables)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
