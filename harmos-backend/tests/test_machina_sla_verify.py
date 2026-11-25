# -*- coding: utf-8 -*-
"""An SLA verdict must never rest on invented terms.

The route is auth-gated, so the behavioural check mounts the router alone: no
default_deny, no session, and validation is what answers.
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from harmos.api.v1.machina import router, SLAVerifyBreachRequest, verify_sla_breach

_app = FastAPI()
_app.include_router(router)
client = TestClient(_app)


def test_absent_sla_id_is_422():
    r = client.post("/machina/sla/verify-breach", json={"observed_latency_ms": 10.0, "observed_tps": 100.0, "observed_error_rate_pct": 0.0})
    assert r.status_code == 422, r.text


def test_unknown_sla_id_is_404():
    r = client.post("/machina/sla/verify-breach?sla_id=sla_deadbeefdead",
                    json={"observed_latency_ms": 10.0, "observed_tps": 100.0, "observed_error_rate_pct": 0.0})
    assert r.status_code == 404, r.text


@pytest.mark.asyncio
async def test_unknown_refusal_names_the_id():
    body = SLAVerifyBreachRequest(observed_latency_ms=10.0, observed_tps=100.0,
                                 observed_error_rate_pct=0.0)
    with pytest.raises(HTTPException) as exc:
        await verify_sla_breach(body, sla_id="sla_deadbeefdead")
    assert "sla_deadbeefdead" in str(exc.value.detail)
