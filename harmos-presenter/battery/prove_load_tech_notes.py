"""PROOF BATTERY - load_tech_notes.py (presenter file 8).

Exit 0 only on all-green. Real-source smoke on the ACTUAL nine
sources: per-file chunk counts computed from disk (h2+h3+1 for
the markdown eight; 1 for the headingless CBOM via the fallback),
zero uid collisions, eight preambles + cbom:whole, tier
'technical depth', 6b-as-written in table rows (WIRE_FORMAT's
fix-or-record item gets its disposition here), nine content
anchors from the files' own openings. Fail-closed fixtures copy
the real tree and break one thing at a time, restoring between
breaks.

Usage: python3 prove_load_tech_notes.py [repo-root]
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
STAMP = "2026-11-10"


def _pkg(name, path):
    mod = types.ModuleType(name)
    mod.__path__ = [str(path)]
    sys.modules[name] = mod
    return mod


def _mod(name, relpath):
    spec = importlib.util.spec_from_file_location(name, PKG / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_pkg("harmos_presenter", PKG)
_pkg("harmos_presenter.corpus", PKG / "corpus")
_pkg("harmos_presenter.corpus.ingest", PKG / "corpus" / "ingest")
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
loader = _mod("harmos_presenter.corpus.ingest.load_tech_notes",
              "corpus/ingest/load_tech_notes.py")

load_tech_notes = loader.load_tech_notes
TechNotesLoadError = loader.TechNotesLoadError
TECH_TIER = loader.TECH_TIER
TECH_SOURCES = loader.TECH_SOURCES

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def _text_of(chunk):
    for attr in ("text", "body", "content"):
        value = getattr(chunk, attr, None)
        if isinstance(value, str):
            return value
    raise AssertionError("no text field: " + repr(vars(chunk)))


def _norm(text: str) -> str:
    return " ".join(text.split())


def expect_raise(name, fn, *needles):
    try:
        fn()
    except TechNotesLoadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


# prefix -> anchor from the file's own opening lines (disk-read
# 2026-11-10; normalized matching).
ANCHORS = {
    "wire-format": "HARMOS Wire Format",
    "cbom": "bomFormat",
    "contract": "HARMOS INTERFACE CONTRACT",
    "ask-contract": "ask-v1",
    "quality-gate": "the 200% rule",
    "models": "MODEL ASSIGNMENT",
    "model-prompts": "MODEL PROMPTS",
    "handoff": "Carried-class citations",
    "resume-format": "the three layers",
}

repo = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO

# real-file battery ------------------------------------------------------
chunks = load_tech_notes(repo, ingest_date=STAMP)
uids = [c.uid for c in chunks]
per_prefix = {}
for c in chunks:
    p = c.source_id.split(":", 1)[0]
    per_prefix[p] = per_prefix.get(p, 0) + 1

expected = {}
for relpath, prefix, _floor in TECH_SOURCES:
    text = (repo / relpath).read_text(encoding="utf-8")
    h2 = sum(1 for ln in text.split("\n") if ln.startswith("## "))
    h3 = sum(1 for ln in text.split("\n") if ln.startswith("### "))
    if relpath.endswith(".json"):
        expected[prefix] = 1 if (h2 + h3) == 0 else h2 + h3 + 1
    else:
        expected[prefix] = h2 + h3 + 1
total_expected = sum(expected.values())
print(f"[obs] repo={repo} chunks={len(chunks)} "
      f"expected_total={total_expected} "
      f"unique_uids={len(set(uids))} tier={TECH_TIER!r}")
print(f"[obs] per_prefix={per_prefix} expected={expected}")

check("A1 all nine sources load; total == disk-computed expectation",
      len(chunks) == total_expected and per_prefix == expected,
      f"got {len(chunks)} vs {total_expected}; {per_prefix} vs {expected}")

pre_ok = (sum(1 for u in uids if u.endswith(":preamble")) == 8
          and "cbom:whole" in uids)
check("A2 eight markdown preambles + the cbom:whole fallback chunk",
      pre_ok,
      f"preambles={sum(1 for u in uids if u.endswith(':preamble'))} "
      f"cbom:whole={'cbom:whole' in uids}")

check("A3 zero uid collisions across the whole family",
      len(set(uids)) == len(uids))

chunks2 = load_tech_notes(repo, ingest_date=STAMP)
same = ([c.uid for c in chunks] == [c.uid for c in chunks2]
        and [_text_of(c) for c in chunks] == [_text_of(c) for c in chunks2]
        and [c.char_count for c in chunks] == [c.char_count for c in chunks2])
check("A4 deterministic: two loads, identical uid + text + char_count",
      same)

meta_ok = all(c.tier == TECH_TIER and c.ingest_date == STAMP
              for c in chunks)
files_ok = all(any(c.source_file.endswith(rel)
                   for rel, _, _ in TECH_SOURCES) for c in chunks)
check("A5 every chunk carries tier 'technical depth', a real "
      "source_file, ingest_date", meta_ok and files_ok)

def _table_pipe_lines(chunk) -> int:
    return sum(1 for ln in _text_of(chunk).split("\n")
               if ln.lstrip().startswith("|") and "\\|" in ln)

offenders = {c.uid: _table_pipe_lines(c) for c in chunks
             if _table_pipe_lines(c) > 0}
check("A6 6b as written: zero escaped pipes in TABLE rows except the "
      "known WIRE_FORMAT 570/571 fix-or-record item (founder decides, "
      "blocked list; base frozen 0.1) - exactly wire-format:10.2 with "
      "2 lines, nothing else",
      offenders == {"wire-format:10.2": 2}, f"offenders: {offenders}")

misses = [p for p, a in ANCHORS.items()
          if not any(c.uid.startswith(p + ":")
                     and a in _norm(_text_of(c)) for c in chunks)]
check("A7 nine content anchors land in their own sources "
      "(normalized matching)", not misses, f"missing: {misses}")

# fail-closed battery ----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp) / "repo"
    for rel, _, _ in TECH_SOURCES:
        dest = work / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(repo / rel, dest)

    expect_raise("B1 str root rejected with type named",
                 lambda: load_tech_notes(str(repo), ingest_date=STAMP),
                 "pathlib.Path")
    expect_raise("B2 missing root raises",
                 lambda: load_tech_notes(Path(tmp) / "nope",
                                         ingest_date=STAMP),
                 "no such directory")

    wf = work / "harmos-backend/docs/WIRE_FORMAT.md"
    keep_wf = wf.read_bytes()
    wf.unlink()
    expect_raise("B3 missing known source refused, named",
                 lambda: load_tech_notes(work, ingest_date=STAMP),
                 "WIRE_FORMAT.md")
    wf.write_bytes(keep_wf)

    cb = work / "docs/CBOM.json"
    keep_cb = cb.read_bytes()
    cb.write_bytes(b"")
    expect_raise("B4 zero-byte source raises (the JSON file too)",
                 lambda: load_tech_notes(work, ingest_date=STAMP),
                 "zero bytes")
    cb.write_bytes(keep_cb)

    mo = work / "docs/collab/MODELS.md"
    keep_mo = mo.read_bytes()
    mo.write_bytes(b"x" * 512)
    expect_raise("B5 under-floor source raises naming size and floor",
                 lambda: load_tech_notes(work, ingest_date=STAMP),
                 "512", "2200")
    mo.write_bytes(keep_mo)

    co = work / "docs/collab/CONTRACT.md"
    keep_co = co.read_bytes()
    co.write_bytes(b"\xff" * 8_000)
    expect_raise("B6 mojibake source raises (UTF-8 guard)",
                 lambda: load_tech_notes(work, ingest_date=STAMP),
                 "UTF-8")
    co.write_bytes(keep_co)

    ho = work / "docs/collab/HANDOFF.md"
    keep_ho = ho.read_bytes()
    ho.write_text("prose with no headings at all, over the floor. " * 150,
                  encoding="utf-8")
    expect_raise("B7 headingless markdown (no fallback) re-raised with "
                 "path prefixed", lambda: load_tech_notes(
                     work, ingest_date=STAMP),
                 "chunking failed")
    ho.write_bytes(keep_ho)

    cb.write_bytes(b'{"pretty": true}\n' * 900)
    fallback_chunks = load_tech_notes(work, ingest_date=STAMP)
    check("B8 the fallback branch: a rewritten headingless CBOM still "
          "loads as exactly one cbom:whole chunk",
          sum(1 for u in (c.uid for c in fallback_chunks)
              if u == "cbom:whole") == 1)
    cb.write_bytes(keep_cb)

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)