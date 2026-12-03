# -*- coding: utf-8 -*-
"""The reranker is retired: cosine-via-embed replaced it (2026-12-03).

ORACLE_RERANK_BASE defaults to empty. The health surface reports
"OPERATIONAL (cosine-via-embed)" when unset, and probes the URL when set.
This is the contract; a non-empty default would probe a dead port.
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
