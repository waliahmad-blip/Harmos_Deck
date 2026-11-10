"""HARMOS PRESENTER - DOMAIN-GLOSSARY LOADER.

Reads the domain glossary (docs/DOSSIERS/canon/domain-glossary-
2027.md) and hands it to chunk_sections. Loader 9c of the
presenter build (domain-knowledge order, Part 3; VOICE_PRESENTER
6). Single file, on purpose: the glossary is its own tier and
its own loader - never globbed with the canon files (9d reads
scientific-canon and kun-equation only), never mixed into the
market set (9b).

Design, binding (mirrors load_deck.py / load_market_data.py):
1. READ-ONLY on the dossier. Never writes, never rewrites, never
   "fixes" the source. Reads bytes, decodes UTF-8 strictly.
2. FAIL CLOSED on shape, not just existence: missing raises;
   zero bytes raise; under-floor raises naming path, size and
   floor; invalid UTF-8 raises (a mojibake glossary would poison
   every definition downstream).
3. TIER 'glossary' per VOICE_PRESENTER 6 and the dossier's own
   header (Tier | glossary, battery-enforced 2026-11-10).
   Glossary questions ride the BM25 side of the hybrid (order
   2.1.2) - the tier label is what routes them.
4. NAMESPACED IDS: Chunk.uid carries no file component, so the
   glossary's numbered sections would collide with any other
   file's. Every source_id is prefixed with the file stem:
   'domain-glossary-2027:4' cites section 4 of the glossary.
5. ingest_date is supplied by refresh.py (the caller), never
   generated here (chunking's determinism rule: no clocks
   inside).
6. FLOOR 4,000 bytes: half of the dossier's 9,132 measured at
   commit 2a57b19 (2026-11-10), the half-ratio policy.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_sections

__all__ = ["GLOSSARY_FILE", "GLOSSARY_MIN_BYTES", "GLOSSARY_TIER",
           "GlossaryLoadError", "load_domain_glossary"]

GLOSSARY_FILE = "domain-glossary-2027.md"
GLOSSARY_MIN_BYTES = 4_000
GLOSSARY_TIER = "glossary"


class GlossaryLoadError(RuntimeError):
    """The domain glossary could not be loaded honestly."""


def load_domain_glossary(canon_dir: Path, *, ingest_date: str,
                          max_chars: int | None = None) -> list[Chunk]:
    """Load the domain glossary into namespaced section chunks.

    canon_dir: the directory docs/DOSSIERS/canon/ (the caller -
        refresh.py - owns the path; the loader reads exactly one
        file from it, by name, never a glob).
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed
        through.

    Returns chunk_sections' chunks, every source_id prefixed
    'domain-glossary-2027:': numbered sections cite as
    '<stem>:<n>', the front matter as '<stem>:preamble'.
    """
    label = f"load_domain_glossary({canon_dir})"
    if not isinstance(canon_dir, Path):
        raise GlossaryLoadError(
            f"{label}: canon_dir must be a pathlib.Path, "
            f"got {type(canon_dir).__name__}"
        )
    if not canon_dir.is_dir():
        raise GlossaryLoadError(
            f"{label}: no such directory - the canon dossier tree "
            "is missing"
        )
    path = canon_dir / GLOSSARY_FILE
    if not path.is_file():
        raise GlossaryLoadError(
            f"{label}: {GLOSSARY_FILE} is missing from {canon_dir} - "
            "the glossary is a known file, refused by name"
        )
    size = path.stat().st_size
    if size == 0:
        raise GlossaryLoadError(f"{label}: zero bytes - empty glossary")
    if size < GLOSSARY_MIN_BYTES:
        raise GlossaryLoadError(
            f"{label}: {size} bytes is under the {GLOSSARY_MIN_BYTES} "
            "byte floor - this is not the committed glossary; "
            "refusing a truncated or wrong file"
        )
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GlossaryLoadError(
            f"{label}: not valid UTF-8 ({exc}); a mojibake glossary "
            "would poison every downstream definition silently - fix "
            "the file, not the loader"
        ) from exc
    stem = GLOSSARY_FILE[:-3]
    try:
        chunks = chunk_sections(
            text,
            source_file=str(path),
            ingest_date=ingest_date,
            tier=GLOSSARY_TIER,
            max_chars=max_chars,
        )
    except ChunkingError as exc:
        raise GlossaryLoadError(f"{label}: chunking failed: {exc}") from exc
    return [replace(c, source_id=f"{stem}:{c.source_id}") for c in chunks]