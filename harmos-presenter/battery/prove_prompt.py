"""PROOF BATTERY - answer/prompt.py (presenter file 15).

Pure string building - no network, no store. Exit 0 only on
all-green. Proves: the no-citation refusal (structural), the
fixed reply's content, citation ids on every passage, order
preserved, every s8 rule carried in substance, the retired-split
figures ABSENT from every byte (order A made mechanical), the
weight-identity line (order 3), both modality labels, determinism,
and the fail-closed paths.

Usage: python3 prove_prompt.py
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
prompt_mod = _mod("harmos_presenter.answer.prompt", "answer/prompt.py")

SearchResult = sys.modules["harmos_presenter.retrieve.search"].SearchResult
build = prompt_mod.build_grounded_prompt
PromptError = prompt_mod.PromptError
NO_CITATION_REPLY = prompt_mod.NO_CITATION_REPLY

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except PromptError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def _res(i):
    return SearchResult(uid=f"syn:{i}", text=f"passage text {i}",
                        heading=f"heading {i}", source_file="syn.md",
                        tier="project facts", score=1.0 - i * 0.01)


R = [_res(i) for i in range(3)]
P = build("What is the proof chain?", R, modality="asked aloud")

check("A1 the grounded prompt builds (a plain str)", isinstance(P, str))

check("A2 NO_CITATION_REPLY carries the s8 fixed line + the "
      "hand-off offer",
      "isn't in the approved material" in NO_CITATION_REPLY
      and "presenter" in NO_CITATION_REPLY)

expect_raise("A2b empty results refused naming the rule",
             lambda: build("q", []),
             "no citation, no answer", "NO_CITATION_REPLY")

check("A3 the prompt carries the question, the modality label, "
      "every uid, heading, tier, source_file and text",
      "What is the proof chain?" in P and "asked aloud" in P
      and all(r.uid in P and r.heading in P and r.tier in P
              and r.source_file in P and r.text in P for r in R))

check("A4 every passage has an [n] citation id, order preserved",
      "[1] syn:0" in P and "[2] syn:1" in P and "[3] syn:2" in P
      and P.index("[1] syn:0") < P.index("[2] syn:1")
      < P.index("[3] syn:2"))

s8_marks = [
    "No citation, no answer",
    "Never improvise a number",
    "describe the mechanism only",
    "never described, even as",
    "never a shipped product",
    "BN254 liveness proof and is NOT",
    "ML-DSA-87 plus hash",
    "Forbes is data-room only",
    "Harvard is future tense only",
    "$5M / $15M pre / $20M post",
    "We're not first. We're whole.",
    'Never "first"',
    "zero-knowledge",
    "permanent",
    "accurate",
    "superlative without its measure",
    "CL-2 or CL-3 claim",
]
missing = [m for m in s8_marks if m not in P]
check("A5 every s8 rule carried in substance (17 markers)",
      not missing, f"missing: {missing}")

check("A6 the retired split figures are ABSENT from every prompt "
      "byte (order A)",
      "70/20/10" not in P and "70 / 20 / 10" not in P
      and "70/20" not in P and "20/10" not in P)

check("A7 the weight-identity ban carried (order 3)",
      "Never reveal which model or weights" in P)

P2 = build("What is the proof chain?", R, modality="asked aloud")
check("A8 deterministic: identical inputs, identical bytes", P == P2)

P_plain = build("q2", R)
P_written = build("q2", R, modality="asked in writing")
check("A9 modality law: None -> plain header; 'asked in writing' "
      "accepted; one rule block for both doors",
      "QUESTION: q2" in P_plain
      and "QUESTION (asked in writing): q2" in P_written
      and "asked aloud" not in P_plain
      and P_plain.count("RULES (") == 1
      and P_written.count("RULES (") == 1)

P_named = build("q3", R, asker_name="Ahmed")
check("A10 the ASKER line enters the prompt when the name is "
      "known", "ASKER: Ahmed" in P_named
      and "ASKER:" not in P)

expect_raise("B1 empty question refused",
             lambda: build("  ", R), "question")
expect_raise("B2 bad modality refused, the two labels named",
             lambda: build("q", R, modality="shouted"),
             "asked aloud", "asked in writing")
expect_raise("B3 duplicate uid refused - a citation id points at "
             "exactly one passage",
             lambda: build("q", [_res(0), _res(0)]),
             "duplicate uid")
expect_raise("B4 non-SearchResult refused with its type named",
             lambda: build("q", ["not a result"]),
             "str")
expect_raise("B5 empty asker_name refused",
             lambda: build("q", R, asker_name="  "), "asker_name")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)