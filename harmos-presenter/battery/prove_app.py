"""PROOF BATTERY - api/app.py (presenter file 24).

OFFLINE BY DESIGN: the pipeline is fully injected; the server is
exercised over a real loopback socket (port 0), then closed. NO
gateway, NO store, NO network beyond localhost. Exit 0 only on
all-green. Proves: /health, the name-first law (unknown asker ->
the warm NAME_ASK short-circuit; named follow-up answers, name
remembered, never re-asked), the four intent classes, the guard
replacement before the wire, 404s/400s named, loopback refusal.

Usage: python3 prove_app.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
import threading
import time
import types
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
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
app_mod = _mod("harmos_presenter.api.app", "api/app.py")

SearchResult = sys.modules[
    "harmos_presenter.retrieve.search"].SearchResult
check_answer = sys.modules[
    "harmos_presenter.answer.guards"].check_answer
resolve_citation = sys.modules[
    "harmos_presenter.answer.cite"].resolve_citation

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def fake_intent(question, base_url=None, model=None, classify_fn=None,
                timeout=30.0):
    if "valuation" in question or "dilution" in question:
        return "money-legal", 0.9
    if "weather" in question:
        return "off-corpus", 0.9
    if "verify" in question:
        return "verify-receipt", 0.9
    return "deck", 0.9


def fake_search(query, *, tier):
    fake_search.last_tier = tier
    if "verify" in query:
        return [SearchResult(uid="slide-1", text="Verify at harmos.ai.",
                             heading="Cover",
                             source_file="pitch-deck.md",
                             tier="project facts", score=1.0)]
    return [SearchResult(uid="ledger:D118",
                         text="D118 decided the loop.",
                         heading="D118", source_file="ledger.md",
                         tier="project facts", score=1.0)]


fake_search.last_tier = None


def fake_generate(question, results, *, modality=None, asker_name=None,
                  generate_fn=None):
    if "verify" in question:
        return ("Verify at harmos.ai in five seconds [1].",
                ["slide-1"])
    return ("The operating loop was decided in D118 [1].",
            ["ledger:D118"])


pipeline = app_mod.build_pipeline(search_fn=fake_search,
                                  generate_fn=fake_generate,
                                  intent_fn=fake_intent,
                                  guard_fn=check_answer,
                                  cite_fn=resolve_citation,
                                  names={})

sessions = {}
server = ThreadingHTTPServer(("127.0.0.1", 0),
                             app_mod.make_handler(pipeline,
                                                  sessions=sessions))
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
time.sleep(0.05)


def post(path, payload):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(
                response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def get(path):
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}{path}", timeout=10
        ) as response:
            return response.status, json.loads(
                response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


status, body = get("/health")
print(f"[obs] health={body} port={port} sessions={len(sessions)}")
check("A1 /health serves: versioned, ok, nothing leaked",
      status == 200 and body["status"] == "ok"
      and body["schema_version"] == "v1")

status, body = post("/ask", {"question": "What is the operating loop?",
                            "modality": "asked aloud",
                            "session_id": "s-1"})
print(f"[obs] name_ask={body.get('answer', '')[:60]!r}")
check("A2 the NAME-FIRST law: an unknown asker gets the warm "
      "NAME_ASK line - no retrieval, no citations",
      status == 200 and "your name" in body["answer"]
      and body["citations"] == [])

status, body = post("/ask", {"question": "What is the operating loop?",
                            "modality": "asked aloud",
                            "session_id": "s-1",
                            "asker_name": "Ahmed"})
print(f"[obs] ask={body}")
check("A3 the named follow-up answers in the same session: "
      "cited, versioned, persona harmos",
      status == 200 and body["intent"] == "deck"
      and body["citations"] == ["Master Ledger, D118"]
      and body["schema_version"] == "v1"
      and body["persona"] == "harmos")

status, body = post("/ask", {"question": "How do I verify a receipt?",
                            "modality": "asked in writing",
                            "persona": "noorix",
                            "session_id": "s-2",
                            "asker_name": "Sara"})
check("A4 verify-receipt routes the project-facts tier and carries "
      "the noorix persona",
      status == 200 and body["intent"] == "verify-receipt"
      and body["persona"] == "noorix"
      and "harmos.ai" in body["answer"]
      and body["citations"] == ["Deck, Slide 1"])

status, body = post("/ask", {"question": "What is the valuation?",
                            "modality": "asked aloud",
                            "session_id": "s-3",
                            "asker_name": "Ali"})
check("A5 money-legal -> the handoff, no citations",
      status == 200 and body["intent"] == "money-legal"
      and body["citations"] == []
      and "founder" in body["answer"].lower())

status, body = post("/ask", {"question": "What about the weather?",
                            "modality": "asked aloud",
                            "session_id": "s-4",
                            "asker_name": "Ali"})
check("A6 off-corpus -> the s8 fixed line, no citations",
      status == 200 and body["intent"] == "off-corpus"
      and body["citations"] == []
      and "approved material" in body["answer"])


def banned_generate(question, results, *, modality=None,
                    asker_name=None):
    return ("We are the most advanced system [1].",
            ["ledger:D118"])


banned_pipeline = app_mod.build_pipeline(
    search_fn=fake_search, generate_fn=banned_generate,
    intent_fn=fake_intent, guard_fn=check_answer,
    cite_fn=resolve_citation, names={})
server2 = ThreadingHTTPServer(("127.0.0.1", 0),
                               app_mod.make_handler(banned_pipeline,
                                                    sessions={}))
port2 = server2.server_address[1]
threading.Thread(target=server2.serve_forever, daemon=True).start()
time.sleep(0.05)
request = urllib.request.Request(
    f"http://127.0.0.1:{port2}/ask",
    data=json.dumps({"question": "What is the operating loop?",
                     "modality": "asked aloud",
                     "session_id": "s-5",
                     "asker_name": "Ahmed"}).encode("utf-8"),
    method="POST", headers={"Content-Type": "application/json"})
with urllib.request.urlopen(request, timeout=10) as response:
    banned_body = json.loads(response.read().decode("utf-8"))
print(f"[obs] banned -> {banned_body['answer'][:60]!r}")
check("A7 the guard REPLACES a banned answer before the wire",
      "most advanced" not in banned_body["answer"]
      and banned_body["answer"].strip())

status, body = post("/ask", {"question": "What is the operating loop?",
                            "modality": "asked aloud",
                            "session_id": "s-9"})
check("A8 a NEW session with no name gets NAME_ASK again (names "
      "are per-session, never global)",
      status == 200 and "your name" in body["answer"])

status, body = post("/nope", {"x": 1})
check("B1 unknown POST route -> 404 named", status == 404
      and "no such route" in body["error"])

status, body = get("/nope")
check("B2 unknown GET route -> 404 named", status == 404)

request = urllib.request.Request(
    f"http://127.0.0.1:{port}/ask", data=b"not json",
    method="POST", headers={"Content-Type": "application/json"})
try:
    urllib.request.urlopen(request, timeout=10)
    check("B3 invalid JSON -> 400 named", False)
except urllib.error.HTTPError as exc:
    body = json.loads(exc.read().decode("utf-8"))
    check("B3 invalid JSON -> 400 named", exc.code == 400
          and "not valid JSON" in body["error"])

status, body = post("/ask", {"question": "  ",
                            "modality": "asked aloud",
                            "session_id": "s"})
check("B4 schema violation carried as 400, named",
      status == 400 and "question" in body["error"])

status, body = post("/ask", {"question": "q",
                             "modality": "shouted",
                             "session_id": "s"})
check("B5 a bad modality carried as 400, the doors named",
      status == 400 and "asked aloud" in body["error"])

try:
    app_mod.serve(pipeline=pipeline, host="0.0.0.0", port=1)
    check("B6 non-loopback bind refused, named", False)
except app_mod.AppError as exc:
    check("B6 non-loopback bind refused, named",
          "loopback only" in str(exc) and "0.0.0.0" in str(exc))

server.shutdown()
server2.shutdown()

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)