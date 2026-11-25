# -*- coding: utf-8 -*-
"""HARMOS_SEAL_GUARD=off is only for fixtures, legacy seeding, tamper controls.

A guard-off that makes a service-path test pass is a silent security
regression. This lint names every occurrence and refuses any that is not
in an allowed scope.
"""
from __future__ import annotations

import ast
from pathlib import Path

ALLOWED_TAGS = ("tamper", "legacy", "teardown", "fixture")
ALLOWED_FILES = {"test_seal_guard.py"}


def _enclosing_functions(tree):
    owner = {}
    def rec(node, cur):
        for child in ast.iter_child_nodes(node):
            owner[child] = cur
            rec(child, child if isinstance(
                child, (ast.FunctionDef, ast.AsyncFunctionDef)) else cur)
    rec(tree, None)
    return owner


def test_guard_off_is_scoped():
    offenders = []
    for path in sorted(Path("tests").glob("*.py")):
        if path.name == Path(__file__).name:
            continue  # this lint names the variable in its own source
        tree = ast.parse(path.read_text(encoding="utf-8"))
        owner = _enclosing_functions(tree)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant)
                    and isinstance(node.value, str)
                    and "HARMOS_SEAL_GUARD" in node.value):
                continue
            fn = owner.get(node)
            if fn is None:
                offenders.append(f"{path.name}:<module>")
                continue
            name = fn.name.lower()
            if path.name in ALLOWED_FILES:
                continue
            if any(tag in name for tag in ALLOWED_TAGS):
                continue
            offenders.append(f"{path.name}:{fn.name}")
    assert not offenders, (
        "HARMOS_SEAL_GUARD used outside fixture/legacy/tamper scope: "
        + ", ".join(sorted(set(offenders))))
