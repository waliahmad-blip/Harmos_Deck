#!/usr/bin/env python3
"""HARMOS apply_fixes.py — hardened batch FIND/REPLACE engine.

Ledger D24, D29, D30. Addresses Red-Team targets 1.x and 8.x.

INVARIANTS:
  1. Content-anchored: a replace anchor matches exactly once.
  2. Bottom-up execution: saved offsets stay valid within a file.
  3. Batch transactionality: any apply error rolls back to the pre-batch bytes.
  4. Line endings are preserved. Mixed CRLF/LF and bare CR are refused.
  5. Exclusive create (O_EXCL). Existing files and symlinks are refused.
  6. Denylist for import-time and execution-hook filenames.
  7. Review card is a disk diff plus the full SHA-512 digest. Payloads are
     not echoed. SHA-512 here is a digest, not a post-quantum signature.
  8. Backup identity is the repo-relative path, never the bare basename.
  9. No absolute path, NUL, or '..' component. Symlinks are refused.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]

BLOCKED_CREATE_FILENAMES = {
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
}

FORBIDDEN_TOKENS = (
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


class LineEndingError(ValueError):
    """Mixed CRLF/LF or a bare CR. Fail closed. Do not rewrite."""


def die(msg: str, code: int = 1) -> None:
    print(f"ABORT: {msg}")
    sys.exit(code)


def classify_newlines(content: str) -> str | None:
    has_crlf = "\r\n" in content
    stripped = content.replace("\r\n", "")
    has_bare_cr = "\r" in stripped
    has_lone_lf = "\n" in stripped
    if has_bare_cr or (has_crlf and has_lone_lf):
        return None
    if has_crlf:
        return "\r\n"
    return "\n"


def _adapt(text: str, newline: str) -> str:
    """Callers may write LF or CRLF. The file has one ending, already classified."""
    unified = text.replace("\r\n", "\n")
    if newline == "\n":
        return unified
    return unified.replace("\n", newline)


def read_file_raw(p: Path) -> tuple[str, str]:
    with open(p, "r", encoding="utf-8", newline="") as handle:
        content = handle.read()
    kind = classify_newlines(content)
    if kind is None:
        raise LineEndingError(f"mixed or bare-CR line endings: {p}")
    return content, kind


def write_file_raw(p: Path, content: str) -> None:
    with open(p, "w", encoding="utf-8", newline="") as handle:
        handle.write(content)


def file_sha512(p: Path) -> str:
    digest = hashlib.sha512()
    with open(p, "rb") as handle:
        while chunk := handle.read(65536):
            digest.update(chunk)
    return digest.hexdigest()


def safe_target(rel: str) -> Path:
    if not isinstance(rel, str) or rel == "" or "\x00" in rel:
        die(f"Path escape detected: {rel}")
    path = Path(rel)
    if path.is_absolute() or any(part == ".." for part in path.parts):
        die(f"Path escape detected: {rel}")
    current = BACKEND_ROOT
    for part in path.parts:
        if part == ".":
            continue
        current = current / part
        if current.is_symlink():
            die(f"Symlink refused: {rel}")
    if current.exists():
        resolved = current.resolve()
    else:
        resolved = current.parent.resolve() / current.name
    if resolved != BACKEND_ROOT and BACKEND_ROOT not in resolved.parents:
        die(f"Path escape detected: {rel}")
    return current


def _reject_endings(fid: str, field: str, value: str) -> None:
    if classify_newlines(value) is None:
        die(f"Fix {fid}: mixed or bare-CR line endings in {field}")


def load_fixes(path: Path) -> list[dict]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        die(f"Failed to parse fixes JSON: {exc}")

    fixes = raw.get("fixes") if isinstance(raw, dict) else raw
    if not isinstance(fixes, list) or not fixes:
        die("Fixes payload must contain a non-empty 'fixes' list.")

    seen_ids: set[str] = set()
    for index, fix in enumerate(fixes):
        if not isinstance(fix, dict):
            die(f"Fix entry {index} is not an object")
        fid = fix.get("id")
        if not isinstance(fid, str) or not fid.strip() or fid in seen_ids:
            die(f"Missing or duplicate fix ID: {fid}")
        seen_ids.add(fid)

        ftype = fix.get("type")
        if ftype not in ("replace", "create"):
            die(f"Fix {fid}: type must be 'replace' or 'create'")

        rel_path = fix.get("file", "")
        if not isinstance(rel_path, str) or not rel_path:
            die(f"Fix {fid}: missing 'file' property")
        if (
            "\x00" in rel_path
            or Path(rel_path).is_absolute()
            or ".." in Path(rel_path).parts
        ):
            die(f"Path escape detected: {rel_path}")

        target_name = Path(rel_path).name.lower()
        if ftype == "create" and target_name in BLOCKED_CREATE_FILENAMES:
            die(
                f"Fix {fid}: Refusing to create execution-hook file: "
                f"{target_name}"
            )

        if ftype == "replace":
            if "find" not in fix or "replace" not in fix:
                die(f"Fix {fid}: replace requires 'find' and 'replace'")
            if not isinstance(fix["find"], str) or not isinstance(fix["replace"], str):
                die(f"Fix {fid}: find and replace must be strings")
            _reject_endings(fid, "find", fix["find"])
            _reject_endings(fid, "replace", fix["replace"])
            blob = fix["find"] + fix["replace"]
        else:
            if "content" not in fix or not isinstance(fix["content"], str):
                die(f"Fix {fid}: create requires 'content'")
            _reject_endings(fid, "content", fix["content"])
            blob = fix["content"]

        folded = blob.casefold()
        for tok in FORBIDDEN_TOKENS:
            if tok.casefold() in folded:
                die(
                    f"Fix {fid}: Forbidden token detected in code payload: "
                    f"{tok!r}"
                )

    return fixes



def _anchor_spans(text: str, needle: str) -> list[int]:
    """Include overlaps. str.count hides a second match that starts inside the first."""
    if not needle:
        return []
    spans: list[int] = []
    start = 0
    while True:
        found = text.find(needle, start)
        if found < 0:
            break
        spans.append(found)
        start = found + 1
    return spans


def check_replace(fix: dict) -> tuple[bool, int | None, str]:
    p = safe_target(fix["file"])
    if not p.exists() or p.is_symlink():
        return False, None, "File does not exist"
    try:
        text, newline = read_file_raw(p)
    except LineEndingError:
        return False, None, "mixed or bare-CR line endings"
    except UnicodeDecodeError:
        return False, None, "File is not valid UTF-8"
    find_str = _adapt(fix["find"], newline)
    if not find_str:
        return False, None, "Empty 'find' string"
    spans = _anchor_spans(text, find_str)
    if len(spans) != 1:
        return False, None, (
            f"Anchor count is {len(spans)} (required: exactly 1)"
        )
    return True, spans[0], "ok"


def _backup_dest(bdir: Path, rel: str) -> Path:
    flat = rel.replace("\\", "/").replace("/", "__")
    if not flat or flat in {".", ".."} or "/" in flat or "\\" in flat:
        die(f"Unsafe backup name for {rel}")
    return bdir / flat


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
            if p.exists() or p.is_symlink():
                print(f"  [FAIL] {fid}: Target file already exists: {rel}")
                failures += 1
            else:
                lines = len(fix["content"].splitlines())
                print(f"  [ OK ] {fid}: create {rel} ({lines} lines)")
            continue

        ok, pos, msg = check_replace(fix)
        if ok and pos is not None:
            plan.setdefault(rel, []).append((pos, fix))
            print(f"  [ OK ] {fid}: {rel} @char {pos}")
        else:
            failures += 1
            print(f"  [FAIL] {fid}: {rel} — {msg}")

    for rel, items in plan.items():
        p = safe_target(rel)
        try:
            _text, newline = read_file_raw(p)
        except (LineEndingError, UnicodeDecodeError) as exc:
            print(f"  [FAIL] {rel}: {exc}")
            failures += 1
            continue
        sorted_spans = sorted(items, key=lambda item: item[0])
        for index in range(len(sorted_spans) - 1):
            pos_a, fix_a = sorted_spans[index]
            pos_b, _fix_b = sorted_spans[index + 1]
            # Adapted length. Raw len(find) is shorter on CRLF and fail-open.
            len_a = len(_adapt(fix_a["find"], newline))
            if pos_a + len_a > pos_b:
                print(
                    f"  [FAIL] Overlapping spans in {rel} "
                    f"(positions {pos_a} and {pos_b})"
                )
                failures += 1

    if failures:
        die(f"{failures} verification error(s). No files written.")

    if mode == "check":
        print("CHECK COMPLETE: All anchors verified. Ready for --apply.")
        return

    run_id = time.strftime("%Y%m%d-%H%M%S")
    backup_root = Path(
        os.environ.get(
            "HARMOS_FIX_BACKUP_DIR",
            str(Path.home() / "harmos-fix-backups"),
        )
    )
    bdir = backup_root / run_id
    bdir.mkdir(parents=True, exist_ok=True)

    applied_files: list[Path] = []
    created_files: list[Path] = []
    backups: dict[Path, Path] = {}

    try:
        for rel, items in plan.items():
            p = safe_target(rel)
            dest = _backup_dest(bdir, rel)
            if dest.exists():
                raise RuntimeError(f"Backup collision at {dest}")
            shutil.copy2(p, dest)
            backups[p] = dest
            content, newline = read_file_raw(p)

            for pos, fix in sorted(items, key=lambda item: -item[0]):
                find_str = _adapt(fix["find"], newline)
                rep_str = _adapt(fix["replace"], newline)
                if content[pos:pos + len(find_str)] != find_str:
                    raise RuntimeError(f"Anchor mismatch at {pos} in {rel}")
                content = (
                    content[:pos] + rep_str + content[pos + len(find_str):]
                )

            write_file_raw(p, content)
            applied_files.append(p)
            print(f"  [APPLIED] {rel}: {len(items)} fix(es)")

        for fix in fixes:
            if fix["type"] != "create":
                continue
            p = safe_target(fix["file"])
            p.parent.mkdir(parents=True, exist_ok=True)
            try:
                fd = os.open(
                    p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644
                )
            except FileExistsError as exc:
                raise RuntimeError(f"Exclusive create refused: {p}") from exc
            created_files.append(p)
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                handle.write(fix["content"])
            print(f"  [CREATED] {p}")

        for p in set(applied_files + created_files):
            if p.suffix != ".py":
                continue
            res = subprocess.run(
                [sys.executable, "-m", "py_compile", str(p)],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                raise RuntimeError(
                    f"Syntax compilation error in {p}:\n{res.stderr}"
                )

    except Exception as exc:
        print(f"\n[CRITICAL ERROR] {exc}\nExecuting automated batch rollback...")
        for original, backup_source in backups.items():
            if backup_source.exists():
                shutil.copy2(backup_source, original)
        for created in created_files:
            if created.exists() or created.is_symlink():
                created.unlink()
        die("Batch rolled back to original state.")

    print("\n" + "=" * 78)
    print("REVIEW CARD (disk diff against pre-batch snapshot, sha512)")
    print("=" * 78)
    for fix in fixes:
        fid = fix["id"]
        rel = fix["file"]
        p = safe_target(rel)
        digest = file_sha512(p)
        if fix["type"] == "replace":
            backup_p = backups[p]
            old_lines = read_file_raw(backup_p)[0].splitlines(keepends=True)
            new_lines = read_file_raw(p)[0].splitlines(keepends=True)
            diff = list(difflib.unified_diff(old_lines, new_lines))
            added = sum(
                1 for ln in diff if ln.startswith("+") and not ln.startswith("+++")
            )
            removed = sum(
                1 for ln in diff if ln.startswith("-") and not ln.startswith("---")
            )
            delta = f"+{added}/-{removed}"
            kind = "replace"
        else:
            delta = f"+{len(read_file_raw(p)[0].splitlines())}"
            kind = "create"
        print(
            f"REVIEW id={fid} type={kind} file={rel} "
            f"sha512={digest} delta={delta}"
        )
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
# WAVE_MARKER apply_fixes_script_v1
