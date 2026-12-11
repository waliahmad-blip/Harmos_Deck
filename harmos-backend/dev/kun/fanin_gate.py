#!/usr/bin/env python3
"""KUN M3 — fan-in graph hard gate.

Computes the test files affected by touched source, test, docs, and Rust
paths. Future landing blocks must print this graph and verify that their
supplied scoped test list contains every computed fan-in test.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
REPO = BACKEND.parent
RS = REPO / "harmos-kun-rs"
SRC_ROOT = BACKEND / "src"
TESTS_ROOT = BACKEND / "tests"

LIVE_EXTERNAL = {
    "tests/test_identity_funnel.py",
    "tests/test_synod_live.py",
}

DYNAMIC_RE = re.compile(r"""["']([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+)["']""")

def parse_file(path):
    try:
        txt = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None, ""
    try:
        return ast.parse(txt), txt
    except Exception:
        return None, txt

def module_name_for(path):
    path = path.resolve()
    try:
        sub = path.relative_to(SRC_ROOT)
    except Exception:
        return None
    parts = list(sub.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) if parts else None

def test_rel(path):
    path = path.resolve()
    try:
        return path.relative_to(BACKEND).as_posix()
    except Exception:
        return path.as_posix()

def canonical_rel(path):
    path = path.resolve()
    try:
        return path.relative_to(REPO).as_posix()
    except Exception:
        return path.as_posix()

def resolve_label(label):
    raw = Path(label)
    candidates = [raw, BACKEND / label, REPO / label, (BACKEND / label).resolve()]
    for c in candidates:
        try:
            if c.exists():
                return c.resolve()
        except Exception:
            pass
    return None

def build_module_index():
    idx = {}
    if not SRC_ROOT.exists():
        return idx
    for p in sorted(SRC_ROOT.rglob("*.py")):
        if any(part.startswith(".") or part == "__pycache__" for part in p.parts):
            continue
        m = module_name_for(p)
        if m:
            idx[m] = p.resolve()
    return idx

def extract_imports(tree):
    out = set()
    if tree is None:
        return out
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                out.add(a.name)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if base:
                out.add(base)
            for a in node.names:
                if a.name != "*":
                    out.add((base + "." + a.name) if base else a.name)
    return out

def resolve_edges(names, module_index):
    edges = set()
    for name in names:
        if name in module_index:
            edges.add(name)
            continue
        parts = name.split(".")
        for cut in range(len(parts), 0, -1):
            cand = ".".join(parts[:cut])
            if cand in module_index:
                edges.add(cand)
                break
    return edges

def build_graphs():
    module_index = build_module_index()
    fwd = {}
    for m, p in module_index.items():
        tree, txt = parse_file(p)
        names = extract_imports(tree)
        for hit in DYNAMIC_RE.findall(txt):
            names.add(hit)
        fwd[m] = resolve_edges(names, module_index)

    test_imports = {}
    test_texts = {}
    if TESTS_ROOT.exists():
        for p in sorted(TESTS_ROOT.rglob("*.py")):
            if any(part.startswith(".") or part == "__pycache__" for part in p.parts):
                continue
            tree, txt = parse_file(p)
            names = extract_imports(tree)
            for hit in DYNAMIC_RE.findall(txt):
                names.add(hit)
            rel = test_rel(p)
            test_imports[rel] = resolve_edges(names, module_index)
            test_texts[rel] = txt
    return module_index, fwd, test_imports, test_texts

MODULE_INDEX, FWD, TEST_IMPORTS, TEST_TEXTS = build_graphs()
_CLOSURE_CACHE = {}

def dep_closure(module, active=None):
    if module in _CLOSURE_CACHE:
        return _CLOSURE_CACHE[module]
    if active is None:
        active = set()
    if module in active:
        return set()
    active.add(module)
    out = set()
    for dep in FWD.get(module, ()):
        out.add(dep)
        out |= dep_closure(dep, active)
    active.discard(module)
    _CLOSURE_CACHE[module] = out
    return out

def normalize_test(s):
    s = str(s).split("::", 1)[0]
    candidates = [Path(s), BACKEND / s, REPO / s]
    for c in candidates:
        try:
            c = c.resolve()
            if c.exists() and c.is_file() and c.suffix == ".py" and c.is_relative_to(TESTS_ROOT):
                return test_rel(c)
        except Exception:
            pass
    return None

def compute_fanin(touched):
    fanin = set()
    for label in touched:
        p = resolve_label(label)
        if p is None:
            needle = Path(str(label)).name
            for rel, txt in TEST_TEXTS.items():
                if needle and needle in txt:
                    fanin.add(rel)
            continue

        rel_repo = canonical_rel(p)
        stem = p.stem
        base = p.name

        if p.is_relative_to(SRC_ROOT) and p.suffix == ".py":
            m = module_name_for(p)
            if m:
                for test_rel_path, imports in TEST_IMPORTS.items():
                    for imported in imports:
                        if imported == m or m in dep_closure(imported):
                            fanin.add(test_rel_path)
                            break
                for test_rel_path, txt in TEST_TEXTS.items():
                    if m in txt or (stem and stem in txt):
                        fanin.add(test_rel_path)
            continue

        if p.is_relative_to(TESTS_ROOT) and p.suffix == ".py":
            fanin.add(test_rel(p))
            continue

        if p.is_relative_to(RS) and p.suffix == ".rs":
            markers = [base, stem, "harmos-kun-rs", "RUST_BIN", "cargo"]
            for test_rel_path, txt in TEST_TEXTS.items():
                if any(marker and marker in txt for marker in markers):
                    fanin.add(test_rel_path)
            continue

        if p.suffix in (".md", ".json", ".yaml", ".yml", ".toml"):
            needles = [base, stem, rel_repo]
            for test_rel_path, txt in TEST_TEXTS.items():
                if any(n and n in txt for n in needles):
                    fanin.add(test_rel_path)
            continue

        for test_rel_path, txt in TEST_TEXTS.items():
            if base and base in txt:
                fanin.add(test_rel_path)

    fanin -= LIVE_EXTERNAL
    return sorted(fanin)

def verify_gate(touched, supplied_tests):
    fanin = set(compute_fanin(touched))
    supplied = {normalize_test(s) for s in supplied_tests}
    supplied.discard(None)
    return sorted(fanin - supplied)

def main():
    ap = argparse.ArgumentParser(description="KUN M3 fan-in graph hard gate")
    ap.add_argument("--touched", nargs="+", required=True)
    ap.add_argument("--tests", nargs="*", default=[])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--print-fanin", action="store_true")
    args = ap.parse_args()

    fanin = compute_fanin(args.touched)
    if args.print_fanin:
        print("\n".join(fanin))
        return 0

    missing = verify_gate(args.touched, args.tests)
    payload = {
        "touched": args.touched,
        "fanin": fanin,
        "supplied": args.tests,
        "missing": missing,
        "ok": not missing,
    }
    print(json.dumps(payload, indent=2, sort_keys=True))
    if args.check and missing:
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
