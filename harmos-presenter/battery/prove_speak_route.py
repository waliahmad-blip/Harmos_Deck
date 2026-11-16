"""PROOF BATTERY - the /speak route of api/app.py (voice, Fish Audio direct, D157).

OFFLINE BY DESIGN: the speaker is injected; the server is exercised over a real
loopback socket (port 0), then closed. NO Fish Audio call, NO key, NO clip.
Proves: /speak returns base64 audio through the injected speaker; an unset
speaker is 503; empty text is 400; a refusal from the speaker (consent gate)
is 400 with its named message; other paths are still 404.
Usage: python3 -I battery/prove_speak_route.py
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

AUDIO = b"SYNTHETIC_MP3_BYTES"


def _no_pipeline(question):
    raise AssertionError("the answer pipeline must not run for /speak")


def _serve(speak):
    handler = app.make_handler(_no_pipeline, sessions={}, speak=speak)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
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

    def fake_speak(text):
        seen["text"] = text
        return AUDIO

    server, base = _serve(fake_speak)
    try:
        status, body = _post(base, "/speak", {"text": "Hello from HARMOS."})
        check("S1 /speak returns 200 with base64 audio from the injected speaker",
              status == 200 and body.get("format") == "mp3"
              and base64.b64decode(body.get("audio_base64", "")) == AUDIO
              and seen.get("text") == "Hello from HARMOS.",
              f"status={status} body={str(body)[:120]}")

        status, body = _post(base, "/speak", {"text": "   "})
        check("S2 empty text is refused with 400 and a named reason",
              status == 400 and "non-empty" in body.get("error", ""),
              f"status={status} body={body}")

        status, body = _post(base, "/nope", {"text": "x"})
        check("S3 unknown paths are still 404",
              status == 404, f"status={status}")
    finally:
        server.shutdown()

    server, base = _serve(None)
    try:
        status, body = _post(base, "/speak", {"text": "hello"})
        check("S4 speech not configured -> 503, named",
              status == 503 and "not configured" in body.get("error", ""),
              f"status={status} body={body}")
    finally:
        server.shutdown()

    def refusing_speak(text):
        raise app.AppError("speak: VOICE_CLONE_CONSENT is not CONSENTED - "
                           "the consent gate has no bypass")

    server, base = _serve(refusing_speak)
    try:
        status, body = _post(base, "/speak", {"text": "hello"})
        check("S5 a consent refusal from the speaker -> 400 naming the gate",
              status == 400 and "CONSENTED" in body.get("error", ""),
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
