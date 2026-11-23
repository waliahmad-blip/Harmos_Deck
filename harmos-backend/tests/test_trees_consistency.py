"""GET /v1/trees/consistency — the log only ever appended.

The service is driven from a synthetic day list so the arithmetic is exercised
without a database, and the route is driven through the app to prove the wiring,
the range refusals and the fail-closed responses.
"""
from __future__ import annotations

import hashlib
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from harmos.deps import get_db
from harmos.lib import epoch
from harmos.main import app
from harmos.services import trees_service

URL = "/v1/trees/consistency"


def _digest(label: str) -> str:
    return hashlib.sha512(label.encode()).hexdigest()


def _days(count: int) -> list:
    return [
        trees_service._Day(
            20260101 + index,
            sorted([_digest(f"r-{index}-{n}") for n in range(3)]),
            epoch.epoch_root(sorted([_digest(f"r-{index}-{n}") for n in range(3)])),
        )
        for index in range(count)
    ]


@pytest.fixture()
def log(monkeypatch):
    """Patch the day loader with `count` synthetic days."""
    def install(count: int):
        days = _days(count)

        async def fake_days(_db):
            return days

        monkeypatch.setattr(trees_service, "_days", fake_days)
        return days

    return install


@pytest.fixture()
def client():
    async def mock_db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = mock_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)


def _body(client, **params):
    return client.get(URL, params=params).json()


def test_equal_sizes_give_an_empty_path_and_verify(client, log):
    log(4)
    body = _body(client, from_size=3, to_size=3)
    assert body["path"] == []
    assert body["old_root"] == body["new_root"]
    assert body["verified"] is True


def test_growing_by_one_verifies(client, log):
    log(4)
    body = _body(client, from_size=2, to_size=3)
    assert body["verified"] is True
    assert body["path"]
    assert body["from"] == 2 and body["to"] == 3


def test_growing_across_a_power_of_two_verifies(client, log):
    log(8)
    body = _body(client, from_size=4, to_size=5)
    assert body["verified"] is True


def test_the_returned_path_verifies_against_the_returned_roots(client, log):
    log(6)
    body = _body(client, from_size=3, to_size=6)
    assert epoch.verify_consistency(
        body["from"], body["to"], body["old_root"], body["new_root"], body["path"]
    ) is True


def test_a_tampered_path_element_is_refused(client, log):
    log(6)
    body = _body(client, from_size=3, to_size=6)
    path = list(body["path"])
    path[0] = "0" * 128
    assert epoch.verify_consistency(
        body["from"], body["to"], body["old_root"], body["new_root"], path) is False


def test_a_wrong_old_root_is_refused(client, log):
    log(6)
    body = _body(client, from_size=3, to_size=6)
    assert epoch.verify_consistency(
        body["from"], body["to"], "0" * 128, body["new_root"], body["path"]) is False


def test_the_wire_version_is_echoed(client, log):
    log(4)
    assert _body(client, from_size=1, to_size=2)["wire"] == trees_service.WIRE


def test_an_out_of_range_newer_size_is_404(client, log):
    log(3)
    resp = client.get(URL, params={"from_size": 1, "to_size": 9})
    assert resp.status_code == 404
    assert "exceeds" in resp.json()["detail"]


def test_an_older_size_above_the_newer_is_400(client, log):
    log(5)
    resp = client.get(URL, params={"from_size": 4, "to_size": 2})
    assert resp.status_code == 400


def test_an_empty_log_is_404(client, log):
    log(0)
    resp = client.get(URL, params={"from_size": 1, "to_size": 1})
    assert resp.status_code == 404
    assert "empty" in resp.json()["detail"]


@pytest.mark.parametrize("bad", [0, -1])
def test_a_size_below_one_is_422(client, log, bad):
    log(3)
    assert client.get(URL, params={"from_size": bad, "to_size": 3}).status_code == 422


def test_the_route_is_public(client, log):
    log(4)
    assert client.get(URL, params={"from_size": 1, "to_size": 2}).status_code == 200
