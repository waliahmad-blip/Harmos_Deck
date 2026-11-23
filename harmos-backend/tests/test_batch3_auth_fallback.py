# -*- coding: utf-8 -*-
"""R3: an unauthenticated caller must not receive a tenant.

get_current_tenant gave every unauthenticated request an 'anonymous' tenant with
the Operator Tier role. That contradicts default-deny. Refusal is pinned on GET
and POST, a bogus key is distinguished from an absent one, and the public health
probe is pinned open so the refusal cannot be achieved by denying everything.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from harmos.main import app

PROTECTED_GET = "/v1/sentinel/dead-mans-switch"
PROTECTED_POST = "/v1/auth/logout"


def test_1_a_protected_get_refuses_an_unauthenticated_caller():
    resp = TestClient(app).get(PROTECTED_GET)
    assert resp.status_code == 401, resp.status_code


def test_2_a_protected_post_also_refuses_an_unauthenticated_caller():
    resp = TestClient(app).post(PROTECTED_POST)
    assert resp.status_code == 401, resp.status_code


@pytest.mark.parametrize("bad", ["", "not-a-real-key", "a" * 64])
def test_3_a_bogus_api_key_is_refused(bad):
    resp = TestClient(app).get(PROTECTED_GET, headers={"X-Harmos-API-Key": bad})
    assert resp.status_code == 401, resp.status_code


def test_4_the_public_health_probe_stays_open():
    resp = TestClient(app).get("/healthz")
    assert resp.status_code == 200


def test_5_the_refusal_is_not_a_redirect_to_a_login_page():
    resp = TestClient(app).get(PROTECTED_GET, follow_redirects=False)
    assert resp.status_code == 401
    assert "location" not in {k.lower() for k in resp.headers}


PROTECTED_ME = "/v1/auth/me"


def test_6_the_identity_route_refuses_an_unauthenticated_caller():
    resp = TestClient(app).get(PROTECTED_ME)
    assert resp.status_code == 401, resp.status_code


def test_7_a_whitespace_api_key_is_refused():
    resp = TestClient(app).get(PROTECTED_GET, headers={"X-Harmos-API-Key": "   "})
    assert resp.status_code == 401, resp.status_code


def test_8_the_refusal_is_not_a_global_deny():
    assert TestClient(app).get("/openapi.json").status_code == 200
