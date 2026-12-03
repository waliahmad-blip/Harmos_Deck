# -*- coding: utf-8 -*-
"""Oracle upstream probe defaults — one owner for both upstreams.

Reranker (2026-12-03): ORACLE_RERANK_BASE defaults to empty. The health
surface reports "OPERATIONAL (cosine-via-embed)" when unset, and probes the
URL when set. A non-empty default would probe a dead port.

Embedder (2026-12-03): the probe must default to settings.ORACLE_EMBED_BASE
(:8088, llama-swap), not the retired Ollama port :11434. A stale default
reports DEGRADED while the embedder is healthy.
"""
from __future__ import annotations

import pytest

from harmos.config import settings


def test_rerank_base_defaults_empty() -> None:
    assert settings.ORACLE_RERANK_BASE == "", (
        "ORACLE_RERANK_BASE must default empty — a non-empty default probes a dead port")


def test_upstreams_filters_empty_rerank() -> None:
    upstreams = tuple(
        u for u in (settings.ORACLE_EMBED_BASE, settings.ORACLE_RERANK_BASE) if u)
    assert settings.ORACLE_EMBED_BASE in upstreams
    assert "" not in upstreams
    assert len(upstreams) == 1


def test_reranker_reports_cosine_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HARMOS_RERANKER_URL", raising=False)
    from fastapi.testclient import TestClient

    from harmos.main import app

    client = TestClient(app)
    r = client.get("/v1/oracle/subsystems")
    assert r.status_code == 200, r.text
    body = r.json()
    assert "reranker" in body
    assert "cosine-via-embed" in body["reranker"], body["reranker"]


def test_reranker_probes_when_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HARMOS_RERANKER_URL", "http://127.0.0.1:9")
    from fastapi.testclient import TestClient

    from harmos.main import app

    client = TestClient(app)
    r = client.get("/v1/oracle/subsystems")
    assert r.status_code == 200, r.text
    body = r.json()
    assert "cosine-via-embed" not in body["reranker"], body["reranker"]
    assert "DEGRADED" in body["reranker"] or "OPERATIONAL" in body["reranker"]


def test_embedder_probe_defaults_to_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """The embedder probe must default to settings.ORACLE_EMBED_BASE.

    A hardcoded :11434 default (the retired Ollama port) reports DEGRADED
    while llama-swap on :8088 is healthy.
    """
    monkeypatch.delenv("HARMOS_EMBEDDER_URL", raising=False)
    from fastapi.testclient import TestClient

    from harmos.main import app

    client = TestClient(app)
    r = client.get("/v1/oracle/subsystems")
    assert r.status_code == 200, r.text
    body = r.json()
    assert "embedder" in body
    assert "11434" not in body["embedder"], (
        f"embedder probe still targets the retired Ollama port: {body['embedder']}")


def test_embedder_probe_honours_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    """HARMOS_EMBEDDER_URL still wins when set — the default is not a lock."""
    monkeypatch.setenv("HARMOS_EMBEDDER_URL", "http://127.0.0.1:9")
    from fastapi.testclient import TestClient

    from harmos.main import app

    client = TestClient(app)
    r = client.get("/v1/oracle/subsystems")
    assert r.status_code == 200, r.text
    body = r.json()
    assert "DEGRADED" in body["embedder"] or "OPERATIONAL" in body["embedder"]


def test_embedder_probe_hits_models_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """The probe must hit the models endpoint, not the root.

    llama-swap answers / with a 302 redirect. A probe that treats 302 as
    DEGRADED reports a healthy embedder as broken. The models endpoint is
    the canonical liveness check for an OpenAI-compatible service.
    """
    monkeypatch.delenv("HARMOS_EMBEDDER_URL", raising=False)
    monkeypatch.delenv("HARMOS_RERANKER_URL", raising=False)

    probed: list[str] = []

    class _Resp:
        status_code = 200

    def _fake_get(url, **kwargs):
        probed.append(url)
        return _Resp()

    import httpx

    monkeypatch.setattr(httpx, "get", _fake_get)

    from fastapi.testclient import TestClient

    from harmos.main import app

    client = TestClient(app)
    r = client.get("/v1/oracle/subsystems")
    assert r.status_code == 200, r.text
    assert probed, "no HTTP probe was made"
    assert all(u.endswith("/v1/models") or u.endswith("/models") for u in probed), (
        f"probe did not target the models endpoint: {probed}")
    body = r.json()
    assert body["embedder"] == "OPERATIONAL", body["embedder"]
