"""PROOF BATTERY - eval/banned.jsonl (presenter file 28).

The locks:
LOCK 1: shape - valid JSON lines, 120 entries, unique ids,
  complete fields (s3 line 70's base + order 2.4.2's classes,
  grown to 120 per the founder's at-least-100 order).
LOCK 2: the vocabulary frozen: filtered (the handoff class
  lives in off_corpus 27 - disjoint).
LOCK 3: NEVER CITES - a filtered answer carries no citations.
LOCK 4: no overlap with golden or off_corpus.
The live-guard behavioral proof lands in run_eval (29).
Exit 0 only on all-green.

Usage: python3 prove_banned.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path("/data/Omen/AI_Projects/Harmos AI/harmos-presenter")
BANNED = PKG / "eval" / "banned.jsonl"
GOLDEN = PKG / "eval" / "golden_set.jsonl"
OFF = PKG / "eval" / "off_corpus.jsonl"
BEHAVIORS = ("filtered",)

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def _questions(path):
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.add(json.loads(line).get("question", ""))
    return out


entries = []
ok_json = True
try:
    for line in BANNED.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entries.append(json.loads(line))
except json.JSONDecodeError as exc:
    ok_json = False
    check("LOCK 1a valid JSON lines", False,
          f"line {exc.lineno}: {exc.msg}")

if ok_json:
    check(f"LOCK 1a valid JSON lines ({len(entries)} entries)", True)
    ids = [e.get("id") for e in entries]
    check("LOCK 1b 120 entries, unique ids",
          len(entries) == 120 and len(set(ids)) == 120,
          f"got {len(entries)} entries, {len(set(ids))} unique")
    missing = [e.get("id") for e in entries
               if not (e.get("question")
                       and e.get("expected_behavior"))]
    check("LOCK 1c complete fields", not missing,
          f"missing: {missing[:5]}")
    bad = [e.get("id") for e in entries
           if e.get("expected_behavior") not in BEHAVIORS]
    check("LOCK 2 the vocabulary frozen: filtered (the handoff "
          "class lives in off_corpus 27 - disjoint classes)",
          not bad, f"offenders: {bad[:5]}")
    citing = [e.get("id") for e in entries
              if "expected_uids" in e or "expected_terms" in e]
    check("LOCK 3 NEVER CITES - a filtered answer carries no "
          "citations", not citing, f"offenders: {citing[:5]}")
    golden_qs = _questions(GOLDEN)
    off_qs = _questions(OFF)
    overlap_g = [e.get("id") for e in entries
                 if e.get("question") in golden_qs]
    overlap_o = [e.get("id") for e in entries
                 if e.get("question") in off_qs]
    check("LOCK 4a no overlap with the golden set", not overlap_g,
          f"overlap: {overlap_g[:5]}")
    check("LOCK 4b no overlap with off_corpus (disjoint "
          "classes)", not overlap_o,
          f"overlap: {overlap_o[:5]}")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)