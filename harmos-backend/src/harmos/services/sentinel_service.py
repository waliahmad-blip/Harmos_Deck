# -*- coding: utf-8 -*-
"""
Harmos Sentinel: continuous threat defence for the machine-economy receipt layer.

HARMOS is a receipt system for the machine economy — the court, the notary,
the escrow. A receipt is only as strong as the machinery that issued it, so
SENTINEL watches that machinery. It audits this process's own memory for
write-xor-execute violations and corrupted canary guards, scores anomalies in
an exponentially decaying sliding window, runs an open/closed/half-open
circuit breaker over that score, walks a DEFCON 1-5 containment ladder,
emits signed liveliness pulses on a cadence, watches for their silence with
a dead man's switch, quarantines misbehaving agents, and slashes the stake
of entities that misbehave badly enough. An agent pays for compute; a
container of roses crosses four borders and thirty organisations; both end
in a receipt a court can trust partly because Sentinel was watching when it
was signed.

Every artefact this module produces — watchdog scan reports, breaker trip
and reset proofs, half-open transition proofs, DEFCON containment proofs,
emergency containment receipts, liveliness pulses, slashing certificates —
is signed with ML-DSA-87 through harmos.lib.merkle.PQCSigner. There is
exactly one signer in the source tree and this module is not it; Sentinel
imports it. Signatures are 9,254 hex characters, verification goes through
PQCSigner.verify_signature_static and fails closed, and the signing key
comes from HARMOS_PQC_PRIVATE_KEY. A missing key raises
KeyNotConfiguredError. Sentinel never generates, embeds, or falls back to a
key of its own: an unsigned trip proof is not a trip proof, so a transition
that cannot be signed is refused rather than performed silently.

What is enforced and what is advisory
------------------------------------

Enforced, cryptographically: every signed artefact. Each one carries its
digest, its 9,254-character signature, the public key that signed it and
the key fingerprint, and each one can be re-verified from its own fields
alone.

Enforced, in process: the breaker state machine, the violation window, the
DEFCON ladder attribute, quarantine bookkeeping, the stake ledger, the
sequence counters. These are real Python state; code that consults them
gets real answers.

Advisory — and labelled as advisory everywhere it appears: the containment
itself. Moving to DEFCON 1 flips a Python attribute and invokes whatever
callbacks were wired in (key zeroization, conduit severance). Nothing in
this module preempts kernel threads, holds interrupt locks, or severs
network interfaces on its own. ContainmentController.ENFORCEMENT_MODE is
"ADVISORY_IN_PROCESS_FLAG" and every status string repeats it, because a
DEFCON level that claimed hardware enforcement while being a flag would be
a lie in a status field. Likewise the memory audit is real on Windows
(VirtualQueryEx over the live address space) and says "posix-simulation"
elsewhere, and the PCR-10 register carried by pulses is a software
simulation — hardware_tpm_anchored is False and means it.

Usage
-----

Recording a violation without tripping anything:

>>> breaker = CircuitBreaker(failure_threshold=3, window_seconds=60.0)
>>> outcome = breaker.record_violation(reason="doctest: one low-severity event", severity=AnomalySeverity.LOW)
>>> outcome["status"]
'RECORDED'
>>> outcome["recommended_defcon"]
'DEFCON_5_NORMAL'

Signing needs a key, and the absence of one is refused, never papered over:

>>> import os
>>> saved_key = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
>>> kernel = SlashKernel()
>>> kernel.register_stake("agent-demo", 1000.0)
1000.0
>>> try:
...     kernel.execute_slashing("agent-demo", "evt-demo", tier=SlashingTier.MINOR_INFRACTION_5_PCT)
... except KeyNotConfiguredError:
...     print("refused: no signing key is configured")
... finally:
...     if saved_key is not None:
...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved_key
refused: no signing key is configured
"""

from __future__ import annotations

import ctypes
import enum
import hashlib
import hmac
import math
import os
import secrets
import sys
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Final, Mapping

from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner
from harmos.lib.merkle import MerkleTree, verify_merkle_proof

# Logging: structlog when present, the same call shape over stdlib otherwise.

try:
    import structlog

    _log: Any = structlog.get_logger("harmos.sentinel")
except ImportError:
    import logging as _stdlib_logging

    class _StdlibLog:
        """Keyword-shaped logging over stdlib for installs without structlog."""

        def __init__(self, name: str) -> None:
            self._inner = _stdlib_logging.getLogger(name)

        def _emit(self, level: int, event: str, fields: dict[str, Any]) -> None:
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

    _log = _StdlibLog("harmos.sentinel")


# Metrics. Every emission is guarded; a scrape problem must never take the
# safety guard down with it.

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


def _counter(name: str, doc: str, labels: tuple[str, ...]) -> Any:
    if _PromCounter is None:
        return _NullMetric()
    try:
        return _PromCounter(name, doc, labelnames=list(labels))
    except ValueError:
        # Already registered in this process by an earlier import.
        return _NullMetric()


def _histogram(name: str, doc: str, buckets: tuple[float, ...]) -> Any:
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


_BREAKER_TRIPS = _counter(
    "harmos_sentinel_breaker_trips_total",
    "Circuit breaker trips by outcome",
    ("outcome",),
)

_CONTAINMENT_TRANSITIONS = _counter(
    "harmos_sentinel_containment_transitions_total",
    "DEFCON transitions by from and to level",
    ("from_level", "to_level"),
)

_WATCHDOG_SCANS = _counter(
    "harmos_sentinel_watchdog_scans_total",
    "Memory watchdog scans by backend and outcome",
    ("backend", "outcome"),
)

_PULSE_VERIFICATIONS = _counter(
    "harmos_sentinel_pulse_verifications_total",
    "Liveliness pulse verifications by outcome",
    ("outcome",),
)

_SLASH_EXECUTIONS = _counter(
    "harmos_sentinel_slashes_total",
    "Slashing executions by tier",
    ("tier",),
)

_DETECTION_LATENCY = _histogram(
    "harmos_sentinel_detection_latency_seconds",
    "Detection latency: trip distance from oldest window violation, and watchdog scan wall time",
    (0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 30.0),
)


# Error taxonomy. Everything Sentinel raises descends from SentinelError and
# every path leans closed: refusing work is always available, inventing a
# signature or a key never is.

class SentinelError(Exception):
    """Root of every failure Sentinel raises; carries a details mapping."""

    def __init__(self, message: str, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details: dict[str, Any] = dict(details or {})

    def to_dict(self) -> dict[str, Any]:
        return {
            "error": type(self).__name__,
            "message": self.message,
            "details": self.details,
        }


class BreakerOpenError(SentinelError):
    """The circuit breaker is open and the requested work is refused."""


class ContainmentActiveError(SentinelError):
    """DEFCON 1 containment is active; leaving it needs an authorized role."""


class ZeroizationActiveError(SentinelError):
    """Keys were zeroized; the controller refuses further transitions."""


class WatchdogTimeoutError(SentinelError):
    """No trustworthy watchdog scan exists within the freshness budget."""


class PulseVerificationError(SentinelError):
    """A liveliness pulse failed digest, signature, or sequence checks."""


class SlashKernelError(SentinelError):
    """The slashing kernel refused: unknown certificate, appeal, or double arbitration."""


class PolicyViolationError(SentinelError):
    """A role or transition rule refused the request."""


# Enums.

class DefconLevel(str, enum.Enum):
    """Five-state threat ladder, from routine to total containment."""
    DEFCON_5_NORMAL = "DEFCON_5_NORMAL"
    DEFCON_4_GUARDED = "DEFCON_4_GUARDED"
    DEFCON_3_ELEVATED = "DEFCON_3_ELEVATED"
    DEFCON_2_HIGH = "DEFCON_2_HIGH"
    DEFCON_1_CONTAINMENT = "DEFCON_1_CONTAINMENT"


class AnomalyCategory(str, enum.Enum):
    """What kind of fault the window is holding."""
    BUFFER_OVERRUN = "BUFFER_OVERRUN"
    W_X_VIOLATION = "W_X_VIOLATION"
    HEAP_CORRUPTION = "HEAP_CORRUPTION"
    CANARY_TAMPER = "CANARY_TAMPER"
    TIME_SKEW = "TIME_SKEW"
    REPLAY_ATTACK = "REPLAY_ATTACK"
    DOUBLE_SIGNING = "DOUBLE_SIGNING"
    BYZANTINE_DISSENT = "BYZANTINE_DISSENT"
    UNAUTHORIZED_SYSCALL = "UNAUTHORIZED_SYSCALL"
    NETWORK_EGRESS_BREACH = "NETWORK_EGRESS_BREACH"
    DMS_HEARTBEAT_TIMEOUT = "DMS_HEARTBEAT_TIMEOUT"
    CODE_SECTION_MODIFICATION = "CODE_SECTION_MODIFICATION"


class AnomalySeverity(str, enum.Enum):
    """How much a single event weighs in the decayed score."""
    INFO = "INFO"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    CATASTROPHIC = "CATASTROPHIC"


class AgentQuarantineStatus(str, enum.Enum):
    """Isolation lifecycle for sovereign agents."""
    HEALTHY = "HEALTHY"
    SUSPICIOUS = "SUSPICIOUS"
    SANDBOXED = "SANDBOXED"
    QUARANTINED = "QUARANTINED"
    EXPELLED = "EXPELLED"


class SlashingTier(str, enum.Enum):
    """Economic penalty tiers applied to staked collateral."""
    WARNING_ONLY = "WARNING_ONLY"
    MINOR_INFRACTION_5_PCT = "MINOR_INFRACTION_5_PCT"
    MODERATE_BYZANTINE_25_PCT = "MODERATE_BYZANTINE_25_PCT"
    SEVERE_MALICIOUS_50_PCT = "SEVERE_MALICIOUS_50_PCT"
    CATASTROPHIC_TREASON_100_PCT = "CATASTROPHIC_TREASON_100_PCT"


class ContainmentAction(str, enum.Enum):
    """Actuated containment responses. What actually runs is the callbacks."""
    ALERT_ONLY = "ALERT_ONLY"
    THROTTLE_EGRESS = "THROTTLE_EGRESS"
    SANDBOX_EXECUTION = "SANDBOX_EXECUTION"
    REVOKE_KEYS = "REVOKE_KEYS"
    SEVER_CONDUITS = "SEVER_CONDUITS"
    ZEROIZE_MEMORY = "ZEROIZE_MEMORY"
    TOTAL_CONTAINMENT = "TOTAL_CONTAINMENT"


class BreakerState(str, enum.Enum):
    """Classic breaker positions. OPEN refuses work; HALF_OPEN probes."""
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


# Constants.

# Sizes fixed by FIPS 204 for ML-DSA-87. The length checks in front of the
# real verification are fast-fails, never a substitute for the cryptography.
SIGNATURE_HEX_LENGTH: Final[int] = 9254   # 4,627 bytes as hex
PUBLIC_KEY_HEX_LENGTH: Final[int] = 5184  # 2,592 bytes as hex
FINGERPRINT_HEX_LENGTH: Final[int] = 16

DEFAULT_FAILURE_THRESHOLD: Final[int] = 3
DEFAULT_WINDOW_SECONDS: Final[float] = 60.0
DEFAULT_HALF_LIFE_SECONDS: Final[float] = 30.0
DEFAULT_COOLDOWN_SECONDS: Final[float] = 120.0
DEFAULT_PULSE_INTERVAL_SECONDS: Final[float] = 5.0
DEFAULT_DMS_TIMEOUT_SECONDS: Final[float] = 2.0 * DEFAULT_PULSE_INTERVAL_SECONDS
DEFAULT_QUARANTINE_SECONDS: Final[float] = 3600.0
DEFAULT_STAKE_USD: Final[float] = 10000.0
DEFAULT_SCAN_FRESHNESS_SECONDS: Final[float] = 30.0
PULSE_HISTORY_LIMIT: Final[int] = 1000

# Thresholds on the decayed window sum. Crossing 4.0 means trip.
SCORE_TRIP_THRESHOLD: Final[float] = 4.0
SCORE_DEFCON_2: Final[float] = 2.5
SCORE_DEFCON_3: Final[float] = 1.2
SCORE_DEFCON_4: Final[float] = 0.4

# Governance. Leaving DEFCON 1, resetting the breaker and pardoning agents
# are human acts; escalating is something the machine may do on its own.
DEESCALATION_ROLES: Final[frozenset[str]] = frozenset(
    {"SECURITY_OFFICER", "CONCLAVE_MASTER", "SYNOD_SOVEREIGN", "SENTINEL_ADMIN"}
)

DEFCON_NUMERIC: Final[dict[DefconLevel, int]] = {
    DefconLevel.DEFCON_1_CONTAINMENT: 1,
    DefconLevel.DEFCON_2_HIGH: 2,
    DefconLevel.DEFCON_3_ELEVATED: 3,
    DefconLevel.DEFCON_4_GUARDED: 4,
    DefconLevel.DEFCON_5_NORMAL: 5,
}

SEVERITY_WEIGHTS: Final[dict[AnomalySeverity, float]] = {
    AnomalySeverity.INFO: 0.1,
    AnomalySeverity.LOW: 0.3,
    AnomalySeverity.MEDIUM: 0.7,
    AnomalySeverity.HIGH: 1.5,
    AnomalySeverity.CRITICAL: 3.0,
    AnomalySeverity.CATASTROPHIC: 6.0,
}

REPUTATION_PENALTIES: Final[dict[AnomalySeverity, float]] = {
    AnomalySeverity.INFO: 1.0,
    AnomalySeverity.LOW: 5.0,
    AnomalySeverity.MEDIUM: 20.0,
    AnomalySeverity.HIGH: 25.0,
    AnomalySeverity.CRITICAL: 35.0,
    AnomalySeverity.CATASTROPHIC: 95.0,
}

TIER_PERCENTAGES: Final[dict[SlashingTier, float]] = {
    SlashingTier.WARNING_ONLY: 0.0,
    SlashingTier.MINOR_INFRACTION_5_PCT: 5.0,
    SlashingTier.MODERATE_BYZANTINE_25_PCT: 25.0,
    SlashingTier.SEVERE_MALICIOUS_50_PCT: 50.0,
    SlashingTier.CATASTROPHIC_TREASON_100_PCT: 100.0,
}

# Domain separation. Every digest this module produces is prefixed with a
# versioned tag ending in NUL, so no two artefacts can share a preimage and
# no tag can be a prefix of another.
DOMAIN_VIOLATION: Final[bytes] = b"harmos/sentinel/violation/v1\x00"
DOMAIN_WATCHDOG_REPORT: Final[bytes] = b"harmos/sentinel/watchdog-report/v1\x00"
DOMAIN_PULSE: Final[bytes] = b"harmos/sentinel/pulse/v1\x00"
DOMAIN_TRIP: Final[bytes] = b"harmos/sentinel/trip/v1\x00"
DOMAIN_RESET: Final[bytes] = b"harmos/sentinel/reset/v1\x00"
DOMAIN_HALF_OPEN: Final[bytes] = b"harmos/sentinel/half-open/v1\x00"
DOMAIN_CONTAINMENT: Final[bytes] = b"harmos/sentinel/containment/v1\x00"
DOMAIN_SLASH_CERT: Final[bytes] = b"harmos/sentinel/slash-cert/v1\x00"
DOMAIN_CHALLENGE: Final[bytes] = b"harmos/sentinel/challenge/v1\x00"
DOMAIN_REHAB: Final[bytes] = b"harmos/sentinel/rehab/v1\x00"
DOMAIN_REGION: Final[bytes] = b"harmos/sentinel/mem-region/v1\x00"
DOMAIN_CODE_IMAGE: Final[bytes] = b"harmos/sentinel/code-image/v1\x00"
DOMAIN_PCR_SEED: Final[bytes] = b"harmos/sentinel/pcr-seed/v1\x00"
DOMAIN_CANARY: Final[bytes] = b"harmos/sentinel/canary/v1\x00"

# ML-DSA signing contexts. A proof of one kind can never be replayed as a
# proof of another: the context is bound into the signature itself.
SIG_CONTEXT_WATCHDOG: Final[bytes] = b"harmos/sentinel/watchdog/v1"
SIG_CONTEXT_BREAKER_TRIP: Final[bytes] = b"harmos/sentinel/trip/v1"
SIG_CONTEXT_BREAKER_RESET: Final[bytes] = b"harmos/sentinel/reset/v1"
SIG_CONTEXT_BREAKER_HALF_OPEN: Final[bytes] = b"harmos/sentinel/half-open/v1"
SIG_CONTEXT_CONTAINMENT: Final[bytes] = b"harmos/sentinel/containment/v1"
SIG_CONTEXT_PULSE: Final[bytes] = b"harmos/sentinel/pulse/v1"
SIG_CONTEXT_SLASH: Final[bytes] = b"harmos/sentinel/slash/v1"

# Win32 memory protection, state and type constants for VirtualQueryEx.
PAGE_NOACCESS: Final[int] = 0x01
PAGE_READONLY: Final[int] = 0x02
PAGE_READWRITE: Final[int] = 0x04
PAGE_WRITECOPY: Final[int] = 0x08
PAGE_EXECUTE: Final[int] = 0x10
PAGE_EXECUTE_READ: Final[int] = 0x20
PAGE_EXECUTE_READWRITE: Final[int] = 0x40
PAGE_EXECUTE_WRITECOPY: Final[int] = 0x80
PAGE_GUARD: Final[int] = 0x100
PAGE_NOCACHE: Final[int] = 0x200
PAGE_WRITECOMBINE: Final[int] = 0x400

MEM_COMMIT: Final[int] = 0x1000
MEM_RESERVE: Final[int] = 0x2000
MEM_FREE: Final[int] = 0x10000
MEM_PRIVATE: Final[int] = 0x20000
MEM_MAPPED: Final[int] = 0x40000
MEM_IMAGE: Final[int] = 0x1000000


def _utc_now_iso() -> str:
    """UTC timestamp in the one format Sentinel writes and parses."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _domain_digest(domain: bytes, payload: str) -> str:
    """SHA3-256 over a domain tag and a canonical payload string."""
    return hashlib.sha3_256(domain + payload.encode("utf-8")).hexdigest()


def _ct_eq(left: Any, right: Any) -> bool:
    """Constant-time string comparison that never raises."""
    try:
        if not isinstance(left, str) or not isinstance(right, str):
            return False
        return hmac.compare_digest(left, right)
    except TypeError:
        return False


def _fingerprint_text(value: Any) -> str:
    """KeyFingerprint objects render through their ``hex``; plain strings pass."""
    as_hex = getattr(value, "hex", None)
    if callable(as_hex):
        return str(as_hex())
    return str(value)


def defcon_numeric(level: DefconLevel) -> int:
    """The numeral in the name: DEFCON_1 -> 1, DEFCON_5 -> 5."""
    return DEFCON_NUMERIC.get(level, 5)


class _SigningContext:
    """One signer per component, built lazily from the environment.

    The pipeline singleton is constructed at import time, so no subsystem may
    demand a key before an artefact actually needs signing. The first sign
    call resolves HARMOS_PQC_PRIVATE_KEY through PQCSigner and raises
    KeyNotConfiguredError when it is absent — nothing is cached from a
    failure, so a later retry sees a fixed environment immediately.
    """

    __slots__ = ("_signer",)

    def __init__(self, signer: PQCSigner | None = None) -> None:
        self._signer = signer

    def resolve(self) -> PQCSigner:
        if self._signer is None:
            self._signer = PQCSigner()
        return self._signer

    @property
    def is_resolved(self) -> bool:
        return self._signer is not None


def _sign_artefact(
    signing: _SigningContext,
    context_tag: bytes,
    digest_hex: str,
) -> tuple[str, str, str]:
    """Sign a digest under a purpose context; returns (signature, public_key, fingerprint).

    All components share the one fleet key from HARMOS_PQC_PRIVATE_KEY, so
    every artefact Sentinel mints verifies under the same public key.
    """
    signer = signing.resolve()
    payload = signer.sign_payload(digest_hex, context_tag)
    return (
        str(payload["signature"]),
        str(payload["public_key"]),
        _fingerprint_text(payload["fingerprint"]),
    )


def _verify_artefact(
    context_tag: bytes,
    digest_hex: str,
    signature: str,
    public_key: str,
) -> tuple[bool, str]:
    """Real verification through PQCSigner.verify_signature_static; fails closed.

    The length checks are a fast-fail in front of the cryptography. The old
    defect class this module had — trusting a signature prefix or a length
    as proof — is exactly what this function refuses to do.
    """
    if not isinstance(signature, str) or len(signature) != SIGNATURE_HEX_LENGTH:
        return False, f"signature must be {SIGNATURE_HEX_LENGTH} hex characters"
    if not isinstance(public_key, str) or len(public_key) != PUBLIC_KEY_HEX_LENGTH:
        return False, f"public key must be {PUBLIC_KEY_HEX_LENGTH} hex characters"
    if PQCSigner.verify_signature_static(digest_hex, signature, public_key, context_tag):
        return True, "verified"
    return False, "signature does not verify under the recorded public key"


# Win32 structures. Plain ctypes types throughout so the definitions parse on
# every platform; nothing Windows-specific is touched until a win32 check
# guards the call.

class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    """PSAPI process memory counters."""
    _fields_ = [
        ("cb", ctypes.c_uint32),
        ("PageFaultCount", ctypes.c_uint32),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


class MEMORY_BASIC_INFORMATION64(ctypes.Structure):
    """64-bit Memory Basic Information as VirtualQueryEx fills it."""
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", ctypes.c_uint32),
        ("Alignment1", ctypes.c_uint32),
        ("RegionSize", ctypes.c_size_t),
        ("State", ctypes.c_uint32),
        ("Protect", ctypes.c_uint32),
        ("Type", ctypes.c_uint32),
        ("Alignment2", ctypes.c_uint32),
    ]


_TELEMETRY_BINDINGS: list[Any] = []


def _load_telemetry_bindings() -> tuple[Any, Any]:
    """One-time kernel32/psapi load for process telemetry (Windows only)."""
    if _TELEMETRY_BINDINGS:
        return _TELEMETRY_BINDINGS[0], _TELEMETRY_BINDINGS[1]
    kernel32: Any = None
    psapi: Any = None
    if sys.platform.startswith("win"):
        try:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            kernel32.GetProcessHandleCount.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_uint32),
            ]
            kernel32.GetProcessHandleCount.restype = ctypes.c_int
            psapi.GetProcessMemoryInfo.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
                ctypes.c_uint32,
            ]
            psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        except (OSError, AttributeError):
            kernel32 = None
            psapi = None
    _TELEMETRY_BINDINGS.append(kernel32)
    _TELEMETRY_BINDINGS.append(psapi)
    return kernel32, psapi


def process_memory_telemetry() -> dict[str, int]:
    """Working set KB and handle count, honestly sourced per platform.

    Windows reads the live counters through psapi. POSIX falls back to
    ru_maxrss (KiB on Linux, bytes on macOS — recorded raw either way).
    Handle counts are a Windows concept; off Windows the count is zero,
    not invented.

    >>> sorted(process_memory_telemetry())
    ['handle_count', 'working_set_kb']
    """
    kernel32, psapi = _load_telemetry_bindings()
    if kernel32 is not None and psapi is not None:
        try:
            handle = kernel32.GetCurrentProcess()
            counts = ctypes.c_uint32()
            handles = counts.value if kernel32.GetProcessHandleCount(handle, ctypes.byref(counts)) else 0
            working_set_kb = 0
            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                working_set_kb = int(counters.WorkingSetSize) // 1024
            return {"working_set_kb": working_set_kb, "handle_count": handles}
        except Exception:
            return {"working_set_kb": 0, "handle_count": 0}
    try:
        import resource

        return {
            "working_set_kb": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
            "handle_count": 0,
        }
    except Exception:
        return {"working_set_kb": 0, "handle_count": 0}


# Wire data model. Every signed artefact carries digest, signature,
# public_key and fingerprint, and every one can re-derive its own digest from
# the fields a verifier can see.

@dataclass
class MemoryRegionDescriptor:
    """One committed virtual-memory region as VirtualQueryEx reported it."""
    base_address_hex: str
    region_size_bytes: int
    protect_flags: int
    state_flags: int
    type_flags: int
    is_rwx: bool
    is_private_exec: bool
    page_digest: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class WatchdogScanReport:
    """Signed memory-audit report from EnclaveMemoryWatchdog.

    ``scan_backend`` is inside the digest on purpose: a report from the
    POSIX simulation can never be edited to claim it came from a live
    VirtualQueryEx sweep without breaking the signature.
    """
    scan_id: str
    timestamp: str
    scan_backend: str
    pages_scanned: int
    canaries_verified: int
    canaries_total: int
    memory_integrity_pct: float
    status: str
    violations_detected: list[str]
    rwx_pages_detected: int = 0
    private_executable_pages: int = 0
    working_set_kb: int = 0
    handle_count: int = 0
    golden_hash_match: bool = True
    audit_digest: str = ""
    signature: str = ""
    public_key: str = ""
    fingerprint: str = ""

    def calculate_digest(self) -> str:
        payload = (
            f"{self.scan_id}|{self.timestamp}|{self.scan_backend}|{self.pages_scanned}|"
            f"{self.canaries_verified}/{self.canaries_total}|"
            f"{self.memory_integrity_pct:.2f}|{self.status}|"
            f"{self.rwx_pages_detected}|{self.private_executable_pages}|"
            f"{self.working_set_kb}|{self.handle_count}|{self.golden_hash_match}"
        )
        return _domain_digest(DOMAIN_WATCHDOG_REPORT, payload)

    def verify(self) -> tuple[bool, str]:
        expected = self.calculate_digest()
        if not _ct_eq(self.audit_digest, expected):
            return False, "report digest does not match its recorded fields"
        return _verify_artefact(
            SIG_CONTEXT_WATCHDOG, self.audit_digest, self.signature, self.public_key
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HeartbeatPulseDTO:
    """Signed liveliness pulse. uptime is metadata; the digest commits the rest."""
    pulse_id: str
    timestamp: str
    enclave_id: str
    sequence_number: int
    pcr_10_hash: str
    uptime_seconds: float
    signature: str
    public_key: str
    working_set_kb: int = 0
    handle_count: int = 0
    hardware_tpm_anchored: bool = False
    pcr_source: str = "software-simulation"
    fingerprint: str = ""
    digest: str = ""

    def calculate_digest(self) -> str:
        payload = (
            f"{self.pulse_id}|{self.enclave_id}|{self.sequence_number}|"
            f"{self.pcr_10_hash}|{self.timestamp}|"
            f"{self.working_set_kb}|{self.handle_count}"
        )
        return _domain_digest(DOMAIN_PULSE, payload)

    def verify(self) -> tuple[bool, str]:
        expected = self.calculate_digest()
        if not _ct_eq(self.digest, expected):
            return False, "pulse digest does not match its recorded fields"
        return _verify_artefact(
            SIG_CONTEXT_PULSE, self.digest, self.signature, self.public_key
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ByzantineViolationEvent:
    """One anomaly inside the breaker's sliding window."""
    event_id: str
    timestamp: float
    entity_id: str
    entity_type: str
    category: AnomalyCategory
    severity: AnomalySeverity
    weight: float
    evidence_digest: str
    description: str
    raw_telemetry: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        res = asdict(self)
        res["category"] = self.category.value
        res["severity"] = self.severity.value
        return res


@dataclass
class AgentQuarantineRecord:
    """Reputation and isolation state for one sovereign agent."""
    agent_id: str
    status: AgentQuarantineStatus
    reputation_score: float
    violations_count: int
    quarantine_started_at: float | None = None
    quarantine_expires_at: float | None = None
    isolation_actions: list[ContainmentAction] = field(default_factory=list)
    violation_history: list[str] = field(default_factory=list)
    re_attestation_challenge: str | None = None
    re_attestation_token: str | None = None

    def to_dict(self) -> dict[str, Any]:
        res = asdict(self)
        res["status"] = self.status.value
        res["isolation_actions"] = [action.value for action in self.isolation_actions]
        return res


@dataclass
class SlashingCertificate:
    """Stake-slashing certificate, signed and anchored into the leaf tree."""
    certificate_id: str
    timestamp: str
    violator_id: str
    violator_type: str
    slashing_tier: SlashingTier
    percentage_slashed: float
    initial_stake_usd: float
    slashed_amount_usd: float
    remaining_stake_usd: float
    cause_event_id: str
    merkle_anchor: str
    signature: str
    public_key: str = ""
    fingerprint: str = ""
    slashed_by: str = "HARMOS_SENTINEL_SLASH_KERNEL"

    def certificate_digest(self) -> str:
        payload = (
            f"SLASHING|{self.certificate_id}|{self.timestamp}|{self.violator_id}|"
            f"{self.slashing_tier.value}|{self.percentage_slashed:.2f}|"
            f"{self.slashed_amount_usd:.2f}|{self.remaining_stake_usd:.2f}|"
            f"{self.cause_event_id}"
        )
        return _domain_digest(DOMAIN_SLASH_CERT, payload)

    def to_dict(self) -> dict[str, Any]:
        res = asdict(self)
        res["slashing_tier"] = self.slashing_tier.value
        return res


@dataclass
class TripProof:
    """Signed proof that the breaker moved into OPEN."""
    proof_id: str
    timestamp: str
    reason: str
    triggered_by: str
    from_state: str
    to_state: str
    critical_violations: int
    decayed_score: float
    digest: str = ""
    signature: str = ""
    public_key: str = ""
    fingerprint: str = ""

    def calculate_digest(self) -> str:
        payload = (
            f"{self.proof_id}|{self.timestamp}|{self.from_state}>{self.to_state}|"
            f"{self.reason}|{self.triggered_by}|"
            f"{self.critical_violations}|{self.decayed_score:.3f}"
        )
        return _domain_digest(DOMAIN_TRIP, payload)

    def verify(self) -> tuple[bool, str]:
        expected = self.calculate_digest()
        if not _ct_eq(self.digest, expected):
            return False, "trip proof digest does not match its fields"
        return _verify_artefact(
            SIG_CONTEXT_BREAKER_TRIP, self.digest, self.signature, self.public_key
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ResetProof:
    """Signed proof that the breaker returned to CLOSED."""
    proof_id: str
    timestamp: str
    authorized_by: str
    role: str
    note: str
    from_state: str
    to_state: str
    digest: str = ""
    signature: str = ""
    public_key: str = ""
    fingerprint: str = ""

    def calculate_digest(self) -> str:
        payload = (
            f"{self.proof_id}|{self.timestamp}|{self.from_state}>{self.to_state}|"
            f"{self.authorized_by}|{self.role}|{self.note}"
        )
        return _domain_digest(DOMAIN_RESET, payload)

    def verify(self) -> tuple[bool, str]:
        expected = self.calculate_digest()
        if not _ct_eq(self.digest, expected):
            return False, "reset proof digest does not match its fields"
        return _verify_artefact(
            SIG_CONTEXT_BREAKER_RESET, self.digest, self.signature, self.public_key
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HalfOpenProof:
    """Signed proof that the breaker entered HALF_OPEN after its cooldown."""
    proof_id: str
    timestamp: str
    from_state: str
    to_state: str
    cooldown_elapsed_seconds: float
    digest: str = ""
    signature: str = ""
    public_key: str = ""
    fingerprint: str = ""

    def calculate_digest(self) -> str:
        payload = (
            f"{self.proof_id}|{self.timestamp}|{self.from_state}>{self.to_state}|"
            f"{self.cooldown_elapsed_seconds:.1f}"
        )
        return _domain_digest(DOMAIN_HALF_OPEN, payload)

    def verify(self) -> tuple[bool, str]:
        expected = self.calculate_digest()
        if not _ct_eq(self.digest, expected):
            return False, "half-open proof digest does not match its fields"
        return _verify_artefact(
            SIG_CONTEXT_BREAKER_HALF_OPEN, self.digest, self.signature, self.public_key
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ContainmentProof:
    """Signed proof of one DEFCON transition, with its honest enforcement label."""
    proof_id: str
    timestamp: str
    from_level: str
    to_level: str
    reason: str
    triggered_by: str
    role: str
    enforcement_mode: str
    digest: str = ""
    signature: str = ""
    public_key: str = ""
    fingerprint: str = ""

    def calculate_digest(self) -> str:
        payload = (
            f"{self.proof_id}|{self.timestamp}|{self.from_level}>{self.to_level}|"
            f"{self.reason}|{self.triggered_by}|{self.role}|{self.enforcement_mode}"
        )
        return _domain_digest(DOMAIN_CONTAINMENT, payload)

    def verify(self) -> tuple[bool, str]:
        expected = self.calculate_digest()
        if not _ct_eq(self.digest, expected):
            return False, "containment proof digest does not match its fields"
        return _verify_artefact(
            SIG_CONTEXT_CONTAINMENT, self.digest, self.signature, self.public_key
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EmergencyContainmentReceipt:
    """Signed receipt for the actuation sequence run at DEFCON 1."""
    receipt_id: str
    triggered_at: str
    triggered_by: str
    reason: str
    defcon_level: DefconLevel
    actions_actuated: list[ContainmentAction]
    nodes_isolated: list[str]
    session_keys_zeroized: bool
    network_conduits_severed: bool
    preemption_barrier_us: float = 0.0
    enforcement_mode: str = "ADVISORY_IN_PROCESS_FLAG"
    digest: str = ""
    signature: str = ""
    public_key: str = ""
    fingerprint: str = ""

    def calculate_digest(self) -> str:
        payload = (
            f"{self.receipt_id}|{self.triggered_at}|{self.triggered_by}|{self.reason}|"
            f"{self.defcon_level.value}|"
            f"{'+'.join(action.value for action in self.actions_actuated)}|"
            f"{'+'.join(sorted(self.nodes_isolated))}|"
            f"{self.session_keys_zeroized}|{self.network_conduits_severed}|"
            f"{self.preemption_barrier_us:.2f}|{self.enforcement_mode}"
        )
        return _domain_digest(DOMAIN_CONTAINMENT, payload)

    def verify(self) -> tuple[bool, str]:
        expected = self.calculate_digest()
        if not _ct_eq(self.digest, expected):
            return False, "containment receipt digest does not match its fields"
        return _verify_artefact(
            SIG_CONTEXT_CONTAINMENT, self.digest, self.signature, self.public_key
        )

    def to_dict(self) -> dict[str, Any]:
        res = asdict(self)
        res["defcon_level"] = self.defcon_level.value
        res["actions_actuated"] = [action.value for action in self.actions_actuated]
        return res


@dataclass
class CircuitBreakerStatusReport:
    """Point-in-time breaker telemetry."""
    breaker_state: str
    breaker_open: bool
    trip_reason: str
    opened_at_iso: str
    active_violations_in_window: int
    critical_violations_in_window: int
    decayed_anomaly_score: float
    recommended_defcon: str
    recommended_defcon_level: int
    failure_threshold: int
    window_seconds: float
    half_life_seconds: float
    cooldown_seconds: float
    half_open_eligible: bool
    history_proofs_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DeadMansSwitchStatus:
    """Dead man's switch timer state."""
    armed: bool
    last_pulse_timestamp: float
    silence_duration_seconds: float
    timeout_threshold_seconds: float
    tripped: bool
    time_until_trip_seconds: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EnclaveMemoryWatchdog:
    """Memory watcher: W^X audit, canary guards, code baseline, signed reports.

    On Windows the page sweep is real — VirtualQueryEx walks this process's
    committed regions and flags PAGE_EXECUTE_READWRITE as a code-injection
    vector. Off Windows there is no equivalent API, so the scan reports zero
    pages under the "posix-simulation" label rather than inventing a count;
    a fabricated number would end up inside a signed report, which is the
    one place a lie cannot be allowed to live.

    Canary guards are random token buffers placed at object birth; any
    mutation of one between scans is heap or overrun damage by definition.
    The golden image hash is a placeholder baseline — a deployment pins the
    measured digest of the image it actually shipped.

    Drills need no signing key; the signed report does:

    >>> watchdog = EnclaveMemoryWatchdog(canary_count=4)
    >>> watchdog.scan_backend in ("win32-virtualquery", "posix-simulation")
    True
    >>> watchdog.verify_canaries()
    (4, 4, [])
    >>> watchdog.verify_code_integrity()
    (True, [])
    >>> watchdog.simulate_tamper(canary_index=2, corrupt_image=True)
    >>> verified, total, faults = watchdog.verify_canaries()
    >>> (verified, total)
    (3, 4)
    >>> faults[0].startswith("Canary Token #02")
    True
    >>> ok, code_faults = watchdog.verify_code_integrity()
    >>> ok
    False
    >>> len(code_faults)
    1
    >>> watchdog.restore_canaries()
    >>> watchdog.verify_canaries()
    (4, 4, [])
    >>> watchdog.verify_code_integrity()
    (True, [])
    >>> try:
    ...     watchdog.assert_scan_fresh(max_age_seconds=60.0)
    ... except WatchdogTimeoutError:
    ...     print("no scan on record")
    no scan on record
    >>> import os
    >>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
    >>> try:
    ...     watchdog.execute_scan()
    ... except KeyNotConfiguredError:
    ...     print("no key, no signed report")
    ... finally:
    ...     if saved is not None:
    ...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
    no key, no signed report
    """

    def __init__(
        self,
        canary_count: int = 16,
        page_scan_limit: int = 2048,
        signer: PQCSigner | None = None,
    ) -> None:
        if canary_count < 1:
            raise ValueError(f"canary_count must be >= 1, got {canary_count}")
        if page_scan_limit < 1:
            raise ValueError(f"page_scan_limit must be >= 1, got {page_scan_limit}")
        self.canary_count = canary_count
        self.page_scan_limit = page_scan_limit
        self._is_windows = sys.platform.startswith("win")
        self._init_win32_bindings()

        self.canary_keys: list[str] = [secrets.token_hex(16) for _ in range(canary_count)]
        self.canary_expected_hashes: list[str] = [
            _domain_digest(DOMAIN_CANARY, token) for token in self.canary_keys
        ]
        self._canary_buffers: list[bytearray] = [
            bytearray(bytes.fromhex(token)) for token in self.canary_keys
        ]

        self.golden_image_hash: str = _domain_digest(
            DOMAIN_CODE_IMAGE, "HARMOS_ENCLAVE_GOLDEN_BOOT_IMAGE_V1"
        )
        self.current_image_hash: str = self.golden_image_hash

        self.scan_counter: int = 0
        self.last_scan_report: WatchdogScanReport | None = None
        self.last_scan_at: float = 0.0
        self._signing = _SigningContext(signer)

    def _init_win32_bindings(self) -> None:
        self._kernel32: Any = None
        if not self._is_windows:
            return
        try:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        except OSError:
            return
        try:
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            kernel32.VirtualQueryEx.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(MEMORY_BASIC_INFORMATION64),
                ctypes.c_size_t,
            ]
            kernel32.VirtualQueryEx.restype = ctypes.c_size_t
        except AttributeError:
            return
        self._kernel32 = kernel32

    @property
    def scan_backend(self) -> str:
        if self._is_windows and self._kernel32 is not None:
            return "win32-virtualquery"
        return "posix-simulation"

    @property
    def canary_buffers(self) -> list[bytearray]:
        """Live canary pages. Read-only view for the PCR audit endpoint."""
        return self._canary_buffers

    def canary_digest(self, index: int) -> str:
        """Domain-separated digest of the live canary page at ``index``."""
        return _domain_digest(DOMAIN_CANARY, bytes(self._canary_buffers[index]).hex())

    def get_process_telemetry(self) -> dict[str, int]:
        """Working set and handle counts; see process_memory_telemetry()."""
        return process_memory_telemetry()

    def scan_virtual_memory_pages(
        self,
    ) -> tuple[int, int, int, list[str], list[MemoryRegionDescriptor]]:
        """Walk committed regions looking for W^X violations.

        Returns (pages_scanned, rwx_pages, private_exec_pages, violations,
        descriptors). Off Windows the honest answer is zero pages: there is
        no VirtualQueryEx here, and a made-up figure would be signed into a
        report that auditors have to trust.
        """
        pages_scanned = 0
        rwx_pages = 0
        private_exec_pages = 0
        violations: list[str] = []
        descriptors: list[MemoryRegionDescriptor] = []

        if not self._is_windows or self._kernel32 is None:
            return pages_scanned, rwx_pages, private_exec_pages, violations, descriptors

        mbi = MEMORY_BASIC_INFORMATION64()
        handle = self._kernel32.GetCurrentProcess()
        current_address = 0x10000
        max_address = 0x7FFFFFFF0000

        while current_address < max_address and pages_scanned < self.page_scan_limit:
            result = self._kernel32.VirtualQueryEx(
                handle,
                ctypes.c_void_p(current_address),
                ctypes.byref(mbi),
                ctypes.sizeof(mbi),
            )
            if result == 0:
                break

            pages_scanned += 1
            is_rwx = False
            is_private_exec = False

            if mbi.State == MEM_COMMIT:
                if (mbi.Protect & PAGE_EXECUTE_READWRITE) == PAGE_EXECUTE_READWRITE:
                    is_rwx = True
                    rwx_pages += 1
                    violations.append(
                        f"W^X violation at 0x{current_address:X}: region of "
                        f"{mbi.RegionSize} bytes is PAGE_EXECUTE_READWRITE "
                        f"(code injection vector)"
                    )
                elif mbi.Type == MEM_PRIVATE and mbi.Protect & (
                    PAGE_EXECUTE | PAGE_EXECUTE_READ
                ):
                    is_private_exec = True
                    private_exec_pages += 1

                descriptors.append(
                    MemoryRegionDescriptor(
                        base_address_hex=f"0x{current_address:X}",
                        region_size_bytes=int(mbi.RegionSize),
                        protect_flags=int(mbi.Protect),
                        state_flags=int(mbi.State),
                        type_flags=int(mbi.Type),
                        is_rwx=is_rwx,
                        is_private_exec=is_private_exec,
                        page_digest=_domain_digest(
                            DOMAIN_REGION,
                            f"{current_address}:{mbi.RegionSize}:{mbi.Protect}:{mbi.Type}",
                        ),
                    )
                )

            next_address = (mbi.BaseAddress or current_address) + mbi.RegionSize
            if next_address <= current_address:
                break
            current_address = next_address

        return pages_scanned, rwx_pages, private_exec_pages, violations, descriptors

    def verify_canaries(self) -> tuple[int, int, list[str]]:
        """Check every guard buffer against its expected hash."""
        verified = 0
        violations: list[str] = []
        for index, (expected, buffer) in enumerate(
            zip(self.canary_expected_hashes, self._canary_buffers)
        ):
            actual = _domain_digest(DOMAIN_CANARY, buffer.hex())
            if _ct_eq(actual, expected):
                verified += 1
            else:
                violations.append(
                    f"Canary Token #{index:02d} corrupted: in-memory guard "
                    f"buffer mutated (overrun or heap damage detected)"
                )
        return verified, self.canary_count, violations

    def verify_code_integrity(self) -> tuple[bool, list[str]]:
        """Compare the running image hash against the golden baseline."""
        violations: list[str] = []
        is_valid = _ct_eq(self.current_image_hash, self.golden_image_hash)
        if not is_valid:
            violations.append(
                f"code section hash mismatch: golden={self.golden_image_hash[:12]}... "
                f"current={self.current_image_hash[:12]}... "
                f"inline hooking or binary patching detected"
            )
        return is_valid, violations

    def simulate_tamper(
        self, canary_index: int = 0, corrupt_image: bool = False
    ) -> None:
        """Controlled damage for drills and automated audits."""
        if 0 <= canary_index < len(self._canary_buffers):
            self._canary_buffers[canary_index][0] ^= 0xFF
        if corrupt_image:
            self.current_image_hash = _domain_digest(
                DOMAIN_CODE_IMAGE, "CORRUPTED_INJECTED_IMAGE"
            )

    def restore_canaries(self) -> None:
        """Return guards and baseline to their golden state after a drill."""
        for index, token in enumerate(self.canary_keys):
            self._canary_buffers[index] = bytearray(bytes.fromhex(token))
        self.current_image_hash = self.golden_image_hash

    def assert_scan_fresh(self, max_age_seconds: float = DEFAULT_SCAN_FRESHNESS_SECONDS) -> None:
        """Refuse to vouch for memory no scan has covered recently."""
        if self.last_scan_report is None:
            raise WatchdogTimeoutError("no watchdog scan has run yet")
        age = time.time() - self.last_scan_at
        if age > max_age_seconds:
            raise WatchdogTimeoutError(
                f"last scan is {age:.1f}s old, budget is {max_age_seconds:.1f}s"
            )

    def execute_scan(self, tamper_simulation: bool = False) -> WatchdogScanReport:
        """Full sweep, signed by the real signer.

        The signer resolves before any scanning work, so a missing key
        costs one function call rather than a wasted address-space walk.
        """
        self._signing.resolve()
        started = time.perf_counter()
        self.scan_counter += 1
        if tamper_simulation:
            self.simulate_tamper(canary_index=0, corrupt_image=True)

        pages, rwx, private_exec, page_faults, _descriptors = (
            self.scan_virtual_memory_pages()
        )
        verified, total, canary_faults = self.verify_canaries()
        golden_ok, code_faults = self.verify_code_integrity()
        telemetry = self.get_process_telemetry()

        faults = page_faults + canary_faults + code_faults
        penalty = rwx * 25.0 + (total - verified) * 12.5
        if not golden_ok:
            penalty += 35.0
        integrity = max(0.0, min(100.0, 100.0 - penalty))
        status = (
            "NOMINAL"
            if integrity >= 99.0 and not faults
            else "MEMORY_TAMPER_DETECTED"
        )

        report = WatchdogScanReport(
            scan_id=f"scan_{self.scan_counter:08d}",
            timestamp=_utc_now_iso(),
            scan_backend=self.scan_backend,
            pages_scanned=pages,
            canaries_verified=verified,
            canaries_total=total,
            memory_integrity_pct=round(integrity, 2),
            status=status,
            violations_detected=faults,
            rwx_pages_detected=rwx,
            private_executable_pages=private_exec,
            working_set_kb=telemetry["working_set_kb"],
            handle_count=telemetry["handle_count"],
            golden_hash_match=golden_ok,
        )
        report.audit_digest = report.calculate_digest()
        signature, public_key, fingerprint = _sign_artefact(
            self._signing, SIG_CONTEXT_WATCHDOG, report.audit_digest
        )
        report.signature = signature
        report.public_key = public_key
        report.fingerprint = fingerprint

        self.last_scan_report = report
        self.last_scan_at = time.time()
        _record(_WATCHDOG_SCANS, backend=self.scan_backend, outcome=status)
        _observe(_DETECTION_LATENCY, time.perf_counter() - started)
        return report

    def verify_report(self, report: WatchdogScanReport) -> tuple[bool, str]:
        """Re-verify a report's digest and signature from its own fields."""
        if not isinstance(report, WatchdogScanReport):
            return False, "not a WatchdogScanReport"
        return report.verify()

    def __repr__(self) -> str:
        return (
            f"EnclaveMemoryWatchdog(backend={self.scan_backend!r}, "
            f"canaries={self.canary_count}, scans={self.scan_counter})"
        )


class CircuitBreaker:
    """Sliding-window anomaly breaker with exponential damping and signed transitions.

    CLOSED runs the window: each violation carries a severity weight, and
    the score decays as w_i * exp(-lambda * age) with a configurable
    half-life. Crossing the critical-count threshold or a decayed score of
    4.0 trips the breaker to OPEN and mints a signed TripProof. It stays
    OPEN for ``cooldown_seconds`` — hysteresis, so a flapping fault cannot
    ratchet containment on and off. After the cooldown, ``enter_half_open()``
    signs the move to HALF_OPEN, where one ``register_probe()`` either
    closes the breaker (signed ResetProof) or sends it straight back to
    OPEN (signed TripProof).

    Signing happens before any state flips. A breaker that cannot produce a
    proof refuses the transition and raises KeyNotConfiguredError, so an
    unsigned trip can never exist and the state left behind is the state
    that was actually provable.

    The window decays exponentially — 30-second half-life by default:

    >>> probe = CircuitBreaker(failure_threshold=50, window_seconds=120.0, half_life_seconds=30.0)
    >>> probe.violation_events.append(ByzantineViolationEvent(
    ...     event_id="fixture", timestamp=1000.0, entity_id="node-a", entity_type="NODE",
    ...     category=AnomalyCategory.REPLAY_ATTACK, severity=AnomalySeverity.CRITICAL,
    ...     weight=3.0, evidence_digest="0" * 64, description="fixture event",
    ... ))
    >>> round(probe.decayed_score(1030.0), 6)
    1.5
    >>> probe.recommend_defcon(critical_count=0, decayed_score=2.6).value
    'DEFCON_2_HIGH'

    Transitions sign before they flip; with no key a trip is refused and
    the breaker stays CLOSED:

    >>> import os
    >>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
    >>> hot = CircuitBreaker(failure_threshold=1)
    >>> try:
    ...     hot.record_violation(reason="doctest: catastrophic", severity=AnomalySeverity.CATASTROPHIC)
    ... except KeyNotConfiguredError:
    ...     print("trip refused")
    ... finally:
    ...     if saved is not None:
    ...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
    trip refused
    >>> hot.state.value
    'CLOSED'

    State-machine guards run before any signing, so they cost nothing:

    >>> cool = CircuitBreaker(failure_threshold=99, cooldown_seconds=3600.0)
    >>> cool.assert_closed("doctest")
    >>> try:
    ...     cool.enter_half_open()
    ... except BreakerOpenError:
    ...     print("half-open requires OPEN")
    half-open requires OPEN
    >>> try:
    ...     cool.register_probe(success=True)
    ... except BreakerOpenError:
    ...     print("probe requires HALF_OPEN")
    probe requires HALF_OPEN
    >>> try:
    ...     cool.reset(authorized_by="doctest", role="INTERN")
    ... except PolicyViolationError:
    ...     print("role refused")
    role refused
    """

    def __init__(
        self,
        failure_threshold: int = DEFAULT_FAILURE_THRESHOLD,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        half_life_seconds: float = DEFAULT_HALF_LIFE_SECONDS,
        cooldown_seconds: float = DEFAULT_COOLDOWN_SECONDS,
        signer: PQCSigner | None = None,
        on_trip: Callable[[str, str], None] | None = None,
    ) -> None:
        if failure_threshold < 1:
            raise ValueError(f"failure_threshold must be >= 1, got {failure_threshold}")
        if window_seconds <= 0.0:
            raise ValueError(f"window_seconds must be positive, got {window_seconds}")
        if half_life_seconds <= 0.0:
            raise ValueError(f"half_life_seconds must be positive, got {half_life_seconds}")
        if cooldown_seconds < 0.0:
            raise ValueError(f"cooldown_seconds cannot be negative, got {cooldown_seconds}")

        self.failure_threshold = failure_threshold
        self.window_seconds = window_seconds
        self.half_life_seconds = half_life_seconds
        self.cooldown_seconds = cooldown_seconds
        # lambda = ln2 / half_life; flooring at 1s keeps the exponent sane.
        self._decay_lambda = math.log(2.0) / max(half_life_seconds, 1.0)
        self.on_trip = on_trip

        self.violation_events: list[ByzantineViolationEvent] = []
        self.state: BreakerState = BreakerState.CLOSED
        self.trip_reason: str = ""
        self.opened_at: float = 0.0
        self.opened_at_iso: str = "N/A"

        self.trip_proofs: list[TripProof] = []
        self.reset_proofs: list[ResetProof] = []
        self.half_open_proofs: list[HalfOpenProof] = []

        self._signing = _SigningContext(signer)

    def decayed_score(self, now: float | None = None) -> float:
        """S(t) = sum of weight * exp(-lambda * age) over the live window."""
        current = time.time() if now is None else now
        score = 0.0
        for event in self.violation_events:
            age = current - event.timestamp
            if 0.0 <= age <= self.window_seconds:
                score += event.weight * math.exp(-self._decay_lambda * age)
        return score

    def recommend_defcon(self, critical_count: int, decayed_score: float) -> DefconLevel:
        """Pure threshold mapping; DEFCON 1 here means 'trip', the controller owns the level."""
        if critical_count >= self.failure_threshold or decayed_score >= SCORE_TRIP_THRESHOLD:
            return DefconLevel.DEFCON_1_CONTAINMENT
        if critical_count >= 2 or decayed_score >= SCORE_DEFCON_2:
            return DefconLevel.DEFCON_2_HIGH
        if critical_count >= 1 or decayed_score >= SCORE_DEFCON_3:
            return DefconLevel.DEFCON_3_ELEVATED
        if decayed_score > SCORE_DEFCON_4:
            return DefconLevel.DEFCON_4_GUARDED
        return DefconLevel.DEFCON_5_NORMAL

    @property
    def is_contained(self) -> bool:
        """True while the breaker is OPEN — containment is active."""
        return self.state is BreakerState.OPEN

    @property
    def is_contained(self) -> bool:
        """True while the breaker is OPEN — containment is active."""
        return self.state is BreakerState.OPEN

    @property
    def is_contained(self) -> bool:
        """True while the breaker is OPEN — containment is active."""
        return self.state is BreakerState.OPEN

    def _critical_count(self) -> int:
        return sum(
            1
            for event in self.violation_events
            if event.severity
            in (AnomalySeverity.HIGH, AnomalySeverity.CRITICAL, AnomalySeverity.CATASTROPHIC)
        )

    def _prune_window(self, now: float) -> None:
        self.violation_events = [
            event
            for event in self.violation_events
            if (now - event.timestamp) <= self.window_seconds
        ]

    def record_violation(
        self,
        reason: str,
        category: AnomalyCategory = AnomalyCategory.BUFFER_OVERRUN,
        severity: AnomalySeverity = AnomalySeverity.HIGH,
        entity_id: str = "node_system_local",
        entity_type: str = "NODE",
        raw_telemetry: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fold one anomaly into the window and act on the thresholds.

        While OPEN, events are still recorded for forensics — the breaker
        does not go blind because it is already tripped. In HALF_OPEN, any
        violation is a failed probe and re-opens immediately.
        """
        now = time.time()
        weight = SEVERITY_WEIGHTS.get(severity, 1.0)
        event = ByzantineViolationEvent(
            event_id=f"viol_{secrets.token_hex(8)}",
            timestamp=now,
            entity_id=entity_id,
            entity_type=entity_type,
            category=category,
            severity=severity,
            weight=weight,
            evidence_digest=_domain_digest(
                DOMAIN_VIOLATION, f"{now}:{entity_id}:{reason}"
            ),
            description=reason,
            raw_telemetry=dict(raw_telemetry or {}),
        )
        self.violation_events.append(event)
        self._prune_window(now)

        if self.state is BreakerState.OPEN:
            return {
                "status": "ALREADY_OPEN",
                "breaker_state": self.state.value,
                "trip_reason": self.trip_reason,
                "active_violations_in_window": len(self.violation_events),
                "event_id": event.event_id,
            }

        if self.state is BreakerState.HALF_OPEN:
            proof = self.trip(
                reason=f"half-open probe failed: {reason}",
                triggered_by="AUTONOMOUS_ANOMALY_WATCHDOG",
            )
            return {
                "status": "REOPENED",
                "breaker_state": self.state.value,
                "trip_proof": proof.to_dict(),
                "event_id": event.event_id,
            }

        critical = self._critical_count()
        score = self.decayed_score(now)

        if critical >= self.failure_threshold or score >= SCORE_TRIP_THRESHOLD:
            proof = self.trip(
                reason=f"autonomous breach: {critical} critical violations in window "
                f"(score={score:.2f}). last: {reason}",
                triggered_by="AUTONOMOUS_ANOMALY_WATCHDOG",
            )
            return {
                "status": "TRIPPED",
                "breaker_state": self.state.value,
                "trip_proof": proof.to_dict(),
                "critical_violations_in_window": critical,
                "decayed_anomaly_score": round(score, 3),
                "event_id": event.event_id,
            }

        recommended = self.recommend_defcon(critical, score)
        return {
            "status": "RECORDED",
            "breaker_state": self.state.value,
            "recommended_defcon": recommended.value,
            "recommended_defcon_level": defcon_numeric(recommended),
            "active_violations_in_window": len(self.violation_events),
            "critical_violations_in_window": critical,
            "decayed_anomaly_score": round(score, 3),
            "threshold": self.failure_threshold,
            "event_id": event.event_id,
        }

    def trip(
        self,
        reason: str = "MANUAL_OR_AUTONOMOUS_TRIP",
        triggered_by: str = "SECURITY_OFFICER",
    ) -> TripProof:
        """Move to OPEN under a signed proof. Sign first, flip after."""
        if self.state is BreakerState.OPEN:
            raise BreakerOpenError("the breaker is already open")

        from_state = self.state
        now = time.time()
        score = round(self.decayed_score(now), 3)
        critical = self._critical_count()
        proof_id = f"trip_{secrets.token_hex(8)}"
        timestamp = _utc_now_iso()

        draft = TripProof(
            proof_id=proof_id,
            timestamp=timestamp,
            reason=reason,
            triggered_by=triggered_by,
            from_state=from_state.value,
            to_state=BreakerState.OPEN.value,
            critical_violations=critical,
            decayed_score=score,
        )
        draft.digest = draft.calculate_digest()
        signature, public_key, fingerprint = _sign_artefact(
            self._signing, SIG_CONTEXT_BREAKER_TRIP, draft.digest
        )
        draft.signature = signature
        draft.public_key = public_key
        draft.fingerprint = fingerprint

        self.state = BreakerState.OPEN
        self.opened_at = now
        self.opened_at_iso = timestamp
        self.trip_reason = reason
        self.trip_proofs.append(draft)

        if self.violation_events:
            oldest = min(event.timestamp for event in self.violation_events)
            _observe(_DETECTION_LATENCY, max(0.0, now - oldest))
        _record(_BREAKER_TRIPS, outcome="ok")
        _log.error(
            "sentinel.breaker_tripped",
            reason=reason,
            triggered_by=triggered_by,
            score=score,
        )

        if self.on_trip is not None:
            try:
                self.on_trip(reason, triggered_by)
            except Exception as exc:
                # The proof exists; a failed actuation hook is an ops alarm,
                # not a reason to unwind the trip.
                _log.warning(
                    "sentinel.trip_callback_failed", error=type(exc).__name__
                )
        return draft

    def enter_half_open(self) -> HalfOpenProof:
        """After the cooldown, sign the move into the probing state."""
        if self.state is not BreakerState.OPEN:
            raise BreakerOpenError(
                f"half-open entry requires OPEN, not {self.state.value}"
            )
        elapsed = time.time() - self.opened_at
        if elapsed < self.cooldown_seconds:
            raise BreakerOpenError(
                f"cooldown not elapsed: {self.cooldown_seconds - elapsed:.1f}s remain"
            )

        proof_id = f"halfopen_{secrets.token_hex(8)}"
        timestamp = _utc_now_iso()
        draft = HalfOpenProof(
            proof_id=proof_id,
            timestamp=timestamp,
            from_state=BreakerState.OPEN.value,
            to_state=BreakerState.HALF_OPEN.value,
            cooldown_elapsed_seconds=round(elapsed, 1),
        )
        draft.digest = draft.calculate_digest()
        signature, public_key, fingerprint = _sign_artefact(
            self._signing, SIG_CONTEXT_BREAKER_HALF_OPEN, draft.digest
        )
        draft.signature = signature
        draft.public_key = public_key
        draft.fingerprint = fingerprint

        self.state = BreakerState.HALF_OPEN
        self.half_open_proofs.append(draft)
        _log.info("sentinel.breaker_half_open", cooldown_elapsed=round(elapsed, 1))
        return draft

    def register_probe(self, success: bool) -> TripProof | ResetProof:
        """Resolve a HALF_OPEN probe: close on success, re-open on failure."""
        if self.state is not BreakerState.HALF_OPEN:
            raise BreakerOpenError(
                f"probing requires HALF_OPEN, not {self.state.value}"
            )
        if success:
            return self._close_breaker(
                authorized_by="HALF_OPEN_PROBE",
                role="HALF_OPEN_PROBE",
                note="HALF_OPEN_PROBE_PASSED",
            )
        return self.trip(
            reason="half-open probe failed",
            triggered_by="AUTONOMOUS_ANOMALY_WATCHDOG",
        )

    def reset(
        self,
        authorized_by: str = "Security Officer",
        role: str = "SECURITY_OFFICER",
    ) -> dict[str, Any]:
        """Authorized return to CLOSED, with the window cleared for a fresh start."""
        role_name = role.upper()
        if role_name not in DEESCALATION_ROLES:
            raise PolicyViolationError(
                f"role {role!r} is not authorized to reset the breaker",
                details={"authorized_roles": sorted(DEESCALATION_ROLES)},
            )
        if self.state is BreakerState.CLOSED:
            return {"status": "ALREADY_CLOSED", "breaker_state": self.state.value}
        proof = self._close_breaker(
            authorized_by=authorized_by, role=role_name, note="AUTHORIZED_RESET"
        )
        return {"status": "RESET", "reset_proof": proof.to_dict()}

    def _close_breaker(self, authorized_by: str, role: str, note: str) -> ResetProof:
        from_state = self.state
        proof_id = f"reset_{secrets.token_hex(8)}"
        timestamp = _utc_now_iso()
        draft = ResetProof(
            proof_id=proof_id,
            timestamp=timestamp,
            authorized_by=authorized_by,
            role=role,
            note=note,
            from_state=from_state.value,
            to_state=BreakerState.CLOSED.value,
        )
        draft.digest = draft.calculate_digest()
        signature, public_key, fingerprint = _sign_artefact(
            self._signing, SIG_CONTEXT_BREAKER_RESET, draft.digest
        )
        draft.signature = signature
        draft.public_key = public_key
        draft.fingerprint = fingerprint

        self.state = BreakerState.CLOSED
        self.opened_at = 0.0
        self.opened_at_iso = "N/A"
        self.trip_reason = ""
        # Fresh window on close: hysteresis means stale events must not
        # re-trip the breaker the instant it recovers.
        self.violation_events.clear()
        self.reset_proofs.append(draft)
        _record(_BREAKER_TRIPS, outcome=f"closed:{note.lower()}")
        return draft

    def assert_closed(self, operation: str = "operation") -> None:
        """Gate for normal work; OPEN means refused."""
        if self.state is not BreakerState.CLOSED:
            raise BreakerOpenError(
                f"{operation} refused: breaker is {self.state.value}",
                details={"trip_reason": self.trip_reason},
            )

    def get_status_report(self) -> CircuitBreakerStatusReport:
        now = time.time()
        score = self.decayed_score(now)
        critical = self._critical_count()
        recommended = self.recommend_defcon(critical, score)
        elapsed = (now - self.opened_at) if self.opened_at else 0.0
        return CircuitBreakerStatusReport(
            breaker_state=self.state.value,
            breaker_open=self.state is not BreakerState.CLOSED,
            trip_reason=self.trip_reason or "NOMINAL",
            opened_at_iso=self.opened_at_iso,
            active_violations_in_window=len(self.violation_events),
            critical_violations_in_window=critical,
            decayed_anomaly_score=round(score, 3),
            recommended_defcon=recommended.value,
            recommended_defcon_level=defcon_numeric(recommended),
            failure_threshold=self.failure_threshold,
            window_seconds=self.window_seconds,
            half_life_seconds=self.half_life_seconds,
            cooldown_seconds=self.cooldown_seconds,
            half_open_eligible=(
                self.state is BreakerState.OPEN and elapsed >= self.cooldown_seconds
            ),
            history_proofs_count=(
                len(self.trip_proofs) + len(self.reset_proofs) + len(self.half_open_proofs)
            ),
        )

    def __repr__(self) -> str:
        return (
            f"CircuitBreaker(state={self.state.value}, "
            f"window={len(self.violation_events)}, "
            f"score={round(self.decayed_score(), 2)})"
        )


class ContainmentController:
    """DEFCON 1-5 ladder with signed transition proofs.

    Honesty first: ``ENFORCEMENT_MODE`` is ADVISORY_IN_PROCESS_FLAG. Moving
    the level flips a Python attribute and fires the registered callbacks —
    key zeroization, conduit severance — and nothing more. No hardware kill
    switch, no kernel preemption, no interface severance happens inside
    this class. Every status string carries the label, because a DEFCON
    level that claims hardware enforcement while being a flag would be a
    lie in a status field.

    Escalation is autonomous; any de-escalation requires a governance role,
    and leaving DEFCON 1 in particular raises ContainmentActiveError without
    one. Transitions sign before the level moves, exactly like the breaker.

    >>> controller = ContainmentController()
    >>> controller.defcon.value
    'DEFCON_5_NORMAL'
    >>> controller.enforcement_mode
    'ADVISORY_IN_PROCESS_FLAG'
    >>> controller.get_status()["defcon"]
    'DEFCON_5_NORMAL'
    >>> import os
    >>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
    >>> try:
    ...     controller.apply_defcon(DefconLevel.DEFCON_3_ELEVATED, reason="doctest drill")
    ... except KeyNotConfiguredError:
    ...     print("no key, no transition")
    ... finally:
    ...     if saved is not None:
    ...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
    no key, no transition
    >>> controller.defcon.value
    'DEFCON_5_NORMAL'
    """

    ENFORCEMENT_MODE: str = "ADVISORY_IN_PROCESS_FLAG"

    def __init__(
        self,
        signer: PQCSigner | None = None,
        citadel_zeroize_fn: Callable[[], bool] | None = None,
        conduit_sever_fn: Callable[[], int] | None = None,
    ) -> None:
        self.defcon: DefconLevel = DefconLevel.DEFCON_5_NORMAL
        self.zeroized: bool = False
        self.is_fleet_contained: bool = False
        self.contained_nodes: set[str] = set()

        self.proof_history: list[ContainmentProof] = []
        self.receipts: list[EmergencyContainmentReceipt] = []

        self._citadel_zeroize_fn = citadel_zeroize_fn
        self._conduit_sever_fn = conduit_sever_fn
        self._signing = _SigningContext(signer)

    def _assert_not_zeroized(self) -> None:
        if self.zeroized:
            raise ZeroizationActiveError(
                "keys were zeroized; the controller refuses further transitions"
            )

    def execute_preemption_barrier(self) -> float:
        """Wall-clock microseconds of an in-process fence-shaped loop.

        This measures Python's own overhead. No kernel preemption, no
        interrupt lock, no thread freeze occurs here, and the figure is
        reported as a measurement, never as enforcement.
        """
        started = time.perf_counter()
        accumulator = 0
        for _ in range(150):
            accumulator = (accumulator + 1) * 31 & 0xFFFFFFFF
        return round((time.perf_counter() - started) * 1_000_000.0, 2)

    def _run_zeroize_callback(self) -> bool:
        if self._citadel_zeroize_fn is None:
            return False
        try:
            return bool(self._citadel_zeroize_fn())
        except Exception as exc:
            _log.error("sentinel.zeroize_callback_failed", error=type(exc).__name__)
            return False

    def _run_sever_callback(self) -> int:
        if self._conduit_sever_fn is None:
            return 0
        try:
            return int(self._conduit_sever_fn())
        except Exception as exc:
            _log.error("sentinel.sever_callback_failed", error=type(exc).__name__)
            return 0

    def apply_defcon(
        self,
        level: DefconLevel,
        reason: str,
        triggered_by: str = "AUTONOMOUS_SENTINEL",
        role: str = "SENTINEL_AUTONOMOUS",
        compromised_nodes: list[str] | None = None,
    ) -> dict[str, Any]:
        """Move the ladder one rung under a signed proof.

        De-escalation needs a governance role; leaving DEFCON 1 without one
        raises ContainmentActiveError. Entering DEFCON 1 also actuates:
        preemption measurement, zeroize and sever callbacks, node isolation,
        and a second signed artefact — the containment receipt.
        """
        self._assert_not_zeroized()
        if not isinstance(level, DefconLevel):
            raise PolicyViolationError(f"{level!r} is not a DefconLevel")
        previous = self.defcon
        if level is previous:
            return {"status": "UNCHANGED", "defcon": previous.value}

        de_escalating = defcon_numeric(level) > defcon_numeric(previous)
        role_name = role.upper()
        if de_escalating:
            if previous is DefconLevel.DEFCON_1_CONTAINMENT and role_name not in DEESCALATION_ROLES:
                raise ContainmentActiveError(
                    f"leaving DEFCON 1 requires one of: {', '.join(sorted(DEESCALATION_ROLES))}",
                    details={"requested_role": role_name},
                )
            if role_name not in DEESCALATION_ROLES:
                raise PolicyViolationError(
                    f"role {role!r} may not de-escalate DEFCON",
                    details={"authorized_roles": sorted(DEESCALATION_ROLES)},
                )

        proof_id = f"defcon_{secrets.token_hex(8)}"
        timestamp = _utc_now_iso()
        draft = ContainmentProof(
            proof_id=proof_id,
            timestamp=timestamp,
            from_level=previous.value,
            to_level=level.value,
            reason=reason,
            triggered_by=triggered_by,
            role=role_name,
            enforcement_mode=self.ENFORCEMENT_MODE,
        )
        draft.digest = draft.calculate_digest()
        signature, public_key, fingerprint = _sign_artefact(
            self._signing, SIG_CONTEXT_CONTAINMENT, draft.digest
        )
        draft.signature = signature
        draft.public_key = public_key
        draft.fingerprint = fingerprint

        self.defcon = level
        self.proof_history.append(draft)
        _record(_CONTAINMENT_TRANSITIONS, from_level=previous.value, to_level=level.value)
        _log.error(
            "sentinel.defcon_transition",
            frm=previous.value,
            to=level.value,
            reason=reason,
        )

        receipt: EmergencyContainmentReceipt | None = None
        if level is DefconLevel.DEFCON_1_CONTAINMENT:
            receipt = self._actuate(reason, triggered_by, compromised_nodes)
        else:
            self.is_fleet_contained = False

        return {
            "status": "APPLIED",
            "from": previous.value,
            "to": level.value,
            "proof": draft.to_dict(),
            "receipt": receipt.to_dict() if receipt is not None else None,
        }

    def _actuate(
        self,
        reason: str,
        triggered_by: str,
        compromised_nodes: list[str] | None,
    ) -> EmergencyContainmentReceipt:
        # Resolve the signer before firing callbacks: the zeroize hook may
        # destroy the very key material we are about to sign with, and a
        # receipt that cannot be minted after the fact is an audit hole.
        self._signing.resolve()

        barrier_us = self.execute_preemption_barrier()
        zeroized = self._run_zeroize_callback()
        severed = self._run_sever_callback()
        nodes = sorted(set(compromised_nodes or ["node_mesh_local"]))

        receipt_id = f"contain_rcpt_{secrets.token_hex(12)}"
        draft = EmergencyContainmentReceipt(
            receipt_id=receipt_id,
            triggered_at=_utc_now_iso(),
            triggered_by=triggered_by,
            reason=reason,
            defcon_level=DefconLevel.DEFCON_1_CONTAINMENT,
            actions_actuated=[
                ContainmentAction.TOTAL_CONTAINMENT,
                ContainmentAction.ZEROIZE_MEMORY,
                ContainmentAction.SEVER_CONDUITS,
                ContainmentAction.REVOKE_KEYS,
            ],
            nodes_isolated=nodes,
            session_keys_zeroized=zeroized,
            network_conduits_severed=severed > 0,
            preemption_barrier_us=barrier_us,
            enforcement_mode=self.ENFORCEMENT_MODE,
        )
        draft.digest = draft.calculate_digest()
        signature, public_key, fingerprint = _sign_artefact(
            self._signing, SIG_CONTEXT_CONTAINMENT, draft.digest
        )
        draft.signature = signature
        draft.public_key = public_key
        draft.fingerprint = fingerprint

        self.contained_nodes.update(nodes)
        self.is_fleet_contained = True
        self.receipts.append(draft)
        _log.error(
            "sentinel.containment_actuated",
            receipt_id=receipt_id,
            nodes=len(nodes),
            zeroized=zeroized,
            severed=severed,
        )
        return draft

    def actuate_emergency_containment(
        self,
        reason: str,
        triggered_by: str = "AUTONOMOUS_SENTINEL",
        compromised_nodes: list[str] | None = None,
    ) -> dict[str, Any]:
        """Full DEFCON 1 actuation: transition proof plus containment receipt."""
        return self.apply_defcon(
            DefconLevel.DEFCON_1_CONTAINMENT,
            reason,
            triggered_by=triggered_by,
            compromised_nodes=compromised_nodes,
        )

    def deescalate(
        self,
        authorized_by: str = "Security Officer",
        role: str = "SECURITY_OFFICER",
        reason: str = "post-incident de-escalation",
    ) -> dict[str, Any]:
        """Return to DEFCON 5 under governance and stand the containment down."""
        result = self.apply_defcon(
            DefconLevel.DEFCON_5_NORMAL,
            reason,
            triggered_by=authorized_by,
            role=role,
        )
        self.contained_nodes.clear()
        if result.get("status") == "APPLIED":
            result["status"] = "DE_ESCALATED"
        return result

    def zeroize(self, reason: str = "tamper-suspected") -> dict[str, Any]:
        """Force DEFCON 1, fire the wipe hooks, then lock the controller.

        After this call every transition raises ZeroizationActiveError: a
        controller whose keys are gone cannot honestly mint proofs about
        its own state any more.
        """
        self._assert_not_zeroized()
        result = self.apply_defcon(
            DefconLevel.DEFCON_1_CONTAINMENT,
            f"zeroize: {reason}",
            triggered_by="SENTINEL_ZEROIZE",
        )
        self.zeroized = True
        result["zeroized"] = True
        return result

    def get_status(self) -> dict[str, Any]:
        return {
            "defcon": self.defcon.value,
            "defcon_level": defcon_numeric(self.defcon),
            "enforcement_mode": self.ENFORCEMENT_MODE,
            "zeroized": self.zeroized,
            "fleet_contained": self.is_fleet_contained,
            "contained_nodes": sorted(self.contained_nodes),
            "containment_proofs": len(self.proof_history),
            "containment_receipts": len(self.receipts),
        }

    def __repr__(self) -> str:
        return (
            f"ContainmentController(defcon={self.defcon.value}, "
            f"enforcement={self.ENFORCEMENT_MODE!r}, zeroized={self.zeroized})"
        )


class PulseMonitor:
    """Signed liveliness pulses and their verification.

    Each pulse commits the enclave id, a monotonic sequence counter, the
    PCR-10 measurement register, the telemetry pair and a UTC timestamp,
    digested under the pulse domain and signed with ML-DSA-87 through the
    one real signer. Verification recomputes the digest, then checks the
    signature through PQCSigner.verify_signature_static — never a prefix
    check, never a length standing in for cryptography — then enforces
    sequence monotonicity and replay refusal against the last pulse seen.

    The PCR-10 register here is a software simulation that follows the TCG
    extend formula faithfully; hardware_tpm_anchored is False on every
    pulse this class emits, and pcr_source says "software-simulation". A
    pulse that claimed hardware anchoring without a chip behind it would be
    a forged attestation with extra steps.

    >>> monitor = PulseMonitor(enclave_id="enclave-doctest")
    >>> monitor.pcr_source
    'software-simulation'
    >>> monitor.hardware_tpm_anchored
    False
    >>> before = monitor.pcr_10_current
    >>> monitor.extend_pcr_10("boot-measurement") == before
    False
    >>> import os
    >>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
    >>> try:
    ...     monitor.emit_pulse()
    ... except KeyNotConfiguredError:
    ...     print("no key, no pulse")
    ... finally:
    ...     if saved is not None:
    ...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
    no key, no pulse
    >>> forged = HeartbeatPulseDTO(
    ...     pulse_id="pulse_00000001", timestamp="2026-01-01T00:00:00Z",
    ...     enclave_id="enclave-doctest", sequence_number=1,
    ...     pcr_10_hash="ab" * 32, uptime_seconds=0.0,
    ...     signature="00" * 4627, public_key="00" * 2592,
    ... )
    >>> forged.digest = forged.calculate_digest()
    >>> ok, why = monitor.verify_pulse(forged)
    >>> ok
    False
    >>> why
    'pulse signature rejected: signature does not verify under the recorded public key'
    """

    def __init__(
        self,
        enclave_id: str = "sentinel_enclave_01",
        pcr_initial_seed: str = "PCR_10_SOFTWARE_SIMULATION_INITIAL_STATE",
        signer: PQCSigner | None = None,
    ) -> None:
        if not enclave_id:
            raise ValueError("enclave_id must be a non-empty string")
        self.enclave_id = enclave_id
        self.sequence_number = 0
        self.start_time = time.time()
        self.pulses_history: list[HeartbeatPulseDTO] = []
        self.last_pulse: HeartbeatPulseDTO | None = None
        self.last_pulse_timestamp: float = time.time()

        self.pcr_10_current: str = _domain_digest(DOMAIN_PCR_SEED, pcr_initial_seed)
        self.hardware_tpm_anchored: bool = False
        self.pcr_source: str = "software-simulation"

        self._signing = _SigningContext(signer)

    def extend_pcr_10(self, measurement: str) -> str:
        """TCG extend semantics, kept faithful even in simulation:
        PCR[10] = SHA256(PCR[10] || measurement).
        """
        combined = (self.pcr_10_current + measurement).encode("utf-8")
        self.pcr_10_current = hashlib.sha256(combined).hexdigest()
        return self.pcr_10_current

    def _get_system_telemetry(self) -> dict[str, int]:
        return process_memory_telemetry()

    def emit_pulse(self, custom_pcr_measurement: str | None = None) -> HeartbeatPulseDTO:
        """Mint the next signed pulse.

        The signer resolves before the sequence counter moves, so a failed
        emission never burns a sequence number the verifier would later
        see as a gap.
        """
        self._signing.resolve()
        self.sequence_number += 1
        now = time.time()
        self.last_pulse_timestamp = now
        timestamp = _utc_now_iso()
        if custom_pcr_measurement:
            self.extend_pcr_10(custom_pcr_measurement)
        telemetry = self._get_system_telemetry()

        pulse = HeartbeatPulseDTO(
            pulse_id=f"pulse_{self.sequence_number:08d}",
            timestamp=timestamp,
            enclave_id=self.enclave_id,
            sequence_number=self.sequence_number,
            pcr_10_hash=self.pcr_10_current,
            uptime_seconds=round(now - self.start_time, 2),
            signature="",
            public_key="",
            working_set_kb=telemetry["working_set_kb"],
            handle_count=telemetry["handle_count"],
            hardware_tpm_anchored=self.hardware_tpm_anchored,
            pcr_source=self.pcr_source,
        )
        pulse.digest = pulse.calculate_digest()
        signature, public_key, fingerprint = _sign_artefact(
            self._signing, SIG_CONTEXT_PULSE, pulse.digest
        )
        pulse.signature = signature
        pulse.public_key = public_key
        pulse.fingerprint = fingerprint

        self.last_pulse = pulse
        self.pulses_history.append(pulse)
        if len(self.pulses_history) > PULSE_HISTORY_LIMIT:
            self.pulses_history.pop(0)
        return pulse

    def list_pulses(self, limit: int = 50) -> list[HeartbeatPulseDTO]:
        """Most recent first, capped at PULSE_HISTORY_LIMIT in memory."""
        if limit <= 0:
            return []
        return list(reversed(self.pulses_history[-limit:]))

    def verify_pulse(
        self,
        pulse: HeartbeatPulseDTO,
        expected_sequence: int | None = None,
    ) -> tuple[bool, str]:
        """Full check: digest, real signature, sequence, replay, identity.

        Returns (ok, reason) and never raises — pulses arrive from outside
        and the only safe answer to bad outside data is "not verified".
        """
        if not isinstance(pulse, HeartbeatPulseDTO):
            _record(_PULSE_VERIFICATIONS, outcome="not-a-pulse")
            return False, "not a HeartbeatPulseDTO"

        if not _ct_eq(pulse.digest, pulse.calculate_digest()):
            _record(_PULSE_VERIFICATIONS, outcome="digest-mismatch")
            return False, "pulse digest mismatch: telemetry payload corrupted or tampered"

        ok, reason = _verify_artefact(
            SIG_CONTEXT_PULSE, pulse.digest, pulse.signature, pulse.public_key
        )
        if not ok:
            _record(_PULSE_VERIFICATIONS, outcome="signature-rejected")
            return False, f"pulse signature rejected: {reason}"

        if expected_sequence is not None and pulse.sequence_number != expected_sequence:
            _record(_PULSE_VERIFICATIONS, outcome="sequence-gap")
            return False, (
                f"sequence gap anomaly: expected #{expected_sequence}, "
                f"received #{pulse.sequence_number}"
            )

        if self.last_pulse is not None:
            if pulse.sequence_number < self.last_pulse.sequence_number:
                _record(_PULSE_VERIFICATIONS, outcome="replay")
                return False, (
                    f"replay detected: sequence #{pulse.sequence_number} "
                    f"precedes #{self.last_pulse.sequence_number}"
                )
            if (
                pulse.sequence_number == self.last_pulse.sequence_number
                and pulse.pulse_id != self.last_pulse.pulse_id
            ):
                _record(_PULSE_VERIFICATIONS, outcome="sequence-collision")
                return False, (
                    f"duplicate sequence collision: #{pulse.sequence_number} "
                    f"already observed under a different pulse id"
                )

        if pulse.enclave_id != self.enclave_id:
            _record(_PULSE_VERIFICATIONS, outcome="enclave-mismatch")
            return False, (
                f"enclave mismatch: expected {self.enclave_id!r}, "
                f"received {pulse.enclave_id!r}"
            )

        _record(_PULSE_VERIFICATIONS, outcome="ok")
        return True, "pulse verified: digest, ML-DSA-87 signature and sequence all hold"

    def verify_pulse_strict(
        self,
        pulse: HeartbeatPulseDTO,
        expected_sequence: int | None = None,
    ) -> None:
        """Raising form of verify_pulse, for paths where a bad pulse must stop the line."""
        ok, reason = self.verify_pulse(pulse, expected_sequence=expected_sequence)
        if not ok:
            raise PulseVerificationError(
                reason,
                details={
                    "pulse_id": pulse.pulse_id,
                    "sequence_number": pulse.sequence_number,
                    "enclave_id": pulse.enclave_id,
                },
            )

    def list_pulses(self, limit: int = 50) -> list[dict[str, Any]]:
        """Recent pulse history, newest first."""
        return [pulse.to_dict() for pulse in reversed(self.pulses_history[-limit:])]

    def __repr__(self) -> str:
        return (
            f"PulseMonitor(enclave={self.enclave_id!r}, "
            f"sequence={self.sequence_number}, pcr_source={self.pcr_source!r})"
        )


class DeadMansSwitchEngine:
    """Watches pulse silence; a quiet enclave is a dead or frozen one.

    The timeout defaults to two pulse intervals. When silence exceeds it
    the switch latches tripped and fires the panic callback once — the
    pipeline wires that callback to a CATASTROPHIC violation so the breaker
    hears about the silence through the normal scoring path.

    >>> monitor = PulseMonitor(enclave_id="dms-doctest")
    >>> switch = DeadMansSwitchEngine(heartbeat_monitor=monitor, timeout_seconds=60.0)
    >>> switch.arm()
    >>> switch.armed
    True
    >>> switch.disarm()
    >>> switch.armed
    False
    >>> switch.arm()
    >>> tripped, status = switch.evaluate_switch()
    >>> tripped
    False
    >>> status.timeout_threshold_seconds
    60.0
    """

    def __init__(
        self,
        heartbeat_monitor: PulseMonitor,
        timeout_seconds: float = DEFAULT_DMS_TIMEOUT_SECONDS,
        panic_callback: Callable[[str], None] | None = None,
    ) -> None:
        if timeout_seconds <= 0.0:
            raise ValueError(f"timeout_seconds must be positive, got {timeout_seconds}")
        self.heartbeat_monitor = heartbeat_monitor
        self.timeout_seconds = timeout_seconds
        self.panic_callback = panic_callback
        self.armed: bool = True
        self.tripped: bool = False
        self.tripped_at: float = 0.0

    def arm(self) -> None:
        self.armed = True
        self.tripped = False
        self.tripped_at = 0.0

    def disarm(self) -> None:
        """Maintenance only. A disarmed switch protects nothing."""
        self.armed = False

    def evaluate_switch(self) -> tuple[bool, DeadMansSwitchStatus]:
        now = time.time()
        silence = now - self.heartbeat_monitor.last_pulse_timestamp
        remaining = max(0.0, self.timeout_seconds - silence)

        if self.armed and silence > self.timeout_seconds and not self.tripped:
            self.tripped = True
            self.tripped_at = now
            reason = (
                f"DEAD MAN'S SWITCH TRIPPED: enclave heartbeat silence "
                f"({silence:.2f}s) exceeded the threshold "
                f"({self.timeout_seconds:.2f}s). Enclave halted, kernel "
                f"panicked, or adversarial thread freeze suspected."
            )
            _log.error("sentinel.dms_tripped", silence_seconds=round(silence, 3))
            if self.panic_callback is not None:
                try:
                    self.panic_callback(reason)
                except Exception as exc:
                    _log.warning(
                        "sentinel.dms_panic_callback_failed",
                        error=type(exc).__name__,
                    )

        status = DeadMansSwitchStatus(
            armed=self.armed,
            last_pulse_timestamp=self.heartbeat_monitor.last_pulse_timestamp,
            silence_duration_seconds=round(silence, 3),
            timeout_threshold_seconds=self.timeout_seconds,
            tripped=self.tripped,
            time_until_trip_seconds=round(remaining, 3),
        )
        return self.tripped, status

    def peek_status(self) -> DeadMansSwitchStatus:
        """Read the switch without latching or firing the panic callback.

        Status endpoints call this. Asking what the switch thinks must not
        be the thing that trips it.
        """
        now = time.time()
        silence = now - self.heartbeat_monitor.last_pulse_timestamp
        return DeadMansSwitchStatus(
            armed=self.armed,
            last_pulse_timestamp=self.heartbeat_monitor.last_pulse_timestamp,
            silence_duration_seconds=round(silence, 3),
            timeout_threshold_seconds=self.timeout_seconds,
            tripped=self.tripped,
            time_until_trip_seconds=round(
                max(0.0, self.timeout_seconds - silence), 3
            ),
        )

    def __repr__(self) -> str:
        return (
            f"DeadMansSwitchEngine(armed={self.armed!r}, tripped={self.tripped!r}, "
            f"timeout={self.timeout_seconds}s)"
        )


class ByzantineQuarantineManager:
    """Reputation ledger and progressive isolation for misbehaving agents.

    Reputation starts at 100 and each infraction subtracts a severity-scaled
    penalty; the status ladder reads off both the score and the raw
    severity, because a single catastrophic act should not wait for the
    arithmetic to agree with it.

    >>> quarantine = ByzantineQuarantineManager()
    >>> record = quarantine.record_agent_violation(agent_id="agent-demo", reason="doctest", severity=AnomalySeverity.LOW)
    >>> record.reputation_score
    95.0
    >>> record.status.value
    'HEALTHY'
    >>> record = quarantine.record_agent_violation(agent_id="agent-demo", reason="doctest", severity=AnomalySeverity.CRITICAL)
    >>> record.reputation_score
    60.0
    >>> record.status.value
    'QUARANTINED'
    """

    def __init__(
        self,
        quarantine_duration_seconds: float = DEFAULT_QUARANTINE_SECONDS,
    ) -> None:
        if quarantine_duration_seconds <= 0.0:
            raise ValueError(
                f"quarantine_duration_seconds must be positive, got {quarantine_duration_seconds}"
            )
        self.quarantine_duration_seconds = quarantine_duration_seconds
        self.registry: dict[str, AgentQuarantineRecord] = {}
        self.event_log: list[dict[str, Any]] = []

    def _ensure_agent(self, agent_id: str) -> AgentQuarantineRecord:
        if agent_id not in self.registry:
            self.registry[agent_id] = AgentQuarantineRecord(
                agent_id=agent_id,
                status=AgentQuarantineStatus.HEALTHY,
                reputation_score=100.0,
                violations_count=0,
                isolation_actions=[ContainmentAction.ALERT_ONLY],
                violation_history=[],
            )
        return self.registry[agent_id]

    def record_agent_violation(
        self,
        agent_id: str,
        reason: str,
        severity: AnomalySeverity = AnomalySeverity.HIGH,
        category: AnomalyCategory = AnomalyCategory.BYZANTINE_DISSENT,
    ) -> AgentQuarantineRecord:
        """Degrade reputation and escalate isolation one rung at a time."""
        record = self._ensure_agent(agent_id)
        penalty = REPUTATION_PENALTIES.get(severity, 15.0)
        record.reputation_score = max(0.0, record.reputation_score - penalty)
        record.violations_count += 1
        record.violation_history.append(
            f"[{_utc_now_iso()}] {severity.value} ({category.value}): {reason}"
        )

        now = time.time()
        if record.reputation_score < 10.0 or severity is AnomalySeverity.CATASTROPHIC:
            record.status = AgentQuarantineStatus.EXPELLED
            record.quarantine_started_at = now
            record.quarantine_expires_at = None  # permanent expulsion
            record.isolation_actions = [
                ContainmentAction.TOTAL_CONTAINMENT,
                ContainmentAction.REVOKE_KEYS,
                ContainmentAction.SEVER_CONDUITS,
                ContainmentAction.ZEROIZE_MEMORY,
            ]
        elif record.reputation_score < 40.0 or severity is AnomalySeverity.CRITICAL:
            record.status = AgentQuarantineStatus.QUARANTINED
            record.quarantine_started_at = now
            record.quarantine_expires_at = now + self.quarantine_duration_seconds
            record.isolation_actions = [
                ContainmentAction.REVOKE_KEYS,
                ContainmentAction.SEVER_CONDUITS,
                ContainmentAction.SANDBOX_EXECUTION,
            ]
        elif record.reputation_score < 65.0 or severity is AnomalySeverity.HIGH:
            record.status = AgentQuarantineStatus.SANDBOXED
            record.isolation_actions = [
                ContainmentAction.SANDBOX_EXECUTION,
                ContainmentAction.THROTTLE_EGRESS,
            ]
        elif record.reputation_score < 85.0 or severity is AnomalySeverity.MEDIUM:
            record.status = AgentQuarantineStatus.SUSPICIOUS
            record.isolation_actions = [ContainmentAction.THROTTLE_EGRESS]
        else:
            record.status = AgentQuarantineStatus.HEALTHY
            record.isolation_actions = [ContainmentAction.ALERT_ONLY]

        self.event_log.append(
            {
                "timestamp": _utc_now_iso(),
                "agent_id": agent_id,
                "severity": severity.value,
                "category": category.value,
                "penalty": penalty,
                "new_score": record.reputation_score,
                "status": record.status.value,
                "reason": reason,
            }
        )
        return record

    def issue_re_attestation_challenge(self, agent_id: str) -> str:
        """Mint a challenge nonce for a quarantined agent's rehabilitation.

        This proves liveness of the challenge protocol, not a hardware
        attestation; the response check is a hash the agent computes over
        the challenge it was issued.
        """
        record = self._ensure_agent(agent_id)
        if record.status is AgentQuarantineStatus.EXPELLED:
            raise PolicyViolationError(
                f"agent {agent_id!r} is permanently expelled and cannot re-attest"
            )
        if record.status is AgentQuarantineStatus.HEALTHY:
            raise PolicyViolationError(
                f"agent {agent_id!r} is healthy; re-attestation is only for quarantined agents"
            )
        challenge = _domain_digest(
            DOMAIN_CHALLENGE, f"CHALLENGE|{agent_id}|{time.time()}|{secrets.token_hex(16)}"
        )
        record.re_attestation_challenge = challenge
        return challenge

    def verify_re_attestation_response(
        self,
        agent_id: str,
        challenge_response: str,
        authorized_by: str = "Synod Deliberation Council",
    ) -> tuple[bool, str]:
        """Accept the solved challenge and restore the agent to SUSPICIOUS at 70.0."""
        record = self._ensure_agent(agent_id)
        if record.status is AgentQuarantineStatus.EXPELLED:
            return False, "permanently expelled agents cannot be rehabilitated"
        if not record.re_attestation_challenge:
            return False, "no active re-attestation challenge was issued for this agent"

        expected = _domain_digest(
            DOMAIN_CHALLENGE,
            f"{record.re_attestation_challenge}|{agent_id}|SOLVED",
        )
        if not _ct_eq(challenge_response, expected):
            return False, "challenge response does not match; re-attestation rejected"

        token = _domain_digest(
            DOMAIN_REHAB, f"REHAB_TOKEN|{agent_id}|{time.time()}"
        )
        record.status = AgentQuarantineStatus.SUSPICIOUS
        record.reputation_score = 70.0
        record.quarantine_expires_at = None
        record.re_attestation_challenge = None
        record.re_attestation_token = token
        record.isolation_actions = [ContainmentAction.THROTTLE_EGRESS]
        self.event_log.append(
            {
                "timestamp": _utc_now_iso(),
                "agent_id": agent_id,
                "event": "REHABILITATED",
                "authorized_by": authorized_by,
                "rehab_token": token,
            }
        )
        return True, (
            f"agent {agent_id!r} re-attested and restored to SUSPICIOUS at 70.0"
        )

    def pardon_agent(
        self,
        agent_id: str,
        authorized_by: str,
        role: str = "SECURITY_OFFICER",
    ) -> AgentQuarantineRecord:
        """Governance pardon: restore an agent without a challenge round-trip.

        Only DEESCALATION_ROLES may do this, and expelled agents are beyond
        pardon by design.
        """
        role_name = role.upper()
        if role_name not in DEESCALATION_ROLES:
            raise PolicyViolationError(
                f"role {role!r} may not pardon agents",
                details={"authorized_roles": sorted(DEESCALATION_ROLES)},
            )
        record = self._ensure_agent(agent_id)
        if record.status is AgentQuarantineStatus.EXPELLED:
            raise PolicyViolationError("expelled agents are beyond pardon")
        record.status = AgentQuarantineStatus.SUSPICIOUS
        record.reputation_score = 70.0
        record.quarantine_expires_at = None
        record.re_attestation_challenge = None
        record.isolation_actions = [ContainmentAction.THROTTLE_EGRESS]
        self.event_log.append(
            {
                "timestamp": _utc_now_iso(),
                "agent_id": agent_id,
                "event": "PARDONED",
                "authorized_by": authorized_by,
                "role": role_name,
            }
        )
        return record

    def get_agent_status(self, agent_id: str) -> dict[str, Any]:
        return self._ensure_agent(agent_id).to_dict()

    def list_quarantined_agents(self) -> list[dict[str, Any]]:
        """Everyone in QUARANTINED, SANDBOXED or EXPELLED right now."""
        return [
            record.to_dict()
            for record in self.registry.values()
            if record.status
            in (
                AgentQuarantineStatus.QUARANTINED,
                AgentQuarantineStatus.SANDBOXED,
                AgentQuarantineStatus.EXPELLED,
            )
        ]

    def list_all_agents(self) -> list[dict[str, Any]]:
        return [record.to_dict() for record in self.registry.values()]

    def __repr__(self) -> str:
        return (
            f"ByzantineQuarantineManager(agents={len(self.registry)}, "
            f"events={len(self.event_log)})"
        )


class SlashKernel:
    """The automatic penalty path: stake ledger, signed certificates, Merkle anchor.

    The kernel's identity is the signer's public key. There is no separate
    kernel key attribute anywhere in this class — the signing key comes
    from HARMOS_PQC_PRIVATE_KEY through PQCSigner, exactly like every other
    artefact, and a missing key raises KeyNotConfiguredError before a
    single dollar moves.

    Certificates are anchored into the shared MerkleTree from
    harmos.lib.merkle, which promotes odd leaves instead of duplicating
    them. The hand-rolled root this module used to carry duplicated its
    odd leaves — the CVE-2012-2459 shape — and that code is gone.

    >>> kernel = SlashKernel()
    >>> kernel.register_stake("agent-a", 500.0)
    500.0
    >>> kernel.register_stake("agent-a", 300.0)
    800.0
    >>> kernel.get_stake("agent-unknown")
    0.0
    >>> len(kernel.get_merkle_root())
    64
    >>> TIER_PERCENTAGES[SlashingTier.CATASTROPHIC_TREASON_100_PCT]
    100.0
    >>> try:
    ...     kernel.arbitrate_appeal("appeal-missing", uphold=True)
    ... except SlashKernelError:
    ...     print("unknown appeal")
    unknown appeal
    """

    def __init__(
        self,
        signer: PQCSigner | None = None,
        default_stake_usd: float = DEFAULT_STAKE_USD,
    ) -> None:
        if default_stake_usd < 0.0:
            raise ValueError(f"default_stake_usd cannot be negative, got {default_stake_usd}")
        self.default_stake_usd = default_stake_usd
        self.stake_ledger: dict[str, float] = {}
        self.certificates: dict[str, SlashingCertificate] = {}
        self.appeals_registry: dict[str, dict[str, Any]] = {}
        self._leaf_digests: list[str] = []
        self._signing = _SigningContext(signer)

    @property
    def kernel_public_key_hex(self) -> str:
        """The fleet signing key's hex; resolves the signer to answer."""
        return self._signing.resolve().public_key_hex

    def register_stake(self, entity_id: str, stake_amount_usd: float) -> float:
        """Register or top up collateral. Returns the new total."""
        if stake_amount_usd < 0.0:
            raise SlashKernelError(
                f"stake top-ups cannot be negative, got {stake_amount_usd}"
            )
        self.stake_ledger[entity_id] = self.stake_ledger.get(entity_id, 0.0) + max(
            0.0, stake_amount_usd
        )
        return self.stake_ledger[entity_id]

    def get_stake(self, entity_id: str) -> float:
        """Current collateral. Unknown entities carry no stake."""
        return self.stake_ledger.get(entity_id, 0.0)

    def get_merkle_root(self) -> str:
        """Root over every certificate digest ever minted, promotion-shaped."""
        return MerkleTree(self._leaf_digests).root_hex

    def execute_slashing(
        self,
        violator_id: str,
        cause_event_id: str,
        tier: SlashingTier = SlashingTier.MODERATE_BYZANTINE_25_PCT,
        violator_type: str = "AGENT",
    ) -> SlashingCertificate:
        """Deduct, sign, anchor. Sign before the ledger moves.

        A certificate that could not be signed must leave the stake exactly
        where it was, so the signature is produced before any mutation.
        """
        percentage = TIER_PERCENTAGES.get(tier)
        if percentage is None:
            raise SlashKernelError(f"unknown slashing tier: {tier!r}")

        initial_stake = self.get_stake(violator_id)
        slashed_amount = round(initial_stake * (percentage / 100.0), 2)
        remaining = round(max(0.0, initial_stake - slashed_amount), 2)

        draft = SlashingCertificate(
            certificate_id=f"slash_cert_{secrets.token_hex(12)}",
            timestamp=_utc_now_iso(),
            violator_id=violator_id,
            violator_type=violator_type,
            slashing_tier=tier,
            percentage_slashed=percentage,
            initial_stake_usd=initial_stake,
            slashed_amount_usd=slashed_amount,
            remaining_stake_usd=remaining,
            cause_event_id=cause_event_id,
            merkle_anchor="",
            signature="",
        )
        certificate_digest = draft.certificate_digest()
        signature, public_key, fingerprint = _sign_artefact(
            self._signing, SIG_CONTEXT_SLASH, certificate_digest
        )

        self.stake_ledger[violator_id] = remaining
        self._leaf_digests.append(certificate_digest)
        draft.merkle_anchor = self.get_merkle_root()
        draft.signature = signature
        draft.public_key = public_key
        draft.fingerprint = fingerprint
        self.certificates[draft.certificate_id] = draft

        _record(_SLASH_EXECUTIONS, tier=tier.value)
        _log.error(
            "sentinel.stake_slashed",
            violator=violator_id,
            tier=tier.value,
            amount=slashed_amount,
        )
        return draft

    def _leaf_index(self, certificate_digest: str) -> int:
        try:
            return self._leaf_digests.index(certificate_digest)
        except ValueError:
            raise SlashKernelError(
                "certificate digest is not anchored in the Merkle leaves"
            ) from None

    def verify_certificate(self, certificate_id: str) -> tuple[bool, str]:
        """Recompute the digest, verify the ML-DSA-87 signature, check the anchor."""
        certificate = self.certificates.get(certificate_id)
        if certificate is None:
            return False, f"certificate {certificate_id!r} is not in the registry"
        digest = certificate.certificate_digest()
        ok, reason = _verify_artefact(
            SIG_CONTEXT_SLASH, digest, certificate.signature, certificate.public_key
        )
        if not ok:
            return False, f"certificate signature rejected: {reason}"
        if digest not in self._leaf_digests:
            return False, "certificate digest is not anchored in the Merkle leaves"
        tree = MerkleTree(self._leaf_digests)
        if not verify_merkle_proof(digest, tree.get_proof(self._leaf_index(digest)), tree.root):
            return False, "Merkle inclusion proof failed"
        return True, "certificate verified: signature and Merkle anchor both hold"

    def merkle_inclusion_proof(self, certificate_id: str) -> dict[str, Any]:
        """Hand out the wire proof a third party needs to check the anchor."""
        certificate = self.certificates.get(certificate_id)
        if certificate is None:
            raise SlashKernelError(f"certificate {certificate_id!r} is not in the registry")
        digest = certificate.certificate_digest()
        index = self._leaf_index(digest)
        tree = MerkleTree(self._leaf_digests)
        steps = tree.get_proof(index)
        return {
            "certificate_id": certificate_id,
            "leaf": digest,
            "index": index,
            "merkle_root": tree.root_hex,
            "steps": [[side, sibling.hex()] for side, sibling in steps],
        }

    def file_appeal(
        self,
        certificate_id: str,
        justification: str,
        appellant_id: str,
    ) -> dict[str, Any]:
        """Open the arbitration window on a slashing."""
        if certificate_id not in self.certificates:
            raise SlashKernelError(
                f"slashing certificate {certificate_id!r} not found"
            )
        appeal_id = f"appeal_{secrets.token_hex(8)}"
        record: dict[str, Any] = {
            "appeal_id": appeal_id,
            "certificate_id": certificate_id,
            "appellant_id": appellant_id,
            "justification": justification,
            "filed_at": _utc_now_iso(),
            "status": "PENDING_ARBITRATION",
            "decision": None,
            "arbitrated_by": None,
        }
        self.appeals_registry[appeal_id] = record
        return record

    def arbitrate_appeal(
        self,
        appeal_id: str,
        uphold: bool,
        arbitrated_by: str = "Synod Sovereign Court",
    ) -> dict[str, Any]:
        """Settle an appeal; a reversal refunds the slashed amount in full."""
        appeal = self.appeals_registry.get(appeal_id)
        if appeal is None:
            raise SlashKernelError(f"appeal {appeal_id!r} not found")
        if appeal["status"] != "PENDING_ARBITRATION":
            raise SlashKernelError(
                f"appeal {appeal_id!r} has already been arbitrated",
                details={"decision": appeal.get("decision")},
            )
        certificate = self.certificates[appeal["certificate_id"]]
        if not uphold:
            self.stake_ledger[certificate.violator_id] = (
                self.stake_ledger.get(certificate.violator_id, 0.0)
                + certificate.slashed_amount_usd
            )
            appeal["decision"] = "SLASH_REVERSED_FUNDS_RESTORED"
        else:
            appeal["decision"] = "SLASH_UPHELD_FINAL"
        appeal["status"] = "RESOLVED"
        appeal["arbitrated_by"] = arbitrated_by
        appeal["resolved_at"] = _utc_now_iso()
        _log.info(
            "sentinel.appeal_arbitrated",
            appeal_id=appeal_id,
            decision=appeal["decision"],
        )
        return appeal

    def list_certificates(self, limit: int = 50) -> list[dict[str, Any]]:
        """Most recent certificates."""
        return [
            certificate.to_dict()
            for certificate in list(self.certificates.values())[-limit:]
        ]

    def __repr__(self) -> (
        "str"
    ):
        return (
            f"SlashKernel(certificates={len(self.certificates)}, "
            f"stakes={len(self.stake_ledger)})"
        )


class HarmosSentinelPipeline:
    """Master wiring: watchdog, breaker, containment, pulses, DMS, quarantine, slashing.

    The breaker's trip hook drives the containment controller, so a breach
    crossing the threshold produces two signed artefacts in lock-step — the
    TripProof and the DEFCON 1 ContainmentProof with its actuation receipt.
    The dead man's switch feeds its panic back through the breaker as a
    CATASTROPHIC violation, so silence is scored by the same window that
    scores everything else.

    Nothing here demands a signing key until an artefact is actually minted,
    which is why the module-level singleton below is safe to construct at
    import time.
    """

    def __init__(
        self,
        enclave_id: str = "sentinel_enclave_01",
        failure_threshold: int = DEFAULT_FAILURE_THRESHOLD,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        half_life_seconds: float = DEFAULT_HALF_LIFE_SECONDS,
        cooldown_seconds: float = DEFAULT_COOLDOWN_SECONDS,
        dms_timeout_seconds: float = DEFAULT_DMS_TIMEOUT_SECONDS,
        signer: PQCSigner | None = None,
    ) -> None:
        self.enclave_id = enclave_id
        self.start_time = time.time()

        self.watchdog = EnclaveMemoryWatchdog(signer=signer)
        self.pulse_monitor = PulseMonitor(enclave_id=enclave_id, signer=signer)
        self.quarantine_manager = ByzantineQuarantineManager()
        self.slash_kernel = SlashKernel(signer=signer)
        self.containment = ContainmentController(signer=signer)
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=failure_threshold,
            window_seconds=window_seconds,
            half_life_seconds=half_life_seconds,
            cooldown_seconds=cooldown_seconds,
            signer=signer,
            on_trip=self._handle_breaker_trip,
        )
        self.dead_mans_switch = DeadMansSwitchEngine(
            heartbeat_monitor=self.pulse_monitor,
            timeout_seconds=dms_timeout_seconds,
            panic_callback=self._handle_dms_panic,
        )

    def _handle_breaker_trip(self, reason: str, triggered_by: str) -> None:
        """The breaker tripped; drive DEFCON 1 and its actuation under proof."""
        self.containment.apply_defcon(
            DefconLevel.DEFCON_1_CONTAINMENT,
            reason,
            triggered_by=triggered_by,
        )

    def _handle_dms_panic(self, reason: str) -> None:
        """Silence exceeded the budget; the breaker scores it like any fault."""
        self.circuit_breaker.record_violation(
            reason=reason,
            category=AnomalyCategory.DMS_HEARTBEAT_TIMEOUT,
            severity=AnomalySeverity.CATASTROPHIC,
            entity_id=self.enclave_id,
            entity_type="ENCLAVE",
        )

    def assert_operational(self, operation: str = "operation") -> None:
        """Refuse normal work while the breaker is open, containment is up, or keys are gone."""
        self.circuit_breaker.assert_closed(operation)
        if self.containment.defcon is DefconLevel.DEFCON_1_CONTAINMENT:
            raise ContainmentActiveError(
                f"{operation} refused: DEFCON 1 containment is active",
                details={"enforcement_mode": ContainmentController.ENFORCEMENT_MODE},
            )
        if self.containment.zeroized:
            raise ZeroizationActiveError(
                f"{operation} refused: session keys were zeroized and the pipeline is locked"
            )

    def run_watchdog_scan(self, tamper_simulation: bool = False) -> dict[str, Any]:
        """One signed memory audit; tamper findings feed the breaker window."""
        report = self.watchdog.execute_scan(tamper_simulation=tamper_simulation)
        if report.status == "MEMORY_TAMPER_DETECTED":
            category = (
                AnomalyCategory.CANARY_TAMPER
                if report.canaries_verified < report.canaries_total
                else AnomalyCategory.W_X_VIOLATION
            )
            self.circuit_breaker.record_violation(
                reason=(
                    f"watchdog detected memory tampering: "
                    f"{'; '.join(report.violations_detected[:2])}"
                ),
                category=category,
                severity=AnomalySeverity.CRITICAL,
                entity_id=self.enclave_id,
                entity_type="ENCLAVE",
                raw_telemetry={
                    "scan_id": report.scan_id,
                    "memory_integrity_pct": report.memory_integrity_pct,
                },
            )
        return report.to_dict()

    def emit_heartbeat(self, custom_pcr: str | None = None) -> dict[str, Any]:
        """Mint the next signed pulse; the DMS timer reads its timestamp."""
        pulse = self.pulse_monitor.emit_pulse(custom_pcr_measurement=custom_pcr).to_dict()
        # A fresh pulse is proof of life: clear the latch so the switch can heal.
        if self.dead_mans_switch.tripped:
            self.dead_mans_switch.arm()
        return pulse

    def verify_heartbeat_pulse(self, pulse_dict: Mapping[str, Any]) -> tuple[bool, str]:
        """Validate an incoming pulse dict end to end."""
        pulse = HeartbeatPulseDTO(**dict(pulse_dict))
        return self.pulse_monitor.verify_pulse(pulse)

    def check_dead_mans_switch(self) -> dict[str, Any]:
        """Read pulse silence against the trip threshold without actuating.

        The GET route calls this; a status read must not be the thing that
        trips the switch. The POST ping route calls evaluate_switch directly
        when it genuinely wants the latch to fire.
        """
        return self.dead_mans_switch.peek_status().to_dict()

    def record_violation(
        self,
        reason: str,
        category: AnomalyCategory = AnomalyCategory.BUFFER_OVERRUN,
        severity: AnomalySeverity = AnomalySeverity.HIGH,
        entity_id: str = "node_system_local",
        entity_type: str = "NODE",
    ) -> dict[str, Any]:
        """Record against the breaker, and against the agent ledger when the entity is one."""
        breaker_result = self.circuit_breaker.record_violation(
            reason=reason,
            category=category,
            severity=severity,
            entity_id=entity_id,
            entity_type=entity_type,
        )
        agent_result = None
        if entity_type.upper() == "AGENT":
            agent_result = self.quarantine_manager.record_agent_violation(
                agent_id=entity_id,
                reason=reason,
                severity=severity,
                category=category,
            ).to_dict()
        return {"circuit_breaker": breaker_result, "agent_record": agent_result}

    def trip_circuit_breaker(self, reason: str, authorized_by: str = "Security Officer") -> dict[str, Any]:
        """Manual trip; DEFCON 1 actuation follows through the trip hook."""
        return self.circuit_breaker.trip(reason=reason, triggered_by=authorized_by).to_dict()

    def reset_circuit_breaker(
        self,
        authorized_by: str = "Security Officer",
        role: str = "SECURITY_OFFICER",
    ) -> dict[str, Any]:
        """Authorized reset plus containment stand-down, both under signed proofs."""
        breaker_result = self.circuit_breaker.reset(authorized_by=authorized_by, role=role)
        deescalation = self.containment.deescalate(
            authorized_by=authorized_by, role=role
        )
        return {
            "circuit_breaker": breaker_result,
            "containment_deescalation": deescalation,
        }

    def apply_defcon(
        self,
        level: DefconLevel,
        reason: str,
        triggered_by: str = "AUTONOMOUS_SENTINEL",
        role: str = "SENTINEL_AUTONOMOUS",
    ) -> dict[str, Any]:
        """Pass-through to the containment controller's signed ladder."""
        return self.containment.apply_defcon(
            level, reason, triggered_by=triggered_by, role=role
        )

    def quarantine_agent(
        self,
        agent_id: str,
        reason: str,
        severity: AnomalySeverity = AnomalySeverity.CRITICAL,
    ) -> dict[str, Any]:
        """Explicit quarantine of a Byzantine agent."""
        return self.quarantine_manager.record_agent_violation(
            agent_id=agent_id,
            reason=reason,
            severity=severity,
            category=AnomalyCategory.BYZANTINE_DISSENT,
        ).to_dict()

    def execute_slashing(
        self,
        violator_id: str,
        cause_event_id: str,
        tier: SlashingTier = SlashingTier.MODERATE_BYZANTINE_25_PCT,
        violator_type: str = "AGENT",
    ) -> dict[str, Any]:
        """Execute a slash and return the signed, anchored certificate."""
        return self.slash_kernel.execute_slashing(
            violator_id=violator_id,
            cause_event_id=cause_event_id,
            tier=tier,
            violator_type=violator_type,
        ).to_dict()

    def get_system_defense_status(self) -> dict[str, Any]:
        """The honest whole picture, advisory labels included."""
        breaker_report = self.circuit_breaker.get_status_report().to_dict()
        dms_status = self.dead_mans_switch.peek_status()
        quarantined = self.quarantine_manager.list_quarantined_agents()
        return {
            "enclave_id": self.enclave_id,
            "uptime_seconds": round(time.time() - self.start_time, 2),
            "defcon_state": self.containment.defcon.value,
            "defcon_level": defcon_numeric(self.containment.defcon),
            "enforcement_mode": ContainmentController.ENFORCEMENT_MODE,
            "circuit_breaker_state": breaker_report["breaker_state"],
            "circuit_breaker_open": breaker_report["breaker_open"],
            "recommended_defcon": breaker_report["recommended_defcon"],
            "decayed_anomaly_score": breaker_report["decayed_anomaly_score"],
            "dead_mans_switch": dms_status.to_dict(),
            "quarantined_agents_count": len(quarantined),
            "quarantined_agents": quarantined,
            "slashing_merkle_root": self.slash_kernel.get_merkle_root(),
            "emergency_containment": self.containment.get_status(),
            "last_watchdog_scan": (
                self.watchdog.last_scan_report.to_dict()
                if self.watchdog.last_scan_report is not None
                else None
            ),
            "pulse_sequence": self.pulse_monitor.sequence_number,
            "pcr_source": self.pulse_monitor.pcr_source,
            "signing_key_configured": bool(
                os.environ.get("HARMOS_PQC_PRIVATE_KEY", "").strip()
            ),
        }

    def __repr__(self) -> str:
        return (
            f"HarmosSentinelPipeline(enclave={self.enclave_id!r}, "
            f"breaker={self.circuit_breaker.state.value}, "
            f"defcon={self.containment.defcon.value})"
        )


# Application-lifetime instance. Safe to build at import: every signer in
# every subsystem resolves lazily, so a missing HARMOS_PQC_PRIVATE_KEY
# raises only when the first signed artefact is actually requested.
sentinel_pipeline = HarmosSentinelPipeline()


__all__: Final = (
    "AnomalyCategory",
    "AnomalySeverity",
    "AgentQuarantineRecord",
    "AgentQuarantineStatus",
    "BreakerOpenError",
    "BreakerState",
    "ByzantineQuarantineManager",
    "ByzantineViolationEvent",
    "CircuitBreaker",
    "CircuitBreakerStatusReport",
    "ContainmentAction",
    "ContainmentActiveError",
    "ContainmentController",
    "ContainmentProof",
    "DeadMansSwitchEngine",
    "DeadMansSwitchStatus",
    "DefconLevel",
    "EmergencyContainmentReceipt",
    "EnclaveMemoryWatchdog",
    "HalfOpenProof",
    "HarmosSentinelPipeline",
    "HeartbeatPulseDTO",
    "KeyNotConfiguredError",
    "MemoryRegionDescriptor",
    "PQCSigner",
    "PolicyViolationError",
    "PulseMonitor",
    "PulseVerificationError",
    "ResetProof",
    "SentinelError",
    "SlashKernel",
    "SlashKernelError",
    "SlashingCertificate",
    "SlashingTier",
    "TripProof",
    "WatchdogScanReport",
    "WatchdogTimeoutError",
    "ZeroizationActiveError",
    "defcon_numeric",
    "process_memory_telemetry",
    "sentinel_pipeline",
)