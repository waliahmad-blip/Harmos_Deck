"""PROOF BATTERY - embed.py (presenter file 11).

OFFLINE BY DESIGN: every gateway call is an injected fake; NO test
touches the network (design note 4). Exit 0 only on all-green.
Proves: the pure payload, order restoration from shuffled 'index'
responses, batching with call counting, end-to-end embed+upsert
through the real store, idempotent re-ingest, and the fail-closed
paths (counts, zero/non-finite vectors, missing data, gateway
errors, bad slots, empty batches).

Usage: python3 prove_embed.py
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
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
_mod("harmos_presenter.corpus.store", "corpus/store.py")
embed_mod = _mod("harmos_presenter.corpus.embed", "corpus/embed.py")

Chunk = sys.modules["harmos_presenter.corpus.chunking"].Chunk
open_store = sys.modules["harmos_presenter.corpus.store"].open_store
dense_search = sys.modules["harmos_presenter.corpus.store"].dense_search
chunk_count = sys.modules["harmos_presenter.corpus.store"].chunk_count
StoreError = sys.modules["harmos_presenter.corpus.store"].StoreError

build_request_payload = embed_mod.build_request_payload
embed_texts = embed_mod.embed_texts
embed_and_upsert = embed_mod.embed_and_upsert
EmbedError = embed_mod.EmbedError

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles, exc=EmbedError):
    try:
        fn()
    except exc as e:
        msg = str(e)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as e:
        return check(name, False,
                     f"wrong exception {type(e).__name__}: {e}")
    return check(name, False, "no exception raised")


def _vec_for(text: str) -> list[float]:
    """Deterministic fake embedding: same text -> same vector."""
    v = [float(len(text))] + [float(ord(c) % 97) for c in text[:7]]
    return (v + [0.5] * DIM)[:DIM]


def fake_gateway(texts, *, base_url, model, timeout):
    """Shuffles 'data' and sets 'index' - order must be RESTORED."""
    data = [{"embedding": _vec_for(t), "index": i}
            for i, t in enumerate(texts)]
    data.reverse()
    return {"data": data, "model": model}


def _chunk(i, text):
    return Chunk(text=text, source_id=f"emb:{i}", heading=f"h{i}",
                 kind="synthetic", source_file="emb.md",
                 ingest_date=STAMP, tier="project facts", part=None)


check("A1 pure payload: build_request_payload is the "
      "OpenAI-compatible body",
      build_request_payload(["a", "b"], "noorix-embed")
      == {"model": "noorix-embed", "input": ["a", "b"]})

texts5 = ["ledger anchor", "market corridor", "quantum seal",
          "gateway route", "balance weight"]
vecs = embed_texts(texts5, base_url="http://127.0.0.1:9/v1",
                   model="noorix-embed", embed_fn=fake_gateway)
check("A2 shuffled 'index' responses: order RESTORED, vec per text",
      vecs == [_vec_for(t) for t in texts5],
      f"got {[v[:2] for v in vecs[:2]]}")

calls = []


def counting_fake(texts, *, base_url, model, timeout):
    calls.append(len(texts))
    return fake_gateway(texts, base_url=base_url, model=model,
                        timeout=timeout)


calls.clear()
embed_texts(["x"] * 5, base_url="http://b/v1", model="m",
            batch_max=2, embed_fn=counting_fake)
check("A3 batching: 5 texts at batch_max=2 -> 3 calls (2+2+1)",
      calls == [2, 2, 1], f"calls={calls}")

with tempfile.TemporaryDirectory() as tmp:
    db = Path(tmp) / "store" / "h.sqlite"
    db.parent.mkdir()
    conn = open_store(db)
    chunks = [_chunk(i, texts5[i]) for i in range(5)]
    embed_and_upsert(conn, chunks, base_url="http://b/v1",
                     model="noorix-embed", embed_fn=fake_gateway)
    print(f"[obs] count={chunk_count(conn)} "
          f"dim={conn.execute(chr(34) + 'SELECT value FROM meta WHERE ' + chr(34) if False else 'SELECT value FROM meta WHERE key=?', ('dim',)).fetchone()[0]}")
    check("A4 end-to-end: 5 chunks embedded + upserted through the "
          "real store; dim recorded",
          chunk_count(conn) == 5)

    hit = dense_search(conn, _vec_for("market corridor"), top_k=1)
    check("A5 the vectors are live: exact-text query returns its own "
          "uid first", hit and hit[0][0] == "emb:1", f"hit={hit}")

    embed_and_upsert(conn, chunks, base_url="http://b/v1",
                     model="noorix-embed", embed_fn=fake_gateway)
    hit2 = dense_search(conn, _vec_for("market corridor"), top_k=1)
    check("A6 idempotent re-ingest: replace-by-uid keeps count 5, "
          "results identical", chunk_count(conn) == 5 and hit2 == hit)

    expect_raise("A7 wrong embedding count refused (3 in, 2 out)",
                 lambda: embed_texts(["a", "b", "c"],
                                     base_url="http://b/v1", model="m",
                                     embed_fn=lambda t, **k: {"data": [
                                         {"embedding": _vec_for("a"),
                                          "index": 0},
                                         {"embedding": _vec_for("b"),
                                          "index": 1}]}),
                 "expected 3 embeddings")

    expect_raise("A8 zero vector refused",
                 lambda: embed_texts(["a"], base_url="http://b/v1",
                                     model="m",
                                     embed_fn=lambda t, **k: {"data": [
                                         {"embedding": [0.0] * DIM,
                                          "index": 0}]}),
                 "zero vector")

    expect_raise("A9 non-finite embedding refused",
                 lambda: embed_texts(["a"], base_url="http://b/v1",
                                     model="m",
                                     embed_fn=lambda t, **k: {"data": [
                                         {"embedding": [float("nan")] * DIM,
                                          "index": 0}]}),
                 "not finite")

    expect_raise("A10 missing 'data' refused",
                 lambda: embed_texts(["a"], base_url="http://b/v1",
                                     model="m",
                                     embed_fn=lambda t, **k: {"model": "m"}),
                 "with 'data'")

    def boom(texts, *, base_url, model, timeout):
        raise RuntimeError("connection refused (simulated)")

    expect_raise("A11 gateway failure wrapped, cause carried",
                 lambda: embed_texts(["a"], base_url="http://b/v1",
                                     model="m", embed_fn=boom),
                 "connection refused")

    expect_raise("A12 dim mismatch propagates from the store, naming "
                 "both dims",
                 lambda: embed_and_upsert(
                     conn, [_chunk(9, "fresh text")],
                     base_url="http://b/v1", model="m",
                     embed_fn=lambda t, **k: {"data": [
                         {"embedding": [1.0] * (DIM + 4), "index": 0}]}),
                 "8", str(DIM + 4), exc=StoreError)

    conn.close()

expect_raise("B1 empty text list refused",
             lambda: embed_texts([], base_url="http://b/v1", model="m",
                                 embed_fn=fake_gateway),
             "non-empty list")
expect_raise("B2 empty string inside the list refused",
             lambda: embed_texts(["ok", "  "], base_url="http://b/v1",
                                 model="m", embed_fn=fake_gateway),
             "not a non-empty string")
expect_raise("B3 empty base_url refused (it is a settings slot)",
             lambda: embed_texts(["a"], base_url="  ", model="m",
                                 embed_fn=fake_gateway),
             "base_url")
expect_raise("B4 empty model refused (it is a settings slot)",
             lambda: embed_texts(["a"], base_url="http://b/v1", model="",
                                 embed_fn=fake_gateway),
             "model")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)