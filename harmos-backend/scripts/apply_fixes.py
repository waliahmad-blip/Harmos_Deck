#!/usr/bin/env python3
"""
HARMOS apply_fixes.py — hardened batch FIND/REPLACE engine.
Ledger D24, D29, D30. Addresses Red-Team targets 1.x and 8.x.

INVARIANTS ENFORCED:
  1. Content-anchored: replace anchors match exactly once.
  2. Bottom-up execution: offset preservation within files.
  3. Batch transactionality: syntax errors trigger rollback to pre-batch state.
  4. Preserves line endings (CRLF / LF intact).
  5. Exclusive file creation (refuses overwriting existing files).
  6. Denylist for import-time/execution configs (conftest.py, sitecustomize, etc.).
  7. Review Card computed via disk diff + SHA256, never echoing payload blindly.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parents[0]

# Prohibited execution / injection entry points for scripted creation (RT 8.2)
BLOCKED_CREATE_FILENAMES = {
    "conftest.py", "sitecustomize.py", "usercustomize.py", "pytest.ini",
    "pyproject.toml", "setup.cfg", "setup.py", "tox.ini", ".env", ".bashrc",
}

FORBIDDEN_TOKENS = (
    "04mldsa_", "04pqc_", "mldsa87_", "ML_DSA_87_SK::", "ML_DSA_87_PK::",
    "ML_DSA_87_STATIC_VERIFY::", "MLDSA87_PUBKEY::", "MLDSA87_SLASH_KERNEL::",
    "ML-DSA-87:PUBLIC:", "GENESIS_PQC:", "harmos_sovereign_master_seed",
)


def die(msg: str, code: int = 1) -> None:
    print(f"ABORT: {msg}")
    sys.exit(code)


def _adapt(text: str, newline: str) -> str:
    """Callers always write \n; the target file may use \r\n."""
    unified = text.replace("\r\n", "\n")
    return unified if newline == "\n" else unified.replace("\n", newline)


def read_file_raw(p: Path) -> tuple[str, str]:
    with open(p, "r", encoding="utf-8", newline="") as f:
        content = f.read()
    newline = "\r\n" if "\r\n" in content else "\n"
    return content, newline


def write_file_raw(p: Path, content: str, newline: str) -> None:
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(content)


def file_sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()[:16]


def safe_target(rel: str) -> Path:
    p = (BACKEND_ROOT / rel).resolve()
    if BACKEND_ROOT not in p.parents and p != BACKEND_ROOT:
        die(f"Path escape detected: {rel}")
    return p


def load_fixes(path: Path) -> list[dict]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        die(f"Failed to parse fixes JSON: {e}")

    fixes = raw.get("fixes") if isinstance(raw, dict) else raw
    if not isinstance(fixes, list) or not fixes:
        die("Fixes payload must contain a non-empty 'fixes' list.")

    seen_ids: set[str] = set()
    for f in fixes:
        fid = f.get("id")
        if not fid or fid in seen_ids:
            die(f"Missing or duplicate fix ID: {fid}")
        seen_ids.add(fid)

        ftype = f.get("type")
        if ftype not in ("replace", "create"):
            die(f"Fix {fid}: type must be 'replace' or 'create'")

        rel_path = f.get("file", "")
        if not rel_path:
            die(f"Fix {fid}: missing 'file' property")

        target_name = Path(rel_path).name.lower()
        if ftype == "create" and target_name in BLOCKED_CREATE_FILENAMES:
            die(f"Fix {fid}: Refusing to create execution-hook file: {target_name}")

        blob = f.get("replace", "") + f.get("content", "")
        for tok in FORBIDDEN_TOKENS:
            if tok in blob:
                die(f"Fix {fid}: Forbidden token detected in code payload: {tok!r}")

    return fixes


def check_replace(fix: dict) -> tuple[bool, int | None, str]:
    p = safe_target(fix["file"])
    if not p.exists():
        return False, None, "File does not exist"
    text, newline = read_file_raw(p)
    find_str = _adapt(fix.get("find", ""), newline)
    if not find_str:
        return False, None, "Empty 'find' string"
    count = text.count(find_str)
    if count != 1:
        return False, None, f"Anchor count is {count} (required: exactly 1)"
    return True, text.find(find_str), "ok"


def run(mode: str, fixes_path: Path) -> None:
    fixes = load_fixes(fixes_path)
    print(f"=== apply_fixes [{mode}] — {len(fixes)} fixes ===")

    plan: dict[str, list[tuple[int, dict]]] = {}
    failures = 0

    for fix in fixes:
        fid, ftype = fix["id"], fix["type"]
        rel = fix["file"]
        p = safe_target(rel)

        if ftype == "create":
            if p.exists():
                print(f"  [FAIL] {fid}: Target file already exists: {rel}")
                failures += 1
            else:
                lines = len(fix.get("content", "").splitlines())
                print(f"  [ OK ] {fid}: create {rel} ({lines} lines)")
            continue

        ok, pos, msg = check_replace(fix)
        if ok and pos is not None:
            plan.setdefault(rel, []).append((pos, fix))
            print(f"  [ OK ] {fid}: {rel} @char {pos}")
        else:
            failures += 1
            print(f"  [FAIL] {fid}: {rel} — {msg}")

    # Guard against overlapping spans within same file
    for rel, items in plan.items():
        sorted_spans = sorted(items, key=lambda x: x[0])
        for i in range(len(sorted_spans) - 1):
            pos_a, fix_a = sorted_spans[i]
            pos_b, _ = sorted_spans[i + 1]
            len_a = len(fix_a.get("find", ""))
            if pos_a + len_a > pos_b:
                print(f"  [FAIL] Overlapping spans in {rel} (positions {pos_a} and {pos_b})")
                failures += 1

    if failures:
        die(f"{failures} verification error(s). No files written.")

    if mode == "check":
        print("CHECK COMPLETE: All anchors verified. Ready for --apply.")
        return

    # APPLY PHASE: Backup directory outside repository tracking
    run_id = time.strftime("%Y%m%d-%H%M%S")
    # Backups go outside the repository. Writing them under the project root
    # made the folder regenerate itself on every apply (ledger D107, F40).
    backup_root = Path(
        os.environ.get("HARMOS_FIX_BACKUP_DIR", str(Path.home() / "harmos-fix-backups"))
    )
    bdir = backup_root / run_id
    bdir.mkdir(parents=True, exist_ok=True)

    applied_files: list[Path] = []
    created_files: list[Path] = []

    try:
        # Perform replacements bottom-up per file
        for rel, items in plan.items():
            p = safe_target(rel)
            shutil.copy2(p, bdir / p.name)
            content, newline = read_file_raw(p)

            for pos, fix in sorted(items, key=lambda t: -t[0]):
                find_str = _adapt(fix["find"], newline)
                rep_str = _adapt(fix["replace"], newline)
                assert content[pos:pos + len(find_str)] == find_str, f"Anchor mismatch at {pos}"
                content = content[:pos] + rep_str + content[pos + len(find_str):]

            write_file_raw(p, content, "")
            applied_files.append(p)
            print(f"  [APPLIED] {rel}: {len(items)} fix(es)")

        # Handle file creation
        for fix in fixes:
            if fix["type"] == "create":
                p = safe_target(fix["file"])
                p.parent.mkdir(parents=True, exist_ok=True)
                write_file_raw(p, fix.get("content", ""), "\n")
                created_files.append(p)
                print(f"  [CREATED] {p}")

        # Syntax check across all touched/created Python files
        for p in set(applied_files + created_files):
            if p.suffix == ".py":
                res = subprocess.run([sys.executable, "-m", "py_compile", str(p)], capture_output=True, text=True)
                if res.returncode != 0:
                    raise RuntimeError(f"Syntax compilation error in {p}:\n{res.stderr}")

    except Exception as exc:
        print(f"\n[CRITICAL ERROR] {exc}\nExecuting automated batch rollback...")
        for p in applied_files:
            backup_source = bdir / p.name
            if backup_source.exists():
                shutil.copy2(backup_source, p)
        for cf in created_files:
            if cf.exists():
                cf.unlink()
        die("Batch rolled back to original state.")

    # REVIEW CARD: Built by diffing live disk state against backups
    print("\n" + "=" * 78)
    print("REVIEW CARD (Verified by diff comparison to pre-batch snapshot)")
    print("=" * 78)
    print(f"{'ID':<6} {'TYPE':<8} {'FILE':<42} {'SHA256':<16} {'ΔLINES'}")
    print("-" * 78)

    for fix in fixes:
        fid = fix["id"]
        rel = fix["file"]
        p = safe_target(rel)
        digest = file_sha256(p)

        if fix["type"] == "replace":
            backup_p = bdir / p.name
            old_lines = read_file_raw(backup_p)[0].splitlines(keepends=True)
            new_lines = read_file_raw(p)[0].splitlines(keepends=True)
            diff = list(difflib.unified_diff(old_lines, new_lines))
            added = sum(1 for ln in diff if ln.startswith("+") and not ln.startswith("+++"))
            removed = sum(1 for ln in diff if ln.startswith("-") and not ln.startswith("---"))
            delta = f"+{added}/-{removed}"
            print(f"{fid:<6} {'replace':<8} {rel:<42} {digest:<16} {delta}")
        else:
            lines = len(read_file_raw(p)[0].splitlines())
            print(f"{fid:<6} {'create':<8} {rel:<42} {digest:<16} +{lines}")

    print("-" * 78)
    print(f"Backups preserved at: {bdir}")
    print("Review git diff, run targeted verification tests, then commit.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Harmos Batch Fix Engine")
    parser.add_argument("--fixes", required=True, type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    run("check" if args.check else "apply", args.fixes)