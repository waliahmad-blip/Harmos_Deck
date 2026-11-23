# -*- coding: utf-8 -*-
"""Watchdog status for the frontend (4a) — six controls, written first.

The listener serves GET /v1/dms/status, read-only. A status read must never latch
a trip: looking at the switch cannot change it. The status exposes no key
material. The client reports an unreachable watchdog honestly and never invents
a state, and it refuses any target that is not loopback.
"""
from __future__ import annotations

import json
import secrets
import urllib.request

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.dms_pulse_sender import PulseSender
from harmos.services.dms_watchdog import DmsWatchdog
from harmos.services.dms_watchdog_client import fetch_status
from harmos.services.dms_watchdog_service import WatchdogService

TIMEOUT_S = 60.0
STATUS_KEYS = {"tripped", "last_seq", "last_rearm_seq", "seconds_since_pulse", "timeout_s"}


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture()
def fleet() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture()
def clock() -> _Clock:
    return _Clock()


@pytest.fixture()
def watchdog(fleet, clock, tmp_path) -> DmsWatchdog:
    return DmsWatchdog(pinned_public_key_hex=fleet.public_key_hex, timeout_seconds=TIMEOUT_S,
                       state_path=str(tmp_path / "s.json"), monotonic=clock,
                       alarm=lambda _r: None)


@pytest.fixture()
def service(watchdog):
    svc = WatchdogService(watchdog, host="127.0.0.1", port=0)
    svc.start()
    try:
        yield svc
    finally:
        svc.stop()


def _get_status(port: int) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/dms/status", timeout=5) as resp:
        assert resp.status == 200
        return json.loads(resp.read())


def test_1_the_listener_serves_a_read_only_status_document(service):
    body = _get_status(service.port)
    assert set(body) == STATUS_KEYS


def test_2_the_status_exposes_no_key_material(fleet, service):
    raw = json.dumps(_get_status(service.port))
    assert fleet.public_key_hex not in raw
    assert len(raw) < 400


def test_3_a_status_read_never_latches_a_trip(fleet, clock, watchdog, service):
    sender = PulseSender(signer=fleet, url="http://127.0.0.1:1/v1/dms/pulse",
                         interval_s=5.0, start_sequence=0)
    assert watchdog.accept_pulse(sender.next_pulse())[0] is True
    clock.advance(TIMEOUT_S + 1)
    assert _get_status(service.port)["tripped"] is False, "a read must not trip"
    assert service.tick() is True, "only the timer loop may latch"


def test_4_the_client_reports_an_unreachable_watchdog_honestly():
    assert fetch_status("http://127.0.0.1:1/v1/dms/status") == {"state": "unreachable"}


def test_5_the_client_returns_the_live_state(fleet, service, watchdog):
    sender = PulseSender(signer=fleet, url=f"http://127.0.0.1:{service.port}/v1/dms/pulse",
                         interval_s=5.0, start_sequence=0)
    assert sender.run_once() is True
    live = fetch_status(f"http://127.0.0.1:{service.port}/v1/dms/status")
    assert live["tripped"] is False
    assert live["last_seq"] == 1


def test_6_the_client_refuses_a_non_loopback_target():
    with pytest.raises(ValueError, match="loopback"):
        fetch_status("http://10.0.0.5:8765/v1/dms/status")


def test_7_the_status_route_is_read_only(service):
    req = urllib.request.Request(f"http://127.0.0.1:{service.port}/v1/dms/status",
                                 data=b"{}", method="POST",
                                 headers={"Content-Type": "application/json"})
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req, timeout=5)
    assert exc.value.code == 405


def test_8_the_status_document_has_typed_fields(service):
    body = _get_status(service.port)
    assert isinstance(body["tripped"], bool)
    assert isinstance(body["last_seq"], int)
    assert isinstance(body["last_rearm_seq"], int)
    assert isinstance(body["seconds_since_pulse"], (int, float))
    assert isinstance(body["timeout_s"], (int, float))


def test_9_the_status_is_served_as_json(service):
    with urllib.request.urlopen(f"http://127.0.0.1:{service.port}/v1/dms/status", timeout=5) as resp:
        assert resp.headers["Content-Type"].startswith("application/json")


def test_10_a_rearm_is_reflected_in_the_status(fleet, clock, tmp_path):
    from harmos.services.dms_rearm import build_rearm_record
    officer = PQCSigner(secrets.token_hex(32))
    wd = DmsWatchdog(pinned_public_key_hex=fleet.public_key_hex, timeout_seconds=TIMEOUT_S,
                     state_path=str(tmp_path / "s.json"), monotonic=clock,
                     alarm=lambda _r: None, officer_public_key_hex=officer.public_key_hex)
    sender = PulseSender(signer=fleet, url="http://127.0.0.1:1/v1/dms/pulse",
                         interval_s=5.0, start_sequence=0)
    assert wd.accept_pulse(sender.next_pulse())[0] is True
    clock.advance(TIMEOUT_S + 1)
    assert wd.check() is True
    assert wd.accept_rearm(build_rearm_record(officer, actor="officer-1", sequence=1))[0] is True
    assert wd.peek_status()["last_rearm_seq"] == 1
