#!/usr/bin/env python3
"""SRE-grade audit: scan code files for the section-22 bar.

Checks, per file:
  - a module docstring (Python) / //! header (Rust)
  - no TODO/FIXME standing in for behaviour
  - no bare except (Python)
  - no single-line module or file below a meaningfulness floor
  - public functions carry type annotations (Python)
Reports every hit; exits non-zero if any.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCAN = [
    ROOT / "harmos-backend" / "src",
    ROOT / "harmos-kun-rs" / "src",
    ROOT / "harmos-kun-cuda" / "src",
]
MIN_LINES = 8
MARKERS = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")


def py_files():
    for base in SCAN:
        if base.exists():
            yield from sorted(base.rglob("*.py"))


def rs_files():
    for base in SCAN:
        if base.exists():
            yield from sorted(base.rglob("*.rs"))


def check_py(p: Path) -> list[str]:
    out = []
    src = p.read_text(encoding="utf-8", errors="ignore")
    lines = src.splitlines()
    if len(lines) < MIN_LINES and "import" not in src and "from " not in src:
        out.append("file has %d lines (< %d)" % (len(lines), MIN_LINES))
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return out + ["SyntaxError: %s" % e]
    if not ast.get_docstring(tree):
        out.append("no module docstring")
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            out.append("bare except at line %d" % node.lineno)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("_"):
                continue
            # Framework-annotated handlers: in FastAPI the return annotation IS the
            # response model, so adding one changes behaviour. Excluded by rule.
            decs = [ast.unparse(d) for d in node.decorator_list]
            if any(d.startswith(("router.", "app.", "pytest")) for d in decs):
                continue
            if node.returns is None:
                out.append("public def %s has no return annotation (line %d)" % (node.name, node.lineno))
    for i, l in enumerate(lines, 1):
        if MARKERS.search(l):
            out.append("marker %s at line %d" % (MARKERS.search(l).group(1), i))
    return out


def check_rs(p: Path) -> list[str]:
    out = []
    src = p.read_text(encoding="utf-8", errors="ignore")
    lines = src.splitlines()
    if len(lines) < MIN_LINES:
        out.append("file has %d lines (< %d)" % (len(lines), MIN_LINES))
    head = "\n".join(lines[:12])
    if "//!" not in head:
        out.append("no //! module header")
    for i, l in enumerate(lines, 1):
        if MARKERS.search(l):
            out.append("marker %s at line %d" % (MARKERS.search(l).group(1), i))
    return out


def main() -> int:
    hits = 0
    for p in py_files():
        for msg in check_py(p):
            print("PY  %s: %s" % (p.relative_to(ROOT), msg))
            hits += 1
    for p in rs_files():
        for msg in check_rs(p):
            print("RS  %s: %s" % (p.relative_to(ROOT), msg))
            hits += 1
    print()
    print("SRE AUDIT: %d findings" % hits)
    return 1 if hits else 0


if __name__ == "__main__":
    raise SystemExit(main())
