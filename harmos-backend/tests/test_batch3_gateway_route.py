# -*- coding: utf-8 -*-
"""Gateway route for the watchdog's real state (4a) — three controls.

GET /v1/sentinel/dead-mans-switch/watchdog is read-only and requires a tenant.
When the watchdog listens, the route returns its live state. When it does not,
the route says unreachable. It never returns an invented state.
"""
from __future__ import annotations

import secrets

import pytest
from fastapi.testclient import TestClient

from harmos.deps import get_current_tenant, require_auth
from harmos.lib.merkle import PQCSigner
from harmos.main import app
from harmos.services.dms_pulse_sender import PulseSender
from harmos.services.dms_watchdog import DmsWatchdog
from harmos.services.dms_watchdog_service import WatchdogService

ROUTE = "/v1/sentinel/dead-mans-switch/watchdog"


@pytest.fixture()
def tenant_override():
    async def _tenant() -> dict:
        return {"tenant_id": "gateway-suite", "role": "Operator Tier", "plan": "enterprise"}
    app.dependency_overrides[require_auth] = _tenant
    try:
        yield
    finally:
        app.dependency_overrides.pop(require_auth, None)


def test_1_the_route_returns_the_live_watchdog_state(monkeypatch, tmp_path, tenant_override):
    fleet = PQCSigner(secrets.token_hex(32))
    wd = DmsWatchdog(pinned_public_key_hex=fleet.public_key_hex, timeout_seconds=60.0,
                     state_path=str(tmp_path / "s.json"), monotonic=lambda: 1000.0,
                     alarm=lambda _r: None)
    svc = WatchdogService(wd, host="127.0.0.1", port=0)
    svc.start()
    try:
        monkeypatch.setenv("HARMOS_DMS_STATUS_URL", f"http://127.0.0.1:{svc.port}/v1/dms/status")
        sender = PulseSender(signer=fleet, url=f"http://127.0.0.1:{svc.port}/v1/dms/pulse",
                             interval_s=5.0, start_sequence=0)
        assert sender.run_once() is True
        resp = TestClient(app).get(ROUTE)
        assert resp.status_code == 200
        body = resp.json()["watchdog"]
        assert body["tripped"] is False
        assert body["last_seq"] == 1
    finally:
        svc.stop()


def test_2_the_route_says_unreachable_when_the_watchdog_is_down(monkeypatch, tenant_override):
    monkeypatch.setenv("HARMOS_DMS_STATUS_URL", "http://127.0.0.1:1/v1/dms/status")
    resp = TestClient(app).get(ROUTE)
    assert resp.status_code == 200
    assert resp.json()["watchdog"] == {"state": "unreachable"}


def test_3_the_route_refuses_an_unauthenticated_caller():
    app.dependency_overrides.pop(require_auth, None)
    resp = TestClient(app).get(ROUTE)
    assert resp.status_code in (401, 403), resp.status_code
