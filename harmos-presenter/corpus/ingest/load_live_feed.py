"""HARMOS PRESENTER - LIVE-FEED LOADER (approval-gated).

Fetches the free public endpoints named by the feed registry
(docs/DOSSIERS/market/live-feed-sources.md, dossier 2.14) and
PROPOSES dossier re-dates as draft files plus the one-line ask.
Loader 9e of the presenter build (domain-knowledge order, Part
3.9; VOICE_PRESENTER 6).

Design, binding:
1. FEEDS NEVER AUTO-WRITE (order 3.5, 5.5). This loader never
   touches a committed dossier, the base, the corpus, or
   anything inside the repo. Its only output is draft files
   under a caller-supplied drafts_dir OUTSIDE the repo, plus the
   ask. The founder's word applies a re-date via the gated
   commit; nothing here applies anything.
2. NO LIVE NETWORK CALL EVER SITS IN A QUESTION-ANSWER PATH
   (order 2.1.4). This module is a scheduled monthly utility -
   invoked by the operator or refresh.py, never imported by the
   answer path. The fetch is injectable: batteries pass fakes
   and run fully offline; only real runs use the default
   urllib GET.
3. FREE PUBLIC ENDPOINTS ONLY, NO KEYS (order 3.5): plain GET,
   no auth headers. If an endpoint ever needs a key, its NAME
   goes through settings.py's key-as-name slot pattern - a key
   value never appears in any file.
4. OWNED SECTIONS. The registry is the input contract (2.14).
   9e owns sections 1 (WTO), 2 (NIST), 3 (NY Fed GSCPI),
   6 (GASTAT), 7 (bitcoin anchor cost). Sections 4 (SBP) and
   5 (PBS) are load_pakistan_feed.py's (9f - the Pakistan
   re-verification rule binds every run); 0 and 8 are the law
   and maintenance sections. An owned section missing from the
   registry is a refusal, named; neighbors are expected and
   ignored.
5. FAIL-CLOSED on the registry (the loader law, 3.1): missing,
   zero bytes, under floor (1,900 bytes = half of the 3,866
   measured 2026-11-10), invalid UTF-8, malformed or truncated
   sections - every problem named. FETCHES ARE FAIL-SOFT per
   endpoint: the registry's own section 8 - a dead endpoint is
   recorded, never silently swapped - and one dead feed never
   kills the proposal.
6. NO CLOCKS INSIDE. The pull date is caller-supplied (the
   ingest_date law). Same registry + same fetches + same pull
   date + same drafts dir = byte-identical proposal; the battery
   proves it.
7. PAYLOADS CAPPED at 2 MiB per endpoint, truncation recorded
   honestly in the status - a runaway feed never floods the
   drafts dir.
"""
from __future__ import annotations

import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path

__all__ = ["FEED_SECTION_IDS", "REGISTRY_MIN_BYTES", "PAYLOAD_CAP",
           "FeedSpec", "FetchedEndpoint", "FeedProposal", "LiveFeedError",
           "load_registry", "fetch_all", "write_proposal",
           "propose_live_feeds"]

FEED_SECTION_IDS = frozenset({1, 2, 3, 6, 7})  # design note 4
REGISTRY_MIN_BYTES = 1_900
PAYLOAD_CAP = 2 * 1024 * 1024
_UA = "harmos-presenter-feed/1.0 (free public endpoints)"
_URL_RE = re.compile(r"""https?://[^\s)"']+""")
_MD_RE = re.compile(r"[a-z0-9][a-z0-9-]*\.md")
_HEADING_RE = re.compile(r"^##\s+(\d+)\.\s*(.*)$")


class LiveFeedError(RuntimeError):
    """The feed proposal could not be produced honestly."""


@dataclass(frozen=True)
class FeedSpec:
    """One owned registry section: name, urls, cadence, targets."""
    section_id: int
    name: str
    urls: tuple[str, ...]
    cadence: str
    refreshes: tuple[str, ...]


@dataclass(frozen=True)
class FetchedEndpoint:
    """One URL's result. ok=False carries the error, never a crash."""
    spec: FeedSpec
    url: str
    ok: bool
    status: str
    payload: bytes
    error: str


@dataclass(frozen=True)
class FeedProposal:
    """The run's receipt: where the drafts landed, and the ask."""
    pull_date: str
    proposal_path: Path
    payload_paths: tuple[Path, ...]
    ok_count: int
    fail_count: int
    ask: str


def _parse_sections(text: str) -> dict[int, dict[str, str]]:
    """Registry text -> {section id: field map}. Continuation lines
    fold into their owner, so the registry's own wrapped headings
    (section 7's) and wrapped Endpoint bullets parse correctly."""
    sections: dict[int, dict[str, str]] = {}
    current: dict[str, str] | None = None
    last_key: str | None = None
    for raw in text.split("\n"):
        line = raw.rstrip()
        if not line.strip():
            last_key = None
            continue
        heading = _HEADING_RE.match(line)
        if heading:
            current = {"title": heading.group(2).strip()}
            sections[int(heading.group(1))] = current
            last_key = "title"
            continue
        if current is None:
            continue  # the front matter above section 0
        if line.lstrip().startswith("- "):
            key, _, value = line.lstrip()[2:].partition(":")
            current[key.strip()] = value.strip()
            last_key = key.strip()
            continue
        if last_key is not None:
            current[last_key] = \
                f"{current[last_key]} {line.strip()}".strip()
    return sections


def load_registry(registry_path: Path) -> list[FeedSpec]:
    """Parse the registry and return the OWNED specs, ordered by id.

    Fail-closed on every registry-level problem, naming each; the
    neighbor sections (0, 4, 5, 8) are expected and ignored.
    """
    label = f"load_registry({registry_path})"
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
    for sid in sorted(FEED_SECTION_IDS):
        sec = sections.get(sid)
        if sec is None:
            problems.append(f"owned section {sid} is missing")
            continue
        bad: list[str] = []
        urls = tuple(u.rstrip(".,;")
                     for u in _URL_RE.findall(sec.get("Endpoints", "")))
        cadence = sec.get("Cadence", "").strip()
        refreshes = tuple(_MD_RE.findall(sec.get("Refreshes", "")))
        if not urls:
            bad.append(f"section {sid}: no Endpoints URLs")
        if not cadence:
            bad.append(f"section {sid}: no Cadence line")
        if not refreshes:
            bad.append(f"section {sid}: no Refreshes dossier names")
        if bad:
            problems.extend(bad)
            continue
        specs.append(FeedSpec(section_id=sid, name=sec["title"],
                              urls=urls, cadence=cadence,
                              refreshes=refreshes))
    if problems:
        raise LiveFeedError(f"{label}: " + "; ".join(problems))
    return specs


def _urllib_fetch(url: str, *, timeout: float) -> tuple[str, bytes]:
    """The default fetch: one plain GET, no auth headers, capped read."""
    request = urllib.request.Request(url, headers={"User-Agent": _UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return str(response.status), response.read(PAYLOAD_CAP + 1)


def fetch_all(specs: list[FeedSpec], *, fetch=None,
              timeout: float = 15.0) -> list[FetchedEndpoint]:
    """Fetch every URL of every owned spec. FAIL-SOFT per URL: a dead
    endpoint is recorded and the run continues (design note 5)."""
    fetcher = fetch if fetch is not None else _urllib_fetch
    out: list[FetchedEndpoint] = []
    for spec in specs:
        for url in spec.urls:
            try:
                status, payload = fetcher(url, timeout=timeout)
            except Exception as exc:  # recorded, never raised (note 5)
                out.append(FetchedEndpoint(
                    spec=spec, url=url, ok=False, status="ERR",
                    payload=b"", error=f"{type(exc).__name__}: {exc}"))
                continue
            if len(payload) > PAYLOAD_CAP:
                payload = payload[:PAYLOAD_CAP]
                status = f"{status} (truncated at cap)"
            out.append(FetchedEndpoint(
                spec=spec, url=url, ok=True, status=status,
                payload=payload, error=""))
    return out


def _assert_outside_repo(drafts_dir: Path, registry_path: Path) -> None:
    """The never-auto-write law's mechanical guard: drafts never land
    inside the repo tree (repo writes are gated commits only)."""
    repo_root = registry_path.resolve().parents[3]  # docs/DOSSIERS/market/file
    resolved = drafts_dir.resolve()
    if resolved == repo_root or repo_root in resolved.parents:
        raise LiveFeedError(
            f"write_proposal({drafts_dir}): refuses to write inside the "
            f"repo ({repo_root}) - drafts live outside; the founder's "
            "word applies re-dates via the gated commit (order 3.5)"
        )


def write_proposal(fetched: list[FetchedEndpoint], drafts_dir: Path,
                   *, pull_date: str,
                   registry_path: Path) -> FeedProposal:
    """Write the draft re-date proposal + payloads under drafts_dir.

    NEVER writes the base: only this proposal and its payload
    files. Deterministic for identical inputs (design note 6).
    """
    _assert_outside_repo(drafts_dir, registry_path)
    drafts_dir.mkdir(parents=True, exist_ok=True)
    ok_count = sum(1 for f in fetched if f.ok)
    fail_count = len(fetched) - ok_count
    ask = (f"FEED PROPOSAL {pull_date}: {ok_count} fetched, "
           f"{fail_count} failed - drafts at {drafts_dir}; your word "
           "applies them.")
    lines: list[str] = [
        f"# FEED PROPOSAL - {pull_date}",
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
                     "(gated commit)")
    proposal_path = drafts_dir / "proposal.md"
    proposal_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload_paths: list[Path] = []
    for idx, f in enumerate(fetched, start=1):
        if f.ok and f.payload:
            path = drafts_dir / f"payload-s{f.spec.section_id}-{idx:02d}.bin"
            path.write_bytes(f.payload)
            payload_paths.append(path)
    return FeedProposal(pull_date=pull_date, proposal_path=proposal_path,
                        payload_paths=tuple(payload_paths),
                        ok_count=ok_count, fail_count=fail_count, ask=ask)


def propose_live_feeds(registry_path: Path, drafts_dir: Path, *,
                       pull_date: str, fetch=None,
                       timeout: float = 15.0) -> FeedProposal:
    """Registry -> fetches -> draft proposal. The monthly scheduled
    entry point (order 2.1.4: never inside a QA path).

    registry_path: docs/DOSSIERS/market/live-feed-sources.md.
    drafts_dir: OUTSIDE the repo (refused inside; design note 1).
    pull_date: caller-supplied (no clocks inside, design note 6).
    fetch: injectable fetcher for batteries; None = plain GET.
    """
    specs = load_registry(registry_path)
    fetched = fetch_all(specs, fetch=fetch, timeout=timeout)
    return write_proposal(fetched, drafts_dir, pull_date=pull_date,
                          registry_path=registry_path)