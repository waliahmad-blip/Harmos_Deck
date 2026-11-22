# -*- coding: utf-8 -*-
"""The /v2/ merged dispute surface — controls via the OpenAPI schema.

The schema lists every mounted route without touching the database, so the
test proves the routes exist without a live DB connection.
"""
from __future__ import annotations

from harmos.main import app


def _paths() -> set[str]:
    return set(app.openapi()["paths"].keys())


def test_1_v2_verdict_routes_are_mounted():
    paths = _paths()
    assert any(p.startswith("/v2/verdict") for p in paths), "no /v2/verdict route"


def test_2_v2_bazar_routes_are_mounted():
    paths = _paths()
    assert any(p.startswith("/v2/bazar") for p in paths), "no /v2/bazar route"


def test_3_v1_routes_remain_mounted():
    paths = _paths()
    assert any(p.startswith("/v1/verdict") for p in paths), "v1 verdict route missing"
    assert any(p.startswith("/v1/bazar") for p in paths), "v1 bazar route missing"
