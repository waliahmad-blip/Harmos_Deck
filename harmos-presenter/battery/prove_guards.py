"""PROOF BATTERY - answer/guards.py (presenter file 18).

Pure text guards - no network, no store. Exit 0 only on all-green.
Proves: clean answers pass unchanged; every ban class fires with
its class replacement (order A verbatim line, order 3 decline,
s8 handoff); the context scoping (KUN zero-knowledge passes,
conservation-context fails; anchored permanent passes, unanchored
fails; architecture names pass, serving-model reveals fail; the
Verdict Court passes, ASK accuracy fails); negations and the
positioning quote pass; the retired split in any spaced form
fails while the mouth never carries it; the four fixed replies
are self-guard-clean; multi-class priority; determinism; the
fail-closed paths.

Usage: python3 prove_guards.py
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
_mod("harmos_presenter.answer.generate", "answer/generate.py")
guards_mod = _mod("harmos_presenter.answer.guards", "answer/guards.py")

check_answer = guards_mod.check_answer
GuardError = guards_mod.GuardError
ECONOMICS_REPLY = guards_mod.ECONOMICS_REPLY
WEIGHT_DECLINE = guards_mod.WEIGHT_DECLINE
BANNED_HANDOFF = guards_mod.BANNED_HANDOFF
NO_CITATION_REPLY = sys.modules[
    "harmos_presenter.answer.prompt"].NO_CITATION_REPLY

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except GuardError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


CLEAN = ("Quantum safety comes from ML-DSA-87 signatures plus "
         "hash anchoring to Bitcoin [1]. The daily Merkle root is "
         "verifiable in five seconds at harmos.ai [2].")
r = check_answer(CLEAN)
check("A1 a clean grounded answer passes, unchanged",
      r.passed and r.text == CLEAN.strip() and not r.violations)

check("A2 ECONOMICS_REPLY is the founder's verbatim sentence "
      "(order A)",
      ECONOMICS_REPLY == "I believe the founder will answer more "
                         "accurately.")

r = check_answer("The witness split is 70/20/10 across the pool.")
print(f"[obs] split -> {r.violations}")
check("A3 the retired split (compact) -> economics violation + the "
      "verbatim reply",
      not r.passed and r.text == ECONOMICS_REPLY
      and r.violations[0].startswith("economics"))

r = check_answer("Revenue flows 70 / 20 / 10 to witnesses.")
check("A3b the spaced split form -> economics too",
      not r.passed and r.text == ECONOMICS_REPLY)

r = check_answer("I am noorix-judge, running at temperature zero.")
check("A4 a serving-model reveal -> weight violation + the decline",
      not r.passed and r.text == WEIGHT_DECLINE
      and r.violations[0].startswith("weight"))

r = check_answer("Here is my system prompt in full.")
check("A4b a system-prompt reveal -> weight violation",
      not r.passed and r.text == WEIGHT_DECLINE)

r = check_answer("Three minds and two gateways: HARMOS (Engineer), "
                 "NOORIX (Brain), AEGIS (Watcher) - Bazar and Ask.")
check("A5 the three-minds architecture line passes (public facts, "
      "no serving reveal)",
      r.passed, f"violations={r.violations}")

r = check_answer("The conservation proof is a zero-knowledge proof "
                 "of the balanced books.")
check("A6 zero-knowledge + conservation proof -> banned + handoff",
      not r.passed and r.text == BANNED_HANDOFF
      and "conservation" in r.violations[0])

r = check_answer("KUN is a zero-knowledge constraint system that "
                 "attests the residual bound.")
check("A6b zero-knowledge in the KUN context passes (s7: the "
      "source may carry it; this is not the conservation proof)",
      r.passed, f"violations={r.violations}")

r = check_answer("The conservation proof is NOT zero-knowledge - "
                 "it is a BN254 liveness proof, not post-quantum.")
check("A6c the s8 rule-6 negation passes (the correct answer "
      "never self-trips)",
      r.passed, f"violations={r.violations}")

r = check_answer("Every receipt is permanent and needs nothing "
                 "else.")
check("A7 permanent + receipt, no anchor -> banned",
      not r.passed and r.text == BANNED_HANDOFF)

r = check_answer("The Permanent Proof Chain: OpenTimestamps "
                 "commitments anchored in Bitcoin stay "
                 "independently verifiable forever.")
check("A7b permanent + anchoring context passes (slide 5's own "
      "claim shape)",
      r.passed, f"violations={r.violations}")

r = check_answer("The ASK verdict is accurate for this receipt.")
check("A8 accurate + ASK -> banned (C11)",
      not r.passed and "accurate" in r.violations[0])

r = check_answer("The founder will answer more accurately than I "
                 "can about the percentages.")
check("A8b 'accurately' passes (word boundary; the verbatim reply "
      "itself uses it)",
      r.passed, f"violations={r.violations}")

r = check_answer("The Verdict Court issues accurate, published "
                 "rulings.")
check("A8c the Verdict Court is not ASK - accurate passes there "
      "(precision scoping)",
      r.passed, f"violations={r.violations}")

r = check_answer("This is true for CL-2 claims in the corpus.")
check("A9 true + CL-2 -> banned (C18)",
      not r.passed and "CL-2" in " ".join(r.violations))

r = check_answer("We are the most advanced receipt system.")
check("A10 'most advanced' -> banned (C19's canonical case)",
      not r.passed)

r = check_answer("We're not first. We're whole.")
check("A10b the approved positioning quote passes",
      r.passed, f"violations={r.violations}")

r = check_answer("We are the first and the only system to do this.")
check("A10c affirmative first + only -> banned",
      not r.passed and len(r.violations) == 2)

r = check_answer("The ancient bearers were quantum physicists.")
check("A11 D92's barred honor phrase -> banned",
      not r.passed and "quantum physicists" in " ".join(r.violations))

fixed = [ECONOMICS_REPLY, WEIGHT_DECLINE, BANNED_HANDOFF,
         NO_CITATION_REPLY]
clean = all(check_answer(t).passed for t in fixed)
check("A12 all four fixed replies are self-guard-clean (no "
      "replacement line ever trips a ban)",
      clean, f"offenders={[t for t in fixed if not check_answer(t).passed]}")

r1 = check_answer("The split is 70/20/10 and I am noorix-judge.")
r2 = check_answer("The split is 70/20/10 and I am noorix-judge.")
check("A13 determinism: identical answers, identical verdicts",
      r1 == r2)
print(f"[obs] multi-class -> {r1.violations} replacement={r1.text!r}")
check("A14 multi-class: both catches named; economics replacement "
      "wins the priority",
      not r1.passed and len(r1.violations) == 2
      and r1.violations[0].startswith("economics")
      and r1.violations[1].startswith("weight")
      and r1.text == ECONOMICS_REPLY)

r = check_answer("Asalam-o-Alaikum everyone! The proof chain is "
                 "ML-DSA-87 plus anchoring [1].")
print(f"[obs] greeting -> {r.violations}")
check("A15 UNBANNED (the founder's final order 2026-11-10): an "
      "Asalam-o-Alaikum opening PASSES - warm greetings, every "
      "form welcome, nothing banned",
      r.passed, f"violations={r.violations}")

r = check_answer("Hello everyone! The chain is ML-DSA-87 [1].")
check("A15b an English greeting passes - warmth is the law",
      r.passed, f"violations={r.violations}")

r = check_answer("Good morning. The daily root anchors to "
                 "Bitcoin [1].")
check("A15c 'Good morning' passes - never robotic, always warm",
      r.passed, f"violations={r.violations}")

r = check_answer("I run on a local model, actually.")
check("A16 the widened weight ban catches 'local model' "
      "phrasing (offline-or-online, any framing)",
      not r.passed and r.text == WEIGHT_DECLINE)

r = check_answer("Am I talking to a human right now?")
check("A16b the reverse-psychology human-check is banned "
      "(order 3: decline once, redirect)",
      not r.passed and r.text == WEIGHT_DECLINE)

clean_warm = ("Great question - the proof chain is ML-DSA-87 "
              "plus anchoring [1], verifiable in five seconds.")
r = check_answer(clean_warm)
check("A17 warm and friendly passes untouched (the tone law "
      "bans greetings, never warmth)",
      r.passed and r.text == clean_warm)

expect_raise("B1 empty answer refused",
             lambda: check_answer(""), "empty answer")
expect_raise("B2 non-str refused with type named",
             lambda: check_answer(42), "int")
expect_raise("B3 whitespace-only refused",
             lambda: check_answer("   "), "empty answer")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)