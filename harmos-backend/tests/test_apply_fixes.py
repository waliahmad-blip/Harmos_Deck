"""CLI contract for scripts/apply_fixes.py.

Targets stay under tests/_apply_fixes_sandbox. Backups are forced into the
pytest tmp dir. No test writes a probe into scripts/ or the home backup dir.

O_EXCL closes the create race in the script. This suite does not race it.
It does lock the check-phase refusal of an existing file.
SHA-512 assertions are digest checks, not a post-quantum claim.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "apply_fixes.py"
SANDBOX_BASE = ROOT / "tests" / "_apply_fixes_sandbox"

BLOCKED_NAMES = [
    "conftest.py",
    "sitecustomize.py",
    "usercustomize.py",
    "pytest.ini",
    "pyproject.toml",
    "setup.cfg",
    "setup.py",
    "tox.ini",
    ".env",
    ".bashrc",
    "Conftest.py",
    "PYTEST.INI",
]


@pytest.fixture
def sandbox():
    SANDBOX_BASE.mkdir(parents=True, exist_ok=True)
    case = SANDBOX_BASE / uuid.uuid4().hex
    case.mkdir()
    assert ROOT in case.parents
    try:
        yield case
    finally:
        shutil.rmtree(case, ignore_errors=True)
        try:
            SANDBOX_BASE.rmdir()
        except OSError:
            pass


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _run(fixes, tmp_path: Path, mode: str = "apply"):
    spec = tmp_path / "fixes.json"
    spec.write_text(json.dumps({"fixes": fixes}), encoding="utf-8")
    env = os.environ.copy()
    env["HARMOS_FIX_BACKUP_DIR"] = str(tmp_path / "backups")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, str(TOOL), "--fixes", str(spec), f"--{mode}"],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        timeout=30,
        check=False,
    )


def _replace(path: Path, find: str, repl: str, fid: str = "r") -> dict:
    return {
        "id": fid,
        "type": "replace",
        "file": _rel(path),
        "find": find,
        "replace": repl,
    }


def _create(path: Path, content: str, fid: str = "c") -> dict:
    return {
        "id": fid,
        "type": "create",
        "file": _rel(path),
        "content": content,
    }


def _out(res) -> str:
    return res.stdout + res.stderr


def test_crlf_preserved_with_lf_anchors(sandbox, tmp_path):
    target = sandbox / "crlf.txt"
    target.write_bytes(b"a\r\nb\r\nc\r\n")
    res = _run([_replace(target, "b\n", "B\n", "p")], tmp_path)
    assert res.returncode == 0, _out(res)
    assert target.read_bytes() == b"a\r\nB\r\nc\r\n"


def test_lf_only_file_stays_lf(sandbox, tmp_path):
    target = sandbox / "lf.txt"
    target.write_bytes(b"a\nb\nc\n")
    res = _run([_replace(target, "b\n", "B\n")], tmp_path)
    assert res.returncode == 0, _out(res)
    assert target.read_bytes() == b"a\nB\nc\n"


def test_crlf_anchor_not_double_expanded(sandbox, tmp_path):
    target = sandbox / "crlf_anchor.txt"
    target.write_bytes(b"a\r\nb\r\nc\r\n")
    res = _run([_replace(target, "b\r\n", "B\r\n")], tmp_path)
    assert res.returncode == 0, _out(res)
    assert target.read_bytes() == b"a\r\nB\r\nc\r\n"


def test_check_does_not_write_or_backup(sandbox, tmp_path):
    target = sandbox / "check.txt"
    original = b"alpha\nbeta\n"
    target.write_bytes(original)
    res = _run([_replace(target, "alpha\n", "ALPHA\n")], tmp_path, mode="check")
    assert res.returncode == 0, _out(res)
    assert "CHECK COMPLETE" in res.stdout
    assert target.read_bytes() == original
    assert not (tmp_path / "backups").exists()


def test_overlapping_anchor_refused(sandbox, tmp_path):
    target = sandbox / "overlap_self.txt"
    original = b"AAAAA_TAIL"
    target.write_bytes(original)
    res = _run([_replace(target, "AAA", "A")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "Anchor count is 3" in res.stdout
    assert "No files written" in res.stdout
    assert target.read_bytes() == original


def test_bottom_up_length_change(sandbox, tmp_path):
    target = sandbox / "order.txt"
    target.write_bytes(b"START_END")
    res = _run(
        [
            _replace(target, "START", "S", "early"),
            _replace(target, "END", "ENDING", "late"),
        ],
        tmp_path,
    )
    assert res.returncode == 0, _out(res)
    assert target.read_bytes() == b"S_ENDING"


def test_overlap_rejected_before_write(sandbox, tmp_path):
    target = sandbox / "overlap.txt"
    original = b"0123456789"
    target.write_bytes(original)
    res = _run(
        [
            _replace(target, "0123", "AAAA", "a"),
            _replace(target, "2345", "BBBB", "b"),
        ],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "Overlapping spans" in res.stdout
    assert "No files written" in res.stdout
    assert target.read_bytes() == original
    assert not (tmp_path / "backups").exists()


def test_crlf_overlap_rejected_before_write(sandbox, tmp_path):
    target = sandbox / "overlap_crlf.txt"
    original = b"HELLO\r\nWORLD"
    target.write_bytes(original)
    res = _run(
        [
            _replace(target, "HELLO\nW", "XXXXXXX", "a"),
            _replace(target, "WORLD", "YYYYY", "b"),
        ],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "Overlapping spans" in res.stdout
    assert "No files written" in res.stdout
    assert target.read_bytes() == original
    assert not (tmp_path / "backups").exists()


def test_same_basename_rollback_restores_each_file(sandbox, tmp_path):
    first = sandbox / "d1"
    second = sandbox / "d2"
    first.mkdir()
    second.mkdir()
    file_a = first / "same.py"
    file_b = second / "same.py"
    original_a = b'VALUE = "one"\n'
    original_b = b'VALUE = "two"\n'
    file_a.write_bytes(original_a)
    file_b.write_bytes(original_b)
    res = _run(
        [
            _replace(file_a, 'VALUE = "one"', "def !!!\n", "a"),
            _replace(file_b, 'VALUE = "two"', "def ???\n", "b"),
        ],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "Batch rolled back" in res.stdout
    assert file_a.read_bytes() == original_a
    assert file_b.read_bytes() == original_b
    backups = [p for p in (tmp_path / "backups").rglob("*") if p.is_file()]
    assert len(backups) == 2
    assert len({p.name for p in backups}) == 2


def test_created_file_removed_on_rollback(sandbox, tmp_path):
    ok = sandbox / "ok.py"
    original = b"X = 1\n"
    ok.write_bytes(original)
    bad = sandbox / "bad.py"
    res = _run(
        [
            _replace(ok, "X = 1", "X = 2", "ok"),
            _create(bad, "def !!!\n", "bad"),
        ],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "Batch rolled back" in res.stdout
    assert ok.read_bytes() == original
    assert not bad.exists()


def test_partial_batch_writes_nothing(sandbox, tmp_path):
    good = sandbox / "good.txt"
    original = b"keep\n"
    good.write_bytes(original)
    missing = sandbox / "missing.txt"
    res = _run(
        [
            _replace(good, "keep", "KEEP", "ok"),
            _replace(missing, "nope", "NOPE", "miss"),
        ],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "No files written" in res.stdout
    assert good.read_bytes() == original
    assert not missing.exists()
    assert not (tmp_path / "backups").exists()


def test_second_apply_does_not_rewrite(sandbox, tmp_path):
    target = sandbox / "once.txt"
    target.write_bytes(b"before\n")
    fix = [_replace(target, "before", "after")]
    first = _run(fix, tmp_path)
    assert first.returncode == 0, _out(first)
    assert target.read_bytes() == b"after\n"
    second = _run(fix, tmp_path)
    assert second.returncode != 0, _out(second)
    assert "No files written" in second.stdout
    assert target.read_bytes() == b"after\n"


def test_empty_replace_deletes_anchor_once(sandbox, tmp_path):
    target = sandbox / "delete.txt"
    target.write_bytes(b"hello WORLD hello\n")
    res = _run([_replace(target, "WORLD", "")], tmp_path)
    assert res.returncode == 0, _out(res)
    assert target.read_bytes() == b"hello  hello\n"


def test_missing_target_writes_nothing(sandbox, tmp_path):
    missing = sandbox / "nope.txt"
    res = _run([_replace(missing, "a", "b")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "File does not exist" in res.stdout
    assert "No files written" in res.stdout
    assert not missing.exists()


def test_anchor_missing_writes_nothing(sandbox, tmp_path):
    target = sandbox / "miss.txt"
    original = b"alpha\n"
    target.write_bytes(original)
    res = _run([_replace(target, "beta", "BETA")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "Anchor count is 0" in res.stdout
    assert "No files written" in res.stdout
    assert target.read_bytes() == original


def test_anchor_ambiguous_writes_nothing(sandbox, tmp_path):
    target = sandbox / "two.txt"
    original = b"WORLD WORLD\n"
    target.write_bytes(original)
    res = _run([_replace(target, "WORLD", "X")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "Anchor count is 2" in res.stdout
    assert "No files written" in res.stdout
    assert target.read_bytes() == original


def test_empty_find_refused(sandbox, tmp_path):
    target = sandbox / "empty_find.txt"
    original = b"alpha\n"
    target.write_bytes(original)
    res = _run([_replace(target, "", "X")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "Empty 'find' string" in res.stdout
    assert target.read_bytes() == original


def test_mixed_line_endings_refused(sandbox, tmp_path):
    target = sandbox / "mixed.txt"
    original = b"a\r\nb\nc\r\n"
    target.write_bytes(original)
    res = _run([_replace(target, "b\n", "B\n")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "mixed or bare-CR line endings" in res.stdout
    assert "No files written" in res.stdout
    assert target.read_bytes() == original


def test_bare_cr_refused(sandbox, tmp_path):
    target = sandbox / "bare_cr.txt"
    original = b"a\rb\n"
    target.write_bytes(original)
    res = _run([_replace(target, "a", "A")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "mixed or bare-CR line endings" in res.stdout
    assert target.read_bytes() == original


def test_non_utf8_refused(sandbox, tmp_path):
    target = sandbox / "binary.txt"
    original = b"\xff\xfe"
    target.write_bytes(original)
    res = _run([_replace(target, "a", "b")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "not valid UTF-8" in res.stdout
    assert "No files written" in res.stdout
    assert target.read_bytes() == original


def test_review_card_is_full_sha512_and_does_not_echo_payload(sandbox, tmp_path):
    target = sandbox / "card.txt"
    target.write_bytes(b"ANCHOR_9f3a\n")
    payload = "PAYLOAD_9f3a_DO_NOT_ECHO"
    res = _run([_replace(target, "ANCHOR_9f3a", payload)], tmp_path)
    assert res.returncode == 0, _out(res)
    assert payload not in res.stdout
    assert payload not in res.stderr
    assert "ANCHOR_9f3a" not in res.stdout
    assert "SHA256" not in res.stdout
    digest = hashlib.sha512(target.read_bytes()).hexdigest()
    assert len(digest) == 128
    assert f"sha512={digest}" in res.stdout


def test_backup_is_env_dir_not_repo(sandbox, tmp_path):
    target = sandbox / "backed.txt"
    original = b"before\n"
    target.write_bytes(original)
    res = _run([_replace(target, "before", "after")], tmp_path)
    assert res.returncode == 0, _out(res)
    backups = [p for p in (tmp_path / "backups").rglob("*") if p.is_file()]
    assert len(backups) == 1
    assert backups[0].read_bytes() == original
    assert not (ROOT / "harmos-fix-backups").exists()


def test_path_escape_not_written(sandbox, tmp_path):
    canary = ROOT.parent / "_apply_fixes_escape_canary.txt"
    assert not canary.exists()
    try:
        res = _run(
            [{
                "id": "e",
                "type": "create",
                "file": "../_apply_fixes_escape_canary.txt",
                "content": "nope\n",
            }],
            tmp_path,
        )
        assert res.returncode != 0, _out(res)
        assert "Path escape detected" in res.stdout
        assert not canary.exists()
    finally:
        canary.unlink(missing_ok=True)


def test_absolute_path_refused(sandbox, tmp_path):
    canary = tmp_path / "abs_canary.txt"
    res = _run(
        [{
            "id": "a",
            "type": "create",
            "file": str(canary),
            "content": "nope\n",
        }],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "Path escape detected" in res.stdout
    assert not canary.exists()


def test_null_byte_path_refused(sandbox, tmp_path):
    res = _run(
        [{
            "id": "n",
            "type": "create",
            "file": "tests/_apply_fixes_sandbox/a\x00b.txt",
            "content": "nope\n",
        }],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "Path escape detected" in res.stdout


def test_symlink_dir_escape_not_written(sandbox, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    link = sandbox / "outlink"
    link.symlink_to(outside, target_is_directory=True)
    canary = outside / "pwn.txt"
    res = _run([_create(link / "pwn.txt", "nope\n")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "Symlink refused" in res.stdout
    assert not canary.exists()


def test_symlink_file_not_followed(sandbox, tmp_path):
    real = sandbox / "real.txt"
    real.write_text("SAFE\n", encoding="utf-8")
    link = sandbox / "link.txt"
    link.symlink_to(real)
    res = _run([_replace(link, "SAFE", "PWNED")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "Symlink refused" in res.stdout
    assert real.read_text(encoding="utf-8") == "SAFE\n"


def test_duplicate_id_refused(sandbox, tmp_path):
    first = sandbox / "a.txt"
    second = sandbox / "b.txt"
    res = _run(
        [
            _create(first, "a\n", "same"),
            _create(second, "b\n", "same"),
        ],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "duplicate" in res.stdout.lower()
    assert not first.exists()
    assert not second.exists()


def test_bad_type_refused(sandbox, tmp_path):
    target = sandbox / "x.txt"
    res = _run(
        [{
            "id": "d",
            "type": "delete",
            "file": _rel(target),
            "find": "a",
            "replace": "b",
        }],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "type must be 'replace' or 'create'" in res.stdout
    assert not target.exists()


def test_non_object_fix_refused(sandbox, tmp_path):
    res = _run(["not-an-object"], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "not an object" in res.stdout


def test_missing_replace_key_refused(sandbox, tmp_path):
    target = sandbox / "need_key.txt"
    original = b"alpha\n"
    target.write_bytes(original)
    res = _run(
        [{
            "id": "m",
            "type": "replace",
            "file": _rel(target),
            "find": "alpha",
        }],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "requires 'find' and 'replace'" in res.stdout
    assert target.read_bytes() == original


def test_empty_payload_refused(sandbox, tmp_path):
    spec = tmp_path / "fixes.json"
    spec.write_text('{"fixes":[]}', encoding="utf-8")
    env = os.environ.copy()
    env["HARMOS_FIX_BACKUP_DIR"] = str(tmp_path / "backups")
    res = subprocess.run(
        [sys.executable, str(TOOL), "--fixes", str(spec), "--check"],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        timeout=30,
        check=False,
    )
    assert res.returncode != 0, _out(res)
    assert "non-empty" in res.stdout


def test_malformed_json_refused(sandbox, tmp_path):
    spec = tmp_path / "fixes.json"
    spec.write_text("{", encoding="utf-8")
    env = os.environ.copy()
    env["HARMOS_FIX_BACKUP_DIR"] = str(tmp_path / "backups")
    res = subprocess.run(
        [sys.executable, str(TOOL), "--fixes", str(spec), "--check"],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        timeout=30,
        check=False,
    )
    assert res.returncode != 0, _out(res)
    assert "Failed to parse fixes JSON" in res.stdout


def test_forbidden_token_not_written(sandbox, tmp_path):
    target = sandbox / "secret.py"
    res = _run(
        [_create(target, "harmos_sovereign_master_seed = 'x'\n")],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "Forbidden token" in res.stdout
    assert not target.exists()


def test_forbidden_token_casefold_not_written(sandbox, tmp_path):
    target = sandbox / "secret_case.py"
    res = _run(
        [_create(target, "Harmos_Sovereign_Master_Seed = 'x'\n")],
        tmp_path,
    )
    assert res.returncode != 0, _out(res)
    assert "Forbidden token" in res.stdout
    assert not target.exists()


@pytest.mark.parametrize("name", BLOCKED_NAMES)
def test_blocked_create_filename_refused(sandbox, tmp_path, name):
    target = sandbox / name
    res = _run([_create(target, "x = 1\n")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "Refusing to create execution-hook file" in res.stdout
    assert not target.exists()


def test_blocked_create_nested_conftest(sandbox, tmp_path):
    target = sandbox / "nested" / "conftest.py"
    res = _run([_create(target, "x = 1\n")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "Refusing to create execution-hook file" in res.stdout
    assert not target.exists()
    assert not (sandbox / "nested").exists()


def test_create_existing_refused(sandbox, tmp_path):
    target = sandbox / "exists.txt"
    original = b"keep\n"
    target.write_bytes(original)
    res = _run([_create(target, "overwrite\n")], tmp_path)
    assert res.returncode != 0, _out(res)
    assert "already exists" in res.stdout
    assert "No files written" in res.stdout
    assert target.read_bytes() == original


def test_valid_python_replace_sticks(sandbox, tmp_path):
    target = sandbox / "ok.py"
    target.write_text("VALUE = 1\n", encoding="utf-8")
    res = _run([_replace(target, "VALUE = 1", "VALUE = 2")], tmp_path)
    assert res.returncode == 0, _out(res)
    assert target.read_text(encoding="utf-8") == "VALUE = 2\n"


def test_cli_requires_a_mode(tmp_path):
    spec = tmp_path / "fixes.json"
    spec.write_text('{"fixes":[]}', encoding="utf-8")
    res = subprocess.run(
        [sys.executable, str(TOOL), "--fixes", str(spec)],
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=30,
        check=False,
    )
    assert res.returncode == 2


def test_cli_rejects_both_modes(tmp_path):
    spec = tmp_path / "fixes.json"
    spec.write_text("{}", encoding="utf-8")
    res = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--fixes",
            str(spec),
            "--check",
            "--apply",
        ],
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=30,
        check=False,
    )
    assert res.returncode == 2
# WAVE_MARKER apply_fixes_suite_v1
