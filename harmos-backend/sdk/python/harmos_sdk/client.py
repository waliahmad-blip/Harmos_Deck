"""Harmos marketplace client.

Two operations, both public:

    register_marketplace(...)  -> POST /v1/marketplace/register
    verify(...)                -> POST /v1/marketplace/verify

The verify call needs no auth and no trust in Harmos: it returns whether a
signature verifies under a registered public key. ``verified: false`` is a
result, not an error — the HTTP status is 200 either way.
"""
from __future__ import annotations

import base64
from typing import Any, Optional

import httpx

from .errors import (
    HarmosAuthError,
    HarmosConflictError,
    HarmosError,
    HarmosUnavailableError,
    HarmosValidationError,
)
from .models import (
    RegisterRequest,
    RegisterResponse,
    VerifyRequest,
    VerifyResponse,
)

DEFAULT_CONTEXT = "HARMOS-SIG-V2:marketplace:verify"


class HarmosClient:
    """A thin, honest client. No retries by default — the caller decides."""

    def __init__(
        self,
        base_url: str = "https://api.harmos.ai",
        api_key: Optional[str] = None,
        timeout: float = 30.0,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": "harmos-sdk-python/0.1.0"},
        )

    def __enter__(self) -> "HarmosClient":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # ── internal ────────────────────────────────────────────────────────

    def _headers(self, auth: bool) -> dict[str, str]:
        h: dict[str, str] = {"Content-Type": "application/json"}
        if auth:
            if not self.api_key:
                raise HarmosAuthError("this call needs an api_key")
            h["X-Harmos-API-Key"] = self.api_key
        return h

    def _raise_for(self, response: httpx.Response) -> None:
        if response.status_code < 400:
            return
        try:
            body = response.json()
        except Exception:
            body = response.text
        detail = body.get("detail") if isinstance(body, dict) else body
        message = f"{response.status_code}: {detail}"

        if response.status_code in (401, 403):
            raise HarmosAuthError(message, response.status_code, body)
        if response.status_code == 409:
            raise HarmosConflictError(message, response.status_code, body)
        if response.status_code == 422:
            raise HarmosValidationError(message, response.status_code, body)
        if response.status_code == 503:
            retry = response.headers.get("Retry-After")
            raise HarmosUnavailableError(
                message, response.status_code, body,
                retry_after_s=float(retry) if retry else None,
            )
        raise HarmosError(message, response.status_code, body)

    # ── public ──────────────────────────────────────────────────────────

    def register_marketplace(
        self,
        slug: str,
        name: str,
        realm_type: str,
        tagline: Optional[str] = None,
        accent: Optional[str] = None,
    ) -> RegisterResponse:
        """Register a marketplace realm. Needs a herald session (api_key).

        The returned ``seed_hex`` is shown exactly once. The server stores
        only the public key; the private key never leaves the caller.
        """
        req = RegisterRequest(
            slug=slug, name=name, realm_type=realm_type,  # type: ignore[arg-type]
            tagline=tagline, accent=accent,
        )
        response = self._client.post(
            "/v1/marketplace/register",
            json=req.model_dump(exclude_none=True),
            headers=self._headers(auth=True),
        )
        self._raise_for(response)
        return RegisterResponse.model_validate(response.json())

    def verify(
        self,
        key_id: str,
        payload: bytes,
        signature_hex: str,
        context: Optional[str] = None,
    ) -> VerifyResponse:
        """Verify a signature under a registered public key. No auth.

        ``verified: false`` is a result, not an error. The HTTP status is 200
        either way, and ``reason_code`` names why when it is false.
        """
        req = VerifyRequest(
            key_id=key_id,
            payload_b64=base64.b64encode(payload).decode("ascii"),
            signature_hex=signature_hex,
            context=context or DEFAULT_CONTEXT,
        )
        response = self._client.post(
            "/v1/marketplace/verify",
            json=req.model_dump(exclude_none=True),
            headers=self._headers(auth=False),
        )
        self._raise_for(response)
        return VerifyResponse.model_validate(response.json())
