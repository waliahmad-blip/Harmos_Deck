"""PROOF BATTERY - answer/generate.py (presenter file 17).

OFFLINE BY DESIGN: the chat call is an injected fake; NO test
touches the network. Exit 0 only on all-green. Proves: the s8
empty-retrieval law (fixed reply, no model call), payload purity
(temperature 0, max_tokens slot), [n] extraction (first-use
order, dedup, out-of-range ignored), finish-reason 'length'
refusal, one-choice contract, empty-content refusal, the
wrap-and-name refusals, determinism of the pure parts.

Usage: python3 prove_generate.py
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
_pkg("harmos_presenter.retrieve", PKG / "retrieve")
_pkg("harmos_presenter.answer", PKG / "answer")
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
_mod("harmos_presenter.corpus.store", "corpus/store.py")
_mod("harmos_presenter.corpus.embed", "corpus/embed.py")
_mod("harmos_presenter.corpus.rerank", "corpus/rerank.py")
_mod("harmos_presenter.retrieve.search", "retrieve/search.py")
_mod("harmos_presenter.answer.prompt", "answer/prompt.py")
_mod("harmos_presenter.answer.cite", "answer/cite.py")
gen_mod = _mod("harmos_presenter.answer.generate", "answer/generate.py")

SearchResult = sys.modules["harmos_presenter.retrieve.search"].SearchResult
NO_CITATION_REPLY = sys.modules["harmos_presenter.answer.prompt"].NO_CITATION_REPLY
generate_answer = gen_mod.generate_answer
extract_cited_uids = gen_mod.extract_cited_uids
build_chat_payload = gen_mod.build_chat_payload
GenerateError = gen_mod.GenerateError

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except GenerateError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def _res(i):
    return SearchResult(uid=f"syn:{i}", text=f"passage {i}",
                        heading=f"h{i}", source_file="syn.md",
                        tier="project facts", score=1.0 - 0.01 * i)


R3 = [_res(i) for i in range(3)]


def ok_fn(prompt, *, base_url, model, max_tokens, timeout):
    return {"choices": [{"message": {
        "content": "The chain is ML-DSA-87 plus anchoring [1], "
                   "with the daily root [2]; see also [1] again."},
        "finish_reason": "stop"}]}


calls = []


def counting_fn(prompt, *, base_url, model, max_tokens, timeout):
    calls.append(prompt)
    return ok_fn(prompt, base_url=base_url, model=model,
                 max_tokens=max_tokens, timeout=timeout)


check("A1 s8 rule 1: empty retrieval -> the fixed reply, ZERO model "
      "calls",
      generate_answer("q", [], base_url="http://b/v1", model="m")
      == (NO_CITATION_REPLY, []) and len(calls) == 0)

payload = build_chat_payload("prompt text", "noorix-judge")
check("A2 payload purity: one user message, temperature 0.0, "
      "max_tokens slot",
      payload == {"model": "noorix-judge",
                  "messages": [{"role": "user",
                                "content": "prompt text"}],
                  "temperature": 0.0, "max_tokens": 2048})

answer, cited = generate_answer("What is the chain?", R3,
                                 base_url="http://b/v1",
                                 model="noorix-judge",
                                 generate_fn=ok_fn)
print(f"[obs] answer={answer[:60]!r} cited={cited}")
check("A3 grounded answer returned with its cited uids (first-use "
      "order, dedup: [1],[2],[1] -> syn:0, syn:1)",
      cited == ["syn:0", "syn:1"], f"cited={cited}")

check("A4 out-of-range [99] ignored in extraction",
      extract_cited_uids("[99] [1] [0]", R3) == ["syn:0"])

check("A5 determinism of the pure parts: same prompt bytes -> same "
      "payload",
      build_chat_payload("p", "m") == build_chat_payload("p", "m"))

expect_raise("B1 finish_reason length refused, named",
             lambda: generate_answer(
                 "q", R3, base_url="http://b/v1", model="m",
                 generate_fn=lambda p, **k: {"choices": [
                     {"message": {"content": "truncated"},
                      "finish_reason": "length"}]}),
             "truncated", "max_tokens")
expect_raise("B2 empty content refused",
             lambda: generate_answer(
                 "q", R3, base_url="http://b/v1", model="m",
                 generate_fn=lambda p, **k: {"choices": [
                     {"message": {"content": "  "},
                      "finish_reason": "stop"}]}),
             "empty answer content")
expect_raise("B3 two choices refused (one answer is the contract)",
             lambda: generate_answer(
                 "q", R3, base_url="http://b/v1", model="m",
                 generate_fn=lambda p, **k: {"choices": [
                     {"message": {"content": "a"},
                      "finish_reason": "stop"}] * 2}),
             "one answer")
expect_raise("B4 missing choices refused",
             lambda: generate_answer(
                 "q", R3, base_url="http://b/v1", model="m",
                 generate_fn=lambda p, **k: {"model": "m"}),
             "choices")
expect_raise("B5 gateway failure wrapped, cause carried",
             lambda: generate_answer(
                 "q", R3, base_url="http://b/v1", model="m",
                 generate_fn=lambda p, **k: (_ for _ in ()).throw(
                     RuntimeError("gateway down (simulated)"))),
             "gateway down")
expect_raise("B6 empty question refused",
             lambda: generate_answer("  ", R3, base_url="http://b/v1",
                                     model="m"),
             "question")
expect_raise("B7 max_tokens floor refused",
             lambda: generate_answer("q", R3, base_url="http://b/v1",
                                     model="m", max_tokens=64),
             "256")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)