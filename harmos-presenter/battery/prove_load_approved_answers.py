"""PROOF BATTERY - load_approved_answers.py (presenter file 9).

Exit 0 only on all-green. Real-source smoke on the ACTUAL four
sources: per-file chunk counts computed from disk (h2+h3+1 each),
zero uid collisions, four preambles, tier 'approved answers', 6b
blanket-zero (all four measured clean), content anchors from each
file's own headings (normalized matching). Fail-closed fixtures
copy the real tree and break one thing at a time, restoring
between breaks.

Usage: python3 prove_load_approved_answers.py [dossiers-dir]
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
DEFAULT_DIR = REPO / "docs" / "DOSSIERS"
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
loader = _mod("harmos_presenter.corpus.ingest.load_approved_answers",
              "corpus/ingest/load_approved_answers.py")

load_approved_answers = loader.load_approved_answers
ApprovedAnswersLoadError = loader.ApprovedAnswersLoadError
APPROVED_FILES = loader.APPROVED_FILES
APPROVED_TIER = loader.APPROVED_TIER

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
    except ApprovedAnswersLoadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


# stem -> anchor from the file's own text (disk-read 2026-11-10)
ANCHORS = {
    "wali-ahmad": "NOTE ON THE RESUME HEADER",
    "noorish-sabah": "D106 routing",
    "qa-bank-wali": "A · ACADEMIC",
    "qa-bank-noorish": "CAREER & THE FIRSTS",
}

dossiers = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR

# real-file battery ------------------------------------------------------
chunks = load_approved_answers(dossiers, ingest_date=STAMP)
uids = [c.uid for c in chunks]
stems = {name[:-3] for name in APPROVED_FILES}

per_file = {}
for c in chunks:
    stem = c.source_id.split(":", 1)[0]
    per_file[stem] = per_file.get(stem, 0) + 1

expected = {}
for name in APPROVED_FILES:
    text = (dossiers / name).read_text(encoding="utf-8")
    h2 = sum(1 for ln in text.split("\n") if ln.startswith("## "))
    h3 = sum(1 for ln in text.split("\n") if ln.startswith("### "))
    expected[name[:-3]] = h2 + h3 + 1
total_expected = sum(expected.values())
print(f"[obs] dir={dossiers} files={len(APPROVED_FILES)} "
      f"chunks={len(chunks)} expected_total={total_expected} "
      f"unique_uids={len(set(uids))} tier={APPROVED_TIER!r}")
print(f"[obs] per_file={per_file} expected={expected}")

check("A1 all four sources load; total == disk-computed expectation",
      len(chunks) == total_expected and per_file == expected,
      f"got {len(chunks)} vs {total_expected}; {per_file} vs {expected}")

check("A2 five preambles, one per stem",
      sum(1 for u in uids if u.endswith(":preamble")) == 5
      and all(f"{s}:preamble" in uids for s in stems))

check("A3 zero uid collisions across the four sources",
      len(set(uids)) == len(uids))

chunks2 = load_approved_answers(dossiers, ingest_date=STAMP)
same = ([c.uid for c in chunks] == [c.uid for c in chunks2]
        and [_text_of(c) for c in chunks] == [_text_of(c) for c in chunks2]
        and [c.char_count for c in chunks] == [c.char_count for c in chunks2])
check("A4 deterministic: two loads, identical uid + text + char_count",
      same)

meta_ok = all(c.tier == APPROVED_TIER
              and c.source_file.startswith(str(dossiers))
              and c.ingest_date == STAMP for c in chunks)
check("A5 every chunk carries tier 'approved answers', real "
      "source_file, ingest_date", meta_ok)

table_pipes = [c.uid for c in chunks
               if any(ln.lstrip().startswith("|") and "\\|" in ln
                      for ln in _text_of(c).split("\n"))]
check("A6 6b: zero escaped pipes in table rows across all four "
      "(all four measured clean 2026-11-10)", not table_pipes,
      f"offenders: {table_pipes[:5]}")

misses = [stem for stem, anchor in ANCHORS.items()
          if not any(c.uid.startswith(stem + ":")
                     and anchor in _norm(_text_of(c)) for c in chunks)]
check("A7 four content anchors land in their own stems (normalized)",
      not misses, f"missing: {misses}")

# fail-closed battery ----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp) / "DOSSIERS"
    work.mkdir()
    for name in APPROVED_FILES:
        shutil.copy(dossiers / name, work / name)
    (work / "market").mkdir()
    (work / "canon").mkdir()

    expect_raise("B1 str dir rejected with type named",
                 lambda: load_approved_answers(str(dossiers),
                                                ingest_date=STAMP),
                 "pathlib.Path")
    expect_raise("B2 missing dir raises naming the tree",
                 lambda: load_approved_answers(Path(tmp) / "nope",
                                               ingest_date=STAMP),
                 "no such directory")
    expect_raise("B3 a file passed as the dir raises",
                 lambda: load_approved_answers(
                     REPO / "HARMOS_MASTER_LEDGER_v1.6.md",
                     ingest_date=STAMP),
                 "not the dossiers directory")

    (work / "stray-2028.md").write_text("# S\n\n## 1. A\n\nx\n" * 400,
                                        encoding="utf-8")
    expect_raise("B4 unknown stray .md at the root refused, named",
                 lambda: load_approved_answers(work, ingest_date=STAMP),
                 "stray-2028.md")
    (work / "stray-2028.md").unlink()

    keep_ns = (work / "noorish-sabah.md").read_bytes()
    (work / "noorish-sabah.md").unlink()
    expect_raise("B5 missing known file refused, named",
                 lambda: load_approved_answers(work, ingest_date=STAMP),
                 "noorish-sabah.md")
    (work / "noorish-sabah.md").write_bytes(keep_ns)

    keep_wa = (work / "wali-ahmad.md").read_bytes()
    (work / "wali-ahmad.md").write_bytes(b"")
    expect_raise("B6 zero-byte source raises",
                 lambda: load_approved_answers(work, ingest_date=STAMP),
                 "zero bytes")
    (work / "wali-ahmad.md").write_bytes(keep_wa)

    keep_ns2 = (work / "noorish-sabah.md").read_bytes()
    (work / "noorish-sabah.md").write_bytes(b"x" * 512)
    expect_raise("B7 under-floor source raises naming size and floor",
                 lambda: load_approved_answers(work, ingest_date=STAMP),
                 "512", "1900")
    (work / "noorish-sabah.md").write_bytes(keep_ns2)

    (work / "qa-bank-wali.md").write_bytes(b"\xff" * 16_000)
    expect_raise("B8 mojibake source raises (UTF-8 guard)",
                 lambda: load_approved_answers(work, ingest_date=STAMP),
                 "UTF-8")
    (work / "qa-bank-wali.md").write_bytes(
        (dossiers / "qa-bank-wali.md").read_bytes())

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)