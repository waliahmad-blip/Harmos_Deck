# -*- coding: utf-8 -*-
"""R3: an unauthenticated caller must not receive a tenant (two controls, written first).

get_current_tenant gave every unauthenticated request an 'anonymous' tenant with
the Operator Tier role. That contradicts default-deny. Control 1 pins the refusal
on a protected GET. Control 2 pins that the public health probe stays open.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from harmos.main import app

PROTECTED_GET = "/v1/sentinel/dead-mans-switch"


def test_1_a_protected_get_refuses_an_unauthenticated_caller():
    resp = TestClient(app).get(PROTECTED_GET)
    assert resp.status_code == 401, resp.status_code


def test_2_the_public_health_probe_stays_open():
    resp = TestClient(app).get("/healthz")
    assert resp.status_code == 200
