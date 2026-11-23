# -*- coding: utf-8 -*-
"""Dead man's switch watchdog — seven controls, written BEFORE the build.

The watchdog is a separate process on the same host. It holds no seed. It is
configured with the fleet PUBLIC key, pinned out of band, and verifies signed
pulses with it. Timing uses a monotonic clock that the tests inject, so a
wall-clock jump can be simulated and must not change the outcome.

These tests import harmos.services.dms_watchdog, which does not exist yet.
They are expected to fail with ModuleNotFoundError until the build lands.
A gate that cannot fire is a vacuous pass, so every refusal is asserted.
"""
from __future__ import annotations

import hashlib
import json
import secrets

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.dms_watchdog import DmsWatchdog, DmsWatchdogError
from harmos.services.sentinel_service import SIG_CONTEXT_PULSE

TIMEOUT_S = 60.0


class _Clock:
    """Injected monotonic clock. Tests move it explicitly."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _pulse(signer: PQCSigner, sequence: int) -> dict:
    fields = {"enclave_id": "enclave-test", "sequence_number": sequence,
              "timestamp": "2026-11-21T00:00:00Z"}
    canonical = json.dumps(fields, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha512(canonical.encode("utf-8")).hexdigest()
    signature = signer.sign(digest, context=SIG_CONTEXT_PULSE)
    return {"fields": fields, "digest": digest, "signature": signature}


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
def make_watchdog(fleet, clock, alarms, tmp_path):
    def _make(state: str | None = None, pinned: str | None = None) -> DmsWatchdog:
        return DmsWatchdog(
            pinned_public_key_hex=pinned or fleet.public_key_hex,
            timeout_seconds=TIMEOUT_S,
            state_path=str(state or tmp_path / "dms_state.json"),
            monotonic=clock,
            alarm=alarms.append,
        )
    return _make


def test_1_silence_past_timeout_trips_and_alarms_once(fleet, clock, alarms, make_watchdog):
    wd = make_watchdog()
    ok, reason = wd.accept_pulse(_pulse(fleet, 1))
    assert ok, reason
    clock.advance(TIMEOUT_S + 1)
    assert wd.check() is True
    assert wd.check() is True
    assert len(alarms) == 1, "the alarm must fire exactly once per trip"


def test_2_pulse_signed_by_wrong_key_is_refused(fleet, make_watchdog):
    impostor = PQCSigner(secrets.token_hex(32))
    wd = make_watchdog()
    ok, reason = wd.accept_pulse(_pulse(impostor, 1))
    assert ok is False
    assert "signature" in reason.lower()


def test_3_replayed_or_out_of_order_pulse_is_refused(fleet, make_watchdog):
    wd = make_watchdog()
    assert wd.accept_pulse(_pulse(fleet, 1))[0] is True
    assert wd.accept_pulse(_pulse(fleet, 2))[0] is True
    replay_ok, _ = wd.accept_pulse(_pulse(fleet, 2))
    stale_ok, _ = wd.accept_pulse(_pulse(fleet, 1))
    assert replay_ok is False, "a replayed sequence must be refused"
    assert stale_ok is False, "an out-of-order sequence must be refused"


def test_4_restart_keeps_a_tripped_latch(fleet, clock, make_watchdog, tmp_path):
    state = str(tmp_path / "shared_state.json")
    wd = make_watchdog(state=state)
    assert wd.accept_pulse(_pulse(fleet, 1))[0] is True
    clock.advance(TIMEOUT_S + 1)
    assert wd.check() is True
    restarted = make_watchdog(state=state)
    assert restarted.check() is True, "a restart must not clear a trip"


def test_5_a_pulse_cannot_clear_a_trip(fleet, clock, make_watchdog):
    wd = make_watchdog()
    assert wd.accept_pulse(_pulse(fleet, 1))[0] is True
    clock.advance(TIMEOUT_S + 1)
    assert wd.check() is True
    accepted, _ = wd.accept_pulse(_pulse(fleet, 2))
    assert accepted is True, "the fresh pulse is valid evidence of the server"
    assert wd.check() is True, "but a valid pulse must not clear the trip"


def test_6_rearm_without_containment_override_is_refused(fleet, clock, make_watchdog):
    wd = make_watchdog()
    assert wd.accept_pulse(_pulse(fleet, 1))[0] is True
    clock.advance(TIMEOUT_S + 1)
    assert wd.check() is True
    with pytest.raises(DmsWatchdogError):
        wd.rearm(containment_override=False, actor="plain-tenant")
    assert wd.check() is True, "a refused re-arm must leave the trip in place"


def test_7_a_wall_clock_jump_does_not_change_the_outcome(fleet, clock, make_watchdog, monkeypatch):
    import time as _time
    wd = make_watchdog()
    assert wd.accept_pulse(_pulse(fleet, 1))[0] is True
    jumped = _time.time() + 86_400.0
    monkeypatch.setattr(_time, "time", lambda: jumped)
    clock.advance(1.0)
    assert wd.check() is False, "only the monotonic clock may decide silence"


@pytest.mark.parametrize("bad", [None, {}, "not-a-dict", {"fields": {}}, {"signature": "00"}])
def test_8_a_malformed_pulse_is_refused_not_raised(make_watchdog, bad):
    wd = make_watchdog()
    ok, reason = wd.accept_pulse(bad)
    assert ok is False
    assert reason


def test_9_a_tampered_digest_is_refused(fleet, make_watchdog):
    wd = make_watchdog()
    pulse = _pulse(fleet, 1)
    pulse["digest"] = "0" * 128
    ok, reason = wd.accept_pulse(pulse)
    assert ok is False
    assert "digest" in reason.lower()


def test_10_a_tampered_signature_is_refused(fleet, make_watchdog):
    wd = make_watchdog()
    pulse = _pulse(fleet, 1)
    pulse["signature"] = "0" * 9254
    ok, reason = wd.accept_pulse(pulse)
    assert ok is False
    assert "signature" in reason.lower()


def test_11_sequence_zero_is_refused(fleet, make_watchdog):
    wd = make_watchdog()
    ok, reason = wd.accept_pulse(_pulse(fleet, 0))
    assert ok is False
    assert "sequence" in reason.lower()


def test_12_a_refused_pulse_leaves_the_sequence_untouched(fleet, make_watchdog):
    wd = make_watchdog()
    assert wd.accept_pulse(_pulse(fleet, 3))[0] is True
    assert wd.accept_pulse(_pulse(fleet, 1))[0] is False
    assert wd.accept_pulse(_pulse(fleet, 4))[0] is True
