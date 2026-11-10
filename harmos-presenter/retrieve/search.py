"""HARMOS PRESENTER - HYBRID SEARCH (query -> reranked passages).

File 14 of the presenter build. VOICE_PRESENTER §3 line 55 is
the authority: 'retrieve/search.py # hybrid query -> reranked
passages + citation ids'.

THE SPEED GOVERNORS (order 2.1, binding from line one):
- 2.1.1 THE QUERY IS EMBEDDED ONCE per question (embed_texts on
  a one-element list); the corpus is never re-embedded at
  question time. top_k is validated to 24-32 and top_n to 4-8 -
  the founder's bands, enforced as named refusals, not prose.
- 2.1.2 TIER-AWARE RETRIEVAL IS CALLER-OWNED: this function takes
  the tier hint the intent router (file 19) decides and hands it
  to both store primitives, which filter BEFORE ranking (proven
  in file 10's battery). search.py never guesses intent.
- 2.1.3 The presenter answers from these retrieved passages ONLY;
  the result carries exactly what citing needs (uid, text,
  heading, source_file, tier) and nothing else.
- 2.1.4 No live-web call sits in this path: the gateway embed +
  rerank are the fleet (§4); both are injectable, and the battery
  runs fully offline.
- 2.1.5 p50/p95 targets are founder-set at eval (files 26-29).
- 2.1.6 These governors live here from the first line.

FUSION: Reciprocal Rank Fusion - rank-based, deterministic, zero
tuning weights (no invented numbers). RRF_K = 60 is the published
default (Cormack et al., SIGIR 2009, 'Reciprocal Rank Fusion
outperforms Condorcet and individual Rank Learning Methods'),
carried as a module constant, overridable per call.

Dterminism: RRF is computed from ranks; ties break by uid; the
reranker's output order is RESTORED by index (file 12's law). No
clocks, no randomness - same store, same query, same result.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from ..corpus.embed import embed_texts
from ..corpus.rerank import rerank_passages
from ..corpus.store import bm25_search, dense_search

__all__ = ["RRF_K", "TOP_K_BAND", "TOP_N_BAND", "SearchResult",
           "SearchError", "fuse_rrf", "hybrid_search"]

RRF_K = 60
TOP_K_BAND = (24, 32)
TOP_N_BAND = (4, 8)


class SearchError(RuntimeError):
    """Search refused; names the input."""


@dataclass(frozen=True)
class SearchResult:
    """One reranked passage with its citation id - §3 line 55's
    output: 'reranked passages + citation ids'. Everything
    cite.py (16) needs, nothing it does not."""
    uid: str
    text: str
    heading: str
    source_file: str
    tier: str
    score: float


def _validate_band(name: str, value: object, band: tuple[int, int]) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise SearchError(f"hybrid_search: {name} must be an int, got "
                          f"{value!r}")
    low, high = band
    if not low <= value <= high:
        raise SearchError(
            f"hybrid_search: {name}={value} is outside the founder's "
            f"band {low}-{high} (order 2.1.1) - the band is the law, "
            "not a suggestion")
    return value


def fuse_rrf(dense: list[tuple[str, float]],
             sparse: list[tuple[str, float]],
             *, rrf_k: int = RRF_K) -> list[tuple[str, float]]:
    """Reciprocal Rank Fusion over the two primitive rankings.

    Pure, deterministic, battery-testable: score(uid) =
    sum 1/(rrf_k + rank) per list containing it; ties break by
    uid. Returns [(uid, fused_score)], best first.
    """
    fused: dict[str, float] = {}
    for ranking in (dense, sparse):
        for rank, (uid, _) in enumerate(ranking, start=1):
            fused[uid] = fused.get(uid, 0.0) + 1.0 / (rrf_k + rank)
    return sorted(fused.items(), key=lambda t: (-t[1], t[0]))


def _fetch_passages(conn: sqlite3.Connection,
                    uids: list[str]) -> list[tuple]:
    """Chunk rows for the fused uids, in the given order."""
    marks = ",".join("?" * len(uids))
    rows = {row[0]: row for row in conn.execute(
        f"SELECT uid, text, heading, source_file, tier FROM chunks "
        f"WHERE uid IN ({marks})", tuple(uids))}
    missing = [u for u in uids if u not in rows]
    if missing:
        raise SearchError(
            f"hybrid_search: the store lost chunks mid-query: "
            f"{missing[:5]} - refusing to answer from a torn read")
    return [rows[u] for u in uids]


def hybrid_search(conn: sqlite3.Connection, query: str, *,
                  base_url: str, embed_model: str,
                  rerank_model: str, tier: str | None = None,
                  top_k: int = 24, top_n: int = 8,
                  rrf_k: int = RRF_K, embed_fn=None, rerank_fn=None,
                  timeout: float = 60.0) -> list[SearchResult]:
    """Hybrid query -> fused -> reranked passages with citation ids.

    conn: the open store (file 10). query: the audience's question.
    tier: the router's hint (file 19 owns routing) - handed to
    both primitives, which filter before ranking. top_k within
    24-32, top_n within 4-8 (governor bands, enforced).
    embed_fn / rerank_fn: injectable for offline batteries.
    """
    label = "hybrid_search"
    if not isinstance(query, str) or not query.strip():
        raise SearchError(f"{label}: query must be a non-empty string, "
                          f"got {query!r}")
    _validate_band("top_k", top_k, TOP_K_BAND)
    _validate_band("top_n", top_n, TOP_N_BAND)
    if not isinstance(rrf_k, int) or isinstance(rrf_k, bool) or rrf_k <= 0:
        raise SearchError(f"{label}: rrf_k must be a positive int, got "
                          f"{rrf_k!r}")
    if tier is not None and (not isinstance(tier, str) or not tier.strip()):
        raise SearchError(f"{label}: tier must be None or a non-empty "
                          f"string, got {tier!r}")
    try:
        query_vector = embed_texts([query], base_url=base_url,
                                   model=embed_model, embed_fn=embed_fn,
                                   timeout=timeout)[0]
    except RuntimeError as exc:
        raise SearchError(f"{label}: the query embed refused: {exc}") from exc
    dense = dense_search(conn, query_vector, top_k=top_k, tier=tier)
    sparse = bm25_search(conn, query, top_k=top_k, tier=tier)
    if not dense and not sparse:
        return []
    fused = fuse_rrf(dense, sparse, rrf_k=rrf_k)[:top_k]
    uids = [u for u, _ in fused]
    passages = _fetch_passages(conn, uids)
    try:
        reranked = rerank_passages(query, [row[1] for row in passages],
                                   base_url=base_url,
                                   model=rerank_model, top_n=top_n,
                                   rerank_fn=rerank_fn, timeout=timeout)
    except RuntimeError as exc:
        raise SearchError(f"{label}: the rerank refused: {exc}") from exc
    out: list[SearchResult] = []
    for position, score in reranked:
        uid, text, heading, source_file, chunk_tier = passages[position]
        out.append(SearchResult(uid=uid, text=text, heading=heading,
                                source_file=source_file,
                                tier=chunk_tier, score=score))
    return out