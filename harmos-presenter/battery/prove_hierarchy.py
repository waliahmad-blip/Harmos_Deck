"""PROOF BATTERY - founder_guide s1a (the hierarchy, three fixes).

LOCKS:
1: s1a exists once; the FROZEN BASE block present as the root
   constraint, above the seats (appears before the seats table).
2: FIX 1 - the NEVER list complete (merkle, security, verify,
   provers, circuits, artifacts) + 'not even inside a review
   packet' + 'the founder pastes both directions'.
3: FIX 2 - the frozen-base lines: LOCKED, STOPS and says so,
   dated D-entry, binds EVERY seat.
4: FIX 3 - the session laws: the three-line ending, one task per
   chat + RESUME, C17's done-triple, the founder as only executor.
5: Table integrity (no broken rows) + the knowledge copy re-syncs
   (checked by the run block's md5).
"""
from __future__ import annotations

import sys
from pathlib import Path

GUIDE = Path("/data/Omen/AI_Projects/Harmos AI/docs/collab/"
             "founder_guide.md")

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


text = GUIDE.read_text(encoding="utf-8")
lines = text.split("\n")

count = sum(1 for ln in lines if ln.startswith("## 1a"))
check("LOCK 1a s1a exists exactly once", count == 1, f"count={count}")

frozen_pos = text.find("THE FROZEN BASE (founder order, 2026-11-09)")
seats_pos = text.find("THE SEATS (each owns its lane")
check("LOCK 1b the frozen base sits ABOVE the seats",
      0 <= frozen_pos < seats_pos,
      f"frozen={frozen_pos} seats={seats_pos}")

# The NEVER list is the BACKEND-AI row of the seats/NEVER table. Anchor
# on that table's header, then slice forward from its BACKEND-AI row to
# the next T3-LOCAL row. The two finds are ordered by construction
# (end searches from start), so the slice can never be reversed. A
# missing anchor FAILS; it does not fall back to the whole document.
never_hdr = text.find("| Seat | Model | Owns | NEVER |")
never_start = text.find("| BACKEND-AI |", never_hdr) if never_hdr >= 0 else -1
never_end = text.find("| T3-LOCAL |", never_start) if never_start >= 0 else -1
never_row = text[never_start:never_end] if 0 <= never_start < never_end else ""
check("LOCK 2 the NEVER table row located, in order",
      never_row != "",
      f"hdr={never_hdr} start={never_start} end={never_end}")
for needle in ("merkle.py", "security.py", "verify.py", "provers/",
                "circuits/", "artifacts/"):
    check(f"LOCK 2 the NEVER list: {needle}", needle in never_row)

check("LOCK 2b 'not even inside a review packet' present",
      "not even inside a review packet" in text)
check("LOCK 2c the founder pastes both directions",
      "the founder pastes both directions" in text)

for needle in ("LOCKED", "STOPS and says so", "dated D-entry",
               "binds EVERY seat"):
    check(f"LOCK 3 the frozen-base law: {needle}",
          needle in text)

for needle in ("VERIFIED / UNVERIFIED / ERRORS",
               "One task per chat",
               "RESUME_FORMAT.md",
               "battery pasted + commit sha + HANDOFF",
               "C17"):
    check(f"LOCK 4 the session laws: {needle}",
          needle in text)

broken = [i for i, ln in enumerate(lines, 1)
          if ln.startswith("|") and ln.count("|") < 2]
check("LOCK 5 no broken table rows", not broken,
      f"lines: {broken[:5]}")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)