# -*- coding: utf-8 -*-
"""An excluded table with a writer is a stale exclusion.

Exclusion means "not authoritative yet". The moment a service imports the
model and writes to it, the table is authoritative and must be sealed. This
control fails on the first writer so the exclusion is revisited.
"""
from __future__ import annotations

import pathlib
import re

import pytest

BACKEND = pathlib.Path(__file__).resolve().parents[1]
EXCLUDED = BACKEND / "dev" / "seal" / "excluded_tables.txt"
SRC = BACKEND / "src" / "harmos"

# table -> model class name, resolved from the model modules
_MODEL_RE = re.compile(r"^class\s+(\w+)\s*$$.*$$:\s*$", re.MULTILINE)
_TABLE_RE = re.compile(r'__tablename__\s*=\s*["\'](\w+)["\']')


def _excluded_tables() -> set[str]:
    return {
        ln.strip()
        for ln in EXCLUDED.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    }


def _table_to_class() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for path in (SRC / "models").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        classes = _MODEL_RE.findall(text)
        tables = _TABLE_RE.findall(text)
        for cls, tbl in zip(classes, tables):
            mapping[tbl] = cls
    return mapping


@pytest.mark.parametrize("table", sorted(_excluded_tables()))
def test_excluded_table_has_no_writer(table: str) -> None:
    cls = _table_to_class().get(table)
    if cls is None:
        pytest.skip(f"{table}: no model class found")
    writers = []
    for path in SRC.rglob("*.py"):
        if path.parent.name == "models":
            continue
        text = path.read_text(encoding="utf-8")
        if cls not in text:
            continue
        if re.search(rf"\.add$$\s*{cls}\b|\.add$$\s*\w*{cls}\w*\b|\.merge$$\s*{cls}\b", text):
            writers.append(str(path.relative_to(BACKEND)))
    assert not writers, (
        f"{table} is excluded but written by {writers} — seal it or re-justify the exclusion")
