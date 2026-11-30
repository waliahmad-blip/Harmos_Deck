# -*- coding: utf-8 -*-
"""The funnel must open without a provider and without a session.

A stranger's first call is register/begin. If that is 401 the whole product is
unreachable, so the assertion is on the status code and on a real row landing.
"""
from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from harmos.config import settings
from harmos.database import Base
from harmos.main import app
import harmos.models  # noqa: F401 — registers every mapper


@pytest.fixture(scope="module")
def client():
    """A TestClient whose lifespan has run, so the schema and genesis exist.

    The lifespan is idempotent now: bazar_engine.start() returns immediately
    if already started, so a second TestClient(app) in the same process does
    not crash the app's task group. The STORE is saved and restored because
    load_revocation() replaces it with the production bundle.
    """
    from harmos.lib.revocation_store import STORE

    _saved_lists = dict(STORE._lists)
    _saved_genesis = STORE._genesis_public_key_hex

    with TestClient(app) as c:
        yield c

    STORE.reset_for_tests()
    if _saved_lists:
        STORE.install(_saved_lists, genesis_public_key_hex=_saved_genesis)

def _count(table: str) -> int:
    conn = sqlite3.connect(f"file:{settings.SQLITE_PATH}?mode=ro", uri=True)
    try:
        return int(conn.execute(f"select count(*) from {table}").fetchone()[0])
    finally:
        conn.close()


def test_register_begin_is_public_and_writes_a_principal(client):
    before = _count("identity_principals")
    r = client.post("/v1/identity/register/begin",
                    json={"display_name": "funnel-probe"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["challenge_id"].startswith("AAS-")
    assert "publicKey" in body
    assert _count("identity_principals") == before + 1


def test_genesis_realm_is_visible_by_its_real_slug(client):
    r = client.get("/v1/bazar/realms/bazar")
    assert r.status_code == 200, r.text
    assert r.json()["realm_id"] == "rlm_bazar_genesis"
    assert r.json()["status"] == "active"


def test_genesis_slug_is_not_the_realm_id(client):
    r = client.get("/v1/bazar/realms/genesis")
    assert r.status_code == 404, "the realm id is not a slug"

def test_register_finish_refuses_unknown_challenge(client):
    """The ceremony's boundary is the challenge, not a session.

    register/begin and register/finish are both public by design: the
    challenge_id IS the secret. An unknown challenge must be refused with
    400 (CeremonyError), never 401 — a 401 would mean the route is gated by
    auth, which would break WebAuthn entirely.
    """
    r = client.post("/v1/identity/register/finish", json={
        "challenge_id": "AAS-NONEXISTENT",
        "principal_id": "PRN-NONEXISTENT",
        "credential": {},
    })
    assert r.status_code == 400, (
        f"expected 400 (unknown challenge), got {r.status_code}: {r.text}")
    assert r.status_code != 401, "register/finish must not be auth-gated"


def test_login_begin_refuses_principal_without_credential(client):
    """login/begin is public; an unknown principal is a 400, not a 401."""
    r = client.post("/v1/identity/login/begin", json={
        "principal_id": "PRN-NONEXISTENT",
    })
    assert r.status_code == 400, (
        f"expected 400 (no live credential), got {r.status_code}: {r.text}")
    assert r.status_code != 401, "login/begin must not be auth-gated"

