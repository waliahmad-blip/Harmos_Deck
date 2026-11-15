"""PROOF BATTERY - rerank.py (presenter file 12).

OFFLINE BY DESIGN: the gateway call is an injected fake; NO test
touches the network. Exit 0 only on all-green. Proves: payload
purity, shuffled-results restoration, the top-n cut, top_n >=
len, determinism, the score tiebreak, and the fail-closed paths.

Usage: python3 prove_rerank.py
"""
from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"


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
rerank_mod = _mod("harmos_presenter.corpus.rerank", "corpus/rerank.py")

build_request_payload = rerank_mod.build_request_payload
rerank_passages = rerank_mod.rerank_passages
RerankError = rerank_mod.RerankError

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except RerankError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def _score(p):
    return ((len(p) * 31 + ord(p[0])) % 97) / 97.0


def fake_rerank(query, passages, *, base_url, model, top_n, timeout):
    """Deterministic fake; returns results SHUFFLED (order must be
    restored by index, never trusted)."""
    ranked = sorted(range(len(passages)),
                    key=lambda i: (-_score(passages[i]), i))
    ranked = ranked[:min(top_n, len(passages))]
    results = [{"index": i, "relevance_score": _score(passages[i])}
               for i in ranked]
    results.reverse()
    return {"results": results, "model": model}


DOCS = ["quantum ledger anchor receipt", "market corridor trade flow",
        "gateway routing model slot", "conservation gate balance",
        "glossary definition entry"]


def _run(top_n, fn=fake_rerank):
    return rerank_passages("anchor", DOCS, base_url="http://b/v1",
                           model="bge-reranker", top_n=top_n, rerank_fn=fn)


check("A1 pure payload: the provisional served-reranker body",
      build_request_payload("q", ["a", "b"], "m", 3)
      == {"model": "m", "query": "q", "documents": ["a", "b"],
          "top_n": 3})

r3 = _run(3)
print(f"[obs] top3={r3}")
check("A2 shuffled results RESTORED by index, best-first",
      len(r3) == 3 and all(r3[i][1] >= r3[i + 1][1] for i in range(2))
      and [i for i, _ in r3] == [i for i, _ in sorted(r3, key=lambda t: (-t[1], t[0]))])

expected_top3 = sorted(range(len(DOCS)), key=lambda i: (-_score(DOCS[i]), i))[:3]
check("A3 the top-n cut returns exactly the model's best three",
      [i for i, _ in r3] == expected_top3,
      f"got {[i for i, _ in r3]} want {expected_top3}")

r_all = _run(10)
check("A4 top_n >= len: all 5 returned, ranked, deterministic order",
      len(r_all) == 5
      and [i for i, _ in r_all] == sorted(range(5),
                                          key=lambda i: (-_score(DOCS[i]), i)))

r_again = _run(3)
check("A5 deterministic: identical calls, identical output", r_again == r3)


def tie_fake(query, passages, *, base_url, model, top_n, timeout):
    return {"results": [{"index": 3, "relevance_score": 0.5},
                        {"index": 1, "relevance_score": 0.5}]}


ties = rerank_passages("q", ["a", "b", "c", "d"], base_url="http://b/v1",
                       model="m", top_n=2, rerank_fn=tie_fake)
check("A6 tiebreak: equal scores sort by position (deterministic)",
      ties == [(1, 0.5), (3, 0.5)], f"got {ties}")

expect_raise("B1 empty query refused",
             lambda: rerank_passages("  ", DOCS, base_url="http://b/v1",
                                     model="m", top_n=3),
             "query")
expect_raise("B2 empty passages refused",
             lambda: rerank_passages("q", [], base_url="http://b/v1",
                                     model="m", top_n=3),
             "passages")
expect_raise("B3 top_n must be positive",
             lambda: rerank_passages("q", DOCS, base_url="http://b/v1",
                                     model="m", top_n=0),
             "top_n")
expect_raise("B4 wrong result count is a named protocol break",
             lambda: rerank_passages(
                 "q", DOCS, base_url="http://b/v1", model="m", top_n=3,
                 rerank_fn=lambda q, p, **k: {"results": [
                     {"index": 0, "relevance_score": 0.9},
                     {"index": 1, "relevance_score": 0.8}]}),
             "expected exactly 3 results")
expect_raise("B5 missing 'results' refused",
             lambda: rerank_passages(
                 "q", DOCS, base_url="http://b/v1", model="m", top_n=2,
                 rerank_fn=lambda q, p, **k: {"model": "m"}),
             "lacks 'results'")
expect_raise("B6 non-finite score refused",
             lambda: rerank_passages(
                 "q", DOCS, base_url="http://b/v1", model="m", top_n=1,
                 rerank_fn=lambda q, p, **k: {"results": [
                     {"index": 0, "relevance_score": float("nan")}]}),
             "not finite")
expect_raise("B7 non-int index refused",
             lambda: rerank_passages(
                 "q", DOCS, base_url="http://b/v1", model="m", top_n=1,
                 rerank_fn=lambda q, p, **k: {"results": [
                     {"index": "0", "relevance_score": 0.9}]}),
             "index")
expect_raise("B8 duplicate index refused (order cannot restore)",
             lambda: rerank_passages(
                 "q", DOCS, base_url="http://b/v1", model="m", top_n=2,
                 rerank_fn=lambda q, p, **k: {"results": [
                     {"index": 2, "relevance_score": 0.9},
                     {"index": 2, "relevance_score": 0.8}]}),
             "duplicate index")
expect_raise("B9 out-of-range index refused",
             lambda: rerank_passages(
                 "q", DOCS, base_url="http://b/v1", model="m", top_n=1,
                 rerank_fn=lambda q, p, **k: {"results": [
                     {"index": 9, "relevance_score": 0.9}]}),
             "out of range")


def boom(query, passages, *, base_url, model, top_n, timeout):
    raise RuntimeError("connection refused (simulated)")


expect_raise("B10 gateway failure wrapped, cause carried",
             lambda: rerank_passages("q", DOCS, base_url="http://b/v1",
                                     model="m", top_n=2, rerank_fn=boom),
             "connection refused")
expect_raise("B11 empty base_url refused (a settings slot)",
             lambda: rerank_passages("q", DOCS, base_url=" ",
                                     model="m", top_n=2),
             "base_url")
expect_raise("B12 empty model refused (a settings slot)",
             lambda: rerank_passages("q", DOCS, base_url="http://b/v1",
                                     model="", top_n=2),
             "model")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)