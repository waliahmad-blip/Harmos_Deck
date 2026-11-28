# -*- coding: utf-8 -*-
"""Webhook delivery — real HTTP POST + HMAC + retry."""
from __future__ import annotations
import hashlib
import hmac
import json
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from harmos.services.herald_service import _sign_webhook, _send_webhook


def test_hmac_signature_deterministic():
    body = b'{"event":"test"}'
    sig1 = _sign_webhook("secret123", body)
    sig2 = _sign_webhook("secret123", body)
    assert sig1 == sig2
    assert len(sig1) == 64


def test_hmac_signature_differs_by_secret():
    body = b'{"event":"test"}'
    assert _sign_webhook("a", body) != _sign_webhook("b", body)


@pytest.mark.asyncio
async def test_send_webhook_success():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = "ok"
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("harmos.services.herald_service.httpx.AsyncClient", return_value=mock_client):
        status, latency, error = await _send_webhook(
            "https://example.com/hook", "secret", {"event": "test"})
    assert status == 200
    assert error == ""
    assert latency >= 0
    call_kwargs = mock_client.post.call_args.kwargs
    assert "X-Harmos-Signature" in call_kwargs["headers"]
    assert call_kwargs["headers"]["X-Harmos-Signature"].startswith("sha256=")


@pytest.mark.asyncio
async def test_send_webhook_500():
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "server error"
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("harmos.services.herald_service.httpx.AsyncClient", return_value=mock_client):
        status, latency, error = await _send_webhook(
            "https://example.com/hook", "secret", {"event": "test"})
    assert status == 500
    assert "HTTP 500" in error


@pytest.mark.asyncio
async def test_send_webhook_network_error():
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(side_effect=ConnectionError("refused"))
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("harmos.services.herald_service.httpx.AsyncClient", return_value=mock_client):
        status, latency, error = await _send_webhook(
            "https://example.com/hook", "secret", {"event": "test"})
    assert status == 0
    assert "ConnectionError" in error


@pytest.mark.asyncio
async def test_send_webhook_timeout():
    import httpx
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("harmos.services.herald_service.httpx.AsyncClient", return_value=mock_client):
        status, latency, error = await _send_webhook(
            "https://example.com/hook", "secret", {"event": "test"})
    assert status == 0
    assert "Timeout" in error
