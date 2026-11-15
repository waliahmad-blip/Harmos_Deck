"""PROOF BATTERY - voice/session.py (presenter file 23).

Pure state machine - no network, no models, no clocks. Exit 0
only on all-green. Proves: the disclosure-first law (no path
skips it), the five-state loop, one-queue-two-doors with the s9
labels, FIFO fairness through a full drain, the crowd line
(fires on the second held wait during answering, once per
answering state), barge-in legality + resume, held-turn
continuation, every illegal transition refused ON A FRESH
SESSION driven to the exact state, determinism.

Usage: python3 prove_session.py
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
session_mod = _mod("harmos_presenter.voice.session",
                   "voice/session.py")

PresenterSession = session_mod.PresenterSession
SessionError = session_mod.SessionError
CROWD_LINE = session_mod.CROWD_LINE
DISCLOSURE_LINE = sys.modules[
    "harmos_presenter.voice.tts"].DISCLOSURE_LINE

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except SessionError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


# A1: the disclosure-first law
s = PresenterSession()
expect_raise("A1 no path skips the disclosure (open_floor refuses "
             "without it, naming the s5A rule)",
             lambda: s.open_floor(disclosure_spoken=False),
             "s5A rule 5", DISCLOSURE_LINE[:20])
s.open_floor(disclosure_spoken=True)
check("A2 presenting -> listening after the disclosure; the "
      "receipt records it",
      s.state == "listening" and s.disclosure_spoken
      and any("disclosure spoken first" in e for e in s.events))

# A3-A5: the two doors, one queue
t1 = s.enqueue("What is the proof chain?", "asked aloud")
t2 = s.enqueue("How do I verify a receipt?", "asked in writing")
check("A3 one queue, two doors: both turns queued with their s9 "
      "labels and FIFO ids",
      s.state == "listening" and len(s.queue) == 2
      and t1.turn_id < t2.turn_id
      and t1.modality == "asked aloud"
      and t2.modality == "asked in writing")

taken = s.end_of_turn()
check("A4 FIFO fairness: the spoken turn is taken first "
      "(the queue never prefers a door)",
      taken.turn_id == t1.turn_id and s.state == "thinking")

s.begin_answer("The chain is ML-DSA-87 plus anchoring [1].")
check("A5 thinking -> answering with the guarded answer",
      s.state == "answering" and s.current_answer
      and "ML-DSA-87" in s.current_answer)

# A6-A7: the crowd rule
s.enqueue("Second wait?", "asked aloud")
check("A6 the crowd line fires on the SECOND wait during "
      "answering, exactly once",
      s.crowd_line_issued
      and sum(CROWD_LINE in e for e in s.events) == 1)
s.enqueue("Third wait.", "asked in writing")
check("A7 the crowd line is NOT repeated for further waits",
      sum(CROWD_LINE in e for e in s.events) == 1)

# A8-A9: barge-in + resume
s.barge_in()
check("A8 barge-in during answering -> resuming (legal)",
      s.state == "resuming" and s.resumed_after_barge_in)
s.resume()
check("A9 resuming -> answering: the held answer continues",
      s.state == "answering")

# A10: the next held turn continues the loop
next_turn = s.finish_answer()
check("A10 answer finished -> the held turn continues the loop "
      "(back to thinking, queue drained in order)",
      next_turn is not None and next_turn.turn_id == t2.turn_id
      and s.state == "thinking")

# A11: drain the remaining held turns in FIFO order, then reopen
s.begin_answer("Verify at harmos.ai in five seconds [1].")
held = s.finish_answer()
s.begin_answer("Queued answers continue in order.")
held2 = s.finish_answer()
s.begin_answer("And the final held turn.")
last = s.finish_answer()
check("A11 the held turns drain in FIFO order (3, then 4), then "
      "the floor reopens (listening)",
      held is not None and held.turn_id == 3
      and held2 is not None and held2.turn_id == 4
      and last is None and s.state == "listening")

# A12: determinism
def run_flow():
    s = PresenterSession()
    s.open_floor(disclosure_spoken=True)
    s.enqueue("q1", "asked aloud")
    s.end_of_turn()
    s.begin_answer("a1")
    s.enqueue("q2", "asked in writing")
    s.barge_in()
    s.resume()
    return s.events, s.state, s.crowd_line_issued


e1, st1, c1 = run_flow()
e2, st2, c2 = run_flow()
check("A12 deterministic: same flow, same event receipt",
      e1 == e2 and st1 == st2 and c1 == c2)

# B: every illegal transition refused, named - each on a FRESH
# session driven to the exact state the refusal requires
def fresh(state):
    s = PresenterSession()
    if state in ("listening", "thinking", "answering", "resuming"):
        s.open_floor(disclosure_spoken=True)
    if state in ("thinking", "answering", "resuming"):
        s.enqueue("q", "asked aloud")
        s.end_of_turn()
    if state in ("answering", "resuming"):
        s.begin_answer("a")
    if state == "resuming":
        s.barge_in()
    return s


expect_raise("B1 enqueue during thinking refused",
             lambda: fresh("thinking").enqueue("x", "asked aloud"),
             "thinking")
expect_raise("B2 end_of_turn with an empty queue refused",
             lambda: fresh("listening").end_of_turn(),
             "no turn to take")
expect_raise("B3 begin_answer while listening refused",
             lambda: fresh("listening").begin_answer("a"),
             "listening")
expect_raise("B4 barge_in while listening refused",
             lambda: fresh("listening").barge_in(), "listening")
expect_raise("B5 resume while answering refused",
             lambda: fresh("answering").resume(), "answering")
expect_raise("B6 a bad modality refused, the two doors named",
             lambda: fresh("listening").enqueue("q", "shouted"),
             "asked aloud", "asked in writing")
expect_raise("B7 an empty turn refused",
             lambda: fresh("listening").enqueue("  ", "asked aloud"),
             "text")
s8 = PresenterSession()
s8.open_floor(disclosure_spoken=True)
expect_raise("B8 open_floor a second time refused",
             lambda: s8.open_floor(disclosure_spoken=True),
             "opens once")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)