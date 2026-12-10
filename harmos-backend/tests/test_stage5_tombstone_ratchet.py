"""Stage 5 tombstone ratchet — the removed sub-PQ stack must never return.

WHY THIS FILE EXISTS
    Stage 5 deleted the EZKL/BN254 conservation engine, the chronicle ZKML
    screen, the G18 fabricated-proof path, and the verdict zkml placeholders.
    A deletion that is not enforced is a deletion that comes back.

WHY EXACT PATHS AND EXACT COUNTS
    A bare substring scan rots. It fires on the deletion ledger that records
    what was removed, on the threat-model rows that record the retired controls,
    and on this file, which must name the identifiers to forbid them. An
    allowlist of exact paths with exact per-identifier counts is the only shape
    that lets a historical record exist while still failing on a new occurrence
    in the same file.

WHY --regen AND UNREVIEWED
    Same machinery as tests/test_pq_boundary_ratchet.py. Regeneration drafts the
    ledger; every entry it cannot carry forward from the previous ledger is
    marked UNREVIEWED, and an UNREVIEWED entry fails the suite. A human must
    classify each one. Silence is never consent.

WHAT THIS FILE DOES NOT DO
    It does not prove the replacement is correct. It proves the removal is
    permanent. Correctness belongs to tests/test_verify_router.py and the
    self-tests in src/harmos/api/v1/verify.py.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Final

BACKEND_ROOT: Final[Path] = Path(__file__).resolve().parents[1]
LEDGER_PATH: Final[Path] = Path(__file__).resolve().parent / "security_boundary_ledger.json"

SCAN_ROOTS: Final[tuple[str, ...]] = ("src", "scripts", "tests", "docs")
SCAN_SUFFIXES: Final[tuple[str, ...]] = (".py", ".md", ".json", ".yaml", ".yml", ".toml")
ROOT_GLOBS: Final[tuple[str, ...]] = ("*.md", "pyproject.toml")

EXCLUDED: Final[frozenset[str]] = frozenset({"tests/security_boundary_ledger.json"})

RETIRED: Final[tuple[str, ...]] = (
    "ezkl",
    "groth16",
    "bn254",
    "kzg",
    "halo2",
    "plonk",
)

PATTERNS: Final[dict[str, re.Pattern[str]]] = {
    name: re.compile(rf"\b{name}\b", re.IGNORECASE) for name in RETIRED
}

WAVES: Final[frozenset[str]] = frozenset(
    {
        "HISTORY",
        "CONTROL",
        "RETIRED_ROW",
        "LIVE_FIELD",
        "HONESTY_TEXT",
        "UNREVIEWED",
    }
)


def iter_files() -> list[Path]:
    files: list[Path] = []
    for root in SCAN_ROOTS:
        base = BACKEND_ROOT / root
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix not in SCAN_SUFFIXES:
                continue
            if relative(path) in EXCLUDED:
                continue
            files.append(path)
    for pattern in ROOT_GLOBS:
        for path in sorted(BACKEND_ROOT.glob(pattern)):
            if path.is_file() and relative(path) not in EXCLUDED:
                files.append(path)
    return files


def relative(path: Path) -> str:
    return path.relative_to(BACKEND_ROOT).as_posix()


def scan_text(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for name, pattern in PATTERNS.items():
        found = len(pattern.findall(text))
        if found:
            counts[name] = found
    return counts


def scan_tree() -> dict[str, dict[str, int]]:
    found: dict[str, dict[str, int]] = {}
    for path in iter_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        counts = scan_text(text)
        if counts:
            found[relative(path)] = counts
    return found


def _load_ledger() -> dict:
    if not LEDGER_PATH.is_file():
        raise AssertionError(
            f"{LEDGER_PATH.name} is missing. Run "
            "`python tests/test_stage5_tombstone_ratchet.py --regen`, review every "
            "UNREVIEWED entry, then commit."
        )
    try:
        data = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise AssertionError(f"{LEDGER_PATH.name} is not valid JSON: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("stage5_tombstone"), dict):
        raise AssertionError(f"{LEDGER_PATH.name} has no stage5_tombstone section")
    section = data["stage5_tombstone"]
    if not isinstance(section.get("files"), dict):
        raise AssertionError(f"{LEDGER_PATH.name} has no stage5_tombstone.files object")
    return section


def test_every_retired_identifier_has_a_pattern():
    assert set(PATTERNS) == set(RETIRED)
    assert RETIRED


def test_the_ledger_is_excluded_from_the_scan():
    scanned = {relative(p) for p in iter_files()}
    for path in EXCLUDED:
        assert path not in scanned, f"{path} is scanned but also records every identifier"


def test_no_retired_identifier_outside_the_allowlist() -> None:
    ledger = _load_ledger()
    allowed = ledger["files"]
    actual = scan_tree()

    unexpected: list[str] = []
    for path, counts in sorted(actual.items()):
        if path not in allowed:
            rendered = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
            unexpected.append(f"{path}: {rendered}")
            continue
        permitted = allowed[path].get("counts", {})
        for name, count in sorted(counts.items()):
            if name not in permitted:
                unexpected.append(f"{path}: {name}={count} is not in the ledger entry")
            elif count > permitted[name]:
                unexpected.append(
                    f"{path}: {name}={count} exceeds the ledger's {permitted[name]}"
                )

    assert not unexpected, (
        "Retired identifier(s) appeared outside the allowlist:\n  "
        + "\n  ".join(unexpected)
        + "\nIf a new occurrence is legitimate, run --regen and classify it."
    )


def test_allowlist_is_not_looser_than_reality() -> None:
    ledger = _load_ledger()
    allowed = ledger["files"]
    actual = scan_tree()

    stale: list[str] = []
    for path, entry in sorted(allowed.items()):
        if path not in actual:
            stale.append(f"{path}: file has no hits (or vanished) — remove from ledger")
            continue
        permitted = entry.get("counts", {})
        for name, count in sorted(permitted.items()):
            found = actual[path].get(name, 0)
            if found < count:
                stale.append(
                    f"{path}: {name} ledger={count} actual={found} — tighten the ledger"
                )

    assert not stale, "Ledger is looser than reality:\n  " + "\n  ".join(stale)


def test_every_allowlisted_path_exists_on_disk() -> None:
    missing = [p for p in _load_ledger()["files"] if not (BACKEND_ROOT / p).is_file()]
    assert not missing, missing


def test_every_entry_carries_a_reason_and_a_wave() -> None:
    ledger = _load_ledger()
    problems: list[str] = []
    for path, entry in sorted(ledger["files"].items()):
        reason = entry.get("reason")
        wave = entry.get("wave")
        if not isinstance(reason, str) or len(reason.strip()) < 20:
            problems.append(f"{path}: reason is missing or too short")
        if wave not in WAVES:
            problems.append(f"{path}: wave {wave!r} is not one of {sorted(WAVES)}")
        if wave == "UNREVIEWED":
            problems.append(f"{path}: UNREVIEWED — a human must classify this entry")
    assert not problems, "Ledger entries need review:\n  " + "\n  ".join(problems)


def test_detector_fires() -> None:
    """A detector that cannot fire is a vacuous pass."""
    planted = scan_text("the ezkl engine proved a bn254 statement")
    assert planted.get("ezkl") == 1, f"ezkl not detected: {planted}"
    assert planted.get("bn254") == 1, f"bn254 not detected: {planted}"
    clean = scan_text("the conservation receipt is signed with ML-DSA-87")
    assert clean == {}, f"clean text produced hits: {clean}"
    near_miss = scan_text("kzgx is not kzg")
    assert near_miss.get("kzg") == 1, f"whole-word matching is broken: {near_miss}"


def test_detection_is_case_insensitive() -> None:
    assert scan_text("EZKL and Groth16") == {"ezkl": 1, "groth16": 1}


def _regen() -> None:
    unified = {}
    if LEDGER_PATH.is_file():
        try:
            unified = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        except Exception:
            unified = {}
    prior = unified.get("stage5_tombstone", {}).get("files", {})
    actual = scan_tree()
    files: dict[str, dict] = {}
    for path, counts in sorted(actual.items()):
        previous = prior.get(path, {})
        files[path] = {
            "counts": counts,
            "reason": previous.get("reason", "FOUNDER REVIEW REQUIRED"),
            "wave": previous.get("wave", "UNREVIEWED"),
        }
    st = {
        "_doc": "Stage 5 tombstone ledger. Exact-path, exact-count ratchet; see "
                "tests/test_stage5_tombstone_ratchet.py. Only tightens.",
        "files": files,
    }
    draft = {
        "_doc": "Unified security boundary ledger. Two ratchets, two sections. "
                "Exact-count, only tightens.",
        "pq_boundary": unified.get("pq_boundary", {
            "_doc": "PQ boundary exception ledger. Exact-count ratchet.",
            "files": {},
        }),
        "stage5_tombstone": st,
    }
    LEDGER_PATH.write_text(json.dumps(draft, indent=2, sort_keys=True) + "\n",
                          encoding="utf-8")
    print(f"Wrote {LEDGER_PATH} with {len(files)} files.")
    print("Review every UNREVIEWED entry before committing.")


if __name__ == "__main__":
    if "--regen" in sys.argv:
        _regen()
    else:
        print("Run under pytest. Use --regen to draft the ledger.")
