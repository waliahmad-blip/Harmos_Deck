"""HARMOS PRESENTER - MARKET-DATA LOADER.

Reads the 13 market-root dossiers (docs/DOSSIERS/market/*.md, the
domain-knowledge layer's Part 2 set) and hands each to chunk_sections.
Loader 9b of the presenter build (domain-knowledge order, Part 3;
VOICE_PRESENTER 3/6).

Design, binding:
1. READ-ONLY on the dossiers. Never writes, never rewrites, never
   "fixes" a source. Reads bytes, decodes UTF-8 strictly.
2. KNOWN NAMES, NEVER A GLOB. competitors-2027/ is
   load_competitors.py's input (order 3.3) - never touched here; the
   glossary belongs to load_domain_glossary.py (9c). An unknown .md
   in the directory is REFUSED, named; a known name missing is
   refused, named. The contract: the directory holds exactly the
   thirteen, and a fourteenth enters only by deliberate list edit
   plus battery re-run.
3. NAMESPACED IDS. Chunk.uid is source_id (+ optional :pN) with no
   file component (chunking.py), so thirteen dossiers would collide
   (every one emits a 'preamble' and numbered sections). This
   loader prefixes every source_id with the file stem:
   'supply-chain-2027:3', 'pakistan-market-2026:preamble'.
   Citations stay traceable: stem -> file, id -> section.
4. FAIL CLOSED, naming every problem in one message (the
   settings.py pattern): directory-level problems first (missing
   tree, file-as-dir, missing knowns, stray unknowns), then
   per-file: zero bytes, under-floor (truncation tripwire),
   invalid UTF-8. A ChunkingError re-raises with the path
   prefixed.
5. TIER 'market' per VOICE_PRESENTER 6 and the dossiers' own
   headers (Tier | market, battery-enforced at write time,
   2026-11-09/10).
6. ingest_date is supplied by refresh.py (the caller), never
   generated here (chunking's determinism rule: no clocks inside).
7. FLOORS measured from disk 2026-11-10 (battery obs), half-ratio
   policy. pakistan-market-2026.md's floor is PROVISIONAL at 3,000
   bytes: its 2.12 obs line was truncated from the paste - the
   loader's own run prints the real size; reconcile at first
   refresh if the printed size says otherwise.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_sections

__all__ = ["MARKET_FILES", "MARKET_TIER", "MarketDataLoadError",
           "load_market_data"]

MARKET_TIER = "market"

# Known names -> size floors in bytes (measured from disk 2026-11-10,
# half-ratio policy; design note 7).
MARKET_FILES: dict[str, int] = {
    "supply-chain-2027.md": 1_000,
    "machine-economy-2027.md": 1_000,
    "pqc-market-2027.md": 1_000,
    "zkml-landscape-2027.md": 1_000,
    "bigtech-verification.md": 1_000,
    "institutes-2027.md": 1_000,
    "islamic-commerce-2027.md": 1_500,
    "bitcoin-anchors-2027.md": 1_000,
    "regulatory-2027.md": 1_000,
    "western-markets-2027.md": 1_000,
    "pakistan-market-2026.md": 3_000,  # provisional - design note 7
    "middle-east-2027.md": 3_000,
    "live-feed-sources.md": 1_500,
}


class MarketDataLoadError(RuntimeError):
    """The market dossier set could not be loaded honestly."""


def _scan_dir(market_dir: Path) -> None:
    """Fail closed on directory-level problems, naming every one."""
    if not market_dir.exists():
        raise MarketDataLoadError(
            f"load_market_data({market_dir}): no such directory - the "
            "market dossier tree is missing"
        )
    if not market_dir.is_dir():
        raise MarketDataLoadError(
            f"load_market_data({market_dir}): a file, not the market "
            "directory"
        )
    problems: list[str] = []
    for name in MARKET_FILES:
        if not (market_dir / name).is_file():
            problems.append(f"missing known dossier: {name}")
    known = set(MARKET_FILES)
    for stray in sorted(market_dir.glob("*.md")):
        if stray.name not in known:
            problems.append(
                "unknown file refused (add it deliberately or remove "
                f"it): {stray.name}"
            )
    if problems:
        raise MarketDataLoadError(
            f"load_market_data({market_dir}): " + "; ".join(problems)
        )


def _load_one(path: Path, min_bytes: int, *, ingest_date: str,
              max_chars: int | None) -> list[Chunk]:
    """One dossier: read-only, UTF-8-strict, size-floored, namespaced."""
    label = f"load_market_data({path})"
    size = path.stat().st_size
    if size == 0:
        raise MarketDataLoadError(f"{label}: zero bytes - empty dossier")
    if size < min_bytes:
        raise MarketDataLoadError(
            f"{label}: {size} bytes is under the {min_bytes} byte floor "
            "- this is not the committed dossier; refusing a truncated "
            "or wrong file"
        )
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MarketDataLoadError(
            f"{label}: not valid UTF-8 ({exc}); a mojibake dossier would "
            "poison every downstream chunk silently - fix the file, not "
            "the loader"
        ) from exc
    stem = path.name[:-3]
    try:
        chunks = chunk_sections(
            text,
            source_file=str(path),
            ingest_date=ingest_date,
            tier=MARKET_TIER,
            max_chars=max_chars,
        )
    except ChunkingError as exc:
        raise MarketDataLoadError(f"{label}: chunking failed: {exc}") from exc
    return [replace(c, source_id=f"{stem}:{c.source_id}") for c in chunks]


def load_market_data(market_dir: Path, *, ingest_date: str,
                     max_chars: int | None = None) -> list[Chunk]:
    """Load the 13 market-root dossiers into namespaced section chunks.

    market_dir: the directory docs/DOSSIERS/market/ (the caller -
        refresh.py - owns the path).
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed through.

    Returns chunk_sections' chunks per file, every source_id
    prefixed with the file stem: 'supply-chain-2027:3' cites
    supply-chain-2027.md section 3; '<stem>:preamble' the front
    matter.
    """
    if not isinstance(market_dir, Path):
        raise MarketDataLoadError(
            f"load_market_data({market_dir}): market_dir must be a "
            f"pathlib.Path, got {type(market_dir).__name__}"
        )
    _scan_dir(market_dir)
    out: list[Chunk] = []
    for name, floor in MARKET_FILES.items():
        out.extend(_load_one(market_dir / name, floor,
                             ingest_date=ingest_date, max_chars=max_chars))
    return out