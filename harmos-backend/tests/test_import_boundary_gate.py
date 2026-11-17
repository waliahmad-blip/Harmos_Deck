"""Tests for scripts/check_import_boundary.py.

Every test builds its own fake monorepo under ``tmp_path`` and points the gate's
path constants at it with ``monkeypatch``. The real repository is never touched.

Naming note: the gate scans ``tests/`` and its allowlist holds exactly three
entries, so this file must not contain the forbidden package name itself. Every
sample below is assembled from fragments at runtime (``NAME``), which keeps the
real gate clean over its own test suite without widening the allowlist.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import pytest

GATE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "check_import_boundary.py"
MODULE_NAME = "check_import_boundary_under_test"

# The forbidden package name, assembled so this file never contains it verbatim.
NAME = "crypto" + "_core"

ALLOWLISTED = (
    "scripts/check_import_boundary.py",
    "scripts/verify_all.py",
    "tests/test_no_simulated_pq.py",
)

ATTACK_FORMS: tuple[tuple[str, str], ...] = (
    # --- the eleven required forms -------------------------------------------------
    ("import-bare", f"import {NAME}\n"),
    ("import-as-alias", f"import {NAME} as cc\n"),
    ("from-bare", f"from {NAME} import x\n"),
    ("from-submodule", f"from {NAME}.merkle import y\n"),
    ("import-packages-dotted", f"import packages.{NAME}\n"),
    ("from-packages-dotted", f"from packages.{NAME} import signer\n"),
    ("from-packages-spaced-dots", f"from packages . {NAME} import merkle\n"),
    ("dunder-import-dotted", f'__import__("packages.{NAME}")\n'),
    ("dunder-import-bare", f"__import__('{NAME}')\n"),
    ("import-module-dotted", f'importlib.import_module("packages.{NAME}")\n'),
    ("import-module-bare", f"import_module('{NAME}')\n"),
    ("attribute-reach-through", f"handle = packages.{NAME}.signer\n"),
    ("relative-one-dot", f"from .packages.{NAME} import x\n"),
    ("relative-two-dots", f"from ..packages.{NAME} import x\n"),
    ("relative-three-dots", f"from ...packages.{NAME} import x\n"),
    # --- hardening beyond the required list ---------------------------------------
    ("import-comma-list", f"import os, {NAME}\n"),
    ("from-packages-member", f"from packages import {NAME}\n"),
    ("from-dot-member", f"from . import {NAME}\n"),
    ("from-packages-parenthesised", f"from packages import (a, {NAME})\n"),
    ("semicolon-chained", f"x = 1; import {NAME}\n"),
    ("keyword-import-module", f"importlib.import_module(name='{NAME}')\n"),
    ("path-string", f"sys.path.insert(0, 'packages/{NAME}')\n"),
    ("case-variant", f"import {NAME.title()}\n"),
)

INNOCENT_FORMS: tuple[tuple[str, str], ...] = (
    ("suffix-word-import", f"import {NAME}_helpers\n"),
    ("suffix-word-from", f"from {NAME}_x import y\n"),
    ("production-import", "from harmos.lib import merkle\n"),
    ("production-member-import", "from harmos.lib.merkle import MerkleTree\n"),
    ("glued-suffix", f"import {NAME}x\n"),
    ("prefixed-identifier", f"value = my_{NAME}_setting\n"),
    ("other-package-from", "from packages import other_package\n"),
    ("other-package-import", "import packages.other\n"),
)

ATTACK_PARAMS = [pytest.param(sample, id=label) for label, sample in ATTACK_FORMS]
INNOCENT_PARAMS = [pytest.param(sample, id=label) for label, sample in INNOCENT_FORMS]


# --------------------------------------------------------------------------
# Helpers and fixtures
# --------------------------------------------------------------------------
def write(path: Path, text: str) -> Path:
    """Write text as UTF-8 bytes (no newline translation, so CRLF survives)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def build_tree(monorepo: Path) -> Path:
    """Create a clean fake monorepo and return its backend root."""
    backend = monorepo / "harmos-backend"
    for rel in ALLOWLISTED:
        write(backend / rel, "# benign\n")
    write(backend / "src/harmos/__init__.py", "")
    write(backend / "src/harmos/lib/merkle.py", "from harmos.lib import merkle\n")
    write(backend / "tests/test_something.py", "def test_ok() -> None:\n    assert True\n")
    return backend


def load_gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location(MODULE_NAME, GATE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[MODULE_NAME] = module  # dataclasses needs the module registered
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(MODULE_NAME, None)
        raise
    return module


def try_symlink(link: Path, target: Path, *, is_dir: bool = False) -> None:
    try:
        link.symlink_to(target, target_is_directory=is_dir)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not permitted on this platform")


@pytest.fixture
def gate() -> Iterator[ModuleType]:
    module = load_gate()
    try:
        yield module
    finally:
        sys.modules.pop(MODULE_NAME, None)


@dataclass(frozen=True)
class FakeRepo:
    monorepo: Path
    backend: Path
    forbidden: Path


@pytest.fixture
def repo(tmp_path: Path, gate: ModuleType, monkeypatch: pytest.MonkeyPatch) -> FakeRepo:
    monorepo = tmp_path / "monorepo"
    backend = build_tree(monorepo)
    forbidden = monorepo / "packages" / NAME
    monkeypatch.setattr(gate, "BACKEND_ROOT", backend)
    monkeypatch.setattr(gate, "MONOREPO_ROOT", monorepo)
    monkeypatch.setattr(gate, "FORBIDDEN_DIR", forbidden)
    return FakeRepo(monorepo=monorepo, backend=backend, forbidden=forbidden)


# --------------------------------------------------------------------------
# 1. Every attack form is detected
# --------------------------------------------------------------------------
@pytest.mark.parametrize("sample", ATTACK_PARAMS)
def test_attack_form_is_detected(gate: ModuleType, sample: str) -> None:
    matches = gate.scan_text(sample)
    assert matches, f"attack form slipped through: {sample!r}"
    assert all(isinstance(match, re.Match) for match in matches)
    assert any(NAME in match.group(0).lower() for match in matches)


@pytest.mark.parametrize("sample", ATTACK_PARAMS)
def test_attack_form_is_detected_inside_code(gate: ModuleType, sample: str) -> None:
    text = "import os\n\n\ndef f() -> None:\n    " + sample + "    return None\n"
    assert gate.scan_text(text), f"attack form missed when indented in code: {sample!r}"


# Forms that only the bare-name catch-all (the last pattern) is expected to see.
CATCH_ALL_ONLY = frozenset({"from-packages-parenthesised", "path-string"})
STRUCTURED_PARAMS = [
    pytest.param(sample, id=label) for label, sample in ATTACK_FORMS if label not in CATCH_ALL_ONLY
]


@pytest.mark.parametrize("sample", STRUCTURED_PARAMS)
def test_structured_patterns_do_not_depend_on_the_catch_all(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, sample: str
) -> None:
    """A broken structured pattern must not hide behind the catch-all."""
    monkeypatch.setattr(gate, "PATTERNS", tuple(gate.PATTERNS[:-1]))
    assert gate.scan_text(sample), f"structured patterns alone missed: {sample!r}"


@pytest.mark.parametrize("label", sorted(CATCH_ALL_ONLY))
def test_catch_all_covers_what_structured_patterns_cannot(gate: ModuleType, label: str) -> None:
    sample = dict(ATTACK_FORMS)[label]
    assert gate.scan_text(sample)


# --------------------------------------------------------------------------
# 2. Innocent near-misses stay clean
# --------------------------------------------------------------------------
@pytest.mark.parametrize("sample", INNOCENT_PARAMS)
def test_innocent_form_is_not_detected(gate: ModuleType, sample: str) -> None:
    assert gate.scan_text(sample) == []


# --------------------------------------------------------------------------
# 3. Self-check liveness: the gate can never pass vacuously
# --------------------------------------------------------------------------
BROKEN_PATTERN_TABLES: dict[str, tuple[object, ...]] = {
    "empty": (),
    "never-matches": (re.compile(r"(?!)"),),
    "matches-everything": (re.compile(r"\w+"),),
    "not-a-pattern": (None,),
}


@pytest.mark.parametrize("variant", sorted(BROKEN_PATTERN_TABLES))
def test_broken_patterns_make_the_gate_report_malfunction(
    repo: FakeRepo,
    gate: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variant: str,
) -> None:
    monkeypatch.setattr(gate, "PATTERNS", BROKEN_PATTERN_TABLES[variant])
    assert gate.main([]) == 2
    captured = capsys.readouterr()
    assert "GATE MALFUNCTION" in captured.err
    assert "OK" not in captured.out


def test_empty_patterns_are_not_clean_even_with_a_planted_violation(
    repo: FakeRepo, gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    write(repo.backend / "src/harmos/evil.py", f"import {NAME}\n")
    monkeypatch.setattr(gate, "PATTERNS", ())
    assert gate.main([]) == 2


def test_empty_plant_tables_are_a_malfunction(
    repo: FakeRepo, gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "ATTACK_SAMPLES", ())
    assert gate.main([]) == 2


def test_wrong_line_numbering_is_a_malfunction(
    repo: FakeRepo, gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "_line_number", lambda text, offset: 1)
    assert gate.main([]) == 2


def test_self_check_runs_on_every_invocation(
    repo: FakeRepo, gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    original = gate._self_check

    def counting() -> list[str]:
        calls.append(1)
        return original()

    monkeypatch.setattr(gate, "_self_check", counting)
    assert gate.main(["--quiet"]) == 0
    assert gate.main(["--quiet"]) == 0
    assert len(calls) == 2


# --------------------------------------------------------------------------
# 4. Absence invariant
# --------------------------------------------------------------------------
def test_forbidden_directory_is_a_violation(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    repo.forbidden.mkdir(parents=True)
    assert gate.main([]) == 1
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith(f"packages/{NAME}:0: ")


def test_forbidden_path_as_a_plain_file_is_a_violation(repo: FakeRepo, gate: ModuleType) -> None:
    write(repo.forbidden, "not a directory\n")
    assert gate.main([]) == 1


def test_forbidden_path_as_a_dangling_symlink_is_a_violation(
    repo: FakeRepo, gate: ModuleType, tmp_path: Path
) -> None:
    repo.forbidden.parent.mkdir(parents=True, exist_ok=True)
    try_symlink(repo.forbidden, tmp_path / "nowhere")
    assert repo.forbidden.is_symlink() and not repo.forbidden.exists()
    assert gate.main([]) == 1


def test_forbidden_path_as_a_live_symlink_is_a_violation(
    repo: FakeRepo, gate: ModuleType, tmp_path: Path
) -> None:
    target = tmp_path / "elsewhere"
    target.mkdir()
    repo.forbidden.parent.mkdir(parents=True, exist_ok=True)
    try_symlink(repo.forbidden, target, is_dir=True)
    assert gate.main([]) == 1


# --------------------------------------------------------------------------
# 5. Reference invariant
# --------------------------------------------------------------------------
def test_planted_import_reports_the_exact_line(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    write(
        repo.backend / "src/harmos/evil.py",
        f"# header\nx = 1\nfrom packages.{NAME} import signer\n",
    )
    assert gate.main([]) == 1
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [f"src/harmos/evil.py:3: from packages.{NAME}"]
    assert "FAILED" in captured.err


@pytest.mark.parametrize("rel", ALLOWLISTED)
def test_reference_inside_an_allowlisted_file_is_permitted(
    repo: FakeRepo, gate: ModuleType, rel: str
) -> None:
    write(repo.backend / rel, f"from packages.{NAME} import signer\n")
    assert gate.main(["--quiet"]) == 0


def test_allowlist_is_exact_not_prefix_or_sibling(repo: FakeRepo, gate: ModuleType) -> None:
    write(repo.backend / "scripts/verify_all_extra.py", f"import {NAME}\n")
    assert gate.main([]) == 1


def test_allowlist_matches_the_full_relative_path(repo: FakeRepo, gate: ModuleType) -> None:
    # same file name as an allowlisted entry, different directory
    write(repo.backend / "src/scripts/verify_all.py", f"import {NAME}\n")
    assert gate.main([]) == 1


def test_all_violations_are_collected_in_path_then_line_order(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    # created deliberately out of order
    write(repo.backend / "tests/test_x.py", f"import {NAME}\n")
    write(repo.backend / "src/harmos/zz.py", f"a = 1\nimport {NAME}\nimport {NAME} as cc\n")
    write(repo.backend / "scripts/other_tool.py", f"x = 1\nimport {NAME}\n")
    write(repo.backend / "src/harmos/aa.py", f"import {NAME}\n")
    assert gate.main([]) == 1
    assert capsys.readouterr().out.splitlines() == [
        f"scripts/other_tool.py:2: import {NAME}",
        f"src/harmos/aa.py:1: import {NAME}",
        f"src/harmos/zz.py:2: import {NAME}",
        f"src/harmos/zz.py:3: import {NAME}",
        f"tests/test_x.py:1: import {NAME}",
    ]


def test_pycache_directories_are_excluded(repo: FakeRepo, gate: ModuleType) -> None:
    write(repo.backend / "src/harmos/__pycache__/stale.py", f"import {NAME}\n")
    assert gate.main(["--quiet"]) == 0


def test_non_python_files_are_not_scanned(repo: FakeRepo, gate: ModuleType) -> None:
    write(repo.backend / "src/harmos/notes.md", f"import {NAME}\n")
    assert gate.main(["--quiet"]) == 0


def test_violation_and_malfunction_together_report_malfunction(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    write(repo.backend / "src/harmos/evil.py", f"import {NAME}\n")
    (repo.backend / "scripts/verify_all.py").unlink()
    assert gate.main([]) == 2
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [f"src/harmos/evil.py:1: import {NAME}"]
    assert "stale entry" in captured.err


# --------------------------------------------------------------------------
# 6. Allowlist validation
# --------------------------------------------------------------------------
def test_shipped_allowlist_is_exactly_the_three_reviewed_entries(gate: ModuleType) -> None:
    entries = dict(gate.ALLOWLIST)
    assert len(gate.ALLOWLIST) == len(entries) == 3
    assert set(entries) == set(ALLOWLISTED)
    assert all(reason.strip() for reason in entries.values())


@pytest.mark.parametrize("rel", ALLOWLISTED)
def test_stale_allowlist_entry_is_a_malfunction(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str], rel: str
) -> None:
    (repo.backend / rel).unlink()
    assert gate.main([]) == 2
    err = capsys.readouterr().err
    assert rel in err and "stale" in err


MALFORMED_ENTRIES: dict[str, tuple[tuple[str, str], str]] = {
    "glob-star": (("scripts/*.py", "wildcard"), "glob characters"),
    "glob-question": (("scripts/verify_all.p?", "wildcard"), "glob characters"),
    "glob-bracket": (("scripts/[v]erify_all.py", "wildcard"), "glob characters"),
    "directory": (("scripts/", "directory entry"), "relative POSIX file path"),
    "bare-directory-name": (("scripts", "directory entry"), "must name a .py file"),
    "absolute": (("/etc/passwd.py", "absolute path"), "relative POSIX file path"),
    "parent-escape": (("scripts/../verify_all.py", "escape"), "plain names"),
    "backslash": (("scripts\\verify_all.py", "windows separator"), "relative POSIX file path"),
    "outside-scan-roots": (("docs/example.py", "exempts nothing"), "outside the scan roots"),
    "empty-reason": (("scripts/verify_all.py", ""), "missing reason"),
    "blank-reason": (("scripts/verify_all.py", "   "), "missing reason"),
}


@pytest.mark.parametrize("variant", sorted(MALFORMED_ENTRIES))
def test_malformed_allowlist_entry_is_a_malfunction(
    repo: FakeRepo,
    gate: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variant: str,
) -> None:
    entry, expected_reason = MALFORMED_ENTRIES[variant]
    monkeypatch.setattr(gate, "ALLOWLIST", (*gate.ALLOWLIST, entry))
    assert gate.main([]) == 2
    err = capsys.readouterr().err
    assert expected_reason in err, f"rejected for the wrong reason: {err!r}"


def test_glob_entry_is_rejected_even_when_a_literal_file_matches_it(
    repo: FakeRepo, gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Validation must reject the glob itself, not merely fail to find a file."""
    literal = repo.backend / "scripts" / "*.py"
    try:
        write(literal, f"import {NAME}\n")
    except OSError:
        pytest.skip("filesystem does not allow '*' in file names")
    monkeypatch.setattr(gate, "ALLOWLIST", (*gate.ALLOWLIST, ("scripts/*.py", "wildcard")))
    assert gate.main([]) == 2


def test_duplicate_allowlist_entry_is_a_malfunction(
    repo: FakeRepo, gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "ALLOWLIST", (*gate.ALLOWLIST, gate.ALLOWLIST[0]))
    assert gate.main([]) == 2


# --------------------------------------------------------------------------
# 7. Unreadable / undecodable files are never clean
# --------------------------------------------------------------------------
def test_invalid_utf8_file_is_a_malfunction(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo.backend / "src/harmos").mkdir(parents=True, exist_ok=True)
    (repo.backend / "src/harmos/bad.py").write_bytes(b"x = 1\n\xff\xfe\x00 broken\n")
    assert gate.main([]) == 2
    assert "src/harmos/bad.py" in capsys.readouterr().err


def test_unreadable_file_is_a_malfunction(
    repo: FakeRepo,
    gate: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Permission errors are simulated: chmod is not reliable when tests run as root."""
    write(repo.backend / "src/harmos/locked.py", "x = 1\n")
    original = Path.read_bytes

    def selective(self: Path) -> bytes:
        if self.name == "locked.py":
            raise PermissionError(13, "Permission denied")
        return original(self)

    monkeypatch.setattr(Path, "read_bytes", selective)
    assert gate.main([]) == 2
    err = capsys.readouterr().err
    assert "src/harmos/locked.py" in err and "unreadable" in err


def test_undecodable_bytes_cannot_hide_an_import(repo: FakeRepo, gate: ModuleType) -> None:
    payload = f"import {NAME}\n".encode() + b"\xc3\x28\n"
    (repo.backend / "src/harmos/sneaky.py").write_bytes(payload)
    assert gate.main([]) == 2


def test_dangling_symlinked_python_file_is_a_malfunction(
    repo: FakeRepo, gate: ModuleType, tmp_path: Path
) -> None:
    try_symlink(repo.backend / "src/harmos/ghost.py", tmp_path / "missing.py")
    assert gate.main([]) == 2


def test_symlinked_directory_inside_a_scan_root_is_a_malfunction(
    repo: FakeRepo, gate: ModuleType, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    write(outside / "hidden.py", f"import {NAME}\n")
    try_symlink(repo.backend / "src/harmos/linked", outside, is_dir=True)
    assert gate.main([]) == 2


# --------------------------------------------------------------------------
# 8. Missing scan root
# --------------------------------------------------------------------------
@pytest.mark.parametrize("root", ["src", "scripts", "tests"])
def test_missing_scan_root_is_a_malfunction(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str], root: str
) -> None:
    shutil.rmtree(repo.backend / root)
    assert gate.main([]) == 2
    assert f"scan root missing or not a real directory: {root}/" in capsys.readouterr().err


def test_scan_root_replaced_by_a_symlink_is_a_malfunction(
    repo: FakeRepo, gate: ModuleType, tmp_path: Path
) -> None:
    real = tmp_path / "real_src"
    write(real / "harmos/__init__.py", "")
    shutil.rmtree(repo.backend / "src")
    try_symlink(repo.backend / "src", real, is_dir=True)
    assert gate.main([]) == 2


# --------------------------------------------------------------------------
# 9. Exit-code contract and flags
# --------------------------------------------------------------------------
def test_clean_repo_exits_zero_with_a_summary(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    assert gate.main([]) == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("import boundary gate: OK")
    assert "self-check passed" in captured.out
    assert captured.err == ""


def test_quiet_clean_run_prints_nothing(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    assert gate.main(["--quiet"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_quiet_never_hides_violations(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    write(repo.backend / "src/harmos/evil.py", f"import {NAME}\n")
    assert gate.main(["--quiet"]) == 1
    assert capsys.readouterr().out.splitlines() == [f"src/harmos/evil.py:1: import {NAME}"]


def test_quiet_never_hides_malfunctions(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    shutil.rmtree(repo.backend / "src")
    assert gate.main(["--quiet"]) == 2
    assert "GATE MALFUNCTION" in capsys.readouterr().err


@pytest.mark.parametrize("argv", [["--help"], ["-h"], ["--skip-self-check"], ["--q"], ["extra"]])
def test_unknown_arguments_are_rejected_not_ignored(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    assert gate.main(argv) == 2
    assert "usage error" in capsys.readouterr().err


@pytest.mark.parametrize(
    "name",
    [
        "CI",
        "SKIP_IMPORT_BOUNDARY",
        "HARMOS_SKIP_BOUNDARY_GATE",
        "HARMOS_ALLOW_" + NAME.upper(),
        "IMPORT_BOUNDARY_WARN_ONLY",
    ],
)
def test_no_environment_variable_downgrades_a_violation(
    repo: FakeRepo, gate: ModuleType, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setenv(name, "1")
    write(repo.backend / "src/harmos/evil.py", f"import {NAME}\n")
    assert gate.main([]) == 1


def test_main_returns_instead_of_exiting(
    repo: FakeRepo, gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(code: object = None) -> None:
        raise AssertionError("main() must not call sys.exit")

    monkeypatch.setattr(sys, "exit", refuse)
    assert gate.main(["--quiet"]) == 0
    write(repo.backend / "src/harmos/evil.py", f"import {NAME}\n")
    assert gate.main(["--quiet"]) == 1


def test_unexpected_internal_error_fails_closed(
    repo: FakeRepo, gate: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def explode(*args: object, **kwargs: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(gate, "_scan_tree", explode)
    assert gate.main([]) == 2
    assert "unexpected RuntimeError" in capsys.readouterr().err


def test_script_entry_point_end_to_end(tmp_path: Path) -> None:
    """Run the file as ``python scripts/check_import_boundary.py`` on a fake tree."""
    backend = build_tree(tmp_path / "monorepo")
    script = backend / "scripts" / "check_import_boundary.py"
    shutil.copyfile(GATE_PATH, script)

    clean = subprocess.run(
        [sys.executable, str(script), "--quiet"], capture_output=True, text=True, check=False
    )
    assert (clean.returncode, clean.stdout, clean.stderr) == (0, "", "")

    write(backend / "src/harmos/evil.py", f"import {NAME}\n")
    dirty = subprocess.run(
        [sys.executable, str(script)], capture_output=True, text=True, check=False
    )
    assert dirty.returncode == 1
    assert dirty.stdout.splitlines() == [f"src/harmos/evil.py:1: import {NAME}"]


# --------------------------------------------------------------------------
# 10. Import safety
# --------------------------------------------------------------------------
def test_importing_the_module_has_no_side_effects(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def touched(*args: object, **kwargs: object) -> None:
        raise AssertionError("filesystem touched while importing the gate")

    with monkeypatch.context() as patch:
        for method in (
            "iterdir",
            "read_bytes",
            "read_text",
            "exists",
            "is_dir",
            "is_file",
            "is_symlink",
            "open",
        ):
            patch.setattr(Path, method, touched)
        module = load_gate()
    try:
        captured = capsys.readouterr()
        assert captured.out == "" and captured.err == ""
        assert callable(module.main) and callable(module.scan_text)
    finally:
        sys.modules.pop(MODULE_NAME, None)


# --------------------------------------------------------------------------
# 11. Line numbers: CRLF, bare CR, mixed
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("eol", "expected"),
    [("\r\n", 3), ("\n", 3), ("\r", 3)],
    ids=["crlf", "lf", "bare-cr"],
)
def test_line_numbers_are_correct_for_every_line_ending(
    repo: FakeRepo,
    gate: ModuleType,
    capsys: pytest.CaptureFixture[str],
    eol: str,
    expected: int,
) -> None:
    body = eol.join(["a = 1", "b = 2", f"import {NAME}", "c = 3"]) + eol
    (repo.backend / "src/harmos/eol.py").write_bytes(body.encode("utf-8"))
    assert gate.main([]) == 1
    assert capsys.readouterr().out.splitlines() == [f"src/harmos/eol.py:{expected}: import {NAME}"]


def test_line_numbers_are_correct_for_mixed_line_endings(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    body = f"a = 1\r\nb = 2\nc = 3\rimport {NAME}\r\n"
    (repo.backend / "src/harmos/mixed.py").write_bytes(body.encode("utf-8"))
    assert gate.main([]) == 1
    assert capsys.readouterr().out.splitlines() == [f"src/harmos/mixed.py:4: import {NAME}"]


def test_multiline_parenthesised_import_reports_the_name_line(
    repo: FakeRepo, gate: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    write(
        repo.backend / "src/harmos/paren.py",
        f"from packages import (\r\n    other,\r\n    {NAME},\r\n)\r\n",
    )
    assert gate.main([]) == 1
    assert capsys.readouterr().out.splitlines() == [f"src/harmos/paren.py:3: {NAME}"]


# --------------------------------------------------------------------------
# 12. verify_all.py compatibility
# --------------------------------------------------------------------------
def test_verify_all_plant_is_detected(gate: ModuleType) -> None:
    plant = "from packages." + NAME + " import signer\n"  # the exact string verify_all plants
    matches = gate.scan_text(plant)
    assert isinstance(matches, list) and matches
    assert all(isinstance(match, re.Match) for match in matches)


def test_scan_text_is_pure_and_total(gate: ModuleType) -> None:
    assert gate.scan_text("") == []
    assert gate.scan_text("x = 1\n") == []
    first = [m.span() for m in gate.scan_text(f"import {NAME}\n")]
    second = [m.span() for m in gate.scan_text(f"import {NAME}\n")]
    assert first == second


# --------------------------------------------------------------------------
# Performance regression guard
# --------------------------------------------------------------------------
def test_five_hundred_files_scan_quickly(repo: FakeRepo, gate: ModuleType) -> None:
    filler = "".join(f"value_{i} = {i}\n" for i in range(60))
    for index in range(500):
        write(repo.backend / f"src/harmos/bulk/mod_{index:03d}.py", filler)
    started = time.perf_counter()
    assert gate.main(["--quiet"]) == 0
    assert time.perf_counter() - started < 2.0
