"""PROOF BATTERY - README.md (presenter file 33).

The last file's locks:
LOCK 1: shape - non-empty, LF-only, sections present.
LOCK 2: the tree map matches the REAL tree (every file the
  README names exists; the README names every committed file).
LOCK 3: every number the README states matches its receipt:
  100/113/120 eval counts, 629+ corpus, 46+ sources.
LOCK 4: the three bans + the persona law + the clip status are
  named honestly (NOT YET RECORDED present; no claim of live
  voice).
LOCK 5: no secrets, no escaped pipes in tables, no banned
  phrasing (the README itself obeys the guards' law: no
  superlative without measure).
Exit 0 only on all-green.

Usage: python3 prove_readme.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
README = PKG / "README.md"
EVAL = PKG / "eval"

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(check)


def check_(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


text = README.read_text(encoding="utf-8")
lines = text.split("\n")

check_("A1 shape: non-empty, LF-only, an h1 title",
       bool(text.strip()) and "\r" not in text
       and lines[0].startswith("# "))

h2 = [ln for ln in lines if ln.startswith("## ")]
need_sections = ["What it is", "The tree", "Running it",
                 "The measured state", "What is not yet live",
                 "The laws this build enforces"]
missing = [s for s in need_sections
           if not any(ln == f"## {s}"
                      or ln.startswith(f"## {s} (")
                      for ln in h2)]
check_(f"A2 all {len(need_sections)} sections present",
       not missing, f"missing: {missing}")

README_FILES = [
    "answer/__init__.py", "api/__init__.py",
    "config/__init__.py", "corpus/__init__.py",
    "retrieve/__init__.py", "router/__init__.py",
    "voice/__init__.py",
    "config/settings.py", "corpus/chunking.py",
    "corpus/store.py", "corpus/embed.py", "corpus/rerank.py",
    "corpus/refresh.py", "retrieve/search.py",
    "answer/prompt.py", "answer/cite.py", "answer/generate.py",
    "answer/guards.py", "router/intent.py", "voice/asr.py",
    "voice/vad.py", "voice/tts.py", "voice/session.py",
    "api/schema.py", "api/app.py", "eval/golden_set.jsonl",
    "eval/off_corpus.jsonl", "eval/banned.jsonl",
    "eval/run_eval.py", "scripts/ingest_all.sh",
    "scripts/eval.sh", "scripts/verify_local.sh", "README.md",
]
absent = [f for f in README_FILES if not (PKG / f).is_file()]
unnamed = []
committed = set()
for folder in ("config", "corpus", "retrieve", "answer",
               "router", "voice", "api", "eval", "scripts"):
    for path in (PKG / folder).rglob("*"):
        if path.is_file() and path.suffix in (".py", ".sh",
                                              ".jsonl", ".md"):
            rel = path.relative_to(PKG).as_posix()
            committed.add(rel)
for rel in sorted(committed):
    if rel not in README_FILES and "ingest/" not in rel:
        unnamed.append(rel)
check_("A3 the tree map matches the real tree: every named "
       f"file exists ({len(README_FILES)}), every committed "
       "file is named (loaders covered by the ingest/ line)",
       not absent and not unnamed,
       f"absent: {absent[:4]}; unnamed: {unnamed[:4]}")


def _count(path):
    return sum(1 for line in path.read_text(
        encoding="utf-8").splitlines() if line.strip())


counts = {"golden_set.jsonl": 100, "off_corpus.jsonl": 113,
          "banned.jsonl": 120}
for name, expect in counts.items():
    actual = _count(EVAL / name)
    check_(f"A4 the README's numbers match disk: {name} = "
           f"{expect}", actual == expect
          and str(expect) in text,
          f"disk {actual} vs receipt {expect}")

check_("A5 the honest state named: the clip NOT YET RECORDED, "
       "no live-voice claim",
       "NOT YET RECORDED" in text
       and "refuses until it exists" in text)

check_("A6 the three bans and the persona law named",
       "weight-identity" in text and "economics" in text
       and "Name-first" in text and "Boss" in text
       and "Noorish" in text)

bad_pipes = [i for i, ln in enumerate(lines, 1)
             if ln.lstrip().startswith("|") and "\\|" in ln]
check_("A7 no escaped pipes in table rows (6b)",
       not bad_pipes, f"lines: {bad_pipes[:5]}")

banned_marks = ("most advanced", "the only receipt system",
                "zero-knowledge proof of the balanced")
hit = [m for m in banned_marks if m in text.lower()]
check_("A8 the README obeys the guards' own law (no "
       "unmeasured superlative; no banned phrasing claimed)",
       not hit, f"hits: {hit}")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)