"""The presenter proxy: /v1/presenter/{ask,speak,transcribe}.

The presenter binds loopback only; the frontend reaches it only through these
routes. Tests run against a real loopback socket: a fake presenter that replies
with canned JSON and records what it received. Anonymous calls are allowed on
these three routes by design (D-V1 (a)); the rate limit and size cap are the
guards tested here.
"""

import json
import threading
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from harmos.api.v1 import presenter as presenter_api
from harmos.config import settings
from harmos.main import app

client = TestClient(app)

ASK_BODY = {"question": "What is HARMOS?", "modality": "asked aloud",
            "persona": "harmos", "session_id": "sess-1", "asker_name": ""}
ASK_REPLY = {"schema_version": "1", "session_id": "sess-1", "persona": "harmos",
             "modality": "asked aloud", "answer": "A stamping service.",
             "citations": [], "intent": "deck"}


class _FakePresenterHandler(BaseHTTPRequestHandler):
    seen: list
    replies: dict

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        status, payload = self.replies.get(self.path, (404, {"error": "no such route"}))
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        self.seen.append((self.path, raw))
        status, payload = self.replies.get(self.path, (404, {"error": "no such route"}))
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def presenter(monkeypatch):
    seen: list = []
    replies = {
        "/ask": (200, ASK_REPLY),
        "/speak": (200, {"format": "mp3", "audio_base64": "QUJD"}),
        "/transcribe": (200, {"text": "what is harmos", "segments": []}),
        "/health": (200, {"schema_version": "1", "status": "ok"}),
    }
    handler = type("Fake", (_FakePresenterHandler,), {"seen": seen, "replies": replies})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    monkeypatch.setattr(settings, "PRESENTER_URL", url)
    monkeypatch.setattr(presenter_api, "_hits", defaultdict(deque))
    yield SimpleNamespace(url=url, seen=seen, replies=replies)
    server.shutdown()


def test_ask_is_forwarded_and_needs_no_credential(presenter):
    resp = client.post("/v1/presenter/ask", json=ASK_BODY)
    assert resp.status_code == 200
    assert resp.json()["answer"] == "A stamping service."
    path, raw = presenter.seen[-1]
    assert path == "/ask"
    assert json.loads(raw) == ASK_BODY


def test_speak_returns_the_presenter_audio(presenter):
    resp = client.post("/v1/presenter/speak", json={"text": "Hello."})
    assert resp.status_code == 200
    assert resp.json() == {"format": "mp3", "audio_base64": "QUJD"}


def test_transcribe_forwards_the_audio_body(presenter):
    body = {"audio_base64": "UklGRg=="}
    resp = client.post("/v1/presenter/transcribe", json=body)
    assert resp.status_code == 200
    assert resp.json()["text"] == "what is harmos"
    path, raw = presenter.seen[-1]
    assert path == "/transcribe"
    assert json.loads(raw) == body


def test_presenter_refusal_passes_through_with_its_status(presenter):
    presenter.replies["/speak"] = (400, {"error": "speak: VOICE_CLONE_CONSENT is not CONSENTED"})
    resp = client.post("/v1/presenter/speak", json={"text": "Hello."})
    assert resp.status_code == 400
    assert "CONSENTED" in resp.json()["error"]


def test_unset_presenter_url_is_503(monkeypatch):
    monkeypatch.setattr(settings, "PRESENTER_URL", "")
    resp = client.post("/v1/presenter/ask", json=ASK_BODY)
    assert resp.status_code == 503
    assert "not configured" in resp.json()["detail"]


def test_non_loopback_presenter_url_is_refused(monkeypatch):
    monkeypatch.setattr(settings, "PRESENTER_URL", "http://203.0.113.7:8765")
    resp = client.post("/v1/presenter/ask", json=ASK_BODY)
    assert resp.status_code == 503
    assert "loopback" in resp.json()["detail"]


def test_unreachable_presenter_is_503_not_a_stack_trace(monkeypatch):
    monkeypatch.setattr(settings, "PRESENTER_URL", "http://127.0.0.1:1")
    monkeypatch.setattr(presenter_api, "_hits", defaultdict(deque))
    resp = client.post("/v1/presenter/ask", json=ASK_BODY)
    assert resp.status_code == 503
    assert resp.json()["detail"] == "presenter unreachable"


def test_rate_limit_answers_429_after_the_window_fills(presenter, monkeypatch):
    monkeypatch.setattr(presenter_api, "RATE_LIMIT", 3)
    statuses = [client.post("/v1/presenter/ask", json=ASK_BODY).status_code for _ in range(4)]
    assert statuses == [200, 200, 200, 429]


def test_oversize_body_is_413_before_it_reaches_the_presenter(presenter):
    huge = "A" * (presenter_api.MAX_BODY_BYTES + 1024)
    resp = client.post("/v1/presenter/transcribe", content=json.dumps({"audio_base64": huge}),
                       headers={"Content-Type": "application/json"})
    assert resp.status_code == 413
    assert all(path != "/transcribe" for path, _ in presenter.seen)


def test_health_is_forwarded_for_the_status_line(presenter):
    resp = client.get("/v1/presenter/health")
    assert resp.status_code == 200
    assert resp.json() == {"schema_version": "1", "status": "ok"}
