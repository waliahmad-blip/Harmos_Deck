"""PROOF BATTERY - load_blueprint.py (presenter file 4).

Runs from a script file per the standing law. Read-only on the repo;
fail-closed fixtures live in tempfile and are deleted. Exit 0 only on
all-green. Scope: THIS loader's contract (type, existence, size floor,
encoding, re-raise, determinism, content coverage, metadata, 6b pipes).
Chunking's own gates (max_chars sanity, uid collision) are proven by
chunking's battery and are not retested here.

A2's h1 line and A3 probe chunk_sections' handling of front matter. If
they go red, the finding belongs to the chunker - do not patch the
loader to make them green.

Usage: python3 prove_load_blueprint.py [blueprint-path]
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
DEFAULT_BLUEPRINT = REPO / "docs" / "BLUEPRINT.v2.md"
STAMP = "2026-11-09"  # battery-supplied; refresh.py owns real stamps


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
loader = _mod("harmos_presenter.corpus.ingest.load_blueprint",
              "corpus/ingest/load_blueprint.py")

load_blueprint = loader.load_blueprint
BlueprintLoadError = loader.BlueprintLoadError
BLUEPRINT_MIN_BYTES = loader.BLUEPRINT_MIN_BYTES
BLUEPRINT_TIER = loader.BLUEPRINT_TIER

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


blueprint = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_BLUEPRINT
raw = blueprint.read_bytes()
text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
lines = text.split("\n")

# real-file battery ------------------------------------------------------
chunks = load_blueprint(blueprint, ingest_date=STAMP)
evidence = _evidence(chunks)
uids = [c.uid for c in chunks]

print(f"[obs] file={blueprint} bytes={len(raw)} lines={len(lines)}")
print(f"[obs] chunks={len(chunks)} unique_uids={len(set(uids))} "
      f"floor={BLUEPRINT_MIN_BYTES} tier={BLUEPRINT_TIER!r} stamp={STAMP!r}")
print(f"[obs] table_rows={sum(1 for ln in lines if ln.startswith('|'))}")
print(f"[obs] preamble_uid_present="
      f"{any('preamble' in u for u in uids)} first_uids={uids[:3]}")

check("A1 load succeeds with >= 15 sections (14 '##' + 1 '###')",
      isinstance(chunks, list) and len(chunks) >= 15,
      f"got {len(chunks) if isinstance(chunks, list) else type(chunks)}")

headings = [ln for ln in lines if ln.startswith("# ")
            or ln.startswith("## ") or ln.startswith("### ")]
missing = [h for h in headings if h.lstrip("#").strip() not in evidence]
check(f"A2 all {len(headings)} on-disk headings present in chunk evidence",
      not missing, f"missing: {missing[:5]}")

first_h2 = next((i for i, ln in enumerate(lines) if ln.startswith("## ")),
                len(lines))
front = [ln for ln in lines[:first_h2]
         if ln.strip() and not set(ln.strip()) <= {"-"}]
lost = [ln for ln in front if ln not in evidence]
check(f"A3 all {len(front)} front-matter lines present in chunk evidence",
      not lost, f"lost: {lost[:5]}")

chunks2 = load_blueprint(blueprint, ingest_date=STAMP)
same = ([c.uid for c in chunks] == [c.uid for c in chunks2]
        and [_text_of(c) for c in chunks] == [_text_of(c) for c in chunks2]
        and [c.char_count for c in chunks] == [c.char_count for c in chunks2])
check("A4 deterministic: two loads, identical uid + text + char_count", same)

meta_ok = all(getattr(c, "tier", None) == BLUEPRINT_TIER
              and getattr(c, "source_file", None) == str(blueprint)
              and getattr(c, "ingest_date", None) == STAMP for c in chunks)
check("A5 every chunk carries tier, source_file, ingest_date", meta_ok)

bad = [c.uid for c in chunks if "\\|" in _text_of(c)]
check("A6 zero escaped pipes in chunk text (6b)", not bad,
      f"offenders: {bad[:5]}")

check("A7 all uids unique", len(set(uids)) == len(uids))


# fail-closed battery ---------------------------------------------------
def expect_raise(name, fn, *needles):
    try:
        fn()
    except BlueprintLoadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


with tempfile.TemporaryDirectory() as tmp:
    tmpdir = Path(tmp)
    (tmpdir / "empty.md").write_bytes(b"")
    (tmpdir / "small.md").write_bytes(b"x" * 512)
    (tmpdir / "mojibake.md").write_bytes(
        b"\xff" * (BLUEPRINT_MIN_BYTES + 2_000))
    (tmpdir / "blank.md").write_bytes(
        b"\n" * (BLUEPRINT_MIN_BYTES + 2_000))

    expect_raise("B1 str path rejected with type named",
                 lambda: load_blueprint(str(blueprint), ingest_date=STAMP),
                 "pathlib.Path")
    expect_raise("B2 missing file raises naming the path",
                 lambda: load_blueprint(tmpdir / "nope.md",
                                       ingest_date=STAMP),
                 "no such file")
    expect_raise("B3 zero-byte file raises",
                 lambda: load_blueprint(tmpdir / "empty.md",
                                       ingest_date=STAMP),
                 "zero bytes")
    expect_raise("B4 under-floor file raises naming size and floor",
                 lambda: load_blueprint(tmpdir / "small.md",
                                       ingest_date=STAMP),
                 "512", str(BLUEPRINT_MIN_BYTES))
    expect_raise("B5 invalid UTF-8 raises (mojibake guard)",
                 lambda: load_blueprint(tmpdir / "mojibake.md",
                                       ingest_date=STAMP),
                 "UTF-8")
    expect_raise("B6 chunker failure re-raised with path prefixed",
                 lambda: load_blueprint(tmpdir / "blank.md",
                                       ingest_date=STAMP),
                 "chunking failed")

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)