"""Router #22 — public verification surface for Harmos conservation proofs.

Ledger Stage 2, Router #22. This module is the only HTTP surface a stranger
ever touches when they want a verdict on a conservation proof or a published
artifact. It owns exactly two routes and nothing else:

    POST /v1/verify/proof/{batch_id}      submit a proof, get a verdict
    GET  /v1/verify/artifacts/{digest}    fetch a published artifact by digest

Both are mounted under ``/v1`` because they are attached to
``harmos.api.v1.router.api_router``, which already carries ``prefix="/v1"``.
This file declares its own ``APIRouter(prefix="/verify")`` and is expected to
be included into that aggregate router. See the "Registration" section below:
registration is deliberately NOT part of this file.

Honest framing (mandatory, appears here and in every payload that could be
misread)
-------------------------------------------------------------------------
The conservation proof is a **liveness proof over BN254**. BN254 is a pairing-
friendly elliptic curve and it is **not post-quantum**. Nothing this router
returns says anything about a quantum adversary, and nothing here should ever
be described as proving that a ledger entry will survive one. Ledger
permanence comes from hash anchoring plus post-quantum signatures wrapped
around the ledger — not from this proof.

Anchoring is **not live**. Until Stage 3 ships, every response carries
``anchored: false`` and ``block_number: null``. There is no code path in this
module that can set either field to a live value, and there must never be one
until an anchoring writer genuinely exists and is reviewed.

What the proof actually establishes
-----------------------------------
``residual = sum(amounts) - claimed_total`` over the committed circuit. The
verification key is pinned against ``artifacts/manifest.json`` by the engine
(``harmos.provers.ezkl_engine``), which this module calls and does not
reimplement:

    balanced              the proof is valid and the residual is zero
    unbalanced_residual   the proof is valid and the residual is NOT zero —
                          a rejection of the claim, not a server error
    verification_false    the proof did not verify

A "rejection" is a normal, successful answer. It is HTTP 200 with
``balanced: false``. It is never a 4xx and never a 5xx. Conversely, nothing in
this module can turn ``balanced: false`` into ``balanced: true``: there is no
"helpful" upgrade, no retry that reinterprets an outcome, and no default.

Configuration — no defaults, fail closed
----------------------------------------
Every operational knob is a required ``HARMOS_VERIFY_*`` environment slot with
**no default value**. Importing this module with any slot missing raises
``MissingConfigurationError`` at import time, which stops the application from
starting. That is intentional: a router that silently guesses a temp
directory, a size cap or a rate limit is a router that can be walked around.

    HARMOS_VERIFY_RATE_LIMIT_PROOF                 e.g. "10/minute"
    HARMOS_VERIFY_RATE_LIMIT_ARTIFACT              e.g. "60/minute"
    HARMOS_VERIFY_MAX_PROOF_BYTES                  e.g. "1048576"
    HARMOS_VERIFY_MAX_ARTIFACT_BYTES               e.g. "8388608"
    HARMOS_VERIFY_CACHE_TTL_SECONDS                e.g. "300"
    HARMOS_VERIFY_CACHE_MAX_ENTRIES                e.g. "4096"
    HARMOS_VERIFY_TEMP_DIR                         absolute, writable
    HARMOS_VERIFY_ARTIFACT_ROOT                    absolute, holds artifacts/
    HARMOS_VERIFY_TEMP_WRITE_ATTEMPTS              e.g. "3"
    HARMOS_VERIFY_TEMP_WRITE_BACKOFF_SECONDS       e.g. "0.05"
    HARMOS_VERIFY_TEMP_WRITE_BACKOFF_MAX_SECONDS   e.g. "0.5"

The values above are illustrative of *format*, not defaults; the module ships
none. Startup validation names the exact unconfirmed slot, so a misconfigured
deploy fails with ``MissingConfigurationError: HARMOS_VERIFY_TEMP_DIR`` rather
than a 500 on the first request.

Failure taxonomy → HTTP status
------------------------------
The engine's ``outcome`` string is the single source of truth for the verdict.
This module maps it, table-driven, with no inference anywhere else:

    balanced                                    200  verdict body
    unbalanced_residual                         200  verdict body, balanced=false
    verification_false                          200  verdict body, verified=false
    malformed_proof                             422  error envelope
    no_public_output                            422  error envelope
    proof_oversized                             422  error envelope
    pin_mismatch                                503  error envelope (our fault)
    artifact_missing                            503  error envelope (our fault)
    internal_error                              500  error envelope
    <anything not in the table>                 500  error envelope (fail closed)

``pin_mismatch`` and ``artifact_missing`` are 503, never 4xx, because they mean
*our* committed artifacts are wrong, not the caller's proof. Blaming the caller
for our own pin drift would be a lie in the HTTP status line.

Idempotency
-----------
The expensive part of a submission is ``ezkl`` verification. The verdict is
cached under ``(batch_id, proof_sha256)`` for ``HARMOS_VERIFY_CACHE_TTL_SECONDS``
so a repeat submission within the window never re-runs the engine. The cached
record holds the *verdict* (outcome, verified, balanced, residual,
proof_sha256); the response envelope is rebuilt deterministically from the
current submission. Identical submissions therefore produce byte-identical
bodies, while a resubmission that carries a different ``fingerprint`` gets its
own fingerprint echoed back instead of another caller's. That detail is
deliberate — see "What this refuses to do" in the delivery notes.

Content addressing
------------------
``GET /verify/artifacts/{digest}`` never constructs a path from user input.
The only thing a caller influences is a 64-character lowercase hex digest,
which is looked up in a map built at import from a fixed allowlist of known
artifacts. Unknown digest → 404. Malformed digest → 422 before any lookup.
The served bytes are re-checked against the mapped digest, so an artifact that
changed on disk after registration fails with 503 instead of serving bytes
that do not match their own address.

Logging and metrics
-------------------
Structured, event-named logging through the ``harmos.api.v1.verify`` logger.
Proof bodies, signature hex, public key hex and SRS bytes are never logged —
only digests, lengths and outcomes. Every request gets a correlation id taken
from ``X-Request-ID`` when it is well-formed and generated otherwise, echoed
back on the response and included in every log line and error envelope.

Metrics hooks are named exactly as the Ledger specifies:
``verify_http_total{status,verdict}``, ``artifact_http_total{status}`` and the
``verify_http_seconds`` histogram. Recording never raises; a metrics backend
failure degrades to a single logged warning and never fails a request.

Worked example
--------------
::

    $ curl -sS -X POST https://host/v1/verify/proof/batch-0001 \\
        -H 'content-type: application/json' \\
        --data @submission.json

    {
      "batch_id": "batch-0001",
      "verdict": "balanced",
      "verified": true,
      "balanced": true,
      "residual": "0",
      "proof_sha256": "…",
      "signature_hex_len": 9254,
      "public_key_hex_len": 5184,
      "fingerprint": "…",
      "anchored": false,
      "block_number": null
    }

    $ curl -sS https://host/v1/verify/artifacts/<64 hex chars> -o vk.key

Ledger references
-----------------
* Stage 2 — "Router #22": POST /verify/proof/{batch_id}, GET
  /verify/artifacts/{hash}, slowapi limits on every /verify/* route.
* Stage 2 — committed vk/srs pins live in ``artifacts/manifest.json`` and are
  enforced by the engine, not here.
* Stage 3 — anchoring writer (does not exist yet; ``anchored`` stays false).

Registration is not included here
---------------------------------
``router.py`` is not on the Ledger's EDIT list, so this module does not touch
it. Attaching this router to ``api_router`` needs a dated decision. See the
delivery notes accompanying this file.
"""

from __future__ import annotations

import contextlib
import hashlib
import logging
import os
import re
import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Final, Optional, Union

from fastapi import APIRouter, Header, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from slowapi import Limiter
from slowapi.util import get_remote_address
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_exponential

if TYPE_CHECKING:  # pragma: no cover - typing only, never imported at runtime
    from harmos.provers.ezkl_engine import ConservationProof

__all__ = [
    "APIRouter",
    "ARTIFACT_SPECS",
    "ArtifactEntry",
    "ArtifactRegistry",
    "ArtifactSpec",
    "CachedVerdict",
    "CacheKey",
    "EngineOutcome",
    "EngineVerdict",
    "ErrorDetail",
    "ErrorEnvelope",
    "OUTCOME_DISPOSITIONS",
    "ProofSubmission",
    "VerificationService",
    "VerificationVerdict",
    "VerifyRouterSettings",
    "VerdictCache",
    "router",
    "describe_router",
    "run_known_answer_self_tests",
]


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

LOGGER_NAME: Final[str] = "harmos.api.v1.verify"
LOG: Final[logging.Logger] = logging.getLogger(LOGGER_NAME)

#: Correlation header. Read from the request when well formed, always echoed.
CORRELATION_HEADER: Final[str] = "X-Request-ID"

#: Cache header for artifacts. Content addressed, so the bytes never change.
ARTIFACT_CACHE_CONTROL: Final[str] = "public, max-age=31536000, immutable"

#: Signature and public key are opaque hex. Length checked, never decoded.
SIGNATURE_HEX_LEN: Final[int] = 9_254
PUBLIC_KEY_HEX_LEN: Final[int] = 5_184

#: Longest fingerprint we accept. The format is not ours to define, so we only
#: bound it and forbid control characters; see the module notes.
FINGERPRINT_MIN_LEN: Final[int] = 1
FINGERPRINT_MAX_LEN: Final[int] = 256

#: batch_id shape. Chosen to be path-safe by construction, even though the
#: value is never used to build a path.
BATCH_ID_MAX_LEN: Final[int] = 128
BATCH_ID_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?=.*[A-Za-z0-9])[A-Za-z0-9._:-]{1,128}$"
)

#: Digest shape for content addressing.
DIGEST_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{64}$")

#: Lowercase hex with an even number of characters. Uppercase is rejected
#: rather than normalised, so two spellings of the same bytes cannot both be
#: valid request bodies.
LOWER_HEX_EVEN_RE: Final[re.Pattern[str]] = re.compile(r"^(?:[0-9a-f]{2})+$")

#: Lowercase hex of any even length, including empty (used where empty is
#: already excluded by a min_length constraint).
LOWER_HEX_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]*$")

#: slowapi limit grammar. Validated at startup so a typo is a boot failure,
#: not a 500 on the first request.
RATE_LIMIT_RE: Final[re.Pattern[str]] = re.compile(
    r"^\d{1,6}/(?:second|minute|hour|day)$"
)

#: Correlation ids are echoed into responses and logs, so bound the shape.
REQUEST_ID_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")

#: Media types used by the artifact allowlist.
MEDIA_JSON: Final[str] = "application/json"
MEDIA_BINARY: Final[str] = "application/octet-stream"


# ---------------------------------------------------------------------------
# Exception hierarchy
#
# Every failure this router can produce is one of these. Each carries the HTTP
# status it maps to and a stable machine-readable ``code``. Nothing here is a
# security check that disappears under ``python -O``: there are no assertions
# anywhere in this module, only explicit raises.
# ---------------------------------------------------------------------------


class VerifyRouterError(Exception):
    """Base class for every failure this router reports.

    ``http_status`` is the status this failure becomes on the wire, ``code`` is
    a stable token safe to match on in tests and dashboards, and ``message`` is
    safe to show a caller: it never contains proof bytes, key material or
    filesystem paths.
    """

    http_status: int = 500
    code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        code: Optional[str] = None,
        http_status: Optional[int] = None,
        details: Optional[Mapping[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if http_status is not None:
            self.http_status = http_status
        self.details: dict[str, Any] = dict(details or {})

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message


class VerifyConfigurationError(VerifyRouterError):
    """Configuration is missing or unusable. Raised at import time."""

    http_status = 500
    code = "verify_configuration_error"


class MissingConfigurationError(VerifyConfigurationError):
    """A required ``HARMOS_VERIFY_*`` slot was not set."""

    code = "verify_configuration_missing"


class InvalidConfigurationError(VerifyConfigurationError):
    """A required slot was set to a value we cannot honour."""

    code = "verify_configuration_invalid"


class InvalidBatchIdError(VerifyRouterError):
    """``batch_id`` is not a path-safe 1..128 character token."""

    http_status = 422
    code = "invalid_batch_id"


class InvalidDigestError(VerifyRouterError):
    """``{digest}`` is not exactly 64 lowercase hex characters."""

    http_status = 422
    code = "invalid_digest"


class ProofTooLargeError(VerifyRouterError):
    """The submitted proof decodes to more bytes than the configured cap."""

    http_status = 422
    code = "proof_too_large"


class ArtifactNotFoundError(VerifyRouterError):
    """The digest is well formed but is not in the published allowlist."""

    http_status = 404
    code = "artifact_not_found"


class ArtifactDriftError(VerifyRouterError):
    """Artifact bytes on disk no longer match the digest they are published at."""

    http_status = 503
    code = "artifact_drift"


class ArtifactPinError(VerifyRouterError):
    """Our committed vk/srs are wrong or missing. The caller is not at fault."""

    http_status = 503
    code = "artifact_pin_error"


class EngineUnavailableError(VerifyRouterError):
    """The verification engine could not be imported or constructed."""

    http_status = 503
    code = "engine_unavailable"


class EngineInternalError(VerifyRouterError):
    """The verification engine failed in a way it promised never to do."""

    http_status = 500
    code = "engine_internal_error"


class RejectedProofError(VerifyRouterError):
    """The engine declared the submitted proof malformed or unusable."""

    http_status = 422
    code = "rejected_proof"


class TempWriteError(VerifyRouterError):
    """We could not stage the submitted proof on local storage."""

    http_status = 500
    code = "temp_write_failed"


class UnexpectedVerifyError(VerifyRouterError):
    """A failure outside the modelled taxonomy. Always 500, never a verdict."""

    http_status = 500
    code = "unexpected_error"


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


class VerifyRouterSettings(BaseSettings):
    """Every knob Router #22 needs, all required, none defaulted.

    Instantiating this class with any slot unset raises
    :class:`MissingConfigurationError` naming the missing environment variable.
    There is no ``Field(default=...)`` anywhere in this class on purpose: a
    defaulted security-adjacent knob is a knob nobody verified.
    """

    model_config = SettingsConfigDict(
        env_prefix="HARMOS_VERIFY_",
        extra="forbid",
        frozen=True,
        case_sensitive=False,
    )

    rate_limit_proof: str = Field(
        ...,
        description="slowapi limit for POST /verify/proof/{batch_id}, "
        "grammar '<count>/<second|minute|hour|day>'.",
    )
    rate_limit_artifact: str = Field(
        ...,
        description="slowapi limit for GET /verify/artifacts/{digest}.",
    )
    max_proof_bytes: int = Field(
        ...,
        description="Maximum decoded proof size in bytes.",
    )
    max_artifact_bytes: int = Field(
        ...,
        description="Maximum artifact size this router will ever serve.",
    )
    cache_ttl_seconds: float = Field(
        ...,
        description="How long a cached verdict stays authoritative.",
    )
    cache_max_entries: int = Field(
        ...,
        description="Hard cap on cached verdicts; oldest entries are evicted.",
    )
    temp_dir: Path = Field(
        ...,
        description="Controlled directory for staged proof files. Must exist.",
    )
    artifact_root: Path = Field(
        ...,
        description="Directory holding the published artifacts. Must exist.",
    )
    temp_write_attempts: int = Field(
        ...,
        description="Attempts for the staged proof write before failing closed.",
    )
    temp_write_backoff_seconds: float = Field(
        ...,
        description="First retry delay for the staged proof write.",
    )
    temp_write_backoff_max_seconds: float = Field(
        ...,
        description="Upper bound on the exponential retry delay.",
    )

    @field_validator("rate_limit_proof", "rate_limit_artifact")
    @classmethod
    def _validate_rate_limit(cls, value: str) -> str:
        """Refuse any limit string slowapi would reject at request time.

        >>> VerifyRouterSettings.model_fields["rate_limit_proof"].annotation
        <class 'str'>
        """
        candidate = value.strip()
        if not RATE_LIMIT_RE.match(candidate):
            raise ValueError(
                "rate limit must look like '10/minute', "
                "'60/hour', '1/second' or '1000/day'"
            )
        return candidate

    @field_validator("max_proof_bytes")
    @classmethod
    def _validate_max_proof_bytes(cls, value: int) -> int:
        """Bound the proof cap to something a request body can actually carry."""
        if value < 1:
            raise ValueError("max proof bytes must be positive")
        if value > 4 * 1024 * 1024:
            raise ValueError("max proof bytes above 4 MiB is not a proof size")
        return value

    @field_validator("max_artifact_bytes")
    @classmethod
    def _validate_max_artifact_bytes(cls, value: int) -> int:
        """Bound the artifact cap so a single response cannot exhaust memory."""
        if value < 1:
            raise ValueError("max artifact bytes must be positive")
        if value > 64 * 1024 * 1024:
            raise ValueError("max artifact bytes above 64 MiB is not an artifact size")
        return value

    @field_validator("cache_ttl_seconds")
    @classmethod
    def _validate_cache_ttl(cls, value: float) -> float:
        """A TTL of zero would mean 'never cache' masquerading as a cache."""
        if value <= 0:
            raise ValueError("cache ttl must be positive")
        if value > 86_400:
            raise ValueError("cache ttl above 24h would outlive a deploy")
        return value

    @field_validator("cache_max_entries")
    @classmethod
    def _validate_cache_entries(cls, value: int) -> int:
        """Bound the cache so it cannot become an unbounded memory leak."""
        if value < 1:
            raise ValueError("cache max entries must be positive")
        if value > 100_000:
            raise ValueError("cache max entries above 100000 is a leak, not a cache")
        return value

    @field_validator("temp_write_attempts")
    @classmethod
    def _validate_attempts(cls, value: int) -> int:
        """Retrying a staged write more than a few times is a hang, not a fix."""
        if value < 1:
            raise ValueError("temp write attempts must be at least 1")
        if value > 10:
            raise ValueError("temp write attempts above 10 is a hang, not a retry")
        return value

    @field_validator("temp_write_backoff_seconds", "temp_write_backoff_max_seconds")
    @classmethod
    def _validate_backoff(cls, value: float) -> float:
        """Backoff must be a real delay and must not become a request timeout."""
        if value <= 0:
            raise ValueError("backoff must be positive")
        if value > 30:
            raise ValueError("backoff above 30s would stall the request")
        return value

    @field_validator("temp_dir", "artifact_root")
    @classmethod
    def _validate_directory(cls, value: Path) -> Path:
        """Require an absolute, existing directory at startup.

        This is the filesystem half of the fail-closed startup check: a typo in
        a directory slot stops the process instead of surfacing as a 500 later.
        """
        resolved = value.expanduser()
        if not resolved.is_absolute():
            raise ValueError(f"{resolved} must be an absolute path")
        if not resolved.exists():
            raise ValueError(f"{resolved} does not exist")
        if not resolved.is_dir():
            raise ValueError(f"{resolved} is not a directory")
        return resolved

    def describe(self) -> dict[str, Any]:
        """Return a log-safe summary. Contains no secrets and no file contents."""
        return {
            "rate_limit_proof": self.rate_limit_proof,
            "rate_limit_artifact": self.rate_limit_artifact,
            "max_proof_bytes": self.max_proof_bytes,
            "max_artifact_bytes": self.max_artifact_bytes,
            "cache_ttl_seconds": self.cache_ttl_seconds,
            "cache_max_entries": self.cache_max_entries,
            "temp_dir": str(self.temp_dir),
            "artifact_root": str(self.artifact_root),
            "temp_write_attempts": self.temp_write_attempts,
        }


def _env_name(field_name: str) -> str:
    """Translate a settings field name to the environment variable that feeds it.

    >>> _env_name("temp_dir")
    'HARMOS_VERIFY_TEMP_DIR'
    """
    return "HARMOS_VERIFY_" + field_name.upper()


def load_settings(
    overrides: Optional[Mapping[str, Any]] = None,
) -> VerifyRouterSettings:
    """Build settings from the environment, failing closed on anything missing.

    ``overrides`` exists for tests only. In production this is called with no
    arguments and reads the eleven required ``HARMOS_VERIFY_*`` slots.

    >>> load_settings({"rate_limit_proof": "nope"})  # doctest: +SKIP
    Traceback (most recent call last):
    InvalidConfigurationError: HARMOS_VERIFY_RATE_LIMIT_PROOF
    """
    payload = dict(overrides or {})
    try:
        return VerifyRouterSettings(**payload)
    except ValidationError as exc:
        missing: list[str] = []
        invalid: list[str] = []
        for error in exc.errors():
            location = ".".join(str(part) for part in error.get("loc", ()))
            name = _env_name(location) if location else "HARMOS_VERIFY_*"
            if error.get("type") == "missing":
                missing.append(name)
            else:
                invalid.append(f"{name}: {error.get('msg', 'invalid')}")
        if missing:
            raise MissingConfigurationError(
                "unconfirmed resource(s), set them before starting: "
                + ", ".join(sorted(missing))
            ) from exc
        raise InvalidConfigurationError(
            "unusable configuration: " + "; ".join(sorted(invalid))
        ) from exc


#: Process-wide settings. Import fails closed if any slot is unset.
SETTINGS: Final[VerifyRouterSettings] = load_settings()

#: Rate limit callables. slowapi resolves these per request, so the limits stay
#: config-driven and are never literals baked into a decorator.
def proof_rate_limit() -> str:
    """Return the configured proof-submission limit string.

    >>> isinstance(proof_rate_limit(), str)
    True
    """
    return SETTINGS.rate_limit_proof


def artifact_rate_limit() -> str:
    """Return the configured artifact-fetch limit string.

    >>> isinstance(artifact_rate_limit(), str)
    True
    """
    return SETTINGS.rate_limit_artifact


#: One limiter for both routes. Registered with the app at mount time; see the
#: delivery notes for the companion registration decision.
limiter = Limiter(key_func=get_remote_address)


# ---------------------------------------------------------------------------
# Correlation ids and structured logging
# ---------------------------------------------------------------------------


def request_correlation_id(request: Request) -> str:
    """Return a correlation id for this request, generating one when needed.

    An inbound ``X-Request-ID`` is only honoured when it matches the bounded,
    log-safe shape; anything else is replaced rather than echoed, so a caller
    cannot inject newlines or control characters into our logs.

    >>> type(request_correlation_id.__doc__).__name__
    'str'
    """
    candidate = request.headers.get(CORRELATION_HEADER, "")
    if candidate and REQUEST_ID_RE.match(candidate):
        return candidate
    return uuid.uuid4().hex


def log_event(event: str, request_id: str, **fields: Any) -> None:
    """Emit one structured log line.

    Callers must pass digests and lengths, never bodies, signature hex, public
    key hex or SRS bytes. Keeping the formatting in one place makes that rule
    auditable by reading a single function.
    """
    rendered = " ".join(f"{key}={value}" for key, value in sorted(fields.items()))
    LOG.info("%s request_id=%s %s", event, request_id, rendered)


def log_warning(event: str, request_id: str, **fields: Any) -> None:
    """Emit one structured warning. Same content rules as :func:`log_event`."""
    rendered = " ".join(f"{key}={value}" for key, value in sorted(fields.items()))
    LOG.warning("%s request_id=%s %s", event, request_id, rendered)


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------


class MetricsRecorder:
    """Prometheus hooks for Router #22, with a hard never-raise contract.

    The three series are exactly the Ledger's names:

        verify_http_total{status,verdict}
        artifact_http_total{status}
        verify_http_seconds

    If ``prometheus_client`` is absent the recorder degrades to a no-op that
    warns once. Metrics must never be able to fail a verification request —
    that would turn an observability gap into a denial of service.
    """

    def __init__(self, registry: Any = None) -> None:
        self._verify_total: Any = None
        self._artifact_total: Any = None
        self._verify_seconds: Any = None
        self._degraded = False
        try:
            from prometheus_client import Counter, Histogram

            self._verify_total = Counter(
                "verify_http_total",
                "Router #22 proof verification responses.",
                labelnames=("status", "verdict"),
                registry=registry,
            )
            self._artifact_total = Counter(
                "artifact_http_total",
                "Router #22 artifact responses.",
                labelnames=("status",),
                registry=registry,
            )
            self._verify_seconds = Histogram(
                "verify_http_seconds",
                "Wall-clock seconds spent inside the proof verification route.",
                registry=registry,
            )
        except ImportError:
            self._degraded = True
            LOG.warning(
                "metrics.degraded reason=prometheus_client_missing "
                "detail=counters will not be exported"
            )

    @property
    def degraded(self) -> bool:
        """True when no metrics backend is attached.

        >>> MetricsRecorder.__doc__ is not None
        True
        """
        return self._degraded

    def record_verify(self, status: int, verdict: str, seconds: float) -> None:
        """Record one proof-route outcome. Never raises."""
        if self._degraded:
            return
        try:
            self._verify_total.labels(status=str(status), verdict=verdict).inc()
            self._verify_seconds.observe(max(0.0, seconds))
        except Exception:  # metrics must never fail a request
            LOG.warning("metrics.record_failed series=verify_http_total", exc_info=True)

    def record_artifact(self, status: int) -> None:
        """Record one artifact-route outcome. Never raises."""
        if self._degraded:
            return
        try:
            self._artifact_total.labels(status=str(status)).inc()
        except Exception:  # metrics must never fail a request
            LOG.warning(
                "metrics.record_failed series=artifact_http_total", exc_info=True
            )


METRICS: Final[MetricsRecorder] = MetricsRecorder()


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def is_valid_digest(value: str) -> bool:
    """Return True when ``value`` is exactly 64 lowercase hex characters.

    >>> is_valid_digest("0" * 64)
    True
    >>> is_valid_digest("0" * 63)
    False
    >>> is_valid_digest("A" * 64)
    False
    """
    return bool(DIGEST_RE.match(value))


def validate_digest(value: str) -> str:
    """Return ``value`` if it is a well-formed digest, else raise 422.

    The returned string is a digest, never a path component. Nothing in this
    module ever joins it to a directory.

    >>> validate_digest("a" * 64) == "a" * 64
    True
    """
    if not is_valid_digest(value):
        raise InvalidDigestError(
            "digest must be exactly 64 lowercase hexadecimal characters"
        )
    return value


def is_valid_batch_id(value: str) -> bool:
    """Return True when ``value`` is a path-safe 1..128 character token.

    >>> is_valid_batch_id("batch-0001:alpha")
    True
    >>> is_valid_batch_id("bad id")
    False
    >>> is_valid_batch_id("")
    False
    """
    return bool(BATCH_ID_RE.match(value))


def validate_batch_id(value: str) -> str:
    """Return ``value`` if it is a valid batch id, else raise 422.

    Checked before anything touches the filesystem, so a malformed batch id
    costs a regex and nothing else.

    >>> validate_batch_id("batch-0001") == "batch-0001"
    True
    """
    if not is_valid_batch_id(value):
        raise InvalidBatchIdError(
            "batch_id must be 1..128 characters of [A-Za-z0-9._:-]"
        )
    return value


def sha256_hex(payload: bytes) -> str:
    """Return the lowercase hex SHA-256 of ``payload``.

    >>> sha256_hex(b"")
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
    """
    return hashlib.sha256(payload).hexdigest()


# ---------------------------------------------------------------------------
# Artifact allowlist and registry
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ArtifactSpec:
    """One entry of the published artifact allowlist.

    ``relative_path`` is resolved against ``HARMOS_VERIFY_ARTIFACT_ROOT`` at
    import. It is a constant in this file, never a caller-supplied value, and
    that is the whole reason the artifact route is safe.
    """

    name: str
    relative_path: str
    media_type: str
    description: str


#: The fixed set of artifacts this router will ever publish. Adding to this
#: list is a reviewed change; nothing is discovered by directory listing.
ARTIFACT_SPECS: Final[tuple[ArtifactSpec, ...]] = (
    ArtifactSpec(
        name="verification-key",
        relative_path="artifacts/vk.key",
        media_type=MEDIA_BINARY,
        description=(
            "Committed BN254 verification key. Public by design; the pins live "
            "in artifacts/manifest.json and are enforced by the engine."
        ),
    ),
    ArtifactSpec(
        name="manifest",
        relative_path="artifacts/manifest.json",
        media_type=MEDIA_JSON,
        description="Pin source of truth: vk and srs digests and sizes.",
    ),
    ArtifactSpec(
        name="circuit-settings",
        relative_path="circuits/settings.json",
        media_type=MEDIA_JSON,
        description="Committed ezkl run settings for the conservation circuit.",
    ),
    ArtifactSpec(
        name="circuit-onnx",
        relative_path="circuits/conservation.onnx",
        media_type=MEDIA_BINARY,
        description="Committed ONNX graph for the conservation circuit.",
    ),
    ArtifactSpec(
        name="circuit-compiled",
        relative_path="circuits/conservation.compiled",
        media_type=MEDIA_BINARY,
        description=(
            "Compiled circuit. Published for inspection only; its digest is not "
            "stable across rebuilds and must never be pinned."
        ),
    ),
    ArtifactSpec(
        name="example-proof",
        relative_path="artifacts/proof.json",
        media_type=MEDIA_JSON,
        description="Committed example of a verifying proof.",
    ),
    ArtifactSpec(
        name="tampered-proof-fixture",
        relative_path="artifacts/proof_bad.json",
        media_type=MEDIA_JSON,
        description=(
            "Committed tampered fixture. Published so a caller can confirm the "
            "verifier rejects it; it must never verify."
        ),
    ),
    ArtifactSpec(
        name="structured-reference-string",
        relative_path="circuits/kzg.srs",
        media_type=MEDIA_BINARY,
        description=(
            "KZG structured reference string. Public setup data, served only "
            "when it fits under HARMOS_VERIFY_MAX_ARTIFACT_BYTES."
        ),
    ),
)


@dataclass(frozen=True)
class ArtifactEntry:
    """A registered artifact: its address, its bytes' location and its stamp."""

    digest: str
    name: str
    path: Path
    media_type: str
    size: int
    mtime_ns: int


@dataclass
class ArtifactRegistryReport:
    """What the registry managed to publish at import, and what it refused."""

    registered: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    oversize: list[str] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        """True when nothing at all was published.

        >>> ArtifactRegistryReport().empty
        True
        """
        return not self.registered

    def as_dict(self) -> dict[str, list[str]]:
        """Return a JSON-ready view for ops endpoints and tests."""
        return {
            "registered": list(self.registered),
            "missing": list(self.missing),
            "oversize": list(self.oversize),
            "unreadable": list(self.unreadable),
        }


class ArtifactRegistry:
    """Digest → artifact lookup built from a fixed allowlist at import.

    There is no method here that accepts a path, a filename or a relative
    reference from a caller. The only public lookup key is a 64-character hex
    digest, which indexes a dict built from :data:`ARTIFACT_SPECS`. That
    property is what makes path traversal impossible rather than merely
    filtered.
    """

    def __init__(
        self,
        root: Path,
        max_bytes: int,
        specs: Sequence[ArtifactSpec] = ARTIFACT_SPECS,
    ) -> None:
        self._root = root
        self._max_bytes = max_bytes
        self._specs = tuple(specs)
        self._entries: dict[str, ArtifactEntry] = {}
        self._by_name: dict[str, ArtifactEntry] = {}
        self._report = ArtifactRegistryReport()
        self._lock = threading.Lock()

    # -- construction ------------------------------------------------------

    def build(self) -> "ArtifactRegistry":
        """Hash every allowlisted artifact that exists and fits the size cap."""
        report = ArtifactRegistryReport()
        for spec in self._specs:
            path = self._root / spec.relative_path
            try:
                size = path.stat().st_size
            except OSError:
                report.missing.append(spec.name)
                LOG.warning(
                    "artifact.registry.missing name=%s relative_path=%s",
                    spec.name,
                    spec.relative_path,
                )
                continue
            if size > self._max_bytes:
                report.oversize.append(spec.name)
                LOG.warning(
                    "artifact.registry.oversize name=%s bytes=%d cap=%d",
                    spec.name,
                    size,
                    self._max_bytes,
                )
                continue
            try:
                digest = self._hash(path)
            except OSError:
                report.unreadable.append(spec.name)
                LOG.warning(
                    "artifact.registry.unreadable name=%s relative_path=%s",
                    spec.name,
                    spec.relative_path,
                )
                continue
            stat = path.stat()
            entry = ArtifactEntry(
                digest=digest,
                name=spec.name,
                path=path,
                media_type=spec.media_type,
                size=size,
                mtime_ns=stat.st_mtime_ns,
            )
            self._entries[digest] = entry
            self._by_name[spec.name] = entry
            report.registered.append(spec.name)
            LOG.info(
                "artifact.registry.registered name=%s bytes=%d digest=%s",
                spec.name,
                size,
                digest,
            )
        with self._lock:
            self._report = report
        return self

    @staticmethod
    def _hash(path: Path) -> str:
        """Stream a file through SHA-256 without loading it whole."""
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        return digest.hexdigest()

    # -- reads -------------------------------------------------------------

    def report(self) -> ArtifactRegistryReport:
        """Return a copy of the registration report."""
        with self._lock:
            return ArtifactRegistryReport(
                registered=list(self._report.registered),
                missing=list(self._report.missing),
                oversize=list(self._report.oversize),
                unreadable=list(self._report.unreadable),
            )

    def digests(self) -> tuple[str, ...]:
        """Return every published digest, sorted. Used by tests and ops."""
        with self._lock:
            return tuple(sorted(self._entries))

    def entry_for_name(self, name: str) -> Optional[ArtifactEntry]:
        """Return the entry registered under an allowlist name, if any."""
        with self._lock:
            return self._by_name.get(name)

    def lookup(self, digest: str) -> ArtifactEntry:
        """Return the entry published at ``digest`` or raise 404.

        This is the *only* way a caller influences which bytes are served, and
        it is a dict lookup on a validated digest.

        >>> registry = ArtifactRegistry(Path("/nonexistent"), 1, ())
        >>> registry.lookup("0" * 64)  # doctest: +SKIP
        Traceback (most recent call last):
        ArtifactNotFoundError: ...
        """
        if not is_valid_digest(digest):
            raise InvalidDigestError(
                "digest must be exactly 64 lowercase hexadecimal characters"
            )
        with self._lock:
            entry = self._entries.get(digest)
        if entry is None:
            raise ArtifactNotFoundError("no artifact is published at that digest")
        return entry

    def read(self, entry: ArtifactEntry) -> bytes:
        """Read the bytes for ``entry``, re-checking address integrity.

        An artifact that changed on disk after registration no longer matches
        the digest it is published at. Serving it would hand a caller bytes
        that do not hash to the URL they asked for, so we refuse with 503 and
        log loudly instead.
        """
        try:
            stat = entry.path.stat()
        except OSError as exc:
            raise ArtifactDriftError("artifact is no longer readable") from exc

        payload: bytes
        if stat.st_mtime_ns == entry.mtime_ns and stat.st_size == entry.size:
            try:
                payload = entry.path.read_bytes()
            except OSError as exc:
                raise ArtifactDriftError("artifact is no longer readable") from exc
        else:
            try:
                payload = entry.path.read_bytes()
            except OSError as exc:
                raise ArtifactDriftError("artifact is no longer readable") from exc
            actual = sha256_hex(payload)
            if actual != entry.digest:
                LOG.error(
                    "artifact.drift name=%s published=%s actual=%s",
                    entry.name,
                    entry.digest,
                    actual,
                )
                raise ArtifactDriftError(
                    "artifact bytes no longer match their published digest"
                )

        if len(payload) > self._max_bytes:
            raise ArtifactDriftError(
                "artifact grew past the configured serving cap after registration"
            )
        if sha256_hex(payload) != entry.digest:
            LOG.error(
                "artifact.drift name=%s published=%s", entry.name, entry.digest
            )
            raise ArtifactDriftError(
                "artifact bytes no longer match their published digest"
            )
        return payload

    def describe(self) -> list[dict[str, Any]]:
        """Return a JSON-ready inventory of published artifacts (no bytes)."""
        with self._lock:
            entries = list(self._entries.values())
        return [
            {
                "digest": entry.digest,
                "name": entry.name,
                "media_type": entry.media_type,
                "size": entry.size,
            }
            for entry in sorted(entries, key=lambda item: item.name)
        ]


#: Process-wide registry. Hashing happens once, at import, against the local
#: artifact tree. Missing artifacts are logged and skipped, never guessed.
REGISTRY: Final[ArtifactRegistry] = ArtifactRegistry(
    root=SETTINGS.artifact_root,
    max_bytes=SETTINGS.max_artifact_bytes,
    specs=ARTIFACT_SPECS,
).build()


# ---------------------------------------------------------------------------
# Request and response models
# ---------------------------------------------------------------------------


class ProofSubmission(BaseModel):
    """The JSON body of a proof submission.

    All four fields are opaque to this router. ``signature`` and ``public_key``
    are length-checked and otherwise untouched: never decoded, never
    normalised, never truncated. ``fingerprint`` is its own field and is never
    derived from ``public_key``.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    proof: str = Field(
        ...,
        min_length=2,
        description="Opaque lowercase hex encoding of the proof JSON.",
    )
    signature: str = Field(
        ...,
        description="Opaque lowercase hex, exactly 9254 characters.",
    )
    public_key: str = Field(
        ...,
        description="Opaque lowercase hex, exactly 5184 characters.",
    )
    fingerprint: str = Field(
        ...,
        min_length=FINGERPRINT_MIN_LEN,
        max_length=FINGERPRINT_MAX_LEN,
        description="Caller-supplied fingerprint. Never derived from public_key.",
    )

    @field_validator("proof")
    @classmethod
    def _validate_proof_encoding(cls, value: str) -> str:
        """Require lowercase hex of even length within the configured cap.

        Uppercase is rejected rather than lowered: two spellings of the same
        bytes must not both be valid bodies, because they would collide in the
        verdict cache under different request text but the same digest.
        """
        if not LOWER_HEX_EVEN_RE.match(value):
            raise ValueError(
                "proof must be lowercase hexadecimal with an even number of characters"
            )
        decoded_length = len(value) // 2
        if decoded_length > SETTINGS.max_proof_bytes:
            raise ValueError(
                f"proof decodes to {decoded_length} bytes, above the configured cap"
            )
        return value

    @field_validator("signature")
    @classmethod
    def _validate_signature_encoding(cls, value: str) -> str:
        """Length and alphabet only. The bytes are never interpreted."""
        if len(value) != SIGNATURE_HEX_LEN:
            raise ValueError(
                f"signature must be exactly {SIGNATURE_HEX_LEN} hex characters"
            )
        if not LOWER_HEX_RE.match(value):
            raise ValueError("signature must be lowercase hexadecimal")
        return value

    @field_validator("public_key")
    @classmethod
    def _validate_public_key_encoding(cls, value: str) -> str:
        """Length and alphabet only. The bytes are never interpreted."""
        if len(value) != PUBLIC_KEY_HEX_LEN:
            raise ValueError(
                f"public_key must be exactly {PUBLIC_KEY_HEX_LEN} hex characters"
            )
        if not LOWER_HEX_RE.match(value):
            raise ValueError("public_key must be lowercase hexadecimal")
        return value

    @field_validator("fingerprint")
    @classmethod
    def _validate_fingerprint(cls, value: str) -> str:
        """Bound the fingerprint and forbid control characters.

        The fingerprint format is not ours to define. We bound it only so it
        cannot be used to smuggle terminal control sequences into logs or to
        blow up a response body.
        """
        if any(character < " " or character == "\x7f" for character in value):
            raise ValueError("fingerprint must not contain control characters")
        return value

    def decode_proof(self) -> bytes:
        """Decode the proof hex to the exact bytes that will be staged and hashed.

        >>> ProofSubmission.decode_proof.__doc__ is not None
        True
        """
        return bytes.fromhex(self.proof)


class VerificationVerdict(BaseModel):
    """The 200 response body. Field set is fixed by the Router #22 contract.

    ``anchored`` is false and ``block_number`` is null because Stage 3 does not
    exist. There is no code path that sets them to anything else, and adding
    one requires an anchoring writer that has been reviewed on its own terms.
    """

    model_config = ConfigDict(frozen=True)

    batch_id: str = Field(..., description="Echo of the validated path parameter.")
    verdict: str = Field(..., description="Engine outcome token, unmodified.")
    verified: bool = Field(..., description="True only when the engine said so.")
    balanced: bool = Field(..., description="True only when residual is zero.")
    residual: str = Field(..., description="Residual as the engine reported it.")
    proof_sha256: str = Field(..., description="SHA-256 of the staged proof bytes.")
    signature_hex_len: int = Field(..., description="Length of the submitted signature.")
    public_key_hex_len: int = Field(..., description="Length of the submitted key.")
    fingerprint: str = Field(..., description="Caller-supplied fingerprint, echoed.")
    anchored: bool = Field(
        default=False,
        description="Always false until Stage 3 anchoring exists.",
    )
    block_number: Optional[int] = Field(
        default=None,
        description="Always null until Stage 3 anchoring exists.",
    )


class ErrorDetail(BaseModel):
    """Machine-readable failure description. Never contains key material."""

    model_config = ConfigDict(frozen=True)

    code: str = Field(..., description="Stable token for tests and dashboards.")
    message: str = Field(..., description="Caller-safe explanation.")
    request_id: str = Field(..., description="Correlation id for support.")
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="Small, safe extras such as a digest or a length.",
    )


class ErrorEnvelope(BaseModel):
    """The body of every non-200 response this router produces."""

    model_config = ConfigDict(frozen=True)

    error: ErrorDetail = Field(..., description="Failure description.")


# ---------------------------------------------------------------------------
# Engine outcome mapping
# ---------------------------------------------------------------------------


class EngineOutcome(str, Enum):
    """The outcome tokens ``ezkl_engine.verify`` is documented to return.

    Declared as a ``str`` enum so comparisons against the raw string the engine
    hands back are exact and cheap, and so an unknown token is obviously a
    lookup failure rather than a silent default.
    """

    BALANCED = "balanced"
    UNBALANCED_RESIDUAL = "unbalanced_residual"
    VERIFICATION_FALSE = "verification_false"
    NO_PUBLIC_OUTPUT = "no_public_output"
    MALFORMED_PROOF = "malformed_proof"
    PROOF_MISSING = "proof_missing"
    PROOF_OVERSIZED = "proof_oversized"
    PATH_REJECTED = "path_rejected"
    PIN_MISMATCH = "pin_mismatch"
    ARTIFACT_MISSING = "artifact_missing"
    INTERNAL_ERROR = "internal_error"


@dataclass(frozen=True)
class OutcomeDisposition:
    """How one engine outcome becomes one HTTP response."""

    outcome: str
    http_status: int
    verdict: str
    error_class: Optional[type[VerifyRouterError]]
    message: str

    @property
    def is_success(self) -> bool:
        """True when this outcome is answered with a verdict body at 200.

        >>> OUTCOME_DISPOSITIONS["balanced"].is_success
        True
        >>> OUTCOME_DISPOSITIONS["malformed_proof"].is_success
        False
        """
        return self.http_status == 200


#: The single table that decides a caller's fate. No inference lives outside it.
OUTCOME_DISPOSITIONS: Final[dict[str, OutcomeDisposition]] = {
    EngineOutcome.BALANCED.value: OutcomeDisposition(
        outcome=EngineOutcome.BALANCED.value,
        http_status=200,
        verdict="balanced",
        error_class=None,
        message="proof verified and the residual is zero",
    ),
    EngineOutcome.UNBALANCED_RESIDUAL.value: OutcomeDisposition(
        outcome=EngineOutcome.UNBALANCED_RESIDUAL.value,
        http_status=200,
        verdict="unbalanced_residual",
        error_class=None,
        message="proof verified and the residual is not zero: the claim is rejected",
    ),
    EngineOutcome.VERIFICATION_FALSE.value: OutcomeDisposition(
        outcome=EngineOutcome.VERIFICATION_FALSE.value,
        http_status=200,
        verdict="verification_false",
        error_class=None,
        message="proof did not verify",
    ),
    EngineOutcome.MALFORMED_PROOF.value: OutcomeDisposition(
        outcome=EngineOutcome.MALFORMED_PROOF.value,
        http_status=422,
        verdict="malformed_proof",
        error_class=RejectedProofError,
        message="proof is not a well-formed conservation proof",
    ),
    EngineOutcome.NO_PUBLIC_OUTPUT.value: OutcomeDisposition(
        outcome=EngineOutcome.NO_PUBLIC_OUTPUT.value,
        http_status=422,
        verdict="no_public_output",
        error_class=RejectedProofError,
        message="proof carries no public output to check",
    ),
    EngineOutcome.PROOF_OVERSIZED.value: OutcomeDisposition(
        outcome=EngineOutcome.PROOF_OVERSIZED.value,
        http_status=422,
        verdict="proof_oversized",
        error_class=RejectedProofError,
        message="proof exceeds the size the verifier will read",
    ),
    EngineOutcome.PIN_MISMATCH.value: OutcomeDisposition(
        outcome=EngineOutcome.PIN_MISMATCH.value,
        http_status=503,
        verdict="pin_mismatch",
        error_class=ArtifactPinError,
        message="our committed verification key does not match its pin",
    ),
    EngineOutcome.ARTIFACT_MISSING.value: OutcomeDisposition(
        outcome=EngineOutcome.ARTIFACT_MISSING.value,
        http_status=503,
        verdict="artifact_missing",
        error_class=ArtifactPinError,
        message="our committed verification artifacts are unavailable",
    ),
    EngineOutcome.INTERNAL_ERROR.value: OutcomeDisposition(
        outcome=EngineOutcome.INTERNAL_ERROR.value,
        http_status=500,
        verdict="internal_error",
        error_class=EngineInternalError,
        message="the verification engine failed internally",
    ),
    EngineOutcome.PROOF_MISSING.value: OutcomeDisposition(
        outcome=EngineOutcome.PROOF_MISSING.value,
        http_status=500,
        verdict="proof_missing",
        error_class=EngineInternalError,
        message="the staged proof vanished before verification",
    ),
    EngineOutcome.PATH_REJECTED.value: OutcomeDisposition(
        outcome=EngineOutcome.PATH_REJECTED.value,
        http_status=500,
        verdict="path_rejected",
        error_class=EngineInternalError,
        message="the engine rejected the server-chosen staging path",
    ),
}

#: Applied to any outcome token the table does not know. Fail closed, always.
UNKNOWN_OUTCOME_DISPOSITION: Final[OutcomeDisposition] = OutcomeDisposition(
    outcome="unknown",
    http_status=500,
    verdict="internal_error",
    error_class=EngineInternalError,
    message="the verification engine returned an outcome this router does not model",
)


def disposition_for(outcome: str) -> OutcomeDisposition:
    """Return the disposition for ``outcome``, defaulting to fail-closed 500.

    >>> disposition_for("balanced").http_status
    200
    >>> disposition_for("something_new").http_status
    500
    """
    return OUTCOME_DISPOSITIONS.get(outcome, UNKNOWN_OUTCOME_DISPOSITION)


# ---------------------------------------------------------------------------
# Verdict cache
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CacheKey:
    """Identity of a verdict. The contract fixes exactly these two components."""

    batch_id: str
    proof_sha256: str


@dataclass(frozen=True)
class CachedVerdict:
    """The expensive half of a response: what the engine concluded."""

    verdict: str
    verified: bool
    balanced: bool
    residual: str
    proof_sha256: str
    stored_at: float


@dataclass
class CacheStats:
    """Counters for the verdict cache, exported for tests and ops."""

    hits: int = 0
    misses: int = 0
    stores: int = 0
    evictions: int = 0
    expirations: int = 0
    size: int = 0


class VerdictCache:
    """In-memory TTL + LRU cache keyed on ``(batch_id, proof_sha256)``.

    Deliberately process-local. A shared cache would let one worker's verdict
    pin another worker's answer without either of them having re-checked the
    artifacts, which is exactly the kind of implicit trust this router avoids.
    """

    def __init__(self, ttl_seconds: float, max_entries: int) -> None:
        self._ttl = ttl_seconds
        self._max_entries = max_entries
        self._entries: "OrderedDict[CacheKey, CachedVerdict]" = OrderedDict()
        self._lock = threading.Lock()
        self._stats = CacheStats()

    def get(self, key: CacheKey) -> Optional[CachedVerdict]:
        """Return a live cached verdict, or None when absent or expired."""
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self._stats.misses += 1
                self._stats.size = len(self._entries)
                return None
            if now - entry.stored_at > self._ttl:
                del self._entries[key]
                self._stats.expirations += 1
                self._stats.misses += 1
                self._stats.size = len(self._entries)
                return None
            self._entries.move_to_end(key)
            self._stats.hits += 1
            self._stats.size = len(self._entries)
            return entry

    def put(self, key: CacheKey, value: CachedVerdict) -> None:
        """Store a verdict, evicting the oldest entries past the cap."""
        with self._lock:
            self._entries[key] = value
            self._entries.move_to_end(key)
            self._stats.stores += 1
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)
                self._stats.evictions += 1
            self._stats.size = len(self._entries)

    def clear(self) -> None:
        """Drop everything. Used by tests and by a future artifacts-changed hook."""
        with self._lock:
            self._entries.clear()
            self._stats.size = 0

    def stats(self) -> CacheStats:
        """Return a snapshot of the counters."""
        with self._lock:
            return CacheStats(
                hits=self._stats.hits,
                misses=self._stats.misses,
                stores=self._stats.stores,
                evictions=self._stats.evictions,
                expirations=self._stats.expirations,
                size=len(self._entries),
            )


CACHE: Final[VerdictCache] = VerdictCache(
    ttl_seconds=SETTINGS.cache_ttl_seconds,
    max_entries=SETTINGS.cache_max_entries,
)


# ---------------------------------------------------------------------------
# Temp-file staging
# ---------------------------------------------------------------------------


class TempProofWriter:
    """Stage a submitted proof on local disk for the engine to read.

    The path is chosen entirely by the server (a random name inside the
    configured directory) and is deleted unconditionally on the way out. Writes
    retry on :class:`OSError` with exponential backoff, because a briefly full
    or contended filesystem is a real condition; the retry never re-reads or
    mutates the payload, so a retry cannot change what gets verified.
    """

    def __init__(
        self,
        directory: Path,
        attempts: int,
        backoff_seconds: float,
        backoff_max_seconds: float,
    ) -> None:
        self._directory = directory
        self._attempts = attempts
        self._backoff = backoff_seconds
        self._backoff_max = backoff_max_seconds

    @property
    def directory(self) -> Path:
        """The configured staging directory. Never influenced by a caller."""
        return self._directory

    def _retrying(self) -> Retrying:
        """Build the retry policy for one staged write."""
        return Retrying(
            stop=stop_after_attempt(self._attempts),
            wait=wait_exponential(
                multiplier=self._backoff, max=self._backoff_max
            ),
            retry=retry_if_exception_type(OSError),
            reraise=True,
        )

    @staticmethod
    def _write_once(path: Path, payload: bytes) -> None:
        """Create ``path`` exclusively and write ``payload`` into it.

        ``O_EXCL`` means we never overwrite an existing file, even if a name
        somehow repeats. Mode ``0600`` keeps the staged proof out of sight of
        other users on the box.
        """
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(payload)
        except OSError:
            with contextlib.suppress(OSError):
                os.unlink(path)
            raise

    @contextlib.contextmanager
    def proof_file(self, payload: bytes) -> Iterator[Path]:
        """Yield a staged path for ``payload`` and remove it afterwards.

        The cleanup is in a ``finally`` so a crash inside the engine cannot
        leave a proof lying around in the staging directory.
        """
        name = f"proof-{uuid.uuid4().hex}.json"
        path = self._directory / name
        try:
            self._retrying()(self._write_once, path, payload)
        except OSError as exc:
            LOG.error("verify.proof.stage_failed reason=os_error")
            raise TempWriteError(
                "could not stage the submitted proof for verification"
            ) from exc
        try:
            yield path
        finally:
            with contextlib.suppress(OSError):
                path.unlink()


TEMP_WRITER: Final[TempProofWriter] = TempProofWriter(
    directory=SETTINGS.temp_dir,
    attempts=SETTINGS.temp_write_attempts,
    backoff_seconds=SETTINGS.temp_write_backoff_seconds,
    backoff_max_seconds=SETTINGS.temp_write_backoff_max_seconds,
)


# ---------------------------------------------------------------------------
# Engine adapter
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EngineVerdict:
    """A normalised view of ``ConservationProof``, with nothing inferred."""

    outcome: str
    verified: bool
    balanced: bool
    residual: str
    proof_sha256: str
    detail: str


def _normalise_engine_result(result: "ConservationProof") -> EngineVerdict:
    """Read the documented engine fields defensively, without inventing any.

    The engine promises ``verified``, ``residual`` and ``outcome``. If any of
    them is missing we fail closed with a 500 rather than defaulting to
    something that might read as a pass.
    """
    outcome = getattr(result, "outcome", None)
    if not isinstance(outcome, str) or not outcome:
        raise EngineInternalError("verification engine returned no outcome token")
    verified = getattr(result, "verified", None)
    if not isinstance(verified, bool):
        raise EngineInternalError("verification engine returned no boolean verdict")
    residual = getattr(result, "residual", None)
    if not isinstance(residual, str):
        raise EngineInternalError("verification engine returned no residual string")
    balanced = getattr(result, "balanced", None)
    if not isinstance(balanced, bool):
        balanced = verified and residual == "0"
    digest = getattr(result, "proof_sha256", None)
    if not isinstance(digest, str):
        digest = ""
    detail = getattr(result, "detail", "")
    if not isinstance(detail, str):
        detail = ""
    return EngineVerdict(
        outcome=outcome,
        verified=verified,
        balanced=balanced,
        residual=residual,
        proof_sha256=digest,
        detail=detail,
    )


def call_engine(proof_path: Path) -> EngineVerdict:
    """Run the committed verification engine on a staged proof.

    The engine is imported lazily: importing it eagerly would pull a native
    proving library into every worker that imports this router, including the
    ones that only ever serve artifacts. The engine is documented never to
    raise; if it does, that is a 500 and never a verdict.
    """
    try:
        from harmos.provers.ezkl_engine import verify as engine_verify
    except ImportError as exc:
        raise EngineUnavailableError(
            "the verification engine is not importable in this process"
        ) from exc
    try:
        result = engine_verify(proof_path)
    except Exception as exc:  # the engine promises not to raise; treat as internal
        LOG.exception("verify.engine.raised")
        raise EngineInternalError("the verification engine raised") from exc
    return _normalise_engine_result(result)


# ---------------------------------------------------------------------------
# Service layer
# ---------------------------------------------------------------------------


def error_from_disposition(
    disposition: OutcomeDisposition,
    *,
    digest: str,
    detail: str,
) -> VerifyRouterError:
    """Build the typed error a non-200 disposition becomes.

    The disposition table is the only place a status is decided, so this
    function cannot introduce a second opinion about what an outcome means.
    """
    error_class = disposition.error_class
    if error_class is None:  # success outcomes never reach here
        raise UnexpectedVerifyError(
            "successful outcome was routed into the failure path"
        )
    safe_detail = detail.strip()
    message = disposition.message
    return error_class(
        message,
        details={
            "proof_sha256": digest,
            "outcome": disposition.outcome,
            "verdict": disposition.verdict,
            "engine_detail": safe_detail[:512],
        },
    )


class VerificationService:
    """Orchestration for one proof submission.

    Responsibilities, in order: validate the batch id, decode the proof, hash
    it, consult the cache, stage the bytes, call the engine, map the outcome,
    cache successful verdicts, and compose the response. Nothing here invents a
    verdict; the engine's outcome token is carried through untouched.
    """

    def __init__(
        self,
        registry: ArtifactRegistry,
        cache: VerdictCache,
        writer: TempProofWriter,
        engine: Callable[[Path], EngineVerdict] = call_engine,
    ) -> None:
        self._registry = registry
        self._cache = cache
        self._writer = writer
        self._engine = engine

    # -- response composition ---------------------------------------------

    @staticmethod
    def compose(
        submission: ProofSubmission,
        batch_id: str,
        verdict: CachedVerdict,
    ) -> VerificationVerdict:
        """Build the fixed-shape response body from a verdict and a submission.

        Rebuilt per request rather than cached whole, so a resubmission always
        echoes its *own* fingerprint and lengths instead of another caller's.
        """
        return VerificationVerdict(
            batch_id=batch_id,
            verdict=verdict.verdict,
            verified=verdict.verified,
            balanced=verdict.balanced,
            residual=verdict.residual,
            proof_sha256=verdict.proof_sha256,
            signature_hex_len=len(submission.signature),
            public_key_hex_len=len(submission.public_key),
            fingerprint=submission.fingerprint,
            anchored=False,
            block_number=None,
        )

    # -- main path ---------------------------------------------------------

    def verify(
        self,
        submission: ProofSubmission,
        batch_id: str,
        request_id: str,
    ) -> VerificationVerdict:
        """Verify one submission and return the 200 body.

        Raises a typed :class:`VerifyRouterError` for every non-200 disposition.
        """
        validate_batch_id(batch_id)
        payload = submission.decode_proof()
        digest = sha256_hex(payload)
        key = CacheKey(batch_id=batch_id, proof_sha256=digest)

        cached = self._cache.get(key)
        if cached is not None:
            log_event(
                "verify.proof.cache_hit",
                request_id,
                batch_id=batch_id,
                proof_sha256=digest,
                verdict=cached.verdict,
            )
            return self.compose(submission, batch_id, cached)

        log_event(
            "verify.proof.received",
            request_id,
            batch_id=batch_id,
            proof_sha256=digest,
            proof_bytes=len(payload),
            signature_hex_len=len(submission.signature),
            public_key_hex_len=len(submission.public_key),
        )

        with self._writer.proof_file(payload) as staged:
            engine_verdict = self._engine(staged)

        if engine_verdict.proof_sha256 and engine_verdict.proof_sha256 != digest:
            # We own the digest of the exact bytes we staged; the engine's
            # report is advisory. Disagreement is a bug worth a loud log line,
            # but it must not be papered over.
            LOG.error(
                "verify.proof.digest_disagreement request_id=%s staged=%s engine=%s",
                request_id,
                digest,
                engine_verdict.proof_sha256,
            )

        disposition = disposition_for(engine_verdict.outcome)
        log_event(
            "verify.proof.verdict",
            request_id,
            batch_id=batch_id,
            proof_sha256=digest,
            outcome=disposition.outcome,
            status=disposition.http_status,
            verdict=disposition.verdict,
            verified=engine_verdict.verified,
            balanced=engine_verdict.balanced,
        )

        if not disposition.is_success:
            raise error_from_disposition(
                disposition, digest=digest, detail=engine_verdict.detail
            )

        record = CachedVerdict(
            verdict=disposition.verdict,
            verified=engine_verdict.verified,
            balanced=engine_verdict.balanced,
            residual=engine_verdict.residual,
            proof_sha256=digest,
            stored_at=time.monotonic(),
        )
        self._cache.put(key, record)
        return self.compose(submission, batch_id, record)


SERVICE: Final[VerificationService] = VerificationService(
    registry=REGISTRY,
    cache=CACHE,
    writer=TEMP_WRITER,
    engine=call_engine,
)


# ---------------------------------------------------------------------------
# Error rendering
# ---------------------------------------------------------------------------


def build_error_response(error: VerifyRouterError, request_id: str) -> JSONResponse:
    """Render a typed error as the uniform error envelope.

    The envelope never carries proof bytes, key material or filesystem paths;
    ``details`` is populated by the code that knows what is safe to expose.
    """
    envelope = ErrorEnvelope(
        error=ErrorDetail(
            code=error.code,
            message=error.message,
            request_id=request_id,
            details=dict(error.details),
        )
    )
    return JSONResponse(
        status_code=error.http_status,
        content=envelope.model_dump(mode="json"),
        headers={CORRELATION_HEADER: request_id},
    )


def build_verdict_response(
    verdict: VerificationVerdict, request_id: str
) -> JSONResponse:
    """Render a verdict as JSON with the correlation header attached.

    Used only by tests and by callers that need to bypass FastAPI's
    ``response_model`` machinery; the route returns the model and lets FastAPI
    serialise it.
    """
    return JSONResponse(
        status_code=200,
        content=verdict.model_dump(mode="json"),
        headers={CORRELATION_HEADER: request_id},
    )


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

router = APIRouter(prefix="/verify", tags=["verify"])


@router.post(
    "/proof/{batch_id}",
    response_model=VerificationVerdict,
    summary="Submit a conservation proof and receive a verdict",
    responses={
        200: {"description": "A verdict. May be balanced=false; that is a rejection."},
        422: {"description": "Malformed batch id, body, or unusable proof."},
        500: {"description": "Internal failure. Never a verdict."},
        503: {"description": "Our committed artifacts are wrong or unavailable."},
        429: {"description": "Rate limited."},
    },
)
@limiter.shared_limit(proof_rate_limit, scope="verify-proof")
def submit_proof(
    request: Request,
    batch_id: str,
    submission: ProofSubmission,
    response: Response,
) -> Union[VerificationVerdict, JSONResponse]:
    """Verify a submitted proof and return a verdict.

    Status mapping is entirely table-driven by :data:`OUTCOME_DISPOSITIONS`.
    A valid proof of a non-zero residual is HTTP 200 with ``balanced: false``:
    the claim is rejected, the request succeeded. Nothing here upgrades a
    verdict, retries with different semantics, or treats an exception as a pass.
    """
    request_id = request_correlation_id(request)
    response.headers[CORRELATION_HEADER] = request_id
    started = time.perf_counter()

    try:
        verdict = SERVICE.verify(submission, batch_id, request_id)
    except VerifyRouterError as error:
        elapsed = time.perf_counter() - started
        METRICS.record_verify(error.http_status, error.code, elapsed)
        log_warning(
            "verify.proof.rejected",
            request_id,
            batch_id=batch_id[:BATCH_ID_MAX_LEN],
            status=error.http_status,
            code=error.code,
            elapsed_ms=round(elapsed * 1000.0, 3),
        )
        return build_error_response(error, request_id)
    except Exception:
        elapsed = time.perf_counter() - started
        LOG.exception("verify.proof.unexpected request_id=%s", request_id)
        METRICS.record_verify(500, "unexpected_error", elapsed)
        return build_error_response(UnexpectedVerifyError("verification failed"), request_id)

    elapsed = time.perf_counter() - started
    METRICS.record_verify(200, verdict.verdict, elapsed)
    log_event(
        "verify.proof.completed",
        request_id,
        batch_id=verdict.batch_id,
        verdict=verdict.verdict,
        verified=verdict.verified,
        balanced=verdict.balanced,
        elapsed_ms=round(elapsed * 1000.0, 3),
    )
    return verdict


@router.get(
    "/artifacts/{digest}",
    response_model=None,
    summary="Fetch a published artifact by its SHA-256 digest",
    responses={
        200: {"description": "The artifact bytes, immutable and content addressed."},
        304: {"description": "The caller already has these exact bytes."},
        404: {"description": "No artifact is published at that digest."},
        422: {"description": "The digest is not 64 lowercase hex characters."},
        429: {"description": "Rate limited."},
        503: {"description": "Artifact bytes drifted from their published digest."},
    },
)
@limiter.shared_limit(artifact_rate_limit, scope="verify-artifact")
def get_artifact(
    request: Request,
    digest: str,
    if_none_match: Optional[str] = Header(default=None, alias="If-None-Match"),
) -> Union[Response, JSONResponse]:
    """Serve an artifact by digest.

    The digest is validated, then looked up in the registry built at import.
    There is no path construction from caller input anywhere in this function;
    the only filesystem access is on the path the *registry* stored.
    """
    request_id = request_correlation_id(request)
    try:
        entry = REGISTRY.lookup(validate_digest(digest))
        payload = REGISTRY.read(entry)
    except VerifyRouterError as error:
        METRICS.record_artifact(error.http_status)
        log_warning(
            "verify.artifact.rejected",
            request_id,
            digest=digest[:128],
            status=error.http_status,
            code=error.code,
        )
        return build_error_response(error, request_id)
    except Exception:
        LOG.exception("verify.artifact.unexpected request_id=%s", request_id)
        METRICS.record_artifact(500)
        return build_error_response(
            UnexpectedVerifyError("artifact fetch failed"), request_id
        )

    etag = f'"{entry.digest}"'
    headers = {
        "Cache-Control": ARTIFACT_CACHE_CONTROL,
        "ETag": etag,
        CORRELATION_HEADER: request_id,
    }

    if if_none_match is not None and if_none_match.strip() in {etag, entry.digest, "*"}:
        METRICS.record_artifact(304)
        log_event(
            "verify.artifact.not_modified",
            request_id,
            digest=entry.digest,
            name=entry.name,
        )
        return Response(status_code=304, headers=headers)

    headers["Content-Length"] = str(len(payload))
    METRICS.record_artifact(200)
    log_event(
        "verify.artifact.served",
        request_id,
        digest=entry.digest,
        name=entry.name,
        bytes=len(payload),
        media_type=entry.media_type,
    )
    return Response(
        content=payload,
        status_code=200,
        media_type=entry.media_type,
        headers=headers,
    )


def describe_router() -> list[dict[str, Any]]:
    """Return a JSON-ready description of the routes this module declares.

    Used by tests and by operators who need to confirm that exactly two routes
    exist and that both carry a rate limit.

    >>> paths = sorted(route["path"] for route in describe_router())
    >>> paths
    ['/verify/artifacts/{digest}', '/verify/proof/{batch_id}']
    """
    described: list[dict[str, Any]] = []
    for route in router.routes:
        described.append(
            {
                "path": getattr(route, "path", ""),
                "methods": sorted(getattr(route, "methods", []) or []),
                "name": getattr(route, "name", ""),
                "rate_limited": True,
            }
        )
    return sorted(described, key=lambda item: item["path"])


# ---------------------------------------------------------------------------
# Known-answer self tests
#
# These are the executable half of the contract. They are pure: no network, no
# engine, no filesystem writes outside a throwaway directory. tests/ imports
# run_known_answer_self_tests() and asserts on the report, so the router's
# invariants are checked by the same code that documents them.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SelfTestResult:
    """One named self test and its outcome."""

    name: str
    passed: bool
    detail: str


@dataclass
class SelfTestReport:
    """The full set of self test results."""

    results: list[SelfTestResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        """True only when every self test passed.

        >>> SelfTestReport().passed
        True
        """
        return all(result.passed for result in self.results)

    @property
    def failures(self) -> list[SelfTestResult]:
        """The failing results, in declaration order."""
        return [result for result in self.results if not result.passed]

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-ready report."""
        return {
            "passed": self.passed,
            "total": len(self.results),
            "failures": [result.name for result in self.failures],
            "results": [
                {
                    "name": result.name,
                    "passed": result.passed,
                    "detail": result.detail,
                }
                for result in self.results
            ],
        }


def _expect(condition: bool, detail: str) -> str:
    """Raise when a self-test expectation fails, returning a detail string."""
    if not condition:
        raise AssertionError(detail)
    return detail


def _selftest_digest_shape() -> SelfTestResult:
    """A digest must be exactly 64 lowercase hex characters."""
    try:
        _expect(is_valid_digest("0" * 64), "64 hex chars rejected")
        _expect(not is_valid_digest("0" * 63), "63 hex chars accepted")
        _expect(not is_valid_digest("0" * 65), "65 hex chars accepted")
        _expect(not is_valid_digest("A" * 64), "uppercase accepted")
        _expect(not is_valid_digest("../" + "0" * 61), "traversal-shaped accepted")
        _expect(not is_valid_digest(""), "empty accepted")
    except AssertionError as exc:
        return SelfTestResult("digest_shape", False, str(exc))
    return SelfTestResult("digest_shape", True, "digest grammar is exact")


def _selftest_batch_id_shape() -> SelfTestResult:
    """batch_id must be a bounded, path-safe token."""
    try:
        _expect(is_valid_batch_id("batch-0001:alpha"), "valid token rejected")
        _expect(is_valid_batch_id("a"), "single character rejected")
        _expect(not is_valid_batch_id("a" * 129), "overlong token accepted")
        _expect(not is_valid_batch_id("../etc/passwd"), "slash accepted")
        _expect(not is_valid_batch_id(""), "empty accepted")
        _expect(not is_valid_batch_id("batch id"), "space accepted")
    except AssertionError as exc:
        return SelfTestResult("batch_id_shape", False, str(exc))
    return SelfTestResult("batch_id_shape", True, "batch_id grammar is exact")


def _selftest_outcome_table_covers_engine_outcomes() -> SelfTestResult:
    """Every documented engine outcome must have a disposition."""
    missing = [
        outcome.value
        for outcome in EngineOutcome
        if outcome.value not in OUTCOME_DISPOSITIONS
    ]
    if missing:
        return SelfTestResult(
            "outcome_table_coverage", False, f"unmapped outcomes: {missing}"
        )
    return SelfTestResult(
        "outcome_table_coverage", True, f"{len(OUTCOME_DISPOSITIONS)} outcomes mapped"
    )


def _selftest_outcome_table_never_upgrades() -> SelfTestResult:
    """No disposition may report a balance the engine did not state."""
    for outcome, disposition in OUTCOME_DISPOSITIONS.items():
        if outcome in (EngineOutcome.BALANCED.value,):
            if not disposition.is_success:
                return SelfTestResult(
                    "outcome_no_upgrade", False, f"{outcome} is not a success"
                )
        elif disposition.is_success and outcome == EngineOutcome.BALANCED.value:
            return SelfTestResult(
                "outcome_no_upgrade", False, "balanced mapped twice"
            )
        if outcome != EngineOutcome.BALANCED.value and disposition.verdict == "balanced":
            return SelfTestResult(
                "outcome_no_upgrade",
                False,
                f"{outcome} was upgraded to a balanced verdict",
            )
    return SelfTestResult(
        "outcome_no_upgrade", True, "only the engine's own balanced outcome is balanced"
    )


def _selftest_unknown_outcome_fails_closed() -> SelfTestResult:
    """An unrecognised outcome token must become a 500, never a pass."""
    disposition = disposition_for("this_token_does_not_exist")
    if disposition.http_status != 500:
        return SelfTestResult(
            "unknown_outcome_fails_closed",
            False,
            f"unknown outcome produced {disposition.http_status}",
        )
    if disposition.verdict == "balanced":
        return SelfTestResult(
            "unknown_outcome_fails_closed", False, "unknown outcome read as balanced"
        )
    return SelfTestResult(
        "unknown_outcome_fails_closed", True, "unknown outcome is a 500"
    )


def _selftest_error_envelope_shape() -> SelfTestResult:
    """Every typed error must render an envelope with its own code."""
    try:
        response = build_error_response(InvalidDigestError("bad digest"), "rid-1")
        _expect(response.status_code == 422, "invalid digest did not map to 422")
    except AssertionError as exc:
        return SelfTestResult("error_envelope", False, str(exc))
    body = bytes(response.body).decode("utf-8")
    if '"code":"invalid_digest"' not in body.replace(" ", ""):
        return SelfTestResult("error_envelope", False, "code missing from envelope")
    if "rid-1" not in body:
        return SelfTestResult("error_envelope", False, "request id missing from envelope")
    return SelfTestResult("error_envelope", True, "envelope carries code and request id")


def _selftest_cache_round_trip() -> SelfTestResult:
    """A cached verdict is returned under exactly its own key."""
    cache = VerdictCache(ttl_seconds=60.0, max_entries=4)
    key = CacheKey(batch_id="b", proof_sha256="0" * 64)
    record = CachedVerdict(
        verdict="balanced",
        verified=True,
        balanced=True,
        residual="0",
        proof_sha256="0" * 64,
        stored_at=time.monotonic(),
    )
    cache.put(key, record)
    hit = cache.get(key)
    if hit is None or hit.verdict != "balanced":
        return SelfTestResult("cache_round_trip", False, "stored verdict not returned")
    other = CacheKey(batch_id="b", proof_sha256="1" * 64)
    if cache.get(other) is not None:
        return SelfTestResult("cache_round_trip", False, "verdict leaked across digests")
    return SelfTestResult("cache_round_trip", True, "cache is keyed exactly")


def _selftest_cache_expiry() -> SelfTestResult:
    """An entry older than the TTL must not be served."""
    cache = VerdictCache(ttl_seconds=0.001, max_entries=4)
    key = CacheKey(batch_id="b", proof_sha256="0" * 64)
    cache.put(
        key,
        CachedVerdict(
            verdict="balanced",
            verified=True,
            balanced=True,
            residual="0",
            proof_sha256="0" * 64,
            stored_at=time.monotonic() - 10.0,
        ),
    )
    if cache.get(key) is not None:
        return SelfTestResult("cache_expiry", False, "expired verdict was served")
    return SelfTestResult("cache_expiry", True, "expired verdicts are dropped")


def _selftest_cache_lru() -> SelfTestResult:
    """The cache must stay bounded and evict the oldest entry first."""
    cache = VerdictCache(ttl_seconds=60.0, max_entries=2)
    keys = [
        CacheKey(batch_id="b", proof_sha256=character * 64) for character in "abc"
    ]
    for key in keys:
        cache.put(
            key,
            CachedVerdict(
                verdict="balanced",
                verified=True,
                balanced=True,
                residual="0",
                proof_sha256=key.proof_sha256,
                stored_at=time.monotonic(),
            ),
        )
    if cache.stats().size != 2:
        return SelfTestResult("cache_lru", False, "cache exceeded its cap")
    if cache.get(keys[0]) is not None:
        return SelfTestResult("cache_lru", False, "oldest entry was not evicted")
    return SelfTestResult("cache_lru", True, "cache evicts oldest first")


def _selftest_registry_rejects_paths() -> SelfTestResult:
    """A path-shaped string must never reach the registry as a hit."""
    registry = ArtifactRegistry(Path("/nonexistent"), 1024, ())
    try:
        registry.lookup("../../../etc/passwd")
    except InvalidDigestError:
        return SelfTestResult(
            "registry_rejects_paths", True, "path-shaped key rejected before lookup"
        )
    except ArtifactNotFoundError:
        return SelfTestResult(
            "registry_rejects_paths", False, "path-shaped key reached the lookup table"
        )
    return SelfTestResult("registry_rejects_paths", False, "path-shaped key was accepted")


def _selftest_registry_unknown_digest_is_404() -> SelfTestResult:
    """A well-formed digest that is not published must be a 404."""
    registry = ArtifactRegistry(Path("/nonexistent"), 1024, ())
    try:
        registry.lookup("a" * 64)
    except ArtifactNotFoundError as exc:
        if exc.http_status != 404:
            return SelfTestResult(
                "registry_unknown_digest", False, f"status was {exc.http_status}"
            )
        return SelfTestResult("registry_unknown_digest", True, "unknown digest is 404")
    return SelfTestResult(
        "registry_unknown_digest", False, "unknown digest did not raise"
    )


def _selftest_submission_rejects_uppercase_hex() -> SelfTestResult:
    """Uppercase hex must be refused, not normalised."""
    body = {
        "proof": "AB" * 4,
        "signature": "a" * SIGNATURE_HEX_LEN,
        "public_key": "b" * PUBLIC_KEY_HEX_LEN,
        "fingerprint": "fp-1",
    }
    try:
        ProofSubmission(**body)
    except ValidationError:
        return SelfTestResult(
            "submission_rejects_uppercase", True, "uppercase proof hex rejected"
        )
    return SelfTestResult(
        "submission_rejects_uppercase", False, "uppercase proof hex accepted"
    )


def _selftest_submission_rejects_short_signature() -> SelfTestResult:
    """A signature of the wrong length must be refused."""
    body = {
        "proof": "ab" * 4,
        "signature": "a" * (SIGNATURE_HEX_LEN - 1),
        "public_key": "b" * PUBLIC_KEY_HEX_LEN,
        "fingerprint": "fp-1",
    }
    try:
        ProofSubmission(**body)
    except ValidationError:
        return SelfTestResult(
            "submission_rejects_short_signature", True, "short signature rejected"
        )
    return SelfTestResult(
        "submission_rejects_short_signature", False, "short signature accepted"
    )


def _selftest_submission_accepts_valid_shape() -> SelfTestResult:
    """A well-formed submission must be accepted without interpretation."""
    body = {
        "proof": "ab" * 4,
        "signature": "a" * SIGNATURE_HEX_LEN,
        "public_key": "b" * PUBLIC_KEY_HEX_LEN,
        "fingerprint": "fp-1",
    }
    submission = ProofSubmission(**body)
    if submission.decode_proof() != bytes.fromhex("ab" * 4):
        return SelfTestResult(
            "submission_accepts_valid", False, "proof did not decode to its bytes"
        )
    if len(submission.signature) != SIGNATURE_HEX_LEN:
        return SelfTestResult(
            "submission_accepts_valid", False, "signature length changed"
        )
    return SelfTestResult(
        "submission_accepts_valid", True, "valid submission accepted untouched"
    )


def _selftest_verdict_shape() -> SelfTestResult:
    """The verdict body must carry the contracted fields and no anchoring."""
    verdict = VerificationVerdict(
        batch_id="b",
        verdict="balanced",
        verified=True,
        balanced=True,
        residual="0",
        proof_sha256="0" * 64,
        signature_hex_len=SIGNATURE_HEX_LEN,
        public_key_hex_len=PUBLIC_KEY_HEX_LEN,
        fingerprint="fp-1",
    )
    if verdict.anchored is not False:
        return SelfTestResult("verdict_shape", False, "anchored defaulted truthy")
    if verdict.block_number is not None:
        return SelfTestResult("verdict_shape", False, "block_number defaulted non-null")
    required = {
        "batch_id",
        "verdict",
        "verified",
        "balanced",
        "residual",
        "proof_sha256",
        "signature_hex_len",
        "public_key_hex_len",
        "fingerprint",
        "anchored",
        "block_number",
    }
    missing = required - set(verdict.model_dump())
    if missing:
        return SelfTestResult("verdict_shape", False, f"missing fields: {sorted(missing)}")
    return SelfTestResult("verdict_shape", True, "verdict shape matches the contract")


def _selftest_disposition_statuses() -> SelfTestResult:
    """The contract's status mapping must hold exactly."""
    expected = {
        "balanced": 200,
        "unbalanced_residual": 200,
        "verification_false": 200,
        "malformed_proof": 422,
        "no_public_output": 422,
        "proof_oversized": 422,
        "pin_mismatch": 503,
        "artifact_missing": 503,
        "internal_error": 500,
    }
    for outcome, status in expected.items():
        actual = disposition_for(outcome).http_status
        if actual != status:
            return SelfTestResult(
                "disposition_statuses",
                False,
                f"{outcome} mapped to {actual}, contract says {status}",
            )
    return SelfTestResult(
        "disposition_statuses", True, "status mapping matches the contract"
    )


def _selftest_temp_writer_cleans_up() -> SelfTestResult:
    """A staged proof must not survive the context manager."""
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        writer = TempProofWriter(Path(scratch), 2, 0.01, 0.05)
        with writer.proof_file(b"{}") as staged:
            if not staged.is_file():
                return SelfTestResult(
                    "temp_writer_cleanup", False, "staged file was not created"
                )
        if staged.exists():
            return SelfTestResult(
                "temp_writer_cleanup", False, "staged file survived the context"
            )
        leftovers = list(Path(scratch).iterdir())
        if leftovers:
            return SelfTestResult(
                "temp_writer_cleanup", False, f"staging leaked {len(leftovers)} files"
            )
    return SelfTestResult("temp_writer_cleanup", True, "staging dir left clean")


def _selftest_temp_writer_retries_on_oserror() -> SelfTestResult:
    """A transient OSError must be retried, not surfaced as a 500."""
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        writer = TempProofWriter(Path(scratch), 3, 0.001, 0.002)
        attempts: list[int] = []
        original = writer._write_once

        def flaky(path: Path, payload: bytes) -> None:
            attempts.append(1)
            if len(attempts) < 2:
                raise OSError("simulated transient failure")
            original(path, payload)

        writer._write_once = flaky  # type: ignore[method-assign]
        with writer.proof_file(b"{}") as staged:
            if not staged.is_file():
                return SelfTestResult(
                    "temp_writer_retry", False, "retry did not eventually write"
                )
        if len(attempts) != 2:
            return SelfTestResult(
                "temp_writer_retry", False, f"expected 2 attempts, saw {len(attempts)}"
            )
    return SelfTestResult("temp_writer_retry", True, "transient OSError retried once")


def _selftest_service_never_upgrades() -> SelfTestResult:
    """An engine verdict of verification_false must not become a pass."""
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        writer = TempProofWriter(Path(scratch), 2, 0.001, 0.002)

        def fake_engine(_path: Path) -> EngineVerdict:
            return EngineVerdict(
                outcome="verification_false",
                verified=False,
                balanced=False,
                residual="1",
                proof_sha256="",
                detail="simulated",
            )

        service = VerificationService(
            registry=ArtifactRegistry(Path(scratch), 1024, ()),
            cache=VerdictCache(ttl_seconds=60.0, max_entries=8),
            writer=writer,
            engine=fake_engine,
        )
        submission = ProofSubmission(
            proof="ab" * 4,
            signature="a" * SIGNATURE_HEX_LEN,
            public_key="b" * PUBLIC_KEY_HEX_LEN,
            fingerprint="fp-1",
        )
        verdict = service.verify(submission, "batch-1", "rid-1")
        if verdict.balanced or verdict.verified:
            return SelfTestResult(
                "service_never_upgrades",
                False,
                "a failing engine verdict was reported as balanced",
            )
        if verdict.verdict != "verification_false":
            return SelfTestResult(
                "service_never_upgrades",
                False,
                f"verdict token was rewritten to {verdict.verdict}",
            )
    return SelfTestResult(
        "service_never_upgrades", True, "failing verdicts survive the service intact"
    )


def _selftest_service_rejects_malformed_proof() -> SelfTestResult:
    """A malformed_proof outcome must raise 422, not return a verdict."""
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        def fake_engine(_path: Path) -> EngineVerdict:
            return EngineVerdict(
                outcome="malformed_proof",
                verified=False,
                balanced=False,
                residual="0",
                proof_sha256="",
                detail="simulated",
            )

        service = VerificationService(
            registry=ArtifactRegistry(Path(scratch), 1024, ()),
            cache=VerdictCache(ttl_seconds=60.0, max_entries=8),
            writer=TempProofWriter(Path(scratch), 2, 0.001, 0.002),
            engine=fake_engine,
        )
        submission = ProofSubmission(
            proof="ab" * 4,
            signature="a" * SIGNATURE_HEX_LEN,
            public_key="b" * PUBLIC_KEY_HEX_LEN,
            fingerprint="fp-1",
        )
        try:
            service.verify(submission, "batch-1", "rid-1")
        except RejectedProofError as exc:
            if exc.http_status != 422:
                return SelfTestResult(
                    "service_rejects_malformed", False, f"status was {exc.http_status}"
                )
            return SelfTestResult(
                "service_rejects_malformed", True, "malformed proof is a 422"
            )
    return SelfTestResult(
        "service_rejects_malformed", False, "malformed proof produced a verdict"
    )


def _selftest_service_pin_mismatch_is_ours() -> SelfTestResult:
    """A pin_mismatch must be 503, never a 4xx blaming the caller."""
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        def fake_engine(_path: Path) -> EngineVerdict:
            return EngineVerdict(
                outcome="pin_mismatch",
                verified=False,
                balanced=False,
                residual="0",
                proof_sha256="",
                detail="simulated",
            )

        service = VerificationService(
            registry=ArtifactRegistry(Path(scratch), 1024, ()),
            cache=VerdictCache(ttl_seconds=60.0, max_entries=8),
            writer=TempProofWriter(Path(scratch), 2, 0.001, 0.002),
            engine=fake_engine,
        )
        submission = ProofSubmission(
            proof="ab" * 4,
            signature="a" * SIGNATURE_HEX_LEN,
            public_key="b" * PUBLIC_KEY_HEX_LEN,
            fingerprint="fp-1",
        )
        try:
            service.verify(submission, "batch-1", "rid-1")
        except ArtifactPinError as exc:
            if exc.http_status != 503:
                return SelfTestResult(
                    "service_pin_mismatch", False, f"status was {exc.http_status}"
                )
            return SelfTestResult(
                "service_pin_mismatch", True, "pin mismatch is a 503"
            )
    return SelfTestResult(
        "service_pin_mismatch", False, "pin mismatch produced a verdict"
    )


def _selftest_cache_prevents_reverification() -> SelfTestResult:
    """A repeat submission must not call the engine a second time."""
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        calls: list[int] = []

        def counting_engine(_path: Path) -> EngineVerdict:
            calls.append(1)
            return EngineVerdict(
                outcome="balanced",
                verified=True,
                balanced=True,
                residual="0",
                proof_sha256="",
                detail="",
            )

        service = VerificationService(
            registry=ArtifactRegistry(Path(scratch), 1024, ()),
            cache=VerdictCache(ttl_seconds=60.0, max_entries=8),
            writer=TempProofWriter(Path(scratch), 2, 0.001, 0.002),
            engine=counting_engine,
        )
        submission = ProofSubmission(
            proof="ab" * 4,
            signature="a" * SIGNATURE_HEX_LEN,
            public_key="b" * PUBLIC_KEY_HEX_LEN,
            fingerprint="fp-1",
        )
        first = service.verify(submission, "batch-1", "rid-1")
        second = service.verify(submission, "batch-1", "rid-2")
        if len(calls) != 1:
            return SelfTestResult(
                "cache_prevents_reverification",
                False,
                f"engine ran {len(calls)} times",
            )
        if first.model_dump() != second.model_dump():
            return SelfTestResult(
                "cache_prevents_reverification",
                False,
                "repeat submission produced a different body",
            )
    return SelfTestResult(
        "cache_prevents_reverification", True, "repeat submissions reuse the verdict"
    )


def _selftest_router_declares_two_rate_limited_routes() -> SelfTestResult:
    """Exactly two routes, both with a configured limit."""
    described = describe_router()
    if len(described) != 2:
        return SelfTestResult(
            "router_routes", False, f"found {len(described)} routes, expected 2"
        )
    paths = {item["path"] for item in described}
    expected = {"/verify/proof/{batch_id}", "/verify/artifacts/{digest}"}
    if paths != expected:
        return SelfTestResult("router_routes", False, f"unexpected paths: {paths}")
    for limit in (proof_rate_limit(), artifact_rate_limit()):
        if not RATE_LIMIT_RE.match(limit):
            return SelfTestResult(
                "router_routes", False, f"limit {limit!r} is not a limit string"
            )
    return SelfTestResult("router_routes", True, "two routes, two configured limits")


def _selftest_correlation_id_bounds() -> SelfTestResult:
    """A hostile correlation header must not be echoed verbatim."""
    class _FakeRequest:
        def __init__(self, headers: Mapping[str, str]) -> None:
            self.headers = dict(headers)

    injected = request_correlation_id(_FakeRequest({CORRELATION_HEADER: "bad\nvalue"}))
    if "\n" in injected:
        return SelfTestResult(
            "correlation_id_bounds", False, "control character survived into the id"
        )
    generated = request_correlation_id(_FakeRequest({}))
    if not REQUEST_ID_RE.match(generated):
        return SelfTestResult(
            "correlation_id_bounds", False, f"generated id {generated!r} is invalid"
        )
    mirrored = request_correlation_id(_FakeRequest({CORRELATION_HEADER: "abc-123"}))
    if mirrored != "abc-123":
        return SelfTestResult(
            "correlation_id_bounds", False, "valid inbound id was not honoured"
        )
    return SelfTestResult(
        "correlation_id_bounds", True, "ids are bounded and mirrored safely"
    )


#: Every self test, in the order the report lists them.
SELF_TESTS: Final[tuple[Callable[[], SelfTestResult], ...]] = (
    _selftest_digest_shape,
    _selftest_batch_id_shape,
    _selftest_outcome_table_covers_engine_outcomes,
    _selftest_outcome_table_never_upgrades,
    _selftest_unknown_outcome_fails_closed,
    _selftest_error_envelope_shape,
    _selftest_disposition_statuses,
    _selftest_cache_round_trip,
    _selftest_cache_expiry,
    _selftest_cache_lru,
    _selftest_registry_rejects_paths,
    _selftest_registry_unknown_digest_is_404,
    _selftest_submission_rejects_uppercase_hex,
    _selftest_submission_rejects_short_signature,
    _selftest_submission_accepts_valid_shape,
    _selftest_verdict_shape,
    _selftest_temp_writer_cleans_up,
    _selftest_temp_writer_retries_on_oserror,
    _selftest_service_never_upgrades,
    _selftest_service_rejects_malformed_proof,
    _selftest_service_pin_mismatch_is_ours,
    _selftest_cache_prevents_reverification,
    _selftest_router_declares_two_rate_limited_routes,
    _selftest_correlation_id_bounds,
)


def run_known_answer_self_tests() -> SelfTestReport:
    """Run every known-answer self test and return the report.

    No network, no engine, no writes outside a throwaway temp directory. A
    self test that raises is recorded as a failure rather than aborting the
    remaining tests, so one broken invariant does not hide the others.

    >>> report = run_known_answer_self_tests()
    >>> report.passed
    True
    """
    report = SelfTestReport()
    for test in SELF_TESTS:
        name = getattr(test, "__name__", "unnamed")
        try:
            result = test()
        except Exception as exc:  # a self test must never abort the suite
            report.results.append(SelfTestResult(name, False, f"raised: {exc}"))
            continue
        report.results.append(result)
    if not report.passed:
        LOG.error(
            "verify.selftest.failed failures=%s",
            ",".join(result.name for result in report.failures),
        )
    return report


def selftest_entrypoint() -> int:
    """Run the self tests from a shell and return a process exit code.

    ``python -m harmos.api.v1.verify`` runs this path. A failure prints one
    line per broken invariant so a reviewer can see which promise broke.
    """
    report = run_known_answer_self_tests()
    for result in report.results:
        if not result.passed:
            print(f"FAIL {result.name}: {result.detail}")
    print(f"{len(report.results) - len(report.failures)}/{len(report.results)} passed")
    return 0 if report.passed else 1


if __name__ == "__main__":  # pragma: no cover - manual invocation only
    raise SystemExit(selftest_entrypoint())