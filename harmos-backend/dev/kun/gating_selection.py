#!/usr/bin/env python3
"""The gating selection (the 'KUN selection') as code, not as a remembered number.

Recipe:
  - every tests/test_*.py whose name matches the gating patterns, plus
  - every tests/test_*.py that imports harmos.lib.kun,
  - minus the two parked files (test_identity_funnel.py, test_synod_live.py).

Usage:
  python dev/kun/gating_selection.py            list the files
  python dev/kun/gating_selection.py --count    print the file count
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

PATTERNS = re.compile(
    r"kun|soundness|config_r5|link4|crt_margin|raw_config|claim|figure|i300"
)
EXCLUDE = {"test_identity_funnel.py", "test_synod_live.py"}


def selection() -> list[Path]:
    tests = Path(__file__).resolve().parents[2] / "tests"
    picked = set()
    for p in sorted(tests.glob("test_*.py")):
        if p.name in EXCLUDE:
            continue
        if PATTERNS.search(p.name):
            picked.add(p)
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if "harmos.lib.kun" in text:
            picked.add(p)
    return sorted(picked)


def main(argv: list[str]) -> int:
    files = selection()
    if len(argv) > 1 and argv[1] == "--count":
        print(len(files))
        return 0
    for p in files:
        print(p)
    print("files=%d" % len(files))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
