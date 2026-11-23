# -*- coding: utf-8 -*-
"""Officer re-arm signing tool — six controls, written first.

An officer signs a re-arm record with their own seed file. The tool refuses a seed
file that other users can read, refuses a bad sequence number, and writes the
record with mode 0600 without printing the seed. A record it produces must be
accepted by the real listener, end to end.

These tests import harmos.services.dms_rearm_cli, which does not exist yet.
"""
from __future__ import annotations

import json
import os
import secrets
import urllib.error
import urllib.request

import pytest

from harmos.lib.merkle import PQCSigner
from harmos.services.dms_rearm_cli import RearmToolError, sign_record
from harmos.services.dms_watchdog import DmsWatchdog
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
def officer_seed(tmp_path):
    seed = secrets.token_hex(32)
    path = tmp_path / "officer.seed"
    path.write_text(seed + "\n", encoding="utf-8")
    os.chmod(path, 0o600)
    return seed, path


def test_1_the_tool_signs_a_record_the_watchdog_accepts(officer_seed, tmp_path):
    seed, path = officer_seed
    officer = PQCSigner(seed)
    fleet = PQCSigner(secrets.token_hex(32))
    clock = _Clock()
    wd = DmsWatchdog(pinned_public_key_hex=fleet.public_key_hex, timeout_seconds=TIMEOUT_S,
                     state_path=str(tmp_path / "s.json"), monotonic=clock,
                     alarm=lambda _r: None, officer_public_key_hex=officer.public_key_hex)
    record = sign_record(seed_file=str(path), actor="officer-1", sequence=1)
    ok, reason = wd.accept_rearm(record)
    assert ok, reason


def test_2_a_seed_file_readable_by_others_is_refused(officer_seed):
    _, path = officer_seed
    os.chmod(path, 0o644)
    with pytest.raises(RearmToolError, match="mode"):
        sign_record(seed_file=str(path), actor="officer-1", sequence=1)


def test_3_a_missing_seed_file_is_refused(tmp_path):
    with pytest.raises(RearmToolError, match="not found"):
        sign_record(seed_file=str(tmp_path / "absent.seed"), actor="officer-1", sequence=1)


def test_4_a_bad_sequence_or_actor_is_refused(officer_seed):
    _, path = officer_seed
    with pytest.raises(RearmToolError, match="sequence"):
        sign_record(seed_file=str(path), actor="officer-1", sequence=0)
    with pytest.raises(RearmToolError, match="actor"):
        sign_record(seed_file=str(path), actor="", sequence=1)


def test_5_the_output_file_is_private_and_the_seed_is_never_in_it(officer_seed, tmp_path):
    seed, path = officer_seed
    out = tmp_path / "rearm.json"
    from harmos.services.dms_rearm_cli import write_record
    write_record(sign_record(seed_file=str(path), actor="officer-1", sequence=1), str(out))
    assert oct(os.stat(out).st_mode & 0o777) == "0o600"
    assert seed not in out.read_text(encoding="utf-8")
    assert json.loads(out.read_text(encoding="utf-8"))["fields"]["action"] == "rearm"


def test_6_an_officer_record_clears_a_tripped_switch_over_the_real_listener(officer_seed, tmp_path):
    seed, path = officer_seed
    officer = PQCSigner(seed)
    fleet = PQCSigner(secrets.token_hex(32))
    clock = _Clock()
    wd = DmsWatchdog(pinned_public_key_hex=fleet.public_key_hex, timeout_seconds=TIMEOUT_S,
                     state_path=str(tmp_path / "s.json"), monotonic=clock,
                     alarm=lambda _r: None, officer_public_key_hex=officer.public_key_hex)
    from harmos.services.dms_pulse_sender import PulseSender
    sender = PulseSender(signer=fleet, url="http://127.0.0.1:1/v1/dms/pulse",
                         interval_s=5.0, start_sequence=0)
    assert wd.accept_pulse(sender.next_pulse())[0] is True
    clock.advance(TIMEOUT_S + 1)
    assert wd.check() is True
    svc = WatchdogService(wd, host="127.0.0.1", port=0)
    svc.start()
    try:
        record = sign_record(seed_file=str(path), actor="officer-1", sequence=1)
        req = urllib.request.Request(f"http://127.0.0.1:{svc.port}/v1/dms/rearm",
                                     data=json.dumps(record).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 202
    finally:
        svc.stop()
    assert wd.check() is False


def test_7_the_signed_record_has_the_wire_shape(officer_seed):
    _, path = officer_seed
    record = sign_record(seed_file=str(path), actor="officer-1", sequence=7)
    assert set(record) == {"fields", "digest", "signature"}
    assert record["fields"]["action"] == "rearm"
    assert record["fields"]["actor"] == "officer-1"
    assert record["fields"]["sequence"] == 7
    assert len(bytes.fromhex(record["digest"])) == 64


def test_8_the_seed_file_is_read_through_trailing_whitespace(officer_seed):
    seed, path = officer_seed
    path.write_text(f"  {seed}\n\n", encoding="utf-8")
    assert sign_record(seed_file=str(path), actor="officer-1", sequence=1)["fields"]["actor"] == "officer-1"


def test_9_write_record_refuses_an_unwritable_directory(officer_seed, tmp_path):
    from harmos.services.dms_rearm_cli import write_record
    record = sign_record(seed_file=str(officer_seed[1]), actor="officer-1", sequence=1)
    with pytest.raises((RearmToolError, OSError)):
        write_record(record, str(tmp_path / "absent-dir" / "rearm.json"))
