"""HARMOS PRESENTER - THE HYBRID STORE (dense vectors + BM25).

File 10 of the presenter build. VOICE_PRESENTER §3 line 52 is the
authority: 'corpus/store.py # hybrid index: dense vector + BM25'.

THE SPEED GOVERNORS (founder order 2.1, binding from line one):
- 2.1.1 Retrieval, not corpus size, sets answer speed: this store
  exposes top-k primitives (LIMIT everywhere); it never dumps the
  corpus at a question.
- 2.1.2 TIER-AWARE RETRIEVAL: tier and source_file are indexed
  columns, and filtering happens in SQL BEFORE scoring - a
  wrong-tier chunk is never ranked, never returned, no matter how
  well its text matches.
- 2.1.3 The presenter answers from retrieved passages only; this
  store returns (uid, score) pairs - passages come back by uid
  through search.py (14).
- 2.1.4 No live network call ever sits in a QA path: this module
  is stdlib sqlite3 - no sockets, no HTTP, no service to be down.
- 2.1.5 p50/p95 latency targets are founder-set at eval time
  (files 26-29 record them, never invent them).
- 2.1.6 These governors live HERE, in the docstring, from the
  first line - not as a later patch.

Design, binding:
1. THE SPLIT (the founder's tree, §3): embed.py (11) embeds and
   upserts WITH metadata through this store; search.py (14)
   composes the hybrid query from these two primitives. This
   module owns persistence, indexing, and the primitive searches
   with tier/source filtering. It never calls a model, never
   opens a socket, never reads a clock.
2. DENSE SIDE - stdlib, not qdrant (vetoable 2026-11-10):
   VOICE_PRESENTER's software context lists qdrant_data as a
   CANDIDATE dense store (line 40) - candidate, not decision.
   Self-contained SQLite: chunks + float32 vectors + brute-force
   cosine. At the measured scale (~627 chunks across the ten wired
   loaders, 2026-11-10) brute-force is sub-millisecond. If the
   founder picks qdrant, this API is the seam: internals swap,
   callers do not.
3. BM25 SIDE: sqlite3 FTS5 (the standard build; the battery proves
   it live - a build without FTS5 goes red and is named, never
   swallowed). FTS5's bm25() is lower-is-better; this store
   NEGATES it so both primitives share higher-is-better - one
   convention for search.py to merge.
4. VECTOR DIM: no hardcoded dim - noorix-embed's true dim lands
   with embed.py's wiring. The first upsert sets the store's dim;
   every later vector must match, and the refusal names both.
5. UPSERT = REPLACE BY UID: refresh.py (13) re-ingests monthly
   with a fresh ingest_date stamp; same uid + new content is the
   replacement refresh performs. Idempotent; batches are atomic -
   a refusal mid-batch writes nothing.
6. PERSISTENCE: the caller owns the path (settings has no store
   slot; refresh.py wires it at its build). The parent directory
   must exist - the store never mkdirs its way into a wrong
   location. Only this store's own db is written; sources are
   never touched (the loader law, held).
7. FAIL CLOSED, every refusal named (the settings.py pattern):
   bad paths, bad dims, zero vectors, empty queries, bad top_k,
   duplicate uids in a batch.
8. DETERMINISTIC: same db + same query = same result order
   (score DESC, uid ASC tiebreak; BM25 ties broken by rowid).
   No clocks, no randomness.
9. D122: no line floors; functions <= 80 lines; this file is the
   smallest reviewable module that owns its one responsibility.
"""
from __future__ import annotations

import math
import re
import sqlite3
import struct
from pathlib import Path

from .chunking import Chunk

__all__ = ["StoreError", "open_store", "upsert_chunks", "dense_search",
           "bm25_search", "fts5_match_expression", "chunk_count"]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chunks (
  uid TEXT PRIMARY KEY, source_id TEXT NOT NULL, heading TEXT NOT NULL,
  kind TEXT NOT NULL, source_file TEXT NOT NULL,
  ingest_date TEXT NOT NULL, tier TEXT NOT NULL, part INTEGER,
  text TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_chunks_tier ON chunks(tier);
CREATE INDEX IF NOT EXISTS idx_chunks_source_file ON chunks(source_file);
CREATE TABLE IF NOT EXISTS vectors (
  uid TEXT PRIMARY KEY, dim INTEGER NOT NULL, vec BLOB NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(text);
"""


class StoreError(RuntimeError):
    """The store refused an operation honestly, naming the input."""


def open_store(store_path: Path) -> sqlite3.Connection:
    """Open-or-create the hybrid store. Fail-closed on bad paths.

    The caller (refresh.py, file 13) owns the path - settings has
    no store slot; the wiring decision lands at refresh's build.
    """
    label = f"open_store({store_path})"
    if not isinstance(store_path, Path):
        raise StoreError(
            f"{label}: store_path must be a pathlib.Path, got "
            f"{type(store_path).__name__}"
        )
    if not store_path.parent.is_dir():
        raise StoreError(
            f"{label}: parent directory does not exist: "
            f"{store_path.parent} - the store never mkdirs its way "
            "into a wrong location"
        )
    try:
        conn = sqlite3.connect(store_path, check_same_thread=False)
        conn.executescript(_SCHEMA)
    except sqlite3.Error as exc:
        raise StoreError(
            f"{label}: sqlite failed: {exc} (a build without FTS5 is "
            "one cause - named, never swallowed)"
        ) from exc
    return conn


def _check_vector(vector: object, label: str) -> tuple[int, bytes]:
    """Validate one vector; return (dim, packed float32 bytes)."""
    if not isinstance(vector, (list, tuple)) or len(vector) == 0:
        raise StoreError(
            f"{label}: vector must be a non-empty list of floats, got "
            f"{type(vector).__name__}"
        )
    for i, x in enumerate(vector):
        if not isinstance(x, (int, float)) or not math.isfinite(x):
            raise StoreError(f"{label}: vector[{i}] is not a finite "
                             f"number: {x!r}")
    if not any(x != 0.0 for x in vector):
        raise StoreError(f"{label}: a zero vector has no direction - "
                         "refused")
    dim = len(vector)
    return dim, struct.pack(f"<{dim}f", *[float(x) for x in vector])


def _stored_dim(conn: sqlite3.Connection) -> int | None:
    row = conn.execute(
        "SELECT value FROM meta WHERE key='dim'").fetchone()
    return int(row[0]) if row is not None else None


def _validate_batch(conn: sqlite3.Connection, chunks: list[Chunk],
                    vectors: list[list[float]]) -> tuple[int, list[bytes]]:
    """Whole-batch validation BEFORE any write (atomicity)."""
    label = "upsert_chunks(...)"
    if len(chunks) != len(vectors):
        raise StoreError(
            f"{label}: {len(chunks)} chunks but {len(vectors)} vectors - "
            "every chunk needs exactly one vector"
        )
    seen: set[str] = set()
    for c in chunks:
        if c.uid in seen:
            raise StoreError(f"{label}: duplicate uid in batch: {c.uid}")
        seen.add(c.uid)
    packed: list[bytes] = []
    batch_dim: int | None = None
    for i, v in enumerate(vectors):
        dim, blob = _check_vector(v, f"{label}: vectors[{i}]")
        if batch_dim is None:
            batch_dim = dim
        elif dim != batch_dim:
            raise StoreError(
                f"{label}: vectors[{i}] has dim {dim} but the batch is "
                f"dim {batch_dim} - one store, one embedding space"
            )
        packed.append(blob)
    stored = _stored_dim(conn)
    if stored is not None and batch_dim != stored:
        raise StoreError(
            f"{label}: batch dim {batch_dim} != the store's dim {stored} "
            "- one store, one embedding space (the refusal names both)"
        )
    return batch_dim, packed


def _replace_one(conn: sqlite3.Connection, chunk: Chunk, dim: int,
                 blob: bytes) -> None:
    """Upsert = replace by uid: out with the old row, in with the new."""
    old = conn.execute("SELECT rowid FROM chunks WHERE uid=?",
                       (chunk.uid,)).fetchone()
    if old is not None:
        conn.execute("DELETE FROM chunks_fts WHERE rowid=?", (old[0],))
        conn.execute("DELETE FROM vectors WHERE uid=?", (chunk.uid,))
        conn.execute("DELETE FROM chunks WHERE uid=?", (chunk.uid,))
    cur = conn.execute(
        "INSERT INTO chunks (uid, source_id, heading, kind, source_file,"
        " ingest_date, tier, part, text) VALUES (?,?,?,?,?,?,?,?,?)",
        (chunk.uid, chunk.source_id, chunk.heading, chunk.kind,
         chunk.source_file, chunk.ingest_date, chunk.tier, chunk.part,
         chunk.text))
    conn.execute("INSERT INTO vectors (uid, dim, vec) VALUES (?,?,?)",
                 (chunk.uid, dim, blob))
    conn.execute("INSERT INTO chunks_fts (rowid, text) VALUES (?,?)",
                 (cur.lastrowid, chunk.text))


def upsert_chunks(conn: sqlite3.Connection, chunks: list[Chunk],
                  vectors: list[list[float]]) -> None:
    """Upsert chunks + their embedding vectors, atomically.

    embed.py (file 11) calls this with noorix-embed vectors; the
    battery calls it with synthetic ones - this module never calls
    a model either way. Same uid + new content = replacement (the
    refresh re-ingest); a refusal mid-batch writes nothing.
    """
    dim, packed = _validate_batch(conn, chunks, vectors)
    with conn:
        if _stored_dim(conn) is None:
            conn.execute("INSERT INTO meta (key, value) VALUES ('dim',?)",
                         (str(dim),))
        for c, blob in zip(chunks, packed):
            _replace_one(conn, c, dim, blob)


def dense_search(conn: sqlite3.Connection,
                 query_vector: list[float], *, top_k: int,
                 tier: str | None = None,
                 source_file: str | None = None) -> list[tuple[str, float]]:
    """Cosine search over the vectors. Filter BEFORE rank (2.1.2).

    Returns [(uid, score)], best first, higher-is-better, at most
    top_k, ties broken by uid (deterministic).
    """
    label = "dense_search(...)"
    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
        raise StoreError(f"{label}: top_k must be a positive int, got "
                         f"{top_k!r}")
    qdim, _ = _check_vector(query_vector, f"{label}: query_vector")
    stored = _stored_dim(conn)
    if stored is None:
        raise StoreError(f"{label}: the store is empty - upsert before "
                         "searching")
    if qdim != stored:
        raise StoreError(f"{label}: query dim {qdim} != the store's dim "
                         f"{stored} - the refusal names both")
    rows = conn.execute(
        "SELECT v.uid, v.vec FROM vectors v JOIN chunks c "
        "ON c.uid = v.uid WHERE (? IS NULL OR c.tier = ?) "
        "AND (? IS NULL OR c.source_file = ?)",
        (tier, tier, source_file, source_file)).fetchall()
    qnorm = math.sqrt(sum(x * x for x in query_vector))
    scored: list[tuple[float, str]] = []
    for uid, blob in rows:
        v = struct.unpack(f"<{len(blob) // 4}f", blob)
        dot = sum(a * b for a, b in zip(query_vector, v))
        vnorm = math.sqrt(sum(x * x for x in v))
        scored.append((dot / (qnorm * vnorm), uid))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [(uid, score) for score, uid in scored[:top_k]]


_WORD = re.compile(r"\w+", re.UNICODE)


def fts5_match_expression(query_text: str) -> str:
    """A natural-language question -> a safe FTS5 MATCH expression.

    The raw question was passed to MATCH, so any '?', '-', ':', '"' or
    operator word in an audience question was FTS5 syntax: measured
    2026-11-15, 'What tagline does the pitch deck open with?' raised
    'fts5: syntax error near "?"' and aborted eval.sh. Each word token
    is now quoted (a quoted string is never an operator) and the tokens
    are OR-ed, so BM25 ranks by how many terms a chunk shares. Returns
    "" when the text holds no word characters.
    """
    return " OR ".join(f'"{tok}"' for tok in _WORD.findall(query_text))


def bm25_search(conn: sqlite3.Connection, query_text: str, *, top_k: int,
                tier: str | None = None) -> list[tuple[str, float]]:
    """BM25 search over FTS5. Filter BEFORE rank (2.1.2).

    FTS5's bm25() is lower-is-better; this store negates it so both
    primitives share higher-is-better (one convention for search.py).
    Returns [(uid, score)], best first, at most top_k.
    """
    label = "bm25_search(...)"
    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
        raise StoreError(f"{label}: top_k must be a positive int, got "
                         f"{top_k!r}")
    if not isinstance(query_text, str) or not query_text.strip():
        raise StoreError(f"{label}: empty query text - refused")
    match_expr = fts5_match_expression(query_text)
    if not match_expr:
        raise StoreError(f"{label}: query {query_text!r} has no word "
                         "tokens - refused")
    try:
        rows = conn.execute(
            "SELECT c.uid, bm25(chunks_fts) AS raw FROM chunks_fts "
            "JOIN chunks c ON c.rowid = chunks_fts.rowid "
            "WHERE chunks_fts MATCH ? AND (? IS NULL OR c.tier = ?) "
            "ORDER BY raw ASC, c.rowid ASC LIMIT ?",
            (match_expr, tier, tier, top_k)).fetchall()
    except sqlite3.OperationalError as exc:
        raise StoreError(f"{label}: FTS5 rejected the query "
                         f"{query_text!r}: {exc}") from exc
    return [(uid, -raw) for uid, raw in rows]


def chunk_count(conn: sqlite3.Connection) -> int:
    """The committed chunk count (evidence for batteries and refresh)."""
    return int(conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])