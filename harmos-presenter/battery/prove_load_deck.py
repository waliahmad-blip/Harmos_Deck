"""PROOF BATTERY - load_deck.py (presenter file 5).

Runs from a script file per the standing law. Read-only on the repo;
fail-closed fixtures live in tempfile and are deleted. Exit 0 only on
all-green. Scope: THIS loader's contract (type, existence, size floor,
encoding, re-raise, deck-specific fail-closed). Chunking's own gates
are proven by chunking's battery and are not retested here.

Anchors read from the deck AT RUN TIME: marker count and marker lines
come from the file. The ten per-slide content anchors below are
tripwires proven on disk 2026-11-09 (each unique to its slide; deck
of record commit 31f08fe) - if the founder replaces the deck,
re-derive them; this battery names any that vanished.

Usage: python3 prove_load_deck.py [deck-path]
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
DEFAULT_DECK = REPO / "harmos-pitch" / "pitch-deck.md"
STAMP = "2026-11-09"  # battery-supplied; refresh.py owns real stamps

# Ten per-slide anchors (disk-proven 2026-11-09, each grep -Fc = 1).
SLIDE_ANCHORS = {
    1: "DAILY ROOT  /  BITCOIN ANCHORED",
    2: "Agentic Transactions: Zero Legal Infrastructure",
    3: "NIST 2035 Cliff",
    4: "The Sovereign Post-Quantum Trust Vault",
    5: "OpenTimestamps Bitcoin commitments remain independently "
       "verifiable forever",
    6: "Customs & Port Corridors",
    7: "HARMOS Holds All 8",
    8: "One Wedge. Six Tolls.",
    9: "SERIES A TRIGGERS",
    10: "Astrea just found the shortcut",
}


def _pkg(name: str, path: Path) -> types.ModuleType:
    """Synthetic namespace package: makes the hyphenated dir importable."""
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
loader = _mod("harmos_presenter.corpus.ingest.load_deck",
              "corpus/ingest/load_deck.py")

load_deck = loader.load_deck
DeckLoadError = loader.DeckLoadError
DECK_MIN_BYTES = loader.DECK_MIN_BYTES
DECK_TIER = loader.DECK_TIER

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
    except DeckLoadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


deck = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DECK
raw = deck.read_bytes()
text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
lines = text.split("\n")

marker_re = re.compile(r"^#\s*slide\s+(\d+)\b", re.IGNORECASE)
markers = [ln for ln in lines if marker_re.match(ln)]
marker_nums = [int(marker_re.match(ln).group(1)) for ln in markers]

# real-file battery ------------------------------------------------------
chunks = load_deck(deck, ingest_date=STAMP)
evidence = _evidence(chunks)
uids = [c.uid for c in chunks]

print(f"[obs] file={deck} bytes={len(raw)} lines={len(lines)}")
print(f"[obs] markers={len(markers)} nums={marker_nums} chunks={len(chunks)} "
      f"unique_uids={len(set(uids))} floor={DECK_MIN_BYTES} "
      f"tier={DECK_TIER!r} stamp={STAMP!r}")
print(f"[obs] first_uids={uids[:3]} slide0={'slide-0' in uids}")

check("A1 loads exactly the on-disk marker count (receipt: 10 slides)",
      len(chunks) == len(markers) == 10
      and marker_nums == list(range(1, 11)),
      f"markers={len(markers)} nums={marker_nums} chunks={len(chunks)}")

missing_markers = [m for m in markers if m not in evidence]
check(f"A2 all {len(markers)} on-disk marker lines present in chunk evidence",
      not missing_markers, f"missing: {missing_markers}")

first_content = next((ln for ln in lines if ln.strip()), "")
check("A3 no slide-0 cover chunk (first content line is a marker)",
      bool(marker_re.match(first_content)) and "slide-0" not in uids,
      f"first={first_content!r} slide0={'slide-0' in uids}")

by_uid = {c.uid: c for c in chunks}
anchor_misses = []
for n, anchor in sorted(SLIDE_ANCHORS.items()):
    if anchor not in text:
        anchor_misses.append(f"slide-{n}: anchor absent from the deck")
        continue
    chunk = by_uid.get(f"slide-{n}")
    if chunk is None or anchor not in _text_of(chunk):
        anchor_misses.append(f"slide-{n}: anchor not in its chunk")
check("A4 ten per-slide anchors each live inside their own slide chunk",
      not anchor_misses, f"misses: {anchor_misses}")

chunks2 = load_deck(deck, ingest_date=STAMP)
same = ([c.uid for c in chunks] == [c.uid for c in chunks2]
        and [_text_of(c) for c in chunks] == [_text_of(c) for c in chunks2]
        and [c.char_count for c in chunks] == [c.char_count for c in chunks2])
check("A5 deterministic: two loads, identical uid + text + char_count", same)

meta_ok = all(getattr(c, "tier", None) == DECK_TIER
              and getattr(c, "source_file", None) == str(deck)
              and getattr(c, "ingest_date", None) == STAMP for c in chunks)
check("A6 every chunk carries tier (project facts per §6), source_file, "
      "ingest_date", meta_ok)

check("A7 all uids unique", len(set(uids)) == len(uids))

bad = [c.uid for c in chunks if "\\|" in _text_of(c)]
check("A8 zero escaped pipes in chunk text (6b)", not bad,
      f"offenders: {bad[:5]}")


# fail-closed battery ----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmpdir = Path(tmp)
    (tmpdir / "empty.md").write_bytes(b"")
    (tmpdir / "small.md").write_bytes(b"x" * 512)
    (tmpdir / "mojibake.md").write_bytes(
        b"\xff" * (DECK_MIN_BYTES + 2_000))
    (tmpdir / "blank.md").write_bytes(
        b"\n" * (DECK_MIN_BYTES + 2_000))
    (tmpdir / "nodeck.md").write_text(
        "A plain prose document with no slide markers at all. " * 200,
        encoding="utf-8")

    expect_raise("B1 str path rejected with type named",
                 lambda: load_deck(str(deck), ingest_date=STAMP),
                 "pathlib.Path")
    expect_raise("B2 missing file raises naming the path",
                 lambda: load_deck(tmpdir / "nope.md", ingest_date=STAMP),
                 "no such file")
    expect_raise("B3 zero-byte file raises",
                 lambda: load_deck(tmpdir / "empty.md", ingest_date=STAMP),
                 "zero bytes")
    expect_raise("B4 under-floor file raises naming size and floor",
                 lambda: load_deck(tmpdir / "small.md", ingest_date=STAMP),
                 "512", str(DECK_MIN_BYTES))
    expect_raise("B5 invalid UTF-8 raises (mojibake guard)",
                 lambda: load_deck(tmpdir / "mojibake.md",
                                   ingest_date=STAMP),
                 "UTF-8")
    expect_raise("B6 chunker failure re-raised with path prefixed",
                 lambda: load_deck(tmpdir / "blank.md", ingest_date=STAMP),
                 "chunking failed")
    expect_raise("B7 markerless file refused as 'not a deck'",
                 lambda: load_deck(tmpdir / "nodeck.md",
                                   ingest_date=STAMP),
                 "chunking failed", "not a deck")

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)