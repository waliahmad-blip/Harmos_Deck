"""PROOF BATTERY - retrieve/search.py (presenter file 14).

OFFLINE BY DESIGN: embed and rerank are injected fakes; the store
is a small synthetic db with known ground truth; NO test touches
the network. The primitives are each proven on the REAL corpus by
files 10-13's batteries; this battery proves the COMPOSITION:
fusion math, the governor bands, tier handoff, the top-n cut,
one-embed-per-question, citation-id mapping, determinism, and
the fail-closed paths.

Usage: python3 prove_search.py
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
import tempfile
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
STAMP = "2026-11-10"
DIM = 8


def _pkg(name, path):
    mod = types.ModuleType(name)
    mod.__path__ = [str(path)]
    sys.modules[name] = mod
    return mod


def _mod(name, relpath):
    spec = importlib.util.spec_from_file_location(name, PKG / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_pkg("harmos_presenter", PKG)
_pkg("harmos_presenter.corpus", PKG / "corpus")
_pkg("harmos_presenter.retrieve", PKG / "retrieve")
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
_mod("harmos_presenter.corpus.store", "corpus/store.py")
_mod("harmos_presenter.corpus.embed", "corpus/embed.py")
_mod("harmos_presenter.corpus.rerank", "corpus/rerank.py")
search_mod = _mod("harmos_presenter.retrieve.search", "retrieve/search.py")

Chunk = sys.modules["harmos_presenter.corpus.chunking"].Chunk
open_store = sys.modules["harmos_presenter.corpus.store"].open_store
upsert = sys.modules["harmos_presenter.corpus.store"].upsert_chunks

fuse_rrf = search_mod.fuse_rrf
hybrid_search = search_mod.hybrid_search
SearchError = search_mod.SearchError
RRF_K = search_mod.RRF_K

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except SearchError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def _vec(i):
    v = [0.0] * DIM
    v[i % DIM] = 1.0
    if i >= DIM:
        v[0] = 0.5
    return v


def _vec_text(t):
    """Deterministic fake query embedding: e_i for text_i's index."""
    return _vec(TEXTS.index(t) if t in TEXTS else 0)


TEXTS = ["quantum ledger anchor", "market corridor trade",
         "gateway route model", "conservation balance gate",
         "tariff customs port", "glossary term definition",
         "statute adoption law", "receipt verify chain"]
TIERS = ["project facts"] * 4 + ["market"] * 2 + ["glossary"] * 2

embed_calls = []


def fake_embed(texts, *, base_url, model, timeout):
    embed_calls.append(list(texts))
    return {"data": [{"embedding": _vec_text(t), "index": i}
                     for i, t in enumerate(texts)]}


def fake_rerank(query, passages, *, base_url, model, top_n, timeout):
    """Reranks by simple relevance heuristic: the passage sharing a
    word with the query first; ties by length (deterministic)."""
    qwords = set(query.split())
    ranked = sorted(range(len(passages)),
                    key=lambda i: (-len(qwords & set(passages[i].split())),
                                   len(passages[i]), i))
    results = [{"index": i, "relevance_score":
                1.0 - 0.01 * ranked.index(i)} for i in ranked[:top_n]]
    return {"results": results}


with tempfile.TemporaryDirectory() as tmp:
    db = Path(tmp) / "store" / "h.sqlite"
    db.parent.mkdir()
    conn = open_store(db)
    chunks = [Chunk(text=TEXTS[i], source_id=f"syn:{i}",
                    heading=f"h{i}", kind="synthetic",
                    source_file="syn.md", ingest_date=STAMP,
                    tier=TIERS[i], part=None) for i in range(8)]
    upsert(conn, chunks, [_vec(i) for i in range(8)])

    check("A1 RRF fusion math: a uid in both lists outranks a uid in "
          "one, at equal ranks",
          fuse_rrf([("a", 0.9), ("b", 0.8)],
                   [("b", 0.95), ("c", 0.7)])[0][0] == "b")

    rrf_only_dense = fuse_rrf([("a", 0.9)], [])
    rrf_expected = 1.0 / (RRF_K + 1)
    check("A2 RRF constant honored (k=60: rank-1 alone scores 1/61)",
          abs(rrf_only_dense[0][1] - rrf_expected) < 1e-12)

    embed_calls.clear()
    res = hybrid_search(conn, "quantum ledger anchor",
                        base_url="http://b/v1", embed_model="noorix-embed",
                        rerank_model="bge-reranker", top_k=24, top_n=8,
                        embed_fn=fake_embed, rerank_fn=fake_rerank)
    print(f"[obs] results={[(r.uid, round(r.score, 3)) for r in res]} "
          f"embed_calls={embed_calls}")
    check("A3 end-to-end: query embedded EXACTLY ONCE (governor "
          "2.1.1), passages returned with citation ids",
          len(embed_calls) == 1 and len(embed_calls[0]) == 1
          and all(isinstance(r, search_mod.SearchResult) for r in res))

    check("A4 the exact-match passage (syn:0) ranks first",
          res and res[0].uid == "syn:0",
          f"first={res[0].uid if res else None}")

    check("A5 results carry the citing fields (uid, text, heading, "
          "source_file, tier)",
          all(r.source_file == "syn.md" and r.tier in TIERS
              and r.heading.startswith("h") and r.text in TEXTS
              for r in res))

    res_tier = hybrid_search(conn, "quantum ledger anchor",
                             base_url="http://b/v1",
                             embed_model="noorix-embed",
                             rerank_model="bge-reranker",
                             tier="glossary", top_k=24, top_n=4,
                             embed_fn=fake_embed, rerank_fn=fake_rerank)
    check("A6 tier handoff honored: glossary-only returns only "
          "glossary chunks (the store filtered before rank)",
          res_tier and all(r.tier == "glossary" for r in res_tier)
          and len(res_tier) <= 4, f"tiers={[r.tier for r in res_tier]}")

    res_n4 = hybrid_search(conn, "market corridor trade",
                           base_url="http://b/v1",
                           embed_model="m", rerank_model="m",
                           top_k=24, top_n=4,
                           embed_fn=fake_embed, rerank_fn=fake_rerank)
    check("A7 the top-n cut: top_n=4 returns at most 4",
          len(res_n4) <= 4, f"got {len(res_n4)}")

    r1 = hybrid_search(conn, "quantum ledger anchor",
                       base_url="http://b/v1", embed_model="m",
                       rerank_model="m", embed_fn=fake_embed,
                       rerank_fn=fake_rerank)
    r2 = hybrid_search(conn, "quantum ledger anchor",
                       base_url="http://b/v1", embed_model="m",
                       rerank_model="m", embed_fn=fake_embed,
                       rerank_fn=fake_rerank)
    check("A8 deterministic: identical queries, identical results",
          r1 == r2)

    expect_raise("B1 empty query refused",
                 lambda: hybrid_search(conn, "  ", base_url="http://b/v1",
                                       embed_model="m", rerank_model="m",
                                       embed_fn=fake_embed,
                                       rerank_fn=fake_rerank),
                 "query")
    expect_raise("B2 top_k below the founder's band refused (23)",
                 lambda: hybrid_search(conn, "q", base_url="http://b/v1",
                                       embed_model="m", rerank_model="m",
                                       top_k=23, embed_fn=fake_embed,
                                       rerank_fn=fake_rerank),
                 "24-32")
    expect_raise("B3 top_k above the band refused (33)",
                 lambda: hybrid_search(conn, "q", base_url="http://b/v1",
                                       embed_model="m", rerank_model="m",
                                       top_k=33, embed_fn=fake_embed,
                                       rerank_fn=fake_rerank),
                 "24-32")
    expect_raise("B4 top_n below the band refused (3)",
                 lambda: hybrid_search(conn, "q", base_url="http://b/v1",
                                       embed_model="m", rerank_model="m",
                                       top_n=3, embed_fn=fake_embed,
                                       rerank_fn=fake_rerank),
                 "4-8")
    expect_raise("B5 empty tier string refused",
                 lambda: hybrid_search(conn, "q", base_url="http://b/v1",
                                       embed_model="m", rerank_model="m",
                                       tier="  ", embed_fn=fake_embed,
                                       rerank_fn=fake_rerank),
                 "tier")

    def boom_embed(texts, *, base_url, model, timeout):
        raise RuntimeError("gateway down (simulated)")

    expect_raise("B6 embed failure wrapped",
                 lambda: hybrid_search(conn, "q", base_url="http://b/v1",
                                       embed_model="m", rerank_model="m",
                                       embed_fn=boom_embed,
                                       rerank_fn=fake_rerank),
                 "query embed refused")
    conn.close()

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)