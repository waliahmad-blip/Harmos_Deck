"""PROOF BATTERY - load_domain_glossary.py (loader 9c).

Runs from a script file per the standing law. Exit 0 only on
all-green. Real-source smoke (order 3.4): the ACTUAL glossary
chunks correctly - count equals on-disk h2 + preamble, uids
namespaced, tier 'glossary'. Fail-closed fixtures copy the canon
tree and break one thing at a time, restoring between breaks.

Usage: python3 prove_load_domain_glossary.py [canon-dir]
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
loader = _mod("harmos_presenter.corpus.ingest.load_domain_glossary",
              "corpus/ingest/load_domain_glossary.py")

load_domain_glossary = loader.load_domain_glossary
GlossaryLoadError = loader.GlossaryLoadError
GLOSSARY_FILE = loader.GLOSSARY_FILE
GLOSSARY_MIN_BYTES = loader.GLOSSARY_MIN_BYTES
GLOSSARY_TIER = loader.GLOSSARY_TIER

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
    except GlossaryLoadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


canon = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CANON
gloss = canon / GLOSSARY_FILE
text = gloss.read_text(encoding="utf-8")
h2 = sum(1 for ln in text.split("\n") if ln.startswith("## "))
expected = h2 + 1

# real-file battery ------------------------------------------------------
chunks = load_domain_glossary(canon, ingest_date=STAMP)
uids = [c.uid for c in chunks]

print(f"[obs] file={gloss} bytes={gloss.stat().st_size} h2={h2} "
      f"chunks={len(chunks)} expected={expected} "
      f"unique_uids={len(set(uids))} tier={GLOSSARY_TIER!r} "
      f"floor={GLOSSARY_MIN_BYTES}")

check("A1 loads exactly h2-count + preamble (on-disk headings)",
      len(chunks) == expected,
      f"got {len(chunks)} vs {expected}")

check("A2 every uid namespaced 'domain-glossary-2027:...' - no bare ids",
      all(u.startswith("domain-glossary-2027:") for u in uids),
      f"offenders: {[u for u in uids if not u.startswith('domain-glossary-2027:')][:5]}")

check("A3 preamble present as 'domain-glossary-2027:preamble'",
      "domain-glossary-2027:preamble" in uids)

chunks2 = load_domain_glossary(canon, ingest_date=STAMP)
same = ([c.uid for c in chunks] == [c.uid for c in chunks2]
        and [_text_of(c) for c in chunks] == [_text_of(c) for c in chunks2]
        and [c.char_count for c in chunks] == [c.char_count for c in chunks2])
check("A4 deterministic: two loads, identical uid + text + char_count",
      same)

meta_ok = all(c.tier == GLOSSARY_TIER
              and c.source_file == str(gloss)
              and c.ingest_date == STAMP for c in chunks)
check("A5 every chunk carries tier 'glossary', source_file, "
      "ingest_date", meta_ok)

check("A6 all uids unique", len(set(uids)) == len(uids))

bad = [c.uid for c in chunks if "\\|" in _text_of(c)]
check("A7 zero escaped pipes in chunk text (6b)", not bad, f"{bad[:5]}")

anchor = "The PQ-100 ladder"
hit = any(anchor in _text_of(c) and c.uid.endswith("5")
          for c in chunks)
check("A8 the s5 ladder definition lands inside its own section chunk",
      hit, "anchor not found in the section-5 chunk")

# fail-closed battery ----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp) / "canon"
    shutil.copytree(canon, work)
    keep = (work / GLOSSARY_FILE).read_bytes()

    expect_raise("B1 str dir rejected with type named",
                 lambda: load_domain_glossary(str(canon),
                                              ingest_date=STAMP),
                 "pathlib.Path")
    expect_raise("B2 missing dir raises naming the tree",
                 lambda: load_domain_glossary(Path(tmp) / "nope",
                                             ingest_date=STAMP),
                 "no such directory")
    (work / GLOSSARY_FILE).unlink()
    expect_raise("B3 missing glossary refused by name",
                 lambda: load_domain_glossary(work, ingest_date=STAMP),
                 GLOSSARY_FILE)
    (work / GLOSSARY_FILE).write_bytes(keep)

    (work / GLOSSARY_FILE).write_bytes(b"")
    expect_raise("B4 zero-byte glossary raises",
                 lambda: load_domain_glossary(work, ingest_date=STAMP),
                 "zero bytes")
    (work / GLOSSARY_FILE).write_bytes(keep)

    (work / GLOSSARY_FILE).write_bytes(b"x" * 512)
    expect_raise("B5 under-floor glossary raises naming size and floor",
                 lambda: load_domain_glossary(work, ingest_date=STAMP),
                 "512", str(GLOSSARY_MIN_BYTES))
    (work / GLOSSARY_FILE).write_bytes(keep)

    (work / GLOSSARY_FILE).write_bytes(b"\xff" * 6_000)
    expect_raise("B6 mojibake glossary raises (UTF-8 guard)",
                 lambda: load_domain_glossary(work, ingest_date=STAMP),
                 "UTF-8")
    (work / GLOSSARY_FILE).write_bytes(keep)

    (work / GLOSSARY_FILE).write_bytes(
        b"no headings here, just prose over the floor, " * 200)
    expect_raise("B7 headingless file re-raised with path prefixed",
                 lambda: load_domain_glossary(work, ingest_date=STAMP),
                 "chunking failed")

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)