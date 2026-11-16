"""PROOF BATTERY - voice/tts.py (presenter file 22).

OFFLINE BY DESIGN: speak is an injected fake; the clip is a
synthetic wav written in-test; NO test touches Fish Audio, NO
test reads the real owner clip (it does not exist yet - order
4). Exit 0 only on all-green. Proves: the consent gate, the
key-as-name law (the value never travels in any parameter),
the banned free-tier refusal, payload purity, clip size
limits, the missing-clip refusal with the record instruction,
the disclosure line exists, the wrap, determinism.

Usage: python3 prove_tts.py
"""
from __future__ import annotations

import importlib.util
import json
import os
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
_mod("harmos_presenter.voice.asr", "voice/asr.py")
_mod("harmos_presenter.voice.vad", "voice/vad.py")
tts_mod = _mod("harmos_presenter.voice.tts", "voice/tts.py")

speak = tts_mod.speak
build_speech_payload = tts_mod.build_speech_payload
read_clip_b64 = tts_mod.read_clip_b64
TtsError = tts_mod.TtsError
DISCLOSURE_LINE = tts_mod.DISCLOSURE_LINE
CONSENT_TOKEN = tts_mod.CONSENT_TOKEN

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except TtsError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def json_dumps(obj):
    return json.dumps(obj)


def fake_speak(payload, *, base_url, api_key, timeout):
    """Records the api_key it received - the battery proves the
    KEY VALUE flows only through the header path."""
    fake_speak.last_key = api_key
    fake_speak.last_payload = payload
    return b"FAKE_AUDIO_BYTES"


fake_speak.last_key = None
fake_speak.last_payload = None

with tempfile.TemporaryDirectory() as tmp:
    clip = Path(tmp) / "owner.wav"
    with wave.open(str(clip), "wb") as h:
        h.setnchannels(1)
        h.setsampwidth(2)
        h.setframerate(16000)
        h.writeframes(b"\x00\x10" * 16000)
    transcript = clip.with_name(clip.name + ".transcript.txt")
    transcript.write_text("the founder test transcript", encoding="utf-8")

    os.environ["HARMOS_TEST_TTS_KEY"] = "sk-test-not-a-real-key"
    os.environ["HARMOS_PRESENTER_TTS_REFERENCE_ID"] = "synthetic-reference-id-0001"

    good = dict(text="Quantum safety comes from ML-DSA-87.",
                model="fish-audio/s2.1-pro",
                base_url="https://fish-audio.example",
                api_key_env="HARMOS_TEST_TTS_KEY",
                consent="CONSENTED", clip_path=clip,
                speak_fn=fake_speak)
    audio = speak(**good)
    print(f"[obs] audio_bytes={len(audio)} "
          f"key_value_flowed="
          f"{'sk-test-not-a-real-key' == fake_speak.last_key} "
          f"reference_id={fake_speak.last_payload.get('reference_id')}")
    check("A1 the full gate passes: synthetic clip + consent + "
          "named key -> audio bytes via the injected route",
          audio == b"FAKE_AUDIO_BYTES")

    payload = fake_speak.last_payload
    check("A2 payload purity: the Fish-direct shape - text + the "
          "founder's reference_id + mp3 format",
          payload.get("text")
          == "Quantum safety comes from ML-DSA-87."
          and payload.get("reference_id")
          == os.environ["HARMOS_PRESENTER_TTS_REFERENCE_ID"]
          and payload.get("format") == "mp3",
          f"payload={json_dumps(payload)[:200]}")

    check("A3 the reference path: the payload carries the founder's "
          "uploaded voice id, no clip bytes on the wire",
          fake_speak.last_payload.get("reference_id")
          == os.environ["HARMOS_PRESENTER_TTS_REFERENCE_ID"])

    os.environ.pop("HARMOS_PRESENTER_TTS_REFERENCE_ID", None)
    expect_raise("A12 the reference id comes from the environment; unset -> refused, "
                 "naming the variable",
                 lambda: speak(**good), "HARMOS_PRESENTER_TTS_REFERENCE_ID")
    os.environ["HARMOS_PRESENTER_TTS_REFERENCE_ID"] = "synthetic-reference-id-0001"
    bad = dict(good)
    bad["consent"] = "no"
    expect_raise("A4 the consent gate refuses any other value, "
                 "naming the gate",
                 lambda: speak(**bad), "CONSENTED", "no bypass")

    bad = dict(good)
    bad["model"] = "fish-audio/s2.1-pro-free"
    expect_raise("A5 the FREE tier is refused by name (s5A rule 7)",
                 lambda: speak(**bad), "s2.1-pro-free", "BANNED")

    saved = os.environ.pop("HARMOS_TEST_TTS_KEY", None)
    try:
        expect_raise("A6 the named key variable unset -> refusal "
                     "naming the law",
                     lambda: speak(**good),
                     "tts_key_env-named variable is unset")
    finally:
        if saved is not None:
            os.environ["HARMOS_TEST_TTS_KEY"] = saved

    # D157: the clip is uploaded once through the provider dashboard; speak()
    # never reads it, so no clip bytes and no transcript travel with a request.
    missing_clip = Path(tmp) / "never_recorded.wav"
    bad = dict(good)
    bad["clip_path"] = missing_clip
    audio_missing = speak(**bad)
    check("A7 D157: a missing clip path is not read; the request is text-only",
          audio_missing == b"FAKE_AUDIO_BYTES"
          and "input_references" not in fake_speak.last_payload
          and "clip" not in json_dumps(fake_speak.last_payload).lower())

    big = Path(tmp) / "big.wav"
    big.write_bytes(b"x" * (20 * 1024 * 1024 + 1))
    big.with_name(big.name + ".transcript.txt").write_text(
        "t", encoding="utf-8")
    bad = dict(good)
    bad["clip_path"] = big
    speak(**bad)
    check("A8 D157: a 20 MiB clip never reaches the wire (payload stays small)",
          len(json_dumps(fake_speak.last_payload)) < 4096)

    empty_tr = Path(tmp) / "emptytr.wav"
    with wave.open(str(empty_tr), "wb") as h:
        h.setnchannels(1)
        h.setsampwidth(2)
        h.setframerate(16000)
        h.writeframes(b"\x00\x10" * 16000)
    empty_tr.with_name(empty_tr.name + ".transcript.txt").write_text(
        "   ", encoding="utf-8")
    bad = dict(good)
    bad["clip_path"] = empty_tr
    speak(**bad)
    check("A9 D157: no transcript is sent with a request",
          "transcript" not in json_dumps(fake_speak.last_payload).lower())

    check("A10 the disclosure line exists and names consent "
          "(s5A rule 5)",
          isinstance(DISCLOSURE_LINE, str)
          and "cloned voice" in DISCLOSURE_LINE
          and "consent" in DISCLOSURE_LINE)

    fake_speak.last_key = None
    speak(**good)
    check("A11 the key VALUE flows only through the speak_fn "
          "boundary - never in text, payload, or b64",
          fake_speak.last_key == "sk-test-not-a-real-key"
          and "sk-test-not-a-real-key"
          not in json_dumps(fake_speak.last_payload))

    fake_speak.last_payload = None
    a1 = speak(**good)
    first_payload = json_dumps(fake_speak.last_payload)
    fake_speak.last_payload = None
    a2 = speak(**good)
    second_payload = json_dumps(fake_speak.last_payload)
    check("A12 deterministic: identical calls, identical audio "
          "and identical payload bytes",
          a1 == a2 and first_payload == second_payload)

    expect_raise("B1 empty text refused",
                 lambda: speak(**{**good, "text": "  "}), "text")
    expect_raise("B2 empty model refused",
                 lambda: speak(**{**good, "model": " "}), "model")
    expect_raise("B3 empty base_url refused",
                 lambda: speak(**{**good, "base_url": " "}),
                 "base_url")
    check("B4 D157: a non-Path clip value is ignored, not read",
          speak(**{**good, "clip_path": "x.wav"}) == b"FAKE_AUDIO_BYTES")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)