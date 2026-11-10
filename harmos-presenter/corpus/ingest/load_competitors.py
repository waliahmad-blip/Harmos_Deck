"""HARMOS PRESENTER - COMPETITORS LOADER.

Reads the nine competitor dossiers (docs/DOSSIERS/market/
competitors-2027/) and hands each to chunk_sections. File 7 of
the presenter build (VOICE_PRESENTER 3/6). The dossiers ARE this
loader's input (domain-knowledge order 3.3) - 9b refuses them as
strays, this loader refuses anything that is not one of the nine.

Design, binding (mirrors load_market_data.py, loader 9b):
1. READ-ONLY on the dossiers. Never writes, never rewrites, never
   "fixes" a source. Reads bytes, decodes UTF-8 strictly.
2. KNOWN NAMES, NEVER A GLOB: the nine names are the contract;
   a tenth enters only by a deliberate list edit plus battery
   re-run. A missing known is refused, named; a stray .md is
   refused, named (the directory's contract is exactly nine).
3. NAMESPACED IDS. Chunk.uid carries no file component, so nine
   dossiers with identical section numbering (1-7 each) would
   collide. Every source_id is prefixed with the file stem:
   'catena-labs:2' cites catena-labs.md section 2;
   '<stem>:preamble' the front matter.
4. FAIL CLOSED, naming every problem in one message (the
   settings.py pattern): directory-level first (missing tree,
   file-as-dir, missing knowns, strays), then per-file: zero
   bytes, under-floor, invalid UTF-8. A ChunkingError re-raises
   with the path prefixed.
5. TIER 'market & competitors' per VOICE_PRESENTER 6's corpus
   map (read from disk 2026-11-09) - the row that feeds this
   loader. The dossiers' own headers carry 'market' (the
   domain-knowledge order's template); the chunk tier is the
   corpus-map label, flagged twice for the founder, no veto,
   default stands 2026-11-10.
6. ingest_date is supplied by refresh.py (the caller), never
   generated here (chunking's determinism rule: no clocks
   inside).
7. FLOORS per file = size // 2, measured from disk 2026-11-10
   (the half-ratio policy, exactly as files 3-6): 2,760 2,632
   2,808 2,694 2,798 2,693 2,807 2,921 2,924 bytes ->
   1,380 1,316 1,404 1,347 1,399 1,346 1,403 1,460 1,462.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_sections

__all__ = ["COMPETITORS", "COMPETITOR_FLOORS", "COMPETITORS_TIER",
           "CompetitorsLoadError", "load_competitors"]

COMPETITORS_TIER = "market & competitors"

# Known names with per-file floors (bytes // 2, design note 7).
COMPETITOR_FLOORS: dict[str, int] = {
    "catena-labs.md": 1_380,
    "natural.md": 1_316,
    "causa-prima.md": 1_404,
    "mintive.md": 1_347,
    "ultra.md": 1_399,
    "beltic.md": 1_346,
    "asymptote.md": 1_403,
    "t54.md": 1_460,
    "skyfire.md": 1_462,
}

COMPETITORS: tuple[str, ...] = tuple(COMPETITOR_FLOORS)


class CompetitorsLoadError(RuntimeError):
    """The competitor set could not be loaded honestly."""


def _scan_dir(competitors_dir: Path) -> None:
    """Fail closed on directory-level problems, naming every one."""
    if not competitors_dir.exists():
        raise CompetitorsLoadError(
            f"load_competitors({competitors_dir}): no such directory - "
            "the competitors-2027 tree is missing"
        )
    if not competitors_dir.is_dir():
        raise CompetitorsLoadError(
            f"load_competitors({competitors_dir}): a file, not the "
            "competitors directory"
        )
    problems: list[str] = []
    for name in COMPETITORS:
        if not (competitors_dir / name).is_file():
            problems.append(f"missing known dossier: {name}")
    known = set(COMPETITORS)
    for stray in sorted(competitors_dir.glob("*.md")):
        if stray.name not in known:
            problems.append(
                "unknown file refused (add it deliberately or remove "
                f"it): {stray.name}"
            )
    if problems:
        raise CompetitorsLoadError(
            f"load_competitors({competitors_dir}): "
            + "; ".join(problems)
        )


def _load_one(path: Path, min_bytes: int, *, ingest_date: str,
              max_chars: int | None) -> list[Chunk]:
    """One dossier: read-only, UTF-8-strict, size-floored, namespaced."""
    label = f"load_competitors({path})"
    size = path.stat().st_size
    if size == 0:
        raise CompetitorsLoadError(f"{label}: zero bytes - empty dossier")
    if size < min_bytes:
        raise CompetitorsLoadError(
            f"{label}: {size} bytes is under the {min_bytes} byte floor "
            "- this is not the committed dossier; refusing a truncated "
            "or wrong file"
        )
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CompetitorsLoadError(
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
            tier=COMPETITORS_TIER,
            max_chars=max_chars,
        )
    except ChunkingError as exc:
        raise CompetitorsLoadError(
            f"{label}: chunking failed: {exc}") from exc
    return [replace(c, source_id=f"{stem}:{c.source_id}") for c in chunks]


def load_competitors(competitors_dir: Path, *, ingest_date: str,
                     max_chars: int | None = None) -> list[Chunk]:
    """Load the nine competitor dossiers into namespaced chunks.

    competitors_dir: the directory docs/DOSSIERS/market/
        competitors-2027/ (the caller - refresh.py - owns the
        path).
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed
        through.

    Returns chunk_sections' chunks per file, every source_id
    prefixed with the file stem: 'catena-labs:2' cites that
    dossier's section 2; '<stem>:preamble' the front matter.
    """
    if not isinstance(competitors_dir, Path):
        raise CompetitorsLoadError(
            f"load_competitors({competitors_dir}): competitors_dir must "
            f"be a pathlib.Path, got {type(competitors_dir).__name__}"
        )
    _scan_dir(competitors_dir)
    out: list[Chunk] = []
    for name in COMPETITORS:
        out.extend(_load_one(competitors_dir / name,
                             COMPETITOR_FLOORS[name],
                             ingest_date=ingest_date,
                             max_chars=max_chars))
    return out