"""PROOF BATTERY - store.py (presenter file 10).

OFFLINE BY DESIGN: synthetic vectors, a tempdir db, zero network,
zero models. Exit 0 only on all-green. Proves: schema + reopen,
atomic upserts, cosine ranking with known ground truth, BM25
ranking, FILTER-BEFORE-RANK (the governor: a wrong-tier chunk is
never returned no matter how well it matches), idempotent
replace-by-uid, dim consistency with named refusals, batch
atomicity, determinism, and the fail-closed paths.

Usage: python3 prove_store.py
"""
from __future__ import annotations

import importlib.util
import math
import sqlite3
import sys
import tempfile
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
STAMP = "2026-11-10"
DIM = 12

TEXTS = [
    "quantum quantum ledger anchor",     # 0  project facts
    "ledger balance receipt",            # 1
    "gateway routing model",             # 2
    "conservation gate value",            # 3  (source_file special.md)
    "market corridor trade",              # 4  market
    "quantum market corridor",            # 5
    "tariff customs port",               # 6
    "adoption statute law",              # 7
    "glossary definition term",           # 8  glossary
    "meaning word entry",                 # 9
    "definition vocabulary",              # 10
    "lexical sense",                      # 11
]
TIERS = (["project facts"] * 4 + ["market"] * 4 + ["glossary"] * 4)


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
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
store_mod = _mod("harmos_presenter.corpus.store", "corpus/store.py")

Chunk = sys.modules["harmos_presenter.corpus.chunking"].Chunk
open_store = store_mod.open_store
upsert_chunks = store_mod.upsert_chunks
dense_search = store_mod.dense_search
bm25_search = store_mod.bm25_search
chunk_count = store_mod.chunk_count
StoreError = store_mod.StoreError

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except StoreError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def _unit(i):
    v = [0.0] * DIM
    v[i] = 1.0
    return v


def _chunk(i):
    return Chunk(
        text=TEXTS[i], source_id=f"syn:{i}", heading=f"heading {i}",
        kind="synthetic",
        source_file="special.md" if i == 3 else "synthetic.md",
        ingest_date=STAMP, tier=TIERS[i], part=None)


chunks = [_chunk(i) for i in range(12)]
vectors = [_unit(i) for i in range(12)]

with tempfile.TemporaryDirectory() as tmp:
    db = Path(tmp) / "store" / "harmos.sqlite"
    db.parent.mkdir()
    conn = open_store(db)
    conn2 = open_store(db)  # reopen over an existing store

    check("A1 open + reopen: schema idempotent, count 0",
          chunk_count(conn) == 0 and chunk_count(conn2) == 0)
    conn2.close()

    upsert_chunks(conn, chunks, vectors)
    dim_row = conn.execute(
        "SELECT value FROM meta WHERE key='dim'").fetchone()
    print(f"[obs] count={chunk_count(conn)} stored_dim={dim_row[0]} "
          f"fts5=live (schema created it)")
    check("A2 upsert 12 chunks + 12 unit vectors; count 12; dim recorded",
          chunk_count(conn) == 12 and dim_row is not None
          and int(dim_row[0]) == DIM)

    top = dense_search(conn, _unit(3), top_k=5)
    check("A3 dense ground truth: query e3 -> syn:3 first at ~1.0",
          top[0][0] == "syn:3" and math.isclose(top[0][1], 1.0,
                                                rel_tol=1e-6),
          f"top={top[:2]}")

    market = dense_search(conn, _unit(3), top_k=12, tier="market")
    check("A4 dense FILTER-BEFORE-RANK: tier 'market' excludes the "
          "best-matching project-facts chunk (syn:3) entirely",
          all(u.startswith(("syn:4", "syn:5", "syn:6", "syn:7"))
              for u, _ in market) and len(market) == 4,
          f"got {[u for u, _ in market]}")

    one = dense_search(conn, _unit(3), top_k=12,
                       source_file="special.md")
    check("A5 dense source_file filter: only syn:3 survives",
          [u for u, _ in one] == ["syn:3"])

    q = bm25_search(conn, "quantum", top_k=5)
    q_uids = [u for u, _ in q]
    check("A6 bm25 ground truth: 'quantum' -> syn:0 first (tf=2), "
          "syn:5 present, higher-is-better",
          q_uids[0] == "syn:0" and "syn:5" in q_uids
          and all(s > 0 for _, s in q), f"got {q}")

    qm = bm25_search(conn, "quantum", top_k=12, tier="market")
    check("A7 bm25 FILTER-BEFORE-RANK: tier 'market' returns only "
          "market chunks; syn:0 never ranked",
          [u for u, _ in qm] == ["syn:5"]
          and all(u in ("syn:4", "syn:5", "syn:6", "syn:7")
                  for u, _ in qm), f"got {qm}")

    replacement = _chunk(0)
    replacement = Chunk(text="replaced fresh tokens", source_id="syn:0",
                        heading="heading 0", kind="synthetic",
                        source_file="synthetic.md",
                        ingest_date=STAMP, tier="project facts", part=None)
    upsert_chunks(conn, [replacement], [_unit(11)])
    fresh = bm25_search(conn, "fresh", top_k=5)
    old = bm25_search(conn, "ledger anchor", top_k=12)
    check("A8 replace-by-uid: count stays 12, new text live, old text "
          "gone (idempotent refresh semantics)",
          chunk_count(conn) == 12
          and [u for u, _ in fresh] == ["syn:0"]
          and all(u != "syn:0" for u, _ in old))

    d1 = dense_search(conn, _unit(3), top_k=5)
    b1 = bm25_search(conn, "market", top_k=5)
    d2 = dense_search(conn, _unit(3), top_k=5)
    b2 = bm25_search(conn, "market", top_k=5)
    check("A9 deterministic: identical repeated searches, identical "
          "results", d1 == d2 and b1 == b2)

    expect_raise("A10 dim mismatch refuses, naming both dims",
                 lambda: upsert_chunks(conn, [_chunk(1)],
                                       [[1.0] * (DIM + 1)]),
                 str(DIM), str(DIM + 1))

    expect_raise("A11 batch length mismatch refuses",
                 lambda: upsert_chunks(conn, [_chunk(1), _chunk(2)],
                                       [_unit(1)]),
                 "2 chunks but 1 vectors")

    dup = [_chunk(1), _chunk(1)]
    before = chunk_count(conn)
    expect_raise("A12 duplicate uid in one batch refuses (atomic: "
                 "nothing written)",
                 lambda: upsert_chunks(conn, dup, [_unit(1), _unit(2)]),
                 "duplicate uid")
    check("A12b atomicity: the refused batch wrote nothing",
          chunk_count(conn) == before)

    expect_raise("B1 str path refused with type named",
                 lambda: open_store(str(db)), "pathlib.Path")
    expect_raise("B2 missing parent directory refuses, named",
                 lambda: open_store(Path(tmp) / "nope" / "s.db"),
                 "parent directory does not exist")
    expect_raise("B3 top_k must be positive (dense)",
                 lambda: dense_search(conn, _unit(0), top_k=0),
                 "top_k")
    expect_raise("B4 zero query vector refuses",
                 lambda: dense_search(conn, [0.0] * DIM, top_k=3),
                 "no direction")
    expect_raise("B5 empty bm25 query refuses",
                 lambda: bm25_search(conn, "   ", top_k=3),
                 "empty query text")
    conn.close()

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)