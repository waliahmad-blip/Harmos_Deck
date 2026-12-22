"""3.7 audit: which tests write files, and is the target a temp dir or a repo path?

The ext_field11/extractor bug class: a test that mutates a TRACKED file. This
audit lists every write-ish call site in tests/ and flags whether a temp marker
is visible on the same line. It is a screening tool, not a proof: a site with no
marker needs a human (or a runtime git-status check) to confirm.
"""
from __future__ import annotations

import json
import pathlib
import re

SAFE_MARKERS = ("tmp_path", "tmpdir", "tempfile", "TemporaryDirectory",
                "/tmp", "tmp/", "monkeypatch", "capsys")

WRITE_RX = [
    re.compile(r"open\([^\n]*,\s*[\"\'][wa]"),
    re.compile(r"\.write_text\("),
    re.compile(r"\.write_bytes\("),
    re.compile(r"shutil\.copy\("),
    re.compile(r"shutil\.move\("),
    re.compile(r"os\.remove\("),
    re.compile(r"\.unlink\("),
]


def scan(tests_dir="tests"):
    root = pathlib.Path(tests_dir)
    sites = []
    for p in sorted(root.rglob("test_*.py")):
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            if any(rx.search(line) for rx in WRITE_RX):
                sites.append({
                    "file": str(p),
                    "line": i,
                    "code": line.strip()[:160],
                    "safe_marker_on_line": any(m in line for m in SAFE_MARKERS),
                })
    return sites


def audit_record(tests_dir="tests"):
    sites = scan(tests_dir)
    by_file = {}
    for s in sites:
        by_file.setdefault(s["file"], []).append(s)
    kun = {k: v for k, v in by_file.items() if pathlib.Path(k).name.startswith("test_kun_")}
    return {
        "tests_dir": tests_dir,
        "total_write_sites": len(sites),
        "files_with_writes": len(by_file),
        "sites_without_temp_marker": [s for s in sites if not s["safe_marker_on_line"]],
        "kun_files_with_writes": {k: len(v) for k, v in kun.items()},
        "kun_write_sites": kun,
        "note": "screening only: a site without a temp marker on the same line needs review",
        "figure_or_gate_change": "none",
    }

def _target_var(code):
    import re as _re
    for rx in (r"([A-Za-z_]\w*)\.write_text\(", r"([A-Za-z_]\w*)\.write_bytes\(",
               r"open\(\s*([A-Za-z_]\w*)"):
        m = _re.search(rx, code)
        if m:
            return m.group(1)
    return None


def _trace_safe(path, lineno, code):
    """Is this write site provably temp-directed?

    Looks back to the target variable's assignment and to the enclosing def
    signature for a temp marker (tmp_path / tmpdir / tempfile / /tmp).
    """
    import re as _re
    var = _target_var(code)
    if var is None:
        return False
    lines = pathlib.Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(0, lineno - 60)
    for j in range(lineno - 2, start - 1, -1):
        l = lines[j]
        if _re.match(r"\s*def ", l):
            if any(m in l for m in SAFE_MARKERS):
                return True
            break
        if _re.search(r"\b%s\s*=" % _re.escape(var), l):
            if any(m in l for m in SAFE_MARKERS):
                return True
    return False


def audit_record(tests_dir="tests"):
    sites = scan(tests_dir)
    for s in sites:
        s["traced_safe"] = bool(s["safe_marker_on_line"]) or _trace_safe(
            s["file"], s["line"], s["code"])
    by_file = {}
    for s in sites:
        by_file.setdefault(s["file"], []).append(s)
    kun = {k: v for k, v in by_file.items() if pathlib.Path(k).name.startswith("test_kun_")}
    unresolved = [s for s in sites if not s["traced_safe"]]
    return {
        "tests_dir": tests_dir,
        "total_write_sites": len(sites),
        "files_with_writes": len(by_file),
        "traced_safe_sites": len(sites) - len(unresolved),
        "unresolved_count": len(unresolved),
        "unresolved": unresolved,
        "kun_files_with_writes": {k: len(v) for k, v in kun.items()},
        "kun_write_sites": kun,
        "note": "traced_safe = temp marker on the line, on the variable's assignment, or on the enclosing def signature",
        "figure_or_gate_change": "none",
    }
