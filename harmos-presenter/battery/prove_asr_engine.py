"""PROOF BATTERY - the real faster-whisper engine (voice/asr.py), D-V2.

NOT OFFLINE-BY-DESIGN: this loads the real model from the LOCAL cache only
(local_files_only=True). It needs the presenter venv (requirements-voice.txt)
and the cached model. It fetches nothing from the network.
Usage: .venv/bin/python battery/prove_asr_engine.py
"""
from __future__ import annotations

import importlib.util
import math
import struct
import sys
import tempfile
import wave
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
MODEL_ID = "base"

_results: list[tuple[bool, str]] = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f" - {detail}"))


spec = importlib.util.spec_from_file_location("asr", PKG / "voice" / "asr.py")
asr = importlib.util.module_from_spec(spec)
sys.modules["asr"] = asr
spec.loader.exec_module(asr)


def main() -> int:
    try:
        import faster_whisper  # noqa: F401
        check("E0 faster-whisper importable in this interpreter", True)
    except ImportError as exc:
        check("E0 faster-whisper importable in this interpreter", False, str(exc))
        return _finish()

    with tempfile.TemporaryDirectory() as tmp:
        tone = Path(tmp) / "tone.wav"
        with wave.open(str(tone), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"".join(
                struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / 16000)))
                for i in range(16000)))

        try:
            segs = asr.transcribe_file(tone, model_id=MODEL_ID,
                                       engine_fn=asr.faster_whisper_engine)
            check("E1 the real engine transcribes a WAV from the local cache",
                  isinstance(segs, list), f"got {type(segs).__name__}")
            check("E2 every segment carries start_ms, end_ms and non-empty text",
                  all(isinstance(s, asr.TranscriptSegment) and s.text.strip()
                      and s.end_ms >= s.start_ms for s in segs),
                  f"segments={segs}")
        except Exception as exc:
            check("E1 the real engine transcribes a WAV from the local cache",
                  False, f"{type(exc).__name__}: {exc}")

        try:
            asr.transcribe_file(Path(tmp) / "missing.wav", model_id=MODEL_ID,
                                engine_fn=asr.faster_whisper_engine)
            check("E3 a missing file is refused, not transcribed", False, "no error raised")
        except asr.AsrError as exc:
            check("E3 a missing file is refused, not transcribed",
                  "no such file" in str(exc), str(exc))

    try:
        asr.faster_whisper_engine(Path("/nonexistent.wav"), sample_rate=None,
                                  model_id="no-such-model-xyz", language="en")
        check("E4 an uncached model id is refused, not downloaded", False, "no error raised")
    except asr.AsrError as exc:
        check("E4 an uncached model id is refused, not downloaded",
              "local cache" in str(exc), str(exc))

    return _finish()


def _finish() -> int:
    passed = sum(1 for ok, _ in _results if ok)
    total = len(_results)
    print(f"\nBATTERY: {passed}/{total} "
          + ("PASS - gate open for the commit" if passed == total
             else "FAIL - paste this output back; nothing commits"))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
