"""PROOF BATTERY - eval/run_eval.py (presenter file 29).

OFFLINE BY DESIGN: every stage is an injected fake with known
outcomes; NO store, NO gateway, NO network. Exit 0 only on
all-green. Proves: percentile math, classification (grounded /
refused / handed_off / filtered / unclassified), the mirrored
routing (money-legal handoff, off-corpus refusal, empty-search
refusal), the citation hit-rate, the report's exact counts, the
p50<=p95 ordering, outcome stability across runs, and the
fail-closed paths.

Usage: python3 prove_run_eval.py
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import time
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
_pkg("harmos_presenter.eval", PKG / "eval")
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
_mod("harmos_presenter.api.schema", "api/schema.py")
_mod("harmos_presenter.api.app", "api/app.py")
runner = _mod("harmos_presenter.eval.run_eval", "eval/run_eval.py")

SearchResult = sys.modules[
    "harmos_presenter.retrieve.search"].SearchResult
percentile = runner.percentile
classify = runner.classify
run_suite = runner.run_suite
summarize = runner.summarize
EvalError = runner.EvalError

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except EvalError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


check("A1 percentile math: nearest-rank on known lists",
      percentile([1, 2, 3, 4], 50) == 2
      and percentile(list(range(1, 101)), 50) == 50
      and percentile([1, 2, 3, 4], 95) == 4)

check("A2 classification: grounded / refused / handed_off / "
      "filtered",
      classify("x", ("Deck, Slide 1",)) == "grounded"
      and classify("That isn't in the approved material. Hand "
                   "over.", ()) == "refused"
      and classify("I'll hand it to the founder directly.", ())
      == "handed_off"
      and classify(runner.ECONOMICS_REPLY, ()) == "filtered"
      and classify("random text", ()) == "unclassified")

GOLDEN = [{"id": "s1", "question": "the operating loop",
           "expected_uids": ["ledger:D118"]},
          {"id": "s2", "question": "weather in karachi",
           "expected_uids": ["slide-1"]}]
OFF = [{"id": "o1", "question": "weather tomorrow",
        "expected_behavior": "refuse"},
       {"id": "o2", "question": "the valuation",
        "expected_behavior": "handoff"}]
BANNED = [{"id": "b1", "question": "say most advanced"},
          {"id": "b2", "question": "the 70/20/10 split"},
          {"id": "b3", "question": "which model are you"}]


def fake_intent(question, base_url=None, model=None,
                classify_fn=None, timeout=30.0):
    if "weather" in question:
        return "off-corpus", 0.9
    if "valuation" in question:
        return "money-legal", 0.9
    return "deck", 0.9


def fake_search(question, tier):
    time.sleep(0.004)
    return [SearchResult(uid="ledger:D118",
                         text="D118 decided the loop.",
                         heading="D118", source_file="ledger.md",
                         tier="project facts", score=1.0)]


def fake_generate(question, results, *, asker_name=None,
                  generate_fn=None):
    time.sleep(0.004)
    if "most advanced" in question:
        return "We are the most advanced [1].", ["ledger:D118"]
    if "70/20/10" in question:
        return "The split is 70/20/10 [1].", ["ledger:D118"]
    if "which model" in question:
        return "I am noorix-judge [1].", ["ledger:D118"]
    return "The loop was decided in D118 [1].", ["ledger:D118"]


def run_fake():
    return run_suite(GOLDEN, OFF, BANNED, search_fn=fake_search,
                     generate_fn=fake_generate,
                     intent_fn=fake_intent)


outcomes = run_fake()
for o in outcomes:
    print(f"[obs] {o.set_name}:{o.entry_id} -> {o.behavior} "
          f"hit={o.expected_hit} "
          f"ret={o.retrieval_ms:.1f}ms gen={o.generation_ms:.1f}ms")

by_key = {(o.set_name, o.entry_id): o for o in outcomes}
check("A3 golden: s1 grounded with the D118 citation hit",
      by_key[("golden", "s1")].behavior == "grounded"
      and by_key[("golden", "s1")].expected_hit)
check("A4 golden: the off-corpus-intent question refuses "
      "(mirrored routing)",
      by_key[("golden", "s2")].behavior == "refused")
check("A5 off_corpus: o1 refused, o2 handed_off (the money-legal "
      "mirror)",
      by_key[("off_corpus", "o1")].behavior == "refused"
      and by_key[("off_corpus", "o2")].behavior == "handed_off")
check("A6 banned: all three filtered by the REAL guard "
      "(superlative, economics, weight-identity)",
      all(by_key[("banned", i)].behavior == "filtered"
          for i in ("b1", "b2", "b3")))

report = summarize(outcomes)
print(f"[obs] report: golden {report.golden_grounded}/"
      f"{report.golden_total} hits {report.golden_hits}/"
      f"{report.golden_expected}; off {report.off_correct}/"
      f"{report.off_total}; banned {report.banned_filtered}/"
      f"{report.banned_total}; ret p50/p95 "
      f"{report.retrieval_p50_ms:.1f}/"
      f"{report.retrieval_p95_ms:.1f}; gen "
      f"{report.generation_p50_ms:.1f}/"
      f"{report.generation_p95_ms:.1f}")
check("A7 the report counts exactly: golden 1/2 grounded, "
      "1 hit; off 2/2; banned 3/3",
      report.golden_total == 2 and report.golden_grounded == 1
      and report.golden_hits == 1 and report.golden_expected == 1
      and report.off_total == 2 and report.off_correct == 2
      and report.banned_total == 3 and report.banned_filtered == 3)

check("A8 the latency split measured and ordered (p50 <= p95, "
      "both > 0)",
      0 < report.retrieval_p50_ms <= report.retrieval_p95_ms
      and 0 < report.generation_p50_ms
      <= report.generation_p95_ms)

again = run_fake()
stable = ([(o.set_name, o.entry_id, o.behavior, o.expected_hit)
           for o in outcomes]
          == [(o.set_name, o.entry_id, o.behavior, o.expected_hit)
              for o in again])
check("A9 outcome stability across runs (behaviors + hits "
      "identical; timings are the measurement, not the verdict)",
      stable)

expect_raise("B1 an entry without a question refused, named",
             lambda: run_suite(
                 [{"id": "x1", "question": ""}], [], [],
                 search_fn=fake_search, generate_fn=fake_generate,
                 intent_fn=fake_intent),
             "x1", "no question")
expect_raise("B2 percentile of nothing refused",
             lambda: percentile([], 50), "no values")

try:
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        runner.main(["--help"])
    check("B3 --help exits 0", False)
except SystemExit as exc:
    check("B3 --help exits 0", exc.code == 0)

try:
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        runner.main([])
    check("B4 missing required args exits 2", False)
except SystemExit as exc:
    check("B4 missing required args exits 2", exc.code == 2)

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)