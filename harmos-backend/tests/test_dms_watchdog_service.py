# -*- coding: utf-8 -*-
"""Watchdog listener, entrypoint and trip metric — eleven controls, written first.

The listener is a loopback-only HTTP endpoint the enclave POSTs signed pulses to.
The entrypoint builds the watchdog from the environment and fails closed when any
required input is missing. The trip counter must increment on a trip and must not
be a silent null metric (D158: broken metrics raise loudly).

These tests import harmos.services.dms_watchdog_service and dms_watchdog_main,
which do not exist yet. They fail at collection until the build lands.
"""
from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request

import pytest
from prometheus_client import REGISTRY

from harmos.lib.merkle import PQCSigner
from harmos.services.dms_watchdog import DmsWatchdog, DmsWatchdogError, pulse_digest
from harmos.services.dms_watchdog_main import build_from_env
from harmos.services.dms_watchdog_service import WatchdogService
from harmos.services.sentinel_service import SIG_CONTEXT_PULSE

TIMEOUT_S = 60.0
PULSE_PATH = "/v1/dms/pulse"
TRIP_METRIC = "harmos_dms_watchdog_trips_total"


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _pulse(signer: PQCSigner, sequence: int) -> dict:
    fields = {"enclave_id": "enclave-test", "sequence_number": sequence,
              "timestamp": "2026-11-21T00:00:00Z"}
    digest = pulse_digest(fields)
    return {"fields": fields, "digest": digest,
            "signature": signer.sign(digest, context=SIG_CONTEXT_PULSE)}


def _request(port: int, method: str, path: str, body: bytes | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


@pytest.fixture()
def fleet() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture()
def clock() -> _Clock:
    return _Clock()


@pytest.fixture()
def alarms() -> list[str]:
    return []


@pytest.fixture()
def watchdog(fleet, clock, alarms, tmp_path) -> DmsWatchdog:
    return DmsWatchdog(pinned_public_key_hex=fleet.public_key_hex, timeout_seconds=TIMEOUT_S,
                       state_path=str(tmp_path / "state.json"), monotonic=clock,
                       alarm=alarms.append)


@pytest.fixture()
def service(watchdog):
    svc = WatchdogService(watchdog, host="127.0.0.1", port=0)
    svc.start()
    try:
        yield svc
    finally:
        svc.stop()


def _post_pulse(port: int, pulse: dict) -> tuple[int, dict]:
    body = json.dumps({"fields": pulse["fields"], "digest": pulse["digest"],
                       "signature": pulse["signature"]}).encode("utf-8")
    return _request(port, "POST", PULSE_PATH, body)


def test_1_valid_pulse_over_loopback_is_accepted(fleet, service, watchdog):
    status, body = _post_pulse(service.port, _pulse(fleet, 1))
    assert status == 202
    assert body["accepted"] is True
    assert watchdog.check() is False


def test_2_pulse_signed_by_wrong_key_is_refused_403(service):
    impostor = PQCSigner(secrets.token_hex(32))
    status, body = _post_pulse(service.port, _pulse(impostor, 1))
    assert status == 403
    assert body["accepted"] is False


def test_3_replayed_pulse_is_refused_403(fleet, service):
    pulse = _pulse(fleet, 1)
    assert _post_pulse(service.port, pulse)[0] == 202
    status, body = _post_pulse(service.port, pulse)
    assert status == 403
    assert "replayed" in body["reason"]


def test_4_oversized_body_is_refused_413_before_parsing(service):
    status, _ = _request(service.port, "POST", PULSE_PATH, b"x" * 20_000)
    assert status == 413


def test_5_non_json_body_is_refused_400(service):
    status, body = _request(service.port, "POST", PULSE_PATH, b"not json {")
    assert status == 400
    assert body["accepted"] is False


def test_6_other_methods_and_paths_are_refused(service):
    assert _request(service.port, "GET", PULSE_PATH)[0] == 405
    assert _request(service.port, "POST", "/v1/other", b"{}")[0] == 404


def test_7_listener_refuses_a_non_loopback_bind(watchdog):
    with pytest.raises(DmsWatchdogError, match="loopback"):
        WatchdogService(watchdog, host="0.0.0.0", port=0)


def test_8_tick_latches_a_trip_on_silence(fleet, clock, service):
    assert _post_pulse(service.port, _pulse(fleet, 1))[0] == 202
    clock.advance(TIMEOUT_S + 1)
    assert service.tick() is True


def test_9_a_trip_increments_the_trip_counter(fleet, clock, service):
    before = REGISTRY.get_sample_value(TRIP_METRIC) or 0.0
    assert _post_pulse(service.port, _pulse(fleet, 1))[0] == 202
    clock.advance(TIMEOUT_S + 1)
    assert service.tick() is True
    after = REGISTRY.get_sample_value(TRIP_METRIC)
    assert after is not None, "trip counter must exist, not be a silent null metric"
    assert after == before + 1


def test_10_entrypoint_refuses_without_the_pinned_fleet_key(tmp_path):
    env = {"HARMOS_DMS_WATCHDOG_SEED": secrets.token_hex(32),
           "HARMOS_DMS_STATE_PATH": str(tmp_path / "s.json")}
    with pytest.raises(DmsWatchdogError, match="HARMOS_DMS_PINNED_FLEET_PUBKEY"):
        build_from_env(env)


def test_11_entrypoint_refuses_without_the_watchdog_seed_or_state_path(fleet, tmp_path):
    no_seed = {"HARMOS_DMS_PINNED_FLEET_PUBKEY": fleet.public_key_hex,
               "HARMOS_DMS_STATE_PATH": str(tmp_path / "s.json")}
    with pytest.raises(DmsWatchdogError, match="HARMOS_DMS_WATCHDOG_SEED"):
        build_from_env(no_seed)
    no_state = {"HARMOS_DMS_PINNED_FLEET_PUBKEY": fleet.public_key_hex,
                "HARMOS_DMS_WATCHDOG_SEED": secrets.token_hex(32)}
    with pytest.raises(DmsWatchdogError, match="HARMOS_DMS_STATE_PATH"):
        build_from_env(no_state)
