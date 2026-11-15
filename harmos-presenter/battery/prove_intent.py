"""PROOF BATTERY - router/intent.py (presenter file 19).

OFFLINE BY DESIGN: the router call is an injected fake. Exit 0
only on all-green. Proves: the frozen five-label vocabulary,
payload purity, parse law (case, confidence range, extra-token
and out-of-vocabulary refusals), all five labels round-trip,
response-shape refusals, the wrap, slot refusals, determinism.

Usage: python3 prove_intent.py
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
_pkg("harmos_presenter.router", PKG / "router")
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
_mod("harmos_presenter.corpus.store", "corpus/store.py")
_mod("harmos_presenter.corpus.embed", "corpus/embed.py")
_mod("harmos_presenter.corpus.rerank", "corpus/rerank.py")
_mod("harmos_presenter.retrieve.search", "retrieve/search.py")
_mod("harmos_presenter.answer.prompt", "answer/prompt.py")
_mod("harmos_presenter.answer.cite", "answer/cite.py")
_mod("harmos_presenter.answer.generate", "answer/generate.py")
_mod("harmos_presenter.answer.guards", "answer/guards.py")
intent_mod = _mod("harmos_presenter.router.intent", "router/intent.py")

INTENT_LABELS = intent_mod.INTENT_LABELS
build_intent_payload = intent_mod.build_intent_payload
parse_intent = intent_mod.parse_intent
classify_intent = intent_mod.classify_intent
IntentError = intent_mod.IntentError

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except IntentError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def _router(saying: str):
    def fn(question, *, base_url, model, timeout):
        return {"choices": [{"message": {"content": saying},
                             "finish_reason": "stop"}]}
    return fn


check("A1 the vocabulary frozen: exactly the five s3-line-60 "
      "labels, in order",
      INTENT_LABELS == ("deck", "logistics", "verify-receipt",
                        "money-legal", "off-corpus"))

payload = build_intent_payload("What is the moat?", "noorix-router")
check("A2 payload purity: one user message with the instruction, "
      "temperature 0.0, max_tokens 16, reasoning_effort none",
      # 2026-11-15: reasoning_effort "none" added - the live intent model
      # reasons by default and returned empty content (eval.sh abort).
      payload == {"model": "noorix-router",
                  "messages": [{"role": "user", "content": (
                      "Classify the audience question into exactly "
                      "one label from this list: deck, logistics, "
                      "verify-receipt, money-legal, off-corpus. "
                      "Reply with the label alone, optionally "
                      "followed by one confidence number between 0 "
                      "and 1. Nothing else.\n\nQuestion: What is "
                      "the moat?")}],
                  "temperature": 0.0, "max_tokens": 16,
                  "reasoning_effort": "none"})

check("A3 parse law: bare label, case-insensitive, confidence "
      "float, whitespace-stripped",
      parse_intent("deck") == ("deck", None)
      and parse_intent("  Deck ") == ("deck", None)
      and parse_intent("money-legal 0.8") == ("money-legal", 0.8)
      and parse_intent("verify-receipt 0.65")
      == ("verify-receipt", 0.65))

round_trips = all(
    classify_intent("q", base_url="http://b/v1", model="r",
                    classify_fn=_router(lab)) == (lab, None)
    for lab in INTENT_LABELS)
check("A4 all five labels round-trip through classify", round_trips)

expect_raise("A5 out-of-vocabulary label refused, the five named",
             lambda: parse_intent("gossip"),
             "gossip", "off-corpus")
expect_raise("A6 confidence out of range refused",
             lambda: parse_intent("deck 1.5"), "[0, 1]")
expect_raise("A7 non-numeric confidence refused",
             lambda: parse_intent("deck high"), "not a number")
expect_raise("A8 extra tokens refused",
             lambda: parse_intent("deck and other words"),
             "'label confidence'")
expect_raise("A9 truncated label refused (finish length)",
             lambda: classify_intent(
                 "q", base_url="http://b/v1", model="r",
                 classify_fn=lambda q, **k: {"choices": [
                     {"message": {"content": "ver"},
                      "finish_reason": "length"}]}),
             "truncated")
expect_raise("A10 two choices refused (one classification is the "
              "contract)",
              lambda: classify_intent(
                  "q", base_url="http://b/v1", model="r",
                  classify_fn=lambda q, **k: {"choices": [
                      {"message": {"content": "deck"},
                       "finish_reason": "stop"}] * 2}),
              "one classification")
expect_raise("A11 empty classifier output refused",
             lambda: parse_intent("  "), "empty classifier output")
expect_raise("A12 gateway failure wrapped, cause carried",
             lambda: classify_intent(
                 "q", base_url="http://b/v1", model="r",
                 classify_fn=lambda q, **k: (_ for _ in ()).throw(
                     RuntimeError("router down (simulated)"))),
             "router down")
expect_raise("B1 empty question refused",
             lambda: classify_intent("  ", base_url="http://b/v1",
                                     model="r"),
             "question")
expect_raise("B2 empty model refused (a settings slot)",
             lambda: classify_intent("q", base_url="http://b/v1",
                                     model=" "),
             "model")

p2 = build_intent_payload("What is the moat?", "noorix-router")
check("A13 deterministic: identical inputs, identical payload "
      "bytes", p2 == payload)

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)