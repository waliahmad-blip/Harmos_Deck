"""SDK tests. httpx.MockTransport - no network, no server."""
from __future__ import annotations

import httpx
import pytest

from harmos_sdk import (
    HarmosAuthError,
    HarmosClient,
    HarmosConflictError,
    HarmosUnavailableError,
)


def _client(handler) -> HarmosClient:
    return HarmosClient(
        base_url="https://test.local",
        api_key="harmos_test_key",
        transport=httpx.MockTransport(handler),
    )


def test_register_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/marketplace/register"
        assert request.headers["X-Harmos-API-Key"] == "harmos_test_key"
        return httpx.Response(201, json={
            "realm_id": "rlm_x",
            "signer": {"key_id": "k1", "public_key_hex": "ab" * 2592,
                       "key_class": "DEV", "realm_scope": "rlm_x"},
            "delegation": {"body": "b", "signature_hex": "cd" * 4627},
            "seed_hex": "ef" * 32,
            "created_at": 1.0,
        })

    with _client(handler) as c:
        r = c.register_marketplace("my-market", "My Market", "B2B")
    assert r.realm_id == "rlm_x"
    assert r.signer.key_id == "k1"


def test_register_conflict() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"detail": "slug taken"})

    with _client(handler) as c:
        with pytest.raises(HarmosConflictError) as exc:
            c.register_marketplace("dup", "Dup", "P2P")
    assert exc.value.status == 409


def test_register_unavailable_carries_retry() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"detail": "signer down"},
                              headers={"Retry-After": "30"})

    with _client(handler) as c:
        with pytest.raises(HarmosUnavailableError) as exc:
            c.register_marketplace("x", "X", "P2P")
    assert exc.value.retry_after_s == 30.0


def test_register_needs_api_key() -> None:
    with HarmosClient(base_url="https://test.local") as c:
        with pytest.raises(HarmosAuthError):
            c.register_marketplace("x", "X", "P2P")


def test_verify_success() -> None:
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = request.read()
        return httpx.Response(200, json={
            "verified": True, "key_id": "k1", "public_key_hex": "ab",
            "realm_id": "rlm_x", "checked_at": 1.0,
            "reason": "", "reason_code": "",
        })

    with _client(handler) as c:
        r = c.verify("k1", b'{"order":42}', "9a4f")
    assert r.verified is True
    assert b"eyJvcmRlciI6NDJ9" in captured["body"]


def test_verify_false_is_a_result_not_an_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "verified": False, "key_id": "k1", "public_key_hex": "ab",
            "realm_id": None, "checked_at": 1.0,
            "reason": "signature mismatch", "reason_code": "signature_mismatch",
        })

    with _client(handler) as c:
        r = c.verify("k1", b"x", "00")
    assert r.verified is False
    assert r.reason_code == "signature_mismatch"


def test_verify_needs_no_api_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "X-Harmos-API-Key" not in request.headers
        return httpx.Response(200, json={
            "verified": True, "key_id": "k1", "public_key_hex": "ab",
            "realm_id": None, "checked_at": 1.0,
            "reason": "", "reason_code": "",
        })

    with HarmosClient(base_url="https://test.local",
                      transport=httpx.MockTransport(handler)) as c:
        r = c.verify("k1", b"x", "00")
    assert r.verified is True
