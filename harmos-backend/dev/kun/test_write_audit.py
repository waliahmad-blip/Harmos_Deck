"""3.7 audit: which tests write files, and is the target a temp dir or a repo path?

The ext_field11/extractor bug class: a test that mutates a TRACKED file. This
audit lists every write-ish call site in tests/ and classifies it as safe when
(a) a temp marker is on the line, (b) the target variable traces back to a temp
marker or to an enclosing def whose signature carries one, or (c) the site is in
REVIEWED_SAFE with a written reason (paths that arrive through a fixture).

A site with no marker, no trace and no review is unresolved.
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


def _target_var(code):
    for rx in (r"([A-Za-z_]\w*)\.write_text\(", r"([A-Za-z_]\w*)\.write_bytes\(",
               r"open\(\s*([A-Za-z_]\w*)"):
        m = re.search(rx, code)
        if m:
            return m.group(1)
    return None


def _trace_safe(path, lineno, code):
    var = _target_var(code)
    if var is None:
        return False
    lines = pathlib.Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(0, lineno - 60)
    for j in range(lineno - 2, start - 1, -1):
        l = lines[j]
        if re.match(r"\s*def ", l):
            if any(m in l for m in SAFE_MARKERS):
                return True
            break
        if re.search(r"\b%s\s*=" % re.escape(var), l):
            if any(m in l for m in SAFE_MARKERS):
                return True
    return False


# ---------------------------------------------------------------------------
# REVIEWED-SAFE (3.7): sites the static tracer cannot prove because the path
# arrives through a fixture. Each entry carries its reason.
# ---------------------------------------------------------------------------
REVIEWED_SAFE = {
    ("tests/test_apply_fixes.py", 401):
        "canary unlinked in finally; the file is created under tmp_path (line 395)",
    ("tests/test_dms_rearm_cli.py", 132):
        "path comes from the officer_seed fixture: tmp_path / 'officer.seed'",
    ("tests/test_g3_revocation.py", 315):
        "pub_dir = tmp_path / 'public'",
    ("tests/test_g3_revocation.py", 316):
        "pub_dir = tmp_path / 'public'",
    ("tests/test_g3_revocation.py", 317):
        "pub_dir = tmp_path / 'public'",
    ("tests/test_import_boundary_gate.py", 88):
        "write() helper; callers pass repo.backend from the FakeRepo fixture (tmp_path / monorepo)",
    ("tests/test_import_boundary_gate.py", 364):
        "repo.backend from FakeRepo fixture (tmp_path / monorepo)",
    ("tests/test_import_boundary_gate.py", 385):
        "repo.backend from FakeRepo fixture (tmp_path / monorepo)",
    ("tests/test_import_boundary_gate.py", 448):
        "repo.backend from FakeRepo fixture (tmp_path / monorepo)",
    ("tests/test_import_boundary_gate.py", 476):
        "repo.backend from FakeRepo fixture (tmp_path / monorepo)",
    ("tests/test_import_boundary_gate.py", 670):
        "repo.backend from FakeRepo fixture (tmp_path / monorepo)",
    ("tests/test_import_boundary_gate.py", 679):
        "repo.backend from FakeRepo fixture (tmp_path / monorepo)",
    ("tests/test_legacy_checkpoint_migration.py", 84):
        "os.remove(db) on the scratch db; the test asserts db.resolve() != LIVE_DB.resolve()",
    ("tests/test_pq_boundary_ratchet.py", 198):
        "inside _regen(), reachable only from the __main__ --regen CLI; pytest runs never call it",
    ("tests/test_revocation_rotation.py", 49):
        "_write_bundle(path) called with tmp_path by its tests",
    ("tests/test_stage5_tombstone_ratchet.py", 259):
        "inside _regen(), reachable only from the __main__ --regen CLI; pytest runs never call it",
}


def audit_record(tests_dir="tests"):
    sites = scan(tests_dir)
    for s in sites:
        reason = REVIEWED_SAFE.get((s["file"], s["line"]))
        s["reviewed_safe_reason"] = reason
        s["traced_safe"] = (bool(s["safe_marker_on_line"])
                            or _trace_safe(s["file"], s["line"], s["code"])
                            or bool(reason))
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
        "reviewed_safe_count": len(REVIEWED_SAFE),
        "kun_files_with_writes": {k: len(v) for k, v in kun.items()},
        "kun_write_sites": kun,
        "note": "traced_safe = marker on the line, trace to a temp assignment/def signature, or a REVIEWED_SAFE entry with a reason",
        "figure_or_gate_change": "none",
    }
