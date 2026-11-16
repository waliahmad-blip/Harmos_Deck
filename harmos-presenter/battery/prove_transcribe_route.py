"""PROOF BATTERY - the /transcribe route of api/app.py (speech in, D-V2).

OFFLINE BY DESIGN: the transcriber is injected; the server is exercised over a
real loopback socket (port 0), then closed. NO model is loaded here.
Proves: base64 audio reaches the injected transcriber and its result is
returned; invalid base64 is 400; a missing audio field is 400; an unset
transcriber is 503; oversize audio is 400; a transcriber failure is 400
with its named message; the answer pipeline never runs.
Usage: python3 -I battery/prove_transcribe_route.py
"""
from __future__ import annotations

import base64
import importlib.util
import json
import sys
import threading
import types
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent

_results: list[tuple[bool, str]] = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f" - {detail}"))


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
for sub in ("corpus", "retrieve", "answer", "router", "voice", "api"):
    _pkg(f"harmos_presenter.{sub}", PKG / sub)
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
app = _mod("harmos_presenter.api.app", "api/app.py")

WAV = b"RIFF" + b"\x00" * 40
SEGMENTS = [{"start_ms": 0, "end_ms": 1200, "text": "hello harmos"}]


def _no_pipeline(question):
    raise AssertionError("the answer pipeline must not run for /transcribe")


def _serve(transcribe):
    handler = app.make_handler(_no_pipeline, sessions={}, transcribe=transcribe)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _post(base, path, body):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def main() -> int:
    seen = {}

    def fake_transcribe(wav):
        seen["wav"] = wav
        return {"segments": SEGMENTS, "text": "hello harmos"}

    server, base = _serve(fake_transcribe)
    try:
        status, body = _post(base, "/transcribe",
                             {"audio_base64": base64.b64encode(WAV).decode("ascii")})
        check("T1 valid audio -> 200 with the transcriber's text and segments",
              status == 200 and body.get("text") == "hello harmos"
              and body.get("segments") == SEGMENTS and seen.get("wav") == WAV,
              f"status={status} body={str(body)[:160]}")

        status, body = _post(base, "/transcribe", {"audio_base64": "!!!not-base64!!!"})
        check("T2 invalid base64 -> 400, named",
              status == 400 and "not valid base64" in body.get("error", ""),
              f"status={status} body={body}")

        status, body = _post(base, "/transcribe", {})
        check("T3 missing audio -> 400, named",
              status == 400 and "non-empty" in body.get("error", ""),
              f"status={status} body={body}")

        status, body = _post(base, "/transcribe", {"audio_base64": "A" * (app.TRANSCRIBE_MAX_B64 + 4)})
        check("T4 oversize audio -> 400 naming the 10 MiB limit",
              status == 400 and "10 MiB" in body.get("error", ""),
              f"status={status} body={str(body)[:120]}")
    finally:
        server.shutdown()

    server, base = _serve(None)
    try:
        status, body = _post(base, "/transcribe",
                             {"audio_base64": base64.b64encode(WAV).decode("ascii")})
        check("T5 transcription not configured -> 503, named",
              status == 503 and "not configured" in body.get("error", ""),
              f"status={status} body={body}")
    finally:
        server.shutdown()

    def failing_transcribe(wav):
        raise app.AppError("transcribe_file: no such file - x")

    server, base = _serve(failing_transcribe)
    try:
        status, body = _post(base, "/transcribe",
                             {"audio_base64": base64.b64encode(WAV).decode("ascii")})
        check("T6 an engine failure -> 400 with its named message",
              status == 400 and "transcribe_file" in body.get("error", ""),
              f"status={status} body={body}")
    finally:
        server.shutdown()

    passed = sum(1 for ok, _ in _results if ok)
    total = len(_results)
    print(f"\nBATTERY: {passed}/{total} "
          + ("PASS - gate open for the commit" if passed == total
             else "FAIL - paste this output back; nothing commits"))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
