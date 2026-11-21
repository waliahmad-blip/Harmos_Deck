# -*- coding: utf-8 -*-
"""Systemd units for the dead man's switch — six controls, written first.

The watchdog and the pulse sender run as separate units under separate users.
Only the sender may read the fleet seed. Neither unit may carry a secret.
systemd-analyze verify must accept both files.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

UNIT_DIR = Path(__file__).resolve().parents[1] / "deploy" / "systemd"
WATCHDOG = UNIT_DIR / "harmos-dms-watchdog.service"
SENDER = UNIT_DIR / "harmos-dms-sender.service"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_1_both_units_exist():
    assert WATCHDOG.is_file(), f"missing {WATCHDOG}"
    assert SENDER.is_file(), f"missing {SENDER}"


def test_2_each_unit_runs_its_own_module_under_its_own_user():
    wd, sd = _text(WATCHDOG), _text(SENDER)
    assert "harmos.services.dms_watchdog_main" in wd
    assert "harmos.services.dms_pulse_sender" in sd
    assert re.search(r"^User=harmos-dms-watchdog$", wd, re.M)
    assert re.search(r"^User=harmos-dms-sender$", sd, re.M)


def test_3_both_units_are_hardened_and_restart_on_failure():
    for path in (WATCHDOG, SENDER):
        text = _text(path)
        assert re.search(r"^NoNewPrivileges=yes$", text, re.M), path.name
        assert re.search(r"^ProtectSystem=strict$", text, re.M), path.name
        assert re.search(r"^ProtectHome=yes$", text, re.M), path.name
        assert re.search(r"^Restart=always$", text, re.M), path.name


def test_4_the_sender_starts_after_the_watchdog_it_feeds():
    sd = _text(SENDER)
    assert re.search(r"^After=.*harmos-dms-watchdog\.service", sd, re.M)
    assert re.search(r"^Wants=.*harmos-dms-watchdog\.service", sd, re.M)


def test_5_no_secret_literal_appears_in_any_unit():
    secret_patterns = [
        r"npg_[A-Za-z0-9]{8,}", r"alch_[A-Za-z0-9]{8,}", r"sk_(test|live)_[A-Za-z0-9]{8,}",
        r"[0-9a-f]{64}", r"PRIVATE_KEY\s*=", r"SEED\s*=\s*['\"]?[0-9a-f]{16,}",
    ]
    for path in (WATCHDOG, SENDER):
        text = _text(path)
        for pattern in secret_patterns:
            assert not re.search(pattern, text), f"{path.name} contains a secret-shaped value"


def test_6_systemd_analyze_accepts_both_units():
    tool = shutil.which("systemd-analyze")
    assert tool is not None, "systemd-analyze is required to verify the units"
    result = subprocess.run([tool, "verify", str(WATCHDOG), str(SENDER)],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr or result.stdout
