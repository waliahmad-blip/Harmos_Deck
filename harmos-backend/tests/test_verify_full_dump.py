# -*- coding: utf-8 -*-
"""verify_full_dump.py refuses anything that is not a SQLite dump."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import verify_full_dump as vfd  # noqa: E402
from harmos.cli.verify import EXIT_USAGE  # noqa: E402


def test_missing_dump_is_usage_error(tmp_path):
    assert vfd.main([str(tmp_path / "nope.db")]) == EXIT_USAGE


def test_non_sqlite_file_is_usage_error(tmp_path):
    fake = tmp_path / "fake.db"
    fake.write_text("not a database", encoding="utf-8")
    assert vfd.main([str(fake)]) == EXIT_USAGE
