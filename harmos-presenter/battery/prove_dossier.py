"""PROOF BATTERY - the dossier gate (domain-knowledge layer 2.3.8).

Reusable across all 26 dossiers. Authority: the founder's
domain-knowledge order of 2026-11-09, part 2.3.8: readable, header
block complete, tier valid, headings present, no standalone
UNVERIFIED, 6b clean (no escaped pipes in TABLE cells - the KUN
lesson; prose-math escapes are legal), no secrets. Figure-sourcing
(2.3.2) is a drafting discipline carried by the text's inline
citations; this gate enforces structure.

The battery must be able to go RED: two fixtures prove the 6b and
Tier checks fail on bad input. Exit 0 only on dossier all-green AND
both fixtures firing. Usage:
  python3 prove_dossier.py FILE TIER   (market|canon|glossary)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

TIERS = ("market", "canon", "glossary", "approved answers")
_HEADER_ROWS = ("Compiled", "Tier", "Sources", "Rule")
_STANDALONE_UNVERIFIED = re.compile(r"^\s*[-*]?\s*UNVERIFIED\s*$")
_SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"(?i)\b(password|passwd|api_key|apikey|secret)\s*[:=]\s*\S+"),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}"),
)

_results: list[tuple[bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def run_gate(text: str, tier: str, announce: bool = True) -> list[str]:
    """The nine dossier checks. Returns the names that failed."""
    fails: list[str] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            fails.append(name.split()[0])
        if announce:
            print(("PASS " if ok else "FAIL ") + name
                  + (f" - {detail}" if detail and not ok else ""))

    lines = text.split("\n")
    record("D1 LF-only and non-empty", "\r" not in text and bool(text.strip()))

    title = next((ln for ln in lines if ln.strip()), "")
    record("D2 title line is an h1", title.startswith("# "))

    head = [ln.strip() for ln in lines[:14]]
    has_table = ("| | |" in head
                 and any(re.fullmatch(r"\|---\|---\|", ln) for ln in head))
    rows_ok = all(any(ln.startswith(f"| {name} |") for ln in head)
                  for name in _HEADER_ROWS)
    record("D3 header block table with all four rows",
           has_table and rows_ok)

    compiled = next((ln for ln in head if ln.startswith("| Compiled |")), "")
    record("D4 Compiled date is YYYY-MM-DD",
           bool(re.search(r"20\d{2}-\d{2}-\d{2}", compiled)))

    tier_line = next((ln for ln in head if ln.startswith("| Tier |")), "")
    cells = [c.strip() for c in tier_line.split("|")]
    record(f"D5 Tier row carries exactly {tier!r}",
           len(cells) > 2 and cells[2] == tier, f"line: {tier_line!r}")

    h2 = sum(1 for ln in lines if ln.startswith("## "))
    record("D6 at least three '## ' sections", h2 >= 3, f"got {h2}")

    bad_pipes = [i for i, ln in enumerate(lines, 1)
                 if ln.lstrip().startswith("|") and "\\|" in ln]
    record("D7 6b: zero escaped pipes in table rows", not bad_pipes,
           f"lines: {bad_pipes[:5]}")

    standalone = [i for i, ln in enumerate(lines, 1)
                  if _STANDALONE_UNVERIFIED.match(ln)]
    record("D8 no standalone UNVERIFIED status", not standalone,
           f"lines: {standalone[:5]}")

    hits = [p.pattern for p in _SECRET_PATTERNS if p.search(text)]
    record("D9 no secrets in the text", not hits, f"hits: {hits}")
    return fails


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[2] not in TIERS:
        print("usage: prove_dossier.py FILE "
              "TIER(market|canon|glossary|approved answers)")
        return 2
    path, tier = Path(sys.argv[1]), sys.argv[2]
    if not path.is_file():
        print(f"FAIL D0 dossier exists - no such file: {path}")
        return 1
    text = path.read_bytes().decode("utf-8")

    print(f"[obs] file={path} tier={tier!r} "
          f"wc={len(text.splitlines())} bytes={len(text.encode('utf-8'))}")
    dossier_fails = run_gate(text, tier)

    good = ("# FIXTURE - 2027 dossier\n\n| | |\n|---|---|\n"
            "| Compiled | 2026-11-09 |\n| Tier | market |\n"
            "| Sources | fixture |\n| Rule | r |\n\n"
            "## A\n\n## B\n\n## C\n")
    f1 = run_gate(good.replace("| Rule | r |", "| Rule | r \\| bad |"),
                  "market", announce=False)
    check("F1 fixture: 6b check fires on an escaped pipe in a table cell",
          "D7" in f1)
    f2 = run_gate(good.replace("| Tier | market |\n", ""),
                  "market", announce=False)
    check("F2 fixture: Tier check fires when the Tier row is missing",
          "D5" in f2)

    fixtures_ok = all(ok for ok, _ in _results)
    green = not dossier_fails and fixtures_ok
    print(f"\nBATTERY: {9 - len(dossier_fails)}/9 dossier + "
          f"{sum(1 for ok, _ in _results if ok)}/{len(_results)} fixtures "
          + ("PASS - gate open for the commit" if green
             else "FAIL - paste this output back; nothing commits"))
    return 0 if green else 1


if __name__ == "__main__":
    sys.exit(main())