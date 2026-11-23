# -*- coding: utf-8 -*-
"""Signed re-arm for the dead man's switch watchdog — nine controls, written first.

A trip is cleared only by a re-arm record signed by a containment officer's key,
under its own signature context. The watchdog pins the officer's PUBLIC key from
its own configuration and never reads a key from the record. Each record carries a
strictly increasing sequence number, persisted across restarts, so a captured
record cannot be replayed. A fleet pulse signed under the pulse context must not
be accepted as a re-arm.

These tests import harmos.services.dms_rearm, which does not exist yet.
"""
from __future__ import annotations

import json
import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.dms_pulse_sender import PulseSender
from harmos.services.dms_rearm import build_rearm_record
from harmos.services.dms_watchdog import DmsWatchdog, DmsWatchdogError
from harmos.services.dms_watchdog_service import WatchdogService

TIMEOUT_S = 60.0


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
def officer() -> PQCSigner:
    return PQCSigner(secrets.token_hex(32))


@pytest.fixture()
def clock() -> _Clock:
    return _Clock()


@pytest.fixture()
def make(fleet, officer, clock, tmp_path):
    def _make(state: str | None = None) -> DmsWatchdog:
        return DmsWatchdog(pinned_public_key_hex=fleet.public_key_hex,
                           timeout_seconds=TIMEOUT_S,
                           state_path=str(state or tmp_path / "state.json"),
                           monotonic=clock, alarm=lambda _r: None,
                           officer_public_key_hex=officer.public_key_hex)
    return _make


def _tripped(fleet, clock, make) -> DmsWatchdog:
    wd = make()
    sender = PulseSender(signer=fleet, url="http://127.0.0.1:1/v1/dms/pulse",
                         interval_s=5.0, start_sequence=0)
    assert wd.accept_pulse(sender.next_pulse())[0] is True
    clock.advance(TIMEOUT_S + 1)
    assert wd.check() is True
    return wd


def test_1_a_valid_officer_rearm_clears_a_trip(fleet, officer, clock, make):
    wd = _tripped(fleet, clock, make)
    record = build_rearm_record(officer, actor="officer-1", sequence=1)
    ok, reason = wd.accept_rearm(record)
    assert ok, reason
    assert wd.check() is False


def test_2_a_rearm_signed_by_a_non_officer_key_is_refused(fleet, clock, make):
    wd = _tripped(fleet, clock, make)
    impostor = PQCSigner(secrets.token_hex(32))
    ok, _ = wd.accept_rearm(build_rearm_record(impostor, actor="mallory", sequence=1))
    assert ok is False
    assert wd.check() is True


def test_3_a_replayed_rearm_is_refused(fleet, officer, clock, make):
    wd = _tripped(fleet, clock, make)
    record = build_rearm_record(officer, actor="officer-1", sequence=1)
    assert wd.accept_rearm(record)[0] is True
    clock.advance(TIMEOUT_S + 1)
    assert wd.check() is True
    ok, reason = wd.accept_rearm(record)
    assert ok is False
    assert "sequence" in reason


def test_4_a_tampered_actor_breaks_the_digest(fleet, officer, clock, make):
    wd = _tripped(fleet, clock, make)
    record = build_rearm_record(officer, actor="officer-1", sequence=1)
    record["fields"]["actor"] = "someone-else"
    ok, reason = wd.accept_rearm(record)
    assert ok is False
    assert "digest" in reason


def test_5_a_stale_sequence_is_refused(fleet, officer, clock, make):
    wd = _tripped(fleet, clock, make)
    assert wd.accept_rearm(build_rearm_record(officer, actor="officer-1", sequence=5))[0] is True
    clock.advance(TIMEOUT_S + 1)
    wd.check()
    ok, _ = wd.accept_rearm(build_rearm_record(officer, actor="officer-1", sequence=4))
    assert ok is False


def test_6_a_rearm_sequence_survives_a_restart(fleet, officer, clock, make, tmp_path):
    state = str(tmp_path / "shared.json")
    wd = _tripped(fleet, clock, lambda: make(state=state))
    record = build_rearm_record(officer, actor="officer-1", sequence=2)
    assert wd.accept_rearm(record)[0] is True
    restarted = make(state=state)
    ok, _ = restarted.accept_rearm(record)
    assert ok is False, "the persisted re-arm sequence must refuse a replay after restart"


def test_7_a_fleet_pulse_cannot_be_replayed_as_a_rearm(fleet, clock, make):
    wd = _tripped(fleet, clock, make)
    sender = PulseSender(signer=fleet, url="http://127.0.0.1:1/v1/dms/pulse",
                         interval_s=5.0, start_sequence=100)
    pulse = sender.next_pulse()
    fake = {"action": "rearm", "actor": "fleet", "sequence": 999}
    record = {"fields": {**pulse["fields"], **fake}, "digest": pulse["digest"],
              "signature": pulse["signature"]}
    ok, _ = wd.accept_rearm(record)
    assert ok is False
    assert wd.check() is True


def test_8_the_watchdog_refuses_to_start_without_a_pinned_officer_key(tmp_path, fleet):
    from harmos.services.dms_watchdog_main import build_from_env
    env = {"HARMOS_DMS_PINNED_FLEET_PUBKEY": fleet.public_key_hex,
           "HARMOS_DMS_WATCHDOG_SEED": secrets.token_hex(32),
           "HARMOS_DMS_STATE_PATH": str(tmp_path / "s.json")}
    with pytest.raises(DmsWatchdogError, match="HARMOS_DMS_OFFICER_PUBKEY"):
        build_from_env(env)


def test_9_a_watchdog_with_no_officer_key_refuses_every_rearm(fleet, officer, clock, tmp_path):
    wd = DmsWatchdog(pinned_public_key_hex=fleet.public_key_hex, timeout_seconds=TIMEOUT_S,
                     state_path=str(tmp_path / "n.json"), monotonic=clock,
                     alarm=lambda _r: None)
    ok, reason = wd.accept_rearm(build_rearm_record(officer, actor="officer-1", sequence=1))
    assert ok is False
    assert "no officer key" in reason


@pytest.mark.parametrize("bad", [None, {}, "not-a-record", {"fields": {}}])
def test_10_a_malformed_rearm_record_is_refused(fleet, clock, make, bad):
    wd = _tripped(fleet, clock, make)
    ok, reason = wd.accept_rearm(bad)
    assert ok is False
    assert reason


def test_11_a_tampered_signature_is_refused(fleet, officer, clock, make):
    wd = _tripped(fleet, clock, make)
    record = build_rearm_record(officer, actor="officer-1", sequence=1)
    record["signature"] = "0" * 9254
    ok, reason = wd.accept_rearm(record)
    assert ok is False
    assert "signature" in reason.lower()
    assert wd.check() is True


def test_12_sequence_zero_is_refused_at_build_time(officer):
    with pytest.raises(ValueError, match="sequence"):
        build_rearm_record(officer, actor="officer-1", sequence=0)


def test_12b_a_record_carrying_sequence_zero_is_refused(fleet, officer, clock, make):
    wd = _tripped(fleet, clock, make)
    record = build_rearm_record(officer, actor="officer-1", sequence=1)
    record["fields"]["sequence"] = 0
    ok, reason = wd.accept_rearm(record)
    assert ok is False
    assert wd.check() is True


def test_13_a_rearm_when_not_tripped_does_not_raise(fleet, officer, clock, make):
    wd = make()
    sender = PulseSender(signer=fleet, url="http://127.0.0.1:1/v1/dms/pulse",
                         interval_s=5.0, start_sequence=0)
    assert wd.accept_pulse(sender.next_pulse())[0] is True
    ok, _reason = wd.accept_rearm(build_rearm_record(officer, actor="officer-1", sequence=1))
    assert ok in (True, False)
    assert wd.check() is False
