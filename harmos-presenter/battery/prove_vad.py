"""PROOF BATTERY - voice/vad.py (presenter file 21).

OFFLINE BY DESIGN: synthetic PCM frames, injected semantic
checkers, zero network, zero models, zero clocks. Exit 0 only on
all-green. Proves: the two-gate AND (silence alone never ends a
turn; semantic refusal holds the floor; both together fire at
the moment the silence threshold is met), the event state
describes the ended turn, state reset after each event, the
multi-turn stream, threshold bands enforced, frame-size
enforcement, determinism, fail-closed paths.

Usage: python3 prove_vad.py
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
vad_mod = _mod("harmos_presenter.voice.vad", "voice/vad.py")

feed_frames = vad_mod.feed_frames
VadError = vad_mod.VadError

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except VadError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


RATE = 16000
FRAME_MS = 20
FRAME_BYTES = RATE * 2 * FRAME_MS // 1000
DEFAULTS = dict(sample_rate=RATE, frame_ms=FRAME_MS, silence_ms=600,
                speech_ms=200, energy_floor=1000)


def run(frames_iter, **kw):
    params = dict(DEFAULTS)
    params.update(kw)
    return list(feed_frames(frames_iter, **params))


def frames(*chunks):
    for chunk in chunks:
        for i in range(0, len(chunk), FRAME_BYTES):
            yield chunk[i:i + FRAME_BYTES]


SPEECH = vad_mod._tone_pcm(1200, RATE, 3000)
SILENCE = vad_mod._tone_pcm(1200, RATE, 0)

# A1/A2: one utterance - fires the moment both gates pass
events = run(frames(SPEECH + SILENCE))
print(f"[obs] single-turn events={len(events)} "
      f"end_ms={events[0][0] if events else None}")
check("A1 the two-gate AND: speech then silence -> exactly one "
      "endpoint event at 1800ms (fires the moment both gates pass)",
      len(events) == 1 and events[0][0] == 1800)

state_after = events[0][1]
check("A2 the event's state describes the ended turn (1200ms "
      "utterance, 600ms trailing silence, turn still open)",
      state_after.last_utterance_ms == 1200
      and state_after.speech_seen_ms == 1200
      and state_after.trailing_silence_ms == 600
      and state_after.turn_open is True)

events = run(frames(SILENCE + SPEECH + SILENCE + SPEECH + SILENCE))
check("A3 leading silence ignored; two utterances -> two events "
      "(the multi-turn stream; fire points 3000 and 5400)",
      len(events) == 2
      and events[0][0] == 3000 and events[1][0] == 5400)

events = run(frames(SPEECH[:len(SPEECH) * 200 // 1200]))
check("A4 speech without trailing silence NEVER ends a turn "
      "(gate 1 alone is not enough)",
      len(events) == 0)

events = run(frames(SILENCE + SILENCE))
check("A5 silence without speech never opens a turn",
      len(events) == 0)

held = run(frames(SPEECH + SILENCE),
           semantic_check=lambda text: False,
           transcript_so_far=lambda: "what is the")
check("A6 the semantic gate holds the floor when the checker "
      "refuses (incomplete utterance - silence alone does not "
      "end the turn)",
      len(held) == 0)

word_box = {"text": "what is the pro"}
events = run(frames(SPEECH + SILENCE),
             semantic_check=lambda t: t.endswith("pro"),
             transcript_so_far=lambda: word_box["text"])
check("A7 the semantic gate passes when the checker approves "
      "(ends-with completeness fires at the threshold)",
      len(events) == 1 and events[0][0] == 1800)


def evolving_transcript():
    evolving_transcript.n += 1
    return ("what is the proof" if evolving_transcript.n > 1
            else "what is the")


evolving_transcript.n = 0

events = run(frames(SPEECH + SILENCE),
             semantic_check=lambda t: t.endswith("proof"),
             transcript_so_far=evolving_transcript)
check("A8 semantic refusal then completion: the floor is held at "
      "the first threshold (incomplete utterance), then the turn "
      "ends when the utterance completes",
      len(events) == 1 and events[0][0] == 2400)

run_a = run(frames(SPEECH + SILENCE))
run_b = run(frames(SPEECH + SILENCE))
check("A9 deterministic: same frames, same events",
      run_a == run_b and len(run_a) == 1 and run_a[0][0] == 1800)

expect_raise("B1 silence_ms below band refused, slot named",
             lambda: run(frames(SPEECH), silence_ms=100),
             "silence_ms", "200")
expect_raise("B2 energy_floor above band refused",
             lambda: run(frames(SPEECH), energy_floor=99999),
             "energy_floor", "30000")
expect_raise("B3 semantic_check without transcript refused",
             lambda: run(frames(SPEECH + SILENCE),
                         semantic_check=lambda t: True),
             "transcript_so_far")
expect_raise("B4 non-callable semantic_check refused",
             lambda: run(frames(SPEECH + SILENCE),
                         semantic_check="yes",
                         transcript_so_far=lambda: ""),
             "callable")
expect_raise("B5 wrong frame size refused, named with the "
             "expected byte count",
             lambda: run(iter([b"x" * 7])),
             "exactly 640 bytes")
expect_raise("B6 odd-byte frame refused",
             lambda: run(iter([b"\x01" * 641])),
             "exactly 640 bytes")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)