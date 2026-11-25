# -*- coding: utf-8 -*-
"""Every table is either sealed or explicitly excluded. No third state.

An unlisted table is a table nobody decided about, which is how unsealed
authoritative state appears.
"""
from __future__ import annotations

import pathlib

import harmos.models  # noqa: F401
from harmos.database import Base
from harmos.lib.seal import SEALED_REGISTRY

SEALED_FILE = pathlib.Path("dev/seal/sealed_tables.txt")
EXCLUDED_FILE = pathlib.Path("dev/seal/excluded_tables.txt")


def _read(path: pathlib.Path) -> set[str]:
    return {ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")}


def test_every_table_is_sealed_or_excluded():
    all_tables = set(Base.metadata.tables)
    listed = _read(SEALED_FILE) | _read(EXCLUDED_FILE)
    assert all_tables - listed == set(), f"undecided tables: {sorted(all_tables - listed)}"
    assert listed - all_tables == set(), f"listed but absent: {sorted(listed - all_tables)}"


def test_the_two_lists_do_not_overlap():
    overlap = _read(SEALED_FILE) & _read(EXCLUDED_FILE)
    assert overlap == set(), f"both sealed and excluded: {sorted(overlap)}"


def test_sealed_list_matches_the_registry():
    assert _read(SEALED_FILE) == {m.__tablename__ for m in SEALED_REGISTRY}
