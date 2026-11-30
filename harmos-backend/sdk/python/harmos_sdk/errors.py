"""Exceptions the SDK raises. Each carries the HTTP status and the body."""
from __future__ import annotations

from typing import Any, Optional


class HarmosError(Exception):
    """Base. Every SDK error carries status and body."""

    def __init__(self, message: str, status: Optional[int] = None,
                 body: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.body = body


class HarmosAuthError(HarmosError):
    """401/403 — the credential is missing, invalid, or lacks the scope."""


class HarmosConflictError(HarmosError):
    """409 — the resource already exists (duplicate slug, duplicate tenant)."""


class HarmosUnavailableError(HarmosError):
    """503 — the signer is unavailable. Retry after the Retry-After header."""

    def __init__(self, message: str, status: Optional[int] = None,
                 body: Any = None, retry_after_s: Optional[float] = None) -> None:
        super().__init__(message, status, body)
        self.retry_after_s = retry_after_s


class HarmosValidationError(HarmosError):
    """422 — the request body failed validation."""
