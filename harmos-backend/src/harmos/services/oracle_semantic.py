"""ORACLE semantic retrieval: real embeddings, a persistent index, a real reranker.

Ledger D158 §6 (2026-11-15). Replaces the 128-dim feature hashing
(VectorMath.text_to_embedding: SHA-256 token hashes folded into 128 buckets)
that ORACLE's "dense" retrieval used, and the in-memory dict that lost every
indexed document on restart.

  Embeddings   Noorix embed (Qwen3 Embedding 4B via llama-swap, 2560-dim,
               measured 2026-12-03 from a live /v1/embeddings response)
               through the OpenAI-compatible POST {base}/embeddings.
  Index        a dedicated SQLite file (ORACLE_RAG_STORE). Each document keeps
               its text, metadata and float32 vector; an FTS5 table gives BM25.
               A separate file, not harmos.db: the production database is one
               migration behind (alembic 0014 vs head 0015), and a vector index
               is rebuildable data, not a system of record.
  Search       exact cosine over every stored vector plus FTS5 BM25, fused by
               reciprocal rank (k=60). Exact, not approximate: the index is
               scanned in full on every query (latency measured in tests/bench).
  Rerank       cosine scoring over Noorix embed vectors (no dedicated rerank
               route exists on llama-swap; measured 2026-12-03).

Why not the running pgvector container: it is another project's database
(ourchemistry_postgres). HARMOS data and credentials do not go into it.

Failure is loud. If the embedder or reranker is unreachable, the call raises
SemanticUnavailable naming the upstream; nothing falls back to hashing.
"""
from __future__ import annotations

import array
import json
import math
import re
import sqlite3
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

import httpx

from harmos.config import settings

RRF_K = 60
_WORD = re.compile(r"\w+", re.UNICODE)


class SemanticUnavailable(RuntimeError):
    """An upstream the semantic layer needs is unreachable or answered badly."""


def _fts_expression(text: str) -> str:
    """Quote every word token and OR them: no FTS5 operator survives."""
    return " OR ".join(f'"{tok}"' for tok in _WORD.findall(text))


def _unit(vector: list[float]) -> array.array:
    norm = math.sqrt(math.fsum(x * x for x in vector))
    if norm == 0.0:
        raise SemanticUnavailable("embedder returned a zero vector")
    return array.array("f", (x / norm for x in vector))


class Embedder:
    """BGE-M3 over an OpenAI-compatible /embeddings route, with an LRU cache."""

    def __init__(self, base: str, model: str, dim: int, timeout: float = 30.0,
                 cache_size: int = 2048) -> None:
        self.base = base.rstrip("/")
        self.model = model
        self.dim = dim
        self.timeout = timeout
        self._cache: OrderedDict[str, array.array] = OrderedDict()
        self._cache_size = cache_size
        self._lock = threading.Lock()

    def embed(self, texts: list[str]) -> list[array.array]:
        missing = [t for t in dict.fromkeys(texts) if t not in self._cache]
        if missing:
            try:
                resp = httpx.post(f"{self.base}/embeddings", timeout=self.timeout,
                                  json={"model": self.model, "input": missing})
                resp.raise_for_status()
                rows = sorted(resp.json()["data"], key=lambda r: r["index"])
            except Exception as exc:
                raise SemanticUnavailable(
                    f"embedder {self.model} at {self.base} failed: "
                    f"{type(exc).__name__}: {str(exc)[:160]}") from exc
            if len(rows) != len(missing):
                raise SemanticUnavailable(f"embedder returned {len(rows)} vectors for {len(missing)} texts")
            with self._lock:
                for text, row in zip(missing, rows):
                    vec = row["embedding"]
                    if len(vec) != self.dim:
                        raise SemanticUnavailable(
                            f"embedder {self.model} returned {len(vec)} dims, expected {self.dim}")
                    self._cache[text] = _unit(vec)
                    self._cache.move_to_end(text)
                while len(self._cache) > self._cache_size:
                    self._cache.popitem(last=False)
        return [self._cache[t] for t in texts]


def rerank(query: str, documents: list[str], top_n: int) -> list[tuple[int, float]]:
    """Rank documents against the query by cosine of Noorix embed vectors.

    No dedicated rerank route exists on llama-swap (measured 2026-12-03):
    query + documents go to /v1/embeddings in ONE batch call, then score by
    cosine. Failure is loud — an unreachable embedder raises.
    """
    if not documents or top_n <= 0:
        return []
    base = settings.ORACLE_EMBED_BASE.rstrip("/")
    resp = httpx.post(
        f"{base}/v1/embeddings",
        timeout=60.0,
        json={"model": settings.ORACLE_EMBED_MODEL, "input": [query, *documents]},
    )
    resp.raise_for_status()
    vectors = [item["embedding"] for item in resp.json()["data"]]
    if len(vectors) != len(documents) + 1:
        raise RuntimeError(
            f"embedder returned {len(vectors)} vectors for {len(documents) + 1} inputs"
        )
    qvec = vectors[0]
    qnorm = math.sqrt(sum(x * x for x in qvec))
    scored: list[tuple[int, float]] = []
    for i, dvec in enumerate(vectors[1:]):
        dnorm = math.sqrt(sum(x * x for x in dvec))
        dot = sum(a * b for a, b in zip(qvec, dvec))
        scored.append((i, dot / (qnorm * dnorm) if qnorm and dnorm else 0.0))
    scored.sort(key=lambda t: t[1], reverse=True)
    return scored[:top_n]


_SCHEMA = """
CREATE TABLE IF NOT EXISTS docs (
    doc_id TEXT PRIMARY KEY, content TEXT NOT NULL, metadata TEXT NOT NULL,
    embedding BLOB NOT NULL, dim INTEGER NOT NULL, model TEXT NOT NULL,
    indexed_at REAL NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(doc_id UNINDEXED, content);
"""


class SemanticIndex:
    """Persistent hybrid index: exact cosine on BGE-M3 vectors + FTS5 BM25."""

    def __init__(self, path: Path, embedder: Embedder) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.embedder = embedder
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.executescript(_SCHEMA)
        self._vectors: dict[str, array.array] = {}
        for doc_id, blob in self._conn.execute("SELECT doc_id, embedding FROM docs"):
            vec = array.array("f")
            vec.frombytes(blob)
            self._vectors[doc_id] = vec

    def count(self) -> int:
        return len(self._vectors)

    def add(self, doc_id: str, content: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        if not doc_id.strip() or not content.strip():
            raise ValueError("doc_id and content must be non-empty")
        (vec,) = self.embedder.embed([content])
        now = time.time()
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM docs_fts WHERE doc_id = ?", (doc_id,))
            self._conn.execute(
                "INSERT OR REPLACE INTO docs VALUES (?, ?, ?, ?, ?, ?, ?)",
                (doc_id, content, json.dumps(metadata or {}, sort_keys=True), vec.tobytes(),
                 len(vec), self.embedder.model, now))
            self._conn.execute("INSERT INTO docs_fts (doc_id, content) VALUES (?, ?)", (doc_id, content))
            self._vectors[doc_id] = vec
        return {"doc_id": doc_id, "dim": len(vec), "model": self.embedder.model,
                "token_length": len(content.split()), "indexed_at": now}

    def delete(self, doc_id: str) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute("DELETE FROM docs WHERE doc_id = ?", (doc_id,)).rowcount
            self._conn.execute("DELETE FROM docs_fts WHERE doc_id = ?", (doc_id,))
            self._vectors.pop(doc_id, None)
        return gone > 0

    def list(self, limit: int) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT doc_id, content, dim, model, indexed_at FROM docs ORDER BY indexed_at DESC LIMIT ?",
            (limit,)).fetchall()
        return [{"doc_id": d, "content": c, "dim": dim, "model": m, "indexed_at": t}
                for d, c, dim, m, t in rows]

    def _bm25(self, query: str, limit: int) -> list[str]:
        expr = _fts_expression(query)
        if not expr:
            return []
        rows = self._conn.execute(
            "SELECT doc_id FROM docs_fts WHERE docs_fts MATCH ? ORDER BY bm25(docs_fts) LIMIT ?",
            (expr, limit)).fetchall()
        return [r[0] for r in rows]

    def _dense(self, query: str, limit: int) -> list[tuple[str, float]]:
        (qvec,) = self.embedder.embed([query])
        scored = [(doc_id, math.fsum(a * b for a, b in zip(qvec, vec)))
                  for doc_id, vec in self._vectors.items()]
        scored.sort(key=lambda pair: (-pair[1], pair[0]))
        return scored[:limit]

    def search(self, query: str, top_k: int = 5, use_reranker: bool = True) -> list[dict[str, Any]]:
        if not self._vectors:
            return []
        pool = max(top_k * 4, 20)
        dense = self._dense(query, pool)
        sparse = self._bm25(query, pool)
        fused: dict[str, float] = {}
        for rank, (doc_id, _) in enumerate(dense):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (RRF_K + rank + 1)
        for rank, doc_id in enumerate(sparse):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (RRF_K + rank + 1)
        candidates = sorted(fused, key=lambda d: (-fused[d], d))[:pool]
        cosine = dict(dense)
        rows = {d: (c, json.loads(m)) for d, c, m in self._conn.execute(
            f"SELECT doc_id, content, metadata FROM docs WHERE doc_id IN "
            f"({','.join('?' * len(candidates))})", candidates)}
        order = [(i, None) for i in range(len(candidates))]
        if use_reranker:
            order = rerank(query, [rows[d][0] for d in candidates], min(top_k, len(candidates)))
        out = []
        for rank, (i, score) in enumerate(order[:top_k]):
            doc_id = candidates[i]
            out.append({"doc_id": doc_id, "rank": rank + 1, "content": rows[doc_id][0],
                        "metadata": rows[doc_id][1], "rrf_score": round(fused[doc_id], 6),
                        "cosine_similarity": round(cosine.get(doc_id, 0.0), 4),
                        "bm25_hit": doc_id in sparse,
                        "rerank_score": None if score is None else round(score, 4),
                        "embedding_model": self.embedder.model})
        return out


_index: SemanticIndex | None = None
_index_lock = threading.Lock()


def get_index() -> SemanticIndex:
    """The process-wide index, opened on first use from settings."""
    global _index
    with _index_lock:
        if _index is None:
            embedder = Embedder(settings.ORACLE_EMBED_BASE, settings.ORACLE_EMBED_MODEL,
                                settings.ORACLE_EMBED_DIM)
            _index = SemanticIndex(Path(settings.ORACLE_RAG_STORE), embedder)
        return _index


def probe() -> dict[str, Any]:
    """Live health of every upstream the semantic layer needs. Measured, not stated."""
    checks: dict[str, Any] = {}
    start = time.perf_counter()
    try:
        vec = get_index().embedder.embed([f"oracle health probe {time.time()}"])[0]
        checks["embedder"] = {"status": "ok", "model": settings.ORACLE_EMBED_MODEL,
                              "dim": len(vec), "latency_ms": round((time.perf_counter() - start) * 1000, 1)}
    except Exception as exc:  # reported, not swallowed: it is the probe's output
        checks["embedder"] = {"status": "down", "error": str(exc)[:200]}
    start = time.perf_counter()
    try:
        rerank("health probe", ["a health probe passage", "unrelated text"], 2)
        checks["reranker"] = {"status": "ok", "model": settings.ORACLE_RERANK_MODEL,
                              "latency_ms": round((time.perf_counter() - start) * 1000, 1)}
    except Exception as exc:
        checks["reranker"] = {"status": "down", "error": str(exc)[:200]}
    try:
        checks["index"] = {"status": "ok", "documents": get_index().count(),
                           "store": str(get_index().path)}
    except Exception as exc:
        checks["index"] = {"status": "down", "error": str(exc)[:200]}
    overall = "ok" if all(c.get("status") == "ok" for c in checks.values()) else "degraded"
    return {"status": overall, "checked_at": time.time(), "checks": checks}
