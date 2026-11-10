"""HARMOS PRESENTER - PAKISTAN-FEED LOADER (approval-gated).

Fetches the Pakistan endpoints named by the feed registry
(docs/DOSSIERS/market/live-feed-sources.md, sections 4 SBP and
5 PBS) and proposes dossier re-dates for pakistan-market-2026.md
as draft files plus the one-line ask. Loader 9f, the last file
of the domain-knowledge layer (founder order, Part 3;
VOICE_PRESENTER 6).

Design, binding:
1. SAME LAW AS 9e (load_live_feed.py), applied to sections 4 and
   5: feeds never auto-write (3.5, 5.5) - output is drafts
   outside the repo plus the ask, and the founder's word applies
   re-dates via the gated commit; no live call ever sits in a
   QA path (2.1.4) - a monthly utility with an injectable
   fetch, batteries fully offline; free public endpoints only,
   no keys (3.5); no clocks inside - the pull date is
   caller-supplied; payloads capped.
2. SHARED MACHINERY, NO DUPLICATION (order 3.3): the registry
   grammar (_parse_sections), the fail-soft fetch (fetch_all)
   and the outside-repo guard (_assert_outside_repo) are
   load_live_feed's; this module imports them. A future refactor
   may hoist the parser into a shared registry module - until
   then the import is explicit and named here. Note: the shared
   guard's refusal message says "write_proposal" - one law, one
   message.
3. RULE 4 BINDS EVERY RUN (founder, 2026-11-09): Pakistan data
   is re-verified live on the day any re-date is applied. The
   proposal carries the rule verbatim in its ask AND as a
   dedicated body section: the founder re-verifies before
   applying; the pull date in the dossier header is the
   re-verification date. This loader writes drafts only - the
   rule binds the moment of application, and the proposal says
   so every time.
4. OWNED SECTIONS: 4 (SBP) and 5 (PBS). Sections 1, 2, 3, 6, 7
   are 9e's - expected neighbors here, never touched, never
   parsed. An owned section missing from the registry is a
   named refusal.
5. FAIL-CLOSED on the registry, FAIL-SOFT per endpoint - the
   same split as 9e (the registry's own section 8 rule: a dead
   endpoint is recorded, never silently swapped).
6. Distinct output names - proposal-pakistan.md, payload-pk-*
   - so 9e and 9f can share a drafts dir without collision.
"""
from __future__ import annotations

from pathlib import Path

from .load_live_feed import (
    FeedProposal,
    FeedSpec,
    FetchedEndpoint,
    LiveFeedError,
    REGISTRY_MIN_BYTES,
    _assert_outside_repo,
    _MD_RE,
    _parse_sections,
    _URL_RE,
    fetch_all,
)

__all__ = ["PAKISTAN_SECTION_IDS", "RULE4_LINE", "load_pakistan_specs",
           "write_pakistan_proposal", "propose_pakistan_feeds"]

PAKISTAN_SECTION_IDS = frozenset({4, 5})

RULE4_LINE = (
    "Rule 4 (founder, 2026-11-09): Pakistan data is re-verified "
    "live on the day any of these re-dates is applied - the pull "
    "date in the dossier header is the re-verification date."
)


def load_pakistan_specs(registry_path: Path) -> list[FeedSpec]:
    """Parse the registry and return the Pakistan specs (4 SBP, 5 PBS).

    Fail-closed on every registry-level problem, naming each; the
    neighbor sections (1, 2, 3, 6, 7 - loader 9e's) are expected
    and ignored.
    """
    label = f"load_pakistan_specs({registry_path})"
    if not isinstance(registry_path, Path):
        raise LiveFeedError(
            f"{label}: registry_path must be a pathlib.Path, got "
            f"{type(registry_path).__name__}"
        )
    if not registry_path.is_file():
        raise LiveFeedError(
            f"{label}: no such file - the feed registry (2.14) is missing"
        )
    size = registry_path.stat().st_size
    if size == 0:
        raise LiveFeedError(f"{label}: zero bytes - empty registry")
    if size < REGISTRY_MIN_BYTES:
        raise LiveFeedError(
            f"{label}: {size} bytes is under the {REGISTRY_MIN_BYTES} "
            "byte floor - this is not the committed registry; refusing "
            "a truncated or wrong file"
        )
    try:
        text = registry_path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise LiveFeedError(
            f"{label}: not valid UTF-8 ({exc}) - fix the file, not the "
            "loader"
        ) from exc
    sections = _parse_sections(text)
    specs: list[FeedSpec] = []
    problems: list[str] = []
    for sid in sorted(PAKISTAN_SECTION_IDS):
        sec = sections.get(sid)
        if sec is None:
            problems.append(f"owned section {sid} is missing")
            continue
        urls = tuple(u.rstrip(".,;")
                     for u in _URL_RE.findall(sec.get("Endpoints", "")))
        cadence = sec.get("Cadence", "").strip()
        refreshes = tuple(_MD_RE.findall(sec.get("Refreshes", "")))
        if not urls:
            problems.append(f"section {sid}: no Endpoints URLs")
            continue
        if not cadence:
            problems.append(f"section {sid}: no Cadence line")
            continue
        if not refreshes:
            problems.append(f"section {sid}: no Refreshes dossier names")
            continue
        specs.append(FeedSpec(section_id=sid, name=sec["title"],
                              urls=urls, cadence=cadence,
                              refreshes=refreshes))
    if problems:
        raise LiveFeedError(f"{label}: " + "; ".join(problems))
    return specs


def write_pakistan_proposal(fetched: list[FetchedEndpoint],
                            drafts_dir: Path, *, pull_date: str,
                            registry_path: Path) -> FeedProposal:
    """Write the Pakistan draft re-date proposal + payloads.

    Same law as 9e's writer, plus rule 4 carried verbatim in the
    ask and as a dedicated body section. NEVER writes the base:
    drafts outside the repo only. Deterministic for identical
    inputs.
    """
    _assert_outside_repo(drafts_dir, registry_path)
    drafts_dir.mkdir(parents=True, exist_ok=True)
    ok_count = sum(1 for f in fetched if f.ok)
    fail_count = len(fetched) - ok_count
    ask = (f"PAKISTAN FEED PROPOSAL {pull_date}: {ok_count} fetched, "
           f"{fail_count} failed - drafts at {drafts_dir}; "
           f"{RULE4_LINE} Your word applies them.")
    lines: list[str] = [
        f"# PAKISTAN FEED PROPOSAL - {pull_date}",
        "",
        "| | |",
        "|---|---|",
        f"| Pull date | {pull_date} |",
        f"| Registry | {registry_path} |",
        f"| Endpoints | {ok_count} fetched, {fail_count} failed |",
        "| Rule | drafts only - the founder's word applies |",
        "",
        f"ASK: {ask}",
        "",
        "## Rule 4 (binding)",
        "",
        f"- {RULE4_LINE}",
        "",
        "## Fetched",
        "",
    ]
    for f in fetched:
        mark = "OK" if f.ok else "FAILED"
        target = ", ".join(f.spec.refreshes)
        detail = (f"{f.status}, {len(f.payload)} bytes -> refreshes "
                  f"{target}" if f.ok else f"{f.error}")
        lines.append(f"- [{mark}] s{f.spec.section_id} {f.spec.name} - "
                     f"{f.url} ({detail})")
    lines += ["", "## Proposed re-dates", ""]
    for d in sorted({d for f in fetched for d in f.spec.refreshes}):
        lines.append(f"- {d}: re-date to {pull_date} - founder applies "
                     "(gated commit; rule 4: re-verify live first)")
    proposal_path = drafts_dir / "proposal-pakistan.md"
    proposal_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload_paths: list[Path] = []
    for idx, f in enumerate(fetched, start=1):
        if f.ok and f.payload:
            path = (drafts_dir
                    / f"payload-pk-s{f.spec.section_id}-{idx:02d}.bin")
            path.write_bytes(f.payload)
            payload_paths.append(path)
    return FeedProposal(pull_date=pull_date, proposal_path=proposal_path,
                        payload_paths=tuple(payload_paths),
                        ok_count=ok_count, fail_count=fail_count, ask=ask)


def propose_pakistan_feeds(registry_path: Path, drafts_dir: Path, *,
                           pull_date: str, fetch=None,
                           timeout: float = 15.0) -> FeedProposal:
    """Registry -> Pakistan fetches -> draft proposal. The monthly
    scheduled entry point (2.1.4: never inside a QA path).

    registry_path: docs/DOSSIERS/market/live-feed-sources.md.
    drafts_dir: OUTSIDE the repo (refused inside).
    pull_date: caller-supplied (no clocks inside).
    fetch: injectable fetcher; None = the plain GET default.
    """
    specs = load_pakistan_specs(registry_path)
    fetched = fetch_all(specs, fetch=fetch, timeout=timeout)
    return write_pakistan_proposal(fetched, drafts_dir,
                                    pull_date=pull_date,
                                    registry_path=registry_path)