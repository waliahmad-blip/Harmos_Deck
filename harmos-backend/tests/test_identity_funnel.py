# -*- coding: utf-8 -*-
"""The funnel must open without a provider and without a session.

A stranger's first call is register/begin. If that is 401 the whole product is
unreachable, so the assertion is on the status code and on a real row landing.
"""
from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from harmos.config import settings
from harmos.main import app

client = TestClient(app)


def _count(table: str) -> int:
    conn = sqlite3.connect(f"file:{settings.SQLITE_PATH}?mode=ro", uri=True)
    try:
        return int(conn.execute(f"select count(*) from {table}").fetchone()[0])
    finally:
        conn.close()


def test_register_begin_is_public_and_writes_a_principal():
    before = _count("identity_principals")
    r = client.post("/v1/identity/register/begin",
                    json={"display_name": "funnel-probe"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["challenge_id"].startswith("AAS-")
    assert "publicKey" in body
    assert _count("identity_principals") == before + 1


def test_genesis_realm_is_visible_by_its_real_slug():
    r = client.get("/v1/bazar/realms/bazar")
    assert r.status_code == 200, r.text
    assert r.json()["realm_id"] == "rlm_bazar_genesis"
    assert r.json()["status"] == "active"


def test_genesis_slug_is_not_the_realm_id():
    r = client.get("/v1/bazar/realms/genesis")
    assert r.status_code == 404, "the realm id is not a slug"
