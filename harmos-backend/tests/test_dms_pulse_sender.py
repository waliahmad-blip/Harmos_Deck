# -*- coding: utf-8 -*-
"""Pulse sender — seven controls, written before the build.

The sender is a separate periodic process on the same host. It builds pulses in
the WATCHDOG's wire format, signs them with the fleet key under SIG_CONTEXT_PULSE,
and POSTs them to the loopback listener. The sentinel's own HeartbeatPulseDTO
digest is a different scheme and is not used here.

These tests import harmos.services.dms_pulse_sender, which does not exist yet.
They fail at collection until the build lands.
"""
from __future__ import annotations

import logging
import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.dms_pulse_sender import (
    PulseSender, PulseSenderError, build_from_env)
from harmos.services.dms_watchdog import DmsWatchdog
from harmos.services.dms_watchdog_service import WatchdogService


@pytest.fixture()
def fleet() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture()
def watchdog(fleet, tmp_path) -> DmsWatchdog:
    return DmsWatchdog(pinned_public_key_hex=fleet.public_key_hex, timeout_seconds=60.0,
                       state_path=str(tmp_path / "state.json"),
                       monotonic=lambda: 1000.0, alarm=lambda _r: None)


@pytest.fixture()
def listener(watchdog):
    svc = WatchdogService(watchdog, host="127.0.0.1", port=0)
    svc.start()
    try:
        yield svc
    finally:
        svc.stop()


def test_1_sender_builds_a_pulse_the_watchdog_accepts(fleet, watchdog):
    sender = PulseSender(signer=fleet, url="http://127.0.0.1:1/v1/dms/pulse", interval_s=5.0)
    ok, reason = watchdog.accept_pulse(sender.next_pulse())
    assert ok, reason


def test_2_sequence_numbers_strictly_increase(fleet):
    sender = PulseSender(signer=fleet, url="http://127.0.0.1:1/v1/dms/pulse", interval_s=5.0)
    seqs = [sender.next_pulse()["fields"]["sequence_number"] for _ in range(3)]
    assert seqs == [1, 2, 3]


def test_3_run_once_delivers_to_the_real_listener(fleet, listener, watchdog):
    url = f"http://127.0.0.1:{listener.port}/v1/dms/pulse"
    sender = PulseSender(signer=fleet, url=url, interval_s=5.0)
    assert sender.run_once() is True
    assert watchdog.check() is False


def test_4_an_unreachable_listener_is_logged_not_swallowed(fleet, caplog):
    caplog.set_level(logging.WARNING, logger="harmos.dms_pulse_sender")
    sender = PulseSender(signer=fleet, url="http://127.0.0.1:9/v1/dms/pulse", interval_s=5.0)
    assert sender.run_once() is False
    assert any("dms.pulse_send_failed" in rec.getMessage() for rec in caplog.records)


def test_5_a_non_loopback_target_is_refused(fleet):
    with pytest.raises(PulseSenderError, match="loopback"):
        PulseSender(signer=fleet, url="http://10.0.0.5:8765/v1/dms/pulse", interval_s=5.0)


def test_6_the_interval_must_keep_the_timer_alive(fleet):
    with pytest.raises(PulseSenderError, match="interval"):
        PulseSender(signer=fleet, url="http://127.0.0.1:8765/v1/dms/pulse", interval_s=0.5)
    with pytest.raises(PulseSenderError, match="interval"):
        PulseSender(signer=fleet, url="http://127.0.0.1:8765/v1/dms/pulse", interval_s=31.0)


def test_7_the_sender_refuses_to_start_without_the_fleet_key(monkeypatch):
    monkeypatch.delenv("HARMOS_PQC_PRIVATE_KEY", raising=False)
    with pytest.raises(PulseSenderError, match="HARMOS_PQC_PRIVATE_KEY"):
        build_from_env({"HARMOS_DMS_SENDER_URL": "http://127.0.0.1:8765/v1/dms/pulse"})
