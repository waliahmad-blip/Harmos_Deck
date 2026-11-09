"""HARMOS PRESENTER - DECK LOADER.

Reads the founder's 10-slide investor deck (the deck of record,
harmos-pitch/pitch-deck.md, committed 31f08fe) and hands it to
chunk_slides: one chunk per slide, id 'slide-N', no cover chunk
when the first marker opens the file. File 5 of the presenter build
(VOICE_PRESENTER §3).

Design, binding (mirrors load_ledger.py / load_blueprint.py):
1. READ-ONLY on the deck. The loader never writes, never rewrites,
   never "fixes" the source - the deck text is the founder's and is
   never edited (ADDON part 2, order A: economics guards act on the
   ANSWER, never on this file). It reads bytes and decodes UTF-8
   strictly (a mojibake deck would poison every downstream chunk
   silently).
2. FAIL CLOSED on shape, not just existence. A deck under a minimum
   size is not the deck - a truncated or wrong file raises, naming
   the path, the size, and the floor. Empty raises. Missing raises.
3. TIER 'project facts' per VOICE_PRESENTER §6's corpus map (read
   from disk 2026-11-09) - the deck feeds the same tier as the
   ledger, blueprint, and audit files. Project chunks cite slide
   numbers exactly as written (§7).
4. The chunker owns the cutting. The deck of record's grammar is
   '# Slide N' (measured from disk 2026-11-09: 10 markers, lines
   1/31/105/177/251/313/371/435/519/577), which is chunk_slides'
   DEFAULT pattern - no custom slide_pattern is passed. A deck with
   no markers raises 'not a deck' inside the chunker and is
   re-raised here with the path prefixed. This loader owns:
   existence, encoding, size floor, tier label, and the hand-off.
5. ingest_date is supplied by refresh.py (the caller), never
   generated here (chunking's determinism rule: no clocks inside).
"""
from __future__ import annotations

from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_slides

__all__ = ["DECK_MIN_BYTES", "DECK_TIER", "DeckLoadError", "load_deck"]

DECK_MIN_BYTES = 6_000
DECK_TIER = "project facts"


class DeckLoadError(RuntimeError):
    """The deck could not be loaded honestly. Names path, size, floor."""


def load_deck(deck_path: Path, *, ingest_date: str,
              max_chars: int | None = None) -> list[Chunk]:
    """Load the deck of record into slide chunks.

    deck_path: absolute path to harmos-pitch/pitch-deck.md (the
        caller - refresh.py - owns the path; settings has no deck
        slot).
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed through.

    Returns chunk_slides' chunks: one per '# Slide N' marker,
    'slide-1' .. 'slide-10' on the deck of record - no 'slide-0'
    cover chunk, because the first marker opens the file. The
    battery proves all ten slides survive into chunks.
    """
    label = f"load_deck({deck_path})"
    if not isinstance(deck_path, Path):
        raise DeckLoadError(
            f"{label}: deck_path must be a pathlib.Path, "
            f"got {type(deck_path).__name__}"
        )
    if not deck_path.is_file():
        raise DeckLoadError(
            f"{label}: no such file - the deck of record is missing; "
            "refusing to present a pitch that is not on disk"
        )
    size = deck_path.stat().st_size
    if size == 0:
        raise DeckLoadError(f"{label}: zero bytes - empty deck")
    if size < DECK_MIN_BYTES:
        raise DeckLoadError(
            f"{label}: {size} bytes is under the {DECK_MIN_BYTES} byte "
            "floor - this is not the investor deck; refusing to load a "
            "truncated or wrong file"
        )
    raw = deck_path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DeckLoadError(
            f"{label}: not valid UTF-8 ({exc}); a mojibake deck would "
            "poison every downstream chunk silently - fix the file, not "
            "the loader"
        ) from exc
    try:
        return chunk_slides(
            text,
            source_file=str(deck_path),
            ingest_date=ingest_date,
            tier=DECK_TIER,
            max_chars=max_chars,
        )
    except ChunkingError as exc:
        raise DeckLoadError(f"{label}: chunking failed: {exc}") from exc