# -*- coding: utf-8 -*-
"""The audit manifest generator (B6).

The manifest is the audit boundary: a file not in it is not audited; a file
in it that changes after the audit commit invalidates the audit for that file.
These tests pin the generator's contract — deterministic output, valid JSON,
and a --check mode that detects drift.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = BACKEND_ROOT / "scripts" / "audit_manifest.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=BACKEND_ROOT, capture_output=True, text=True, timeout=120)


def test_script_exists_and_compiles() -> None:
    assert SCRIPT.is_file()
    compile(SCRIPT.read_text(), str(SCRIPT), "exec")


def test_manifest_is_valid_json(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "manifest.json"
    result = _run("--output", str(out))
    assert result.returncode == 0, result.stderr
    data = json.loads(out.read_text())
    assert data["manifest_version"] == 1
    assert data["algorithm"] == "sha256"
    assert data["summary"]["total_files"] > 0
    assert data["summary"]["total_sections"] > 0
    assert isinstance(data["files"], dict)
    assert isinstance(data["sections"], dict)


def test_manifest_is_deterministic(tmp_path: pathlib.Path) -> None:
    out1 = tmp_path / "m1.json"
    out2 = tmp_path / "m2.json"
    assert _run("--output", str(out1)).returncode == 0
    assert _run("--output", str(out2)).returncode == 0
    d1 = json.loads(out1.read_text())
    d2 = json.loads(out2.read_text())
    assert d1["files"] == d2["files"]
    assert d1["sections"] == d2["sections"]


def test_check_against_self_passes(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "manifest.json"
    assert _run("--output", str(out)).returncode == 0
    result = _run("--check", str(out))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "MATCH" in result.stdout


def test_check_detects_changed_hash(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "manifest.json"
    assert _run("--output", str(out)).returncode == 0
    data = json.loads(out.read_text())
    first = next(iter(data["files"]))
    data["files"][first] = "0" * 64
    out.write_text(json.dumps(data))
    result = _run("--check", str(out))
    assert result.returncode == 2
    assert "DRIFT" in result.stdout
    assert first in result.stdout


def test_check_detects_removed_file(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "manifest.json"
    assert _run("--output", str(out)).returncode == 0
    data = json.loads(out.read_text())
    data["files"]["src/harmos/lib/seal/phantom.py"] = "0" * 64
    out.write_text(json.dumps(data))
    result = _run("--check", str(out))
    assert result.returncode == 2
    assert "phantom.py" in result.stdout


def test_check_detects_added_file(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "manifest.json"
    assert _run("--output", str(out)).returncode == 0
    data = json.loads(out.read_text())
    first = next(iter(data["files"]))
    del data["files"][first]
    out.write_text(json.dumps(data))
    result = _run("--check", str(out))
    assert result.returncode == 2
    assert first in result.stdout


def test_sections_lists_every_section() -> None:
    result = _run("--sections")
    assert result.returncode == 0, result.stderr
    for name in ("seal_layer", "kun_circuit", "migrations", "ci", "gates"):
        assert name in result.stdout


def test_json_flag_writes_to_stdout() -> None:
    result = _run("--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["manifest_version"] == 1
