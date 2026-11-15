"""PROOF BATTERY - load_audit.py (presenter file 6).

Exit 0 only on all-green. Real-source smoke on the ACTUAL five
files: per-part chunk counts computed from disk (h2+h3+1 per
part), zero uid collisions across the whole family, the KUN
split proven (kun: and kun-appb: parts, six preambles total),
6b-as-written (zero escaped pipes in TABLE rows; the two
prose-math lines dispositioned). Fail-closed fixtures copy the
real tree and break one thing at a time, restoring between
breaks.

Usage: python3 prove_load_audit.py [repo-root]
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
loader = _mod("harmos_presenter.corpus.ingest.load_audit",
              "corpus/ingest/load_audit.py")

load_audit = loader.load_audit
AuditLoadError = loader.AuditLoadError
AUDIT_TIER = loader.AUDIT_TIER
AUDIT_SOURCES = loader.AUDIT_SOURCES
KUN_BRIEF_MARKER = loader.KUN_BRIEF_MARKER
KUN_REL = loader.KUN_REL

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
    except AuditLoadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def _part_counts(text: str) -> int:
    """h2 + h3 + 1 per part (all parts carry front matter)."""
    return (sum(1 for ln in text.split("\n") if ln.startswith("## "))
            + sum(1 for ln in text.split("\n") if ln.startswith("### "))
            + 1)


repo = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO

# real-file battery ------------------------------------------------------
chunks = load_audit(repo, ingest_date=STAMP)
uids = [c.uid for c in chunks]
per_prefix = {}
for c in chunks:
    p = c.source_id.split(":", 1)[0]
    per_prefix[p] = per_prefix.get(p, 0) + 1

expected = {}
for relpath, prefix, _floor in AUDIT_SOURCES:
    text = (repo / relpath).read_text(encoding="utf-8")
    if relpath == KUN_REL:
        lines = text.split("\n")
        idx = next(i for i, ln in enumerate(lines)
                   if ln.startswith(KUN_BRIEF_MARKER))
        expected["kun"] = _part_counts("\n".join(lines[:idx]))
        expected["kun-appb"] = _part_counts("\n".join(lines[idx:]))
    else:
        expected[prefix] = _part_counts(text)
total_expected = sum(expected.values())
print(f"[obs] repo={repo} chunks={len(chunks)} "
      f"expected_total={total_expected} "
      f"unique_uids={len(set(uids))} tier={AUDIT_TIER!r}")
print(f"[obs] per_prefix={per_prefix} expected={expected}")

check("A1 all five sources load; total == disk-computed expectation",
      len(chunks) == total_expected and per_prefix == expected,
      f"got {len(chunks)} vs {total_expected}; {per_prefix} vs {expected}")

check("A2 six parts present (audit, threat, kun, kun-appb, proof, "
      "pq), six preambles, KUN split proven",
      set(per_prefix) == {"audit", "threat", "kun", "kun-appb",
                          "proof", "pq"}
      and sum(1 for u in uids if u.endswith(":preamble")) == 6)

check("A3 zero uid collisions across the whole family",
      len(set(uids)) == len(uids))

chunks2 = load_audit(repo, ingest_date=STAMP)
same = ([c.uid for c in chunks] == [c.uid for c in chunks2]
        and [_text_of(c) for c in chunks] == [_text_of(c) for c in chunks2]
        and [c.char_count for c in chunks] == [c.char_count for c in chunks2])
check("A4 deterministic: two loads, identical uid + text + char_count",
      same)

meta_ok = all(c.tier == AUDIT_TIER and c.ingest_date == STAMP
              for c in chunks)
files_ok = all(any(c.source_file.endswith(rel)
                   for rel, _, _ in AUDIT_SOURCES) for c in chunks)
check("A5 every chunk carries tier 'project facts', a real "
      "source_file, ingest_date", meta_ok and files_ok)

table_pipes = [c.uid for c in chunks
               if any(ln.lstrip().startswith("|") and "\\|" in ln
                      for ln in _text_of(c).split("\n"))]
check("A6 6b as written: zero escaped pipes in TABLE rows across all "
      "five sources", not table_pipes, f"offenders: {table_pipes[:5]}")

prose_math_lines = sum(
    1 for c in chunks if c.uid.startswith("kun-appb:")
    for ln in _text_of(c).split("\n") if "\\|" in ln)
check("A7 the two KUN prose-math escaped-pipe lines dispositioned "
      "(in kun-appb text, never in table rows; 2 lines carrying 6 "
      "occurrences - line 410 x2, line 426 x4)", prose_math_lines == 2,
      f"prose-math lines={prose_math_lines}")

anchors = [
    ("audit:", "zero ASK receipts"),
    ("threat:", "Row IDs are stable"),
    ("kun:", "truth does not contradict truth"),
    ("kun-appb:", "Hand this whole document to the implementing AI"),
    ("proof:", "ACCEPTED for the current circuit"),
    ("pq:", "after completing the project"),
]
misses = [f"{p}{a}" for p, a in anchors
          if not any(c.uid.startswith(p) and a in _norm(_text_of(c))
                     for c in chunks)]
check("A8 six content anchors land in their own parts (normalized "
      "matching)", not misses, f"missing: {misses}")

# fail-closed battery ----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp) / "repo"
    for rel, _, _ in AUDIT_SOURCES:
        dest = work / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(repo / rel, dest)

    expect_raise("B1 str root rejected with type named",
                 lambda: load_audit(str(repo), ingest_date=STAMP),
                 "pathlib.Path")
    expect_raise("B2 missing root raises",
                 lambda: load_audit(Path(tmp) / "nope",
                                   ingest_date=STAMP),
                 "no such directory")

    keep_audit = (work / "harmos-backend/docs/AUDIT.md").read_bytes()
    (work / "harmos-backend/docs/AUDIT.md").unlink()
    expect_raise("B3 missing known source refused, named",
                 lambda: load_audit(work, ingest_date=STAMP),
                 "AUDIT.md")
    (work / "harmos-backend/docs/AUDIT.md").write_bytes(keep_audit)

    tp = work / "harmos-backend/THREAT_MODEL.md"
    keep_tp = tp.read_bytes()
    tp.write_bytes(b"")
    expect_raise("B4 zero-byte source raises",
                 lambda: load_audit(work, ingest_date=STAMP),
                 "zero bytes")
    tp.write_bytes(keep_tp)

    pp = work / "docs/DECISIONS/PROOF-SYSTEM.md"
    keep_pp = pp.read_bytes()
    pp.write_bytes(b"x" * 512)
    expect_raise("B5 under-floor source raises naming size and floor",
                 lambda: load_audit(work, ingest_date=STAMP),
                 "512", "2000")
    pp.write_bytes(keep_pp)

    kp = work / KUN_REL
    keep_kp = kp.read_bytes()
    kp.write_bytes(b"\xff" * 32_000)
    expect_raise("B6 mojibake source raises (UTF-8 guard)",
                 lambda: load_audit(work, ingest_date=STAMP),
                 "UTF-8")
    kp.write_bytes(keep_kp)

    kun_lines = keep_kp.decode("utf-8").split("\n")
    stripped = "\n".join(ln for ln in kun_lines
                         if not ln.startswith(KUN_BRIEF_MARKER))
    kp.write_text(stripped, encoding="utf-8")
    expect_raise("B7 KUN without the split marker is a named refusal",
                 lambda: load_audit(work, ingest_date=STAMP),
                 "split contract broke")
    kp.write_bytes(keep_kp)

    tp.write_bytes(b"\n" * 19_500)
    expect_raise("B8 chunker failure re-raised with path prefixed",
                 lambda: load_audit(work, ingest_date=STAMP),
                 "chunking failed")
    tp.write_bytes(keep_tp)

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)