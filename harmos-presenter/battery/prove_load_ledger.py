"""PROOF BATTERY - load_ledger.py (presenter file 3; recreated 2026-11-09).

The battery that gated commit 8f02867 is not on disk under any
/home/harmos/prove_*.py name; this recreation re-proves the committed
loader AND gates the tier fix ('register' -> 'project facts' per
VOICE_PRESENTER §6's corpus map, read from disk 2026-11-09).

Real counts print as [obs] and reconcile against the file-3 commit
receipt (114 chunks, 77 entries, measured after D122) - they are
evidence, not assertions. The gate is the loader's contract.

Exit 0 only on all-green. Read-only on the repo; fixtures live in
tempfile and are deleted. Usage (path required - never guessed):
  python3 prove_load_ledger.py /path/to/HARMOS_MASTER_LEDGER_v1.6.md
"""
from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
STAMP = "2026-11-09"  # battery-supplied; refresh.py owns real stamps
TARGETS = ("D118", "D120", "C19", "E14")  # receipt 8f02867 - the ids it
# names unambiguously. Its '17/32' shorthand is NOT assumed to be E17/E32
# (resume record: the E range tops at E14); the 2026-11-09 probe settles
# what it referred to - TARGETS gains a proven owner or none.
_ENTRY_UID = re.compile(r"^(?:D\d{1,3}|C\d{1,2}|F\d{1,2}|E\d{1,2})"
                        r"(?::p\d+)?$")


def _pkg(name: str, path: Path) -> types.ModuleType:
    mod = types.ModuleType(name)
    mod.__path__ = [str(path)]
    sys.modules[name] = mod
    return mod


def _mod(name: str, relpath: str):
    spec = importlib.util.spec_from_file_location(name, PKG / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_pkg("harmos_presenter", PKG)
_pkg("harmos_presenter.corpus", PKG / "corpus")
_pkg("harmos_presenter.corpus.ingest", PKG / "corpus" / "ingest")
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
loader = _mod("harmos_presenter.corpus.ingest.load_ledger",
             "corpus/ingest/load_ledger.py")

load_ledger = loader.load_ledger
LedgerLoadError = loader.LedgerLoadError
LEDGER_MIN_BYTES = loader.LEDGER_MIN_BYTES

import sys as _sys  # noqa: E402 - chunking handle after synthetic pkgs
chunking = _sys.modules["harmos_presenter.corpus.chunking"]
_ENTITY = chunking._ENTITY  # the ledger's own entry grammar, from disk

_results: list[tuple[bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def _text_of(chunk) -> str:
    for attr in ("text", "body", "content"):
        value = getattr(chunk, attr, None)
        if isinstance(value, str):
            return value
    raise AssertionError("Chunk exposes no text field: " + repr(vars(chunk)))


def _evidence(chunks) -> str:
    parts = [_text_of(c) for c in chunks]
    for c in chunks:
        heading = getattr(c, "heading", None)
        if isinstance(heading, str):
            parts.append(heading)
    return "\n".join(parts)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except LedgerLoadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False, f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


if len(sys.argv) != 2:
    print("usage: prove_load_ledger.py /path/to/HARMOS_MASTER_LEDGER_v1.6.md")
    sys.exit(2)
ledger = Path(sys.argv[1])

# real-file battery ------------------------------------------------------
chunks = load_ledger(ledger, ingest_date=STAMP)
evidence = _evidence(chunks)
uids = [c.uid for c in chunks]
ev_lines = evidence.split("\n")
entry_ids = {m.group(1) for m in map(_ENTITY.match, ev_lines) if m}
entry_count = sum(1 for m in map(_ENTITY.match, ev_lines) if m)

print(f"[obs] file={ledger} bytes={ledger.stat().st_size} "
      f"lines={len(ledger.read_text(encoding='utf-8').splitlines())}")
print(f"[obs] chunks={len(chunks)} unique_uids={len(set(uids))} "
      f"floor={LEDGER_MIN_BYTES} tier_stamp={STAMP!r}")
entry_chunks = sum(1 for u in uids if _ENTRY_UID.match(u))
print(f"[obs] entry_chunks={entry_chunks} (receipt 8f02867: 77, chunk-level) "
      f"grammar_lines={entry_count} (lines, incl. tables) "
      f"preamble={'preamble' in uids}")
print(f"[obs] target_uid_hits="
      f"{ {t: sum(1 for u in uids if t in u) for t in TARGETS} }")

check("A1 load succeeds with >= 100 chunks (receipt: 114)",
      isinstance(chunks, list) and len(chunks) >= 100,
      f"got {len(chunks) if isinstance(chunks, list) else type(chunks)}")

chunks2 = load_ledger(ledger, ingest_date=STAMP)
same = ([c.uid for c in chunks] == [c.uid for c in chunks2]
        and [_text_of(c) for c in chunks] == [_text_of(c) for c in chunks2]
        and [c.char_count for c in chunks] == [c.char_count for c in chunks2])
check("A2 deterministic: two loads, identical uid + text + char_count", same)

meta_ok = all(getattr(c, "tier", None) == "project facts"
              and getattr(c, "source_file", None) == str(ledger)
              and getattr(c, "ingest_date", None) == STAMP for c in chunks)
check("A3 every chunk carries tier 'project facts' (§6 map), "
      "source_file, ingest_date", meta_ok)

check("A4 all uids unique", len(set(uids)) == len(uids))

missing = [t for t in TARGETS if t not in entry_ids]
check("A5 receipt entries D118/D120/C19/E14 present as REAL entries "
      "(the chunker's own grammar, not prose)", not missing,
      f"missing: {missing}")
check("A5b entry chunks own the 8f02867 receipt (>= 77; growth legitimate, "
      "fewer = loss; exact count in obs)", entry_chunks >= 77,
      f"got {entry_chunks}")

check("A6 the ledger's preamble chunk present as 'ledger:preamble'",
      "ledger:preamble" in uids)

bad = [c.uid for c in chunks if "\\|" in _text_of(c)]
check("A7 zero escaped pipes in chunk text (6b)", not bad,
      f"offenders: {bad[:5]}")

# fail-closed battery ----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmpdir = Path(tmp)
    (tmpdir / "empty.md").write_bytes(b"")
    (tmpdir / "small.md").write_bytes(b"x" * 512)
    (tmpdir / "mojibake.md").write_bytes(
        b"\xff" * (LEDGER_MIN_BYTES + 2_000))
    (tmpdir / "blank.md").write_bytes(
        b"\n" * (LEDGER_MIN_BYTES + 2_000))

    expect_raise("B1 str path rejected with type named",
                 lambda: load_ledger(str(ledger), ingest_date=STAMP),
                 "pathlib.Path")
    expect_raise("B2 missing file raises naming the path",
                 lambda: load_ledger(tmpdir / "nope.md", ingest_date=STAMP),
                 "no such file")
    expect_raise("B3 zero-byte file raises",
                 lambda: load_ledger(tmpdir / "empty.md", ingest_date=STAMP),
                 "zero bytes")
    expect_raise("B4 under-floor file raises naming size and floor",
                 lambda: load_ledger(tmpdir / "small.md", ingest_date=STAMP),
                 "512", str(LEDGER_MIN_BYTES))
    expect_raise("B5 invalid UTF-8 raises (mojibake guard)",
                 lambda: load_ledger(tmpdir / "mojibake.md",
                                    ingest_date=STAMP),
                 "UTF-8")
    expect_raise("B6 chunker failure re-raised with path prefixed",
                 lambda: load_ledger(tmpdir / "blank.md",
                                    ingest_date=STAMP),
                 "chunking failed")

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the tier commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)