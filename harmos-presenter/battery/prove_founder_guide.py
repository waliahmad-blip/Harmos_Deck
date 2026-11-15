"""PROOF BATTERY - founder_guide Task 4 (the s10a insert + B-1r).

The locks:
LOCK 1: s10a exists exactly once, carries the founder-executor
  step 6, the KUN bench procedure, the window rules, and the
  founder-decisions line.
LOCK 2: the B-1r row exists with the four fields, after B-1.
LOCK 3: B-1 stays CLOSED (Task 1's amendment intact), C16 STILL
  BARS present.
LOCK 4: the file still compiles as text: h2 sections in order,
  the work-map tables unbroken (row pipes balanced).
LOCK 5: the knowledge copy re-syncs (the run block md5s it).
Exit 0 only on all-green.

Usage: python3 prove_founder_guide.py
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

count_10a = sum(1 for ln in lines if ln.startswith("## 10a"))
check("LOCK 1a s10a exists exactly once", count_10a == 1,
      f"count={count_10a}")

check("LOCK 1b the founder-executor step 6 present",
      "the AIs never touch the machine; the founder is the executor"
      in text)

check("LOCK 1c the KUN bench procedure present",
      "THE KUN BENCH — invocation procedure" in text
      and "Kimi K3.1 verifies second-lineage" in text)

check("LOCK 1d the window rules + the decisions line",
      "LOCAL WINDOWS" in text and "CLOUD WINDOWS" in text
      and "never GO-TOs" in text)

b1_line = next((i for i, ln in enumerate(lines)
                if ln.startswith("| B-1 |")), None)
b1r_line = next((i for i, ln in enumerate(lines)
                if ln.startswith("| B-1r |")), None)
check("LOCK 2 the B-1r row exists directly after B-1",
      b1_line is not None and b1r_line is not None
      and b1r_line == b1_line + 1,
      f"b1={b1_line} b1r={b1r_line}")
if b1r_line is not None:
    row = lines[b1r_line]
    # 2026-11-15: the status field moves through its lifecycle. It was
    # "Backend-AI ... in flight"; it now reads "committed `<sha>`". Accept
    # either state, and accept "committed" only when the sha is a real
    # commit in the repo - a made-up sha fails.
    import re
    import subprocess
    sha = re.search(r"committed `([0-9a-f]{7,40})`", row)
    sha_ok = bool(sha) and subprocess.run(
        ["git", "-C", str(GUIDE.parents[2]), "cat-file", "-e",
         f"{sha.group(1)}^{{commit}}"],
        capture_output=True).returncode == 0
    in_flight = "Backend-AI" in row and "in flight" in row
    check("LOCK 2b B-1r carries the four fields",
          "verify_multi_inclusion" in row and "merkle.py" in row
          and (in_flight or sha_ok), row)
else:
    check("LOCK 2b B-1r carries the four fields", False,
          "row absent")

check("LOCK 3 Task 1 intact: B-1 CLOSED + C16 STILL BARS",
      "P0-01: CLOSED" in text and "C16 STILL BARS" in text)

h2s = [ln for ln in lines if ln.startswith("## ")]
ten_a = next((i for i, ln in enumerate(lines)
              if ln.startswith("## 10a")), None)
eleven = next((i for i, ln in enumerate(lines)
               if ln.startswith("## 11")), None)
order_ok = ten_a is not None and eleven is not None \
    and ten_a < eleven
check("LOCK 4a s10a sits before s11", order_ok,
      f"10a={ten_a} 11={eleven}")

broken = [i for i, ln in enumerate(lines, 1)
          if ln.startswith("|") and ln.count("|") < 2]
check("LOCK 4b no broken table rows", not broken,
      f"lines: {broken[:5]}")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)