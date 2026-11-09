"""HARMOS PRESENTER - BLUEPRINT LOADER.

Reads the v2 project blueprint from disk, hands it to chunk_sections,
and returns chunks. File 4 of the presenter build (VOICE_PRESENTER §3).

Design, binding (mirrors load_ledger.py, file 3):
1. READ-ONLY on the blueprint. The loader never writes, never rewrites,
   never "fixes" the source. It reads bytes, decodes UTF-8 strictly
   (a mojibake blueprint would poison every downstream chunk silently).
2. FAIL CLOSED on shape, not just existence. A blueprint under a minimum
   size is not the blueprint - a truncated or wrong file raises, naming
   the path, the size, and the floor. Empty raises. Missing raises.
3. TIER 'blueprint-draft', anchored to the document's own header
   (Status: DRAFT, awaiting Gate B1; read from disk 2026-11-09). The
   blueprint's own Authority note says the master ledger wins on
   conflict, so it loads one confidence class below 'register'. When
   Gate B1 approves the document, or if VOICE_PRESENTER fixes a tier
   vocabulary, this constant is the one line to change.
4. The chunker owns the cutting (chunk_sections: '##' and '###'
   boundaries). This loader owns: existence, encoding, size floor, tier
   label, and the hand-off. A ChunkingError from the chunker is
   re-raised with the blueprint path prefixed - the operator must know
   which file failed, not just that something did.
5. The front matter (title, Status, Authority note) is expected
   content, not noise - the proof battery asserts it survives into
   chunks. If the chunker ever drops it, the battery goes red and the
   fix belongs to chunking, never to this loader (no stripping, no
   special-casing; same rule as the ledger's preamble in file 3).
6. ingest_date is supplied by refresh.py (the caller), never generated
   here (chunking's determinism rule: no clocks inside).
7. The anchor of record at build time is the working-tree copy
   (docs/BLUEPRINT.v2.md, in flight with uncommitted insertions).
   refresh.py reads whatever is on disk at ingest time and re-proves;
   re-run the battery after Gate B1 or any deck / Container-2 edit.
"""
from __future__ import annotations

from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_sections

__all__ = ["BLUEPRINT_MIN_BYTES", "BLUEPRINT_TIER", "BlueprintLoadError",
           "load_blueprint"]

BLUEPRINT_MIN_BYTES = 10_000
BLUEPRINT_TIER = "blueprint-draft"


class BlueprintLoadError(RuntimeError):
    """The blueprint could not be loaded honestly. Names path, size, floor."""


def load_blueprint(blueprint_path: Path, *, ingest_date: str,
                   max_chars: int | None = None) -> list[Chunk]:
    """Load the v2 blueprint into section chunks.

    blueprint_path: absolute path to docs/BLUEPRINT.v2.md (the caller -
        refresh.py - owns the path; settings has no blueprint slot).
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed through.

    Returns chunk_sections' chunks: one per '##'/'###' section plus
    whatever chunk_sections does with front matter - the battery
    proves no content is silently dropped.
    """
    label = f"load_blueprint({blueprint_path})"
    if not isinstance(blueprint_path, Path):
        raise BlueprintLoadError(
            f"{label}: blueprint_path must be a pathlib.Path, "
            f"got {type(blueprint_path).__name__}"
        )
    if not blueprint_path.is_file():
        raise BlueprintLoadError(
            f"{label}: no such file - the v2 blueprint is missing; "
            "refusing to present a design that is not on disk"
        )
    size = blueprint_path.stat().st_size
    if size == 0:
        raise BlueprintLoadError(f"{label}: zero bytes - empty blueprint")
    if size < BLUEPRINT_MIN_BYTES:
        raise BlueprintLoadError(
            f"{label}: {size} bytes is under the {BLUEPRINT_MIN_BYTES} byte "
            "floor - this is not the v2 blueprint; refusing to load a "
            "truncated or wrong file"
        )
    raw = blueprint_path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BlueprintLoadError(
            f"{label}: not valid UTF-8 ({exc}); a mojibake blueprint would "
            "poison every downstream chunk silently - fix the file, not "
            "the loader"
        ) from exc
    try:
        return chunk_sections(
            text,
            source_file=str(blueprint_path),
            ingest_date=ingest_date,
            tier=BLUEPRINT_TIER,
            max_chars=max_chars,
        )
    except ChunkingError as exc:
        raise BlueprintLoadError(f"{label}: chunking failed: {exc}") from exc