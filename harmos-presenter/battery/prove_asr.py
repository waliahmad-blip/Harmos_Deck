"""PROOF BATTERY - voice/asr.py (presenter file 20).

OFFLINE BY DESIGN: the engine is injected; the wavs are
synthetic tones written in-test; NO network, NO model. Exit 0
only on all-green. Proves: the lazy-import law (module imports
cleanly with faster-whisper absent - verified absent), the
install refusal at use, both engine result shapes accepted,
timestamps passed through untouched, streaming-buffer assembly,
the file path, tone synthesis round-trip, every fail-closed
refusal, determinism.

Usage: python3 prove_asr.py
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import types
import wave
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
asr_mod = _mod("harmos_presenter.voice.asr", "voice/asr.py")

transcribe_frames = asr_mod.transcribe_frames
transcribe_file = asr_mod.transcribe_file
synthesize_tone_wav = asr_mod.synthesize_tone_wav
AsrError = asr_mod.AsrError

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except AsrError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


class FakeSegment:
    def __init__(self, start, end, text):
        self.start = start
        self.end = end
        self.text = text


def engine_tuple(pcm, *, sample_rate, model_id, language):
    """faster-whisper's common (info, segments) shape."""
    return ({"language": language}, [
        FakeSegment(0.0, 1.2, "What is the proof chain?")])


def engine_list(pcm, *, sample_rate, model_id, language):
    return [FakeSegment(0.5, 1.0, "Show me the daily root.")]


def frames_of(pcm: bytes, chunk: int):
    return (pcm[i:i + chunk] for i in range(0, len(pcm), chunk))


PCM = b"\x01\x00" * 32000  # one second of tiny nonzero samples

segs = transcribe_frames(frames_of(PCM, 4000), sample_rate=16000,
                         model_id="small", engine_fn=engine_tuple)
print(f"[obs] tuple-shape segments={[(s.start_ms, s.end_ms, s.text) for s in segs]}")
check("A1 the module IMPORTS CLEANLY with faster-whisper absent "
      "(the lazy law) and the tuple shape transcribes",
      [(s.start_ms, s.end_ms, s.text) for s in segs]
      == [(0, 1200, "What is the proof chain?")])

segs2 = transcribe_frames(frames_of(PCM, 8000), sample_rate=16000,
                          model_id="small", engine_fn=engine_list)
check("A2 the list shape transcribes too; timestamps untouched "
      "(engine's own)",
      [(s.start_ms, s.end_ms, s.text) for s in segs2]
      == [(500, 1000, "Show me the daily root.")])

r1 = transcribe_frames(frames_of(PCM, 4000), sample_rate=16000,
                       model_id="small", engine_fn=engine_tuple)
check("A3 deterministic: same frames, same segments", r1 == segs)

with tempfile.TemporaryDirectory() as tmp:
    wav = Path(tmp) / "tone.wav"
    n = synthesize_tone_wav(wav, seconds=0.5, freq_hz=440)
    with wave.open(str(wav), "rb") as h:
        params = h.getparams()
        data_len = h.getnframes()
    print(f"[obs] wav samples={n} read_back={data_len} "
          f"rate={params.framerate} ch={params.nchannels}")
    check("A4 the synthetic wav round-trips: mono 16-bit, rate "
          "preserved, sample count exact",
          n == 8000 and data_len == n and params.framerate == 16000
          and params.nchannels == 1 and params.sampwidth == 2)

    got = transcribe_file(wav, model_id="small",
                          engine_fn=lambda p, **k: engine_tuple(
                              None, sample_rate=None, model_id="small",
                              language="en"))
    check("A5 transcribe_file uses the same engine call (never a "
          "second engine)", got == segs)

    expect_raise("B9 transcribe_file empty model refused, slot named",
                 lambda: transcribe_file(wav, model_id=" ",
                                         engine_fn=lambda p, **k: []),
                 "asr_model")


expect_raise("B1 no engine + faster-whisper absent -> the INSTALL "
             "refusal at use, named",
             lambda: transcribe_frames(frames_of(PCM, 4000),
                                       sample_rate=16000,
                                       model_id="small"),
             "pip install faster-whisper", "asr_model")
expect_raise("B2 empty frames refused",
             lambda: transcribe_frames(iter([]), sample_rate=16000,
                                       model_id="small",
                                       engine_fn=engine_tuple),
             "under one sample")
expect_raise("B3 non-bytes frame refused",
             lambda: transcribe_frames(iter(["not bytes"]),
                                       sample_rate=16000,
                                       model_id="small",
                                       engine_fn=engine_tuple),
             "not bytes")
expect_raise("B4 bad sample_rate refused",
             lambda: transcribe_frames(frames_of(PCM, 4000),
                                       sample_rate=0, model_id="small",
                                       engine_fn=engine_tuple),
             "sample_rate")
expect_raise("B5 empty model slot refused",
             lambda: transcribe_frames(frames_of(PCM, 4000),
                                       sample_rate=16000, model_id=" ",
                                       engine_fn=engine_tuple),
             "asr_model")
expect_raise("B6 unknown engine result shape refused",
             lambda: transcribe_frames(frames_of(PCM, 4000),
                                       sample_rate=16000,
                                       model_id="small",
                                       engine_fn=lambda p, **k: 42),
             "unknown shape")
expect_raise("B7 a segment without timestamps refused",
             lambda: transcribe_frames(frames_of(PCM, 4000),
                                       sample_rate=16000,
                                       model_id="small",
                                       engine_fn=lambda p, **k: [
                                           {"text": "no timestamps"}]),
             "numeric timestamps")
expect_raise("B8 missing file refused",
             lambda: transcribe_file(Path("/nope/x.wav"),
                                     model_id="small",
                                     engine_fn=lambda p, **k: []),
             "no such file")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)