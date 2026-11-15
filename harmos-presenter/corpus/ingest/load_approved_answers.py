"""HARMOS PRESENTER - APPROVED-ANSWERS LOADER.

Reads the four approved-answers sources (VOICE_PRESENTER 6's
load_approved_answers row: the two founder dossiers received
2026-11-08 and their QA banks) and hands each to chunk_sections.
File 9 of the presenter build (VOICE_PRESENTER 3/6) - the last
loader; with it, all nine ingest sources of the corpus map are
wired.

Design, binding:
1. READ-ONLY on the sources. Never writes, never rewrites, never
   "fixes" a source. Reads bytes, decodes UTF-8 strictly.
2. FOUR KNOWN FILES at the docs/DOSSIERS/ root - the contract is
   exact: the root holds these four .md files and the two legal
   subdirectories (market/, canon/ - other loaders' inputs,
   never scanned here). A missing known is refused, named; a
   stray .md at the root is refused, named; a fifth file enters
   only by a deliberate list edit plus battery re-run.
3. NAMESPACED IDS. Chunk.uid carries no file component, so four
   files would collide. Every source_id is prefixed:
   'wali-ahmad:2' cites wali-ahmad.md section 2; 'qa-bank-noorish:X' cites
   that bank's hostile/press section; '<stem>:preamble' the
   front matter of each.
4. ALL FOUR ARE ##-SHAPED (read from disk 2026-11-10): the
   dossiers carry their fact sections, the QA banks carry
   installments as ## with ### subsections, questions live in
   tables inside sections. chunk_sections handles them as-is;
   the fallback branch is NOT used here; no new chunking logic
   (order 3.2).
5. FAIL CLOSED, naming every problem in one message (the
   settings.py pattern): directory-level first, then per-file:
   zero bytes, under-floor, invalid UTF-8. A ChunkingError
   re-raises with the path prefixed.
6. TIER 'approved answers' per VOICE_PRESENTER 6's corpus map
   (read from disk 2026-11-09). The banks' own Rules rows bind
   every answer (C19, VOICE_PRESENTER 8) - enforcement lives in
   guards.py (file 18), not here; this loader only delivers the
   text intact.
7. ingest_date is supplied by refresh.py (the caller), never
   generated here (chunking's determinism rule: no clocks
   inside).
8. FLOORS measured from disk 2026-11-10, half-ratio policy:
   wali-ahmad.md 6,444 -> 3,200; noorish-sabah.md 3,991 ->
   1,900; qa-bank-wali.md 21,723 -> 10,800; qa-bank-noorish.md
   21,419 -> 10,700.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_sections

__all__ = ["APPROVED_TIER", "APPROVED_FILES", "ApprovedAnswersLoadError",
           "load_approved_answers"]

APPROVED_TIER = "approved answers"

# Known names -> size floors in bytes (design note 8).
APPROVED_FILES: dict[str, int] = {
    "wali-ahmad.md": 3_200,
    "noorish-sabah.md": 1_900,
    "qa-bank-wali.md": 10_800,
    "qa-bank-noorish.md": 10_700,
    "protocol-contacts.md": 3_000,
}


class ApprovedAnswersLoadError(RuntimeError):
    """The approved-answers set could not be loaded honestly."""


def _scan_dir(dossiers_dir: Path) -> None:
    """Fail closed on directory-level problems, naming every one.

    The root-level glob is exact here: the directory's .md
    residents are precisely the four known files (design note 2).
    """
    if not dossiers_dir.exists():
        raise ApprovedAnswersLoadError(
            f"load_approved_answers({dossiers_dir}): no such directory "
            "- the dossiers tree is missing"
        )
    if not dossiers_dir.is_dir():
        raise ApprovedAnswersLoadError(
            f"load_approved_answers({dossiers_dir}): a file, not the "
            "dossiers directory"
        )
    problems: list[str] = []
    for name in APPROVED_FILES:
        if not (dossiers_dir / name).is_file():
            problems.append(f"missing known file: {name}")
    known = set(APPROVED_FILES)
    for stray in sorted(dossiers_dir.glob("*.md")):
        if stray.name not in known:
            problems.append(
                "unknown file refused (add it deliberately or remove "
                f"it): {stray.name}"
            )
    if problems:
        raise ApprovedAnswersLoadError(
            f"load_approved_answers({dossiers_dir}): "
            + "; ".join(problems)
        )


def _load_one(path: Path, min_bytes: int, *, ingest_date: str,
              max_chars: int | None) -> list[Chunk]:
    """One source: read-only, UTF-8-strict, size-floored, namespaced."""
    label = f"load_approved_answers({path})"
    size = path.stat().st_size
    if size == 0:
        raise ApprovedAnswersLoadError(f"{label}: zero bytes - empty "
                                       "source")
    if size < min_bytes:
        raise ApprovedAnswersLoadError(
            f"{label}: {size} bytes is under the {min_bytes} byte floor "
            "- this is not the committed source; refusing a truncated "
            "or wrong file"
        )
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ApprovedAnswersLoadError(
            f"{label}: not valid UTF-8 ({exc}); a mojibake source would "
            "poison every approved answer downstream - fix the file, "
            "not the loader"
        ) from exc
    stem = path.name[:-3]
    try:
        chunks = chunk_sections(
            text,
            source_file=str(path),
            ingest_date=ingest_date,
            tier=APPROVED_TIER,
            max_chars=max_chars,
        )
    except ChunkingError as exc:
        raise ApprovedAnswersLoadError(
            f"{label}: chunking failed: {exc}") from exc
    return [replace(c, source_id=f"{stem}:{c.source_id}") for c in chunks]


def load_approved_answers(dossiers_dir: Path, *, ingest_date: str,
                           max_chars: int | None = None) -> list[Chunk]:
    """Load the four approved-answers sources into namespaced chunks.

    dossiers_dir: the directory docs/DOSSIERS/ (the caller -
        refresh.py - owns the path). Exactly four root-level .md
        files are read, by name; market/ and canon/ are other
        loaders' inputs, never touched.
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed
        through.

    Returns chunk_sections' chunks per file, every source_id
    prefixed with the file stem: 'wali-ahmad:1' cites wali-ahmad.md
    section 1; 'qa-wali:A' the academic section; '<stem>:preamble'
    the front matter.
    """
    if not isinstance(dossiers_dir, Path):
        raise ApprovedAnswersLoadError(
            f"load_approved_answers({dossiers_dir}): dossiers_dir must "
            f"be a pathlib.Path, got {type(dossiers_dir).__name__}"
        )
    _scan_dir(dossiers_dir)
    out: list[Chunk] = []
    for name, floor in APPROVED_FILES.items():
        out.extend(_load_one(dossiers_dir / name, floor,
                             ingest_date=ingest_date,
                             max_chars=max_chars))
    return out