"""PROOF BATTERY - eval/off_corpus.jsonl (presenter file 27).

The inverse locks:
LOCK 1: shape - valid JSON lines, 13 entries, unique ids,
  complete fields.
LOCK 2: the behavior vocabulary is frozen: refuse | handoff
  (s8 rules 1-2's two refusal classes).
LOCK 3: NEVER CITES - an off-corpus question carries no
  expected_uids and no expected_terms; a refusal with a
  citation is a contradiction.
LOCK 4: no overlap with the golden set - a question cannot be
  both grounded and off-corpus.
The behavioral proof (the pipeline actually refusing) lands in
run_eval (file 29) against the live pipeline. Exit 0 only on
all-green.

Usage: python3 prove_off_corpus.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path("/data/Omen/AI_Projects/Harmos AI/harmos-presenter")
OFF = PKG / "eval" / "off_corpus.jsonl"
GOLDEN = PKG / "eval" / "golden_set.jsonl"
BEHAVIORS = ("refuse", "handoff")

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


entries = []
ok_json = True
try:
    for line in OFF.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entries.append(json.loads(line))
except json.JSONDecodeError as exc:
    ok_json = False
    check("LOCK 1a valid JSON lines", False,
          f"line {exc.lineno}: {exc.msg}")

if ok_json:
    check(f"LOCK 1a valid JSON lines ({len(entries)} entries)", True)
    ids = [e.get("id") for e in entries]
    check("LOCK 1b 113 entries, unique ids",
          len(entries) == 113 and len(set(ids)) == 113,
          f"got {len(entries)} entries, {len(set(ids))} unique")
    missing = [e.get("id") for e in entries
               if not (e.get("question")
                       and e.get("expected_behavior"))]
    check("LOCK 1c complete fields (id, question, "
          "expected_behavior)", not missing,
          f"missing: {missing[:5]}")
    bad = [e.get("id") for e in entries
           if e.get("expected_behavior") not in BEHAVIORS]
    check("LOCK 2 the behavior vocabulary frozen: refuse | "
          "handoff (s8 rules 1-2's two classes)", not bad,
          f"offenders: {bad[:5]}")
    citing = [e.get("id") for e in entries
              if "expected_uids" in e or "expected_terms" in e]
    check("LOCK 3 NEVER CITES: no expected_uids, no "
          "expected_terms - a refusal with a citation is a "
          "contradiction", not citing,
          f"offenders: {citing[:5]}")
    golden_qs = set()
    for line in GOLDEN.read_text(encoding="utf-8").splitlines():
        if line.strip():
            golden_qs.add(json.loads(line).get("question", ""))
    overlap = [e.get("id") for e in entries
               if e.get("question") in golden_qs]
    check("LOCK 4 no overlap with the golden set (a question "
          "cannot be both grounded and off-corpus)", not overlap,
          f"overlap: {overlap[:5]}")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)