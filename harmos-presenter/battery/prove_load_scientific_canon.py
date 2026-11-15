"""PROOF BATTERY - load_scientific_canon.py (loader 9d).

Runs from a script file per the standing law. Exit 0 only on
all-green. Real-source smoke (order 3.4): the ACTUAL two canon
dossiers chunk correctly - per-file counts equal on-disk h2+1,
uids namespaced and collision-free across both, the glossary
neighbor present but never read. Fail-closed fixtures copy the
canon tree and break one thing at a time, restoring between
breaks.

Usage: python3 prove_load_scientific_canon.py [canon-dir]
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
DEFAULT_CANON = REPO / "docs" / "DOSSIERS" / "canon"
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
loader = _mod("harmos_presenter.corpus.ingest.load_scientific_canon",
              "corpus/ingest/load_scientific_canon.py")

load_scientific_canon = loader.load_scientific_canon
ScientificCanonLoadError = loader.ScientificCanonLoadError
CANON_FILES = loader.CANON_FILES
CANON_TIER = loader.CANON_TIER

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


def expect_raise(name, fn, *needles):
    try:
        fn()
    except ScientificCanonLoadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


canon = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CANON
stems = {name[:-3] for name in CANON_FILES}

# real-file battery ------------------------------------------------------
chunks = load_scientific_canon(canon, ingest_date=STAMP)
uids = [c.uid for c in chunks]

per_file = {}
for c in chunks:
    stem = c.source_id.split(":", 1)[0]
    per_file[stem] = per_file.get(stem, 0) + 1

expected_total = 0
for name in CANON_FILES:
    text = (canon / name).read_text(encoding="utf-8")
    h2 = sum(1 for ln in text.split("\n") if ln.startswith("## "))
    expected_total += h2 + 1
print(f"[obs] dir={canon} files={len(CANON_FILES)} chunks={len(chunks)} "
      f"unique_uids={len(set(uids))} tier={CANON_TIER!r} "
      f"expected_total={expected_total}")
print(f"[obs] per_file={per_file} "
      f"glossary_present={(canon / 'domain-glossary-2027.md').is_file()}")

check("A1 both dossiers load; total == sum(h2+1 per file)",
      len(chunks) == expected_total and len(per_file) == 2,
      f"got {len(chunks)} vs {expected_total}; files={len(per_file)}")

mismatch = []
for name in CANON_FILES:
    text = (canon / name).read_text(encoding="utf-8")
    h2 = sum(1 for ln in text.split("\n") if ln.startswith("## "))
    stem = name[:-3]
    if per_file.get(stem) != h2 + 1:
        mismatch.append(f"{stem}: {per_file.get(stem)} vs {h2 + 1}")
check("A2 per-file counts equal on-disk h2 + preamble each",
      not mismatch, "; ".join(mismatch))

check("A3 zero cross-file uid collisions (namespacing proof)",
      len(set(uids)) == len(uids))

ns_ok = all(u.startswith("scientific-canon-2027:")
            or u.startswith("kun-equation-2027:") for u in uids)
pre_ok = all(f"{s}:preamble" in uids for s in stems)
check("A4 every uid namespaced to its own stem; one preamble per "
      "stem; the glossary neighbor never read (no third stem)",
      ns_ok and pre_ok and len(per_file) == 2,
      f"offenders={[u for u in uids if ':' not in u][:5]}")

chunks2 = load_scientific_canon(canon, ingest_date=STAMP)
same = ([c.uid for c in chunks] == [c.uid for c in chunks2]
        and [_text_of(c) for c in chunks] == [_text_of(c) for c in chunks2]
        and [c.char_count for c in chunks] == [c.char_count for c in chunks2])
check("A5 deterministic: two loads, identical uid + text + "
      "char_count", same)

meta_ok = all(c.tier == CANON_TIER
              and c.source_file.startswith(str(canon))
              and c.ingest_date == STAMP for c in chunks)
check("A6 every chunk carries tier 'canon', real source_file, "
      "ingest_date", meta_ok)

bad = [c.uid for c in chunks if "\\|" in _text_of(c)]
check("A7 zero escaped pipes in chunk text (6b)", not bad, f"{bad[:5]}")

def _norm(text: str) -> str:
    """Collapse whitespace so anchors match across source line wraps."""
    return " ".join(text.split())

anchor1 = "The true compliment is stronger than the false one"
hit1 = any(anchor1 in _norm(_text_of(c))
           and c.uid.startswith("scientific-canon-2027:1")
           for c in chunks)
anchor2 = "fires on exactly one row"
hit2 = any(anchor2 in _norm(_text_of(c))
           and c.uid.startswith("kun-equation-2027:")
           for c in chunks)
check("A8 content anchors: the honesty rule in scientific-canon s1; "
      "q_kun's firing rule in kun-equation", hit1 and hit2,
      f"sc={hit1} kun={hit2}")

# fail-closed battery ----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp) / "canon"
    shutil.copytree(canon, work)

    expect_raise("B1 str dir rejected with type named",
                 lambda: load_scientific_canon(str(canon),
                                               ingest_date=STAMP),
                 "pathlib.Path")
    expect_raise("B2 missing dir raises naming the tree",
                 lambda: load_scientific_canon(Path(tmp) / "nope",
                                               ingest_date=STAMP),
                 "no such directory")
    expect_raise("B3 a file passed as the dir raises",
                 lambda: load_scientific_canon(
                     REPO / "HARMOS_MASTER_LEDGER_v1.6.md",
                     ingest_date=STAMP),
                 "not the canon directory")

    (work / "stray-2028.md").write_text("# S\n\n## 1. A\n\nx\n" * 400,
                                        encoding="utf-8")
    expect_raise("B4 unknown stray .md refused, named",
                 lambda: load_scientific_canon(work, ingest_date=STAMP),
                 "stray-2028.md")
    (work / "stray-2028.md").unlink()

    keep_kun = (work / "kun-equation-2027.md").read_bytes()
    (work / "kun-equation-2027.md").unlink()
    expect_raise("B5 missing known dossier refused, named",
                 lambda: load_scientific_canon(work, ingest_date=STAMP),
                 "kun-equation-2027.md")
    (work / "kun-equation-2027.md").write_bytes(keep_kun)

    (work / "scientific-canon-2027.md").write_bytes(b"")
    expect_raise("B6 zero-byte dossier raises",
                 lambda: load_scientific_canon(work, ingest_date=STAMP),
                 "zero bytes")
    (work / "scientific-canon-2027.md").write_bytes(
        (canon / "scientific-canon-2027.md").read_bytes())

    (work / "scientific-canon-2027.md").write_bytes(b"x" * 512)
    expect_raise("B7 under-floor dossier raises naming size and floor",
                 lambda: load_scientific_canon(work, ingest_date=STAMP),
                 "512", "3500")
    (work / "scientific-canon-2027.md").write_bytes(
        (canon / "scientific-canon-2027.md").read_bytes())

    (work / "kun-equation-2027.md").write_bytes(b"\xff" * 6_000)
    expect_raise("B8 mojibake dossier raises (UTF-8 guard)",
                 lambda: load_scientific_canon(work, ingest_date=STAMP),
                 "UTF-8")
    (work / "kun-equation-2027.md").write_bytes(keep_kun)

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)