"""HARMOS PRESENTER - TECH-NOTES LOADER.

Reads the nine technical-depth sources (VOICE_PRESENTER 6's
load_tech_notes row) and hands each to chunk_sections. File 8 of
the presenter build (VOICE_PRESENTER 3/6).

Design, binding:
1. READ-ONLY on the sources. Never writes, never rewrites, never
   "fixes" a source. Reads bytes, decodes UTF-8 strictly.
2. NINE KNOWN SOURCES across three directories - the frozen-list
   law, file 6's pattern: the source directories hold legal
   neighbors, so no directory scans; the frozen TECH_SOURCES
   list IS the contract. A tenth source enters only by a
   deliberate list edit plus battery re-run.
3. NAMESPACED IDS. Chunk.uid carries no file component, so nine
   files would collide (every one numbers its sections). Every
   source_id is prefixed with a lowercase stem: 'wire-format:5',
   'ask-contract:S1', 'models:preamble'.
4. CBOM.json IS JSON, NOT MARKDOWN (shape read from disk
   2026-11-10: a CycloneDX-style dict - bomFormat, specVersion,
   serialNumber, version, metadata, components; no headings).
   chunk_sections' documented fallback_id branch handles exactly
   this: one whole-document chunk, cited 'cbom:whole', the
   registry as a unit. NO new chunking logic (order 3.2); the
   fallback is the existing chunker's own branch, passed
   'whole' only for the JSON file.
5. FAIL CLOSED, naming every problem in one message (the
   settings.py pattern): per-file zero bytes, under-floor,
   invalid UTF-8 - each refusal names its path, size, floor. A
   ChunkingError re-raises with the path prefixed.
6. TIER 'technical depth' per VOICE_PRESENTER 6's corpus map
   (read from disk 2026-11-09).
7. ingest_date is supplied by refresh.py (the caller), never
   generated here (chunking's determinism rule: no clocks
   inside).
8. FLOORS measured from disk 2026-11-10, half-ratio policy:
   WIRE_FORMAT 56,914 -> 28,400; ASK_CONTRACT 22,801 -> 11,400;
   CBOM.json 17,832 -> 8,900; MODEL_PROMPTS 17,012 -> 8,500;
   HANDOFF 11,532 -> 5,700; QUALITY_GATE 8,498 -> 4,200;
   CONTRACT 7,930 -> 3,900; RESUME_FORMAT 7,550 -> 3,700;
   MODELS 4,571 -> 2,200.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_sections

__all__ = ["TECH_TIER", "TECH_SOURCES", "JSON_FALLBACK",
           "TechNotesLoadError", "load_tech_notes"]

TECH_TIER = "technical depth"

# (repo-relative path, cite prefix, size floor) - design notes 2/8.
TECH_SOURCES: tuple[tuple[str, str, int], ...] = (
    ("harmos-backend/docs/WIRE_FORMAT.md", "wire-format", 28_400),
    ("docs/CBOM.json", "cbom", 8_900),
    ("docs/collab/CONTRACT.md", "contract", 3_900),
    ("harmos-backend/docs/ASK_CONTRACT.md", "ask-contract", 11_400),
    ("docs/collab/QUALITY_GATE.md", "quality-gate", 4_200),
    ("docs/collab/MODELS.md", "models", 2_200),
    ("docs/collab/MODEL_PROMPTS.md", "model-prompts", 8_500),
    ("docs/collab/HANDOFF.md", "handoff", 5_700),
    ("docs/collab/RESUME_FORMAT.md", "resume-format", 3_700),
)

# The one headingless source; chunk_sections' own fallback branch
# (design note 4). Every other source chunks on its headings.
JSON_FALLBACK: dict[str, str] = {"docs/CBOM.json": "whole"}


class TechNotesLoadError(RuntimeError):
    """The tech-notes family could not be loaded honestly."""


def _read_source(path: Path, min_bytes: int, label: str) -> str:
    """One source: existence, size floor, UTF-8 - every refusal named."""
    if not path.is_file():
        raise TechNotesLoadError(f"{label}: missing known source: {path}")
    size = path.stat().st_size
    if size == 0:
        raise TechNotesLoadError(f"{label}: zero bytes - empty source")
    if size < min_bytes:
        raise TechNotesLoadError(
            f"{label}: {size} bytes is under the {min_bytes} byte "
            "floor - this is not the committed source; refusing a "
            "truncated or wrong file"
        )
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise TechNotesLoadError(
            f"{label}: not valid UTF-8 ({exc}); a mojibake source "
            "would poison every downstream chunk silently - fix the "
            "file, not the loader"
        ) from exc


def _chunk_namespaced(text: str, prefix: str, source_file: str,
                      *, ingest_date: str, max_chars: int | None,
                      fallback_id: str | None) -> list[Chunk]:
    """chunk_sections + prefix every source_id (design note 3)."""
    try:
        chunks = chunk_sections(
            text,
            source_file=source_file,
            ingest_date=ingest_date,
            tier=TECH_TIER,
            max_chars=max_chars,
            fallback_id=fallback_id,
        )
    except ChunkingError as exc:
        raise TechNotesLoadError(
            f"load_tech_notes({source_file}): chunking failed: {exc}"
        ) from exc
    return [replace(c, source_id=f"{prefix}:{c.source_id}")
            for c in chunks]


def load_tech_notes(repo_root: Path, *, ingest_date: str,
                    max_chars: int | None = None) -> list[Chunk]:
    """Load the nine tech-notes sources into namespaced chunks.

    repo_root: the repository root (the caller - refresh.py - owns
        it); the nine known relative paths live inside.
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed
        through.

    Returns chunks for all nine sources: eight markdown files as
    sections ('<prefix>:<n>', '<prefix>:preamble') and CBOM.json
    as one whole-document chunk ('cbom:whole', the existing
    chunker's fallback branch - design note 4).
    """
    label = f"load_tech_notes({repo_root})"
    if not isinstance(repo_root, Path):
        raise TechNotesLoadError(
            f"{label}: repo_root must be a pathlib.Path, got "
            f"{type(repo_root).__name__}"
        )
    if not repo_root.is_dir():
        raise TechNotesLoadError(
            f"{label}: no such directory - the repository root is "
            "missing"
        )
    out: list[Chunk] = []
    for relpath, prefix, floor in TECH_SOURCES:
        path = repo_root / relpath
        text = _read_source(path, floor, label)
        out += _chunk_namespaced(
            text, prefix, str(path),
            ingest_date=ingest_date, max_chars=max_chars,
            fallback_id=JSON_FALLBACK.get(relpath))
    return out