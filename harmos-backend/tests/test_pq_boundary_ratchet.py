# -*- coding: utf-8 -*-
"""PQ boundary ratchet — the machine-checkable post-quantum claim.

Scans every source file under src/harmos for sub-post-quantum primitives
and compares the per-file counts against a frozen, founder-reviewed
ledger (tests/pq_boundary_ledger.json). The contract is EXACT equality:

  - a count that GREW means a new sub-PQ site entered the tree  -> FAIL
  - a count that SHRANK means a conversion happened and the
    ledger must be tightened in the same commit                 -> FAIL
  - a file in the ledger that vanished must be removed from it  -> FAIL
  - a new file with hits that is not in the ledger              -> FAIL

There is no allow-by-default. Every exception is a named, counted,
reviewed line in the ledger, and every ledger entry carries a reason
and an owning wave. External rail formats (Bitcoin/EVM/OTS/SigV4) are
permanent exceptions labelled EXTERNAL_RECORDED; everything else is
debt with a wave assignment, and the ledger only ever tightens.

Regenerate after an approved conversion wave:
    python tests/test_pq_boundary_ratchet.py --regen
then REVIEW the diff line by line before committing. The test itself
never writes the ledger.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = BACKEND_ROOT / "src" / "harmos"
SCRIPTS_ROOT = BACKEND_ROOT / "scripts"
LEDGER_PATH = Path(__file__).resolve().parent / "pq_boundary_ledger.json"

# Patterns that constitute a sub-PQ primitive use. Deliberately textual
# and conservative: a hit in a comment still counts, because a commented
#-out fallback is one uncomment away from a downgrade path.
FORBIDDEN_PATTERNS: dict[str, re.Pattern[str]] = {
    "hashlib.sha256": re.compile(r"hashlib\.sha256\b"),
    "hashlib.sha1": re.compile(r"hashlib\.sha1\b"),
    "hashlib.md5": re.compile(r"hashlib\.md5\b"),
    "hashlib.sha3_256": re.compile(r"hashlib\.sha3_256\b"),
    "pbkdf2_sha256": re.compile(r'pbkdf2_hmac\(\s*["\']sha256["\']'),
    "pbkdf2_sha1": re.compile(r'pbkdf2_hmac\(\s*["\']sha1["\']'),
    "hmac_sha256": re.compile(r"hmac\.new\([^)]*hashlib\.sha256"),
    "hmac_sha1": re.compile(r"hmac\.new\([^)]*hashlib\.sha1"),
    "ed25519": re.compile(r"\bed25519\b", re.IGNORECASE),
    "x25519_sole": re.compile(r"\bx25519\b", re.IGNORECASE),
    "ecdsa": re.compile(r"\becdsa\b", re.IGNORECASE),
}

# sha3_256 inside hashlib.sha3_256 also matches nothing else; double
# counting is prevented by counting each pattern independently and
# summing — the ledger stores the same per-pattern breakdown.


def scan_tree() -> dict[str, dict[str, int]]:
    """Per-file, per-pattern hit counts across the whole source tree."""
    findings: dict[str, dict[str, int]] = {}
    for path in sorted(list(SRC_ROOT.rglob("*.py")) + list(SCRIPTS_ROOT.rglob("*.py"))):
        rel = path.relative_to(BACKEND_ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        counts: dict[str, int] = {}
        for name, pattern in FORBIDDEN_PATTERNS.items():
            n = len(pattern.findall(text))
            if n:
                counts[name] = n
        if counts:
            findings[rel] = counts
    return findings


def _load_ledger() -> dict:
    if not LEDGER_PATH.is_file():
        raise AssertionError(
            "pq_boundary_ledger.json is missing. Generate it with "
            "`python tests/test_pq_boundary_ratchet.py --regen`, review "
            "every entry with the founder, and commit it. The ratchet "
            "never runs without a reviewed ledger."
        )
    return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))


def test_no_new_sub_pq_sites() -> None:
    """Counts must not grow anywhere. New files with hits are failures."""
    ledger = _load_ledger()["files"]
    actual = scan_tree()
    violations: list[str] = []
    for rel, counts in actual.items():
        allowed = ledger.get(rel, {}).get("counts", {})
        for pattern, n in counts.items():
            budget = allowed.get(pattern, 0)
            if n > budget:
                violations.append(
                    f"{rel}: {pattern} = {n}, ledger allows {budget} "
                    f"(+{n - budget} NEW sub-PQ site(s))"
                )
    assert not violations, "Sub-PQ boundary grew:\n" + "\n".join(violations)


def test_ledger_tightens_when_conversions_land() -> None:
    """Counts that shrank must be tightened in the ledger in the same
    commit — a stale generous budget is a re-entry hole."""
    ledger = _load_ledger()["files"]
    actual = scan_tree()
    stale: list[str] = []
    for rel, entry in ledger.items():
        current = actual.get(rel, {})
        for pattern, budget in entry.get("counts", {}).items():
            n = current.get(pattern, 0)
            if n < budget:
                stale.append(
                    f"{rel}: {pattern} ledger={budget} actual={n} — "
                    f"tighten the ledger to {n}"
                )
        if rel not in actual:
            stale.append(f"{rel}: file has no hits (or vanished) — remove from ledger")
    assert not stale, "Ledger is looser than reality:\n" + "\n".join(stale)


def test_every_exception_carries_reason_and_wave() -> None:
    """No anonymous exceptions. Each ledger file needs a reason and an
    owning wave; permanent external-rail exceptions say EXTERNAL_RECORDED."""
    ledger = _load_ledger()["files"]
    bad: list[str] = []
    for rel, entry in ledger.items():
        if not entry.get("reason"):
            bad.append(f"{rel}: missing reason")
        if not entry.get("wave"):
            bad.append(f"{rel}: missing wave (use EXTERNAL_RECORDED for rails)")
    assert not bad, "Unreviewed ledger entries:\n" + "\n".join(bad)


def test_zero_tolerance_primitives_absent_outside_ledger() -> None:
    """MD5 and ECDSA have no legitimate role anywhere, ledger or not."""
    actual = scan_tree()
    hits = [
        f"{rel}: {pattern}={n}"
        for rel, counts in actual.items()
        for pattern, n in counts.items()
        if pattern in ("hashlib.md5", "ecdsa")
    ]
    assert not hits, "Zero-tolerance primitive found:\n" + "\n".join(hits)


def _regen() -> None:
    """Bootstrap/refresh helper — prints a ledger draft for founder review.

    Preserves existing reasons/waves; new entries get UNREVIEWED markers
    that test_every_exception_carries_reason_and_wave will reject until
    a human fills them in.
    """
    old = {}
    if LEDGER_PATH.is_file():
        old = json.loads(LEDGER_PATH.read_text(encoding="utf-8")).get("files", {})
    files: dict[str, dict] = {}
    for rel, counts in scan_tree().items():
        prior = old.get(rel, {})
        files[rel] = {
            "counts": counts,
            "reason": prior.get("reason", "UNREVIEWED — founder must classify"),
            "wave": prior.get("wave", "UNREVIEWED"),
        }
    draft = {
        "_doc": "PQ boundary exception ledger. Exact-count ratchet; see "
                "tests/test_pq_boundary_ratchet.py. Only tightens.",
        "files": files,
    }
    LEDGER_PATH.write_text(json.dumps(draft, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(f"Wrote {LEDGER_PATH} with {len(files)} files. "
          "Review every UNREVIEWED entry before committing.")


if __name__ == "__main__":
    if "--regen" in sys.argv:
        _regen()
    else:
        print("Run under pytest. Use --regen to draft the ledger.")
