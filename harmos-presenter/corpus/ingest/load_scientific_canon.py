"""HARMOS PRESENTER - SCIENTIFIC-CANON LOADER.

Reads the two canon dossiers (docs/DOSSIERS/canon/scientific-
canon-2027.md and kun-equation-2027.md) and hands each to
chunk_sections. Loader 9d of the presenter build (domain-
knowledge order, Part 3; VOICE_PRESENTER 6).

Design, binding (mirrors load_market_data.py, loader 9b):
1. READ-ONLY on the dossiers. Never writes, never rewrites, never
   "fixes" a source. Reads bytes, decodes UTF-8 strictly.
2. KNOWN NAMES, NEVER A GLOB. This loader owns exactly TWO files.
   The third canon resident, domain-glossary-2027.md, is loader
   9c's input - an expected neighbor here: present, never read,
   never a stray. Any other file in the directory is refused,
   named. A known name missing is refused, named.
3. NAMESPACED IDS. Chunk.uid carries no file component, so the
   two dossiers would collide (numbered sections both count from
   1). Every source_id is prefixed with its file stem:
   'scientific-canon-2027:1', 'kun-equation-2027:6' - the cite
   names the file and the section in one handle.
4. FAIL CLOSED, naming every problem in one message (the
   settings.py pattern): directory-level first (missing tree,
   file-as-dir, missing knowns, strays), then per-file: zero
   bytes, under-floor, invalid UTF-8. ChunkingError re-raises
   with the path prefixed.
5. TIER 'canon' per VOICE_PRESENTER 6 and the dossiers' own
   headers (Tier | canon, battery-enforced 2026-11-10).
6. ingest_date is supplied by refresh.py (the caller), never
   generated here (chunking's determinism rule: no clocks
   inside).
7. FLOORS measured from disk 2026-11-10, half-ratio policy:
   scientific-canon-2027.md 7,460 bytes -> 3,500;
   kun-equation-2027.md 9,558 bytes -> 4,500.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_sections

__all__ = ["CANON_FILES", "CANON_TIER", "ALLOWED_RESIDENTS",
           "ScientificCanonLoadError", "load_scientific_canon"]

CANON_TIER = "canon"

# Known names -> size floors in bytes (design note 7).
CANON_FILES: dict[str, int] = {
    "scientific-canon-2027.md": 3_500,
    "kun-equation-2027.md": 4_500,
}

# The glossary lives in the same directory but belongs to loader
# 9c: present, expected, never read here (design note 2).
ALLOWED_RESIDENTS = frozenset(CANON_FILES) | {"domain-glossary-2027.md"}


class ScientificCanonLoadError(RuntimeError):
    """The scientific-canon set could not be loaded honestly."""


def _scan_dir(canon_dir: Path) -> None:
    """Fail closed on directory-level problems, naming every one."""
    if not canon_dir.exists():
        raise ScientificCanonLoadError(
            f"load_scientific_canon({canon_dir}): no such directory - "
            "the canon dossier tree is missing"
        )
    if not canon_dir.is_dir():
        raise ScientificCanonLoadError(
            f"load_scientific_canon({canon_dir}): a file, not the canon "
            "directory"
        )
    problems: list[str] = []
    for name in CANON_FILES:
        if not (canon_dir / name).is_file():
            problems.append(f"missing known dossier: {name}")
    for stray in sorted(canon_dir.glob("*.md")):
        if stray.name not in ALLOWED_RESIDENTS:
            problems.append(
                "unknown file refused (add it deliberately or remove "
                f"it): {stray.name}"
            )
    if problems:
        raise ScientificCanonLoadError(
            f"load_scientific_canon({canon_dir}): " + "; ".join(problems)
        )


def _load_one(path: Path, min_bytes: int, *, ingest_date: str,
              max_chars: int | None) -> list[Chunk]:
    """One dossier: read-only, UTF-8-strict, size-floored, namespaced."""
    label = f"load_scientific_canon({path})"
    size = path.stat().st_size
    if size == 0:
        raise ScientificCanonLoadError(f"{label}: zero bytes - empty "
                                      "dossier")
    if size < min_bytes:
        raise ScientificCanonLoadError(
            f"{label}: {size} bytes is under the {min_bytes} byte floor "
            "- this is not the committed dossier; refusing a truncated "
            "or wrong file"
        )
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ScientificCanonLoadError(
            f"{label}: not valid UTF-8 ({exc}); a mojibake dossier "
            "would poison every downstream chunk silently - fix the "
            "file, not the loader"
        ) from exc
    stem = path.name[:-3]
    try:
        chunks = chunk_sections(
            text,
            source_file=str(path),
            ingest_date=ingest_date,
            tier=CANON_TIER,
            max_chars=max_chars,
        )
    except ChunkingError as exc:
        raise ScientificCanonLoadError(
            f"{label}: chunking failed: {exc}") from exc
    return [replace(c, source_id=f"{stem}:{c.source_id}") for c in chunks]


def load_scientific_canon(canon_dir: Path, *, ingest_date: str,
                          max_chars: int | None = None) -> list[Chunk]:
    """Load the two canon dossiers into namespaced section chunks.

    canon_dir: the directory docs/DOSSIERS/canon/ (the caller -
        refresh.py - owns the path). Exactly two files are read,
        by name; the glossary (loader 9c's) is an expected
        neighbor, never read.
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed
        through.

    Returns chunk_sections' chunks per file, every source_id
    prefixed with its file stem: 'scientific-canon-2027:4' cites
    that file's section 4; '<stem>:preamble' the front matter.
    """
    if not isinstance(canon_dir, Path):
        raise ScientificCanonLoadError(
            f"load_scientific_canon({canon_dir}): canon_dir must be a "
            f"pathlib.Path, got {type(canon_dir).__name__}"
        )
    _scan_dir(canon_dir)
    out: list[Chunk] = []
    for name, floor in CANON_FILES.items():
        out.extend(_load_one(canon_dir / name, floor,
                             ingest_date=ingest_date, max_chars=max_chars))
    return out