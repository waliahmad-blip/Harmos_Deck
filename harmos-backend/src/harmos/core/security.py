# -*- coding: utf-8 -*-
"""
Harmos core security: envelope encryption, the password vault, the API key
lifecycle, RBAC/ABAC policy, token revocation, and the one cryptographic
engine the rest of the backend calls.

HARMOS is a receipt system for the machine economy — the court, the notary,
the escrow. An agent pays for compute; a container of roses crosses four
borders and thirty organisations; both end in a receipt sealed with a
post-quantum signature and chained into a daily fingerprint. This module is
the layer that decides who may ask, proves that what they brought is
authentic, and refuses everything it cannot prove.

The verifier is real. Every post-quantum signature check delegates to
harmos.lib.merkle.PQCSigner.verify_signature_static — real FIPS 204 lattice
verification that fails closed. This module's former verifier accepted any
signature whose first sixteen characters matched a digest anyone can
compute from the public key alone; that forgeable path is gone, along with
its name. Callers resolve to CryptographicEngine.verify_pqc_signature (the
router's post-quantum gate included), signatures are 9,254 hex characters,
public keys 5,184, and a signature commits to the domain-separated SHA-256
digest of the message — see pqc_message_digest. Sign with
CryptographicEngine.sign_pqc_message, or directly with PQCSigner over the
same 32 bytes. ML-DSA-87 signing is randomized: two signatures over one
message differ, so freshness and identity live in the digest, never in
byte-comparing signatures.

Envelope encryption is real AES-256-GCM from the installed cryptography
library. The previous implementation derived a keystream with a hand-rolled
HKDF, XOR'd it against the payload, and labelled the result
"AES-256-GCM-ENVELOPE" — the label was false and the construction was not
authenticated encryption. Both are gone. Envelopes now carry a random
data-encryption key sealed under a derived key-encryption key, and both the
payload and the sealed DEK authenticate with GCM tags that are verified
before a single byte of plaintext is returned. Envelopes written by the
retired format cannot be opened here; their label claimed a construction
they never used, and pretending otherwise would be worse than refusing.

What is enforced and what is advisory
------------------------------------

Enforced, cryptographically, fail-closed:

* envelope authenticity — AES-256-GCM tags over the payload and over the
  sealed data-encryption key. A wrong secret, a flipped bit or a truncated
  field refuses with EnvelopeAuthenticationError and releases no plaintext;
* post-quantum signature verification — real lattice verification through
  the one signer. Wrong lengths, non-hex input, non-bytes messages all
  return False; the boolean path never raises;
* password hashing — Argon2id primary with bcrypt fallback, parameters
  pinned below and unchanged from previous releases;
* API key custody — the registry stores the SHA-256 lookup hash plus
  metadata, never the raw key. The raw key exists exactly once, in the
  issue response, and every record repeats that through its custody label.

Advisory, and labelled as advisory where they appear:

* the rate limiter, brute-force lockout, token revocation registry, audit
  chain and API key registry are process-local state. A restart forgets
  revocations and lockouts until the caller persists them; backing these
  with Redis or the database is the deployer's job, not this module's
  claim;
* the audit chain is tamper-evident within a bounded in-memory buffer — it
  is not a durable ledger;
* master key custody is IN_MEMORY_SOFTWARE_CUSTODY — a Python dict, not an
  HSM — and every rotation record says so.

Usage
-----

Verification fails closed and needs no signing key to run:

>>> CryptographicEngine.verify_pqc_signature("00" * 2592, b"receipt body", "00" * 4627)
False
>>> CryptographicEngine.verify_pqc_signature("0x" + "00" * 2592, b"receipt body", "00" * 4627)
False
>>> CryptographicEngine.verify_pqc_signature("short", b"msg", "shorter")
False

Envelope round trip, sealed and opened with real AES-256-GCM:

>>> envelope = CryptographicEngine.encrypt_envelope(b"escrow instructions", "unit-test-kek")
>>> envelope["algorithm"]
'AES-256-GCM'
>>> CryptographicEngine.decrypt_envelope(envelope, "unit-test-kek")
b'escrow instructions'
>>> try:
...     CryptographicEngine.decrypt_envelope(envelope, "wrong-secret")
... except EnvelopeAuthenticationError:
...     print("refused")
refused

RBAC inheritance is plain data and behaves like it:

>>> check_permission("Operator Tier", "audit_read")
True
>>> check_permission("Autonomous Agent", "users_manage")
False

And signing without a configured key is refused, never invented:

>>> import os
>>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
>>> try:
...     CryptographicEngine.sign_pqc_message(PQCSigner(), b"receipt body")
... except KeyNotConfiguredError:
...     print("no signing key configured")
... finally:
...     if saved is not None:
...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
no signing key configured
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import string
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Dict, Final, List, Mapping, Optional, Set, Tuple, Union

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from fastapi import Request
from jose import JWTError, jwt
from passlib.context import CryptContext

from harmos.config import settings
from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner

# Logging: structlog when present, the same call shape over stdlib otherwise.

try:
    import structlog

    _log: Any = structlog.get_logger("harmos.security")
except ImportError:
    import logging as _stdlib_logging

    class _StdlibLog:
        """Keyword-shaped logging over stdlib for installs without structlog."""

        def __init__(self, name: str) -> None:
            self._inner = _stdlib_logging.getLogger(name)

        def _emit(self, level: int, event: str, fields: Dict[str, Any]) -> None:
            if fields:
                self._inner.log(level, "%s %s", event, fields)
            else:
                self._inner.log(level, "%s", event)

        def debug(self, event: str, **fields: Any) -> None:
            self._emit(_stdlib_logging.DEBUG, event, fields)

        def info(self, event: str, **fields: Any) -> None:
            self._emit(_stdlib_logging.INFO, event, fields)

        def warning(self, event: str, **fields: Any) -> None:
            self._emit(_stdlib_logging.WARNING, event, fields)

        def error(self, event: str, **fields: Any) -> None:
            self._emit(_stdlib_logging.ERROR, event, fields)

    _log = _StdlibLog("harmos.security")

# Metrics. Every emission is guarded; a scrape problem must never take the
# security layer down with it.

try:
    from prometheus_client import Counter as _PromCounter
    from prometheus_client import Histogram as _PromHistogram
except ImportError:
    _PromCounter = None
    _PromHistogram = None


class _NullMetric:
    """Inert stand-in when prometheus_client is absent."""

    def labels(self, *args: Any, **kwargs: Any) -> _NullMetric:
        return self

    def inc(self, amount: float = 1.0) -> None:
        return None

    def observe(self, value: float) -> None:
        return None


def _counter(name: str, doc: str, labels: Tuple[str, ...]) -> Any:
    if _PromCounter is None:
        return _NullMetric()
    try:
        return _PromCounter(name, doc, labelnames=list(labels))
    except ValueError:
        # Already registered in this process by an earlier import.
        return _NullMetric()


def _histogram(name: str, doc: str, buckets: Tuple[float, ...]) -> Any:
    if _PromHistogram is None:
        return _NullMetric()
    try:
        return _PromHistogram(name, doc, buckets=list(buckets))
    except ValueError:
        return _NullMetric()


def _record(counter: Any, **labels: str) -> None:
    try:
        counter.labels(**labels).inc()
    except Exception:
        return


def _observe(histogram: Any, seconds: float) -> None:
    try:
        histogram.observe(seconds)
    except Exception:
        return


_ENVELOPE_OPS = _counter(
    "harmos_security_envelope_ops_total",
    "Envelope seal and open operations by outcome",
    ("op", "outcome"),
)

_PASSWORD_OPS = _counter(
    "harmos_security_password_ops_total",
    "Password hash and verify operations by outcome",
    ("op", "outcome"),
)

_API_KEY_OPS = _counter(
    "harmos_security_api_key_ops_total",
    "API key lifecycle operations by operation and outcome",
    ("op", "outcome"),
)

_SIGNATURE_VERIFICATIONS = _counter(
    "harmos_signature_verifications_total",
    "Post-quantum signature verifications by outcome",
    ("outcome",),
)

_KDF_LATENCY = _histogram(
    "harmos_security_kdf_seconds",
    "Wall time of key-derivation calls (HKDF and PBKDF2)",
    (0.000005, 0.00001, 0.00005, 0.0001, 0.001, 0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

# AES-256-GCM geometry, fixed by the standard.
AES_GCM_NONCE_BYTES: Final[int] = 12
AES_GCM_TAG_BYTES: Final[int] = 16
DEK_BYTES: Final[int] = 32
ENVELOPE_SALT_BYTES: Final[int] = 16
HKDF_SHA256_MAX_BYTES: Final[int] = 255 * 32  # one SHA-256 expand stream

# KDF parameters. The Argon2id figures are the ones this module has always
# shipped; the PBKDF2 count is the OWASP floor for PBKDF2-HMAC-SHA256.
ARGON2_MEMORY_KIB: Final[int] = 65536
ARGON2_TIME_COST: Final[int] = 3
ARGON2_PARALLELISM: Final[int] = 4
PBKDF2_HMAC_SHA256_ITERATIONS: Final[int] = 600_000

# FIPS 204 ML-DSA-87 wire sizes.
PQC_SIGNATURE_BYTES: Final[int] = 4627
PQC_PUBLIC_KEY_BYTES: Final[int] = 2592
PQC_SIGNATURE_HEX_LENGTH: Final[int] = PQC_SIGNATURE_BYTES * 2
PQC_PUBLIC_KEY_HEX_LENGTH: Final[int] = PQC_PUBLIC_KEY_BYTES * 2
PQC_DIGEST_BYTES: Final[int] = 32
PQC_SIGNING_KEY_ENV: Final[str] = "HARMOS_PQC_PRIVATE_KEY"

# API key prefixes and defaults.
API_KEY_LIVE_PREFIX: Final[str] = "harmos_live_"
API_KEY_TEST_PREFIX: Final[str] = "harmos_test_"
API_KEY_DEFAULT_TTL_DAYS: Final[float] = 365.0
API_KEY_CUSTODY: Final[str] = "SHA256_LOOKUP_HASH_ONLY"

# Envelope wire labels. These are claims about the construction, and the
# open path refuses any envelope whose labels it does not recognise.
ENVELOPE_ALGORITHM: Final[str] = "AES-256-GCM"
ENVELOPE_KDF_HKDF: Final[str] = "HKDF-SHA256"
ENVELOPE_KDF_PBKDF2: Final[str] = "PBKDF2-HMAC-SHA256"

# Master key custody. Honest label: this is process memory, not hardware.
KEY_CUSTODY_MODE: Final[str] = "IN_MEMORY_SOFTWARE_CUSTODY"

# Domain separation. Every digest this module produces is prefixed with a
# versioned tag ending in NUL, so no two artefacts can share a preimage and
# no tag can be a prefix of another.
DOMAIN_KEK_ROOT: Final[bytes] = b"harmos/security/kek-root/v1\x00"
DOMAIN_ENVELOPE_KEK: Final[bytes] = b"harmos/security/envelope-kek/v1\x00"
DOMAIN_ENVELOPE_AAD: Final[bytes] = b"harmos/security/envelope-aad/v1\x00"
DOMAIN_PQC_MESSAGE: Final[bytes] = b"harmos/security/pqc-message/v1\x00"
DOMAIN_AUDIT_ENTRY: Final[bytes] = b"harmos/security/audit-entry/v1\x00"

_HEX_BYTES_RE: Final[re.Pattern] = re.compile(r"(?:[0-9a-fA-F]{2})+")


def _decode_exact_hex(value: Any, expected_bytes: int) -> Optional[bytes]:
    """Strict hex decode with a 0x-tolerant strip and an exact byte gate.

    Returns None on any mismatch — wrong type, wrong length, odd characters.
    A None from here is a malformed input, and every caller treats it that
    way: fail closed, never guess.
    """
    if isinstance(value, (bytes, bytearray)):
        raw = bytes(value)
        return raw if len(raw) == expected_bytes else None
    if not isinstance(value, str):
        return None
    text = value[2:] if value[:2].lower() == "0x" else value
    if len(text) != expected_bytes * 2:
        return None
    if _HEX_BYTES_RE.fullmatch(text) is None:
        return None
    try:
        return bytes.fromhex(text)
    except ValueError:
        return None


class SecurityError(Exception):
    """Root of every failure this module raises; carries a code and details."""

    def __init__(
        self,
        message: str,
        code: str = "SEC_ERROR",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.details: Dict[str, Any] = details or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error": type(self).__name__,
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


# The routers import this name. It is the same class; the alias exists so
# existing ``except SecurityException`` handlers keep their exact semantics.
SecurityException = SecurityError


class AuthenticationError(SecurityError):
    """Credential verification or token validation failed."""

    def __init__(
        self,
        message: str = "Authentication failed",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, code="AUTH_FAILED", details=details)


class TokenRevokedError(AuthenticationError):
    """A validly signed token has been explicitly revoked or blacklisted."""

    def __init__(self, token_jti: str) -> None:
        super().__init__(
            f"Token JTI '{token_jti}' has been revoked",
            details={"jti": token_jti},
        )


class TokenReplayAttackError(AuthenticationError):
    """A refresh token family is being replayed; descendants are invalidated."""

    def __init__(self, family_id: str) -> None:
        super().__init__(
            f"Token reuse breach detected for family '{family_id}'. "
            f"All descendant tokens invalidated.",
            details={"family_id": family_id},
        )


class InsufficientPermissionsError(SecurityError):
    """An authenticated principal failed an RBAC or ABAC policy check."""

    def __init__(
        self,
        required: str,
        principal_role: str,
        missing_attributes: Optional[List[str]] = None,
    ) -> None:
        super().__init__(
            f"Role '{principal_role}' lacks required permission: '{required}'",
            code="PERM_DENIED",
            details={
                "required": required,
                "principal_role": principal_role,
                "missing_attributes": missing_attributes or [],
            },
        )


class RateLimitExceededError(SecurityError):
    """An IP or principal exceeded the allowed request window."""

    def __init__(self, retry_after: int, bucket: str) -> None:
        super().__init__(
            f"Rate limit exceeded for bucket '{bucket}'. Retry after {retry_after} seconds.",
            code="RATE_LIMITED",
            details={"retry_after": retry_after, "bucket": bucket},
        )


class CryptographicTamperError(SecurityError):
    """A signature, envelope digest or MAC did not match; nothing is released."""

    def __init__(self, target: str) -> None:
        super().__init__(
            f"Tamper detected during cryptographic verification of '{target}'",
            code="TAMPER_DETECTED",
        )


class EnvelopeAuthenticationError(SecurityError):
    """An envelope failed AES-256-GCM authentication or is malformed."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, code="ENVELOPE_AUTH_FAILED", details=details)


class KeyNotFoundError(SecurityError):
    """The requested key material, key version or API key does not exist."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, code="KEY_NOT_FOUND", details=details)


class KeyExpiredError(SecurityError):
    """The key exists but its lifetime is over."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, code="KEY_EXPIRED", details=details)


class PasswordPolicyError(SecurityError):
    """A candidate password failed the policy; hashing is refused."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, code="PASSWORD_POLICY", details=details)


class ApiKeyRevokedError(SecurityError):
    """A presented API key has the right shape but has been revoked."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, code="API_KEY_REVOKED", details=details)


class SignatureVerificationError(SecurityError):
    """The strict verification path refused an artefact that did not verify."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, code="PQC_SIGNATURE_REJECTED", details=details)


class ClearanceLevel(int, Enum):
    """Formal security clearance classifications."""
    PUBLIC = 0
    OPERATIONAL = 1
    CONFIDENTIAL = 2
    SECRET = 3
    TOP_SECRET = 4
    LEVEL_5_COSMIC = 5


class SecurityEventType(str, Enum):
    """Audit events captured by the security telemetry logger."""
    LOGIN_SUCCESS = "LOGIN_SUCCESS"
    LOGIN_FAILED = "LOGIN_FAILED"
    TOKEN_ISSUED = "TOKEN_ISSUED"
    TOKEN_REFRESHED = "TOKEN_REFRESHED"
    TOKEN_REVOKED = "TOKEN_REVOKED"
    API_KEY_CREATED = "API_KEY_CREATED"
    API_KEY_REVOKED = "API_KEY_REVOKED"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    BRUTE_FORCE_LOCKOUT = "BRUTE_FORCE_LOCKOUT"
    RATE_LIMIT_HIT = "RATE_LIMIT_HIT"
    TAMPER_DETECTED = "TAMPER_DETECTED"
    PQC_SIGNATURE_VERIFIED = "PQC_SIGNATURE_VERIFIED"
    KEY_ROTATED = "KEY_ROTATED"


# RBAC: roles, clearance tiers and the permission matrix. Plain data, and
# the two functions below read it exactly as written — no hidden grants.

ROLE_PERMISSIONS: Dict[str, List[str]] = {
    "Executive Administrator": [
        "all",
        "key_rotation",
        "escrow_arbitrate",
        "containment_override",
        "synod_deliberate",
        "audit_read",
        "zkml_verify",
        "tool_execute",
        "billing_manage",
        "users_manage",
        "tenants_admin",
        "system_telemetry",
        "emergency_halt",
    ],
    "Security Officer": [
        "circuit_breaker_reset",
        "watchdog_inspect",
        "sentinel_pulse",
        "audit_read",
        "alerts_manage",
        "synod_deliberate",
        "tool_execute",
        "quarantine_override",
        "slashing_review",
        "pqc_verify",
    ],
    "Compliance Auditor": [
        "audit_read",
        "zkml_verify",
        "customs_manifest_read",
        "receipts_read",
        "transcripts_read",
        "escrow_inspect",
        "invariants_inspect",
        "compliance_export",
    ],
    "Operator Tier": [
        "synod_deliberate",
        "tool_execute",
        "receipts_read",
        "transcripts_read",
        "events_write",
        "conclave_evaluate",
    ],
    "Autonomous Agent": [
        "tool_execute",
        "events_write",
        "receipts_read",
        "channel_transact",
        "heartbeat_emit",
    ],
    "Read Only Auditor": [
        "receipts_read",
        "transcripts_read",
        "audit_read",
    ],
}

ROLE_CLEARANCE: Dict[str, ClearanceLevel] = {
    "Executive Administrator": ClearanceLevel.LEVEL_5_COSMIC,
    "Security Officer": ClearanceLevel.TOP_SECRET,
    "Compliance Auditor": ClearanceLevel.SECRET,
    "Operator Tier": ClearanceLevel.CONFIDENTIAL,
    "Autonomous Agent": ClearanceLevel.OPERATIONAL,
    "Read Only Auditor": ClearanceLevel.PUBLIC,
}

# Role inheritance: each role absorbs the abilities of the roles below it.
ROLE_HIERARCHY: Dict[str, List[str]] = {
    "Executive Administrator": [
        "Security Officer",
        "Compliance Auditor",
        "Operator Tier",
        "Autonomous Agent",
        "Read Only Auditor",
    ],
    "Security Officer": ["Compliance Auditor", "Operator Tier", "Read Only Auditor"],
    "Compliance Auditor": ["Read Only Auditor"],
    "Operator Tier": ["Read Only Auditor"],
    "Autonomous Agent": ["Read Only Auditor"],
    "Read Only Auditor": [],
}


def get_effective_permissions(role: str) -> Set[str]:
    """Transitive closure of permissions through role inheritance.

    >>> sorted(get_effective_permissions("Read Only Auditor"))
    ['audit_read', 'receipts_read', 'transcripts_read']
    >>> check_permission("Operator Tier", "audit_read")  # inherited
    True
    """
    visited: Set[str] = set()
    queue: List[str] = [role]
    permissions: Set[str] = set()

    while queue:
        current = queue.pop(0)
        if current in visited:
            continue
        visited.add(current)
        permissions.update(ROLE_PERMISSIONS.get(current, []))
        for child in ROLE_HIERARCHY.get(current, []):
            if child not in visited:
                queue.append(child)

    return permissions


def check_permission(role: str, required: str) -> bool:
    """True when the role holds the permission directly or via inheritance.

    >>> check_permission("Security Officer", "audit_read")
    True
    >>> check_permission("Autonomous Agent", "users_manage")
    False
    >>> check_permission("Executive Administrator", "containment_override")
    True
    """
    perms = get_effective_permissions(role)
    return "all" in perms or required in perms


# ABAC: dynamic, contextual predicates layered over the RBAC floor.

@dataclass
class SecurityContext:
    """Environmental, dynamic and stateful request parameters."""
    tenant_id: str
    principal_id: str
    role: str
    clearance: ClearanceLevel = ClearanceLevel.CONFIDENTIAL
    client_ip: str = "127.0.0.1"
    request_timestamp: float = field(default_factory=time.time)
    mfa_authenticated: bool = False
    device_fingerprint: str = ""
    is_internal_network: bool = True
    session_id: str = ""
    custom_attributes: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PolicyEvaluationResult:
    """Formal outcome of a unified RBAC/ABAC policy determination."""
    decision: bool
    reason: str
    required_clearance: ClearanceLevel
    evaluated_at: float = field(default_factory=time.time)
    audit_trace: List[str] = field(default_factory=list)


class ABACPolicyEngine:
    """Fine-grained multi-attribute predicates over the RBAC floor.

    Evaluates, in order: the RBAC grant, the clearance tier, any step-up MFA
    requirement, and per-action custom predicates registered at runtime.
    Every stage appends to the audit trace, so a denial says which stage
    refused and why — a decision that cannot be explained cannot be audited.

    >>> engine = ABACPolicyEngine()
    >>> ctx = SecurityContext(tenant_id="t-1", principal_id="p-1", role="Security Officer")
    >>> engine.evaluate(ctx, "audit_read", required_clearance=ClearanceLevel.CONFIDENTIAL).decision
    True
    >>> engine.evaluate(ctx, "audit_read", required_clearance=ClearanceLevel.LEVEL_5_COSMIC).decision
    False
    >>> engine.evaluate(ctx, "audit_read", requires_mfa=True).decision
    False
    >>> denied = engine.evaluate(ctx, "users_manage")
    >>> denied.audit_trace[0]
    "RBAC check failed: role 'Security Officer' lacks action 'users_manage'"
    >>> engine.register_predicate("tool_execute", lambda ctx: ctx.is_internal_network)
    >>> internal = SecurityContext(tenant_id="t", principal_id="p", role="Operator Tier", is_internal_network=True)
    >>> external = SecurityContext(tenant_id="t", principal_id="p", role="Operator Tier", is_internal_network=False)
    >>> engine.evaluate(internal, "tool_execute").decision
    True
    >>> engine.evaluate(external, "tool_execute").decision
    False
    """

    def __init__(self) -> None:
        self._custom_predicates: Dict[str, Callable[[SecurityContext], bool]] = {}

    def register_predicate(
        self,
        name: str,
        predicate: Callable[[SecurityContext], bool],
    ) -> None:
        """Attach a dynamic per-action predicate; it must return a bool."""
        self._custom_predicates[name] = predicate

    def evaluate(
        self,
        context: SecurityContext,
        action: str,
        required_clearance: ClearanceLevel = ClearanceLevel.OPERATIONAL,
        requires_mfa: bool = False,
    ) -> PolicyEvaluationResult:
        """Run the full predicate chain and return the traceable outcome."""
        traces: List[str] = []

        if not check_permission(context.role, action):
            traces.append(f"RBAC check failed: role '{context.role}' lacks action '{action}'")
            return PolicyEvaluationResult(
                decision=False,
                reason=f"Principal does not possess RBAC grant for action '{action}'",
                required_clearance=required_clearance,
                audit_trace=traces,
            )
        traces.append(f"RBAC check passed for action '{action}'")

        principal_clearance = ROLE_CLEARANCE.get(context.role, context.clearance)
        if principal_clearance.value < required_clearance.value:
            traces.append(
                f"Clearance check failed: principal has {principal_clearance.name} "
                f"({principal_clearance.value}), required {required_clearance.name} "
                f"({required_clearance.value})"
            )
            return PolicyEvaluationResult(
                decision=False,
                reason=f"Insufficient clearance tier: {principal_clearance.name} < {required_clearance.name}",
                required_clearance=required_clearance,
                audit_trace=traces,
            )
        traces.append(f"Clearance check passed: {principal_clearance.name} >= {required_clearance.name}")

        if requires_mfa and not context.mfa_authenticated:
            traces.append("MFA check failed: step-up authentication required for privileged action")
            return PolicyEvaluationResult(
                decision=False,
                reason="Privileged action requires confirmed Multi-Factor Authentication",
                required_clearance=required_clearance,
                audit_trace=traces,
            )
        traces.append("MFA requirement validated")

        if action in self._custom_predicates:
            try:
                predicate_fn = self._custom_predicates[action]
                if not predicate_fn(context):
                    traces.append(f"Dynamic policy predicate '{action}' evaluated to False")
                    return PolicyEvaluationResult(
                        decision=False,
                        reason=f"Dynamic contextual policy for '{action}' denied access",
                        required_clearance=required_clearance,
                        audit_trace=traces,
                    )
                traces.append(f"Dynamic policy predicate '{action}' evaluated successfully")
            except Exception as exc:
                # A broken predicate fails closed, and the trace says so.
                traces.append(f"Predicate execution error: {exc}")
                return PolicyEvaluationResult(
                    decision=False,
                    reason=f"Policy evaluation fault during predicate check: {exc}",
                    required_clearance=required_clearance,
                    audit_trace=traces,
                )

        return PolicyEvaluationResult(
            decision=True,
            reason="All RBAC, Clearance, MFA, and dynamic ABAC rules satisfied",
            required_clearance=required_clearance,
            audit_trace=traces,
        )


abac_engine = ABACPolicyEngine()


class CryptographicEngine:
    """The cryptographic surface the rest of the backend calls.

    Four jobs, all delegated to the installed library or the one real
    signer: constant-time comparison, HKDF-SHA256 subkey derivation,
    AES-256-GCM envelope encryption, and ML-DSA-87 signature verification
    through harmos.lib.merkle.PQCSigner. The hand-rolled keystream and the
    prefix-check verifier that once lived here are gone — the first was
    never authenticated encryption, the second was never verification.
    """

    @staticmethod
    def secure_compare(val_a: Union[str, bytes], val_b: Union[str, bytes]) -> bool:
        """Constant-time comparison; the only equality this module trusts.

        >>> CryptographicEngine.secure_compare("token-a", "token-a")
        True
        >>> CryptographicEngine.secure_compare(b"token-a", "token-b")
        False
        """
        if isinstance(val_a, str):
            val_a = val_a.encode("utf-8")
        if isinstance(val_b, str):
            val_b = val_b.encode("utf-8")
        return hmac.compare_digest(val_a, val_b)

    @staticmethod
    def signing_key_configured() -> bool:
        """True when HARMOS_PQC_PRIVATE_KEY is present.

        Honest probe: this reports that a key is configured, nothing more —
        it does not load it and it does not verify it.
        """
        return bool(os.environ.get(PQC_SIGNING_KEY_ENV, "").strip())

    @staticmethod
    def pqc_message_digest(message_bytes: bytes) -> bytes:
        """The 32 bytes every signature verified here commits to.

        >>> digest = CryptographicEngine.pqc_message_digest(b"receipt body")
        >>> len(digest)
        32
        >>> digest == CryptographicEngine.pqc_message_digest(b"receipt body")
        True
        >>> CryptographicEngine.pqc_message_digest(b"a") == CryptographicEngine.pqc_message_digest(b"b")
        False
        """
        if not isinstance(message_bytes, (bytes, bytearray, memoryview)):
            raise TypeError(
                f"message must be bytes-like, not {type(message_bytes).__name__}"
            )
        return hashlib.sha256(DOMAIN_PQC_MESSAGE + bytes(message_bytes)).digest()

    @staticmethod
    def sign_pqc_message(
        signer: PQCSigner,
        message_bytes: bytes,
        context: Optional[bytes] = None,
    ) -> str:
        """Sign the domain-separated digest of ``message_bytes`` with the real signer.

        Pairs with verify_pqc_signature: the digest signed here is exactly
        the digest verified there. Signing is randomized — two signatures
        over one message differ — so identity and freshness live in the
        digest, never in byte-comparing signatures. A missing
        HARMOS_PQC_PRIVATE_KEY raises KeyNotConfiguredError; this method
        never invents a key.
        """
        if not isinstance(signer, PQCSigner):
            raise TypeError(
                f"signer must be a PQCSigner, not {type(signer).__name__}"
            )
        digest = CryptographicEngine.pqc_message_digest(message_bytes)
        return signer.sign(digest, context)

    @staticmethod
    def verify_pqc_signature(
        public_key_hex: str,
        message_bytes: bytes,
        signature_hex: str,
        context: Optional[bytes] = None,
    ) -> bool:
        """Real ML-DSA-87 verification of ``signature_hex`` under ``public_key_hex``.

        The signature commits to pqc_message_digest(message_bytes), and the
        check itself is delegated to PQCSigner.verify_signature_static —
        real lattice verification that fails closed. The retired verifier
        trusted a sixteen-character prefix of a digest computable from the
        public key alone; every caller that reached for it, the router's
        post-quantum gate included, resolves here now.

        Never raises. Wrong lengths, non-hex input, a non-bytes message, a
        garbage key or a forged signature all return False.

        >>> zero_key = "00" * 2592
        >>> zero_sig = "00" * 4627
        >>> CryptographicEngine.verify_pqc_signature(zero_key, b"receipt body", zero_sig)
        False
        >>> CryptographicEngine.verify_pqc_signature("0x" + zero_key, b"receipt body", zero_sig)
        False
        >>> CryptographicEngine.verify_pqc_signature("not-hex", b"msg", zero_sig)
        False
        >>> CryptographicEngine.verify_pqc_signature(zero_key, "not bytes", zero_sig)
        False
        """
        public_key = _decode_exact_hex(public_key_hex, PQC_PUBLIC_KEY_BYTES)
        signature = _decode_exact_hex(signature_hex, PQC_SIGNATURE_BYTES)
        if public_key is None or signature is None:
            _record(_SIGNATURE_VERIFICATIONS, outcome="malformed")
            return False
        if not isinstance(message_bytes, (bytes, bytearray, memoryview)):
            _record(_SIGNATURE_VERIFICATIONS, outcome="malformed")
            return False
        digest = CryptographicEngine.pqc_message_digest(message_bytes)
        try:
            verified = PQCSigner.verify_signature_static(
                digest, signature, public_key, context
            )
        except Exception:
            # The static verifier is not supposed to raise; if the library
            # disagrees, the answer is still no.
            _record(_SIGNATURE_VERIFICATIONS, outcome="error")
            return False
        _record(_SIGNATURE_VERIFICATIONS, outcome="verified" if verified else "rejected")
        return bool(verified)

    @classmethod
    def verify_pqc_signature_strict(
        cls,
        public_key_hex: str,
        message_bytes: bytes,
        signature_hex: str,
        context: Optional[bytes] = None,
    ) -> None:
        """Raising form for paths where an unverified artefact must stop the line.

        >>> try:
        ...     CryptographicEngine.verify_pqc_signature_strict("00" * 2592, b"receipt body", "00" * 4627)
        ... except SignatureVerificationError:
        ...     print("unverified artefact refused")
        unverified artefact refused
        """
        if not cls.verify_pqc_signature(
            public_key_hex, message_bytes, signature_hex, context
        ):
            raise SignatureVerificationError(
                "post-quantum signature did not verify under the supplied public key",
                details={
                    "public_key_length": (
                        len(public_key_hex) if isinstance(public_key_hex, str) else -1
                    ),
                    "signature_length": (
                        len(signature_hex) if isinstance(signature_hex, str) else -1
                    ),
                },
            )

    @staticmethod
    def verify_digest_signature(
        public_key_hex: str,
        digest: Union[bytes, str],
        signature_hex: str,
        context: Optional[bytes] = None,
    ) -> bool:
        """Verify a signature over an already-computed 32-byte digest.

        For artefacts in this codebase whose signatures commit to a digest
        directly — receipt and transcript digests among them. The digest may
        arrive as 32 raw bytes or as 64 hex characters; anything else is
        malformed and returns False. Never raises.

        >>> CryptographicEngine.verify_digest_signature("00" * 2592, "ab" * 32, "00" * 4627)
        False
        >>> CryptographicEngine.verify_digest_signature("00" * 2592, b"\\x00" * 32, "00" * 4627)
        False
        """
        message = _decode_exact_hex(digest, PQC_DIGEST_BYTES)
        public_key = _decode_exact_hex(public_key_hex, PQC_PUBLIC_KEY_BYTES)
        signature = _decode_exact_hex(signature_hex, PQC_SIGNATURE_BYTES)
        if message is None or public_key is None or signature is None:
            _record(_SIGNATURE_VERIFICATIONS, outcome="malformed")
            return False
        try:
            verified = PQCSigner.verify_signature_static(
                message, signature, public_key, context
            )
        except Exception:
            _record(_SIGNATURE_VERIFICATIONS, outcome="error")
            return False
        _record(_SIGNATURE_VERIFICATIONS, outcome="verified" if verified else "rejected")
        return bool(verified)

    @staticmethod
    def derive_key(master_secret: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
        """HKDF-SHA256 through the installed cryptography library.

        The hand-rolled SHA-512 extract-and-expand that used to live here is
        gone; derived keys differ from that implementation, which is fine —
        nothing derived from it could be authenticated anyway. The output
        is a prefix-stable expand stream:

        >>> len(CryptographicEngine.derive_key(b"master", b"salt", b"info"))
        32
        >>> CryptographicEngine.derive_key(b"master", b"salt", b"info", 64)[:32] == CryptographicEngine.derive_key(b"master", b"salt", b"info", 32)
        True
        >>> CryptographicEngine.derive_key(b"master", b"salt", b"info") != CryptographicEngine.derive_key(b"master", b"other-salt", b"info")
        True
        """
        if not isinstance(master_secret, (bytes, bytearray, memoryview)):
            raise TypeError(
                f"master_secret must be bytes-like, not {type(master_secret).__name__}"
            )
        if not 1 <= length <= HKDF_SHA256_MAX_BYTES:
            raise ValueError(f"length must be 1..{HKDF_SHA256_MAX_BYTES}, got {length}")
        started = time.perf_counter()
        try:
            kdf = HKDF(
                algorithm=hashes.SHA256(),
                length=length,
                salt=bytes(salt),
                info=bytes(info),
            )
            return kdf.derive(bytes(master_secret))
        finally:
            _observe(_KDF_LATENCY, time.perf_counter() - started)

    @staticmethod
    def derive_passphrase_kek(passphrase: str, salt: bytes) -> bytes:
        """Stretch a passphrase into a key-encryption key with PBKDF2-HMAC-SHA256.

        HKDF is for high-entropy master secrets; a passphrase is not one,
        so the KEK here pays the OWASP-floor iteration count. The digest is
        produced by hashlib's OpenSSL-backed implementation, not by
        anything hand-rolled in this module.
        """
        if not isinstance(passphrase, str) or not passphrase:
            raise ValueError("passphrase must be a non-empty string")
        if not isinstance(salt, (bytes, bytearray)) or not salt:
            raise ValueError("salt must be non-empty bytes")
        started = time.perf_counter()
        try:
            return hashlib.pbkdf2_hmac(
                "sha256",
                passphrase.encode("utf-8"),
                bytes(salt),
                PBKDF2_HMAC_SHA256_ITERATIONS,
            )
        finally:
            _observe(_KDF_LATENCY, time.perf_counter() - started)

    @staticmethod
    def _kek_root(kek_secret: str) -> bytes:
        """Domain-tagged root for deriving the key-encryption key."""
        if not isinstance(kek_secret, str) or not kek_secret:
            raise ValueError("the key-encryption secret must be a non-empty string")
        return hashlib.sha256(DOMAIN_KEK_ROOT + kek_secret.encode("utf-8")).digest()

    @classmethod
    def encrypt_envelope(
        cls,
        plaintext: bytes,
        kek_secret: str,
        aad: bytes = b"",
    ) -> Dict[str, str]:
        """Seal ``plaintext`` under real AES-256-GCM envelope encryption.

        A fresh 256-bit data-encryption key encrypts the payload; the DEK is
        itself sealed under a key-encryption key derived from ``kek_secret``
        with per-envelope salt and domain separation. Both seals carry GCM
        tags, and open verifies both before returning anything.

        >>> envelope = CryptographicEngine.encrypt_envelope(b"payload", "unit-test-kek")
        >>> (envelope["algorithm"], envelope["kdf"])
        ('AES-256-GCM', 'HKDF-SHA256')
        >>> len(base64.b64decode(envelope["tag"]))
        16
        >>> len(base64.b64decode(envelope["iv"]))
        12
        """
        if not isinstance(plaintext, (bytes, bytearray, memoryview)):
            raise TypeError(
                f"plaintext must be bytes-like, not {type(plaintext).__name__}"
            )
        salt = secrets.token_bytes(ENVELOPE_SALT_BYTES)
        kek = cls.derive_key(cls._kek_root(kek_secret), salt, DOMAIN_ENVELOPE_KEK, DEK_BYTES)
        return cls._seal_with_kek(bytes(plaintext), kek, salt, ENVELOPE_KDF_HKDF, aad)

    @classmethod
    def seal_with_passphrase(
        cls,
        plaintext: bytes,
        passphrase: str,
        aad: bytes = b"",
    ) -> Dict[str, str]:
        """Seal under a stretched passphrase instead of a master secret.

        The envelope carries the PBKDF2 label, and decrypt_envelope reads
        that label to pick the same derivation on the way back — the label
        is the contract.

        >>> sealed = CryptographicEngine.seal_with_passphrase(b"recovery words", "correct horse battery staple")
        >>> sealed["kdf"]
        'PBKDF2-HMAC-SHA256'
        >>> CryptographicEngine.decrypt_envelope(sealed, "correct horse battery staple")
        b'recovery words'
        >>> try:
        ...     CryptographicEngine.decrypt_envelope(sealed, "wrong passphrase")
        ... except EnvelopeAuthenticationError:
        ...     print("refused")
        refused
        """
        if not isinstance(plaintext, (bytes, bytearray, memoryview)):
            raise TypeError(
                f"plaintext must be bytes-like, not {type(plaintext).__name__}"
            )
        salt = secrets.token_bytes(ENVELOPE_SALT_BYTES)
        kek = cls.derive_passphrase_kek(passphrase, salt)
        return cls._seal_with_kek(bytes(plaintext), kek, salt, ENVELOPE_KDF_PBKDF2, aad)

    @classmethod
    def decrypt_envelope(
        cls,
        envelope: Dict[str, str],
        kek_secret: str,
        aad: bytes = b"",
    ) -> bytes:
        """Open an envelope, verifying both GCM tags before any plaintext moves.

        The algorithm and KDF labels are checked first: an envelope claiming
        a construction this module does not implement is refused outright.
        Envelopes from the retired hand-rolled format — whose label claimed
        AES-256-GCM while the payload was an XOR keystream — fail here with
        a message that says exactly that.

        >>> envelope = CryptographicEngine.encrypt_envelope(b"escrow instructions", "unit-test-kek")
        >>> CryptographicEngine.decrypt_envelope(envelope, "unit-test-kek")
        b'escrow instructions'
        >>> try:
        ...     CryptographicEngine.decrypt_envelope(envelope, "wrong-secret")
        ... except EnvelopeAuthenticationError:
        ...     print("refused")
        refused
        >>> raw = base64.b64decode(envelope["ciphertext"])
        >>> flipped = bytes([raw[0] ^ 0x01]) + raw[1:]
        >>> tampered = dict(envelope, ciphertext=base64.b64encode(flipped).decode("ascii"))
        >>> try:
        ...     CryptographicEngine.decrypt_envelope(tampered, "unit-test-kek")
        ... except EnvelopeAuthenticationError:
        ...     print("tamper detected")
        tamper detected
        >>> try:
        ...     CryptographicEngine.decrypt_envelope({"ciphertext": "AAAA"}, "unit-test-kek")
        ... except EnvelopeAuthenticationError:
        ...     print("malformed envelope refused")
        malformed envelope refused
        """
        ciphertext, iv, tag, sealed_dek, dek_iv, salt = cls._decode_envelope_fields(envelope)

        algorithm = str(envelope.get("algorithm", ""))
        if algorithm != ENVELOPE_ALGORITHM:
            _record(_ENVELOPE_OPS, op="open", outcome="wrong-algorithm")
            raise EnvelopeAuthenticationError(
                f"envelope claims algorithm {algorithm!r}; only {ENVELOPE_ALGORITHM!r} is "
                "real here. Envelopes from the retired hand-rolled format — whose label "
                "claimed this construction while the payload was an XOR keystream — "
                "cannot be opened."
            )

        kdf_label = str(envelope.get("kdf", ""))
        if kdf_label == ENVELOPE_KDF_HKDF:
            kek = cls.derive_key(cls._kek_root(kek_secret), salt, DOMAIN_ENVELOPE_KEK, DEK_BYTES)
        elif kdf_label == ENVELOPE_KDF_PBKDF2:
            kek = cls.derive_passphrase_kek(kek_secret, salt)
        else:
            _record(_ENVELOPE_OPS, op="open", outcome="wrong-kdf")
            raise EnvelopeAuthenticationError(
                f"envelope carries unknown KDF label {kdf_label!r}"
            )

        try:
            dek = AESGCM(kek).decrypt(dek_iv, sealed_dek, None)
        except (InvalidTag, ValueError):
            _record(_ENVELOPE_OPS, op="open", outcome="dek-refused")
            raise EnvelopeAuthenticationError(
                "the sealed data-encryption key failed its AES-256-GCM tag; "
                "wrong secret or tampered envelope"
            ) from None

        try:
            plaintext = AESGCM(dek).decrypt(iv, ciphertext + tag, DOMAIN_ENVELOPE_AAD + aad)
        except (InvalidTag, ValueError):
            _record(_ENVELOPE_OPS, op="open", outcome="payload-refused")
            raise EnvelopeAuthenticationError(
                "the envelope payload failed its AES-256-GCM tag; "
                "tamper detected or wrong AAD"
            ) from None

        _record(_ENVELOPE_OPS, op="open", outcome="ok")
        return plaintext

    @staticmethod
    def _decode_envelope_fields(
        envelope: Mapping[str, Any],
    ) -> Tuple[bytes, bytes, bytes, bytes, bytes, bytes]:
        """Strict base64 and geometry gates; every failure is a refusal."""
        required = ("ciphertext", "iv", "tag", "encrypted_dek", "dek_iv", "salt")
        if not isinstance(envelope, Mapping):
            raise EnvelopeAuthenticationError("envelope must be a mapping of wire fields")
        missing = [name for name in required if name not in envelope]
        if missing:
            raise EnvelopeAuthenticationError(
                "envelope is missing fields: " + ", ".join(missing)
            )

        decoded: Dict[str, bytes] = {}
        for name in required:
            try:
                decoded[name] = base64.b64decode(str(envelope[name]), validate=True)
            except (ValueError, TypeError):
                raise EnvelopeAuthenticationError(
                    f"envelope field {name!r} is not valid base64"
                ) from None

        if len(decoded["iv"]) != AES_GCM_NONCE_BYTES:
            raise EnvelopeAuthenticationError("envelope iv must be 12 bytes")
        if len(decoded["dek_iv"]) != AES_GCM_NONCE_BYTES:
            raise EnvelopeAuthenticationError("envelope dek_iv must be 12 bytes")
        if len(decoded["tag"]) != AES_GCM_TAG_BYTES:
            raise EnvelopeAuthenticationError("envelope tag must be 16 bytes")
        if len(decoded["salt"]) != ENVELOPE_SALT_BYTES:
            raise EnvelopeAuthenticationError("envelope salt must be 16 bytes")
        if len(decoded["encrypted_dek"]) != DEK_BYTES + AES_GCM_TAG_BYTES:
            raise EnvelopeAuthenticationError(
                "sealed DEK has the wrong length for AES-256-GCM over a 32-byte key"
            )
        return (
            decoded["ciphertext"],
            decoded["iv"],
            decoded["tag"],
            decoded["encrypted_dek"],
            decoded["dek_iv"],
            decoded["salt"],
        )

    @classmethod
    def _seal_with_kek(
        cls,
        plaintext: bytes,
        kek: bytes,
        salt: bytes,
        kdf_label: str,
        aad: bytes,
    ) -> Dict[str, str]:
        """The single sealing path: fresh DEK, two GCM seals, honest labels."""
        dek = secrets.token_bytes(DEK_BYTES)
        iv = secrets.token_bytes(AES_GCM_NONCE_BYTES)
        dek_iv = secrets.token_bytes(AES_GCM_NONCE_BYTES)

        sealed_dek = AESGCM(kek).encrypt(dek_iv, dek, None)
        sealed_payload = AESGCM(dek).encrypt(iv, plaintext, DOMAIN_ENVELOPE_AAD + aad)

        envelope: Dict[str, str] = {
            "ciphertext": base64.b64encode(
                sealed_payload[:-AES_GCM_TAG_BYTES]
            ).decode("ascii"),
            "iv": base64.b64encode(iv).decode("ascii"),
            "tag": base64.b64encode(sealed_payload[-AES_GCM_TAG_BYTES:]).decode("ascii"),
            "encrypted_dek": base64.b64encode(sealed_dek).decode("ascii"),
            "dek_iv": base64.b64encode(dek_iv).decode("ascii"),
            "salt": base64.b64encode(salt).decode("ascii"),
            "algorithm": ENVELOPE_ALGORITHM,
            "kdf": kdf_label,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        _record(_ENVELOPE_OPS, op="seal", outcome="ok")
        return envelope

    @staticmethod
    def zeroize_buffer(buffer: bytearray) -> None:
        """Best-effort in-place wipe of a mutable buffer. Never raises.

        CPython gives no guarantee that the old bytes leave RAM — copies the
        interpreter made are beyond anyone's reach — but the object the
        caller still holds no longer contains the secret. Strings are
        immutable and cannot be scrubbed at all, which is why this only
        accepts bytearrays.

        >>> scratch = bytearray(b"ephemeral secret material")
        >>> CryptographicEngine.zeroize_buffer(scratch)
        >>> all(byte == 0 for byte in scratch)
        True
        >>> CryptographicEngine.zeroize_buffer("immutable strings are left alone")
        """
        if not isinstance(buffer, bytearray):
            return
        for position in range(len(buffer)):
            buffer[position] = 0


crypto_engine = CryptographicEngine()


# The password vault: Argon2id primary, bcrypt fallback, same parameters
# this module has always shipped.

pwd_context = CryptContext(
    schemes=["argon2", "bcrypt"],
    deprecated="auto",
    argon2__memory_cost=ARGON2_MEMORY_KIB,
    argon2__time_cost=ARGON2_TIME_COST,
    argon2__parallelism=ARGON2_PARALLELISM,
)

COMMON_PASSWORDS_BLACKLIST = {
    "password", "password123", "admin123", "harmos123", "root", "12345678",
    "letmein", "qwerty", "welcome", "changeme", "pass1234", "securepass",
}


class PasswordVault:
    """Credential hashing, policy auditing and entropy analysis.

    >>> ok, violations = PasswordVault.validate_password_complexity("short")
    >>> ok
    False
    >>> violations[0]
    'Password must be at least 12 characters in length'
    >>> PasswordVault.validate_password_complexity("Sup3r-Str0ng-P@ssw0rd-2026!")
    (True, [])
    >>> try:
    ...     PasswordVault.hash_password_policy("short")
    ... except PasswordPolicyError:
    ...     print("weak password refused")
    weak password refused
    >>> hashed = PasswordVault.hash_password("unpredictable-canon-9!")
    >>> PasswordVault.verify_password("unpredictable-canon-9!", hashed)
    True
    >>> PasswordVault.verify_password("wrong", hashed)
    False
    >>> round(PasswordVault.calculate_entropy("Ab1!"), 1)
    26.2
    """

    @staticmethod
    def calculate_entropy(password: str) -> float:
        """Shannon entropy in bits, for strength assessment.

        >>> PasswordVault.calculate_entropy("")
        0.0
        """
        if not password:
            return 0.0
        charset_size = 0
        if any(char.islower() for char in password):
            charset_size += 26
        if any(char.isupper() for char in password):
            charset_size += 26
        if any(char.isdigit() for char in password):
            charset_size += 10
        if any(char in string.punctuation for char in password):
            charset_size += len(string.punctuation)

        if charset_size == 0:
            return 0.0
        return len(password) * math.log2(charset_size)

    @classmethod
    def validate_password_complexity(cls, password: str) -> Tuple[bool, List[str]]:
        """NIST SP 800-63B complexity gate; returns (passed, violations)."""
        errors: List[str] = []
        if len(password) < 12:
            errors.append("Password must be at least 12 characters in length")
        if len(password) > 128:
            errors.append("Password exceeds maximum allowed length of 128 characters")
        if password.lower() in COMMON_PASSWORDS_BLACKLIST:
            errors.append("Password is too common and found in breach dictionaries")
        if not re.search(r"[A-Z]", password):
            errors.append("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", password):
            errors.append("Password must contain at least one lowercase letter")
        if not re.search(r"[0-9]", password):
            errors.append("Password must contain at least one decimal digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            errors.append("Password must contain at least one special symbol")

        entropy = cls.calculate_entropy(password)
        if entropy < 50.0:
            errors.append(
                f"Insufficient entropy score ({entropy:.1f} bits < 50.0 bits required)"
            )

        return len(errors) == 0, errors

    @staticmethod
    def hash_password(password: str) -> str:
        """Argon2id hash, bcrypt when argon2 is unavailable."""
        hashed = pwd_context.hash(password)
        _record(_PASSWORD_OPS, op="hash", outcome="ok")
        return hashed

    @classmethod
    def hash_password_policy(cls, password: str) -> str:
        """Hash only after the policy passes; weak candidates are refused outright."""
        passed, violations = cls.validate_password_complexity(password)
        if not passed:
            _record(_PASSWORD_OPS, op="hash", outcome="policy-refused")
            raise PasswordPolicyError(
                "password rejected by policy",
                details={"violations": violations},
            )
        return cls.hash_password(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Constant-answer verification: wrong, malformed or missing hash all return False."""
        try:
            matched = pwd_context.verify(plain_password, hashed_password)
        except Exception:
            _record(_PASSWORD_OPS, op="verify", outcome="error")
            return False
        _record(_PASSWORD_OPS, op="verify", outcome="ok" if matched else "mismatch")
        return bool(matched)

    @staticmethod
    def needs_rehash(hashed_password: str) -> bool:
        """True when the stored hash lags the current parameters and should be rehashed."""
        return pwd_context.needs_update(hashed_password)


# API keys: generation, format checks, then the full lifecycle registry.

class APIKeyManager:
    """High-entropy prefixed API keys: harmos_[live|test]_[tenant]_[entropy].

    >>> info = APIKeyManager.generate("Acme Corp!", is_test=True, scopes=["receipts_read"])
    >>> info["raw_key"].startswith("harmos_test_")
    True
    >>> info["scopes"]
    ['receipts_read']
    >>> APIKeyManager.hash_key(info["raw_key"]) == info["key_hash"]
    True
    >>> APIKeyManager.validate_format(info["raw_key"])
    True
    >>> APIKeyManager.validate_format("")
    False
    """

    PREFIX_LIVE: str = API_KEY_LIVE_PREFIX
    PREFIX_TEST: str = API_KEY_TEST_PREFIX

    @classmethod
    def generate(
        cls,
        tenant_id: str,
        is_test: bool = False,
        scopes: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Mint a key and its SHA-256 lookup hash. The raw key exists exactly once, here."""
        prefix = cls.PREFIX_TEST if is_test else cls.PREFIX_LIVE
        clean_tenant = re.sub(r"[^a-zA-Z0-9]", "", tenant_id)[:8].lower() or "tenant"
        entropy = secrets.token_urlsafe(32)
        raw_key = f"{prefix}{clean_tenant}_{entropy}"

        key_hash = APIKeyManager.hash_key(raw_key)
        fingerprint = f"{raw_key[:16]}...{raw_key[-4:]}"

        return {
            "raw_key": raw_key,
            "key_hash": key_hash,
            "fingerprint": fingerprint,
            "tenant_id": tenant_id,
            "scopes": scopes or ["all"],
            "created_at": time.time(),
            "expires_at": time.time() + (365 * 86400),
        }

    @staticmethod
    def hash_key(raw_key: str) -> str:
        """SHA-256 lookup hash for indexed storage.

        Deliberately plain, not domain-separated: production rows already
        store this exact digest, and changing the derivation would orphan
        every issued key. The key itself is 256 bits of entropy, so a plain
        hash reveals nothing an attacker could use.
        """
        return hashlib.sha256(raw_key.strip().encode("ascii")).hexdigest()

    @classmethod
    def validate_format(cls, raw_key: str) -> bool:
        """Syntactic check on incoming keys."""
        if not raw_key:
            return False
        return (
            raw_key.startswith(cls.PREFIX_LIVE)
            or raw_key.startswith(cls.PREFIX_TEST)
            or raw_key.startswith(settings.API_KEY_PREFIX)
        )


@dataclass
class ApiKeyRecord:
    """Registry row for one issued key: the hash and metadata, never the key."""
    key_hash: str
    key_fingerprint: str
    tenant_id: str
    is_test: bool
    scopes: List[str]
    created_at: float
    expires_at: float
    revoked_at: Optional[float] = None
    last_verified_at: Optional[float] = None
    verify_count: int = 0
    custody: str = API_KEY_CUSTODY

    @property
    def state(self) -> str:
        """ACTIVE, REVOKED or EXPIRED — the honest lifecycle label."""
        if self.revoked_at is not None:
            return "REVOKED"
        if time.time() > self.expires_at:
            return "EXPIRED"
        return "ACTIVE"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key_hash": self.key_hash,
            "key_fingerprint": self.key_fingerprint,
            "tenant_id": self.tenant_id,
            "is_test": self.is_test,
            "scopes": list(self.scopes),
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "revoked_at": self.revoked_at,
            "last_verified_at": self.last_verified_at,
            "verify_count": self.verify_count,
            "state": self.state,
            "custody": self.custody,
        }


class ApiKeyRegistry:
    """Issue, verify and revoke API keys, keeping hashes only.

    The raw key exists exactly once — in the dict returned by issue() — and
    the caller is expected to display it once and drop it. Everything the
    registry retains afterwards is the SHA-256 lookup hash plus metadata,
    and every record says so through its custody label.

    Honest bound: this registry is process-local. Production persists
    key_hash rows in the database; this class is the reference lifecycle and
    the in-process fast path, not the durable store.

    >>> registry = ApiKeyRegistry()
    >>> issued = registry.issue("tenant-demo", is_test=True, scopes=["tool_execute"])
    >>> issued["raw_key"].startswith("harmos_test_")
    True
    >>> record = registry.verify(issued["raw_key"])
    >>> (record["tenant_id"], record["state"])
    ('tenant-demo', 'ACTIVE')
    >>> registry.revoke(issued["raw_key"])
    True
    >>> registry.status(issued["raw_key"])["state"]
    'REVOKED'
    >>> try:
    ...     registry.verify(issued["raw_key"])
    ... except ApiKeyRevokedError:
    ...     print("revoked key refused")
    revoked key refused
    >>> try:
    ...     registry.verify("harmos_test_nope_" + "x" * 20)
    ... except KeyNotFoundError:
    ...     print("unknown key refused")
    unknown key refused
    >>> short_lived = registry.issue("tenant-demo", is_test=True, ttl_days=0.0)
    >>> try:
    ...     registry.verify(short_lived["raw_key"])
    ... except KeyExpiredError:
    ...     print("expired key refused")
    expired key refused
    >>> registry.purge_expired()
    0
    >>> registry.revoke(short_lived["raw_key"])
    True
    >>> registry.purge_expired()
    1
    """

    def __init__(self) -> None:
        self._records: Dict[str, ApiKeyRecord] = {}

    def _lookup_hash(self, presented: str) -> str:
        """Hash a presented raw key; malformed input maps to an impossible hash."""
        if not isinstance(presented, str):
            return ""
        text = presented.strip()
        if not APIKeyManager.validate_format(text):
            # A malformed key is refused exactly like an unknown one — the
            # response must not confirm whether the format was the problem.
            return ""
        return APIKeyManager.hash_key(text)

    def _normalize_lookup(self, presented: str) -> str:
        """Accept a raw key or an already-computed 64-hex lookup hash."""
        if not isinstance(presented, str):
            return ""
        text = presented.strip()
        if len(text) == 64 and _HEX_BYTES_RE.fullmatch(text) is not None:
            return text.lower()
        return APIKeyManager.hash_key(text)

    def issue(
        self,
        tenant_id: str,
        is_test: bool = False,
        scopes: Optional[List[str]] = None,
        ttl_days: float = API_KEY_DEFAULT_TTL_DAYS,
    ) -> Dict[str, Any]:
        """Issue a key and register its hash. The response carries the raw key once."""
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty string")
        if ttl_days < 0:
            raise ValueError(f"ttl_days cannot be negative, got {ttl_days}")

        issued = APIKeyManager.generate(tenant_id, is_test=is_test, scopes=scopes)
        now = time.time()
        record = ApiKeyRecord(
            key_hash=issued["key_hash"],
            key_fingerprint=issued["fingerprint"],
            tenant_id=tenant_id,
            is_test=is_test,
            scopes=list(issued["scopes"]),
            created_at=now,
            expires_at=now + ttl_days * 86400.0,
        )
        self._records[record.key_hash] = record

        issued["created_at"] = now
        issued["expires_at"] = record.expires_at
        _record(_API_KEY_OPS, op="issue", outcome="ok")
        return issued

    def verify(self, raw_key: str) -> Dict[str, Any]:
        """Resolve a presented key to its record, or refuse with the precise reason."""
        key_hash = self._lookup_hash(raw_key)
        record = self._records.get(key_hash)
        if record is None:
            _record(_API_KEY_OPS, op="verify", outcome="unknown")
            raise KeyNotFoundError("api key not recognized")

        if record.revoked_at is not None:
            _record(_API_KEY_OPS, op="verify", outcome="revoked")
            raise ApiKeyRevokedError(
                f"api key {record.key_fingerprint} was revoked",
                details={
                    "fingerprint": record.key_fingerprint,
                    "tenant_id": record.tenant_id,
                },
            )

        if time.time() > record.expires_at:
            _record(_API_KEY_OPS, op="verify", outcome="expired")
            raise KeyExpiredError(
                f"api key {record.key_fingerprint} expired",
                details={
                    "fingerprint": record.key_fingerprint,
                    "expires_at": record.expires_at,
                },
            )

        record.verify_count += 1
        record.last_verified_at = time.time()
        _record(_API_KEY_OPS, op="verify", outcome="ok")
        return record.to_dict()

    def revoke(self, raw_key_or_hash: str) -> bool:
        """Revoke by raw key or by hash. False when there is nothing to revoke."""
        key_hash = self._normalize_lookup(raw_key_or_hash)
        record = self._records.get(key_hash)
        if record is None or record.revoked_at is not None:
            _record(_API_KEY_OPS, op="revoke", outcome="unknown")
            return False
        record.revoked_at = time.time()
        _record(_API_KEY_OPS, op="revoke", outcome="ok")
        _log.info(
            "harmos.api_key_revoked",
            fingerprint=record.key_fingerprint,
            tenant_id=record.tenant_id,
        )
        return True

    def revoke_tenant(self, tenant_id: str) -> int:
        """Emergency tenant eviction: revoke every still-active key for a tenant."""
        now = time.time()
        revoked = 0
        for record in self._records.values():
            if record.tenant_id == tenant_id and record.revoked_at is None:
                record.revoked_at = now
                revoked += 1
        if revoked:
            _record(_API_KEY_OPS, op="revoke", outcome="tenant-sweep")
        return revoked

    def status(self, raw_key_or_hash: str) -> Dict[str, Any]:
        """Non-raising probe: ACTIVE, REVOKED, EXPIRED or UNKNOWN."""
        key_hash = self._normalize_lookup(raw_key_or_hash)
        record = self._records.get(key_hash)
        if record is None:
            return {"state": "UNKNOWN", "custody": API_KEY_CUSTODY}
        return record.to_dict()

    def purge_expired(self) -> int:
        """Drop rows whose lifetime ended and that were already revoked.

        Live-but-expired rows stay so verify keeps raising KeyExpiredError
        rather than the vaguer KeyNotFoundError; revoked-but-live rows stay
        so revocation keeps answering for itself.
        """
        now = time.time()
        stale = [
            key_hash
            for key_hash, record in self._records.items()
            if record.revoked_at is not None and record.expires_at < now
        ]
        for key_hash in stale:
            del self._records[key_hash]
        return len(stale)

    def __len__(self) -> int:
        return len(self._records)


# Tokens: types, issuance and the revocation registry.

class TokenType(str, Enum):
    ACCESS = "access"
    REFRESH = "refresh"
    EPHEMERAL_DELEGATION = "ephemeral_delegation"
    PASSWORD_RESET = "password_reset"


class TokenRevocationRegistry:
    """In-memory revocation blacklist, tenant cutoffs and refresh-family tracking.

    Honest bound: this state is process-local. A restart forgets every
    revocation until the caller rehydrates it — persisting these maps to
    Redis or the database is the deployer's job, and this docstring is the
    only place that will ever claim otherwise.

    >>> registry = TokenRevocationRegistry()
    >>> registry.revoke_jti("jti-42", expires_at=time.time() + 60.0)
    >>> registry.is_jti_revoked("jti-42")
    True
    >>> registry.is_jti_revoked("jti-unrevoked")
    False
    >>> registry.revoke_tenant_sessions("tenant-x")
    >>> registry.is_tenant_revoked("tenant-x", issued_at=time.time() - 30.0)
    True
    >>> registry.is_tenant_revoked("tenant-x", issued_at=time.time() + 30.0)
    False
    >>> registry.consume_refresh_token("fam-a", "jti-1")
    >>> registry.consume_refresh_token("fam-a", "jti-2")
    >>> try:
    ...     registry.consume_refresh_token("fam-a", "jti-1")
    ... except TokenReplayAttackError:
    ...     print("replay detected")
    replay detected
    """

    def __init__(self) -> None:
        self._revoked_jtis: Dict[str, float] = {}
        self._tenant_cutoff: Dict[str, float] = {}
        self._used_refresh_tokens: Dict[str, Set[str]] = {}
        self._compromised_families: Set[str] = set()

    def revoke_jti(self, jti: str, expires_at: float) -> None:
        """Blacklist one token identifier until its own expiry."""
        self._revoked_jtis[jti] = expires_at
        self._prune_expired()

    def is_jti_revoked(self, jti: str) -> bool:
        """True when the JTI is on the blacklist."""
        self._prune_expired()
        return jti in self._revoked_jtis

    def revoke_tenant_sessions(self, tenant_id: str) -> None:
        """Invalidate all outstanding tokens for a tenant issued prior to now.

        JWT ``iat`` claims are integer seconds, so the cutoff is floored to
        whole seconds — otherwise a token minted a few hundred ms AFTER a
        logout-all (same wall-clock second) would compare ``iat < cutoff``
        and be rejected, locking the user out of their own fresh login.
        """
        self._tenant_cutoff[tenant_id] = float(int(time.time()))

    def is_tenant_revoked(self, tenant_id: str, issued_at: float) -> bool:
        """True when the token predates the tenant's logout-all cutoff."""
        cutoff = self._tenant_cutoff.get(tenant_id, 0.0)
        return issued_at < cutoff

    def register_refresh_token(self, family_id: str, jti: str) -> None:
        """Open the family chain for a freshly issued refresh token."""
        self._used_refresh_tokens.setdefault(family_id, set())

    def consume_refresh_token(self, family_id: str, jti: str) -> None:
        """Mark a refresh token consumed; a second consumption is a replay breach.

        One reuse poisons the whole family: every later presentation of any
        token in it raises, because a replayed refresh token means the
        chain is already in someone else's hands.
        """
        if family_id in self._compromised_families:
            raise TokenReplayAttackError(family_id)

        used_set = self._used_refresh_tokens.setdefault(family_id, set())
        if jti in used_set:
            self._compromised_families.add(family_id)
            raise TokenReplayAttackError(family_id)

        used_set.add(jti)

    def _prune_expired(self) -> None:
        """Lazy sweep to bound memory; only runs once the blacklist grows."""
        now = time.time()
        if len(self._revoked_jtis) > 1000:
            self._revoked_jtis = {
                jti: expiry for jti, expiry in self._revoked_jtis.items() if expiry > now
            }


token_registry = TokenRevocationRegistry()


class JWTManager:
    """Token issuance, signing, decoding and revocation-aware validation.

    Signing uses the configured symmetric secret through python-jose; key
    material is read from settings and rotated through
    KeyRotationOrchestrator, whose custody label says what that custody
    actually is.

    >>> token = JWTManager.create_token("principal-7", token_type=TokenType.ACCESS, role="Security Officer")
    >>> payload = JWTManager.decode_and_verify(token, expected_type=TokenType.ACCESS)
    >>> payload["sub"]
    'principal-7'
    >>> payload["role"]
    'Security Officer'
    >>> payload["type"]
    'access'
    >>> decode_token("forged") is None
    True
    """

    @classmethod
    def create_token(
        cls,
        subject: str,
        token_type: TokenType = TokenType.ACCESS,
        role: str = "Operator Tier",
        plan: str = "free",
        clearance: Optional[ClearanceLevel] = None,
        family_id: Optional[str] = None,
        expires_delta: Optional[timedelta] = None,
        custom_claims: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Issue a signed JWT. Refresh tokens open a family chain in the registry."""
        now = datetime.now(timezone.utc)
        if expires_delta is not None:
            expire = now + expires_delta
        elif token_type == TokenType.ACCESS:
            expire = now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
        elif token_type == TokenType.REFRESH:
            expire = now + timedelta(days=settings.JWT_REFRESH_EXPIRE_DAYS)
        else:
            expire = now + timedelta(hours=1)

        jti = secrets.token_hex(16)
        active_family = family_id or secrets.token_hex(16)

        clearance_enum = clearance or ROLE_CLEARANCE.get(role, ClearanceLevel.CONFIDENTIAL)

        payload: Dict[str, Any] = {
            "sub": subject,
            "role": role,
            "plan": plan,
            "clearance": clearance_enum.value,
            "type": token_type.value,
            "jti": jti,
            "family_id": active_family,
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
            "iss": "harmos.ai:sovereign_identity",
        }

        if custom_claims:
            payload.update(custom_claims)

        token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

        if token_type == TokenType.REFRESH:
            token_registry.register_refresh_token(active_family, jti)

        return token

    @classmethod
    def decode_and_verify(
        cls,
        token: str,
        expected_type: Optional[TokenType] = None,
    ) -> Dict[str, Any]:
        """Decode and verify signature, expiry, JTI blacklist and tenant cutoff.

        A token that clears the signature but fails any revocation check is
        rejected exactly like a forged one — a revoked credential is not a
        partial problem.
        """
        try:
            payload = jwt.decode(
                token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
            )
        except JWTError as exc:
            raise AuthenticationError(f"Invalid cryptographic token: {exc}") from exc

        jti = payload.get("jti")
        if jti and token_registry.is_jti_revoked(jti):
            raise TokenRevokedError(jti)

        sub = payload.get("sub", "")
        iat = float(payload.get("iat", 0))
        if sub and token_registry.is_tenant_revoked(sub, iat):
            raise TokenRevokedError(
                f"Tenant session for '{sub}' terminated by security policy"
            )

        if expected_type and payload.get("type") != expected_type.value:
            raise AuthenticationError(
                f"Expected token type '{expected_type.value}', got '{payload.get('type')}'"
            )

        return payload


jwt_manager = JWTManager()


# Rate limiting and brute-force lockout. Both are advisory, in-process
# defences: honest about it, useful anyway.

@dataclass
class TokenBucket:
    capacity: float
    refill_rate: float
    tokens: float
    last_update: float


class AdaptiveRateLimiter:
    """Token-bucket rate limiter with per-key burst capacity.

    In-memory: a restart empties every bucket. That is the trade this class
    makes and the only claim it makes.

    >>> limiter = AdaptiveRateLimiter(default_rate=0.0, default_burst=2.0)
    >>> limiter.is_allowed("bucket-demo")[0]
    True
    >>> limiter.is_allowed("bucket-demo")[0]
    True
    >>> limiter.is_allowed("bucket-demo")[0]
    False
    >>> limiter.is_allowed("fresh-bucket")[0]
    True
    """

    def __init__(self, default_rate: float = 60.0, default_burst: float = 120.0) -> None:
        # default_rate is tokens added per *minute*; the bucket works per second.
        self._default_rate = default_rate / 60.0
        self._default_burst = default_burst
        self._buckets: Dict[str, TokenBucket] = {}

    def is_allowed(
        self,
        key: str,
        cost: float = 1.0,
        burst: Optional[float] = None,
        rate_per_sec: Optional[float] = None,
    ) -> Tuple[bool, float]:
        """Consume ``cost`` from the bucket; returns (allowed, retry_after_seconds)."""
        now = time.time()
        max_tokens = burst or self._default_burst
        fill_rate = rate_per_sec or self._default_rate

        if key not in self._buckets:
            self._buckets[key] = TokenBucket(
                capacity=max_tokens,
                refill_rate=fill_rate,
                tokens=max_tokens - cost,
                last_update=now,
            )
            return True, max_tokens - cost

        bucket = self._buckets[key]
        delta = now - bucket.last_update
        bucket.last_update = now
        bucket.tokens = min(bucket.capacity, bucket.tokens + (delta * bucket.refill_rate))

        if bucket.tokens >= cost:
            bucket.tokens -= cost
            return True, bucket.tokens

        retry_after = (cost - bucket.tokens) / bucket.refill_rate if bucket.refill_rate > 0 else 1.0
        return False, retry_after


class BruteForceProtector:
    """Failed-login monitor with exponential lockout: 5m -> 10m -> 20m -> 40m -> 80m.

    In-memory: a restart forgets every lockout. Persistent lockouts are the
    caller's persistence problem.

    >>> protector = BruteForceProtector(max_failures=3, base_lockout_seconds=60)
    >>> protector.record_failure("principal-demo")
    False
    >>> protector.record_failure("principal-demo")
    False
    >>> protector.record_failure("principal-demo")
    True
    >>> locked, remaining = protector.is_locked("principal-demo")
    >>> (locked, remaining > 0)
    (True, True)
    >>> protector.record_success("principal-demo")
    >>> protector.is_locked("principal-demo")
    (False, 0.0)
    """

    def __init__(self, max_failures: int = 5, base_lockout_seconds: int = 300) -> None:
        self._max_failures = max_failures
        self._base_lockout = base_lockout_seconds
        self._failures: Dict[str, List[float]] = {}
        self._locked_until: Dict[str, float] = {}

    def record_failure(self, identifier: str) -> bool:
        """Record a failure; returns True once the identifier is locked out."""
        now = time.time()
        recent = [
            stamp for stamp in self._failures.get(identifier, []) if now - stamp < 3600
        ]
        recent.append(now)
        self._failures[identifier] = recent

        if len(recent) >= self._max_failures:
            multiplier = 2 ** min(len(recent) - self._max_failures, 4)
            lock_duration = self._base_lockout * multiplier
            self._locked_until[identifier] = now + lock_duration
            _log.warning(
                "harmos.brute_force_lockout",
                identifier=identifier,
                lockout_seconds=lock_duration,
            )
            return True
        return False

    def record_success(self, identifier: str) -> None:
        """Clear the failure history after a valid authentication."""
        self._failures.pop(identifier, None)
        self._locked_until.pop(identifier, None)

    def is_locked(self, identifier: str) -> Tuple[bool, float]:
        """Returns (locked, seconds_remaining)."""
        now = time.time()
        lock_until = self._locked_until.get(identifier, 0.0)
        if lock_until > now:
            return True, lock_until - now
        return False, 0.0


rate_limiter = AdaptiveRateLimiter()
brute_force_protector = BruteForceProtector()


# Security audit: a hash-chained, tamper-evident event log.

@dataclass
class SecurityAuditEntry:
    """One audit event, chained to its predecessor by hash."""
    event_id: str
    event_type: SecurityEventType
    timestamp: float
    tenant_id: str
    principal_id: str
    client_ip: str
    status: str
    details: Dict[str, Any]
    prev_entry_hash: str
    entry_hash: str = ""

    def compute_hash(self) -> str:
        """Domain-separated SHA-256 over the entry's canonical fields."""
        raw = (
            f"{self.event_id}:{self.event_type.value}:{self.timestamp}:"
            f"{self.tenant_id}:{self.principal_id}:{self.client_ip}:"
            f"{self.status}:{self.prev_entry_hash}:"
            f"{json.dumps(self.details, sort_keys=True, default=str)}"
        )
        return hashlib.sha256(DOMAIN_AUDIT_ENTRY + raw.encode("utf-8")).hexdigest()


class SecurityAuditLogger:
    """Append-only, tamper-evident audit chain for security events.

    Each entry hashes its predecessor, so any edit breaks the chain at the
    exact index where it happened. Honest bound: the chain lives in a
    bounded in-memory buffer — tamper-evident within a process lifetime,
    not a durable ledger. Durable storage is the caller's job.

    >>> audit = SecurityAuditLogger()
    >>> first = audit.log(SecurityEventType.LOGIN_SUCCESS, "tenant-1", "principal-1")
    >>> second = audit.log(SecurityEventType.TOKEN_ISSUED, "tenant-1", "principal-1")
    >>> len(first.entry_hash)
    64
    >>> audit.verify_chain_integrity()
    (True, None)
    >>> rows = audit.query(tenant_id="tenant-1", limit=10)
    >>> len(rows)
    2
    >>> rows[0]["tenant_id"]
    'tenant-1'
    >>> second.status = "FORGED"
    >>> audit.verify_chain_integrity()[0]
    False
    >>> audit.verify_chain_integrity()[1].startswith("Hash mismatch at index 1")
    True
    """

    def __init__(self, max_buffer: int = 5000) -> None:
        self._max_buffer = max_buffer
        self._chain: List[SecurityAuditEntry] = []
        self._last_hash = "0" * 64

    def log(
        self,
        event_type: SecurityEventType,
        tenant_id: str,
        principal_id: str,
        client_ip: str = "127.0.0.1",
        status: str = "SUCCESS",
        details: Optional[Dict[str, Any]] = None,
    ) -> SecurityAuditEntry:
        """Append one entry to the chain and return it."""
        entry = SecurityAuditEntry(
            event_id=secrets.token_hex(12),
            event_type=event_type,
            timestamp=time.time(),
            tenant_id=tenant_id,
            principal_id=principal_id,
            client_ip=client_ip,
            status=status,
            details=details or {},
            prev_entry_hash=self._last_hash,
        )
        entry.entry_hash = entry.compute_hash()
        self._last_hash = entry.entry_hash

        self._chain.append(entry)
        if len(self._chain) > self._max_buffer:
            self._chain = self._chain[-self._max_buffer:]

        _log.info(
            "harmos.security_audit",
            event=event_type.value,
            tenant=tenant_id,
            principal=principal_id,
            status=status,
        )
        return entry

    def verify_chain_integrity(self) -> Tuple[bool, Optional[str]]:
        """Walk the chain; a broken link or a recomputed mismatch names its index."""
        expected_prev = "0" * 64
        for idx, entry in enumerate(self._chain):
            if entry.prev_entry_hash != expected_prev:
                return False, (
                    f"Broken link at index {idx}: expected prev {expected_prev}, "
                    f"got {entry.prev_entry_hash}"
                )
            calculated = entry.compute_hash()
            if entry.entry_hash != calculated:
                return False, (
                    f"Hash mismatch at index {idx}: stored {entry.entry_hash}, "
                    f"calculated {calculated}"
                )
            expected_prev = entry.entry_hash
        return True, None

    def query(
        self,
        tenant_id: Optional[str] = None,
        event_type: Optional[SecurityEventType] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Filtered read over the buffer, newest first."""
        results: List[Dict[str, Any]] = []
        for entry in reversed(self._chain):
            if tenant_id and entry.tenant_id != tenant_id:
                continue
            if event_type and entry.event_type != event_type:
                continue
            results.append(asdict(entry))
            if len(results) >= limit:
                break
        return results

    def describe(self) -> Dict[str, Any]:
        """Honest bounds: buffer size, durability class, chain head."""
        return {
            "entries": len(self._chain),
            "max_buffer": self._max_buffer,
            "durability": "PROCESS_LOCAL_BUFFER",
            "head_hash": self._last_hash,
        }


security_audit = SecurityAuditLogger()


# Master key rotation. Custody is a Python dict and the labels admit it.

class KeyRotationOrchestrator:
    """Active and retired lifecycle for master keys and secrets.

    The keys this class holds are Python strings in process memory —
    IN_MEMORY_SOFTWARE_CUSTODY, not an HSM, not a smartcard, not a vault —
    and every rotation record and status output repeats that, because a
    custody claim no one can check is worse than an honest one.

    >>> rotator = KeyRotationOrchestrator()
    >>> rotator.active_version
    1
    >>> rotator.custody_mode
    'IN_MEMORY_SOFTWARE_CUSTODY'
    >>> rotator.rotate_master_key("doctest-rotation-material", reason="doctest")
    2
    >>> rotator.active_version
    2
    >>> try:
    ...     rotator.get_version_key(99)
    ... except KeyNotFoundError:
    ...     print("unknown key version refused")
    unknown key version refused
    """

    custody_mode: str = KEY_CUSTODY_MODE

    def __init__(self) -> None:
        self._current_version = 1
        self._keys: Dict[int, str] = {1: settings.SECRET_KEY}
        self._rotation_history: List[Dict[str, Any]] = [
            {
                "version": 1,
                "activated_at": time.time(),
                "reason": "Initial sovereign deployment",
                "custody_mode": self.custody_mode,
            }
        ]

    def rotate_master_key(
        self,
        new_key: str,
        reason: str = "Routine cryptographic rotation",
    ) -> int:
        """Retire the active key and adopt ``new_key``; returns the new version."""
        if not isinstance(new_key, str) or not new_key:
            raise ValueError("a replacement key must be a non-empty string")
        self._current_version += 1
        self._keys[self._current_version] = new_key
        self._rotation_history.append(
            {
                "version": self._current_version,
                "activated_at": time.time(),
                "reason": reason,
                "custody_mode": self.custody_mode,
            }
        )
        _log.warning(
            "harmos.master_key_rotated",
            version=self._current_version,
            reason=reason,
        )
        security_audit.log(
            event_type=SecurityEventType.KEY_ROTATED,
            tenant_id="SYSTEM",
            principal_id="ROOT_SECURITY_ORCHESTRATOR",
            details={
                "version": self._current_version,
                "reason": reason,
                "custody_mode": self.custody_mode,
            },
        )
        return self._current_version

    def get_active_key(self) -> str:
        """The current signing secret. Held in memory; see custody_mode."""
        return self._keys[self._current_version]

    def get_version_key(self, version: int) -> str:
        """A retired key by version, for verifying tokens signed before a rotation."""
        key = self._keys.get(version)
        if key is None:
            raise KeyNotFoundError(
                f"key version {version} has never been issued",
                details={"active_version": self._current_version},
            )
        return key

    @property
    def active_version(self) -> int:
        return self._current_version

    def get_rotation_history(self) -> List[Dict[str, Any]]:
        """Rotation ledger: versions, reasons and custody labels, never key material."""
        return [dict(record) for record in self._rotation_history]

    def describe(self) -> Dict[str, Any]:
        return {
            "active_version": self._current_version,
            "versions_issued": len(self._keys),
            "rotations": len(self._rotation_history),
            "custody_mode": self.custody_mode,
        }


key_rotator = KeyRotationOrchestrator()


class SecurityEngine:
    """Unified gateway over every enterprise security subsystem.

    >>> engine = SecurityEngine()
    >>> engine.describe()["master_key_custody"]
    'IN_MEMORY_SOFTWARE_CUSTODY'
    >>> engine.verify_pqc("00" * 2592, b"receipt body", "00" * 4627)
    False
    """

    def __init__(self) -> None:
        self.abac = abac_engine
        self.crypto = crypto_engine
        self.passwords = PasswordVault()
        self.api_keys = APIKeyManager()
        self.api_key_registry = ApiKeyRegistry()
        self.jwt = jwt_manager
        self.tokens = token_registry
        self.rate_limiter = rate_limiter
        self.brute_force = brute_force_protector
        self.audit = security_audit
        self.keys = key_rotator

    def verify_pqc(
        self,
        public_key_hex: str,
        message_bytes: bytes,
        signature_hex: str,
    ) -> bool:
        """Route post-quantum checks through the one real verifier; fails closed."""
        return self.crypto.verify_pqc_signature(
            public_key_hex, message_bytes, signature_hex
        )

    def authenticate_credentials(
        self,
        username: str,
        secret: str,
        client_ip: str = "127.0.0.1",
    ) -> bool:
        """Lockout gate in front of the router's credential check.

        The credential comparison itself lives in the auth router's database
        models — this gate only enforces brute-force lockout, and says so
        rather than implying it verified anything.
        """
        locked, remaining = self.brute_force.is_locked(username)
        if locked:
            self.audit.log(
                SecurityEventType.BRUTE_FORCE_LOCKOUT,
                username,
                username,
                client_ip,
                "BLOCKED",
                {"remaining": remaining},
            )
            raise RateLimitExceededError(
                int(remaining), f"Account '{username}' temporarily locked"
            )
        return True

    def describe(self) -> Dict[str, Any]:
        """Honest inventory of the subsystems and the bounds of each."""
        return {
            "signing_key_configured": CryptographicEngine.signing_key_configured(),
            "envelope_algorithm": ENVELOPE_ALGORITHM,
            "master_key_custody": KEY_CUSTODY_MODE,
            "api_key_custody": API_KEY_CUSTODY,
            "token_revocation_store": "PROCESS_LOCAL",
            "audit_chain_durability": "PROCESS_LOCAL_BUFFER",
            "rate_limiter_store": "PROCESS_LOCAL",
        }


security_engine = SecurityEngine()


# Backward-compatible functional exports.

def create_access_token(
    subject: str,
    role: str = "Operator Tier",
    plan: str = "free",
    expires_delta: Optional[timedelta] = None,
    custom_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Issue a signed JWT access token."""
    return jwt_manager.create_token(
        subject=subject,
        token_type=TokenType.ACCESS,
        role=role,
        plan=plan,
        expires_delta=expires_delta,
        custom_claims=custom_claims,
    )


def create_refresh_token(
    subject: str,
    role: str = "Operator Tier",
    plan: str = "free",
    family_id: Optional[str] = None,
) -> str:
    """Issue a refresh token with family tracking for rotation replay defence."""
    return jwt_manager.create_token(
        subject=subject,
        token_type=TokenType.REFRESH,
        role=role,
        plan=plan,
        family_id=family_id,
    )


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a token; None on any failure, never an exception."""
    try:
        return jwt_manager.decode_and_verify(token)
    except Exception:
        return None


def verify_pqc_signature(
    public_key_hex: str,
    message_bytes: bytes,
    signature_hex: str,
    context: Optional[bytes] = None,
) -> bool:
    """Module-level post-quantum verification, real and fail-closed.

    This is the name the routers resolve to since the prefix-check
    verifier and its old name were removed. Delegates to
    CryptographicEngine.verify_pqc_signature.
    """
    return CryptographicEngine.verify_pqc_signature(
        public_key_hex, message_bytes, signature_hex, context
    )


def generate_api_key(tenant_id: str) -> str:
    """Generate a raw API key. Display it once; only its hash is ever stored."""
    info = APIKeyManager.generate(tenant_id)
    return info["raw_key"]


def hash_password(password: str) -> str:
    """Argon2id (bcrypt fallback) password hash."""
    return PasswordVault.hash_password(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plain password against a stored hash; False on any failure."""
    return PasswordVault.verify_password(plain, hashed)


def extract_bearer_token(request: Request) -> Optional[str]:
    """Raw Bearer JWT from the Authorization header, or None."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    return None


def extract_api_key(request: Request) -> Optional[str]:
    """API key from the custom headers, or None."""
    return request.headers.get("X-Harmos-API-Key") or request.headers.get("x-api-key")


__all__: List[str] = [
    "ABACPolicyEngine",
    "AdaptiveRateLimiter",
    "APIKeyManager",
    "ApiKeyRecord",
    "ApiKeyRegistry",
    "ApiKeyRevokedError",
    "AuthenticationError",
    "BruteForceProtector",
    "check_permission",
    "ClearanceLevel",
    "COMMON_PASSWORDS_BLACKLIST",
    "create_access_token",
    "create_refresh_token",
    "CryptographicEngine",
    "crypto_engine",
    "CryptographicTamperError",
    "decode_token",
    "EnvelopeAuthenticationError",
    "extract_api_key",
    "extract_bearer_token",
    "generate_api_key",
    "get_effective_permissions",
    "hash_password",
    "InsufficientPermissionsError",
    "jwt_manager",
    "JWTManager",
    "KeyExpiredError",
    "KeyNotFoundError",
    "KeyRotationOrchestrator",
    "key_rotator",
    "PasswordPolicyError",
    "PasswordVault",
    "PolicyEvaluationResult",
    "pwd_context",
    "RateLimitExceededError",
    "SecurityAuditEntry",
    "SecurityAuditLogger",
    "security_audit",
    "SecurityContext",
    "SecurityEngine",
    "SecurityError",
    "SecurityEventType",
    "security_engine",
    "SecurityException",
    "SignatureVerificationError",
    "TokenBucket",
    "TokenReplayAttackError",
    "token_registry",
    "TokenRevocationRegistry",
    "TokenRevokedError",
    "TokenType",
    "verify_password",
    "verify_pqc_signature",
]