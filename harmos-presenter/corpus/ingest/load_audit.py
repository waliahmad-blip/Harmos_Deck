"""HARMOS PRESENTER - AUDIT-FAMILY LOADER.

Reads the five audit-family sources (VOICE_PRESENTER 6's
load_audit row) and hands each to chunk_sections. File 6 of the
presenter build (VOICE_PRESENTER 3/6).

Design, binding:
1. READ-ONLY on the sources. Never writes, never rewrites, never
   "fixes" a source. Reads bytes, decodes UTF-8 strictly.
2. FIVE KNOWN SOURCES across three directories - the known-names
   law without a stray-scan: the source dirs hold legal
   neighbors (docs/DECISIONS/ alone carries VALIDATOR-ECONOMICS,
   BAZAR-AFFILIATE; harmos-backend/docs/ carries ASK_CONTRACT,
   WIRE_FORMAT), so a directory scan cannot define the contract.
   The frozen AUDIT_SOURCES list IS the contract: a sixth source
   enters only by a deliberate list edit plus battery re-run.
3. NAMESPACED IDS. Chunk.uid carries no file component, so five
   files would collide. Every source_id is prefixed:
   'audit:', 'threat:', 'kun:', 'proof:', 'pq:'.
4. THE KUN SPLIT (founder-vetoable, 2026-11-10). The KUN file
   carries its v1 implementation brief VERBATIM as Appendix B
   (its own words), and the brief's '## 1'..'## 15' collide with
   the v2 body's '## 0'..'## 4' - chunk_sections refuses
   duplicate section ids, correctly. The source is never edited
   (order 0.1; the appendix is 'carried verbatim'). This loader
   therefore chunks the file's two self-declared documents
   separately at the '# IMPLEMENTATION BRIEF' h1: the v2 body +
   appendices -> 'kun:', the carried brief -> 'kun-appb:'.
   The marker is a contract: if it ever vanishes, this loader
   REFUSES to guess rather than silently re-colliding.
5. TIER 'project facts' per VOICE_PRESENTER 6 (read from disk
   2026-11-09) - the audit family feeds the same tier as the
   ledger, blueprint, and deck.
6. ingest_date is supplied by refresh.py (the caller), never
   generated here (chunking's determinism rule: no clocks
   inside).
7. FLOORS measured from disk 2026-11-10, half-ratio policy:
   AUDIT 5,571 B -> 2,500; THREAT_MODEL 19,958 -> 9,000;
   KUN 31,879 -> 15,000; PROOF-SYSTEM 4,370 -> 2,000;
   PQ-VERIFICATION 10,125 -> 5,000.
8. 6b AS WRITTEN: KUN's two escaped-pipe lines (410, 426) are
   prose LaTeX math, not table cells - the battery enforces
   zero escaped pipes in TABLE rows and dispositions the two
   prose-math lines explicitly.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..chunking import Chunk, ChunkingError, chunk_sections

__all__ = ["AUDIT_TIER", "AUDIT_SOURCES", "KUN_BRIEF_MARKER",
           "AuditLoadError", "load_audit"]

AUDIT_TIER = "project facts"
KUN_BRIEF_MARKER = "# IMPLEMENTATION BRIEF"

# (repo-relative path, cite prefix, size floor) - design note 2.
AUDIT_SOURCES: tuple[tuple[str, str, int], ...] = (
    ("harmos-backend/docs/AUDIT.md", "audit", 2_500),
    ("harmos-backend/THREAT_MODEL.md", "threat", 9_000),
    ("docs/DECISIONS/KUN-CONSTRAINT-SYSTEM.md", "kun", 15_000),
    ("docs/DECISIONS/PROOF-SYSTEM.md", "proof", 2_000),
    ("docs/DECISIONS/PQ-VERIFICATION.md", "pq", 5_000),
)

KUN_REL = "docs/DECISIONS/KUN-CONSTRAINT-SYSTEM.md"
KUN_APPENDIX_PREFIX = "kun-appb"


class AuditLoadError(RuntimeError):
    """The audit family could not be loaded honestly."""


def _read_source(path: Path, min_bytes: int, label: str) -> str:
    """One source: existence, size floor, UTF-8 - every refusal named."""
    if not path.is_file():
        raise AuditLoadError(f"{label}: missing known source: {path}")
    size = path.stat().st_size
    if size == 0:
        raise AuditLoadError(f"{label}: zero bytes - empty source")
    if size < min_bytes:
        raise AuditLoadError(
            f"{label}: {size} bytes is under the {min_bytes} byte "
            "floor - this is not the committed source; refusing a "
            "truncated or wrong file"
        )
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AuditLoadError(
            f"{label}: not valid UTF-8 ({exc}); a mojibake source "
            "would poison every downstream chunk silently - fix the "
            "file, not the loader"
        ) from exc


def _chunk_namespaced(text: str, prefix: str, source_file: str,
                      *, ingest_date: str,
                      max_chars: int | None) -> list[Chunk]:
    """chunk_sections + prefix every source_id (design note 3)."""
    try:
        chunks = chunk_sections(
            text,
            source_file=source_file,
            ingest_date=ingest_date,
            tier=AUDIT_TIER,
            max_chars=max_chars,
        )
    except ChunkingError as exc:
        raise AuditLoadError(
            f"load_audit({source_file}): chunking failed: {exc}") from exc
    return [replace(c, source_id=f"{prefix}:{c.source_id}")
            for c in chunks]


def _load_kun(text: str, path: Path, *, ingest_date: str,
              max_chars: int | None) -> list[Chunk]:
    """The two-document split (design note 4). Marker is a contract."""
    lines = text.split("\n")
    idx = next((i for i, ln in enumerate(lines)
                if ln.startswith(KUN_BRIEF_MARKER)), None)
    if idx is None:
        raise AuditLoadError(
            f"load_audit({path}): the Appendix B split marker "
            f"{KUN_BRIEF_MARKER!r} is missing from the KUN file - the "
            "split contract broke; refusing to guess (a re-chunking "
            "decision is a deliberate edit plus battery re-run)"
        )
    main = "\n".join(lines[:idx])
    brief = "\n".join(lines[idx:])
    out = _chunk_namespaced(main, "kun", str(path),
                            ingest_date=ingest_date, max_chars=max_chars)
    out += _chunk_namespaced(brief, KUN_APPENDIX_PREFIX, str(path),
                             ingest_date=ingest_date, max_chars=max_chars)
    return out


def load_audit(repo_root: Path, *, ingest_date: str,
               max_chars: int | None = None) -> list[Chunk]:
    """Load the five audit-family sources into namespaced chunks.

    repo_root: the repository root (the caller - refresh.py - owns
        it); the five known relative paths live inside.
    ingest_date: the caller-supplied stamp (refresh.py owns it).
    max_chars: optional paragraph sub-split ceiling, passed through.

    Returns chunks for all five sources: 'audit:', 'threat:',
    'kun:' (v2 body + appendices), 'kun-appb:' (the carried v1
    brief), 'proof:', 'pq:' - each part citing '<prefix>:<n>' for
    numbered sections, '<prefix>:preamble' for front matter.
    """
    label = f"load_audit({repo_root})"
    if not isinstance(repo_root, Path):
        raise AuditLoadError(
            f"{label}: repo_root must be a pathlib.Path, got "
            f"{type(repo_root).__name__}"
        )
    if not repo_root.is_dir():
        raise AuditLoadError(
            f"{label}: no such directory - the repository root is "
            "missing"
        )
    out: list[Chunk] = []
    for relpath, prefix, floor in AUDIT_SOURCES:
        path = repo_root / relpath
        text = _read_source(path, floor, label)
        if relpath == KUN_REL:
            out += _load_kun(text, path, ingest_date=ingest_date,
                             max_chars=max_chars)
        else:
            out += _chunk_namespaced(text, prefix, str(path),
                                     ingest_date=ingest_date,
                                     max_chars=max_chars)
    return out