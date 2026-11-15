"""PROOF BATTERY - api/schema.py (presenter file 25).

Pure data + validation - no network, no IO, no clocks. Exit 0
only on all-green. Proves: valid construction both doors both
personas, every field's refusal named, multi-problem messages
list every problem at once, the version stamped on every
answer, citations are display strings, defaults (persona
harmos), determinism, fail-closed types.

Usage: python3 prove_schema.py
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
_pkg("harmos_presenter.voice", PKG / "voice")
_pkg("harmos_presenter.api", PKG / "api")
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
_mod("harmos_presenter.corpus.store", "corpus/store.py")
_mod("harmos_presenter.corpus.embed", "corpus/embed.py")
_mod("harmos_presenter.corpus.rerank", "corpus/rerank.py")
_mod("harmos_presenter.retrieve.search", "retrieve/search.py")
_mod("harmos_presenter.answer.prompt", "answer/prompt.py")
_mod("harmos_presenter.answer.cite", "answer/cite.py")
_mod("harmos_presenter.answer.generate", "answer/generate.py")
_mod("harmos_presenter.answer.guards", "answer/guards.py")
_mod("harmos_presenter.router.intent", "router/intent.py")
_mod("harmos_presenter.voice.asr", "voice/asr.py")
_mod("harmos_presenter.voice.vad", "voice/vad.py")
_mod("harmos_presenter.voice.tts", "voice/tts.py")
_mod("harmos_presenter.voice.session", "voice/session.py")
schema_mod = _mod("harmos_presenter.api.schema", "api/schema.py")

Question = schema_mod.Question
Answer = schema_mod.Answer
HealthResponse = schema_mod.HealthResponse
SchemaError = schema_mod.SchemaError
SCHEMA_VERSION = schema_mod.SCHEMA_VERSION
PERSONAS = schema_mod.PERSONAS

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except SchemaError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


q = Question(question="What is the proof chain?",
             modality="asked aloud", session_id="s-1")
q.validate()
check("A1 a valid spoken question constructs and validates "
      "(persona defaults to harmos)", q.persona == "harmos")

q2 = Question(question="How do I verify?", modality="asked in writing",
              persona="noorix", session_id="s-1")
q2.validate()
check("A2 the typed door and the noorix persona both validate "
      "(the field exists NOW so app.py never reworks)",
      q2.persona == "noorix" and q2.modality == "asked in writing")

a = Answer.build(session_id="s-1", persona="noorix",
                modality="asked in writing",
                answer="Verify at harmos.ai [1].",
                citations=("Master Ledger, D85",),
                intent="verify-receipt")
check("A3 Answer.build stamps the schema version and carries "
      "display-string citations + intent",
      a.schema_version == SCHEMA_VERSION
      and a.citations == ("Master Ledger, D85",)
      and a.intent == "verify-receipt")

expect_raise("A4 empty question refused, named",
             lambda: Question(question="  ", modality="asked aloud",
                              session_id="s").validate(),
             "question")
expect_raise("A5 a bad modality refused, the two doors named",
             lambda: Question(question="q", modality="shouted",
                              session_id="s").validate(),
             "asked aloud", "asked in writing")
expect_raise("A6 a bad persona refused, both named",
             lambda: Question(question="q", modality="asked aloud",
                             persona="aegis",
                             session_id="s").validate(),
             "harmos", "noorix")
expect_raise("A7 empty session_id refused",
             lambda: Question(question="q", modality="asked aloud",
                              session_id=" ").validate(),
             "session_id")


def broken():
    bad = Question(question="", modality="shouted", persona="x",
                   session_id="")
    bad.validate()


expect_raise("A8 multi-problem refusal names EVERY problem in one "
             "message (the settings pattern)",
             broken, "question", "modality", "persona", "session_id")

expect_raise("A9 Answer.build refuses an empty answer",
             lambda: Answer.build(session_id="s", persona="harmos",
                                  modality="asked aloud",
                                  answer="  "),
             "answer")
expect_raise("A10 Answer.build refuses non-string citations",
             lambda: Answer.build(session_id="s", persona="harmos",
                                  modality="asked aloud", answer="a",
                                  citations=("Master Ledger, D118",
                                             42)),
             "citations[1]")
expect_raise("A11 Answer.build refuses an empty intent string",
             lambda: Answer.build(session_id="s", persona="harmos",
                                  modality="asked aloud", answer="a",
                                  intent="  "),
             "intent")

a1 = Answer.build(session_id="s", persona="harmos",
                  modality="asked aloud", answer="a",
                  citations=("Deck, Slide 5",))
a2 = Answer.build(session_id="s", persona="harmos",
                  modality="asked aloud", answer="a",
                  citations=("Deck, Slide 5",))
check("A12 deterministic: identical builds, identical objects",
      a1 == a2)

h = HealthResponse()
check("A13 the health reply is versioned and leaks nothing",
      h.schema_version == SCHEMA_VERSION and h.status == "ok")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)