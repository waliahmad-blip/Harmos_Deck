"""PROOF BATTERY - load_competitors.py (presenter file 7).

Exit 0 only on all-green. Real-source smoke on the ACTUAL nine
dossiers: per-file chunk counts computed from disk (h2+1 each),
zero uid collisions, nine preambles, tier 'market & competitors',
6b in table rows, one funding anchor per competitor inside its
own stem's chunk (normalized matching). Fail-closed fixtures copy
the real directory and break one thing at a time, restoring
between breaks.

Usage: python3 prove_load_competitors.py [competitors-dir]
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
DEFAULT_DIR = REPO / "docs" / "DOSSIERS" / "market" / \
    "competitors-2027"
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
loader = _mod("harmos_presenter.corpus.ingest.load_competitors",
              "corpus/ingest/load_competitors.py")

load_competitors = loader.load_competitors
CompetitorsLoadError = loader.CompetitorsLoadError
COMPETITORS = loader.COMPETITORS
COMPETITOR_FLOORS = loader.COMPETITOR_FLOORS
COMPETITORS_TIER = loader.COMPETITORS_TIER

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
    except CompetitorsLoadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


# stem -> funding anchor inside its own dossier (normalized match)
ANCHORS = {
    "catena-labs": "48M",
    "natural": "30M",
    "causa-prima": "20M",
    "mintive": "11M",
    "ultra": "10M",
    "beltic": "8.8M",
    "asymptote": "5.5M",
    "t54": "5M",
    "skyfire": "carries no Skyfire figure",
}

comp_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR

# real-file battery ------------------------------------------------------
chunks = load_competitors(comp_dir, ingest_date=STAMP)
uids = [c.uid for c in chunks]
stems = {name[:-3] for name in COMPETITORS}

per_file = {}
for c in chunks:
    stem = c.source_id.split(":", 1)[0]
    per_file[stem] = per_file.get(stem, 0) + 1

expected = {}
for name in COMPETITORS:
    text = (comp_dir / name).read_text(encoding="utf-8")
    h2 = sum(1 for ln in text.split("\n") if ln.startswith("## "))
    expected[name[:-3]] = h2 + 1
total_expected = sum(expected.values())
print(f"[obs] dir={comp_dir} files={len(COMPETITORS)} "
      f"chunks={len(chunks)} unique_uids={len(set(uids))} "
      f"tier={COMPETITORS_TIER!r} expected_total={total_expected}")
print(f"[obs] per_file={per_file}")

check("A1 all nine load; total == sum(h2+1 per file)",
      len(chunks) == total_expected and len(per_file) == 9,
      f"got {len(chunks)} vs {total_expected}; files={len(per_file)}")

check("A2 per-file counts equal on-disk h2 + preamble each "
      "(expect 8 per dossier)", per_file == expected,
      f"{per_file} vs {expected}")

check("A3 zero cross-file uid collisions (namespacing proof)",
      len(set(uids)) == len(uids))

ns_ok = all(u.split(":", 1)[0] in stems for u in uids)
pre_ok = all(f"{s}:preamble" in uids for s in stems)
check("A4 every uid namespaced to one of the nine stems; one "
      "preamble per stem", ns_ok and pre_ok)

chunks2 = load_competitors(comp_dir, ingest_date=STAMP)
same = ([c.uid for c in chunks] == [c.uid for c in chunks2]
        and [_text_of(c) for c in chunks] == [_text_of(c) for c in chunks2]
        and [c.char_count for c in chunks] == [c.char_count for c in chunks2])
check("A5 deterministic: two loads, identical uid + text + "
      "char_count", same)

meta_ok = all(c.tier == COMPETITORS_TIER
              and c.source_file.startswith(str(comp_dir))
              and c.ingest_date == STAMP for c in chunks)
check("A6 every chunk carries tier 'market & competitors', real "
      "source_file, ingest_date", meta_ok)

bad_rows = [c.uid for c in chunks
            if any(ln.lstrip().startswith("|") and "\\|" in ln
                   for ln in _text_of(c).split("\n"))]
check("A7 6b: zero escaped pipes in table rows across all nine",
      not bad_rows, f"offenders: {bad_rows[:5]}")

misses = [stem for stem, anchor in ANCHORS.items()
          if not any(c.uid.startswith(stem + ":")
                     and anchor in _norm(_text_of(c)) for c in chunks)]
check("A8 nine funding anchors each land inside their own stem's "
      "chunks (normalized; skyfire's is the no-figure record)",
      not misses, f"missing: {misses}")

# fail-closed battery ----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp) / "competitors-2027"
    shutil.copytree(comp_dir, work)

    expect_raise("B1 str dir rejected with type named",
                 lambda: load_competitors(str(comp_dir),
                                          ingest_date=STAMP),
                 "pathlib.Path")
    expect_raise("B2 missing dir raises naming the tree",
                 lambda: load_competitors(Path(tmp) / "nope",
                                          ingest_date=STAMP),
                 "no such directory")
    expect_raise("B3 a file passed as the dir raises",
                 lambda: load_competitors(
                     REPO / "HARMOS_MASTER_LEDGER_v1.6.md",
                     ingest_date=STAMP),
                 "not the competitors directory")

    (work / "stray-2028.md").write_text("# S\n\n## 1. A\n\nx\n" * 400,
                                        encoding="utf-8")
    expect_raise("B4 unknown stray .md refused, named",
                 lambda: load_competitors(work, ingest_date=STAMP),
                 "stray-2028.md")
    (work / "stray-2028.md").unlink()

    keep_sky = (work / "skyfire.md").read_bytes()
    (work / "skyfire.md").unlink()
    expect_raise("B5 missing known dossier refused, named",
                 lambda: load_competitors(work, ingest_date=STAMP),
                 "skyfire.md")
    (work / "skyfire.md").write_bytes(keep_sky)

    keep_beltic = (work / "beltic.md").read_bytes()
    (work / "beltic.md").write_bytes(b"")
    expect_raise("B6 zero-byte dossier raises",
                 lambda: load_competitors(work, ingest_date=STAMP),
                 "zero bytes")
    (work / "beltic.md").write_bytes(keep_beltic)

    keep_t54 = (work / "t54.md").read_bytes()
    (work / "t54.md").write_bytes(b"x" * 512)
    expect_raise("B7 under-floor dossier raises naming size and floor",
                 lambda: load_competitors(work, ingest_date=STAMP),
                 "512", str(COMPETITOR_FLOORS["t54.md"]))
    (work / "t54.md").write_bytes(keep_t54)

    (work / "natural.md").write_bytes(b"\xff" * 4_000)
    expect_raise("B8 mojibake dossier raises (UTF-8 guard)",
                 lambda: load_competitors(work, ingest_date=STAMP),
                 "UTF-8")
    (work / "natural.md").write_bytes(
        (comp_dir / "natural.md").read_bytes())

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)