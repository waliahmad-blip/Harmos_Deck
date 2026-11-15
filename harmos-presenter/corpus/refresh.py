"""HARMOS PRESENTER - REFRESH (the re-ingest CLI).

File 13 of the presenter build. VOICE_PRESENTER §3 line 54 is the
authority: 'corpus/refresh.py # re-ingest CLI, stamps each chunk
with date+source'. §5's order: re-ingest AFTER roles 1-2 and
BEFORE role 3 answers anything.

Design, binding:
1. ALL LOAD, THEN ALL WRITE. Every loader runs before any chunk
   enters the store: a refusal anywhere means zero writes, not a
   half-refreshed corpus (the atomicity law at the orchestration
   layer). The battery proves the refused run creates no store
   file at all.
2. GLOBAL UID UNIQUENESS IS CHECKED BEFORE ANY WRITE. The store
   upserts by REPLACE on uid - a cross-loader uid collision would
   be silently swallowed, not surfaced. check_global_uniqueness
   refuses first, naming the colliding uid. Every loader proves
   its own internal uniqueness; this is the cross-loader proof,
   live over the whole corpus.
3. THE DATE LAW: the loaders say refresh owns ingest_date.
   refresh_corpus takes it as a parameter and is clock-free;
   main() defaults it to today at invocation - THE ONE CLOCK
   READ, at the operational CLI boundary, overridable with
   --ingest-date for reproducible runs.
4. THE PATH MAP (settings has no store slot and no repo slot;
   settings.load() is all-or-nothing service config and
   voice_clip_path does not exist yet - files 22-23 - so the CLI
   takes explicit args; app.py (24) wires full settings when the
   service exists):
     ledger      <repo>/HARMOS_MASTER_LEDGER_v1.6.md
     blueprint   <repo>/docs/BLUEPRINT.v2.md
     deck        <repo>/harmos-pitch/pitch-deck.md
     audit       <repo>            (five sources, file 6's list)
     competitors <repo>/docs/DOSSIERS/market/competitors-2027
     tech_notes  <repo>            (nine sources, file 8's list)
     approved    <repo>/docs/DOSSIERS          (four root files)
     market_data <repo>/docs/DOSSIERS/market   (13 files)
     glossary    <repo>/docs/DOSSIERS/canon    (one file)
     sci_canon   <repo>/docs/DOSSIERS/canon    (two files)
5. THE FEED LOADERS (9e/9f) ARE NOT PART OF THE RE-INGEST: they
   propose dossier re-dates and never touch the store (their own
   law). A monthly operational pass runs them separately.
6. EMBED ROUTE: embed_and_upsert per loader batch (file 11);
   base_url + model caller-supplied (flags, or the settings env
   names as fallback). The battery injects a fake and runs the
   WHOLE pipeline offline; the live embed is operational, never
   a test.
7. D122: no line floors; functions <= 80 lines; the CLI is thin -
   argparse (stdlib-proven) plus the proven function. main()
   creates the store's parent directory per the operator's
   explicit --store path; the store module itself never mkdirs.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .chunking import Chunk
from .embed import embed_and_upsert
from .ingest.load_approved_answers import load_approved_answers
from .ingest.load_audit import load_audit
from .ingest.load_blueprint import load_blueprint
from .ingest.load_competitors import load_competitors
from .ingest.load_deck import load_deck
from .ingest.load_domain_glossary import load_domain_glossary
from .ingest.load_ledger import load_ledger
from .ingest.load_market_data import load_market_data
from .ingest.load_scientific_canon import load_scientific_canon
from .ingest.load_tech_notes import load_tech_notes
from .store import chunk_count, open_store

__all__ = ["RefreshError", "RefreshReceipt", "check_global_uniqueness",
           "refresh_corpus", "main"]


class RefreshError(RuntimeError):
    """Refresh refused; names the loader, the stage, or the input."""


@dataclass(frozen=True)
class RefreshReceipt:
    """The run's record: the date, per-loader counts, the total."""
    ingest_date: str
    store_path: Path
    loader_counts: tuple[tuple[str, int], ...]
    total: int


def _loader_specs(repo_root: Path) -> tuple[tuple[str, Path, Callable], ...]:
    """The path map (design note 4), as data."""
    dossiers = repo_root / "docs" / "DOSSIERS"
    return (
        ("ledger", repo_root / "HARMOS_MASTER_LEDGER_v1.6.md",
         load_ledger),
        ("blueprint", repo_root / "docs" / "BLUEPRINT.v2.md",
         load_blueprint),
        ("deck", repo_root / "harmos-pitch" / "pitch-deck.md", load_deck),
        ("audit", repo_root, load_audit),
        ("competitors", dossiers / "market" / "competitors-2027",
         load_competitors),
        ("tech_notes", repo_root, load_tech_notes),
        ("approved_answers", dossiers, load_approved_answers),
        ("market_data", dossiers / "market", load_market_data),
        ("glossary", dossiers / "canon", load_domain_glossary),
        ("scientific_canon", dossiers / "canon",
         load_scientific_canon),
    )


# One corpus-wide chunk ceiling (2026-11-15). Without it a 18,196-char
# chunk could not fit the chat model's prompt budget even alone, and the
# eval refused mid-suite. 6,000 chars sits above the measured p99 (5,041),
# so about 1% of chunks sub-split into ':pN' parts; citation resolves parts.
CORPUS_MAX_CHARS = 6000


def check_global_uniqueness(chunks: list[Chunk]) -> None:
    """Refuse cross-loader uid collisions BEFORE any write (note 2)."""
    seen: set[str] = set()
    for c in chunks:
        if c.uid in seen:
            raise RefreshError(
                "check_global_uniqueness: two chunks share uid "
                f"{c.uid!r} - the store replaces by uid and would "
                "silently swallow one; refusing before any write")
        seen.add(c.uid)


def refresh_corpus(repo_root: Path, store_path: Path, *,
                   ingest_date: str, base_url: str, model: str,
                   embed_fn=None, timeout: float = 60.0) -> RefreshReceipt:
    """Re-ingest the whole corpus: load all, check, embed, upsert.

    Any loader refusal means zero writes (note 1); any cross-loader
    uid collision is refused before the store opens (note 2). The
    receipt records per-loader counts and the store's total.
    """
    label = "refresh_corpus(...)"
    if not isinstance(repo_root, Path):
        raise RefreshError(f"{label}: repo_root must be a pathlib.Path, "
                           f"got {type(repo_root).__name__}")
    if not isinstance(store_path, Path):
        raise RefreshError(f"{label}: store_path must be a pathlib.Path, "
                           f"got {type(store_path).__name__}")
    if not isinstance(ingest_date, str) or not ingest_date.strip():
        raise RefreshError(f"{label}: ingest_date must be a non-empty "
                           f"string, got {ingest_date!r}")
    loaded: list[tuple[str, list[Chunk]]] = []
    for name, arg, fn in _loader_specs(repo_root):
        try:
            loaded.append((name, fn(arg, ingest_date=ingest_date,
                                    max_chars=CORPUS_MAX_CHARS)))
        except RefreshError:
            raise
        except RuntimeError as exc:
            raise RefreshError(f"{label}: loader '{name}' refused: "
                               f"{exc}") from exc
    check_global_uniqueness([c for _, cs in loaded for c in cs])
    conn = open_store(store_path)
    try:
        for name, chunks in loaded:
            try:
                embed_and_upsert(conn, chunks, base_url=base_url,
                                 model=model, embed_fn=embed_fn,
                                 timeout=timeout)
            except RefreshError:
                raise
            except RuntimeError as exc:
                raise RefreshError(f"{label}: embed of '{name}' "
                                   f"refused: {exc}") from exc
        total = chunk_count(conn)
    finally:
        conn.close()
    counts = tuple((name, len(cs)) for name, cs in loaded)
    return RefreshReceipt(ingest_date=ingest_date, store_path=store_path,
                          loader_counts=counts, total=total)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="refresh",
        description="Re-ingest the HARMOS presenter corpus: all ten "
                    "loaders -> embed -> the hybrid store.")
    parser.add_argument("--repo", required=True, type=Path,
                        help="the repository root")
    parser.add_argument("--store", required=True, type=Path,
                        help="the sqlite store path")
    parser.add_argument("--ingest-date",
                        help="YYYY-MM-DD; default: today (the one "
                             "clock read, at the CLI boundary)")
    parser.add_argument("--gateway-base-url",
                        help="defaults to $HARMOS_PRESENTER_GATEWAY_"
                             "BASE_URL")
    parser.add_argument("--embed-model",
                        help="defaults to $HARMOS_PRESENTER_EMBED_MODEL")
    return parser


def main(argv: list[str] | None = None) -> int:
    """The CLI. argparse exits 2 on any lack, naming it; a refresh
    refusal prints to stderr and returns 1."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.ingest_date is not None:
        try:
            datetime.strptime(args.ingest_date, "%Y-%m-%d")
        except ValueError:
            parser.error(f"--ingest-date must be YYYY-MM-DD, got "
                         f"{args.ingest_date!r}")
    ingest_date = args.ingest_date or date.today().isoformat()
    base_url = (args.gateway_base_url
                or os.environ.get("HARMOS_PRESENTER_GATEWAY_BASE_URL", ""))
    model = (args.embed_model
             or os.environ.get("HARMOS_PRESENTER_EMBED_MODEL", ""))
    if not base_url:
        parser.error("--gateway-base-url missing and "
                     "$HARMOS_PRESENTER_GATEWAY_BASE_URL unset")
    if not model:
        parser.error("--embed-model missing and "
                     "$HARMOS_PRESENTER_EMBED_MODEL unset")
    args.store.parent.mkdir(parents=True, exist_ok=True)
    try:
        receipt = refresh_corpus(args.repo, args.store,
                                  ingest_date=ingest_date,
                                  base_url=base_url, model=model)
    except RefreshError as exc:
        print(f"refresh: {exc}", file=sys.stderr)
        return 1
    for name, count in receipt.loader_counts:
        print(f"{name}: {count} chunks")
    print(f"TOTAL: {receipt.total} chunks stamped {receipt.ingest_date}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())