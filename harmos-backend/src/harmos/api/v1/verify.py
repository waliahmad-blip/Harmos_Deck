# -*- coding: utf-8 -*-
"""Router #22 — public verification surface for Harmos conservation receipts.

This module is the only HTTP surface a stranger touches when they want a
verdict on a conservation claim. It owns exactly one route:

    POST /v1/verify/conservation      submit a signed statement, get a verdict

It is mounted under ``/v1`` because it is attached to
``harmos.api.v1.router.api_router``, which already carries ``prefix="/v1"``.
This file declares its own ``APIRouter(prefix="/verify")`` and is expected to
be included into that aggregate router. Registration is deliberately NOT part
of this file.

What replaced what
------------------
The former surface verified an EZKL proof over BN254. BN254 is a pairing-
friendly curve and it is not post-quantum; the proof was a liveness proof, not
a security claim, and it was removed in Stage 5 along with the whole sub-PQ
engine. This surface verifies a **signed conservation statement** instead:

    ML-DSA-87 signature over a canonical statement
  + SHA-512 Merkle inclusion proofs for every declared input leaf
  + exact int64 arithmetic recomputed from the fields
  + a recomputed invariant digest, never a carried one

Nothing here is zero-knowledge. A verifier sees every leg's amount. That is
stated in the response, not hidden: ``zero_knowledge`` is always false.

What this surface does NOT claim
--------------------------------
``completeness_bound`` is a first-class response field and it is **false on
every response**. Merkle inclusion proves *membership*; it does not prove that
no input was omitted. An issuer who drops a large input and presents the
remainder produces a statement that balances perfectly and verifies. Excluding
omission requires the input root to be bound to an anchor this verifier checks
cryptographically, and no such check exists yet. Until it does, the field is
false whatever the statement declares about its own root. Do not read
``verified: true`` as "the whole set conserved".

Anchoring is not live. ``anchored`` is false and ``block_number`` is null on
every response. There is no code path in this module that can set either field
to a live value, and there must never be one until an anchoring writer
genuinely exists and is reviewed.

A rejection is a normal answer
------------------------------
A statement that fails verification is HTTP 200 with ``verified: false`` and a
per-gate breakdown. It is never a 4xx and never a 5xx. Conversely, nothing in
this module can turn a failed gate into a passed one: there is no "helpful"
upgrade, no retry that reinterprets an outcome, and no default.

Configuration — no defaults, fail closed
----------------------------------------
Every operational knob is a required ``HARMOS_VERIFY_*`` environment slot with
no default value. Importing this module with any slot missing raises
``MissingConfigurationError`` at import time, which stops the application from
starting. That is intentional: a router that silently guesses a size cap or a
rate limit is a router that can be walked around.

    HARMOS_VERIFY_RATE_LIMIT_CONSERVATION    e.g. "10/minute"
    HARMOS_VERIFY_MAX_STATEMENT_BYTES        e.g. "1048576"
    HARMOS_VERIFY_CACHE_TTL_SECONDS          e.g. "300"
    HARMOS_VERIFY_CACHE_MAX_ENTRIES          e.g. "4096"

Retired slots
-------------
Stage 5 retired nine slots. ``extra="forbid"`` is a security control — a
mistyped environment variable must fail loudly rather than be ignored — and the
retired-slot validator scans ``os.environ`` as well as init kwargs, so a
deployment that still exports a retired slot fails at import with a message
naming it. Remove these from every deployment configuration:

    HARMOS_VERIFY_RATE_LIMIT_PROOF
    HARMOS_VERIFY_RATE_LIMIT_ARTIFACT
    HARMOS_VERIFY_MAX_PROOF_BYTES
    HARMOS_VERIFY_MAX_ARTIFACT_BYTES
    HARMOS_VERIFY_TEMP_DIR
    HARMOS_VERIFY_ARTIFACT_ROOT
    HARMOS_VERIFY_TEMP_WRITE_ATTEMPTS
    HARMOS_VERIFY_TEMP_WRITE_BACKOFF_SECONDS
    HARMOS_VERIFY_TEMP_WRITE_BACKOFF_MAX_SECONDS
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any, Final, Mapping, Optional, Sequence

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from slowapi import Limiter
from slowapi.util import get_remote_address

from harmos.lib.merkle import (
    ALGORITHM_NAME,
    DIGEST_ALGORITHM_NAME,
    DIGEST_BYTES,
    PUBLIC_KEY_BYTES,
    SIGNATURE_BYTES,
    KeyFingerprint,
    MerkleTree,
    PQCSigner,
    canonical_json_bytes,
    leaf_hash,
    node_hash,
    verify_merkle_proof,
)

__all__ = [
    "router",
    "limiter",
    "describe_router",
    "run_known_answer_self_tests",
    "selftest_entrypoint",
    "ConservationStatement",
    "ConservationVerdict",
    "GateOutcome",
    "verify_conservation",
    "statement_digest",
    "invariant_digest",
    "leaf_bytes",
    "MAX_AMOUNT",
    "SIG_CONTEXT",
    "STATEMENT_DOMAIN",
    "INVARIANT_DOMAIN",
    "SCHEMA_VERSION",
    "ARITHMETIC_DOMAIN",
    "BASIS_POINTS_TOTAL",
    "VerifyRouterError",
    "VerifyConfigurationError",
    "MissingConfigurationError",
    "InvalidConfigurationError",
    "InvalidDigestError",
    "InvalidStatementError",
    "StatementTooLargeError",
    "UnexpectedVerifyError",
    "SETTINGS",
    "load_settings",
    "VerifyRouterSettings",
]

LOG: Final[logging.Logger] = logging.getLogger("harmos.api.v1.verify")

# ---------------------------------------------------------------------------
# Protocol constants
# ---------------------------------------------------------------------------

#: Version of the statement schema this router accepts. A statement carrying
#: any other value is refused rather than coerced.
SCHEMA_VERSION: Final[str] = "HARMOS-CONSERVATION-V1"

#: The only arithmetic domain this router will evaluate. Floating point is
#: refused at parse time, so a statement cannot smuggle a lossy amount in.
ARITHMETIC_DOMAIN: Final[str] = "INT64_EXACT_QUANTIZED_1E8"

#: Largest amount a statement may carry. Chosen so that summing any realistic
#: number of legs cannot overflow a signed 64-bit accumulator.
MAX_AMOUNT: Final[int] = (1 << 62) - 1

#: Basis points in one whole. Every allocation vector must sum to exactly this.
BASIS_POINTS_TOTAL: Final[int] = 10_000

#: Domain tag prefixed to the canonical statement bytes before hashing. Ends in
#: NUL so no tag can be a prefix of another.
STATEMENT_DOMAIN: Final[bytes] = b"HARMOS:CONSERVATION:STMT:v1\x00"

#: Domain tag prefixed to the invariant transcript before hashing.
INVARIANT_DOMAIN: Final[bytes] = b"HARMOS:INV:SUM:v1\x00"

#: FIPS 204 context string. Bound inside the lattice signature itself, so a
#: conservation signature can never be replayed as a receipt or escrow
#: signature. Format is the locked ``HARMOS-SIG-V2:<plane>:<object>``.
SIG_CONTEXT: Final[bytes] = b"HARMOS-SIG-V2:receipts:conservation"

#: Key classes this router recognises. Only PROD may earn the MLDSA87 label; a
#: DEV key verifies but is refused at GATE-05, because a development key
#: presented as production is a downgrade vector.
KEY_CLASSES: Final[frozenset[str]] = frozenset({"PROD", "DEV"})

#: Where the input root came from. Recorded for the reader; it does not earn a
#: completeness claim, because nothing verifies the anchor it names.
ROOT_SOURCES: Final[frozenset[str]] = frozenset({"ISSUER_DECLARED", "ANCHORED_EPOCH"})

#: Evidence labels this router may emit. ``MLDSA87`` means the signature, the
#: Merkle paths, the arithmetic and the invariant digest all verified.
EVIDENCE_LABELS: Final[frozenset[str]] = frozenset({"MLDSA87", "NONE"})

#: Route path, relative to the router prefix.
CONSERVATION_ROUTE: Final[str] = "/conservation"

#: Header a caller may use to correlate their request with our logs.
CORRELATION_HEADER: Final[str] = "X-Request-ID"

#: Bounded, log-safe correlation id shape. Anything else is replaced, never
#: echoed, so a caller cannot inject control characters into our logs.
REQUEST_ID_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")

#: A digest is exactly 128 lowercase hex characters (SHA-512).
DIGEST_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{128}$")

#: Lowercase hex of even length, any size. Used for opaque blobs.
LOWER_HEX_EVEN_RE: Final[re.Pattern[str]] = re.compile(r"^(?:[0-9a-f]{2})+$")

#: Lowercase hex, any size.
LOWER_HEX_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]+$")

#: slowapi limit grammar.
RATE_LIMIT_RE: Final[re.Pattern[str]] = re.compile(
    r"^\d+/(?:second|minute|hour|day)$"
)

#: Merkle audit path sides.
PROOF_SIDES: Final[frozenset[str]] = frozenset({"L", "R"})

#: Slots retired in Stage 5. Named so a stale deployment fails with an
#: actionable message instead of a bare "extra field" complaint.
RETIRED_SLOTS: Final[tuple[str, ...]] = (
    "rate_limit_proof",
    "rate_limit_artifact",
    "max_proof_bytes",
    "max_artifact_bytes",
    "temp_dir",
    "artifact_root",
    "temp_write_attempts",
    "temp_write_backoff_seconds",
    "temp_write_backoff_max_seconds",
)


# ---------------------------------------------------------------------------
# Error taxonomy
# ---------------------------------------------------------------------------


class VerifyRouterError(Exception):
    """Base class for every failure this router reports.

    ``http_status`` is the status this failure becomes on the wire, ``code`` is
    a stable token safe to match on in tests and dashboards, and ``message`` is
    safe to show a caller: it never contains statement bytes, key material or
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


class InvalidDigestError(VerifyRouterError):
    """A digest is not exactly 128 lowercase hex characters."""

    http_status = 422
    code = "invalid_digest"


class InvalidStatementError(VerifyRouterError):
    """The submitted statement is not a well-formed conservation statement."""

    http_status = 422
    code = "invalid_statement"


class StatementTooLargeError(VerifyRouterError):
    """The submitted statement exceeds the configured size cap."""

    http_status = 422
    code = "statement_too_large"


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

    rate_limit_conservation: str = Field(
        ...,
        description="slowapi limit for POST /verify/conservation, "
        "grammar '<count>/<second|minute|hour|day>'.",
    )
    max_statement_bytes: int = Field(
        ...,
        description="Maximum decoded statement size in bytes.",
    )
    cache_ttl_seconds: float = Field(
        ...,
        description="How long a cached verdict stays authoritative.",
    )
    cache_max_entries: int = Field(
        ...,
        description="Hard cap on cached verdicts; oldest entries are evicted.",
    )

    @model_validator(mode="before")
    @classmethod
    def _refuse_retired_slots(cls, data: Any) -> Any:
        """Name retired slots explicitly, from init kwargs AND the environment.

        A ``model_validator(mode='before')`` only sees init kwargs, so an
        environment variable carrying a retired slot would be silently ignored.
        This scans ``os.environ`` as well, so a stale deployment fails at import
        with a message naming the variable to delete.
        """
        present: set[str] = set()
        if isinstance(data, Mapping):
            for slot in RETIRED_SLOTS:
                if slot in data or slot.upper() in data:
                    present.add(slot)
        for slot in RETIRED_SLOTS:
            if os.environ.get(_env_name(slot), "").strip():
                present.add(slot)
        if present:
            raise ValueError(
                "retired HARMOS_VERIFY_* slot(s) still set: "
                + ", ".join("HARMOS_VERIFY_" + s.upper() for s in sorted(present))
                + " — remove them from the deployment configuration"
            )
        return data

    @field_validator("rate_limit_conservation")
    @classmethod
    def _validate_rate_limit(cls, value: str) -> str:
        """Refuse any limit string slowapi would reject at request time."""
        candidate = value.strip()
        if not RATE_LIMIT_RE.match(candidate):
            raise ValueError(
                "rate limit must look like '10/minute', "
                "'60/hour', '1/second' or '1000/day'"
            )
        return candidate

    @field_validator("max_statement_bytes")
    @classmethod
    def _validate_max_statement_bytes(cls, value: int) -> int:
        """Bound the statement cap to something a request body can carry."""
        if value < 1:
            raise ValueError("max statement bytes must be positive")
        if value > 4 * 1024 * 1024:
            raise ValueError("max statement bytes above 4 MiB is not a statement")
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

    def describe(self) -> dict[str, Any]:
        """Return a log-safe summary. Contains no secrets and no file contents."""
        return {
            "rate_limit_conservation": self.rate_limit_conservation,
            "max_statement_bytes": self.max_statement_bytes,
            "cache_ttl_seconds": self.cache_ttl_seconds,
            "cache_max_entries": self.cache_max_entries,
        }


def _env_name(field_name: str) -> str:
    """Translate a settings field name to the environment variable that feeds it.

    >>> _env_name("cache_ttl_seconds")
    'HARMOS_VERIFY_CACHE_TTL_SECONDS'
    """
    return "HARMOS_VERIFY_" + field_name.upper()


def load_settings(
    overrides: Optional[Mapping[str, Any]] = None,
) -> VerifyRouterSettings:
    """Build settings from the environment, failing closed on anything missing.

    ``overrides`` exists for tests only. In production this is called with no
    arguments and reads the four required ``HARMOS_VERIFY_*`` slots.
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


def conservation_rate_limit() -> str:
    """Return the configured conservation-submission limit string.

    >>> isinstance(conservation_rate_limit(), str)
    True
    """
    return SETTINGS.rate_limit_conservation


#: One limiter for the route. Registered with the app at mount time.
limiter = Limiter(key_func=get_remote_address)


# ---------------------------------------------------------------------------
# Correlation ids and structured logging
# ---------------------------------------------------------------------------


def request_correlation_id(request: Request) -> str:
    """Return a correlation id for this request, generating one when needed.

    An inbound ``X-Request-ID`` is only honoured when it matches the bounded,
    log-safe shape; anything else is replaced rather than echoed, so a caller
    cannot inject newlines or control characters into our logs.
    """
    candidate = request.headers.get(CORRELATION_HEADER, "")
    if candidate and REQUEST_ID_RE.match(candidate):
        return candidate
    return uuid.uuid4().hex


def log_event(event: str, request_id: str, **fields: Any) -> None:
    """Emit one structured log line.

    Callers must pass digests and lengths, never bodies, signature hex, public
    key hex or amounts. Keeping the formatting in one place makes that rule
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

    The two series are:

        verify_conservation_total{status,verdict}
        verify_conservation_seconds

    If ``prometheus_client`` is absent the recorder degrades to a no-op that
    warns once. Metrics must never be able to fail a verification request —
    that would turn an observability gap into a denial of service.
    """

    def __init__(self, registry: Any = None) -> None:
        self._total: Any = None
        self._seconds: Any = None
        self._degraded = False
        try:
            from prometheus_client import Counter, Histogram

            self._total = Counter(
                "verify_conservation_total",
                "Router #22 conservation verification responses.",
                labelnames=("status", "verdict"),
                registry=registry,
            )
            self._seconds = Histogram(
                "verify_conservation_seconds",
                "Wall-clock seconds spent inside the conservation route.",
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
        """True when no metrics backend is attached."""
        return self._degraded

    def record(self, status_code: int, verdict: str, seconds: float) -> None:
        """Record one outcome. Never raises."""
        if self._degraded:
            return
        try:
            self._total.labels(status=str(status_code), verdict=verdict).inc()
            self._seconds.observe(max(0.0, seconds))
        except Exception:  # metrics must never fail a request
            LOG.warning(
                "metrics.record_failed series=verify_conservation_total",
                exc_info=True,
            )


METRICS: Final[MetricsRecorder] = MetricsRecorder()


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def is_valid_digest(value: str) -> bool:
    """Return True when ``value`` is exactly 128 lowercase hex characters.

    >>> is_valid_digest("0" * 128)
    True
    >>> is_valid_digest("0" * 127)
    False
    >>> is_valid_digest("A" * 128)
    False
    """
    return bool(DIGEST_RE.match(value))


def validate_digest(value: str) -> str:
    """Return ``value`` if it is a well-formed digest, else raise 422.

    The returned string is a digest, never a path component. Nothing in this
    module ever joins it to a directory.
    """
    if not is_valid_digest(value):
        raise InvalidDigestError(
            "digest must be exactly 128 lowercase hexadecimal characters"
        )
    return value


def sha512_hex(payload: bytes) -> str:
    """Return the lowercase hex SHA-512 of ``payload``.

    >>> sha512_hex(b"")[:16]
    'cf83e1357eefb8bd'
    """
    return hashlib.sha512(payload).hexdigest()


def _lp(data: bytes) -> bytes:
    """Length-prefix ``data`` with a 4-byte big-endian length.

    Every variable-length field in a signed transcript goes through this. A
    pipe- or colon-joined transcript lets a field containing the separator
    shift the boundary between fields; a length prefix cannot.
    """
    if len(data) > 0xFFFFFFFF:
        raise InvalidStatementError("field exceeds the 4 GiB length prefix")
    return len(data).to_bytes(4, "big") + data


def _lp_str(value: str) -> bytes:
    """Length-prefix a UTF-8 string."""
    return _lp(value.encode("utf-8"))


def _lp_int(value: int) -> bytes:
    """Length-prefix an unsigned 64-bit integer as 8 big-endian bytes."""
    if value < 0 or value > 0xFFFFFFFFFFFFFFFF:
        raise InvalidStatementError("integer outside the unsigned 64-bit range")
    return _lp(value.to_bytes(8, "big"))


# ---------------------------------------------------------------------------
# Statement models
# ---------------------------------------------------------------------------


class InputLeaf(BaseModel):
    """One declared input leg, with its inclusion path.

    ``leaf_index`` is not decoration: the verifier requires every index in
    ``[0, leaf_count)`` to appear exactly once, which is what turns a set of
    membership proofs into a completeness claim over the declared set.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    leaf_index: int = Field(..., ge=0, description="Position in the input tree.")
    leaf_domain_tag: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Domain tag bound into the leaf preimage.",
    )
    item_id: str = Field(
        ...,
        min_length=1,
        max_length=256,
        description="Caller-supplied identifier for this leg.",
    )
    quantized_amount: int = Field(
        ...,
        ge=0,
        le=MAX_AMOUNT,
        description="Exact integer amount at scale 1e8. Never a float.",
    )
    merkle_audit_path: tuple[tuple[str, str], ...] = Field(
        ...,
        description="Sequence of (side, sibling-hex) steps, leaf to root.",
    )

    @field_validator("leaf_domain_tag")
    @classmethod
    def _validate_domain_tag(cls, value: str) -> str:
        """Require the project's leaf tag shape and forbid control characters."""
        if not value.startswith("HARMOS:LEAF:"):
            raise ValueError("leaf_domain_tag must start with 'HARMOS:LEAF:'")
        if any(character < " " or character == "\x7f" for character in value):
            raise ValueError("leaf_domain_tag must not contain control characters")
        return value

    @field_validator("item_id")
    @classmethod
    def _validate_item_id(cls, value: str) -> str:
        """Forbid control characters so an id cannot smuggle log escapes."""
        if any(character < " " or character == "\x7f" for character in value):
            raise ValueError("item_id must not contain control characters")
        return value

    @field_validator("merkle_audit_path")
    @classmethod
    def _validate_audit_path(
        cls, value: tuple[tuple[str, str], ...]
    ) -> tuple[tuple[str, str], ...]:
        """Require every step to be a known side and a 128-hex sibling."""
        for step in value:
            if len(step) != 2:
                raise ValueError("each audit step must be (side, sibling)")
            side, sibling = step
            if side not in PROOF_SIDES:
                raise ValueError(f"audit step side must be 'L' or 'R', got {side!r}")
            if not is_valid_digest(sibling):
                raise ValueError(
                    "audit step sibling must be 128 lowercase hex characters"
                )
        return value


class OutputAllocation(BaseModel):
    """One declared output leg. ``basis_points`` must sum to 10000 across legs."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    recipient_id: str = Field(
        ...,
        min_length=1,
        max_length=256,
        description="Caller-supplied recipient identifier.",
    )
    role: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="BENEFICIARY, PROTOCOL_FEE, RESIDUAL, ...",
    )
    quantized_amount: int = Field(
        ...,
        ge=0,
        le=MAX_AMOUNT,
        description="Exact integer amount at scale 1e8. Never a float.",
    )
    basis_points: int = Field(
        ...,
        ge=0,
        le=BASIS_POINTS_TOTAL,
        description="Share of the whole, in basis points.",
    )

    @field_validator("recipient_id", "role")
    @classmethod
    def _validate_text(cls, value: str) -> str:
        """Forbid control characters so an id cannot smuggle log escapes."""
        if any(character < " " or character == "\x7f" for character in value):
            raise ValueError("field must not contain control characters")
        return value


class ConservationStatement(BaseModel):
    """A signed claim that a set of inputs conserved into a set of outputs.

    The canonical mapping — the exact bytes the signature covers — is
    :meth:`canonical_mapping`. It contains no booleans and no floats, because
    the project's canonical JSON encoder refuses both: a float's repr is
    platform history and a boolean invites encoding drift.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = Field(..., description="Must equal HARMOS-CONSERVATION-V1.")
    alg_id: str = Field(..., description="Must equal ML-DSA-87.")
    alg_version: int = Field(..., ge=1, description="Signature algorithm version.")
    key_class: str = Field(..., description="PROD or DEV.")
    key_id: str = Field(
        ...,
        description="16-hex SHA-512 fingerprint of the signing public key.",
    )
    fips204_context: str = Field(
        ...,
        description="Must equal HARMOS-SIG-V2:receipts:conservation.",
    )
    digest_algorithm: str = Field(
        ...,
        description="Must equal SHA-512. A missing field is a refusal, never a default.",
    )
    arithmetic_domain: str = Field(
        ...,
        description="Must equal INT64_EXACT_QUANTIZED_1E8.",
    )
    input_root_source: str = Field(
        ...,
        description="ISSUER_DECLARED or ANCHORED_EPOCH.",
    )
    anchor_record_id: str = Field(
        default="",
        max_length=256,
        description="Anchor record the issuer names. Not verified by this router.",
    )
    inputs_merkle_root: str = Field(
        ...,
        description="128-hex SHA-512 root over the declared input leaves.",
    )
    leaf_count: int = Field(
        ...,
        ge=0,
        description="Total leaves in the input tree. Every index must appear.",
    )
    input_leaves: tuple[InputLeaf, ...] = Field(
        ...,
        description="Declared input legs with inclusion paths.",
    )
    output_allocations: tuple[OutputAllocation, ...] = Field(
        ...,
        description="Declared output legs.",
    )
    public_residual: int = Field(
        ...,
        ge=0,
        le=MAX_AMOUNT,
        description="Inputs minus outputs. Must be zero to verify.",
    )
    invariant_digest: str = Field(
        ...,
        description="128-hex SHA-512 over the length-prefixed invariant transcript.",
    )
    evidence_label: str = Field(
        ...,
        description="Label the issuer claims. The verifier recomputes it.",
    )
    signature: str = Field(
        ...,
        description="ML-DSA-87 signature hex over the statement digest.",
    )
    public_key: str = Field(
        ...,
        description="ML-DSA-87 public key hex.",
    )

    @field_validator("schema_version")
    @classmethod
    def _validate_schema_version(cls, value: str) -> str:
        """Refuse any schema this router does not implement."""
        if value != SCHEMA_VERSION:
            raise ValueError(f"schema_version must be {SCHEMA_VERSION!r}")
        return value

    @field_validator("alg_id")
    @classmethod
    def _validate_alg_id(cls, value: str) -> str:
        """Refuse any signature algorithm other than the one we verify."""
        if value != ALGORITHM_NAME:
            raise ValueError(f"alg_id must be {ALGORITHM_NAME!r}")
        return value

    @field_validator("key_class")
    @classmethod
    def _validate_key_class(cls, value: str) -> str:
        """Refuse an invented key class. PROD and DEV are the only classes."""
        if value not in KEY_CLASSES:
            raise ValueError(f"key_class must be one of {sorted(KEY_CLASSES)}")
        return value

    @field_validator("fips204_context")
    @classmethod
    def _validate_context(cls, value: str) -> str:
        """Refuse a context that is not the locked receipts-plane context."""
        if value != SIG_CONTEXT.decode("ascii"):
            raise ValueError(
                f"fips204_context must be {SIG_CONTEXT.decode('ascii')!r}"
            )
        return value

    @field_validator("digest_algorithm")
    @classmethod
    def _validate_digest_algorithm(cls, value: str) -> str:
        """Refuse a missing or non-SHA-512 digest algorithm. Never default it."""
        if value != DIGEST_ALGORITHM_NAME:
            raise ValueError(
                f"digest_algorithm must be {DIGEST_ALGORITHM_NAME!r}"
            )
        return value

    @field_validator("arithmetic_domain")
    @classmethod
    def _validate_arithmetic_domain(cls, value: str) -> str:
        """Refuse any arithmetic domain other than exact quantized integers."""
        if value != ARITHMETIC_DOMAIN:
            raise ValueError(f"arithmetic_domain must be {ARITHMETIC_DOMAIN!r}")
        return value

    @field_validator("input_root_source")
    @classmethod
    def _validate_root_source(cls, value: str) -> str:
        """Refuse an unknown provenance for the input root."""
        if value not in ROOT_SOURCES:
            raise ValueError(f"input_root_source must be one of {sorted(ROOT_SOURCES)}")
        return value

    @field_validator("evidence_label")
    @classmethod
    def _validate_evidence_label(cls, value: str) -> str:
        """Refuse a label this router never emits."""
        if value not in EVIDENCE_LABELS:
            raise ValueError(f"evidence_label must be one of {sorted(EVIDENCE_LABELS)}")
        return value

    @field_validator("inputs_merkle_root", "invariant_digest")
    @classmethod
    def _validate_digest_field(cls, value: str) -> str:
        """Require a 128-hex SHA-512 digest."""
        if not is_valid_digest(value):
            raise ValueError("must be 128 lowercase hexadecimal characters")
        return value

    @field_validator("key_id")
    @classmethod
    def _validate_key_id(cls, value: str) -> str:
        """Require the 16-hex fingerprint shape the signer emits."""
        if not re.fullmatch(r"[0-9a-f]{16}", value):
            raise ValueError("key_id must be 16 lowercase hex characters")
        return value

    @field_validator("signature")
    @classmethod
    def _validate_signature(cls, value: str) -> str:
        """Require exactly the ML-DSA-87 signature length, lowercase hex."""
        if len(value) != SIGNATURE_BYTES * 2:
            raise ValueError(
                f"signature must be exactly {SIGNATURE_BYTES * 2} hex characters"
            )
        if not LOWER_HEX_RE.match(value):
            raise ValueError("signature must be lowercase hexadecimal")
        return value

    @field_validator("public_key")
    @classmethod
    def _validate_public_key(cls, value: str) -> str:
        """Require exactly the ML-DSA-87 public key length, lowercase hex."""
        if len(value) != PUBLIC_KEY_BYTES * 2:
            raise ValueError(
                f"public_key must be exactly {PUBLIC_KEY_BYTES * 2} hex characters"
            )
        if not LOWER_HEX_RE.match(value):
            raise ValueError("public_key must be lowercase hexadecimal")
        return value

    @model_validator(mode="after")
    def _validate_anchor_binding(self) -> "ConservationStatement":
        """An anchored root must name the anchor that binds it."""
        if self.input_root_source == "ANCHORED_EPOCH" and not self.anchor_record_id:
            raise ValueError(
                "input_root_source is ANCHORED_EPOCH but anchor_record_id is empty"
            )
        if self.input_root_source == "ISSUER_DECLARED" and self.anchor_record_id:
            raise ValueError(
                "input_root_source is ISSUER_DECLARED but anchor_record_id is set"
            )
        return self

    def canonical_mapping(self) -> dict[str, Any]:
        """Return the exact mapping the signature covers.

        No booleans and no floats: the canonical encoder refuses both, and a
        statement that cannot be canonically encoded cannot be signed.
        """
        return {
            "schema_version": self.schema_version,
            "alg_id": self.alg_id,
            "alg_version": self.alg_version,
            "key_class": self.key_class,
            "key_id": self.key_id,
            "fips204_context": self.fips204_context,
            "digest_algorithm": self.digest_algorithm,
            "arithmetic_domain": self.arithmetic_domain,
            "input_root_source": self.input_root_source,
            "anchor_record_id": self.anchor_record_id,
            "inputs_merkle_root": self.inputs_merkle_root,
            "leaf_count": self.leaf_count,
            "input_leaves": [
                {
                    "leaf_index": leaf.leaf_index,
                    "leaf_domain_tag": leaf.leaf_domain_tag,
                    "item_id": leaf.item_id,
                    "quantized_amount": leaf.quantized_amount,
                    "merkle_audit_path": [
                        [side, sibling] for side, sibling in leaf.merkle_audit_path
                    ],
                }
                for leaf in self.input_leaves
            ],
            "output_allocations": [
                {
                    "recipient_id": allocation.recipient_id,
                    "role": allocation.role,
                    "quantized_amount": allocation.quantized_amount,
                    "basis_points": allocation.basis_points,
                }
                for allocation in self.output_allocations
            ],
            "public_residual": self.public_residual,
            "invariant_digest": self.invariant_digest,
            "evidence_label": self.evidence_label,
        }

    def canonical_bytes(self) -> bytes:
        """Return the canonical statement bytes the signature covers."""
        return canonical_json_bytes(self.canonical_mapping())


# ---------------------------------------------------------------------------
# Verdict models
# ---------------------------------------------------------------------------


class GateOutcome(BaseModel):
    """One gate's result. ``passed`` is the only thing a caller should branch on."""

    model_config = ConfigDict(frozen=True)

    gate: str = Field(..., description="Stable gate identifier, e.g. GATE-02.")
    name: str = Field(..., description="Human-readable gate name.")
    passed: bool = Field(..., description="True only when the gate's check held.")
    detail: str = Field(..., description="Caller-safe explanation of the outcome.")


class ConservationVerdict(BaseModel):
    """The 200 response body. Field set is fixed by the Router #22 contract.

    ``verified`` is true only when every gate passed. ``evidence_label`` is
    recomputed by the verifier and never echoed from the statement: an issuer
    cannot label their own receipt.

    ``completeness_bound`` is **false on every response**. Merkle inclusion
    proves membership, not completeness; an issuer who omits a large input still
    produces a statement that balances. Read this field before reading
    ``verified``.
    """

    model_config = ConfigDict(frozen=True)

    statement_digest: str = Field(
        ..., description="128-hex SHA-512 over the canonical statement bytes."
    )
    verified: bool = Field(..., description="True only when every gate passed.")
    evidence_label: str = Field(
        ..., description="Recomputed label: MLDSA87 or NONE."
    )
    pq_claim: bool = Field(
        ..., description="True only when evidence_label is MLDSA87."
    )
    zero_knowledge: bool = Field(
        default=False,
        description="Always false. This surface reveals every leg's amount.",
    )
    completeness_bound: bool = Field(
        ...,
        description="Always false. Omission is not excluded by this verifier.",
    )
    completeness_note: str = Field(
        ..., description="Plain statement of what completeness_bound means here."
    )
    key_class: str = Field(..., description="Key class the statement declared.")
    key_id: str = Field(..., description="Fingerprint of the signing public key.")
    input_total: int = Field(..., description="Exact sum of declared input amounts.")
    output_total: int = Field(..., description="Exact sum of declared output amounts.")
    public_residual: int = Field(..., description="Inputs minus outputs, as declared.")
    basis_points_total: int = Field(..., description="Sum of declared basis points.")
    leaf_count: int = Field(..., description="Declared leaf count.")
    leaves_presented: int = Field(..., description="Leaves actually presented.")
    gates: tuple[GateOutcome, ...] = Field(
        ..., description="Per-gate breakdown, in gate order."
    )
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
# The verifier — pure functions, no I/O, no secrets
# ---------------------------------------------------------------------------


def statement_digest(statement: ConservationStatement) -> bytes:
    """Return the 64-byte digest the signature covers.

    The digest is SHA-512 over the domain tag and the canonical statement
    bytes. The signature is verified over this digest, not over the raw JSON,
    so two spellings of the same statement cannot both verify.
    """
    return hashlib.sha512(STATEMENT_DOMAIN + statement.canonical_bytes()).digest()


def leaf_bytes(leaf: InputLeaf) -> bytes:
    """Return the exact leaf preimage for one input leg.

    Length-prefixed, so an ``item_id`` containing a separator cannot shift the
    boundary between fields. The project's Merkle implementation wraps this in
    its own leaf domain tag; this function does not add a second one.
    """
    return (
        _lp_str(leaf.leaf_domain_tag)
        + _lp_str(leaf.item_id)
        + _lp_int(leaf.quantized_amount)
    )


def invariant_digest(
    input_leaves: Sequence[InputLeaf],
    output_allocations: Sequence[OutputAllocation],
    public_residual: int,
) -> bytes:
    """Return the 64-byte invariant digest over the length-prefixed transcript.

    Every variable-length field is length-prefixed and every integer is fixed
    width, so the transcript has exactly one encoding per statement.
    """
    hasher = hashlib.sha512()
    hasher.update(INVARIANT_DOMAIN)
    hasher.update(_lp_int(len(input_leaves)))
    for leaf in input_leaves:
        hasher.update(_lp_str(leaf.leaf_domain_tag))
        hasher.update(_lp_str(leaf.item_id))
        hasher.update(_lp_int(leaf.quantized_amount))
    hasher.update(_lp_int(len(output_allocations)))
    for allocation in output_allocations:
        hasher.update(_lp_str(allocation.recipient_id))
        hasher.update(_lp_str(allocation.role))
        hasher.update(_lp_int(allocation.quantized_amount))
        hasher.update(_lp_int(allocation.basis_points))
    hasher.update(_lp_int(public_residual))
    return hasher.digest()


def _constant_time_equals(left: str, right: str) -> bool:
    """Compare two strings without an early exit on the first differing byte."""
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def _gate_signature(statement: ConservationStatement) -> GateOutcome:
    """GATE-00 — signature and agility binding.

    Checks the algorithm, the key class, the fingerprint, the FIPS 204 context
    and the signature itself. A DEV key verifies here but is refused at
    GATE-05, because a development key must not earn a production label.
    """
    try:
        public_key = bytes.fromhex(statement.public_key)
        signature = bytes.fromhex(statement.signature)
    except ValueError:
        return GateOutcome(
            gate="GATE-00",
            name="signature and agility binding",
            passed=False,
            detail="signature or public key is not valid hexadecimal",
        )

    try:
        fingerprint = KeyFingerprint.from_public_key(public_key).value
    except Exception:
        return GateOutcome(
            gate="GATE-00",
            name="signature and agility binding",
            passed=False,
            detail="public key is not a well-formed ML-DSA-87 key",
        )

    if fingerprint != statement.key_id:
        return GateOutcome(
            gate="GATE-00",
            name="signature and agility binding",
            passed=False,
            detail="key_id does not match the SHA-512 fingerprint of public_key",
        )

    digest = statement_digest(statement)
    if not PQCSigner.verify_signature_static(
        digest, signature, public_key, SIG_CONTEXT
    ):
        return GateOutcome(
            gate="GATE-00",
            name="signature and agility binding",
            passed=False,
            detail="ML-DSA-87 signature does not verify over the statement digest",
        )

    return GateOutcome(
        gate="GATE-00",
        name="signature and agility binding",
        passed=True,
        detail=f"ML-DSA-87 signature verified under context {SIG_CONTEXT.decode('ascii')}",
    )


def _gate_merkle(statement: ConservationStatement) -> GateOutcome:
    """GATE-01 — Merkle inclusion for every declared leaf."""
    root = statement.inputs_merkle_root
    for leaf in statement.input_leaves:
        if not verify_merkle_proof(
            leaf_bytes(leaf), list(leaf.merkle_audit_path), root
        ):
            return GateOutcome(
                gate="GATE-01",
                name="merkle inclusion",
                passed=False,
                detail=f"leaf_index {leaf.leaf_index} does not fold to inputs_merkle_root",
            )
    return GateOutcome(
        gate="GATE-01",
        name="merkle inclusion",
        passed=True,
        detail=f"{len(statement.input_leaves)} inclusion path(s) fold to the declared root",
    )


def _gate_completeness(statement: ConservationStatement) -> GateOutcome:
    """GATE-02 — leaf-set completeness over the declared set.

    Merkle inclusion proves membership. This gate is what turns a set of
    membership proofs into a claim about the declared set: every index in
    ``[0, leaf_count)`` must appear exactly once, and the number of presented
    leaves must equal ``leaf_count``. A gap means an input was omitted from the
    statement. It does NOT prove the declared set is the whole set — that
    requires an anchor this verifier does not check.
    """
    indices = [leaf.leaf_index for leaf in statement.input_leaves]
    if len(indices) != statement.leaf_count:
        return GateOutcome(
            gate="GATE-02",
            name="leaf-set completeness",
            passed=False,
            detail=(
                f"leaf_count is {statement.leaf_count} but "
                f"{len(indices)} leaf/leaves were presented"
            ),
        )
    if len(set(indices)) != len(indices):
        return GateOutcome(
            gate="GATE-02",
            name="leaf-set completeness",
            passed=False,
            detail="duplicate leaf_index values were presented",
        )
    expected = set(range(statement.leaf_count))
    missing = sorted(expected - set(indices))
    if missing:
        return GateOutcome(
            gate="GATE-02",
            name="leaf-set completeness",
            passed=False,
            detail=f"leaf_index gap: {len(missing)} index/indices not presented",
        )
    return GateOutcome(
        gate="GATE-02",
        name="leaf-set completeness",
        passed=True,
        detail=f"all {statement.leaf_count} leaf indices presented exactly once",
    )


def _gate_arithmetic(statement: ConservationStatement) -> GateOutcome:
    """GATE-03 — exact arithmetic and residual.

    Integer addition only. Every amount was already bounded at parse time, so
    this gate cannot overflow: the sum of any realistic number of legs stays
    inside a signed 64-bit accumulator.
    """
    input_total = sum(leaf.quantized_amount for leaf in statement.input_leaves)
    output_total = sum(
        allocation.quantized_amount for allocation in statement.output_allocations
    )
    basis_total = sum(
        allocation.basis_points for allocation in statement.output_allocations
    )

    if input_total - output_total != statement.public_residual:
        return GateOutcome(
            gate="GATE-03",
            name="exact arithmetic and residual",
            passed=False,
            detail="declared public_residual does not equal inputs minus outputs",
        )
    if statement.public_residual != 0:
        return GateOutcome(
            gate="GATE-03",
            name="exact arithmetic and residual",
            passed=False,
            detail=(
                f"public_residual is {statement.public_residual}; a non-zero "
                "residual is refused unless independently bound"
            ),
        )
    if basis_total != BASIS_POINTS_TOTAL:
        return GateOutcome(
            gate="GATE-03",
            name="exact arithmetic and residual",
            passed=False,
            detail=(
                f"basis_points sum to {basis_total}, expected {BASIS_POINTS_TOTAL}"
            ),
        )
    return GateOutcome(
        gate="GATE-03",
        name="exact arithmetic and residual",
        passed=True,
        detail="inputs equal outputs, residual is zero, basis points sum to 10000",
    )


def _gate_invariant(statement: ConservationStatement) -> GateOutcome:
    """GATE-04 — invariant digest binding.

    The digest is recomputed from the fields and compared in constant time. A
    carried digest is never trusted: it is an attacker-controlled assertion
    until it has been recomputed.
    """
    recomputed = invariant_digest(
        statement.input_leaves,
        statement.output_allocations,
        statement.public_residual,
    ).hex()
    if not _constant_time_equals(recomputed, statement.invariant_digest):
        return GateOutcome(
            gate="GATE-04",
            name="invariant digest binding",
            passed=False,
            detail="invariant_digest does not match the recomputed transcript",
        )
    return GateOutcome(
        gate="GATE-04",
        name="invariant digest binding",
        passed=True,
        detail="invariant_digest recomputed from fields and matched",
    )


def _gate_sovereignty(statement: ConservationStatement) -> GateOutcome:
    """GATE-05 — key class and label.

    Only a PROD key may earn the MLDSA87 label. A DEV key verifies but is
    refused here, because a development key presented as production is a
    downgrade vector. The label is recomputed by the verifier and never echoed
    from the statement.
    """
    if statement.key_class != "PROD":
        return GateOutcome(
            gate="GATE-05",
            name="key class and label",
            passed=False,
            detail=(
                f"key_class is {statement.key_class!r}; only a PROD key can "
                "earn the MLDSA87 label"
            ),
        )
    if statement.evidence_label != "MLDSA87":
        return GateOutcome(
            gate="GATE-05",
            name="key class and label",
            passed=False,
            detail=(
                "the statement did not claim MLDSA87; a receipt that does not "
                "claim the label cannot earn it"
            ),
        )
    return GateOutcome(
        gate="GATE-05",
        name="key class and label",
        passed=True,
        detail="PROD key, label claimed and recomputed by the verifier",
    )


def verify_conservation(statement: ConservationStatement) -> ConservationVerdict:
    """Run every gate and return the verdict. Pure: no I/O, no secrets.

    A failed gate is a normal result, not an exception. The caller turns this
    into HTTP 200 with ``verified: false``.
    """
    gates = (
        _gate_signature(statement),
        _gate_merkle(statement),
        _gate_completeness(statement),
        _gate_arithmetic(statement),
        _gate_invariant(statement),
        _gate_sovereignty(statement),
    )

    all_passed = all(gate.passed for gate in gates)

    # Completeness is NOT claimed. Merkle inclusion proves membership, not that
    # no input was omitted. An issuer who drops a large input and presents the
    # remainder produces a statement that balances and verifies. Excluding
    # omission requires the input root to be bound to an anchor the verifier
    # checks cryptographically, and no such check exists yet. Until it does,
    # this field is false on every response, whatever the statement declares
    # about its own root.
    completeness_bound = False

    if all_passed:
        evidence_label = "MLDSA87"
        completeness_note = (
            "signature, Merkle membership, exact arithmetic and invariant "
            "digest all verified. Completeness is NOT claimed: omission of an "
            "input is not excluded, because the input root is not bound to an "
            "anchor this verifier checks. Do not read this as 'the whole set "
            "conserved'."
        )
    else:
        evidence_label = "NONE"
        completeness_note = "at least one gate failed; no evidence claim is made"

    input_total = sum(leaf.quantized_amount for leaf in statement.input_leaves)
    output_total = sum(
        allocation.quantized_amount for allocation in statement.output_allocations
    )
    basis_total = sum(
        allocation.basis_points for allocation in statement.output_allocations
    )

    return ConservationVerdict(
        statement_digest=statement_digest(statement).hex(),
        verified=all_passed,
        evidence_label=evidence_label,
        pq_claim=evidence_label == "MLDSA87",
        zero_knowledge=False,
        completeness_bound=completeness_bound,
        completeness_note=completeness_note,
        key_class=statement.key_class,
        key_id=statement.key_id,
        input_total=input_total,
        output_total=output_total,
        public_residual=statement.public_residual,
        basis_points_total=basis_total,
        leaf_count=statement.leaf_count,
        leaves_presented=len(statement.input_leaves),
        gates=gates,
        anchored=False,
        block_number=None,
    )


# ---------------------------------------------------------------------------
# Verdict cache
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CacheKey:
    """Identity of a verdict. The statement digest is the whole identity."""

    statement_digest: str


@dataclass
class _CacheEntry:
    """One cached verdict and the monotonic deadline it expires at."""

    verdict: ConservationVerdict
    expires_at: float


class VerdictCache:
    """Bounded TTL cache keyed by statement digest.

    A cache hit is only possible for a byte-identical statement, because the
    key is the digest of the canonical bytes. Two spellings of the same
    statement produce the same digest and therefore the same verdict, which is
    the intended behaviour: the canonical form is the identity.
    """

    def __init__(self, ttl_seconds: float, max_entries: int) -> None:
        self._ttl = ttl_seconds
        self._max = max_entries
        self._entries: dict[CacheKey, _CacheEntry] = {}

    def get(
        self, key: CacheKey, now: Optional[float] = None
    ) -> Optional[ConservationVerdict]:
        """Return a live cached verdict, or None. Expired entries are dropped."""
        current = time.monotonic() if now is None else now
        entry = self._entries.get(key)
        if entry is None:
            return None
        if entry.expires_at <= current:
            del self._entries[key]
            return None
        # Refresh recency for the LRU eviction order.
        del self._entries[key]
        self._entries[key] = entry
        return entry.verdict

    def put(
        self,
        key: CacheKey,
        verdict: ConservationVerdict,
        now: Optional[float] = None,
    ) -> None:
        """Store a verdict, evicting the least recently used entry when full."""
        current = time.monotonic() if now is None else now
        self._entries.pop(key, None)
        self._entries[key] = _CacheEntry(
            verdict=verdict, expires_at=current + self._ttl
        )
        while len(self._entries) > self._max:
            oldest = next(iter(self._entries))
            del self._entries[oldest]

    def clear(self) -> None:
        """Drop every entry. Used by tests and by a configuration reload."""
        self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)


CACHE: Final[VerdictCache] = VerdictCache(
    SETTINGS.cache_ttl_seconds, SETTINGS.cache_max_entries
)


# ---------------------------------------------------------------------------
# Response builders
# ---------------------------------------------------------------------------


def build_error_response(error: VerifyRouterError, request_id: str) -> JSONResponse:
    """Turn a modelled failure into the error envelope. Never leaks internals."""
    envelope = ErrorEnvelope(
        error=ErrorDetail(
            code=error.code,
            message=error.message,
            request_id=request_id,
            details=error.details,
        )
    )
    return JSONResponse(
        status_code=error.http_status,
        content=envelope.model_dump(mode="json"),
    )


def build_verdict_response(
    verdict: ConservationVerdict, request_id: str
) -> JSONResponse:
    """Turn a verdict into a 200 response. A rejection is still a 200."""
    body = verdict.model_dump(mode="json")
    body["request_id"] = request_id
    return JSONResponse(status_code=status.HTTP_200_OK, content=body)


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

router = APIRouter(prefix="/verify", tags=["verify"])


@router.get(
    "/revocation-list",
    summary="Serve the signed revocation bundle (public evidence)",
)
async def get_revocation_list() -> JSONResponse:
    """Serve every held revocation list in wire form.

    Each list carries its own Genesis ML-DSA-87 signature; a stranger
    verifies it from these fields alone against the Genesis public key
    obtained out-of-band. The wrapper adds no trust. Per-plane expiry is
    reported honestly — an expired list is served as public evidence but
    flagged, never presented as current clearance. GET is a safe method;
    no allowlist entry is needed and none is added.
    """
    from harmos.lib.revocation_store import STORE, RevocationStoreError
    try:
        document = STORE.bundle_document()
    except RevocationStoreError as exc:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"error": "revocation store unavailable", "detail": str(exc)},
        )
    if not document["planes"]:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"error": "revocation store not initialized"},
        )
    return JSONResponse(status_code=200, content=document)

@router.get(
    "/revocation-status",
    summary="Revocation bundle expiry status (operational)",
)
async def revocation_status() -> dict:
    """Per-plane revocation bundle expiry for operational monitoring.

    Public by design: timings and sequence numbers only — no keys, no
    entries, no signatures. An expired bundle fails closed at boot;
    this surface warns before that happens (S9-39).
    """
    from harmos.lib.revocation_store import STORE

    return STORE.expiry_status()


@router.post(
    CONSERVATION_ROUTE,
    summary="Submit a signed conservation statement and receive a verdict",
    response_model=ConservationVerdict,
    responses={
        422: {"model": ErrorEnvelope, "description": "Malformed statement."},
        500: {"model": ErrorEnvelope, "description": "Internal failure."},
    },
)
@limiter.limit(conservation_rate_limit)
async def submit_conservation(
    request: Request,
    response: Response,
    statement: ConservationStatement,
) -> JSONResponse:
    """Verify one signed conservation statement.

    The body is parsed and validated by Pydantic before this function runs, so
    a malformed statement never reaches the verifier. A statement that parses
    but fails a gate is a 200 with ``verified: false`` and a per-gate
    breakdown — a rejection is a normal answer, not an error.
    """
    request_id = request_correlation_id(request)
    started = time.monotonic()

    try:
        digest_hex = statement_digest(statement).hex()
        key = CacheKey(statement_digest=digest_hex)
        cached = CACHE.get(key)
        if cached is not None:
            log_event(
                "verify.conservation.cache_hit",
                request_id,
                statement_digest=digest_hex[:16],
            )
            METRICS.record(200, "cache_hit", time.monotonic() - started)
            return build_verdict_response(cached, request_id)

        verdict = verify_conservation(statement)
        CACHE.put(key, verdict)

        log_event(
            "verify.conservation.verdict",
            request_id,
            statement_digest=digest_hex[:16],
            verified=verdict.verified,
            evidence_label=verdict.evidence_label,
            completeness_bound=verdict.completeness_bound,
            key_class=verdict.key_class,
            leaves=verdict.leaves_presented,
        )
        METRICS.record(
            200,
            "verified" if verdict.verified else "rejected",
            time.monotonic() - started,
        )
        return build_verdict_response(verdict, request_id)

    except VerifyRouterError as error:
        log_warning(
            "verify.conservation.error",
            request_id,
            code=error.code,
            status=error.http_status,
        )
        METRICS.record(error.http_status, error.code, time.monotonic() - started)
        return build_error_response(error, request_id)

    except Exception:
        LOG.exception("verify.conservation.unexpected request_id=%s", request_id)
        unexpected = UnexpectedVerifyError(
            "the verification surface failed unexpectedly"
        )
        METRICS.record(500, unexpected.code, time.monotonic() - started)
        return build_error_response(unexpected, request_id)


def describe_router() -> list[dict[str, Any]]:
    """Return a machine-readable description of this router's surface.

    Consumed by the manifest and the plane registry. One entry per route, and
    the entry names the evidence label the route can emit so a reader never has
    to infer it.
    """
    return [
        {
            "method": "POST",
            "path": "/v1/verify" + CONSERVATION_ROUTE,
            "summary": "Submit a signed conservation statement and receive a verdict",
            "rate_limited": True,
            "evidence_labels": sorted(EVIDENCE_LABELS),
            "zero_knowledge": False,
            "anchored": False,
        },
        {
            "method": "GET",
            "path": "/v1/verify/revocation-list",
            "summary": "Serve the signed revocation bundle (public evidence)",
            "rate_limited": False,
            "evidence_labels": ["MLDSA87"],
            "zero_knowledge": False,
            "anchored": False,
        },
    ]


# ---------------------------------------------------------------------------
# Self-tests
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SelfTestResult:
    """One self-test outcome."""

    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class SelfTestReport:
    """The full self-test report."""

    results: tuple[SelfTestResult, ...]

    @property
    def passed(self) -> bool:
        """True only when every self-test passed."""
        return all(result.passed for result in self.results)

    @property
    def failures(self) -> tuple[SelfTestResult, ...]:
        """The self-tests that failed."""
        return tuple(result for result in self.results if not result.passed)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable report so CI can publish it."""
        return {
            "passed": self.passed,
            "total": len(self.results),
            "failed": len(self.failures),
            "results": [
                {"name": result.name, "passed": result.passed, "detail": result.detail}
                for result in self.results
            ],
        }


def _expect(condition: bool, detail: str) -> str:
    """Return an empty string when ``condition`` holds, else the failure detail."""
    return "" if condition else detail


def _test_signer() -> PQCSigner:
    """Build an ephemeral signer for self-tests.

    The seed is generated per run and never written anywhere. A seed literal in
    source is a custody defect, and a round-trip test does not need a fixed
    vector to prove that signing and verification agree.
    """
    return PQCSigner.from_seed(os.urandom(32).hex())


def _merkle_fixture(amounts: Sequence[int]) -> tuple[tuple[InputLeaf, ...], str]:
    """Build leaves and a real Merkle root over their preimages.

    The tree is the project's single Merkle implementation — odd-node
    promotion, domain-separated tags, 64-byte digests. No second tree is
    introduced for the test.
    """
    leaves = tuple(
        InputLeaf(
            leaf_index=index,
            leaf_domain_tag="HARMOS:LEAF:ESCROW_IN:v1",
            item_id=f"tx_in_{index:02d}",
            quantized_amount=amount,
            merkle_audit_path=(),
        )
        for index, amount in enumerate(amounts)
    )
    tree = MerkleTree([leaf_bytes(leaf) for leaf in leaves])
    root = tree.root_hex
    with_paths = tuple(
        leaf.model_copy(
            update={
                "merkle_audit_path": tuple(
                    (side, sibling.hex()) for side, sibling in tree.get_proof(index)
                )
            }
        )
        for index, leaf in enumerate(leaves)
    )
    return with_paths, root


def _signed_statement(
    *,
    amounts: Sequence[int] = (1_000,),
    root_source: str = "ISSUER_DECLARED",
    anchor_record_id: str = "",
    signer: Optional[PQCSigner] = None,
    key_class: str = "PROD",
) -> ConservationStatement:
    """Build a fully signed, fully proven statement for end-to-end self-tests.

    The signature covers the canonical statement bytes, which exclude the
    signature and public key fields — so the digest is stable across the
    placeholder-to-real signature swap.
    """
    signer = signer or _test_signer()
    leaves, root = _merkle_fixture(amounts)
    total = sum(amounts)
    outputs = (
        OutputAllocation(
            recipient_id="party_a",
            role="BENEFICIARY",
            quantized_amount=total,
            basis_points=BASIS_POINTS_TOTAL,
        ),
    )
    draft = ConservationStatement(
        schema_version=SCHEMA_VERSION,
        alg_id=ALGORITHM_NAME,
        alg_version=1,
        key_class=key_class,
        key_id=signer.fingerprint,
        fips204_context=SIG_CONTEXT.decode("ascii"),
        digest_algorithm=DIGEST_ALGORITHM_NAME,
        arithmetic_domain=ARITHMETIC_DOMAIN,
        input_root_source=root_source,
        anchor_record_id=anchor_record_id,
        inputs_merkle_root=root,
        leaf_count=len(leaves),
        input_leaves=leaves,
        output_allocations=outputs,
        public_residual=0,
        invariant_digest=invariant_digest(leaves, outputs, 0).hex(),
        evidence_label="MLDSA87",
        signature="0" * (SIGNATURE_BYTES * 2),
        public_key=signer.public_key_hex,
    )
    signature = signer.sign(statement_digest(draft), SIG_CONTEXT)
    return draft.model_copy(update={"signature": signature})


def _fixture_statement(
    *,
    leaf_indices: Sequence[int],
    leaf_count: int,
    residual: int = 0,
) -> ConservationStatement:
    """Build a statement for gate-level self-tests.

    The signature is a placeholder, so GATE-00 fails. That is exactly what the
    gate-level self-tests want: they assert one gate's behaviour, not the whole
    verdict.
    """
    leaves = tuple(
        InputLeaf(
            leaf_index=index,
            leaf_domain_tag="HARMOS:LEAF:ESCROW_IN:v1",
            item_id=f"tx_in_{index:02d}",
            quantized_amount=1_000,
            merkle_audit_path=(),
        )
        for index in leaf_indices
    )
    outputs = (
        OutputAllocation(
            recipient_id="party_a",
            role="BENEFICIARY",
            quantized_amount=1_000 * len(leaves) - residual,
            basis_points=BASIS_POINTS_TOTAL,
        ),
    )
    digest = invariant_digest(leaves, outputs, residual).hex()
    return ConservationStatement(
        schema_version=SCHEMA_VERSION,
        alg_id=ALGORITHM_NAME,
        alg_version=1,
        key_class="PROD",
        key_id="0" * 16,
        fips204_context=SIG_CONTEXT.decode("ascii"),
        digest_algorithm=DIGEST_ALGORITHM_NAME,
        arithmetic_domain=ARITHMETIC_DOMAIN,
        input_root_source="ISSUER_DECLARED",
        anchor_record_id="",
        inputs_merkle_root="0" * 128,
        leaf_count=leaf_count,
        input_leaves=leaves,
        output_allocations=outputs,
        public_residual=residual,
        invariant_digest=digest,
        evidence_label="MLDSA87",
        signature="0" * (SIGNATURE_BYTES * 2),
        public_key="0" * (PUBLIC_KEY_BYTES * 2),
    )


def _selftest_digest_shape() -> SelfTestResult:
    """A digest is 128 lowercase hex characters and nothing else."""
    failure = (
        _expect(is_valid_digest("0" * 128), "128 hex rejected")
        or _expect(not is_valid_digest("0" * 127), "127 hex accepted")
        or _expect(not is_valid_digest("A" * 128), "uppercase accepted")
        or _expect(not is_valid_digest("g" * 128), "non-hex accepted")
    )
    return SelfTestResult("digest_shape", not failure, failure or "digest shape holds")


def _selftest_length_prefix() -> SelfTestResult:
    """Length prefixes make the transcript unambiguous."""
    failure = (
        _expect(_lp(b"ab") == b"\x00\x00\x00\x02ab", "length prefix wrong")
        or _expect(_lp(b"") == b"\x00\x00\x00\x00", "empty prefix wrong")
        or _expect(
            _lp(b"a") + _lp(b"bc") != _lp(b"ab") + _lp(b"c"),
            "length prefix is ambiguous",
        )
    )
    return SelfTestResult(
        "length_prefix", not failure, failure or "length prefixes are unambiguous"
    )


def _selftest_leaf_bytes_deterministic() -> SelfTestResult:
    """The same leaf always produces the same preimage."""
    leaf = InputLeaf(
        leaf_index=0,
        leaf_domain_tag="HARMOS:LEAF:ESCROW_IN:v1",
        item_id="tx_in_01",
        quantized_amount=10_000_000_000,
        merkle_audit_path=(),
    )
    failure = _expect(
        leaf_bytes(leaf) == leaf_bytes(leaf), "leaf preimage is not deterministic"
    )
    return SelfTestResult(
        "leaf_bytes_deterministic",
        not failure,
        failure or "leaf preimage is deterministic",
    )


def _selftest_invariant_digest_deterministic() -> SelfTestResult:
    """The same statement always produces the same invariant digest."""
    leaves = (
        InputLeaf(
            leaf_index=0,
            leaf_domain_tag="HARMOS:LEAF:ESCROW_IN:v1",
            item_id="tx_in_01",
            quantized_amount=10_000_000_000,
            merkle_audit_path=(),
        ),
    )
    outputs = (
        OutputAllocation(
            recipient_id="party_a",
            role="BENEFICIARY",
            quantized_amount=10_000_000_000,
            basis_points=10_000,
        ),
    )
    first = invariant_digest(leaves, outputs, 0)
    second = invariant_digest(leaves, outputs, 0)
    failure = (
        _expect(first == second, "invariant digest is not deterministic")
        or _expect(len(first) == DIGEST_BYTES, "invariant digest is not 64 bytes")
    )
    return SelfTestResult(
        "invariant_digest_deterministic",
        not failure,
        failure or "invariant digest is deterministic and 64 bytes",
    )


def _selftest_amount_bounds() -> SelfTestResult:
    """Amounts outside [0, 2^62-1] are refused at parse time."""
    failure = ""
    try:
        InputLeaf(
            leaf_index=0,
            leaf_domain_tag="HARMOS:LEAF:ESCROW_IN:v1",
            item_id="x",
            quantized_amount=MAX_AMOUNT + 1,
            merkle_audit_path=(),
        )
        failure = "amount above MAX_AMOUNT accepted"
    except ValidationError:
        pass
    if not failure:
        try:
            InputLeaf(
                leaf_index=0,
                leaf_domain_tag="HARMOS:LEAF:ESCROW_IN:v1",
                item_id="x",
                quantized_amount=-1,
                merkle_audit_path=(),
            )
            failure = "negative amount accepted"
        except ValidationError:
            pass
    return SelfTestResult(
        "amount_bounds", not failure, failure or "amount bounds are enforced"
    )


def _selftest_digest_algorithm_required() -> SelfTestResult:
    """A statement without digest_algorithm is refused at parse time."""
    base = _fixture_statement(leaf_indices=(0,), leaf_count=1)
    payload = base.model_dump()
    payload.pop("digest_algorithm", None)
    failure = ""
    try:
        ConservationStatement(**payload)
        failure = "a statement without digest_algorithm was accepted"
    except ValidationError:
        pass
    if not failure:
        payload["digest_algorithm"] = "SHA-256"
        try:
            ConservationStatement(**payload)
            failure = "a SHA-256 digest_algorithm was accepted"
        except ValidationError:
            pass
    return SelfTestResult(
        "digest_algorithm_required",
        not failure,
        failure or "digest_algorithm is required and must be SHA-512",
    )


def _selftest_completeness_gap_detected() -> SelfTestResult:
    """A missing leaf index fails GATE-02."""
    statement = _fixture_statement(leaf_indices=(0, 2), leaf_count=3)
    gate = _gate_completeness(statement)
    failure = _expect(not gate.passed, "a leaf-index gap was accepted")
    return SelfTestResult(
        "completeness_gap_detected",
        not failure,
        failure or "a leaf-index gap is refused",
    )


def _selftest_completeness_duplicate_detected() -> SelfTestResult:
    """A duplicated leaf index fails GATE-02."""
    statement = _fixture_statement(leaf_indices=(0, 0), leaf_count=2)
    gate = _gate_completeness(statement)
    failure = _expect(not gate.passed, "a duplicate leaf index was accepted")
    return SelfTestResult(
        "completeness_duplicate_detected",
        not failure,
        failure or "a duplicate leaf index is refused",
    )


def _selftest_residual_nonzero_refused() -> SelfTestResult:
    """A non-zero residual fails GATE-03."""
    statement = _fixture_statement(leaf_indices=(0,), leaf_count=1, residual=1)
    gate = _gate_arithmetic(statement)
    failure = _expect(not gate.passed, "a non-zero residual was accepted")
    return SelfTestResult(
        "residual_nonzero_refused",
        not failure,
        failure or "a non-zero residual is refused",
    )


def _selftest_invariant_mismatch_refused() -> SelfTestResult:
    """A carried invariant digest that does not recompute fails GATE-04."""
    statement = _fixture_statement(leaf_indices=(0,), leaf_count=1)
    tampered = statement.model_copy(update={"invariant_digest": "0" * 128})
    gate = _gate_invariant(tampered)
    failure = _expect(not gate.passed, "a mismatched invariant digest was accepted")
    return SelfTestResult(
        "invariant_mismatch_refused",
        not failure,
        failure or "a mismatched invariant digest is refused",
    )


def _selftest_label_never_echoed() -> SelfTestResult:
    """A statement that does not claim MLDSA87 cannot earn it."""
    statement = _fixture_statement(leaf_indices=(0,), leaf_count=1)
    tampered = statement.model_copy(update={"evidence_label": "NONE"})
    gate = _gate_sovereignty(tampered)
    failure = _expect(not gate.passed, "a statement claiming NONE earned MLDSA87")
    return SelfTestResult(
        "label_never_echoed",
        not failure,
        failure or "a statement that does not claim the label cannot earn it",
    )


def _selftest_dev_key_refused() -> SelfTestResult:
    """A DEV key verifies but cannot earn the production label."""
    statement = _signed_statement(key_class="DEV")
    gate = _gate_sovereignty(statement)
    failure = _expect(not gate.passed, "a DEV key earned the MLDSA87 label")
    return SelfTestResult(
        "dev_key_refused",
        not failure,
        failure or "a DEV key is refused at GATE-05",
    )


def _selftest_zero_knowledge_always_false() -> SelfTestResult:
    """This surface never claims zero-knowledge."""
    statement = _signed_statement()
    verdict = verify_conservation(statement)
    failure = _expect(
        verdict.zero_knowledge is False, "zero_knowledge was not false"
    )
    return SelfTestResult(
        "zero_knowledge_always_false",
        not failure,
        failure or "zero_knowledge is always false",
    )


def _selftest_anchored_always_false() -> SelfTestResult:
    """Anchoring is not live, so the verdict never claims it."""
    statement = _signed_statement()
    verdict = verify_conservation(statement)
    failure = (
        _expect(verdict.anchored is False, "anchored was not false")
        or _expect(verdict.block_number is None, "block_number was not null")
    )
    return SelfTestResult(
        "anchored_always_false",
        not failure,
        failure or "anchored is false and block_number is null",
    )


def _selftest_cache_round_trip() -> SelfTestResult:
    """A stored verdict is returned until it expires."""
    cache = VerdictCache(ttl_seconds=60.0, max_entries=4)
    statement = _signed_statement()
    verdict = verify_conservation(statement)
    key = CacheKey(statement_digest=verdict.statement_digest)
    cache.put(key, verdict, now=0.0)
    failure = _expect(cache.get(key, now=1.0) is verdict, "cache miss after put")
    return SelfTestResult(
        "cache_round_trip", not failure, failure or "cache round trip holds"
    )


def _selftest_cache_expiry() -> SelfTestResult:
    """An expired verdict is not returned."""
    cache = VerdictCache(ttl_seconds=10.0, max_entries=4)
    statement = _signed_statement()
    verdict = verify_conservation(statement)
    key = CacheKey(statement_digest=verdict.statement_digest)
    cache.put(key, verdict, now=0.0)
    failure = _expect(cache.get(key, now=11.0) is None, "expired verdict returned")
    return SelfTestResult(
        "cache_expiry", not failure, failure or "expired verdicts are dropped"
    )


def _selftest_cache_lru() -> SelfTestResult:
    """The least recently used entry is evicted when the cache is full."""
    cache = VerdictCache(ttl_seconds=60.0, max_entries=2)
    statement = _signed_statement()
    verdict = verify_conservation(statement)
    first = CacheKey(statement_digest="a" * 128)
    second = CacheKey(statement_digest="b" * 128)
    third = CacheKey(statement_digest="c" * 128)
    cache.put(first, verdict, now=0.0)
    cache.put(second, verdict, now=0.0)
    cache.get(first, now=1.0)
    cache.put(third, verdict, now=2.0)
    failure = (
        _expect(cache.get(first, now=3.0) is verdict, "recently used entry evicted")
        or _expect(cache.get(second, now=3.0) is None, "stale entry survived")
    )
    return SelfTestResult(
        "cache_lru", not failure, failure or "LRU eviction holds"
    )


def _selftest_correlation_id_bounds() -> SelfTestResult:
    """A hostile correlation id is replaced, not echoed."""

    class _Headers:
        def __init__(self, value: str) -> None:
            self._value = value

        def get(self, key: str, default: str = "") -> str:
            return self._value if key == CORRELATION_HEADER else default

    class _Request:
        def __init__(self, value: str) -> None:
            self.headers = _Headers(value)

    good = request_correlation_id(_Request("abc-123"))  # type: ignore[arg-type]
    bad = request_correlation_id(_Request("bad\nvalue"))  # type: ignore[arg-type]
    failure = (
        _expect(good == "abc-123", "a valid correlation id was not honoured")
        or _expect(bad != "bad\nvalue", "a hostile correlation id was echoed")
        or _expect(len(bad) == 32, "a generated correlation id is not 32 hex chars")
    )
    return SelfTestResult(
        "correlation_id_bounds",
        not failure,
        failure or "correlation ids are bounded and hostile values replaced",
    )


def _selftest_error_envelope_shape() -> SelfTestResult:
    """Every modelled error produces the same envelope shape."""
    error = InvalidDigestError("digest must be 128 hex characters")
    response = build_error_response(error, "req-1")
    failure = _expect(response.status_code == 422, "wrong status for a 422 error")
    return SelfTestResult(
        "error_envelope_shape",
        not failure,
        failure or "error envelope shape holds",
    )


def _selftest_router_declares_one_rate_limited_route() -> SelfTestResult:
    """The router declares exactly two routes; exactly one is rate limited.

    POST /verify/conservation is the rate-limited submission surface.
    GET /verify/revocation-list serves public signed evidence (safe method,
    no state change) and must be declared with the MLDSA87 label. Any
    third route, a missing route, or an unrate-limited POST fails here.
    """
    described = describe_router()
    by_key = {(e["method"], e["path"]): e for e in described}
    post = by_key.get(("POST", "/v1/verify/conservation"))
    get = by_key.get(("GET", "/v1/verify/revocation-list"))
    failure = (
        _expect(len(described) == 2, f"expected 2 routes, found {len(described)}")
        or _expect(post is not None, "conservation POST is not declared")
        or _expect(get is not None, "revocation-list GET is not declared")
        or _expect(post["rate_limited"] is True, "the POST route is not rate limited")
        or _expect(get["rate_limited"] is False, "the GET evidence route must not claim rate limiting")
        or _expect(get["evidence_labels"] == ["MLDSA87"], "GET evidence label must be MLDSA87")
        or _expect(sum(1 for e in described if e["rate_limited"]) == 1,
                   "exactly one route may be rate limited")
    )
    return SelfTestResult(
        "router_declares_one_rate_limited_route",
        not failure,
        failure or "two routes declared; exactly the conservation POST is rate limited",
    )


def _selftest_mldsa_87_round_trip() -> SelfTestResult:
    """A real ML-DSA-87 signature over a statement digest verifies."""
    statement = _signed_statement()
    gate = _gate_signature(statement)
    failure = _expect(gate.passed, gate.detail)
    return SelfTestResult(
        "mldsa_87_round_trip",
        not failure,
        failure or "real ML-DSA-87 signature verified under the receipts context",
    )


def _selftest_mldsa_87_tampered_signature() -> SelfTestResult:
    """Flipping one signature byte must fail GATE-00."""
    statement = _signed_statement()
    raw = bytearray(bytes.fromhex(statement.signature))
    raw[0] ^= 0x01
    tampered = statement.model_copy(update={"signature": raw.hex()})
    gate = _gate_signature(tampered)
    failure = _expect(not gate.passed, "a tampered signature was accepted")
    return SelfTestResult(
        "mldsa_87_tampered_signature",
        not failure,
        failure or "a single flipped signature byte is refused",
    )


def _selftest_mldsa_87_wrong_context() -> SelfTestResult:
    """A signature made under another FIPS 204 context must not verify.

    This is the cross-plane replay control: a conservation signature can never
    be replayed as an escrow signature, because the context is bound inside the
    lattice signature itself.
    """
    signer = _test_signer()
    statement = _signed_statement(signer=signer)
    other = signer.sign(
        statement_digest(statement), b"HARMOS-SIG-V2:escrow:conservation"
    )
    tampered = statement.model_copy(update={"signature": other})
    gate = _gate_signature(tampered)
    failure = _expect(not gate.passed, "a cross-context signature was accepted")
    return SelfTestResult(
        "mldsa_87_wrong_context",
        not failure,
        failure or "a signature from another plane's context is refused",
    )


def _selftest_mldsa_87_wrong_key() -> SelfTestResult:
    """A signature verified against a different key must fail."""
    statement = _signed_statement()
    other = _test_signer()
    tampered = statement.model_copy(
        update={"public_key": other.public_key_hex, "key_id": other.fingerprint}
    )
    gate = _gate_signature(tampered)
    failure = _expect(not gate.passed, "a signature verified under the wrong key")
    return SelfTestResult(
        "mldsa_87_wrong_key",
        not failure,
        failure or "a signature presented with the wrong key is refused",
    )


def _selftest_key_id_mismatch() -> SelfTestResult:
    """A key_id that does not match the public key fingerprint fails."""
    statement = _signed_statement()
    tampered = statement.model_copy(update={"key_id": "0" * 16})
    gate = _gate_signature(tampered)
    failure = _expect(not gate.passed, "a mismatched key_id was accepted")
    return SelfTestResult(
        "key_id_mismatch",
        not failure,
        failure or "a key_id that does not match its public key is refused",
    )


def _selftest_merkle_inclusion_positive() -> SelfTestResult:
    """A real inclusion path folds to the real root."""
    statement = _signed_statement(amounts=(1_000, 2_000, 3_000))
    gate = _gate_merkle(statement)
    failure = _expect(gate.passed, gate.detail)
    return SelfTestResult(
        "merkle_inclusion_positive",
        not failure,
        failure or "three real inclusion paths fold to the declared root",
    )


def _selftest_merkle_leaf_tamper() -> SelfTestResult:
    """Changing an amount breaks its inclusion path."""
    statement = _signed_statement(amounts=(1_000, 2_000))
    leaves = list(statement.input_leaves)
    leaves[0] = leaves[0].model_copy(update={"quantized_amount": 999})
    tampered = statement.model_copy(update={"input_leaves": tuple(leaves)})
    gate = _gate_merkle(tampered)
    failure = _expect(not gate.passed, "a tampered leaf still folded to the root")
    return SelfTestResult(
        "merkle_leaf_tamper",
        not failure,
        failure or "a leaf whose amount was changed no longer folds to the root",
    )


def _selftest_merkle_sibling_swap() -> SelfTestResult:
    """Swapping two sibling digests breaks the path."""
    statement = _signed_statement(amounts=(1_000, 2_000, 3_000, 4_000))
    leaves = list(statement.input_leaves)
    path = list(leaves[0].merkle_audit_path)
    if len(path) < 2:
        return SelfTestResult(
            "merkle_sibling_swap", False, "fixture path too short to swap"
        )
    (side_a, digest_a), (side_b, digest_b) = path[0], path[1]
    path[0], path[1] = (side_a, digest_b), (side_b, digest_a)
    leaves[0] = leaves[0].model_copy(update={"merkle_audit_path": tuple(path)})
    tampered = statement.model_copy(update={"input_leaves": tuple(leaves)})
    gate = _gate_merkle(tampered)
    failure = _expect(not gate.passed, "a swapped sibling path was accepted")
    return SelfTestResult(
        "merkle_sibling_swap",
        not failure,
        failure or "a path with swapped sibling digests is refused",
    )


def _selftest_domain_separation() -> SelfTestResult:
    """Leaf and node hashes never collide for the same input."""
    payload = b"\x00" * DIGEST_BYTES
    failure = _expect(
        leaf_hash(payload) != node_hash(payload, payload),
        "leaf and node hashes collide",
    )
    return SelfTestResult(
        "domain_separation",
        not failure,
        failure or "leaf and node hashes are domain-separated",
    )


def _selftest_full_verdict_anchored() -> SelfTestResult:
    """A signed, proven statement earns MLDSA87 — and claims no completeness."""
    statement = _signed_statement(
        root_source="ANCHORED_EPOCH", anchor_record_id="anchor-0001"
    )
    verdict = verify_conservation(statement)
    failure = (
        _expect(verdict.verified, "a valid statement did not verify")
        or _expect(
            verdict.evidence_label == "MLDSA87",
            f"label was {verdict.evidence_label}",
        )
        or _expect(verdict.pq_claim, "pq_claim was false")
        or _expect(
            verdict.completeness_bound is False,
            "completeness was claimed from an issuer-declared anchor",
        )
        or _expect(
            "omission" in verdict.completeness_note.lower(),
            "the note does not name the omission limit",
        )
    )
    return SelfTestResult(
        "full_verdict_anchored",
        not failure,
        failure or "a signed statement earns MLDSA87 and claims no completeness",
    )


def _selftest_full_verdict_unanchored() -> SelfTestResult:
    """The label is earned; completeness is refused. Both are stated."""
    statement = _signed_statement()
    verdict = verify_conservation(statement)
    failure = (
        _expect(verdict.verified, "a valid statement did not verify")
        or _expect(
            verdict.evidence_label == "MLDSA87",
            f"label was {verdict.evidence_label}",
        )
        or _expect(
            verdict.completeness_bound is False,
            "completeness was claimed without an anchor",
        )
        or _expect(
            "omission" in verdict.completeness_note.lower(),
            "the note does not name the omission limit",
        )
    )
    return SelfTestResult(
        "full_verdict_unanchored",
        not failure,
        failure or "the label is earned and completeness is refused",
    )


def run_known_answer_self_tests() -> SelfTestReport:
    """Run every self-test and return the report.

    A self-test that cannot fail is a vacuous pass. Each of these asserts a
    refusal as well as an acceptance, so a detector that stops firing shows up
    as a failure rather than as silence.
    """
    results = (
        _selftest_digest_shape(),
        _selftest_length_prefix(),
        _selftest_leaf_bytes_deterministic(),
        _selftest_invariant_digest_deterministic(),
        _selftest_amount_bounds(),
        _selftest_digest_algorithm_required(),
        _selftest_completeness_gap_detected(),
        _selftest_completeness_duplicate_detected(),
        _selftest_residual_nonzero_refused(),
        _selftest_invariant_mismatch_refused(),
        _selftest_label_never_echoed(),
        _selftest_dev_key_refused(),
        _selftest_zero_knowledge_always_false(),
        _selftest_anchored_always_false(),
        _selftest_cache_round_trip(),
        _selftest_cache_expiry(),
        _selftest_cache_lru(),
        _selftest_correlation_id_bounds(),
        _selftest_error_envelope_shape(),
        _selftest_router_declares_one_rate_limited_route(),
        _selftest_mldsa_87_round_trip(),
        _selftest_mldsa_87_tampered_signature(),
        _selftest_mldsa_87_wrong_context(),
        _selftest_mldsa_87_wrong_key(),
        _selftest_key_id_mismatch(),
        _selftest_merkle_inclusion_positive(),
        _selftest_merkle_leaf_tamper(),
        _selftest_merkle_sibling_swap(),
        _selftest_domain_separation(),
        _selftest_full_verdict_anchored(),
        _selftest_full_verdict_unanchored(),
    )
    return SelfTestReport(results=results)


def selftest_entrypoint() -> int:
    """Run the self-tests and return a process exit code.

    Exit 0 when every self-test passed, 1 otherwise. Used by ``verify_all``.
    """
    report = run_known_answer_self_tests()
    for result in report.results:
        marker = "PASS" if result.passed else "FAIL"
        print(f"{marker} {result.name}: {result.detail}")
    if report.passed:
        print(f"self-test: {len(report.results)} passed")
        return 0
    print(f"self-test: {len(report.failures)} of {len(report.results)} failed")
    return 1


if __name__ == "__main__":  # pragma: no cover - manual entry point
    raise SystemExit(selftest_entrypoint())
