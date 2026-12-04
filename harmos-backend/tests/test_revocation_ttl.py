# -*- coding: utf-8 -*-
"""Revocation bundle expiry alerting (S9-39).

The bundle fails closed at boot when expired. These tests pin the early
warning surface: the classification buckets, the pure status computation,
the uninitialized-store shape, and the public route that exposes it.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from harmos.lib import revocation_store as rs
from harmos.lib.revocation_store import (
    EXPIRY_CRITICAL_DAYS,
    EXPIRY_WARNING_DAYS,
    classify_expiry,
    expiry_states,
)

DAY = 86400


def _lst(plane: str, sequence: int, expires_at: int) -> SimpleNamespace:
    return SimpleNamespace(plane=plane, sequence=sequence, expires_at=expires_at)


def test_threshold_constants_are_the_documented_ones() -> None:
    assert EXPIRY_WARNING_DAYS == 7
    assert EXPIRY_CRITICAL_DAYS == 3


def test_classify_boundaries() -> None:
    assert classify_expiry(-1) == "expired"
    assert classify_expiry(0) == "critical"
    assert classify_expiry(EXPIRY_CRITICAL_DAYS) == "critical"
    assert classify_expiry(EXPIRY_CRITICAL_DAYS + 1) == "warning"
    assert classify_expiry(EXPIRY_WARNING_DAYS) == "warning"
    assert classify_expiry(EXPIRY_WARNING_DAYS + 1) == "ok"


def test_expiry_states_soonest_and_math() -> None:
    now = 1_000_000_000
    lists = {
        "bazar": _lst("bazar", 3, now + 26 * DAY),
        "ask": _lst("ask", 5, now + 5 * DAY),
    }
    status = expiry_states(lists, now)
    assert status["initialized"] is True
    assert status["soonest"]["plane"] == "ask"
    assert status["soonest"]["days_left"] == 5
    assert status["soonest"]["state"] == "warning"
    assert status["planes"]["bazar"]["days_left"] == 26
    assert status["worst_state"] == "warning"


def test_expiry_states_expired_dominates() -> None:
    now = 1_000_000_000
    lists = {
        "bazar": _lst("bazar", 3, now + 26 * DAY),
        "ask": _lst("ask", 5, now - 1 * DAY),
    }
    status = expiry_states(lists, now)
    assert status["soonest"]["plane"] == "ask"
    assert status["soonest"]["state"] == "expired"
    assert status["worst_state"] == "expired"


def test_expiry_states_empty_is_uninitialized_shape() -> None:
    status = expiry_states({}, 1_000_000_000)
    assert status["initialized"] is True
    assert status["planes"] == {}
    assert status["soonest"] is None
    assert status["worst_state"] == "uninitialized"


def test_store_uninitialized_shape() -> None:
    rs.STORE.reset_for_tests()
    status = rs.STORE.expiry_status()
    assert status["initialized"] is False
    assert status["worst_state"] == "uninitialized"
    assert status["planes"] == {}


def test_route_returns_status(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "initialized": True,
        "generated_at": 1_000_000_000,
        "warning_days": 7,
        "critical_days": 3,
        "planes": {"bazar": {"sequence": 3, "expires_at": 1_000_000_000 + 26 * DAY,
                             "days_left": 26, "state": "ok"}},
        "soonest": {"plane": "bazar", "sequence": 3,
                    "expires_at": 1_000_000_000 + 26 * DAY,
                    "days_left": 26, "state": "ok"},
        "worst_state": "ok",
    }
    monkeypatch.setattr(rs.STORE, "expiry_status", lambda: payload)

    from harmos.main import app

    client = TestClient(app)
    r = client.get("/v1/verify/revocation-status")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["worst_state"] == "ok"
    assert body["planes"]["bazar"]["days_left"] == 26


def test_route_reflects_uninitialized_store(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        rs.STORE, "expiry_status",
        lambda: {"initialized": False, "generated_at": 0, "warning_days": 7,
                 "critical_days": 3, "planes": {}, "soonest": None,
                 "worst_state": "uninitialized"})

    from harmos.main import app

    client = TestClient(app)
    r = client.get("/v1/verify/revocation-status")
    assert r.status_code == 200, r.text
    assert r.json()["initialized"] is False
