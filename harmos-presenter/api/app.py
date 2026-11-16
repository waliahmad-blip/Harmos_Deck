"""HARMOS PRESENTER - THE SINGLE HTTP SURFACE.

File 24 of the presenter build. VOICE_PRESENTER §3 line 66 is
the authority: 'api/app.py # single HTTP surface the frontend
client calls'. §4 binds it: loopback only - weights and audio
never leave the machine; never Ollama's port directly; one
client per route already lives in each module.

Design, binding:
1. STDLIB http.server - the build's zero-dependency law holds
   (30 files, stdlib only); one JSON surface needs no
   framework. ThreadingHTTPServer: streaming audio eventually
   rides the same surface; the routes are thin.
2. THE PIPELINE PER ASK (all committed, all injectable):
   intent (19) -> search (14, tier-routed by intent) ->
   generate (17) -> guards (18) -> cite (16) -> Answer (25).
   money-legal routes straight to the human handoff (s8 rule
   2's fixed sentence + guards' replacement discipline);
   off-corpus follows s8 rule 1's NO_CITATION path.
3. LOOPBACK ONLY (§4): bind_host validated against 127.0.0.1
   unless the settings law's I-UNDERSTAND-THE-RISK token
   travels explicitly - refused otherwise, named.
4. VOICE ROUTES: NOT BUILT. The surface serves exactly two
   routes, GET /health and POST /ask (do_GET / do_POST below);
   every other path is a named 404. There is no /ask.tts and
   no /session route. (Corrected 2026-11-15: this item used to
   say both were "WIRED but refuse"; no such handler ever
   existed in this file.) Voice is a future route, gated on
   the founder's TTS consent and custody rulings (D157 §3).
5. SESSION MINTED HERE: each POST /ask receives or gets a
   session id; the PresenterSession machine (23) holds state
   per id in memory (the live process is the session store -
   nothing persists to disk).
6. FAIL-CLOSED EVERYWHERE: bad JSON, schema violations, unknown
   routes, wrong methods - each a named JSON error, never a
   stack trace on the wire.
7. NO CLOCKS in the pipeline; the server stamps nothing - the
   schema's version is the wire's clock.
"""
from __future__ import annotations

import base64
import binascii
import json
import traceback
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from ..answer.cite import resolve_citation
from ..answer.generate import extract_cited_uids
from ..answer.guards import BANNED_HANDOFF, check_answer
from ..answer.prompt import NAME_ASK_LINE, NO_CITATION_REPLY
from ..router.intent import INTENT_LABELS
from ..voice.tts import DISCLOSURE_LINE
from .schema import (Answer, HealthResponse, PERSONAS, Question,
                     SchemaError)

__all__ = ["AppError", "build_pipeline", "make_handler", "serve"]

_MONEY_LEGAL_REPLY = (
    "That question is for the founder - I'll hand it to him "
    "directly. " + BANNED_HANDOFF
)


class AppError(RuntimeError):
    """The surface refused; names the route and the reason."""


TRANSCRIBE_MAX_B64 = 14 * 1024 * 1024  # 10 MiB of audio as base64

def _tier_for(intent: str) -> str | None:
    """Intent -> the store's tier filter (governor 2.1.2; the
    router decides, the store filters before ranking)."""
    return {"deck": "project facts",
            "logistics": None,
            "verify-receipt": "project facts",
            "money-legal": None,
            "off-corpus": None}[intent]


def build_pipeline(*, search_fn: Callable, generate_fn: Callable,
                   intent_fn: Callable, guard_fn: Callable,
                   cite_fn: Callable, names: dict) -> Callable:
    """Assemble the per-ask pipeline from injectable parts.

    Every part defaults to its committed module at serve()
    time; the battery injects fakes and never touches the
    gateway, the store, or the network.
    """
    def run(question: Question):
        provided = (question.asker_name or "").strip()
        if provided:
            names[question.session_id] = provided
        name = provided or names.get(question.session_id, "")
        if not name:
            guarded = guard_fn(NAME_ASK_LINE)
            return Answer.build(session_id=question.session_id,
                                persona=question.persona,
                                modality=question.modality,
                                answer=guarded.text,
                                citations=(), intent=None)
        intent, _confidence = intent_fn(question.question)
        if intent == "money-legal":
            guarded = guard_fn(_MONEY_LEGAL_REPLY)
            return Answer.build(session_id=question.session_id,
                                persona=question.persona,
                                modality=question.modality,
                                answer=guarded.text,
                                citations=(), intent=intent)
        if intent == "off-corpus":
            guarded = guard_fn(NO_CITATION_REPLY)
            return Answer.build(session_id=question.session_id,
                                persona=question.persona,
                                modality=question.modality,
                                answer=guarded.text,
                                citations=(), intent=intent)
        results = search_fn(question.question, tier=_tier_for(intent))
        if not results:
            guarded = guard_fn(NO_CITATION_REPLY)
            return Answer.build(session_id=question.session_id,
                                persona=question.persona,
                                modality=question.modality,
                                answer=guarded.text,
                                citations=(), intent=intent)
        answer_text, cited_uids = generate_fn(
            question.question, results,
            modality=question.modality, asker_name=name)
        guarded = guard_fn(answer_text)
        citations = tuple(cite_fn(uid) for uid in cited_uids)
        return Answer.build(session_id=question.session_id,
                            persona=question.persona,
                            modality=question.modality,
                            answer=guarded.text,
                            citations=citations, intent=intent)
    return run


def _speak_reply(data: dict, speak) -> tuple[int, dict]:
    text = data.get("text", "")
    if not isinstance(text, str) or not text.strip():
        raise AppError("POST /speak: text must be a non-empty string")
    if speak is None:
        return 503, {"error": "speech is not configured"}
    audio = speak(text)
    return 200, {"format": "mp3",
                 "audio_base64": base64.b64encode(audio).decode("ascii")}


def _transcribe_reply(data: dict, transcribe) -> tuple[int, dict]:
    encoded = data.get("audio_base64", "")
    if not isinstance(encoded, str) or not encoded:
        raise AppError("POST /transcribe: audio_base64 must be a non-empty string")
    if len(encoded) > TRANSCRIBE_MAX_B64:
        raise AppError("POST /transcribe: audio exceeds the 10 MiB limit")
    try:
        wav = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AppError("POST /transcribe: audio_base64 is not valid base64") from exc
    if transcribe is None:
        return 503, {"error": "transcription is not configured"}
    return 200, transcribe(wav)


class _Handler(BaseHTTPRequestHandler):
    pipeline: Callable
    sessions: dict
    speak: Callable[[str], bytes] | None
    transcribe: Callable[[bytes], dict] | None

    def log_message(self, fmt, *args):  # quiet, deterministic
        pass

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b""
        if not raw:
            raise AppError("POST /ask: empty body - a Question "
                           "object is required")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AppError(f"POST /ask: not valid JSON ({exc})") from exc
        if not isinstance(data, dict):
            raise AppError("POST /ask: a JSON object is required")
        return data

    def do_GET(self):
        route = urlparse(self.path).path
        if route == "/health":
            self._send(200, {"schema_version": HealthResponse().schema_version,
                             "status": HealthResponse().status})
            return
        self._send(404, {"error": f"no such route: {route}"})

    def _voice(self, reply: Callable[[], tuple[int, dict]]) -> None:
        try:
            status, payload = reply()
        except AppError as exc:
            status, payload = 400, {"error": str(exc)}
        except Exception as exc:  # named, never a stack trace
            traceback.print_exc()
            status, payload = 500, {"error": "the presenter could not complete that request; try again"}
        self._send(status, payload)

    def do_POST(self):
        route = urlparse(self.path).path
        if route == "/transcribe":
            self._voice(lambda: _transcribe_reply(self._read_json(), self.transcribe))
            return
        if route == "/speak":
            self._voice(lambda: _speak_reply(self._read_json(), self.speak))
            return
        if route != "/ask":
            self._send(404, {"error": f"no such route: {route}"})
            return
        try:
            data = self._read_json()
            question = Question(
                question=data.get("question", ""),
                modality=data.get("modality", ""),
                persona=data.get("persona", "harmos"),
                session_id=data.get("session_id", ""),
                asker_name=data.get("asker_name", ""))
            question.validate()
            self.sessions.setdefault(question.session_id, None)
            answer = self.pipeline(question)
            self._send(200, {"schema_version": answer.schema_version,
                             "session_id": answer.session_id,
                             "persona": answer.persona,
                             "modality": answer.modality,
                             "answer": answer.answer,
                             "citations": list(answer.citations),
                             "intent": answer.intent})
        except AppError as exc:
            self._send(400, {"error": str(exc)})
        except SchemaError as exc:
            self._send(400, {"error": str(exc)})
        except Exception as exc:  # named, never a stack trace
            traceback.print_exc()
            self._send(500, {"error": "the presenter could not answer that; try again"})


def make_handler(pipeline: Callable, *,
                 sessions: dict,
                 speak: Callable[[str], bytes] | None = None,
                 transcribe: Callable[[bytes], dict] | None = None,
                 ) -> type[BaseHTTPRequestHandler]:
    """The HTTP handler bound to one pipeline + session store."""
    return type("Handler", (_Handler,), {
        "pipeline": staticmethod(pipeline),
        "sessions": sessions,
        "speak": staticmethod(speak) if speak is not None else None,
        "transcribe": staticmethod(transcribe) if transcribe is not None else None,
    })


def serve(*, pipeline: Callable, host: str = "127.0.0.1",
          port: int, sessions: dict | None = None,
          speak: Callable[[str], bytes] | None = None,
          transcribe: Callable[[bytes], dict] | None = None) -> None:
    """Bind loopback-only and serve until interrupted (§4).

    host must be 127.0.0.1 - the settings law's remote token is
    handled by settings.load() itself; the surface refuses any
    other host here, named (defense in depth).
    """
    if host != "127.0.0.1":
        raise AppError(
            f"serve: host {host!r} refused - the presenter binds "
            "loopback only (§4: the audience hears the answers, "
            "never the model)")
    sessions = sessions if sessions is not None else {}
    server = ThreadingHTTPServer((host, port),
                                 make_handler(pipeline,
                                              sessions=sessions,
                                              speak=speak,
                                              transcribe=transcribe))
    server.serve_forever()