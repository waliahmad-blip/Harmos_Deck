from __future__ import annotations

# Assumptions recorded here, because this packet leaves room for interpretation.
#
# 1. "compile" is implemented as in-process compile() over each .py file in the three
#    trees, rather than spawning `python -m compileall`, because compileall writes .pyc
#    files by default and this script is subject to a no-writes rule.
# 2. The two known-failure reasons below are one sentence each, as the policy requires,
#    and review-by dates are 2027-06-30. If the project resolves either test before that
#    date, remove the entry; leaving it in place after the test starts passing fails the
#    suite gate on purpose.
# 3. "Held" for the database means any process other than this one has the file open in
#    /proc, or, on hosts without /proc, a BEGIN IMMEDIATE probe on the file fails.
#    Absence of the file counts as not held and the check is skipped.
# 4. The database path is read from harmos.config.settings when that import succeeds;
#    otherwise the documented path and the backend-local path are tried.
# 5. This script never asserts on a compiled-artifact digest anywhere. The acceptance
#    test for the proving artefacts is the verification key digest, full stop.

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Sequence


BACKEND_ROOT: Path = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE: Path = Path("/home/harmos/.config/harmos/pqc.env")
DEFAULT_TIMEOUT: float = 600.0

STATUS_PASS: str = "PASS"
STATUS_FAIL: str = "FAIL"
STATUS_SKIP: str = "SKIP"
STATUS_TIMEOUT: str = "TIMEOUT"

EXIT_OK: int = 0
EXIT_GATE: int = 1
EXIT_USAGE: int = 2
EXIT_ENV: int = 3

SOURCE_TREES: tuple[str, ...] = ("src/harmos", "scripts", "migrations")

GATE_ORDER: tuple[str, ...] = (
    "compile",
    "ruff",
    "tokens",
    "boundary",
    "artifacts",
    "conservation",
    "epoch",
    "suite",
)

FORBIDDEN_LITERALS: tuple[str, ...] = (
    "04mldsa_",
    "04pqc_",
    "mldsa87_",
    "ML_DSA_87_SK::",
    "ML_DSA_87_PK::",
    "ML_DSA_87_STATIC_VERIFY::",
    "MLDSA87_PUBKEY::",
    "MLDSA87_SLASH_KERNEL::",
    "ML-DSA-87:PUBLIC:",
    "GENESIS_PQC:",
    "harmos_sovereign_master_seed",
)
FORBIDDEN_REGEX: re.Pattern[str] = re.compile(r"private_seed\s*=")

#: Artifacts removed in Stage 5. Each path MUST be absent. This replaced a
#: pinned-digest tuple whose entries were deleted: gate_artifacts returned
#: STATUS_SKIP for a missing file, so deleting the artifacts would have turned
#: a passing gate into a skipped one and the suite would still have gone green.
#: A tombstone cannot be skipped — absence is the pass condition, presence is
#: the failure.
FORBIDDEN_ARTIFACTS: tuple[str, ...] = (
    "artifacts/vk.pub",
    "artifacts/manifest.json",
    "artifacts/proof.json",
    "artifacts/proof_bad.json",
    "circuits/kzg.srs",
    "circuits/conservation.onnx",
    "circuits/conservation.compiled",
    "circuits/settings.json",
    "circuits/witness.json",
    "circuits/witness_bad.json",
    "circuits/witness_balanced.json",
    "circuits/witness_unbalanced.json",
)

#: Environment the conservation self-tests need. The verifier reads four
#: HARMOS_VERIFY_* slots at import with no defaults and refuses to start
#: without them — that refusal is the production control and it stays. The
#: self-tests verify cryptography, not deployment configuration, so the gate
#: supplies test-sized values rather than requiring production slots to be
#: exported into the gate's own environment.
SELFTEST_ENV: dict[str, str] = {
    "HARMOS_VERIFY_RATE_LIMIT_CONSERVATION": "1000/minute",
    "HARMOS_VERIFY_MAX_STATEMENT_BYTES": "1048576",
    "HARMOS_VERIFY_CACHE_TTL_SECONDS": "60",
    "HARMOS_VERIFY_CACHE_MAX_ENTRIES": "64",
}

# Known failures. Each entry is (reason, review_by ISO date). The policy below is:
# - a test listed here MUST fail; if it passes, the excuse is stale and the suite fails
# - a test not listed here MUST pass; if it fails, the suite fails
# - review_by MUST be in the future; past dates are permanent graveyards and fail
# - reason MUST be a full sentence, not a shrug
# Empty, and it should stay that way. An entry here is an excuse, and the gate fails
# when an excused test starts passing. Both entries were removed on 2026-11-07 once
# the real cause was found — tenants registering as 'free' while the tests asserted a
# priced action — and the suite went to 1655 passed, 0 failed.
KNOWN_FAILURES: dict[str, tuple[str, str]] = {}

PYTEST_BASE_ARGS: tuple[str, ...] = (
    "-v",
    "--tb=no",
    "--show-capture=no",
    "--color=no",
    "-p",
    "no:cacheprovider",
)


@dataclass(frozen=True)
class GateResult:
    name: str
    status: str
    seconds: float
    detail: str


class EnvironmentError_(Exception):
    pass


# -------------------------------------------------------------------------------------
# Environment and startup checks.
# --------------------------------------------------------------------------------------


def parse_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise EnvironmentError_(f"env file not readable: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise EnvironmentError_(f"env file not readable: {path}: {error}") from error
    values: dict[str, str] = {}
    for line_no, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            raise EnvironmentError_(
                f"env file line {line_no} is not KEY=VALUE: {path}"
            )
        key, _, value = stripped.partition("=")
        key = key.strip()
        if not key:
            raise EnvironmentError_(f"env file line {line_no} has an empty key: {path}")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key] = value
    return values


def find_database_path() -> tuple[Path | None, str]:
    source_root = BACKEND_ROOT / "src"
    inserted = False
    if str(source_root) not in sys.path:
        sys.path.insert(0, str(source_root))
        inserted = True
    try:
        # Import here rather than at module scope so that --self-test and --list-gates
        # never pay for a settings load they do not use.
        from harmos.config import settings  # type: ignore[import-not-found]

        candidate = Path(str(settings.SQLITE_PATH))
        if candidate.is_file():
            return candidate.resolve(), "harmos.config.settings.SQLITE_PATH"
    except Exception:
        pass
    finally:
        if inserted:
            try:
                sys.path.remove(str(source_root))
            except ValueError:
                pass
    for fallback in (
        Path("/data/Omen/AI_Projects/Harmos AI/harmos.db"),
        BACKEND_ROOT / "harmos.db",
    ):
        if fallback.is_file():
            return fallback.resolve(), f"fallback {fallback}"
    return None, "no database file found"


def database_is_held(path: Path) -> tuple[bool, str]:
    if not path.is_file():
        return False, "database absent"
    resolved = str(path.resolve())
    proc = Path("/proc")
    if not proc.is_dir():
        return _database_lock_probe(path)
    own_pid = os.getpid()
    try:
        for entry in proc.iterdir():
            if not entry.name.isdigit():
                continue
            pid = int(entry.name)
            if pid == own_pid:
                continue
            fd_dir = entry / "fd"
            try:
                for fd in fd_dir.iterdir():
                    try:
                        target = os.readlink(fd)
                    except OSError:
                        continue
                    if target == resolved:
                        return True, f"held by pid {pid}"
            except (PermissionError, FileNotFoundError):
                continue
    except OSError:
        return _database_lock_probe(path)
    return False, "not held"


def _database_lock_probe(path: Path) -> tuple[bool, str]:
    try:
        import sqlite3
    except ImportError:
        return False, "sqlite3 unavailable, probe skipped"
    try:
        conn = sqlite3.connect(str(path), timeout=0.2, isolation_level=None)
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("ROLLBACK")
            return False, "not held (lock probe)"
        finally:
            conn.close()
    except sqlite3.OperationalError as error:
        text = str(error).lower()
        if "locked" in text or "busy" in text:
            return True, f"held (lock probe): {error}"
        return False, f"lock probe inconclusive: {error}"
    except sqlite3.Error as error:
        return False, f"lock probe error: {error}"


def interpreter_looks_correct() -> bool:
    venv_path = (BACKEND_ROOT / ".venv").resolve()
    if not venv_path.exists():
        return True
    return Path(sys.prefix).resolve() == venv_path


# -------------------------------------------------------------------------------------
# Filesystem walking.
# --------------------------------------------------------------------------------------


def iter_python_files(root: Path) -> list[Path]:
    if not root.is_dir():
        raise FileNotFoundError(f"directory not found: {root}")
    errors: list[OSError] = []

    def onerror(error: OSError) -> None:
        errors.append(error)

    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, onerror=onerror):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name.endswith(".py"):
                files.append(Path(dirpath) / name)
    if errors:
        raise OSError(f"unreadable subdirectory under {root}: {errors[0]}")
    return sorted(files)


# -------------------------------------------------------------------------------------
# Detectors. Each is a pure function over in-memory data, so the self-test can exercise
# each one without touching the tree.
# --------------------------------------------------------------------------------------


def scan_text_for_tokens(text: str, source_label: str) -> list[tuple[str, int, str]]:
    hits: list[tuple[str, int, str]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for token in FORBIDDEN_LITERALS:
            if token in line:
                hits.append((source_label, line_no, token))
        if FORBIDDEN_REGEX.search(line):
            hits.append((source_label, line_no, "private_seed\\s*="))
    return hits


def scan_source_for_boundary(
    source_label: str, source: str
) -> list[tuple[str, int, str]]:
    try:
        tree = ast.parse(source, filename=source_label)
    except SyntaxError as error:
        raise SyntaxError(f"could not parse {source_label}: {error}") from error
    hits: list[tuple[str, int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.name
                if name == "packages" or name.startswith("packages."):
                    hits.append((source_label, node.lineno, f"import {name}"))
        elif isinstance(node, ast.ImportFrom):
            module = node.module
            if module is None:
                continue
            if module == "packages" or module.startswith("packages."):
                names = ", ".join(alias.name for alias in node.names)
                hits.append((source_label, node.lineno, f"from {module} import {names}"))
    return hits






# -------------------------------------------------------------------------------------
# Gates 1-6.
# --------------------------------------------------------------------------------------


def gate_compile() -> GateResult:
    start = time.monotonic()
    trees = [BACKEND_ROOT / name for name in SOURCE_TREES]
    missing = [str(tree) for tree in trees if not tree.is_dir()]
    if missing:
        return GateResult(
            "compile", STATUS_FAIL, time.monotonic() - start,
            f"missing tree(s): {', '.join(missing)}",
        )
    compiled = 0
    failures: list[str] = []
    for tree in trees:
        try:
            files = iter_python_files(tree)
        except OSError as error:
            failures.append(f"{tree}: {error}")
            continue
        for path in files:
            try:
                source = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as error:
                failures.append(f"{path}: read failed: {error}")
                continue
            try:
                compile(source, str(path), "exec")
                compiled += 1
            except SyntaxError as error:
                failures.append(f"{path}:{error.lineno}: {error.msg}")
    elapsed = time.monotonic() - start
    if failures:
        head = "; ".join(failures[:10])
        tail = "" if len(failures) <= 10 else f"; and {len(failures) - 10} more"
        return GateResult("compile", STATUS_FAIL, elapsed, head + tail)
    return GateResult("compile", STATUS_PASS, elapsed, f"{compiled} files compile")


def gate_ruff(env: dict[str, str], timeout: float) -> GateResult:
    start = time.monotonic()
    argv = [sys.executable, "-m", "ruff", "check", "--no-cache", *SOURCE_TREES]
    code, out, err, timed_out = run_child(argv, BACKEND_ROOT, env, timeout)
    elapsed = time.monotonic() - start
    if timed_out:
        return GateResult("ruff", STATUS_TIMEOUT, elapsed, f"exceeded {timeout:.0f}s")
    if code != 0:
        snippet = (out + err).strip().splitlines()[:3]
        return GateResult("ruff", STATUS_FAIL, elapsed, " | ".join(snippet) or f"exit {code}")
    return GateResult("ruff", STATUS_PASS, elapsed, "no findings")


def gate_tokens() -> GateResult:
    start = time.monotonic()
    root = BACKEND_ROOT / "src/harmos"
    if not root.is_dir():
        return GateResult("tokens", STATUS_FAIL, time.monotonic() - start,
                          f"missing tree: {root}")
    try:
        files = iter_python_files(root)
    except OSError as error:
        return GateResult("tokens", STATUS_FAIL, time.monotonic() - start, str(error))
    all_hits: list[tuple[str, int, str]] = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            all_hits.append((str(path), 0, f"unreadable: {error}"))
            continue
        all_hits.extend(scan_text_for_tokens(text, str(path)))
    elapsed = time.monotonic() - start
    if all_hits:
        rendered = "; ".join(f"{p}:{ln} {tok}" for p, ln, tok in all_hits[:8])
        extra = "" if len(all_hits) <= 8 else f"; and {len(all_hits) - 8} more"
        return GateResult("tokens", STATUS_FAIL, elapsed, rendered + extra)
    return GateResult("tokens", STATUS_PASS, elapsed, f"scanned {len(files)} files, 0 hits")


def gate_boundary() -> GateResult:
    start = time.monotonic()
    root = BACKEND_ROOT / "src/harmos"
    if not root.is_dir():
        return GateResult("boundary", STATUS_FAIL, time.monotonic() - start,
                          f"missing tree: {root}")
    try:
        files = iter_python_files(root)
    except OSError as error:
        return GateResult("boundary", STATUS_FAIL, time.monotonic() - start, str(error))
    all_hits: list[tuple[str, int, str]] = []
    parse_failures: list[str] = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            parse_failures.append(f"{path}: read failed: {error}")
            continue
        try:
            all_hits.extend(scan_source_for_boundary(str(path), text))
        except SyntaxError as error:
            parse_failures.append(str(error))
    elapsed = time.monotonic() - start
    if parse_failures or all_hits:
        pieces: list[str] = []
        if all_hits:
            pieces.append("; ".join(f"{p}:{ln} {detail}" for p, ln, detail in all_hits[:8]))
        if parse_failures:
            pieces.append("; ".join(parse_failures[:4]))
        return GateResult("boundary", STATUS_FAIL, elapsed, " | ".join(pieces))
    return GateResult("boundary", STATUS_PASS, elapsed,
                      f"parsed {len(files)} files, 0 packages imports")




def _forbidden_artifacts_present(root: Path) -> list[str]:
    """Return the removed artifact paths that exist under ``root``.

    Extracted so the self-test can plant a file in a scratch directory and prove
    the detector fires, without touching the real tree.
    """
    return [relative for relative in FORBIDDEN_ARTIFACTS if (root / relative).exists()]


def gate_artifacts() -> GateResult:
    """Tombstone: every artifact removed in Stage 5 must stay removed.

    The former gate pinned SHA-256 digests of a verification key and an SRS and
    returned STATUS_SKIP when either file was absent. Deleting the artifacts
    would therefore have turned a passing gate into a skipped one, and the suite
    treats SKIP as acceptable — a vacuous pass. Absence is now the pass
    condition and presence is the failure, so this gate cannot be satisfied by
    deleting its own subject.
    """
    start = time.monotonic()
    present = _forbidden_artifacts_present(BACKEND_ROOT)
    elapsed = time.monotonic() - start
    if present:
        return GateResult(
            "artifacts", STATUS_FAIL, elapsed,
            "removed artifact(s) reappeared: " + ", ".join(present),
        )
    return GateResult(
        "artifacts", STATUS_PASS, elapsed,
        f"{len(FORBIDDEN_ARTIFACTS)} removed artifact(s) confirmed absent",
    )


def _conservation_result(
    returncode: int, stdout: str, stderr: str, elapsed: float
) -> GateResult:
    """Turn a self-test subprocess outcome into a gate result.

    Extracted so the self-test can feed it a failing exit code and an empty
    harness and prove both are refused, without spawning a process.
    """
    if returncode != 0:
        tail = (stdout or stderr or "").strip().splitlines()
        snippet = " | ".join(tail[-6:]) if tail else f"exit {returncode}"
        return GateResult("conservation", STATUS_FAIL, elapsed, snippet)
    passed = sum(
        1 for line in (stdout or "").splitlines() if line.startswith("PASS ")
    )
    if passed == 0:
        return GateResult(
            "conservation", STATUS_FAIL, elapsed,
            "self-tests produced no PASS lines; the harness proved nothing",
        )
    return GateResult(
        "conservation", STATUS_PASS, elapsed,
        f"{passed} known-answer self-test(s) passed",
    )


def gate_conservation(env: dict[str, str], timeout: float) -> GateResult:
    """Run the conservation verifier's known-answer self-tests.

    This replaced a gate that read artifacts/manifest.json and asserted an EZKL
    engine, a BN254 curve and post_quantum=false. The manifest is gone, so that
    gate could only SKIP — and SKIP is treated as acceptable, which made it a
    vacuous pass. This gate runs the replacement surface's own self-tests, which
    exercise real ML-DSA-87 signatures and real SHA-512 Merkle paths, and it
    fails when any of them fails.
    """
    start = time.monotonic()
    # The self-tests need their four slots; the gate supplies them so the
    # gate does not depend on the caller's shell exporting production values.
    child_env = dict(env)
    child_env.update(SELFTEST_ENV)
    command = [sys.executable, "-m", "harmos.api.v1.verify"]
    try:
        completed = subprocess.run(
            command,
            cwd=str(BACKEND_ROOT),
            env=child_env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return GateResult(
            "conservation", STATUS_TIMEOUT, time.monotonic() - start,
            f"self-tests exceeded {timeout}s",
        )
    except OSError as error:
        return GateResult(
            "conservation", STATUS_FAIL, time.monotonic() - start,
            f"could not run the self-tests: {error}",
        )
    return _conservation_result(
        completed.returncode,
        completed.stdout or "",
        completed.stderr or "",
        time.monotonic() - start,
    )


# -------------------------------------------------------------------------------------
# Gate 7 and 8 — pytest.
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PytestRun:
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool


def run_child(
    argv: Sequence[str], cwd: Path, env: dict[str, str], timeout: float
) -> tuple[int, str, str, bool]:
    try:
        proc = subprocess.run(
            argv,
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout if isinstance(error.stdout, str) else (error.stdout or b"").decode("utf-8", "replace")
        stderr = error.stderr if isinstance(error.stderr, str) else (error.stderr or b"").decode("utf-8", "replace")
        return -1, stdout, stderr, True
    except (FileNotFoundError, PermissionError) as error:
        return -1, "", f"spawn failed: {error}", False
    return proc.returncode, proc.stdout or "", proc.stderr or "", False


_PYTEST_RESULT_RE = re.compile(
    r"^(?P<node>tests/[^\s:]+(?:::[^\s]+)+)\s+"
    r"(?P<status>PASSED|FAILED|SKIPPED|XFAIL|XPASS|ERROR)\b"
)
_PYTEST_COLLECTION_ERROR_RE = re.compile(r"^ERROR\s+(?P<node>tests/[^\s]+)")
_PYTEST_SUMMARY_LINE_RE = re.compile(
    r"\b\d+\s+(?:passed|failed|error|errors|skipped|deselected|warning|warnings)\b"
)


def parse_pytest_results(output: str) -> dict[str, str]:
    results: dict[str, str] = {}
    for line in output.splitlines():
        match = _PYTEST_RESULT_RE.match(line)
        if match:
            results[match.group("node")] = match.group("status")
    return results


def parse_pytest_collection_errors(output: str) -> list[str]:
    found: list[str] = []
    for line in output.splitlines():
        match = _PYTEST_COLLECTION_ERROR_RE.match(line)
        if match:
            found.append(match.group("node"))
    return found


def parse_pytest_summary(output: str) -> str:
    for line in reversed(output.splitlines()):
        stripped = line.strip()
        if not stripped:
            continue
        if _PYTEST_SUMMARY_LINE_RE.search(stripped):
            return stripped.strip("=").strip()
    return "no pytest summary line found"


def gate_epoch(env: dict[str, str], timeout: float) -> GateResult:
    start = time.monotonic()
    target = "tests/test_epoch_anchor.py"
    if not (BACKEND_ROOT / target).is_file():
        return GateResult("epoch", STATUS_FAIL, time.monotonic() - start,
                          f"target missing: {target}")
    argv = [sys.executable, "-m", "pytest", *PYTEST_BASE_ARGS, target]
    code, out, _err, timed_out = run_child(argv, BACKEND_ROOT, env, timeout)
    elapsed = time.monotonic() - start
    if timed_out:
        return GateResult("epoch", STATUS_TIMEOUT, elapsed, f"exceeded {timeout:.0f}s")
    summary = parse_pytest_summary(out)
    if code != 0:
        return GateResult("epoch", STATUS_FAIL, elapsed, f"pytest exit {code}; {summary}")
    return GateResult("epoch", STATUS_PASS, elapsed, summary)


def _reason_is_a_sentence(reason: str) -> bool:
    text = reason.strip()
    if len(text.split()) < 6:
        return False
    return text[-1] in ".!?"


def classify_suite(results: dict[str, str]) -> tuple[list[str], dict[str, str]]:
    problems: list[str] = []
    known_status: dict[str, str] = {}
    today = date.today()

    for node_id, (reason, review_by_text) in KNOWN_FAILURES.items():
        if not _reason_is_a_sentence(reason):
            problems.append(f"known failure reason is not a full sentence: {node_id}")
        try:
            review_by = date.fromisoformat(review_by_text)
        except ValueError:
            problems.append(
                f"known failure review date is not ISO: {node_id} -> {review_by_text!r}"
            )
            continue
        if review_by < today:
            problems.append(
                f"known failure review expired on {review_by_text}: {node_id}"
            )
        status = results.get(node_id)
        if status is None:
            known_status[node_id] = "not observed"
            problems.append(f"known failure was not observed in the suite: {node_id}")
            continue
        known_status[node_id] = status
        if status == "PASSED":
            problems.append(f"known failure is now passing, stale excuse: {node_id}")
        elif status not in ("FAILED", "ERROR"):
            problems.append(
                f"known failure reported unexpected status {status!r}: {node_id}"
            )

    for node_id, status in results.items():
        if node_id in KNOWN_FAILURES:
            continue
        if status in ("FAILED", "ERROR"):
            problems.append(f"unexpected failure: {node_id}")

    return problems, known_status


def gate_suite(env: dict[str, str], timeout: float) -> tuple[GateResult, dict[str, str]]:
    start = time.monotonic()
    argv = [sys.executable, "-m", "pytest", *PYTEST_BASE_ARGS, "tests"]
    _code, out, _err, timed_out = run_child(argv, BACKEND_ROOT, env, timeout)
    elapsed = time.monotonic() - start
    if timed_out:
        return (
            GateResult("suite", STATUS_TIMEOUT, elapsed, f"exceeded {timeout:.0f}s"),
            {},
        )

    results = parse_pytest_results(out)
    collection_errors = parse_pytest_collection_errors(out)
    problems, known_status = classify_suite(results)

    for node_id in collection_errors:
        if node_id in KNOWN_FAILURES:
            continue
        problems.append(f"collection error: {node_id}")

    summary = parse_pytest_summary(out)
    if problems:
        head = "; ".join(problems[:6])
        tail = "" if len(problems) <= 6 else f"; and {len(problems) - 6} more"
        return GateResult("suite", STATUS_FAIL, elapsed, head + tail), known_status

    passed = sum(1 for status in results.values() if status == "PASSED")
    known_failed = sum(
        1 for node_id, status in results.items()
        if node_id in KNOWN_FAILURES and status in ("FAILED", "ERROR")
    )
    detail = (
        f"{passed} passed, {known_failed} known-failure(s) as expected; {summary}"
    )
    return GateResult("suite", STATUS_PASS, elapsed, detail), known_status


# -------------------------------------------------------------------------------------
# Running and reporting.
# --------------------------------------------------------------------------------------


def print_gate_names() -> None:
    for name in GATE_ORDER:
        print(name)


def run_gates(
    args: argparse.Namespace, env: dict[str, str]
) -> tuple[list[GateResult], dict[str, str]]:
    results: list[GateResult] = []
    known_status: dict[str, str] = {}

    for name in GATE_ORDER:
        if args.fail_fast and any(
            result.status in (STATUS_FAIL, STATUS_TIMEOUT) for result in results
        ):
            results.append(
                GateResult(name, STATUS_SKIP, 0.0, "skipped due to --fail-fast")
            )
            continue

        if name == "compile":
            result = gate_compile()
        elif name == "ruff":
            result = gate_ruff(env, args.timeout)
        elif name == "tokens":
            result = gate_tokens()
        elif name == "boundary":
            result = gate_boundary()
        elif name == "artifacts":
            result = gate_artifacts()
        elif name == "conservation":
            result = gate_conservation(env, args.timeout)
        elif name == "epoch":
            result = gate_epoch(env, args.timeout)
        elif name == "suite":
            result, observed = gate_suite(env, args.timeout)
            known_status.update(observed)
        else:
            raise RuntimeError(f"unknown gate: {name}")

        results.append(result)

        if result.status not in (STATUS_PASS, STATUS_SKIP):
            # Show the child's own tail so a reader has something to act on, even
            # though the summary line above is what the exit code rests on.
            if not args.quiet:
                snippet = result.detail.strip()
                if snippet:
                    print(f"  [{name}] {snippet}", file=sys.stderr)

    return results, known_status


def format_table(results: Sequence[GateResult]) -> list[str]:
    if not results:
        return ["(no gates ran)"]
    name_width = max(max(len(r.name) for r in results), 8)
    rows = [
        f"{'gate':<{name_width}}  {'status':<8}  {'seconds':>9}  detail",
        "-" * (name_width + 8 + 9 + 2 + 40),
    ]
    for result in results:
        detail = result.detail.replace("\n", " ").replace("\r", " ").strip()
        if len(detail) > 110:
            detail = detail[:107] + "..."
        rows.append(
            f"{result.name:<{name_width}}  {result.status:<8}  "
            f"{result.seconds:>8.2f}s  {detail}"
        )
    return rows


def print_known_failures(known_status: dict[str, str]) -> None:
    print()
    print("KNOWN FAILURES (unfixed)")
    print("-" * 60)
    if not KNOWN_FAILURES:
        print("  (none)")
        return
    for node_id, (reason, review_by) in KNOWN_FAILURES.items():
        status = known_status.get(node_id, "not observed this run")
        print(f"  {node_id}")
        print(f"    status:    {status}")
        print(f"    reason:    {reason}")
        print(f"    review by: {review_by}")


def print_environment_error(json_mode: bool, message: str) -> int:
    if json_mode:
        json.dump(
            {"exit_code": EXIT_ENV, "environment_error": message},
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
        sys.stdout.flush()
    else:
        print(f"ERROR: {message}", file=sys.stderr)
        print("exit: 3", file=sys.stderr)
    return EXIT_ENV


def emit_json(
    results: Sequence[GateResult],
    known_status: dict[str, str],
    exit_code: int,
    env_path: Path,
    env_key_count: int,
    database_path: Path | None,
    database_reason: str,
) -> None:
    payload: dict[str, Any] = {
        "backend_root": str(BACKEND_ROOT),
        "python": sys.executable,
        "env_file": str(env_path),
        "env_keys_loaded": env_key_count,
        "database": {
            "path": None if database_path is None else str(database_path),
            "reason": database_reason,
        },
        "gates": [
            {
                "name": r.name,
                "status": r.status,
                "seconds": round(r.seconds, 3),
                "detail": r.detail,
            }
            for r in results
        ],
        "known_failures": [
            {
                "node_id": node_id,
                "reason": reason,
                "review_by": review_by,
                "observed": known_status.get(node_id, "not observed"),
            }
            for node_id, (reason, review_by) in KNOWN_FAILURES.items()
        ],
        "exit_code": exit_code,
    }
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")
    sys.stdout.flush()


# -------------------------------------------------------------------------------------
# Self-test.
# --------------------------------------------------------------------------------------


def run_self_test() -> int:
    print("verify_all.py self-test")
    print("-----------------------")
    failures = 0

    token_hits = scan_text_for_tokens(
        "x = 'harmos_sovereign_master_seed'\n", "<memory>"
    )
    if token_hits:
        print(f"PASS  token detector fired: {token_hits[0][2]} at line {token_hits[0][1]}")
    else:
        print("FAIL  token detector did not fire on a known-bad string")
        failures += 1

    try:
        boundary_hits = scan_source_for_boundary(
            "<memory>", "from packages.crypto_core import signer\n"
        )
    except SyntaxError as error:
        boundary_hits = []
        print(f"FAIL  boundary detector raised: {error}")
        failures += 1
    if boundary_hits:
        print(f"PASS  boundary detector fired: {boundary_hits[0][2]}")
    elif not failures:
        print("FAIL  boundary detector did not fire on 'from packages...'")
        failures += 1

    with tempfile.TemporaryDirectory() as scratch:
        planted = Path(scratch) / FORBIDDEN_ARTIFACTS[0]
        planted.parent.mkdir(parents=True, exist_ok=True)
        planted.write_bytes(b"planted")
        found = _forbidden_artifacts_present(Path(scratch))
    if found:
        print(f"PASS  artifacts tombstone fired: {found[0]}")
    else:
        print("FAIL  artifacts tombstone did not fire on a planted artifact")
        failures += 1

    failed_run = _conservation_result(1, "", "boom", 0.0)
    empty_run = _conservation_result(0, "", "", 0.0)
    good_run = _conservation_result(0, "PASS a: ok\nPASS b: ok\n", "", 0.0)
    if (
        failed_run.status == STATUS_FAIL
        and empty_run.status == STATUS_FAIL
        and good_run.status == STATUS_PASS
    ):
        print("PASS  conservation detector fires on failure and on an empty harness")
    else:
        print("FAIL  conservation detector did not distinguish outcomes")
        failures += 1

    print("-----------------------")
    if failures:
        print(f"self-test FAILED: {failures} detector(s) did not fire")
        return EXIT_GATE
    print("self-test PASSED: every detector fired")
    return EXIT_OK


# -------------------------------------------------------------------------------------
# Main.
# --------------------------------------------------------------------------------------


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="verify_all.py",
        description=(
            "Run every HARMOS backend gate, report all of them, and exit non-zero "
            "when any of them is unhappy."
        ),
    )
    parser.add_argument(
        "--env-file",
        default=str(DEFAULT_ENV_FILE),
        help="Path to KEY=VALUE env file (default: %(default)s)",
    )
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Stop after the first failing gate",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit one machine-readable JSON object instead of human output",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Prove each detector can fire without touching the tree",
    )
    parser.add_argument(
        "--list-gates",
        action="store_true",
        help="Print the eight gate names and exit",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Suppress child-output echo; the summary is still printed",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="Per-gate timeout in seconds (default: %(default)s)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str]) -> int:
    args = parse_args(argv)

    if args.self_test:
        return run_self_test()
    if args.list_gates:
        print_gate_names()
        return EXIT_OK

    env_path = Path(args.env_file)
    try:
        env_overrides = parse_env_file(env_path)
    except EnvironmentError_ as error:
        return print_environment_error(args.json, str(error))

    if not BACKEND_ROOT.is_dir():
        return print_environment_error(
            args.json, f"backend root is not a directory: {BACKEND_ROOT}"
        )

    if not interpreter_looks_correct():
        return print_environment_error(
            args.json,
            f"interpreter does not match {BACKEND_ROOT / '.venv'} "
            f"(sys.prefix={sys.prefix!r}, sys.executable={sys.executable!r})",
        )

    database_path, database_reason = find_database_path()
    if database_path is not None:
        held, held_reason = database_is_held(database_path)
        if held:
            return print_environment_error(
                args.json,
                f"database is held: {database_path} ({held_reason}); "
                f"stop the gateway or point the gate at a scratch database",
            )
        database_reason = held_reason

    env = {**os.environ, **env_overrides}

    if not args.json:
        print("verify_all.py")
        print(f"  backend root: {BACKEND_ROOT}")
        print(f"  python:       {sys.executable}")
        print(f"  env file:     {env_path} ({len(env_overrides)} keys)")
        if database_path is not None:
            print(f"  database:     {database_path} ({database_reason})")
        else:
            print("  database:     <?> (no default database found)")
        print()

    results, known_status = run_gates(args, env)

    exit_code = EXIT_OK
    for result in results:
        if result.status in (STATUS_FAIL, STATUS_TIMEOUT):
            exit_code = EXIT_GATE
            break

    if args.json:
        emit_json(
            results, known_status, exit_code, env_path, len(env_overrides),
            database_path, database_reason,
        )
        return exit_code

    print("gate summary")
    print("-" * 78)
    for line in format_table(results):
        print(line)
    print("-" * 78)
    print_known_failures(known_status)
    print()
    if exit_code == EXIT_OK:
        print("exit: 0 — all gates green")
    else:
        failed_names = [
            r.name for r in results if r.status in (STATUS_FAIL, STATUS_TIMEOUT)
        ]
        print(f"exit: {exit_code} — failed: {', '.join(failed_names)}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
