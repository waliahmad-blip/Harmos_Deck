# -*- coding: utf-8 -*-
"""Every table is either sealed or explicitly excluded. No third state.

An unlisted table is a table nobody decided about, which is how unsealed
authoritative state appears.
"""
from __future__ import annotations

import ast
import pathlib
import re

import importlib
import pkgutil

import harmos.models  # noqa: F401
from harmos.database import Base

# Walk every model submodule so a module omitted from __init__ is still visible
# to the partition. Importing only the package __init__ lets an unimported
# module hide an undecided table from this gate.
for _m in pkgutil.walk_packages(harmos.models.__path__, prefix="harmos.models."):
    importlib.import_module(_m.name)
from harmos.lib.seal import SEALED_REGISTRY

SEALED_FILE = pathlib.Path("dev/seal/sealed_tables.txt")

# Tables declared into Base.metadata and SEALED_REGISTRY by other test files,
# not by the application. test_seal_guard defines seal_dummy and
# test_cli_verify defines cli_dummy at module level; __init_subclass__
# registers both at import time, before any fixture runs. They are test
# artifacts, not application tables, so the partition is over the application
# tables only.
_TEST_ARTIFACT_TABLES = frozenset({"cli_dummy", "seal_dummy"})
EXCLUDED_FILE = pathlib.Path("dev/seal/excluded_tables.txt")


def _read(path: pathlib.Path) -> set[str]:
    return {ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")}


def test_every_table_is_sealed_or_excluded():
    all_tables = set(Base.metadata.tables) - _TEST_ARTIFACT_TABLES
    listed = _read(SEALED_FILE) | _read(EXCLUDED_FILE)
    assert all_tables - listed == set(), f"undecided tables: {sorted(all_tables - listed)}"
    assert listed - all_tables == set(), f"listed but absent: {sorted(listed - all_tables)}"


def test_the_two_lists_do_not_overlap():
    overlap = _read(SEALED_FILE) & _read(EXCLUDED_FILE)
    assert overlap == set(), f"both sealed and excluded: {sorted(overlap)}"


def test_sealed_list_matches_the_registry():
    registry = {m.__tablename__ for m in SEALED_REGISTRY} - _TEST_ARTIFACT_TABLES
    assert _read(SEALED_FILE) == registry

def test_no_undocumented_test_artifact_tables() -> None:
    """A new test file that declares a dummy table must be named here.

    The partition is over application tables. A test that adds a table to
    Base.metadata is an artifact, and an undocumented one would silently
    shrink the partition. This control fails when a third appears.
    """
    import harmos.models  # noqa: F401 — populate the registry
    from harmos.lib.seal import SEALED_REGISTRY

    seen = {t for t in Base.metadata.tables if t.endswith("_dummy")}
    seen |= {m.__tablename__ for m in SEALED_REGISTRY if m.__tablename__.endswith("_dummy")}
    undocumented = sorted(seen - _TEST_ARTIFACT_TABLES)
    assert not undocumented, (
        "undocumented test-artifact tables: " + ", ".join(undocumented)
        + " — add them to _TEST_ARTIFACT_TABLES with a reason")



def test_all_model_modules_are_walked() -> None:
    """The partition is only as complete as the module set it imports.

    If a model module exists on disk but is not walked, its tables are
    invisible to test_every_table_is_sealed_or_excluded. This control fails
    when the walked set and the on-disk set diverge.
    """
    import pathlib

    import harmos.models

    models_dir = pathlib.Path(harmos.models.__file__).parent
    on_disk = {p.stem for p in models_dir.glob("*.py") if p.stem != "__init__"}
    walked = {
        m.name.rsplit(".", 1)[-1]
        for m in pkgutil.walk_packages(harmos.models.__path__, prefix="harmos.models.")
    }
    assert on_disk == walked, (
        f"model modules on disk not walked: {sorted(on_disk - walked)}; "
        f"walked but absent: {sorted(walked - on_disk)}")


# --- not-yet-authoritative: excluded because nothing writes them yet ---
# A table marked "# not-yet-authoritative: <reason>" is excluded on the
# promise that no writer exists. The moment a service imports the model and
# writes to it, the table is authoritative and must be sealed. This control
# fails on the first writer so the exclusion is revisited.

_NOT_YET_RE = re.compile(r"^#\s*not-yet-authoritative:\s*(.+)$")
_WRITE_ATTRS = frozenset({"add", "add_all", "merge", "delete"})


def _not_yet_authoritative() -> dict[str, str]:
    out: dict[str, str] = {}
    pending: str | None = None
    for ln in EXCLUDED_FILE.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s:
            continue
        m = _NOT_YET_RE.match(s)
        if m:
            pending = m.group(1).strip()
            continue
        if s.startswith("#"):
            continue
        if pending is not None:
            out[s] = pending
            pending = None
    return out


def _imports_class(tree, cls_name: str) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if any(a.name == cls_name for a in node.names):
                return True
        elif isinstance(node, ast.Import):
            if any(a.name.rsplit(".", 1)[-1] == cls_name for a in node.names):
                return True
    return False


def _has_write(tree) -> bool:
    return any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and n.func.attr in _WRITE_ATTRS
        for n in ast.walk(tree))


def test_not_yet_authoritative_tables_have_no_writer():
    """An excluded-as-unwritten table that gains a writer must be sealed."""
    marked = _not_yet_authoritative()
    assert marked, "no not-yet-authoritative tables marked — marker parser broken"

    tbl2cls = {
        getattr(m.class_, "__tablename__", None): m.class_
        for m in Base.registry.mappers
    }
    src_root = pathlib.Path(__file__).resolve().parents[1] / "src" / "harmos"
    offenders: list[str] = []
    for table, reason in sorted(marked.items()):
        cls = tbl2cls.get(table)
        if cls is None:
            offenders.append(f"{table}: no mapped class (reason: {reason})")
            continue
        for path in src_root.rglob("*.py"):
            if path.parent.name == "models":
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            if _imports_class(tree, cls.__name__) and _has_write(tree):
                offenders.append(f"{table}: written by {path.name} (reason: {reason})")
    assert not offenders, (
        "not-yet-authoritative tables with writers — seal them or re-justify: "
        + "; ".join(offenders))
