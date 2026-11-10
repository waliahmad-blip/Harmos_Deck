"""HARMOS PRESENTER - LEDGER LOADER.

Reads the master ledger from disk, hands it to chunk_register, and
returns chunks. File 3 of the presenter build (VOICE_PRESENTER §3).

Design, binding:
1. READ-ONLY on the ledger. The loader never writes, never rewrites,
   never "fixes" the source. It reads bytes, decodes UTF-8 strictly
   (a mojibake ledger would poison every downstream chunk silently).
2. FAIL CLOSED on shape, not just existence. A ledger under a minimum
   size is not the ledger - a truncated or wrong file raises, naming
   the path, the size, and the floor. Empty raises. Missing raises.
3. TIER 'project facts' per VOICE_PRESENTER §6's corpus map (read
   from disk 2026-11-09) - the ledger feeds the same tier as the
   blueprint, deck, and audit files. ingest_date is supplied by
   refresh.py (the caller), never generated here (chunking's
   determinism rule: no clocks inside).   IDS NAMESPACED with the
   'ledger:' prefix (2026-11-10): the first full-corpus run
   caught bare 'preamble' AND bare numeric section ids colliding
   with the blueprint's (refresh.py's global-uniqueness guard
   refused both, pre-write). Every non-entry source_id now
   carries 'ledger:'; entry chunks keep bare D/C/E/F ids -
   unique corpus-wide, the citation practice, census-verified.
4. The chunker owns the cutting. This loader owns: existence, encoding,
   size floor, tier label, and the hand-off. A ChunkingError from the
   chunker is re-raised with the ledger path prefixed - the operator
   must know which file failed, not just that something did.
5. The preamble (Current State block, front matter) is expected and
   retained by chunk_register as the 'preamble' chunk - do not strip
   or special-case it here. Prose rules stay prose; the chunker's
   _ENTITY scanner only fires on real entry starts, so prose mentions
   of D-ids are never mistaken for boundaries.
"""
from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_register

__all__ = ["LEDGER_MIN_BYTES", "LedgerLoadError", "load_ledger"]

LEDGER_MIN_BYTES = 100_000
_ENTRY_ID = re.compile(r"^(?:D\d{1,3}|C\d{1,2}|F\d{1,2}|E\d{1,2})(?::p\d+)?$")


class LedgerLoadError(RuntimeError):
    """The ledger could not be loaded honestly. Names path, size, floor."""


def load_ledger(ledger_path: Path, *, ingest_date: str,
                max_chars: int | None = None) -> list[Chunk]:
    """Load the master ledger into register chunks.

    ledger_path: absolute path to HARMOS_MASTER_LEDGER_v1.6.md.
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed through.

    Returns chunk_register's chunks: SECTION blocks, D/C/F/E entries
    each owning their own rules, plus the front-matter 'preamble'.
    """
    label = f"load_ledger({ledger_path})"
    if not isinstance(ledger_path, Path):
        raise LedgerLoadError(
            f"{label}: ledger_path must be a pathlib.Path, "
            f"got {type(ledger_path).__name__}"
        )
    if not ledger_path.is_file():
        raise LedgerLoadError(
            f"{label}: no such file - the single source of record is "
            "missing; refusing to present from nothing"
        )
    size = ledger_path.stat().st_size
    if size == 0:
        raise LedgerLoadError(f"{label}: zero bytes - empty ledger")
    if size < LEDGER_MIN_BYTES:
        raise LedgerLoadError(
            f"{label}: {size} bytes is under the {LEDGER_MIN_BYTES} byte "
            "floor - this is not the master ledger; refusing to load a "
            "truncated or wrong file"
        )
    raw = ledger_path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise LedgerLoadError(
            f"{label}: not valid UTF-8 ({exc}); a mojibake ledger would "
            "poison every downstream chunk silently - fix the file, not "
            "the loader"
        ) from exc
    try:
        chunks = chunk_register(
            text,
            source_file=str(ledger_path),
            ingest_date=ingest_date,
            tier="project facts",
            max_chars=max_chars,
        )
    except ChunkingError as exc:
        raise LedgerLoadError(f"{label}: chunking failed: {exc}") from exc
    return [replace(c, source_id=c.source_id
                    if _ENTRY_ID.match(c.source_id)
                    else f"ledger:{c.source_id}")
            for c in chunks]