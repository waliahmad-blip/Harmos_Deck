# -*- coding: utf-8 -*-
"""Contract: SignerUnavailableError -> 503, retryable. Not 500."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from harmos.lib.seal.exceptions import (
    SealPayloadError,
    SignerUnavailableError,
    UnsealedMutationError,
)
from harmos.main import app


@pytest.fixture()
def client():
    # Attach handlers to a fresh app so we don't hit real routes
    test_app = FastAPI()
    for exc_class, handler in app.exception_handlers.items():
        test_app.add_exception_handler(exc_class, handler)

    @test_app.get("/trigger-signer")
    async def _raise_signer():
        raise SignerUnavailableError("no active signer")

    @test_app.get("/trigger-payload")
    async def _raise_payload():
        raise SealPayloadError("bad body")

    @test_app.get("/trigger-unsealed")
    async def _raise_unsealed():
        raise UnsealedMutationError("mutation without leaf")

    return TestClient(test_app, raise_server_exceptions=False)


def test_signer_unavailable_returns_503(client):
    r = client.get("/trigger-signer")
    assert r.status_code == 503, f"got {r.status_code}"
    assert r.headers.get("Retry-After") == "30"
    body = r.json()
    assert body["error"] == "signer_unavailable"
    assert body["retry_after_s"] == 30
    assert "retry" in body["detail"].lower()


def test_seal_payload_error_stays_500(client):
    """Programmer errors are not retryable — they stay 500."""
    r = client.get("/trigger-payload")
    assert r.status_code == 500, f"got {r.status_code}"


def test_unsealed_mutation_stays_500(client):
    r = client.get("/trigger-unsealed")
    assert r.status_code == 500, f"got {r.status_code}"
