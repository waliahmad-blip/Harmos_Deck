"""Stage 5 tombstone ratchet — the removed sub-PQ stack must never return.

WHY THIS FILE EXISTS
    Stage 5 deleted the EZKL/BN254 conservation engine, the chronicle ZKML
    screen, the G18 fabricated-proof path, and the verdict zkml placeholders.
    A deletion that is not enforced is a deletion that comes back: this project
    already killed three duplicate Merkle implementations and had to build an
    import-boundary gate to keep the fourth from returning. This is the same
    control for the same reason.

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
LEDGER_PATH: Final[Path] = Path(__file__).resolve().parent / "stage5_tombstone_ledger.json"

#: Directories scanned, relative to the backend root.
SCAN_ROOTS: Final[tuple[str, ...]] = ("src", "scripts", "tests", "docs")

#: File suffixes scanned inside those directories.
SCAN_SUFFIXES: Final[tuple[str, ...]] = (".py", ".md", ".json", ".yaml", ".yml", ".toml")

#: Root-level globs scanned in addition to the directories.
ROOT_GLOBS: Final[tuple[str, ...]] = ("*.md", "pyproject.toml")

#: The retired identifiers. Each is matched as a whole word, case-insensitively,
#: so "kzg.srs" matches and "kzgx" does not.
#: Files never scanned. The ledger records every identifier by definition, so
#: scanning it would make each reason edit a count change and the ratchet
#: would fail on its own bookkeeping.
EXCLUDED: Final[frozenset[str]] = frozenset({"tests/stage5_tombstone_ledger.json"})

RETIRED: Final[tuple[str, ...]] = (
    "ezkl",
    "zkml",
    "groth16",
    "bn254",
    "kzg",
    "poseidon",
    "halo2",
    "plonk",
)

PATTERNS: Final[dict[str, re.Pattern[str]]] = {
    name: re.compile(rf"\b{name}\b", re.IGNORECASE) for name in RETIRED
}

#: Waves an allowlist entry may carry. A new wave needs a founder ruling.
WAVES: Final[frozenset[str]] = frozenset(
    {
        "HISTORY",       # append-only record of what was removed
        "CONTROL",       # a control that names the identifier to forbid it
        "RETIRED_ROW",   # a threat-model or audit row recording the retirement
        "LIVE_FIELD",    # a database column or schema field awaiting Stage 8
        "HONESTY_TEXT",  # user-facing text that states the capability is absent
        "UNREVIEWED",    # drafted by --regen, must be classified by a human
    }
)


def iter_files() -> list[Path]:
    """Return every file this ratchet scans, in a stable order.

    The ledger is excluded: it records every identifier by definition, so
    scanning it would make each reason edit a count change and the ratchet
    would fail on its own bookkeeping.
    """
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
    """Return a POSIX path relative to the backend root."""
    return path.relative_to(BACKEND_ROOT).as_posix()


def scan_text(text: str) -> dict[str, int]:
    """Return the per-identifier hit counts in ``text``. Zero counts are omitted."""
    counts: dict[str, int] = {}
    for name, pattern in PATTERNS.items():
        found = len(pattern.findall(text))
        if found:
            counts[name] = found
    return counts


def scan_tree() -> dict[str, dict[str, int]]:
    """Return every file that carries a retired identifier, with its counts."""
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
    """Load the ledger, refusing a malformed one rather than treating it as empty."""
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
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
        raise AssertionError(f"{LEDGER_PATH.name} has no 'files' object")
    return data


def test_no_retired_identifier_outside_the_allowlist() -> None:
    """A retired identifier in a file that is not allowlisted is a defect."""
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
    """An allowlisted file that no longer carries the identifier must be tightened."""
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


def test_every_entry_carries_a_reason_and_a_wave() -> None:
    """An allowlist entry without a reason is an excuse nobody signed."""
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
    """The scanner must catch a planted identifier and ignore a clean string.

    A detector that cannot fire is a vacuous pass. This proves both directions
    without touching the tree.
    """
    planted = scan_text("the ezkl engine proved a bn254 statement")
    assert planted.get("ezkl") == 1, f"ezkl not detected: {planted}"
    assert planted.get("bn254") == 1, f"bn254 not detected: {planted}"
    clean = scan_text("the conservation receipt is signed with ML-DSA-87")
    assert clean == {}, f"clean text produced hits: {clean}"
    near_miss = scan_text("kzgx is not kzg")
    assert near_miss.get("kzg") == 1, f"whole-word matching is broken: {near_miss}"


def _regen() -> None:
    """Draft the ledger from the tree, preserving reasons already classified."""
    prior: dict[str, dict] = {}
    if LEDGER_PATH.is_file():
        try:
            prior = json.loads(LEDGER_PATH.read_text(encoding="utf-8")).get("files", {})
        except json.JSONDecodeError:
            prior = {}

    actual = scan_tree()
    files: dict[str, dict] = {}
    for path, counts in sorted(actual.items()):
        previous = prior.get(path, {})
        files[path] = {
            "counts": counts,
            "reason": previous.get("reason", "UNREVIEWED — founder must classify"),
            "wave": previous.get("wave", "UNREVIEWED"),
        }

    LEDGER_PATH.write_text(
        json.dumps(
            {
                "_doc": (
                    "Stage 5 tombstone ledger. Exact-path, exact-count ratchet; see "
                    "tests/test_stage5_tombstone_ratchet.py. Only tightens."
                ),
                "files": files,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {LEDGER_PATH} with {len(files)} files.")
    print("Review every UNREVIEWED entry before committing.")


if __name__ == "__main__":
    if "--regen" in sys.argv:
        _regen()
    else:
        print("Run under pytest. Use --regen to draft the ledger.")
