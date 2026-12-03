# -*- coding: utf-8 -*-
"""An excluded table with a writer is a stale exclusion.

Exclusion means "not authoritative yet". The moment a service imports the
model and writes to it, the table is authoritative and must be sealed. This
control fails on the first writer so the exclusion is revisited.

Resolution is via the ORM registry, not regex: a table's class is whatever
Base.registry.mappers says it is. Write detection is AST-based: a module that
imports the class AND calls .add/.add_all/.merge/.delete is a writer.
"""
from __future__ import annotations

import ast
import importlib
import pathlib
import pkgutil

import pytest

BACKEND = pathlib.Path(__file__).resolve().parents[1]
EXCLUDED = BACKEND / "dev" / "seal" / "excluded_tables.txt"
SRC = BACKEND / "src" / "harmos"

import harmos.models  # noqa: F401

for _m in pkgutil.walk_packages(harmos.models.__path__, prefix="harmos.models."):
    importlib.import_module(_m.name)

from harmos.database import Base  # noqa: E402

_WRITE_ATTRS = frozenset({"add", "add_all", "merge", "delete"})


def _excluded_tables() -> set[str]:
    return {
        ln.strip()
        for ln in EXCLUDED.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    }


def _table_to_class() -> dict[str, type]:
    out: dict[str, type] = {}
    for mapper in Base.registry.mappers:
        cls = mapper.class_
        tbl = getattr(cls, "__tablename__", None)
        if tbl:
            out[tbl] = cls
    return out


def _imports_class(tree: ast.AST, cls_name: str) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == cls_name or alias.asname == cls_name:
                    return True
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.rsplit(".", 1)[-1] == cls_name:
                    return True
    return False


def _write_lines(tree: ast.AST) -> list[int]:
    lines: list[int] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in _WRITE_ATTRS:
                lines.append(node.lineno)
    return sorted(lines)


@pytest.mark.parametrize("table", sorted(_excluded_tables()))
def test_excluded_table_has_no_writer(table: str) -> None:
    cls = _table_to_class().get(table)
    if cls is None:
        pytest.skip(f"{table}: no mapped class in Base.registry")
    cls_name = cls.__name__
    offenders: list[str] = []
    for path in SRC.rglob("*.py"):
        if path.parent.name == "models":
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        if not _imports_class(tree, cls_name):
            continue
        writes = _write_lines(tree)
        if writes:
            offenders.append(f"{path.relative_to(BACKEND)} (writes at {writes})")
    assert not offenders, (
        f"{table} is excluded but its model is imported by a writing module: "
        f"{offenders} — seal it or re-justify the exclusion")


def test_ratchet_resolves_every_excluded_table() -> None:
    """A table that resolves to no class is a table the ratchet cannot guard.

    This control fails when an excluded table has no mapped class, so a
    silently-skipped table cannot hide behind a skip.
    """
    mapping = _table_to_class()
    unresolved = sorted(t for t in _excluded_tables() if t not in mapping)
    assert not unresolved, (
        "excluded tables with no mapped class: " + ", ".join(unresolved)
        + " — the ratchet cannot guard them")
