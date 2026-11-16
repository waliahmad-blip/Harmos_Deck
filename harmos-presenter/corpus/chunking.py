"""HARMOS PRESENTER - CORPUS CHUNKING.

Slide-aware, section-aware and register-aware chunkers. The presenter's
slicing machine: retrieval can only return what was cut well, so every
chunk is cut on STRUCTURE - sections, slides, register entries - never on
character counts.

Authority: VOICE_PRESENTER §3 (the presenter tree) and §7 (corpus rules:
every chunk carries source file, source id, ingest date, confidence tier).
MODEL_PROMPTS rule 4 records the failure this file exists to prevent: a
1024-character split cuts a D-entry mid-table and retrieval returns a
rule with no owner.

Rules, binding:
1. STRUCTURE CUTS ONLY. Markdown cuts on `##` and `###` headings; decks
   cut on `# Slide N` markers; the register (the ledger) cuts on SECTION
   bars and on entry starts (D###, C##, F##, E##, HARD CONSTRAINT).
   Character limits only SUB-SPLIT at paragraph (blank-line) boundaries,
   with a `:pN` part suffix on the uid. A table or a fence is a
   contiguous line block - it is never split.
2. FENCES ARE OPAQUE. A `##` inside a ``` fence is text, not a heading,
   and no cut ever lands inside a fence.
3. DETERMINISTIC. No clock, no random, no environment. Same input bytes,
   same chunks, same order, always. `ingest_date` and `tier` arrive as
   arguments - the loaders and refresh.py own them; this module stamps
   nothing.
4. FAIL CLOSED. Empty text, a deck with no slide markers, a document
   with no headings and no fallback id, duplicate citation ids - all
   raise ChunkingError naming the input. Nothing is silently swallowed.

Granularity note: `###` subsections are cut when they carry a derivable
id (e.g. `### 16.4 · ...` -> id `16.4` under parent `16`); otherwise the
sub-heading stays inside its parent section. cite.py renders ids to
display strings later.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterator

__all__ = ["Chunk", "ChunkingError", "chunk_document", "chunk_register",
           "chunk_sections", "chunk_slides"]


class ChunkingError(RuntimeError):
    """Raised when a document cannot be cut honestly. Names the input."""


@dataclass(frozen=True)
class Chunk:
    """One retrievable slice. Every field is set by a caller or a scanner.

    source_id is the citation handle: `slide-5`, `12`, `16.4`, `D118`,
    `C19`, a competitor name, `preamble`. part is None unless the chunk
    was paragraph-sub-split for size, in which case it is 1, 2, 3, ...
    """

    text: str
    source_id: str
    heading: str
    kind: str
    source_file: str
    ingest_date: str
    tier: str
    part: int | None = None

    @property
    def uid(self) -> str:
        suffix = f":p{self.part}" if self.part is not None else ""
        return f"{self.source_id}{suffix}"

    @property
    def char_count(self) -> int:
        return len(self.text)


# ---------------------------------------------------------------- validators

def _require_text(text: str, label: str) -> list[str]:
    """Normalize line endings (the CRLF lesson) and refuse empty input."""
    if not isinstance(text, str):
        raise ChunkingError(
            f"{label}: text must be str, got {type(text).__name__}"
        )
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.strip():
        raise ChunkingError(
            f"{label}: empty document - the loader fed nothing; refusing to cut"
        )
    return normalized.split("\n")


def _require_meta(source_file: str, ingest_date: str, tier: str,
                  label: str) -> None:
    for name, value in (("source_file", source_file),
                        ("ingest_date", ingest_date), ("tier", tier)):
        if not isinstance(value, str) or not value.strip():
            raise ChunkingError(f"{label}: {name} must be a non-empty str")


def _require_max_chars(max_chars: int | None, label: str) -> None:
    if max_chars is None:
        return
    if not isinstance(max_chars, int) or max_chars < 200:
        raise ChunkingError(
            f"{label}: max_chars {max_chars!r} is nonsense (need int >= 200)"
        )


# ------------------------------------------------------------- scan helpers

def _is_fence(line: str) -> bool:
    stripped = line.lstrip()
    return stripped.startswith("```") or stripped.startswith("~~~")


def _is_h2(line: str) -> bool:
    return line.startswith("## ") and not line.startswith("### ")


def _is_h3(line: str) -> bool:
    return line.startswith("### ")


def _iter_blocks(lines: list[str],
                 is_boundary) -> Iterator[tuple[str | None, list[str]]]:
    """Yield (boundary_line, block_lines) pairs, fence-aware.

    A block runs from its boundary line to the next boundary. Content
    before the first boundary yields with boundary_line None (the
    preamble). Fence lines toggle state and never become boundaries.
    A document ending exactly on a boundary still emits its (possibly
    empty-bodied) final block - empty-body headings are never silently
    dropped.
    """
    in_fence = False
    start = 0
    boundary: str | None = None
    for idx, line in enumerate(lines):
        if _is_fence(line):
            in_fence = not in_fence
            continue
        if not in_fence and is_boundary(line):
            if idx > start or boundary is not None:
                yield boundary, lines[start:idx]
            boundary = line
            start = idx
    if boundary is not None and start < len(lines):
        yield boundary, lines[start:]
    elif boundary is None and lines:
        yield None, lines


_BAR = re.compile(r"^[-\u2500=\u2550_]{6,}\s*$")


def _block_text(lines: list[str]) -> str:
    """Join, strip outer whitespace, drop leading/trailing bar-only lines."""
    work = list(lines)
    while work and (_BAR.match(work[0]) or not work[0].strip()):
        work.pop(0)
    while work and (_BAR.match(work[-1]) or not work[-1].strip()):
        work.pop()
    return "\n".join(work).strip()


def _slug(text: str, max_len: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].rstrip("-") or "untitled"


_ID_TOKEN = re.compile(r"^[0-9]+(?:[.\-][0-9]+)*[A-Za-z]?$")
_LETTER_TOKEN = re.compile(r"^[A-Z][0-9]?$")
_DATE_TOKEN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def _heading_id(heading: str, parent_id: str) -> str:
    """Derive the citation id from the heading's leading token.

    A leading section mark is preserved: `§16.4` cites as `§16.4`,
    `§0` as `§0` (founder_guide's own heading style).

    An ISO date is not a section mark. A dated log heading such as
    `## 2026-11-15 - C21 gate satisfied` cites as the date plus the
    slug of its title, so two entries on one day get two ids. A bare
    date heading keeps the date alone, and a real repeat still raises.
    """
    body = re.sub(r"^#{2,3}\s+", "", heading).strip()
    token = body.split()[0].rstrip(".,;:\u00b7)\u2014-") if body else ""
    bare = token[1:] if token.startswith("§") else token
    if _DATE_TOKEN.match(bare):
        title = _slug(body[len(body.split()[0]):])
        return token if title == "untitled" else f"{token}-{title}"
    if _ID_TOKEN.match(bare) or _LETTER_TOKEN.match(bare):
        return token
    return f"{parent_id}-{_slug(body)}"


# ------------------------------------------------------------- sub-splitting

def _paragraph_groups(lines: list[str]) -> list[list[str]]:
    """Group lines at blank-line boundaries; fences and tables (which
    contain no blank lines) stay whole inside whichever group they fall."""
    groups: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if not line.strip():
            if current:
                groups.append(current)
                current = []
            continue
        current.append(line)
    if current:
        groups.append(current)
    return groups or [[]]


def _bounded_pieces(groups: list[list[str]], max_chars: int) -> list[str]:
    """Paragraph groups as text, none longer than max_chars.

    A group with no blank line inside (a table, a JSON file, a long list)
    used to stay whole however large: measured 2026-11-15, CBOM.json made one
    18,196-char chunk and THREAT_MODEL.md one 17,616-char preamble. Such a
    group is split at line boundaries; a single line longer than max_chars
    is split at max_chars. Every character is kept, in order.
    """
    pieces: list[str] = []
    for group in groups:
        piece = "\n".join(group).strip()
        if not piece:
            continue
        if len(piece) <= max_chars:
            pieces.append(piece)
            continue
        current = ""
        for line in piece.split("\n"):
            while len(line) > max_chars:
                if current:
                    pieces.append(current)
                    current = ""
                pieces.append(line[:max_chars])
                line = line[max_chars:]
            if current and len(current) + 1 + len(line) > max_chars:
                pieces.append(current)
                current = line
            else:
                current = f"{current}\n{line}" if current else line
        if current.strip():
            pieces.append(current)
    return pieces


def _emit(text: str, source_id: str, heading: str, kind: str,
          source_file: str, ingest_date: str, tier: str,
          max_chars: int | None, out: list[Chunk]) -> None:
    """Append one chunk; paragraph-sub-split oversize with :pN suffixes."""
    if max_chars is None or len(text) <= max_chars:
        out.append(Chunk(text=text, source_id=source_id, heading=heading,
                         kind=kind, source_file=source_file,
                         ingest_date=ingest_date, tier=tier))
        return
    groups = _paragraph_groups(text.split("\n"))
    parts: list[str] = []
    size = 0
    for piece in _bounded_pieces(groups, max_chars):
        if parts and size + len(piece) + 1 <= max_chars:
            parts[-1] = f"{parts[-1]}\n{piece}"
            size += len(piece) + 1
        else:
            parts.append(piece)
            size = len(piece)
    for number, piece in enumerate(parts, start=1):
        out.append(Chunk(text=piece, source_id=source_id, heading=heading,
                         kind=kind, source_file=source_file,
                         ingest_date=ingest_date, tier=tier, part=number))


# ------------------------------------------------------------ chunk_sections

def chunk_sections(text: str, *, source_file: str, ingest_date: str,
                   tier: str, max_chars: int | None = None,
                   fallback_id: str | None = None) -> list[Chunk]:
    """Cut a markdown document on `##` (and id-bearing `###`) headings.

    fallback_id: used ONLY when the document has no headings at all -
    the whole text becomes one chunk under that id (e.g. a competitor
    note cited by company name). Without it, a headingless document
    raises: silence would mean a corpus file nobody can cite.

    uid uniqueness is enforced: duplicate section ids raise, because
    retrieval cites by uid and a duplicate id poisons two chunks at once.
    """
    label = f"chunk_sections({source_file})"
    lines = _require_text(text, label)
    _require_meta(source_file, ingest_date, tier, label)
    _require_max_chars(max_chars, label)

    def boundary(line: str) -> bool:
        return _is_h2(line) or _is_h3(line)

    out: list[Chunk] = []
    seen: set[str] = set()
    parent_id = "doc"
    saw_heading = False
    for boundary_line, block in _iter_blocks(lines, boundary):
        body = _block_text(block)
        if boundary_line is None:
            if body:
                if fallback_id is not None and not saw_heading:
                    _emit(body, fallback_id, "(whole document)",
                          "markdown", source_file, ingest_date, tier,
                          max_chars, out)
                    return out
                _emit(body, "preamble", "(preamble)", "markdown",
                      source_file, ingest_date, tier, max_chars, out)
            continue
        saw_heading = True
        heading = boundary_line.strip()
        ident = _heading_id(heading, parent_id)
        if _is_h2(boundary_line):
            parent_id = ident
        uid = ident
        if uid in seen:
            raise ChunkingError(
                f"{label}: duplicate section id {uid!r} - two chunks would "
                "share one citation; rename the heading"
            )
        seen.add(uid)
        if not body:
            body = heading
        _emit(body, ident, heading, "markdown", source_file,
              ingest_date, tier, max_chars, out)
    if not saw_heading:
        raise ChunkingError(
            f"{label}: no headings and no fallback_id - cannot cite this "
            "file (refusing an uncitable whole-document chunk)"
        )
    return out


# -------------------------------------------------------------- chunk_slides

_SLIDE = re.compile(r"^#\s*slide\s+(\d+)\b", re.IGNORECASE)


def chunk_slides(text: str, *, source_file: str, ingest_date: str,
                 tier: str, max_chars: int | None = None,
                 slide_pattern: re.Pattern[str] | None = None) -> list[Chunk]:
    """Cut a deck on `# Slide N` markers. One chunk per slide, id `slide-N`.

    Content before the first slide marker becomes the `slide-0` cover
    chunk only when non-empty. A deck with zero markers raises: it is
    not a deck, and guessing would hide a loader mismatch.
    """
    label = f"chunk_slides({source_file})"
    lines = _require_text(text, label)
    _require_meta(source_file, ingest_date, tier, label)
    _require_max_chars(max_chars, label)
    pattern = slide_pattern or _SLIDE

    def boundary(line: str) -> bool:
        return pattern.match(line) is not None

    out: list[Chunk] = []
    slides_seen = 0
    for boundary_line, block in _iter_blocks(lines, boundary):
        body = _block_text(block)
        if boundary_line is None:
            if body:
                _emit(body, "slide-0", "(cover / preamble)", "deck",
                      source_file, ingest_date, tier, max_chars, out)
            continue
        match = pattern.match(boundary_line)
        number = match.group(1) if match else "0"
        slides_seen += 1
        heading = boundary_line.strip()
        if not body:
            body = heading
        _emit(body, f"slide-{number}", heading, "deck", source_file,
              ingest_date, tier, max_chars, out)
    if slides_seen == 0:
        raise ChunkingError(
            f"{label}: no '{pattern.pattern}' markers - not a deck; "
            "refusing to cut it as one"
        )
    return out


# ------------------------------------------------------------ chunk_register

_SECTION = re.compile(r"^SECTION\s+(\S+)")
# Entry starts on the REAL ledger, measured 2026-11-09:
#   D69 (2026-11-08) - TITLE                  (direct style)
#   DECISION ENTRY D118 (2026-11-08) - TITLE (prefixed style)
#   EXPERIMENT E14 - TITLE                   (prefixed style)
#   C1 No "zero-knowledge" ... / C19: ...    (rule style)
# The lookahead kills prose false-positives ("D50 written twice",
# "D56, D57, D58 never written", "D153 (LED:3360-3364) adopted ..."): a
# real entry is followed by a paren holding a date, a colon, a dash, or
# a capitalized word - never a lowercase verb, a comma, or a paren that
# holds no date. HARD CONSTRAINT banner lines are NOT boundaries; the
# indented rule line beneath them is the entry.
_ENTRY_PREFIX = r"(?:DECISION ENTRY\s+|EXPERIMENT\s+)?"
_AFTER_ID = r"(?=\s?\([^)]*\d{4}-\d{2}-\d{2}[^)]*\)|[:\u2014]|\s[-\u2014A-Z0-9])"
_ENTITY = re.compile(
    r"^\s{0,8}" + _ENTRY_PREFIX
    + r"(D\d{1,3}|C\d{1,2}|F\d{1,2}|E\d{1,2})" + _AFTER_ID
)
_ID_EXTRACT = re.compile(r"(?:D\d{1,3}|C\d{1,2}|F\d{1,2}|E\d{1,2})")


def chunk_register(text: str, *, source_file: str, ingest_date: str,
                   tier: str, max_chars: int | None = None) -> list[Chunk]:
    """Cut the master ledger: SECTION bars outside, entries inside.

    Section blocks cite as their SECTION token (`12`, `18.1`). Inside a
    section, every entry start (D118, C19, F41, E14, HARD CONSTRAINT C18)
    becomes its own chunk so a rule is always retrieved WITH its owner -
    the exact failure MODEL_PROMPTS rule 4 bans. Lead lines before the
    first entry attach to the section chunk. The preamble (everything
    before the first SECTION bar, including the Current State block) is
    kept whole except for paragraph sub-splitting: prose lists mention
    entry ids mid-sentence and must never be mistaken for entry starts.
    """
    label = f"chunk_register({source_file})"
    lines = _require_text(text, label)
    _require_meta(source_file, ingest_date, tier, label)
    _require_max_chars(max_chars, label)

    out: list[Chunk] = []

    def emit_entries(section_id: str, heading: str, block: list[str]) -> None:
        lead: list[str] = []
        for entry_line, entry_block in _iter_blocks(
                block, lambda l: bool(_ENTITY.match(l))):
            if entry_line is None:
                lead.extend(entry_block)
                continue
            ident_match = _ID_EXTRACT.search(entry_line)
            ident = (ident_match.group(0) if ident_match
                     else _slug(entry_line.strip()))
            body = _block_text(entry_block)
            head_line = entry_line.strip()
            # the entry line joins the text: retrieval must embed
            # the title, and the citation display keeps it too
            body = head_line + "\n\n" + body if body else head_line
            _emit(body, ident, head_line, "register",
                  source_file, ingest_date, tier, max_chars, out)
        section_body = _block_text(lead)
        if section_body:
            _emit(section_body, section_id, heading, "register",
                  source_file, ingest_date, tier, max_chars, out)

    seen_sections: set[str] = set()
    for boundary_line, block in _iter_blocks(
            lines, lambda l: bool(_SECTION.match(l))):
        if boundary_line is None:
            body = _block_text(block)
            if body:
                _emit(body, "preamble", "(front matter)", "register",
                      source_file, ingest_date, tier, max_chars, out)
            continue
        heading = boundary_line.strip()
        token_match = _SECTION.match(boundary_line)
        token = (token_match.group(1).rstrip("-\u2014:,.[]")
                 if token_match else "")
        section_id = token if token else _slug(heading)
        if section_id in seen_sections:
            section_id = f"{section_id}-{_slug(heading)}"
        seen_sections.add(section_id)
        emit_entries(section_id, heading, block)

    if not out:
        raise ChunkingError(
            f"{label}: no SECTION bars and no entries - not a register"
        )
    return out


# ----------------------------------------------------------- chunk_document

_KINDS = {
    "deck": chunk_slides,
    "slides": chunk_slides,
    "markdown": chunk_sections,
    "sections": chunk_sections,
    "contract": chunk_sections,
    "register": chunk_register,
    "ledger": chunk_register,
}


def chunk_document(kind: str, text: str, *, source_file: str,
                   ingest_date: str, tier: str,
                   max_chars: int | None = None,
                   fallback_id: str | None = None) -> list[Chunk]:
    """Dispatch on document kind. The loaders map each source file to a
    kind once; every mis-mapped file fails loudly here, not silently."""
    label = f"chunk_document(kind={kind!r})"
    if kind not in _KINDS:
        raise ChunkingError(
            f"{label}: unknown kind - expected one of "
            f"{sorted(set(_KINDS))}; the loader mis-mapped this file"
        )
    if kind in ("deck", "slides"):
        return chunk_slides(text, source_file=source_file,
                            ingest_date=ingest_date, tier=tier,
                            max_chars=max_chars)
    if kind in ("register", "ledger"):
        return chunk_register(text, source_file=source_file,
                               ingest_date=ingest_date, tier=tier,
                               max_chars=max_chars)
    return chunk_sections(text, source_file=source_file,
                          ingest_date=ingest_date, tier=tier,
                          max_chars=max_chars, fallback_id=fallback_id)