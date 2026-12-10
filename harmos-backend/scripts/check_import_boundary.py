#!/usr/bin/env python3
"""Import-boundary gate: the deleted research package must never return.

Why this gate exists
--------------------
Harmos keeps exactly one crypto doctrine, under ``src/harmos/lib/``. The former
research package at ``<monorepo>/packages/crypto_core`` was a second, weaker
implementation of it: a Merkle tree that duplicated the odd leaf (the
CVE-2012-2459 shape) with no domain separation, v1 receipts, a key vault with
seeds hard-coded in source that could never be constructed, a fabricated SGX
quote stamped ``VERIFIED``, and zkML provers on BN254/KZG/Poseidon, all
sub-post-quantum. It was deleted by founder ruling:

    ADR      docs/adr/ADR-2026-11-17-crypto-core-deletion.md
    tag      archive/crypto_core-final   (annotated)
    backup   offline ``git bundle``

Drift between two crypto implementations already produced three duplicate-Merkle
defects. This gate makes the deletion permanent: the directory cannot reappear
and no code may name it.

Invariants
----------
A. ABSENCE      ``<monorepo>/packages/crypto_core`` does not exist as a directory,
                a file or a symlink. A dangling symlink is a violation: both
                ``exists()`` and ``is_symlink()`` are checked.
B. NO REFERENCE No ``.py`` file under ``src/``, ``scripts/`` or ``tests/``
                (recursive, ``__pycache__`` excluded) imports or textually
                mentions the package, in any of the forms listed in PATTERNS.
C. LIVENESS     Before anything is reported, the detector proves itself alive on
                every run, with no flag to skip it: every planted attack form
                must be detected, every innocent near-miss must stay clean, and
                line numbering is checked against LF, CRLF and bare-CR plants. A
                missed plant is a malfunction, never a clean result.

Exit codes
----------
    0   All invariants hold, self-check passed, allowlist valid.
    1   Violation(s): the package exists, or a forbidden reference was found.
        Every violation is printed to stdout as ``path:line: matched-text``,
        sorted by (path, line); none are dropped after the first.
    2   Gate malfunction: a self-check plant was missed, an innocent sample was
        flagged, a scan root is missing, an allowlist entry is malformed or
        stale, a scanned file is unreadable or not valid UTF-8, a directory
        cannot be certified, or the arguments are invalid. Messages go to
        stderr. An unreadable file is never a clean file. When a malfunction
        and a violation occur together, 2 wins: a gate that cannot vouch for
        itself cannot vouch for a verdict.

No environment variable, config file or flag can downgrade an invariant or skip
the self-check. The only flag is ``--quiet``, which suppresses the success
summary; violations and malfunctions always print.

Allowlist doctrine
------------------
ALLOWLIST holds exact relative paths (POSIX separators, relative to the backend
root), each with a reason. No wildcards, no directory entries, no prefix
matching. Entries are validated on every run: a malformed entry, an entry
outside the scan roots, or an entry whose file no longer exists (stale) is exit
2, because a stale exception is a re-entry hole. Allowlisted files are exempt
from Invariant B only. Adding an entry is a reviewed change, held to the same
standard as ``tests/security_boundary_ledger.json``: a reason is mandatory, the list
stays minimal, and it only shrinks without explicit sign-off.

Scope and limits
----------------
The detector is a deliberate, conservative textual gate, not a Python parser.
Besides the structured import forms it carries a catch-all on the bare name, so
comments, docstrings and path strings that mention the package also fail: that
is what "textually reference" means here. Matching is case-insensitive because
imports resolve case-insensitively on macOS and Windows filesystems. Names
assembled at runtime from fragments are out of scope and are the job of code
review.

Public API: ``scan_text`` (used by ``scripts/verify_all.py``) and ``main``.
Importing this module has no side effects; everything runs under ``main()``.

Run
---
    python scripts/check_import_boundary.py [--quiet]
    pytest tests/test_import_boundary_gate.py
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

EXIT_OK = 0
EXIT_VIOLATION = 1
EXIT_MALFUNCTION = 2

# --------------------------------------------------------------------------
# Paths. Read at call time by main(), so tests can point them at a fake tree.
# --------------------------------------------------------------------------
BACKEND_ROOT: Path = Path(__file__).resolve().parents[1]
MONOREPO_ROOT: Path = BACKEND_ROOT.parent
FORBIDDEN_DIR: Path = MONOREPO_ROOT / "packages" / "crypto_core"
SCAN_ROOTS: tuple[str, ...] = ("src", "scripts", "tests")

# Exact relative paths only. Each entry is (path, reason).
ALLOWLIST: tuple[tuple[str, str], ...] = (
    (
        "scripts/check_import_boundary.py",
        "the gate itself names the package to forbid it",
    ),
    (
        "scripts/verify_all.py",
        "boundary self-check plants a forbidden import",
    ),
    (
        "tests/test_no_simulated_pq.py",
        "regression asserts the package stays gone",
    ),
)

# --------------------------------------------------------------------------
# Detection patterns. Compiled once. Case-insensitive on purpose (see docstring).
# --------------------------------------------------------------------------

# from-import naming the package: bare ("from crypto_core import x",
# "from crypto_core.merkle import y"), dotted ("from packages.crypto_core ..."),
# spaced dots ("from packages . crypto_core ..."), and relative smuggling with
# any number of leading dots ("from ..packages.crypto_core import x").
_RE_FROM_IMPORT = re.compile(
    r"\bfrom[\s.]+(?:packages\s*\.\s*)?crypto_core\b",
    re.IGNORECASE,
)

# import statement naming the package, including aliases, comma lists and
# statements chained after a semicolon: "import crypto_core", "import crypto_core
# as cc", "import packages.crypto_core", "import os, crypto_core". Also catches
# member imports of the form "from packages import crypto_core".
_RE_IMPORT_STATEMENT = re.compile(
    r"\bimport\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*(?:packages\s*\.\s*)?crypto_core\b",
    re.IGNORECASE,
)

# dynamic import of the package by string: __import__("packages.crypto_core"),
# __import__('crypto_core'), importlib.import_module("packages.crypto_core"),
# import_module('crypto_core'), keyword form name='...', string prefixes and
# triple quotes.
_RE_DYNAMIC_IMPORT = re.compile(
    r"""\b(?:__import__|import_module)\s*\(\s*(?:name\s*=\s*)?[rbuf]*["']{1,3}"""
    r"""[\s.]*(?:packages\s*\.\s*)?crypto_core\b""",
    re.IGNORECASE,
)

# attribute reach-through: any dotted "packages.crypto_core" occurrence in code,
# including spaced dots ("packages . crypto_core").
_RE_DOTTED_REFERENCE = re.compile(
    r"\bpackages\s*\.\s*crypto_core\b",
    re.IGNORECASE,
)

# catch-all: the bare package name as a whole word anywhere (strings, comments,
# paths, aliases, parenthesised member lists). "crypto_core_helpers" and
# "my_crypto_core_x" are different words and do not match.
_RE_BARE_NAME = re.compile(
    r"\bcrypto_core\b",
    re.IGNORECASE,
)

PATTERNS: tuple[re.Pattern[str], ...] = (
    _RE_FROM_IMPORT,
    _RE_IMPORT_STATEMENT,
    _RE_DYNAMIC_IMPORT,
    _RE_DOTTED_REFERENCE,
    _RE_BARE_NAME,
)

# Any line terminator Python's tokenizer recognises: CRLF, bare CR, bare LF.
_RE_LINE_BREAK = re.compile(r"\r\n|\r|\n")

# Characters that would turn an allowlist entry into a glob.
_GLOB_CHARS = frozenset("*?[]")

# --------------------------------------------------------------------------
# Liveness plants (Invariant C).
# --------------------------------------------------------------------------
ATTACK_SAMPLES: tuple[tuple[str, str], ...] = (
    ("import-bare", "import crypto_core\n"),
    ("import-as-alias", "import crypto_core as cc\n"),
    ("from-bare", "from crypto_core import x\n"),
    ("from-submodule", "from crypto_core.merkle import y\n"),
    ("import-packages-dotted", "import packages.crypto_core\n"),
    ("from-packages-dotted", "from packages.crypto_core import signer\n"),
    ("from-packages-spaced-dots", "from packages . crypto_core import merkle\n"),
    ("dunder-import-dotted", '__import__("packages.crypto_core")\n'),
    ("dunder-import-bare", "__import__('crypto_core')\n"),
    ("import-module-dotted", 'importlib.import_module("packages.crypto_core")\n'),
    ("import-module-bare", "import_module('crypto_core')\n"),
    ("attribute-reach-through", "handle = packages.crypto_core.signer\n"),
    ("relative-one-dot", "from .packages.crypto_core import x\n"),
    ("relative-two-dots", "from ..packages.crypto_core import x\n"),
    ("relative-three-dots", "from ...packages.crypto_core import x\n"),
    ("import-comma-list", "import os, crypto_core\n"),
    ("from-packages-member", "from packages import crypto_core\n"),
    ("semicolon-chained", "x = 1; import crypto_core\n"),
    ("case-variant", "import Crypto_Core\n"),
)

INNOCENT_SAMPLES: tuple[tuple[str, str], ...] = (
    ("suffix-word-import", "import crypto_core_helpers\n"),
    ("suffix-word-from", "from crypto_core_x import y\n"),
    ("production-import", "from harmos.lib import merkle\n"),
    ("production-member-import", "from harmos.lib.merkle import MerkleTree\n"),
    ("prefixed-identifier", "value = my_crypto_core_setting\n"),
    ("other-package", "from packages import other_package\n"),
)

# (text, expected 1-based line of the single violation)
LINE_PLANTS: tuple[tuple[str, int], ...] = (
    ("x = 1\ny = 2\nimport crypto_core\n", 3),
    ("x = 1\r\ny = 2\r\nimport crypto_core\r\n", 3),
    ("x = 1\ry = 2\rimport crypto_core\r", 3),
    ("x = 1\r\ny = 2\nz = 3\rimport crypto_core\n", 4),
)


@dataclass(frozen=True, order=True)
class Violation:
    """One forbidden finding. ``line`` is 0 for whole-path violations."""

    path: str
    line: int
    text: str

    def render(self) -> str:
        return f"{self.path}:{self.line}: {self.text}"


class _UsageError(Exception):
    """Raised by the argument parser instead of exiting the process."""


class _GateArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


# --------------------------------------------------------------------------
# Detection
# --------------------------------------------------------------------------
def scan_text(text: str) -> list[re.Match[str]]:
    """Return the forbidden-reference matches in ``text``, ordered by position.

    Overlapping candidates from different patterns are resolved leftmost-first,
    longest-first, so one occurrence yields one match. An empty list means the
    text is clean. Pure function: no I/O, no state.
    """
    candidates: list[re.Match[str]] = []
    for pattern in PATTERNS:
        candidates.extend(pattern.finditer(text))
    candidates.sort(key=lambda match: (match.start(), -match.end()))
    accepted: list[re.Match[str]] = []
    frontier = 0
    for match in candidates:
        if match.start() >= frontier:
            accepted.append(match)
            frontier = match.end()
    return accepted


def _line_number(text: str, offset: int) -> int:
    """1-based line of ``offset``, counting CRLF, bare CR and bare LF once each."""
    return len(_RE_LINE_BREAK.findall(text, 0, offset)) + 1


def _display(matched: str) -> str:
    flat = " ".join(matched.split())
    return flat if len(flat) <= 120 else flat[:117] + "..."


def _relative(path: Path, base: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.as_posix()


def _find_violations(text: str, rel_path: str) -> list[Violation]:
    return [
        Violation(rel_path, _line_number(text, match.start()), _display(match.group(0)))
        for match in scan_text(text)
    ]


# --------------------------------------------------------------------------
# Invariant C: liveness
# --------------------------------------------------------------------------
def _self_check() -> list[str]:
    """Prove the detector is alive. Returns failure messages; empty means alive."""
    failures: list[str] = []
    if not ATTACK_SAMPLES or not INNOCENT_SAMPLES or not LINE_PLANTS:
        failures.append("self-check plant tables are empty; refusing a vacuous pass")
    if not PATTERNS:
        failures.append("pattern table is empty; refusing a vacuous pass")
    for label, sample in ATTACK_SAMPLES:
        if not scan_text(sample):
            failures.append(f"self-check: attack form '{label}' was not detected: {sample!r}")
    for label, sample in INNOCENT_SAMPLES:
        hits = scan_text(sample)
        if hits:
            failures.append(
                f"self-check: innocent sample '{label}' was flagged "
                f"({hits[0].group(0)!r}): {sample!r}"
            )
    for text, expected_line in LINE_PLANTS:
        lines = [violation.line for violation in _find_violations(text, "<self-check>")]
        if lines != [expected_line]:
            failures.append(
                f"self-check: line numbering wrong for {text!r}: "
                f"expected [{expected_line}], got {lines}"
            )
    return failures


# --------------------------------------------------------------------------
# Allowlist validation
# --------------------------------------------------------------------------
def _validate_allowlist(
    entries: Sequence[tuple[str, str]],
    backend_root: Path,
    scan_roots: Sequence[str],
) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    for rel, reason in entries:
        label = f"allowlist entry {rel!r}"
        if not isinstance(reason, str) or not reason.strip():
            problems.append(f"{label}: missing reason")
        if not isinstance(rel, str) or not rel:
            problems.append("allowlist entry with empty or non-string path")
            continue
        if rel in seen:
            problems.append(f"{label}: duplicate entry")
            continue
        seen.add(rel)
        parts = rel.split("/")
        structural: str | None = None
        if any(char in _GLOB_CHARS for char in rel):
            structural = "glob characters are not allowed (exact paths only)"
        elif "\\" in rel or rel.startswith("/") or rel.endswith("/"):
            structural = "must be a relative POSIX file path"
        elif any(part in ("", ".", "..") for part in parts):
            structural = "path segments must be plain names"
        elif not rel.endswith(".py"):
            structural = "must name a .py file, not a directory or pattern"
        elif parts[0] not in scan_roots:
            structural = "lies outside the scan roots, so it exempts nothing"
        if structural is not None:
            problems.append(f"{label}: {structural}")
            continue
        if not (backend_root / rel).is_file():
            problems.append(f"{label}: stale entry, file does not exist (re-entry hole)")
    return problems


# --------------------------------------------------------------------------
# Invariant B: tree scan
# --------------------------------------------------------------------------
def _collect_python_files(root: Path, base: Path) -> tuple[list[Path], list[str]]:
    """Walk ``root`` without following directory symlinks; return (files, problems)."""
    files: list[Path] = []
    problems: list[str] = []
    pending: list[Path] = [root]
    while pending:
        directory = pending.pop()
        try:
            entries = sorted(directory.iterdir(), key=lambda entry: entry.name)
        except OSError as exc:
            problems.append(f"cannot list directory {_relative(directory, base)}: {exc}")
            continue
        for entry in entries:
            if entry.name == "__pycache__":
                continue
            if entry.is_dir():
                if entry.is_symlink():
                    problems.append(
                        f"symlinked directory is not scanned, so it cannot be certified: "
                        f"{_relative(entry, base)}"
                    )
                else:
                    pending.append(entry)
            elif entry.suffix == ".py":
                files.append(entry)
    return files, problems


def _scan_tree(
    backend_root: Path,
    scan_roots: Sequence[str],
    allowed: frozenset[str],
) -> tuple[list[Violation], list[str], int, int]:
    """Scan every Python file under the roots.

    Returns (violations, malfunctions, files_scanned, files_allowlisted).
    """
    violations: list[Violation] = []
    malfunctions: list[str] = []
    collected: list[Path] = []
    for root_name in scan_roots:
        root = backend_root / root_name
        if root.is_symlink() or not root.is_dir():
            malfunctions.append(f"scan root missing or not a real directory: {root_name}/")
            continue
        files, problems = _collect_python_files(root, backend_root)
        collected.extend(files)
        malfunctions.extend(problems)

    scanned = 0
    skipped = 0
    for path in sorted(collected, key=lambda item: _relative(item, backend_root)):
        rel = _relative(path, backend_root)
        if rel in allowed:
            skipped += 1
            continue
        if not path.is_file():
            malfunctions.append(
                f"not a readable regular file (dangling symlink, FIFO or device): {rel}"
            )
            continue
        try:
            text = path.read_bytes().decode("utf-8")  # strict: no replacement characters
        except OSError as exc:
            malfunctions.append(f"unreadable file {rel}: {exc}")
            continue
        except UnicodeDecodeError as exc:
            malfunctions.append(f"file is not valid UTF-8, cannot be certified: {rel}: {exc}")
            continue
        scanned += 1
        violations.extend(_find_violations(text, rel))
    return violations, malfunctions, scanned, skipped


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------
def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = _GateArgumentParser(
        prog="check_import_boundary.py",
        description="Fail if the deleted research package exists or is referenced.",
        add_help=False,
        allow_abbrev=False,
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="suppress the success summary (violations and malfunctions always print)",
    )
    return parser.parse_args(list(argv))


def _emit_malfunctions(messages: Sequence[str]) -> None:
    for message in messages:
        print(f"GATE MALFUNCTION: {message}", file=sys.stderr)
    print(
        "import boundary gate: MALFUNCTION - the result cannot be trusted",
        file=sys.stderr,
    )


def _run(argv: Sequence[str]) -> int:
    options = _parse_args(argv)

    # Invariant C first: nothing is reported by a detector that is not alive.
    failures = _self_check()
    if failures:
        _emit_malfunctions(failures)
        return EXIT_MALFUNCTION

    backend_root = BACKEND_ROOT
    malfunctions: list[str] = []
    violations: list[Violation] = []

    malfunctions.extend(_validate_allowlist(ALLOWLIST, backend_root, SCAN_ROOTS))
    allowed = frozenset(path for path, _reason in ALLOWLIST)

    # Invariant A: absence. exists() misses a dangling symlink, so check both.
    if FORBIDDEN_DIR.exists() or FORBIDDEN_DIR.is_symlink():
        violations.append(
            Violation(
                _relative(FORBIDDEN_DIR, MONOREPO_ROOT),
                0,
                "forbidden package path exists (directory, file or symlink)",
            )
        )

    # Invariant B: no reference.
    found, problems, scanned, skipped = _scan_tree(backend_root, SCAN_ROOTS, allowed)
    violations.extend(found)
    malfunctions.extend(problems)

    violations.sort()
    for violation in violations:
        print(violation.render())

    if malfunctions:
        _emit_malfunctions(sorted(set(malfunctions)))
        return EXIT_MALFUNCTION
    if violations:
        print(
            f"import boundary gate: FAILED - {len(violations)} violation(s)",
            file=sys.stderr,
        )
        return EXIT_VIOLATION
    if not options.quiet:
        print(
            f"import boundary gate: OK - {scanned} files scanned, "
            f"{skipped} allowlisted, self-check passed"
        )
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    """Run the gate and return the exit code. Never calls ``sys.exit``."""
    try:
        return _run(sys.argv[1:] if argv is None else list(argv))
    except _UsageError as exc:
        print(f"GATE MALFUNCTION: usage error: {exc}", file=sys.stderr)
        return EXIT_MALFUNCTION
    except Exception as exc:  # noqa: BLE001 - a gate must fail closed on anything unexpected
        print(
            f"GATE MALFUNCTION: unexpected {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return EXIT_MALFUNCTION


if __name__ == "__main__":
    sys.exit(main())
