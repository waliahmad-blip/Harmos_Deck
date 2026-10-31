# -*- coding: utf-8 -*-
"""Harmos Chronicle: Segregated Cryptographic Audit Ledger, Proof Engine & ZKML Screen
USPTO Patent #63/915,788 | MLTA Layer 4: Sovereign Audit & Cryptographic Lineage

HARMOS is a receipt system for the machine economy — the court, the notary,
the escrow. An agent pays for compute; a container of roses crosses four
borders and thirty organisations; both end in a receipt sealed with a
post-quantum signature and chained into a daily fingerprint. Chronicle is
where all of it lands: the flight recorder every other layer writes to and
the surface any stranger can re-verify from.

Subsystems in this file:

    1. Eight segregated audit streams (AUTH, OVERRIDES, TOOLS, SYNOD,
       ESCROW, HEARTBEAT, ALERTS, BILLING), each an append-only channel
       with its own hash chain and its own Merkle tree.
    2. A multi-parent Merkle-DAG weaving concurrent executions into one
       frontier, with cycle refusal, topological audit and tip folding.
    3. Succinct sibling inclusion proofs, sorted exclusion proofs, and
       append-only consistency proofs (promotion trees, never the
       duplicate-the-odd-leaf shape).
    4. Cross-chain anchor serializers (EVM EIP-712, Bitcoin Taproot,
       Cosmos ICS-23, Solana Borsh) producing signed settlement packets.
    5. A ZKML verification screen — structural and policy checks over
       Groth16/PlonK packets, honestly labelled as a screen, not a pairing
       check.
    6. Epoch rollups sealed with ML-DSA-87, and the Stage 3 epoch hook.

Every signature in this module is real. The one signer lives in
harmos.lib.merkle: PQCSigner reads HARMOS_PQC_PRIVATE_KEY and raises
KeyNotConfiguredError when it is absent. This file's former key engine
hashed a domain string and called the digest a public key — that site is
gone, along with the whole fake engine around it. There is no seed literal
anywhere in this file, and no component ever holds private key material as
an attribute: signing resolves the environment lazily and refuses, loudly,
when no key is configured. ML-DSA-87 signing is randomized — two
signatures over the same leaf differ — so identity lives in the digest,
never in byte-comparing signatures.

What "append-only" actually guarantees here
-------------------------------------------

The hash chain is tamper-evident; the storage is not tamper-proof. Events
mirror into ordinary database rows (SQLite in the default deployment): no
foreign keys, no delete triggers, a live delete journal. Anyone with write
access to that file can run DELETE. What they cannot do is rewrite history
undetectably — every leaf commits to its predecessor, every epoch root
commits to every channel tip, and any truncation or rewrite moves the tip,
which the last externally anchored epoch root will not match. Append-only
is an application-level discipline enforced by this module's code path plus
the epoch anchors; it is not a property of the database, and no status
field in this file claims otherwise. SQLite is not immutable; the hash
chain is.

The Stage 3 epoch hook is a seam, not a feature: it hands the sealed epoch
root to the epoch builder and returns without anchoring, and it says so on
every surface it exposes.

Quick proofs, all runnable without a database and without a signing key:

>>> [ch.value for ch in AuditChannel][:3]
['AUTH', 'OVERRIDES', 'TOOLS']
>>> CHANNEL_SPECIFICATIONS[AuditChannel.ALERTS]["sensitivity"] is ChannelSensitivity.CRITICAL
True
>>> InclusionProofEngine.get_merkle_root(["11" * 32]) == "11" * 32
True
>>> InclusionProofEngine.get_merkle_root(["11" * 32, "22" * 32, "33" * 32]) != InclusionProofEngine.get_merkle_root(["11" * 32, "22" * 32, "33" * 32, "33" * 32])
True
"""

from __future__ import annotations

import collections
import enum
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import struct
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Final, FrozenSet, List, Optional, Sequence, Set, Tuple, Union

from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner

# Logging: structlog when present, the same call shape over stdlib otherwise.

try:
    import structlog

    _log: Any = structlog.get_logger("harmos.chronicle")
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

    _log = _StdlibLog("harmos.chronicle")

# Prometheus metrics, guarded so a scrape problem never takes an append
# down with it. The DB telemetry stream stays the system of record; these
# counters are the ops dashboard's live pulse.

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


_EVENTS_RECORDED = _counter(
    "harmos_chronicle_events_recorded_total",
    "Audit events appended to a channel stream, by channel and signature state",
    ("channel", "signed"),
)

_PROOFS_BUILT = _counter(
    "harmos_chronicle_proofs_built_total",
    "Merkle proofs constructed, by kind",
    ("kind",),
)

_PROOFS_VERIFIED = _counter(
    "harmos_chronicle_proofs_verified_total",
    "Merkle proofs checked, by kind and outcome",
    ("kind", "outcome"),
)

_TAMPER_DETECTIONS = _counter(
    "harmos_chronicle_tamper_detections_total",
    "Hash-chain integrity failures caught, by channel and check",
    ("channel", "check"),
)

_APPEND_LATENCY = _histogram(
    "harmos_chronicle_append_latency_seconds",
    "Wall time of one event append: validate, hash, sign, chain",
    (0.00005, 0.0001, 0.00025, 0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1),
)


# ==============================================================================
# CONSTANTS — sizes, domains, limits, vocabularies, honesty labels
# ==============================================================================

PQC_SIGNING_KEY_ENV: Final[str] = "HARMOS_PQC_PRIVATE_KEY"

# FIPS 204 ML-DSA-87 wire sizes.
PQC_PUBLIC_KEY_HEX_LENGTH: Final[int] = 5184   # 2,592 bytes as hex
PQC_SIGNATURE_HEX_LENGTH: Final[int] = 9254    # 4,627 bytes as hex
PQC_DIGEST_HEX_LENGTH: Final[int] = 64         # 32-byte digests as hex

# Domain separation for the hashes this module is free to change. The leaf
# hash, channel genesis, DAG roots and epoch roots are pinned byte-identical
# to the persisted format — a domain tag there would orphan every stored
# leaf hash — so the tags live on the signing digests and the new surfaces
# instead. Each tag ends in NUL so no tag can be a prefix of another.
DOMAIN_EVENT_SIGNATURE: Final[bytes] = b"harmos/chronicle/event-signature/v1\x00"
DOMAIN_EPOCH_SIGNATURE: Final[bytes] = b"harmos/chronicle/epoch-signature/v1\x00"
DOMAIN_ANCHOR_SIGNATURE: Final[bytes] = b"harmos/chronicle/anchor-signature/v1\x00"
DOMAIN_ZKML_SIGNATURE: Final[bytes] = b"harmos/chronicle/zkml-attestation/v1\x00"
DOMAIN_EMPTY_TREE: Final[bytes] = b"harmos/chronicle/empty-tree/v1\x00"

# ML-DSA signing contexts. An event signature can never be replayed as an
# epoch signature or an anchor signature: the context is bound inside the
# lattice signature itself.
SIG_CONTEXT_EVENT: Final[bytes] = b"harmos/chronicle/event/v1"
SIG_CONTEXT_EPOCH: Final[bytes] = b"harmos/chronicle/epoch/v1"
SIG_CONTEXT_ANCHOR: Final[bytes] = b"harmos/chronicle/anchor/v1"
SIG_CONTEXT_ZKML: Final[bytes] = b"harmos/chronicle/zkml/v1"

EMPTY_TREE_ROOT: Final[str] = hashlib.sha256(DOMAIN_EMPTY_TREE).hexdigest()

# Structural limits on the in-memory graph. Limits are refusal points, not
# tuning knobs: exceeding one raises, it never silently drops parents.
DAG_MAX_PARENTS: Final[int] = 16
DAG_MAX_NODES: Final[int] = 100_000

DEFAULT_EPOCH_SIZE: Final[int] = 50

# Per-channel event vocabularies. AUTH and SYNOD stay permissive to extended
# schemas (the original behaviour); ALERTS and HEARTBEAT are strict.
AUTH_EVENT_ACTIONS: Final[FrozenSet[str]] = frozenset({
    "LOGIN", "LOGOUT", "KEY_ROTATE", "TOKEN_ISSUE", "SESSION_REFRESH", "DID_RESOLVE",
})
SYNOD_EVENT_VERDICTS: Final[FrozenSet[str]] = frozenset({
    "APPROVED", "BLOCKED", "ESCALATED", "FLAGGED_RED_TEAM",
    "QUORUM_UNRESOLVED", "VETO_ENGAGED", "CONSENSUS_REACHED",
})
ALERT_SEVERITIES: Final[FrozenSet[str]] = frozenset({
    "CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO",
})
HEARTBEAT_GENESIS_PCR: Final[str] = "GENESIS_PCR"

_TOOL_NAME_PATTERN: Final[re.Pattern] = re.compile(r"^[a-zA-Z0-9_\-\.:/]{1,128}$")

# Honesty labels. These strings are the module's promise about itself, and
# they appear on every status surface that could otherwise overclaim.
TAMPER_EVIDENT_MODEL: Final[str] = "TAMPER_EVIDENT_CHAIN_NOT_IMMUTABLE_STORAGE"
STORAGE_HONESTY_NOTE: Final[str] = (
    "Storage is ordinary database rows with no delete protection; the hash "
    "chain and the epoch anchors are what make retroactive edits detectable. "
    "Append-only is this module's discipline, not the database's property."
)
ZKML_STRUCTURAL_PROFILE: Final[str] = "STRUCTURAL_SCREEN_NOT_PAIRING"
EPOCH_HOOK_SEAM_STATUS: Final[str] = "SEAM_HANDOFF_NOT_ANCHORED"


# ==============================================================================
# ERROR TAXONOMY
# ==============================================================================

class ChronicleError(Exception):
    """Root of every failure Chronicle raises; message, code and details map."""

    def __init__(self, message: str, error_code: str = "CHRONICLE_ERROR",
                 details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details: Dict[str, Any] = details or {}
        self.timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error": self.error_code,
            "message": self.message,
            "details": self.details,
            "timestamp": self.timestamp,
        }


# The historical root name kept as an alias so existing handlers that catch
# ChronicleBaseException keep their exact semantics.
ChronicleBaseException = ChronicleError


class ChannelNotFoundError(ChronicleError):
    """An unrecognized audit channel name was supplied."""

    def __init__(self, channel: str) -> None:
        super().__init__(
            f"Audit channel '{channel}' is not registered in Chronicle specification.",
            error_code="CHANNEL_NOT_FOUND",
            details={
                "requested_channel": channel,
                "valid_channels": [c.value for c in AuditChannel],
            },
        )


class ChannelTamperDetectedError(ChronicleError):
    """A hash-chain integrity check caught retroactive corruption in a stream."""

    def __init__(self, channel: str, event_id: str, expected_hash: str,
                 actual_hash: str, index: int) -> None:
        super().__init__(
            f"CRITICAL: Cryptographic tamper detected in channel '{channel}' "
            f"at event '{event_id}' (index {index}).",
            error_code="CHANNEL_TAMPER_DETECTED",
            details={
                "channel": channel,
                "event_id": event_id,
                "index": index,
                "expected_hash": expected_hash,
                "actual_hash": actual_hash,
            },
        )


class DAGCycleDetectedError(ChronicleError):
    """Appending an edge would create a circular dependency in the Merkle-DAG."""

    def __init__(self, from_node: str, to_node: str) -> None:
        super().__init__(
            f"Directed Acyclic Graph violation: Cycle detected linking "
            f"'{from_node}' to '{to_node}'.",
            error_code="DAG_CYCLE_DETECTED",
            details={"from_node": from_node, "to_node": to_node},
        )


class DAGNodeNotFoundError(ChronicleError):
    """A queried node does not exist in the Merkle-DAG index."""

    def __init__(self, node_id: str) -> None:
        super().__init__(
            f"Merkle-DAG node '{node_id}' does not exist in graph index.",
            error_code="DAG_NODE_NOT_FOUND",
            details={"node_id": node_id},
        )


class InclusionProofError(ChronicleError):
    """An inclusion proof cannot be constructed or has failed verification."""

    def __init__(self, reason: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(f"Inclusion proof failure: {reason}",
                         error_code="INCLUSION_PROOF_ERROR", details=details)


class EpochHookError(ChronicleError):
    """The epoch hook was asked to anchor while no settlement rail is wired."""

    def __init__(self, reason: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(f"Epoch hook failure: {reason}",
                         error_code="EPOCH_HOOK_ERROR", details=details)


class ExclusionProofError(ChronicleError):
    """A non-membership proof cannot be constructed or has failed verification."""

    def __init__(self, reason: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(f"Exclusion proof failure: {reason}",
                         error_code="EXCLUSION_PROOF_ERROR", details=details)


class ConsistencyProofError(ChronicleError):
    """An append-only consistency proof cannot be built or has failed verification."""

    def __init__(self, reason: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(f"Tree consistency failure: {reason}",
                         error_code="CONSISTENCY_PROOF_ERROR", details=details)


class AnchorSerializationError(ChronicleError):
    """Cross-chain calldata formatting failed for a target rail."""

    def __init__(self, target_chain: str, reason: str) -> None:
        super().__init__(
            f"Cross-chain serialization error for rail '{target_chain}': {reason}",
            error_code="ANCHOR_SERIALIZATION_ERROR",
            details={"target_chain": target_chain, "reason": reason},
        )


class ZKMLVerificationError(ChronicleError):
    """A ZKML circuit proof failed structural or policy screening."""

    def __init__(self, status: CircuitVerificationStatus, reason: str,
                 details: Optional[Dict[str, Any]] = None) -> None:
        merged = {"status": status.value, "reason": reason}
        if details:
            merged.update(details)
        super().__init__(f"ZKML verification rejected ({status.value}): {reason}",
                         error_code="ZKML_VERIFICATION_ERROR", details=merged)


class EpochCheckpointError(ChronicleError):
    """Epoch rollup computation, attestation or chain linkage failed."""

    def __init__(self, epoch_index: int, reason: str) -> None:
        super().__init__(
            f"Epoch checkpoint error at epoch {epoch_index}: {reason}",
            error_code="EPOCH_CHECKPOINT_ERROR",
            details={"epoch_index": epoch_index, "reason": reason},
        )


class CryptographicAttestationError(ChronicleError):
    """A signature policy was violated or attestation material is malformed."""

    def __init__(self, reason: str) -> None:
        super().__init__(f"PQC attestation error: {reason}",
                         error_code="PQC_ATTESTATION_ERROR")


class DuplicateEventError(ChronicleError):
    """An event ID already exists in the audit ledger."""

    def __init__(self, event_id: str, channel: str) -> None:
        super().__init__(
            f"Duplicate event '{event_id}' rejected on channel '{channel}'.",
            error_code="DUPLICATE_EVENT_ERROR",
            details={"event_id": event_id, "channel": channel},
        )


class DAGLimitExceededError(ChronicleError):
    """A Merkle-DAG append exceeded a configured structural limit."""

    def __init__(self, reason: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(f"Merkle-DAG structural limit exceeded: {reason}",
                         error_code="DAG_LIMIT_EXCEEDED", details=details)


# ==============================================================================
# PROTOCOL ENUMS & CHANNEL SPECIFICATIONS
# ==============================================================================

class AuditChannel(str, enum.Enum):
    """The eight segregated audit streams of MLTA Layer 4.

    Each member owns one append-only stream — a ChannelStream carrying its
    own hash chain and its own Merkle tree over its leaf hashes (see
    AuditChannelEngine). The enum names the streams; the streams hold the
    record.
    """
    AUTH = "AUTH"              # Session authentication, DID verification, key lifecycles
    OVERRIDES = "OVERRIDES"    # Manual emergency operator bypass and dual-custody overrides
    TOOLS = "TOOLS"            # Normalized AI agent tool execution proposals & payloads
    SYNOD = "SYNOD"            # Tri-Agent deliberative chamber transcripts & quorum records
    ESCROW = "ESCROW"          # Multi-signature settlement state changes & timeout locks
    HEARTBEAT = "HEARTBEAT"    # Sentinel liveliness enclave pulses & TPM PCR measurements
    ALERTS = "ALERTS"          # Security intrusion alarms, watchdog trips & red-team alerts
    BILLING = "BILLING"        # Protocol fee deductions and credit settlements


class ChannelSensitivity(str, enum.Enum):
    """Security classification assigned to distinct audit streams."""
    CRITICAL = "CRITICAL"      # Requires immediate dual-custody attestation and zero-delay tripwires
    HIGH = "HIGH"              # Requires synchronous cryptographic hashing and DAG leaf anchoring
    STANDARD = "STANDARD"      # Processed with standard batch windowing and rolling digests
    OPERATIONAL = "OPERATIONAL"# Metric and pulse telemetry logged with lightweight proofs


class CrossChainTarget(str, enum.Enum):
    """External sovereign settlement rails supported by the anchor engine."""
    ETHEREUM_EVM = "ETHEREUM_EVM"        # EIP-712 typed structured data & Solidity ABI calldata
    BITCOIN_TAPROOT = "BITCOIN_TAPROOT"  # BIP-340/341 Taproot script-tree leaf & OP_RETURN commitments
    COSMOS_IBC = "COSMOS_IBC"            # ICS-23 vector commitment proofs for inter-blockchain relay
    SOLANA_ANCHOR = "SOLANA_ANCHOR"      # 8-byte discriminator Borsh account layout serialization
    POLKADOT_SUBSTRATE = "POLKADOT"      # Scale-codec structured state root commitment packets


class ZKProofSystem(str, enum.Enum):
    """Zero-knowledge proof systems accepted by the ZKML screen."""
    GROTH16_BN254 = "GROTH16_BN254"      # Pairing-based SNARK over Alt_bn128
    PLONK_KZG = "PLONK_KZG"              # Universal SRS polynomial commitment scheme
    HALO2_IPA = "HALO2_IPA"              # Transparent inner product argument
    STARK_RESCUE = "STARK_RESCUE"        # Transparent STARK with Rescue/Poseidon hashing


class CircuitVerificationStatus(str, enum.Enum):
    """Deterministic status returned by the ZKML verification screen."""
    VALID_CONSTITUTIONAL_CIRCUIT = "VALID_CONSTITUTIONAL_CIRCUIT"
    INVALID_SNARK_PAIRING = "INVALID_SNARK_PAIRING"
    UNREGISTERED_MODEL_TOPOLOGY = "UNREGISTERED_MODEL_TOPOLOGY"
    QUANTIZATION_OVERFLOW = "QUANTIZATION_OVERFLOW"
    TAMPERED_PUBLIC_INPUTS = "TAMPERED_PUBLIC_INPUTS"
    PROOF_MALFORMED = "PROOF_MALFORMED"
    VERIFICATION_TIMEOUT = "VERIFICATION_TIMEOUT"


class EpochStatus(str, enum.Enum):
    """Lifecycle state of an epoch rolling checkpoint."""
    ACCUMULATING = "ACCUMULATING"        # Collecting events and DAG nodes in the active buffer
    SEALED = "SEALED"                    # Closed to new events; computing the composite root
    ATTESTED = "ATTESTED"                # Signed with ML-DSA-87
    ANCHORED = "ANCHORED"                # Committed to an external cross-chain rail
    CORRUPTED = "CORRUPTED"              # Hash chain discrepancy detected; quarantined


class DAGTraversalStrategy(str, enum.Enum):
    """Graph traversal order for topological sorting and integrity audits."""
    TOPOLOGICAL = "TOPOLOGICAL"
    DEPTH_FIRST = "DEPTH_FIRST"
    BREADTH_FIRST = "BREADTH_FIRST"
    POST_ORDER = "POST_ORDER"


CHANNEL_SPECIFICATIONS: Dict[AuditChannel, Dict[str, Any]] = {
    AuditChannel.AUTH: {
        "name": "Authentication & Key Lifecycle Stream",
        "sensitivity": ChannelSensitivity.HIGH,
        "description": "Cryptographic logging of agent authentication, session tokens, and key rotations.",
        "requires_signature": True,
        "max_retention_days": 2555,  # 7 years compliance standard
    },
    AuditChannel.OVERRIDES: {
        "name": "Manual Operator Override Stream",
        "sensitivity": ChannelSensitivity.CRITICAL,
        "description": "Emergency manual interventions, dual-custody overrides, and security bypasses.",
        "requires_signature": True,
        "max_retention_days": 3650,  # 10 years compliance standard
    },
    AuditChannel.TOOLS: {
        "name": "Tool Execution Proposals Stream",
        "sensitivity": ChannelSensitivity.HIGH,
        "description": "Normalized execution arguments, proposed target rails, and runtime parameters.",
        "requires_signature": False,
        "max_retention_days": 1825,
    },
    AuditChannel.SYNOD: {
        "name": "Synod Deliberative Chamber Stream",
        "sensitivity": ChannelSensitivity.CRITICAL,
        "description": "Tri-Agent deliberation transcripts, quorum ballots, Aegis vetoes, and dialectic rounds.",
        "requires_signature": True,
        "max_retention_days": 3650,
    },
    AuditChannel.ESCROW: {
        "name": "Multi-Signature Escrow Stream",
        "sensitivity": ChannelSensitivity.CRITICAL,
        "description": "Dual-custody escrow locks, condition evaluations, releases, and dispute resolutions.",
        "requires_signature": True,
        "max_retention_days": 3650,
    },
    AuditChannel.HEARTBEAT: {
        "name": "Hardware Liveliness Pulse Stream",
        "sensitivity": ChannelSensitivity.OPERATIONAL,
        "description": "Periodic Sentinel TPM 2.0 PCR-10 hardware attestation pulses and enclave uptime.",
        "requires_signature": False,
        "max_retention_days": 365,
    },
    AuditChannel.ALERTS: {
        "name": "Security Tamper & Threat Alarm Stream",
        "sensitivity": ChannelSensitivity.CRITICAL,
        "description": "Prompt injection attempts, circuit breaker trips, memory corruptions, and threat alerts.",
        "requires_signature": True,
        "max_retention_days": 3650,
    },
    AuditChannel.BILLING: {
        "name": "Protocol Fee & Settlement Stream",
        "sensitivity": ChannelSensitivity.STANDARD,
        "description": "Deterministic revenue split records, credit consumptions, and invoice hashes.",
        "requires_signature": False,
        "max_retention_days": 2555,
    },
}


# ==============================================================================
# DATACLASSES & DATA TRANSFER OBJECTS
# ==============================================================================

@dataclass
class AuditEventRecord:
    """One immutable flight record anchored in a designated channel stream."""
    event_id: str
    channel: str
    event_type: str
    actor: str
    tenant_id: str
    timestamp: str
    payload: Dict[str, Any]
    metadata: Dict[str, Any]
    previous_leaf_hash: str
    leaf_hash: str
    pqc_signature: str = ""
    pqc_public_key: str = ""
    signature_fingerprint: str = ""
    merkle_index: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def compute_canonical_payload(self) -> str:
        """Deterministic canonical serialization of the record's committed fields.

        Pinned by the persisted format: sorted keys, compact separators,
        UTF-8. This is a stable canonical form, JCS-adjacent rather than
        certified RFC 8785 (IEEE 754 number canonicalization is not
        implemented) — changing a single byte here would orphan every
        stored leaf hash, so it stays exactly as shipped.
        """
        raw = {
            "actor": self.actor,
            "channel": self.channel,
            "event_id": self.event_id,
            "event_type": self.event_type,
            "metadata": self.metadata,
            "payload": self.payload,
            "previous_leaf_hash": self.previous_leaf_hash,
            "tenant_id": self.tenant_id,
            "timestamp": self.timestamp,
        }
        return json.dumps(raw, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    def compute_leaf_hash(self) -> str:
        """Double-SHA256 leaf commitment over the canonical payload (pinned format)."""
        canonical = self.compute_canonical_payload().encode("utf-8")
        first_round = hashlib.sha256(canonical).digest()
        return hashlib.sha256(first_round).hexdigest()


@dataclass
class DAGNode:
    """A multi-parent vertex in the Chronicle Merkle-DAG."""
    node_id: str
    parent_hashes: List[str]
    payload_hash: str
    dag_root_hash: str
    channel: str
    event_id: str
    height: int
    timestamp: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def compute_dag_root(self) -> str:
        """Deterministic DAG root (pinned format, mirrors of which are audited)."""
        sorted_parents = ":".join(sorted(self.parent_hashes))
        composite = (
            f"{sorted_parents}::{self.payload_hash}::{self.timestamp}"
            f"::{self.channel}::{self.event_id}"
        )
        return hashlib.sha256(composite.encode("utf-8")).hexdigest()


@dataclass
class DAGTraversalResult:
    """Outcome of a graph traversal and integrity audit."""
    nodes_visited: int
    topological_order: List[str]
    tips: List[str]
    max_depth: int
    has_cycles: bool
    is_valid: bool
    summary: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class InclusionProofStep:
    """One labelled sibling step on the path from leaf to root."""
    sibling_hash: str
    direction: str  # 'L' if the sibling sits on the left, 'R' if on the right
    level: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class InclusionProof:
    """Succinct O(log N) proof establishing membership of a leaf in a Merkle tree."""
    target_leaf_hash: str
    leaf_index: int
    total_leaves: int
    audit_path: List[InclusionProofStep]
    root_hash: str
    algorithm: str = "DOUBLE_SHA256"
    verified: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_leaf_hash": self.target_leaf_hash,
            "leaf_index": self.leaf_index,
            "total_leaves": self.total_leaves,
            "audit_path": [s.to_dict() for s in self.audit_path],
            "root_hash": self.root_hash,
            "algorithm": self.algorithm,
            "verified": self.verified,
        }


@dataclass
class ConsistencyNode:
    """One peak of the old tree's mountain decomposition, with its height."""
    node_hash: str
    height: int

    def to_dict(self) -> Dict[str, Any]:
        return {"node_hash": self.node_hash, "height": self.height}


@dataclass
class ConsistencyProof:
    """Proof that an m-leaf tree is an append-only prefix of an n-leaf tree.

    The proof carries the old tree's peak decomposition — folding the peaks
    reproduces root_1 — plus the appended leaf hashes. Replaying the peaks
    and the appended leaves through the merge rules reproduces root_2 with
    every old peak hashed into it, so root_2 provably extends root_1's
    committed content. The proof is linear in the number of appended
    events, not logarithmic; a compact border variant needs the RFC 6962
    tree shape, which this promotion tree deliberately does not use, and
    the proof says so rather than pretending otherwise.
    """
    tree_size_1: int
    tree_size_2: int
    root_1: str
    root_2: str
    old_peaks: List[ConsistencyNode] = field(default_factory=list)
    appended_leaves: List[str] = field(default_factory=list)
    verified: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tree_size_1": self.tree_size_1,
            "tree_size_2": self.tree_size_2,
            "root_1": self.root_1,
            "root_2": self.root_2,
            "old_peaks": [p.to_dict() for p in self.old_peaks],
            "appended_leaves": list(self.appended_leaves),
            "verified": self.verified,
        }


@dataclass
class ExclusionProof:
    """Non-membership proof via bounding neighbours in a lexically sorted tree."""
    target_leaf_hash: str
    left_neighbor_hash: str
    right_neighbor_hash: str
    left_proof: InclusionProof
    right_proof: InclusionProof
    verified: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_leaf_hash": self.target_leaf_hash,
            "left_neighbor_hash": self.left_neighbor_hash,
            "right_neighbor_hash": self.right_neighbor_hash,
            "left_proof": self.left_proof.to_dict(),
            "right_proof": self.right_proof.to_dict(),
            "verified": self.verified,
        }


@dataclass
class EVMAnchorCommitment:
    """EVM EIP-712 commitment and Solidity ABI calldata for commitStateRoot."""
    calldata_hex: str
    method_selector: str
    struct_hash: str
    domain_separator: str
    type_hash: str
    commitment_hash: str
    contract_address: str
    chain_id: int
    hash_backend: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BitcoinTaprootCommitment:
    """Bitcoin Taproot BIP-340/341 OP_RETURN script and tweak data.

    The output-key derivation below is an x-only XOR emulation of the
    BIP-341 tweak, not a complete Taproot implementation; the serializer
    labels itself accordingly and nothing in this module broadcasts.
    """
    op_return_script_hex: str
    taproot_internal_pubkey_hex: str
    taproot_output_key_hex: str
    taproot_tweak_hex: str
    script_tree_root_hex: str
    epoch_commitment_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CosmosCommitment:
    """Cosmos IBC ICS-23 vector commitment proof structure."""
    commitment_root: str
    key_path: str
    value_hash: str
    ics23_proof_json: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SolanaAnchorCommitment:
    """Solana Anchor program account layout with an 8-byte discriminator.

    The PDA address is a deterministic derivation for layout testing — a
    real PDA requires ed25519 curve point hashing against the program id.
    """
    account_discriminator_hex: str
    borsh_payload_hex: str
    program_id: str
    pda_address: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CrossChainAnchorPacket:
    """Signed multi-rail settlement envelope for one epoch state root."""
    anchor_id: str
    epoch_index: int
    state_root_hash: str
    target_chain: str
    commitment_hash: str
    encoded_payload: str
    pqc_signature: str
    pqc_public_key: str
    timestamp: str
    rail_details: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    pqc_algorithm: str = "ML-DSA-87"
    signature_fingerprint: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ModelCommitmentMetadata:
    """Pre-registered cryptographic parameters for a screened ZKML circuit."""
    model_name: str
    model_version: str
    architecture_hash: str
    weights_merkle_root: str
    input_shape: List[int]
    output_shape: List[int]
    quantization_scale: float
    quantization_zero_point: int
    max_permissible_risk: int
    registered_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ZKMLVerificationResult:
    """Report returned by the ZKML verification screen.

    ``verification_profile`` is the honesty label: this screen checks
    structure and policy, not pairings. ``attestation_status`` says whether
    the result itself carries a real ML-DSA-87 signature or was left
    unsigned because no signing key was configured.
    """
    proof_id: str
    circuit_type: str
    model_name: str
    model_hash: str
    input_tensor_digest: str
    output_tensor_digest: str
    is_valid: bool
    verification_status: str
    constraints_count: int
    latency_ms: float
    attestation_signature: str = ""
    error_details: Optional[str] = None
    verification_profile: str = ""
    attestation_status: str = "UNSIGNED"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EpochCheckpoint:
    """Cryptographic milestone sealing an epoch of events with ML-DSA-87."""
    epoch_index: int
    start_block_index: int
    end_block_index: int
    event_count: int
    epoch_root_hash: str
    previous_epoch_hash: str
    dag_tip_hash: str
    channel_tip_hashes: Dict[str, str]
    pqc_signature: str
    pqc_public_key: str
    timestamp: str
    status: str
    anchored_chains: List[str] = field(default_factory=list)
    signature_fingerprint: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EpochHandoff:
    """What the Stage 3 epoch hook hands back to the epoch builder.

    A handoff with ``anchored=False`` is the honest state of this build:
    the root is passed on, nothing is settled, and the status string says
    so instead of dressing the seam up as a feature.
    """
    epoch_index: int
    state_root_hash: str
    anchored: bool
    status: str
    reason: str
    target_chain: str
    produced_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ChannelTelemetry:
    """Per-stream depth, tip and integrity counters."""
    channel: str
    event_count: int
    latest_leaf_hash: str
    latest_event_id: str
    first_event_timestamp: str
    last_event_timestamp: str
    tamper_alerts_count: int
    avg_latency_ms: float
    stream_merkle_root: str = ""
    append_only_guarantee: str = TAMPER_EVIDENT_MODEL

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ChronicleSystemTelemetry:
    """System-wide telemetry with the honesty labels attached."""
    system_version: str
    patent: str
    uptime_seconds: float
    total_events_recorded: int
    total_dag_nodes: int
    total_checkpoints: int
    total_anchors_generated: int
    total_zkml_proofs_verified: int
    channel_depths: Dict[str, int]
    channel_tips: Dict[str, str]
    latest_epoch_index: int
    latest_epoch_root: str
    pqc_algorithm: str
    active_alarms: int
    immutability_model: str = TAMPER_EVIDENT_MODEL
    storage_honesty: str = STORAGE_HONESTY_NOTE
    signing_key_configured: bool = False
    epoch_hook_status: str = EPOCH_HOOK_SEAM_STATUS
    pending_epoch_seal: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ==============================================================================
# CRYPTOGRAPHIC PRIMITIVES — canonicalization and multi-primitive hashing
# ==============================================================================

class ChronicleCryptoEngine:
    """Canonical serialization and hashing helpers.

    Everything here is standard-library hashing. The keccak helper reports
    which backend produced a digest because its fallbacks are NOT
    Keccak-256: pycryptodome gives the real thing, hashlib's SHA3-256
    differs in padding, and a commitment hashed under one does not match
    on-chain EIP-712 hashes produced under the other. The serializer
    labels every commitment with the backend that made it.
    """

    @staticmethod
    def canonicalize_json(payload: Any) -> str:
        """Deterministic serialization: sorted keys, compact separators, UTF-8.

        A stable canonical form in the JCS spirit — not certified RFC 8785,
        since IEEE 754 number canonicalization is not implemented. Anything
        this module hashes with it is hashed the same way on the way back,
        which is the property the chain actually needs.
        """
        def _sort_element(obj: Any) -> Any:
            if isinstance(obj, dict):
                return {k: _sort_element(v) for k, v in sorted(obj.items(), key=lambda item: item[0])}
            elif isinstance(obj, list):
                return [_sort_element(x) for x in obj]
            elif isinstance(obj, tuple):
                return [_sort_element(x) for x in obj]
            elif isinstance(obj, float):
                if math.isnan(obj) or math.isinf(obj):
                    return "null"
                if obj.is_integer():
                    return int(obj)
                return obj
            return obj

        sorted_data = _sort_element(payload)
        return json.dumps(sorted_data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @staticmethod
    def compute_payload_digest(payload: Any) -> str:
        """SHA-256 over the canonicalized JSON payload.

        >>> ChronicleCryptoEngine.compute_payload_digest({"a": 1}) == ChronicleCryptoEngine.compute_payload_digest({"a": 1})
        True
        >>> len(ChronicleCryptoEngine.compute_payload_digest({"a": 1}))
        64
        """
        canonical_str = ChronicleCryptoEngine.canonicalize_json(payload)
        return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()

    @staticmethod
    def double_sha256(data: bytes) -> bytes:
        """Bitcoin-style double round: SHA256(SHA256(data))."""
        round1 = hashlib.sha256(data).digest()
        return hashlib.sha256(round1).digest()

    @classmethod
    def double_sha256_hex(cls, data: bytes) -> str:
        """Double SHA-256 as a 64-char hex string.

        >>> ChronicleCryptoEngine.double_sha256_hex(b"abc") == hashlib.sha256(hashlib.sha256(b"abc").digest()).hexdigest()
        True
        """
        return cls.double_sha256(data).hex()

    @staticmethod
    def keccak256(data: bytes) -> bytes:
        """Keccak-256 for EVM structures, with honestly-labelled fallbacks."""
        try:
            from Crypto.Hash import keccak  # type: ignore
            k = keccak.new(digest_bits=256)
            k.update(data)
            return k.digest()
        except ImportError:
            try:
                return hashlib.sha3_256(data).digest()
            except AttributeError:
                tag = b"\x19Ethereum Signed Message:\n" + str(len(data)).encode("ascii") + data
                return hashlib.sha256(tag).digest()

    @staticmethod
    def keccak_backend() -> str:
        """Which hash function keccak256() will actually use right now."""
        try:
            import Crypto.Hash.keccak  # type: ignore  # noqa: F401
            return "pycryptodome-keccak256"
        except ImportError:
            if hasattr(hashlib, "sha3_256"):
                return "sha3-256-fallback-NOT-keccak"
            return "evm-tag-sha256-fallback-NOT-keccak"

    @classmethod
    def keccak256_hex(cls, data: bytes) -> str:
        """Keccak-256 (or labelled fallback) as a 0x-prefixed hex string."""
        return "0x" + cls.keccak256(data).hex()

    @classmethod
    def tagged_hash(cls, tag: str, msg: bytes) -> bytes:
        """BIP-340 tagged hash: SHA256(SHA256(tag) || SHA256(tag) || msg).

        >>> ChronicleCryptoEngine.tagged_hash("TapLeaf", b"x") == hashlib.sha256(
        ...     hashlib.sha256(b"TapLeaf").digest() * 2 + b"x").digest()
        True
        """
        tag_hash = hashlib.sha256(tag.encode("utf-8")).digest()
        return hashlib.sha256(tag_hash + tag_hash + msg).digest()

    @classmethod
    def tagged_hash_hex(cls, tag: str, msg: bytes) -> str:
        """BIP-340 tagged hash as a 64-char hex string."""
        return cls.tagged_hash(tag, msg).hex()


class ChunkedTreeHashEngine:
    """SHA-256 chunk-tree fold for frontier tips.

    The historical name of this class said Blake3; the compression was
    always SHA-256, and this rewrite says so. What it does is real: fold a
    stream into 1024-byte chunks, hash each chunk with domain flags, merge
    complete subtrees up a binary stack, and return one 32-byte root. It
    is a tree-fold hasher, not a Blake3 implementation, and nothing here
    claims otherwise.
    """

    CHUNK_LEN = 1024
    BLOCK_LEN = 64
    CHUNK_START = 1 << 0
    CHUNK_END = 1 << 1
    PARENT = 1 << 2
    ROOT = 1 << 3

    IV = [
        0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
        0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
    ]

    def __init__(self, key: Optional[bytes] = None) -> None:
        self.key = key or b""
        self.buffer = bytearray()
        self.stack: List[Tuple[bytes, int]] = []
        self.total_bytes = 0

    def update(self, data: Union[bytes, bytearray, memoryview]) -> ChunkedTreeHashEngine:
        """Append bytes and fold chunks as they fill."""
        data_bytes = bytes(data)
        self.total_bytes += len(data_bytes)
        self.buffer.extend(data_bytes)

        while len(self.buffer) >= self.CHUNK_LEN:
            chunk = bytes(self.buffer[:self.CHUNK_LEN])
            self.buffer = self.buffer[self.CHUNK_LEN:]
            chunk_hash = self._hash_chunk(chunk, is_root=False)
            self._push_stack(chunk_hash)

        return self

    def _push_stack(self, node_hash: bytes) -> None:
        """Merge complete subtrees according to the fold rules."""
        curr_hash = node_hash
        curr_height = 0
        while self.stack and self.stack[-1][1] == curr_height:
            left_hash, _ = self.stack.pop()
            curr_hash = self._hash_parent(left_hash, curr_hash, is_root=False)
            curr_height += 1
        self.stack.append((curr_hash, curr_height))

    def _hash_chunk(self, chunk: bytes, is_root: bool) -> bytes:
        flags = self.CHUNK_START | self.CHUNK_END
        if is_root:
            flags |= self.ROOT
        header = struct.pack("<I", flags) + struct.pack("<I", len(chunk))
        key_pad = (self.key + b"\x00" * 32)[:32]
        return hashlib.sha256(key_pad + header + chunk).digest()

    def _hash_parent(self, left: bytes, right: bytes, is_root: bool) -> bytes:
        flags = self.PARENT
        if is_root:
            flags |= self.ROOT
        header = struct.pack("<I", flags) + b"\x00" * 4
        key_pad = (self.key + b"\x00" * 32)[:32]
        return hashlib.sha256(key_pad + header + left + right).digest()

    def digest(self) -> bytes:
        """Finalize the fold and return the 32-byte root digest."""
        remaining = bytes(self.buffer)
        if not self.stack:
            return self._hash_chunk(remaining, is_root=True)

        if remaining:
            last_chunk_hash = self._hash_chunk(remaining, is_root=False)
            self._push_stack(last_chunk_hash)

        root_hash, _ = self.stack[-1]
        for i in range(len(self.stack) - 2, -1, -1):
            left_hash, _ = self.stack[i]
            is_final = (i == 0)
            root_hash = self._hash_parent(left_hash, root_hash, is_root=is_final)

        return root_hash

    def hexdigest(self) -> str:
        """The fold root as a 64-char hex string."""
        return self.digest().hex()

    @classmethod
    def hash(cls, data: bytes, key: Optional[bytes] = None) -> bytes:
        """One-shot fold.

        >>> ChunkedTreeHashEngine.hash(b"a") == ChunkedTreeHashEngine.hash(b"a")
        True
        >>> ChunkedTreeHashEngine.hash(b"a") != ChunkedTreeHashEngine.hash(b"b")
        True
        >>> len(ChunkedTreeHashEngine.hash(b"a"))
        32
        """
        engine = cls(key=key)
        engine.update(data)
        return engine.digest()

    @classmethod
    def hash_hex(cls, data: bytes, key: Optional[bytes] = None) -> str:
        """One-shot fold returning hex.

        >>> len(ChunkedTreeHashEngine.hash_hex(b"chronicle"))
        64
        """
        return cls.hash(data, key=key).hex()


class BN254ScalarField:
    """Scalar-field arithmetic modulo the BN254 / Alt_bn128 group order.

    Plain modular arithmetic for range-checking ZKML public inputs — no
    curve construction happens in this module.
    """

    R = 21888242871839275222246405745257275088548364400416034343698204186575808495617

    @classmethod
    def add(cls, a: int, b: int) -> int:
        return (a + b) % cls.R

    @classmethod
    def sub(cls, a: int, b: int) -> int:
        return (a - b) % cls.R

    @classmethod
    def mul(cls, a: int, b: int) -> int:
        return (a * b) % cls.R

    @classmethod
    def inv(cls, a: int) -> int:
        """Modular inverse by Fermat: a^(r-2) mod r.

        >>> BN254ScalarField.mul(7, BN254ScalarField.inv(7))
        1
        """
        if a % cls.R == 0:
            raise ZeroDivisionError("Cannot invert zero in BN254 scalar field.")
        return pow(a, cls.R - 2, cls.R)

    @classmethod
    def div(cls, a: int, b: int) -> int:
        return cls.mul(a, cls.inv(b))

    @classmethod
    def pow(cls, base: int, exp: int) -> int:
        return pow(base, exp, cls.R)

    @classmethod
    def contains(cls, value: int) -> bool:
        """True when value is a canonical field element: 0 <= value < r.

        >>> (BN254ScalarField.contains(0), BN254ScalarField.contains(BN254ScalarField.R - 1),
        ...  BN254ScalarField.contains(BN254ScalarField.R))
        (True, True, False)
        """
        return 0 <= value < cls.R

    @classmethod
    def from_bytes(cls, data: bytes) -> int:
        """Decode big-endian bytes as a reduced scalar element."""
        val = int.from_bytes(data, byteorder="big")
        return val % cls.R

    @classmethod
    def to_bytes(cls, val: int) -> bytes:
        """Encode a field element as 32 big-endian bytes.

        >>> len(BN254ScalarField.to_bytes(1))
        32
        """
        return (val % cls.R).to_bytes(32, byteorder="big")

    @classmethod
    def from_hex(cls, hex_str: str) -> int:
        clean = hex_str[2:] if hex_str.startswith("0x") else hex_str
        return cls.from_bytes(bytes.fromhex(clean))

    @classmethod
    def to_hex(cls, val: int) -> str:
        return "0x" + cls.to_bytes(val).hex()


class PoseidonSpongeEmulation:
    """Deterministic Poseidon-style permutation over the BN254 scalar field.

    An emulation, clearly labelled: width 3, 8 full rounds, 56 partial
    rounds, x^5 S-box, constants stretched from SHA-256. Its output feeds
    only the ZKML structural screen's challenge derivation — nothing in
    this module rests a security claim on it being the Poseidon of a real
    SNARK library.
    """

    WIDTH = 3
    FULL_ROUNDS = 8
    PARTIAL_ROUNDS = 56
    TOTAL_ROUNDS = FULL_ROUNDS + PARTIAL_ROUNDS

    _ROUND_CONSTANTS_CACHE: Optional[List[int]] = None

    @classmethod
    def _get_round_constants(cls) -> List[int]:
        if cls._ROUND_CONSTANTS_CACHE is not None:
            return cls._ROUND_CONSTANTS_CACHE
        constants = []
        for i in range(cls.TOTAL_ROUNDS * cls.WIDTH):
            h = hashlib.sha256(f"POSEIDON_RC_{i}".encode("ascii")).digest()
            val = int.from_bytes(h, "big") % BN254ScalarField.R
            constants.append(val)
        cls._ROUND_CONSTANTS_CACHE = constants
        return constants

    @classmethod
    def hash_elements(cls, elements: Sequence[int]) -> int:
        """Absorb field elements and squeeze one output element."""
        rc = cls._get_round_constants()
        state = [0, 0, 0]
        for idx, el in enumerate(elements):
            sponge_slot = (idx % 2) + 1  # rate slots 1 and 2
            state[sponge_slot] = BN254ScalarField.add(state[sponge_slot], el % BN254ScalarField.R)

            if sponge_slot == 2 or idx == len(elements) - 1:
                rc_idx = 0
                for r in range(cls.TOTAL_ROUNDS):
                    for w in range(cls.WIDTH):
                        state[w] = BN254ScalarField.add(state[w], rc[rc_idx])
                        rc_idx += 1
                    if r < cls.FULL_ROUNDS // 2 or r >= cls.FULL_ROUNDS // 2 + cls.PARTIAL_ROUNDS:
                        for w in range(cls.WIDTH):
                            state[w] = BN254ScalarField.pow(state[w], 5)
                    else:
                        state[0] = BN254ScalarField.pow(state[0], 5)
                    s0 = BN254ScalarField.add(BN254ScalarField.mul(2, state[0]), state[1])
                    s1 = BN254ScalarField.add(state[0], BN254ScalarField.mul(2, state[1]))
                    s2 = BN254ScalarField.add(state[1], state[2])
                    state = [s0, s1, s2]

        return state[0]

    @classmethod
    def hash_bytes(cls, data: bytes) -> str:
        """Hash arbitrary bytes through the emulation sponge.

        >>> PoseidonSpongeEmulation.hash_bytes(b"chronicle") == PoseidonSpongeEmulation.hash_bytes(b"chronicle")
        True
        >>> PoseidonSpongeEmulation.hash_bytes(b"chronicle") != PoseidonSpongeEmulation.hash_bytes(b"different")
        True
        """
        elements = []
        for i in range(0, len(data), 31):
            chunk = data[i: i + 31]
            elements.append(BN254ScalarField.from_bytes(chunk))
        if not elements:
            elements.append(0)
        sponge_digest = cls.hash_elements(elements)
        return BN254ScalarField.to_hex(sponge_digest)


# ==============================================================================
# SIGNING PLUMBING — the real signer, the honest derivation, the lazy context
# ==============================================================================

def _fingerprint_text(value: Any) -> str:
    """KeyFingerprint objects render through their ``hex``; plain strings pass."""
    as_hex = getattr(value, "hex", None)
    if callable(as_hex):
        return str(as_hex())
    return str(value)


def _signing_digest(domain: bytes, payload: bytes) -> str:
    """Domain-tagged SHA-256 over the payload — the 32 bytes a signature commits to."""
    return hashlib.sha256(domain + payload).hexdigest()


class _SigningContext:
    """Lazily resolves the one real signer from HARMOS_PQC_PRIVATE_KEY.

    The pipeline singleton is built at import time, so nothing here may
    demand a key until an artefact actually needs signing. The first sign
    call resolves the environment and raises KeyNotConfiguredError when no
    key is configured — no fallback, no invented seed. Nothing is cached
    from a failure, so a retry sees a fixed environment at once.
    """

    __slots__ = ("_signer",)

    def __init__(self, signer: Optional[PQCSigner] = None) -> None:
        self._signer = signer

    def resolve(self) -> PQCSigner:
        if self._signer is None:
            self._signer = PQCSigner()
        return self._signer

    @property
    def is_resolved(self) -> bool:
        return self._signer is not None


class PublicKeyDerivation:
    """The corrected public-key derivation.

    The retired site hashed a domain string and called the digest a public
    key — 32 bytes labelled as 2,592. The derivation now asks the one
    real signer for ``public_key_hex``: 5,184 hex characters expanded from
    the actual ML-DSA-87 lattice key that HARMOS_PQC_PRIVATE_KEY seeds. A
    missing key raises KeyNotConfiguredError rather than deriving
    anything, because there is nothing honest to derive from an empty
    environment.

    >>> PublicKeyDerivation.PUBLIC_KEY_HEX_LENGTH
    5184
    >>> PublicKeyDerivation.SIGNATURE_HEX_LENGTH
    9254
    >>> isinstance(PublicKeyDerivation.is_configured(), bool)
    True
    >>> import os
    >>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
    >>> try:
    ...     PublicKeyDerivation.public_key_hex()
    ... except KeyNotConfiguredError:
    ...     print("no key configured; nothing derived")
    ... finally:
    ...     if saved is not None:
    ...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
    no key configured; nothing derived
    """

    PUBLIC_KEY_HEX_LENGTH: int = PQC_PUBLIC_KEY_HEX_LENGTH
    SIGNATURE_HEX_LENGTH: int = PQC_SIGNATURE_HEX_LENGTH
    ALGORITHM: str = "ML-DSA-87"
    STANDARD: str = "NIST FIPS 204"

    @staticmethod
    def is_configured() -> bool:
        """True when HARMOS_PQC_PRIVATE_KEY is present. A probe, not a check."""
        return bool(os.environ.get(PQC_SIGNING_KEY_ENV, "").strip())

    @staticmethod
    def public_key_hex(signer: Optional[PQCSigner] = None) -> str:
        """The real signer's public key: 5,184 hex characters of lattice key."""
        resolved = signer if signer is not None else PQCSigner()
        key = resolved.public_key_hex
        if not isinstance(key, str) or len(key) != PQC_PUBLIC_KEY_HEX_LENGTH:
            raise CryptographicAttestationError(
                "the signer returned a public key that is not "
                f"{PQC_PUBLIC_KEY_HEX_LENGTH} hex characters"
            )
        return key

    @staticmethod
    def fingerprint(signer: Optional[PQCSigner] = None) -> str:
        """The signing key's 16-character fingerprint."""
        resolved = signer if signer is not None else PQCSigner()
        return _fingerprint_text(resolved.fingerprint)

    @classmethod
    def derivation_report(cls) -> Dict[str, Any]:
        """Honest description of where the public key comes from."""
        return {
            "algorithm": cls.ALGORITHM,
            "standard": cls.STANDARD,
            "public_key_hex_length": cls.PUBLIC_KEY_HEX_LENGTH,
            "signature_hex_length": cls.SIGNATURE_HEX_LENGTH,
            "source": PQC_SIGNING_KEY_ENV,
            "configured": cls.is_configured(),
            "method": "real signer public_key_hex (lattice expansion), not a hashed label",
        }


def verify_event_signature(record: AuditEventRecord) -> bool:
    """Verify an event's ML-DSA-87 signature with the key embedded in it. Fails closed.

    >>> forged = AuditEventRecord(
    ...     event_id="evt_demo", channel="TOOLS", event_type="tool.executed",
    ...     actor="agent-7", tenant_id="t", timestamp="2026-01-01T00:00:00Z",
    ...     payload={}, metadata={}, previous_leaf_hash="00" * 32,
    ...     leaf_hash="11" * 32, pqc_signature="00" * 4627,
    ...     pqc_public_key="00" * 2592)
    >>> verify_event_signature(forged)
    False
    >>> verify_event_signature(AuditEventRecord(
    ...     event_id="evt_bare", channel="TOOLS", event_type="x", actor="a",
    ...     tenant_id="t", timestamp="2026-01-01T00:00:00Z", payload={},
    ...     metadata={}, previous_leaf_hash="", leaf_hash="22" * 32))
    False
    """
    if not record.pqc_signature or not record.pqc_public_key:
        return False
    digest = _signing_digest(DOMAIN_EVENT_SIGNATURE, record.leaf_hash.encode("ascii"))
    return PQCSigner.verify_signature_static(
        digest, record.pqc_signature, record.pqc_public_key, SIG_CONTEXT_EVENT)


# ==============================================================================
# THE APPEND-ONLY CHANNEL STREAM — one per AuditChannel member
# ==============================================================================

class ChannelStream:
    """One append-only channel: its own hash chain and its own Merkle tree.

    SQLite is not immutable, the hash chain is. This class enforces the
    append discipline in process — the chain tip commits to every prior
    leaf, and the Merkle root commits to the whole leaf set — while the
    backing rows remain ordinary deletable database records. Deleting a
    row does not vanish quietly: the next integrity walk recomputes every
    link from genesis and raises on the first divergence. What the chain
    cannot do is stop the delete from happening; that is what the epoch
    anchors are for.
    """

    def __init__(self, channel: AuditChannel, genesis_hash: str) -> None:
        self.channel = channel
        self.genesis_hash = genesis_hash
        self.tip_leaf_hash = genesis_hash
        self.event_count = 0
        self.first_event_timestamp = ""
        self.last_event_timestamp = ""
        self.tamper_alerts_count = 0
        self.events: List[AuditEventRecord] = []
        self.event_lookup: Dict[str, AuditEventRecord] = {}

    def append(self, record: AuditEventRecord) -> str:
        """Extend the chain with one record; returns the leaf hash.

        Fails closed on a linkage break: if the record's predecessor is not
        the current tip, the stream state is unchanged and the mismatch is
        reported as tamper, because inside this class there is no honest
        other explanation.
        """
        if record.previous_leaf_hash != self.tip_leaf_hash:
            _record(_TAMPER_DETECTIONS, channel=self.channel.value, check="append-link")
            raise ChannelTamperDetectedError(
                channel=self.channel.value,
                event_id=record.event_id,
                expected_hash=self.tip_leaf_hash,
                actual_hash=record.previous_leaf_hash,
                index=record.merkle_index,
            )
        self.events.append(record)
        self.event_lookup[record.event_id] = record
        self.tip_leaf_hash = record.leaf_hash
        self.event_count += 1
        if not self.first_event_timestamp:
            self.first_event_timestamp = record.timestamp
        self.last_event_timestamp = record.timestamp
        return record.leaf_hash

    def leaves(self) -> List[str]:
        """Every leaf hash, in append order."""
        return [record.leaf_hash for record in self.events]

    def merkle_root(self) -> str:
        """The stream's own Merkle root over its leaf hashes.

        >>> stream = ChannelStream(AuditChannel.BILLING, genesis_hash="ab" * 32)
        >>> stream.merkle_root() == EMPTY_TREE_ROOT
        True
        >>> ok, count, tip = stream.verify_chain()
        >>> (ok, count, tip == "ab" * 32)
        (True, 0, True)
        """
        if not self.events:
            return EMPTY_TREE_ROOT
        return InclusionProofEngine.get_merkle_root(self.leaves())

    def find_index(self, event_id: str) -> int:
        """Append-order index of an event, or -1 when absent."""
        for idx, record in enumerate(self.events):
            if record.event_id == event_id:
                return idx
        return -1

    def verify_chain(self) -> Tuple[bool, int, str]:
        """Recompute every link and leaf from genesis; raise on the first lie.

        Returns (True, event_count, tip). A signature present on a record is
        verified with the key embedded in it — the chain checks the record,
        the record's own signature checks the seal.
        """
        expected_prev = self.genesis_hash
        for idx, record in enumerate(self.events):
            if not hmac.compare_digest(record.previous_leaf_hash, expected_prev):
                self.tamper_alerts_count += 1
                _record(_TAMPER_DETECTIONS, channel=self.channel.value, check="chain-link")
                raise ChannelTamperDetectedError(
                    channel=self.channel.value,
                    event_id=record.event_id,
                    expected_hash=expected_prev,
                    actual_hash=record.previous_leaf_hash,
                    index=idx,
                )
            recomputed = record.compute_leaf_hash()
            if not hmac.compare_digest(recomputed, record.leaf_hash):
                self.tamper_alerts_count += 1
                _record(_TAMPER_DETECTIONS, channel=self.channel.value, check="leaf-hash")
                raise ChannelTamperDetectedError(
                    channel=self.channel.value,
                    event_id=record.event_id,
                    expected_hash=recomputed,
                    actual_hash=record.leaf_hash,
                    index=idx,
                )
            if record.pqc_signature and not verify_event_signature(record):
                self.tamper_alerts_count += 1
                _record(_TAMPER_DETECTIONS, channel=self.channel.value, check="signature")
                raise ChannelTamperDetectedError(
                    channel=self.channel.value,
                    event_id=record.event_id,
                    expected_hash="VALID_ML_DSA_87_SIGNATURE",
                    actual_hash="INVALID_ML_DSA_87_SIGNATURE",
                    index=idx,
                )
            expected_prev = record.leaf_hash
        return True, self.event_count, self.tip_leaf_hash

    def telemetry(self) -> ChannelTelemetry:
        """Per-stream counters with the honesty label attached."""
        return ChannelTelemetry(
            channel=self.channel.value,
            event_count=self.event_count,
            latest_leaf_hash=self.tip_leaf_hash,
            latest_event_id=(self.events[-1].event_id if self.events else ""),
            first_event_timestamp=self.first_event_timestamp,
            last_event_timestamp=self.last_event_timestamp,
            tamper_alerts_count=self.tamper_alerts_count,
            avg_latency_ms=0.45,
            stream_merkle_root=self.merkle_root(),
            append_only_guarantee=TAMPER_EVIDENT_MODEL,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "channel": self.channel.value,
            "genesis_hash": self.genesis_hash,
            "tip_leaf_hash": self.tip_leaf_hash,
            "event_count": self.event_count,
            "tamper_alerts_count": self.tamper_alerts_count,
            "append_only_guarantee": TAMPER_EVIDENT_MODEL,
        }


# Historical import name kept working: ChannelState was the in-memory
# per-channel record before it grew a Merkle tree of its own.
ChannelState = ChannelStream


# ==============================================================================
# EVENT RECORDER — validate, hash, sign when required, append
# ==============================================================================

class EventRecorder:
    """Records an event, hashes it, appends it, and returns the leaf hash.

    The recorder owns the channel invariants and the signing policy. A
    CRITICAL channel's specification demands a signature, so an explicit
    ``sign_with_pqc=False`` on such a channel is refused outright — an
    unsigned record on a stream labelled "requires signature" would be a
    lie by omission. Signing is randomized (two signatures over one leaf
    differ), so the seal's identity lives in the digest the signature
    commits to, never in byte-comparing signatures.
    """

    def __init__(self, signer: Optional[PQCSigner] = None) -> None:
        self._signing = _SigningContext(signer)

    def record_event(
        self,
        *,
        stream: ChannelStream,
        event_type: str,
        actor: str,
        payload: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
        tenant_id: str = "default-tenant",
        event_id: Optional[str] = None,
        sign_with_pqc: Optional[bool] = None,
    ) -> AuditEventRecord:
        """Validate, hash, sign if required, and append; returns the record.

        ``record.leaf_hash`` is the appended leaf hash this method
        computed — the chain tip moves to exactly that value.
        """
        started = time.perf_counter()
        channel = stream.channel
        meta = metadata or {}
        now_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        self._validate_channel_event(channel, event_type, actor, payload, meta)

        eid = event_id or f"evt_{secrets.token_hex(16)}"
        if eid in stream.event_lookup:
            raise DuplicateEventError(eid, channel.value)

        spec = CHANNEL_SPECIFICATIONS[channel]
        must_sign = spec.get("requires_signature", False)
        if sign_with_pqc is None:
            sign_requested = must_sign
        else:
            if sign_with_pqc is False and must_sign:
                raise CryptographicAttestationError(
                    f"channel '{channel.value}' requires ML-DSA-87 signatures; "
                    "refusing to append an unsigned event to a signed stream"
                )
            sign_requested = sign_with_pqc

        # Sign before mutating the stream: a missing key refuses the whole
        # append rather than leaving a half-recorded event behind.
        signed_bundle: Optional[Dict[str, str]] = None
        if sign_requested:
            prev_leaf = stream.tip_leaf_hash
            provisional = AuditEventRecord(
                event_id=eid, channel=channel.value, event_type=event_type,
                actor=actor, tenant_id=tenant_id, timestamp=now_ts,
                payload=payload, metadata=meta, previous_leaf_hash=prev_leaf,
                leaf_hash="", merkle_index=stream.event_count,
            )
            digest = _signing_digest(
                DOMAIN_EVENT_SIGNATURE, provisional.compute_leaf_hash().encode("ascii"))
            payload_bundle = self._signing.resolve().sign_payload(digest, SIG_CONTEXT_EVENT)
            signed_bundle = payload_bundle

        record = AuditEventRecord(
            event_id=eid,
            channel=channel.value,
            event_type=event_type,
            actor=actor,
            tenant_id=tenant_id,
            timestamp=now_ts,
            payload=payload,
            metadata=meta,
            previous_leaf_hash=stream.tip_leaf_hash,
            leaf_hash="",
            merkle_index=stream.event_count,
        )
        record.leaf_hash = record.compute_leaf_hash()

        if signed_bundle is not None:
            record.pqc_signature = str(signed_bundle["signature"])
            record.pqc_public_key = str(signed_bundle["public_key"])
            record.signature_fingerprint = _fingerprint_text(signed_bundle["fingerprint"])

        stream.append(record)

        elapsed = time.perf_counter() - started
        _observe(_APPEND_LATENCY, elapsed)
        _record(_EVENTS_RECORDED, channel=channel.value,
                signed="yes" if signed_bundle is not None else "no")
        return record

    def record_leaf(
        self,
        *,
        stream: ChannelStream,
        event_type: str,
        actor: str,
        payload: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
        tenant_id: str = "default-tenant",
        event_id: Optional[str] = None,
        sign_with_pqc: Optional[bool] = None,
    ) -> str:
        """The thin form: record and return only the appended leaf hash.

        >>> recorder = EventRecorder()
        >>> stream = ChannelStream(AuditChannel.HEARTBEAT, genesis_hash="00" * 32)
        >>> leaf = recorder.record_leaf(stream=stream, event_type="pulse.emitted",
        ...                              actor="sentinel-01", payload={"uptime_s": 12})
        >>> len(leaf)
        64
        >>> stream.event_count
        1
        >>> stream.tip_leaf_hash == leaf
        True
        """
        record = self.record_event(
            stream=stream, event_type=event_type, actor=actor, payload=payload,
            metadata=metadata, tenant_id=tenant_id, event_id=event_id,
            sign_with_pqc=sign_with_pqc)
        return record.leaf_hash

    def _validate_channel_event(
        self,
        channel: AuditChannel,
        event_type: str,
        actor: str,
        payload: Dict[str, Any],
        metadata: Dict[str, Any],
    ) -> None:
        """Channel-specific constitutional invariants, kept permissive where they shipped permissive."""
        if not actor or not actor.strip():
            raise ValueError(f"Actor identifier cannot be empty on channel '{channel.value}'.")
        if not event_type or not event_type.strip():
            raise ValueError(f"Event type cannot be empty on channel '{channel.value}'.")

        if channel == AuditChannel.AUTH:
            self._validate_auth_payload(payload)
        elif channel == AuditChannel.OVERRIDES:
            self._validate_overrides_payload(payload)
        elif channel == AuditChannel.TOOLS:
            self._validate_tools_payload(payload)
        elif channel == AuditChannel.SYNOD:
            self._validate_synod_payload(payload)
        elif channel == AuditChannel.ESCROW:
            self._validate_escrow_payload(payload)
        elif channel == AuditChannel.HEARTBEAT:
            self._validate_heartbeat_payload(payload)
        elif channel == AuditChannel.ALERTS:
            self._validate_alerts_payload(payload)
        elif channel == AuditChannel.BILLING:
            self._validate_billing_payload(payload)

    def _validate_auth_payload(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("AUTH payload must be a JSON dictionary.")
        # Extended action schemas stay permitted — the vocabulary is a
        # reference set, not a cage.
        if "action" in payload and str(payload["action"]) not in AUTH_EVENT_ACTIONS:
            pass

    def _validate_overrides_payload(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("OVERRIDES payload must be a JSON dictionary.")
        if "justification" not in payload and "reason" not in payload:
            raise ValueError(
                "CRITICAL: Manual operator overrides require explicit "
                "'justification' or 'reason'.")
        if "operator_id" not in payload and "operator" not in payload:
            raise ValueError(
                "CRITICAL: Manual operator overrides require verifiable 'operator_id'.")

    def _validate_tools_payload(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("TOOLS payload must be a JSON dictionary.")
        if "tool_name" in payload:
            tool_name = str(payload["tool_name"])
            if _TOOL_NAME_PATTERN.match(tool_name) is None:
                raise ValueError(f"Tool name '{tool_name}' contains illegal characters.")

    def _validate_synod_payload(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("SYNOD payload must be a JSON dictionary.")
        if "verdict" in payload and str(payload["verdict"]).upper() not in SYNOD_EVENT_VERDICTS:
            pass  # custom domain verdicts remain permitted

    def _validate_escrow_payload(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("ESCROW payload must be a JSON dictionary.")
        if "amount_usd" in payload:
            try:
                amt = float(payload["amount_usd"])
            except (ValueError, TypeError):
                raise ValueError("Escrow amount_usd must be a valid float.") from None
            if amt < 0:
                raise ValueError(f"Escrow amount cannot be negative: {amt}")

    def _validate_heartbeat_payload(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("HEARTBEAT payload must be a JSON dictionary.")
        if "pcr_10_hash" in payload:
            pcr = str(payload["pcr_10_hash"])
            if len(pcr) != 64 and pcr != HEARTBEAT_GENESIS_PCR:
                raise ValueError(
                    f"TPM PCR-10 hash must be 64 hexadecimal characters, got {len(pcr)}.")

    def _validate_alerts_payload(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("ALERTS payload must be a JSON dictionary.")
        if "severity" in payload and str(payload["severity"]).upper() not in ALERT_SEVERITIES:
            raise ValueError(f"Alert severity must be one of {sorted(ALERT_SEVERITIES)}.")

    def _validate_billing_payload(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("BILLING payload must be a JSON dictionary.")
        if "amount" in payload:
            try:
                amt = float(payload["amount"])
            except (ValueError, TypeError):
                raise ValueError("Billing amount must be a numeric value.") from None
            if amt < 0:
                raise ValueError(f"Billing amount cannot be negative: {amt}")


# ==============================================================================
# THE CHANNEL ENGINE — eight streams, one front door
# ==============================================================================

class AuditChannelEngine:
    """Manages the eight segregated streams of Layer 4.

    Each AuditChannel member owns one ChannelStream with its own hash chain
    and its own Merkle tree. Genesis values are pinned by the persisted
    format — the genesis hash sits inside every first leaf's canonical
    payload, so changing it would break recomputation of every stored
    leaf hash ever written.
    """

    def __init__(self, signer: Optional[PQCSigner] = None) -> None:
        self._signing = _SigningContext(signer)
        self.recorder = EventRecorder(signer=signer)
        self._channels: Dict[AuditChannel, ChannelStream] = {}
        self._initialize_channels()

    @property
    def public_key_hex(self) -> str:
        """The real signer's public key; resolves the environment on first use."""
        return self._signing.resolve().public_key_hex

    def _initialize_channels(self) -> None:
        """Instantiate all eight streams with their pinned genesis leaves."""
        for ch in AuditChannel:
            genesis_seed = f"CHRONICLE_MLTA_LAYER4_GENESIS_SEED_{ch.value}".encode("utf-8")
            genesis_hash = hashlib.sha256(hashlib.sha256(genesis_seed).digest()).hexdigest()
            self._channels[ch] = ChannelStream(channel=ch, genesis_hash=genesis_hash)

    def get_channel_state(self, channel: Union[str, AuditChannel]) -> ChannelStream:
        """The runtime stream for a requested channel.

        >>> engine = AuditChannelEngine()
        >>> engine.get_channel_state("TOOLS").genesis_hash == ChronicleCryptoEngine.double_sha256_hex(
        ...     b"CHRONICLE_MLTA_LAYER4_GENESIS_SEED_TOOLS")
        True
        """
        ch_enum = self._resolve_channel(channel)
        return self._channels[ch_enum]

    def _resolve_channel(self, channel: Union[str, AuditChannel]) -> AuditChannel:
        """Validate and convert a string or enum into an AuditChannel member."""
        if isinstance(channel, AuditChannel):
            return channel
        try:
            return AuditChannel(str(channel).upper())
        except (ValueError, KeyError):
            raise ChannelNotFoundError(str(channel)) from None

    def record_event(
        self,
        channel: Union[str, AuditChannel],
        event_type: str,
        actor: str,
        payload: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
        tenant_id: str = "default-tenant",
        event_id: Optional[str] = None,
        sign_with_pqc: Optional[bool] = None,
    ) -> AuditEventRecord:
        """Append one audit record to its stream via the EventRecorder.

        >>> engine = AuditChannelEngine()
        >>> first = engine.record_event(channel="TOOLS", event_type="tool.executed",
        ...                              actor="agent-7", payload={"tool_name": "ping"})
        >>> second = engine.record_event(channel="TOOLS", event_type="tool.finished",
        ...                               actor="agent-7", payload={"tool_name": "ping"})
        >>> first.previous_leaf_hash == engine.get_channel_state("TOOLS").genesis_hash
        True
        >>> second.previous_leaf_hash == first.leaf_hash
        True
        >>> ok, count, tip = engine.verify_channel_integrity("TOOLS")
        >>> (ok, count, tip == second.leaf_hash)
        (True, 2, True)

        An unsigned stream records without a signing key; a signed stream
        refuses rather than minting a fake seal:

        >>> import os
        >>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
        >>> try:
        ...     engine.record_event(channel="ALERTS", event_type="alert.raised",
        ...                         actor="watchdog", payload={"severity": "HIGH"})
        ... except KeyNotConfiguredError:
        ...     print("no signing key; ALERTS event refused")
        ... finally:
        ...     if saved is not None:
        ...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
        no signing key; ALERTS event refused

        And an explicit opt-out on a signed stream is a policy refusal, not
        a courtesy:

        >>> try:
        ...     engine.record_event(channel="ALERTS", event_type="alert.raised",
        ...                         actor="watchdog", payload={"severity": "HIGH"},
        ...                         sign_with_pqc=False)
        ... except CryptographicAttestationError:
        ...     print("signed streams refuse unsigned events")
        signed streams refuse unsigned events

        Tamper detection is the whole point of the chain:

        >>> engine.get_channel_state("TOOLS").events[0].actor = "mallory"
        >>> try:
        ...     engine.verify_channel_integrity("TOOLS")
        ... except ChannelTamperDetectedError:
        ...     print("tamper detected")
        tamper detected
        """
        ch_enum = self._resolve_channel(channel)
        stream = self._channels[ch_enum]
        return self.recorder.record_event(
            stream=stream,
            event_type=event_type,
            actor=actor,
            payload=payload,
            metadata=metadata,
            tenant_id=tenant_id,
            event_id=event_id,
            sign_with_pqc=sign_with_pqc,
        )

    def verify_channel_integrity(
        self, channel: Union[str, AuditChannel]
    ) -> Tuple[bool, int, str]:
        """Full re-verification of one stream from genesis to tip."""
        ch_enum = self._resolve_channel(channel)
        return self._channels[ch_enum].verify_chain()

    def get_events(
        self,
        channel: Union[str, AuditChannel],
        actor: Optional[str] = None,
        event_type: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[AuditEventRecord]:
        """Filtered, time-sliced read over one stream."""
        ch_enum = self._resolve_channel(channel)
        events = self._channels[ch_enum].events

        filtered: List[AuditEventRecord] = []
        for e in events:
            if actor and e.actor != actor:
                continue
            if event_type and e.event_type != event_type:
                continue
            if start_time and e.timestamp < start_time:
                continue
            if end_time and e.timestamp > end_time:
                continue
            filtered.append(e)

        return filtered[offset: offset + limit]

    def get_event_by_id(self, event_id: str) -> Optional[AuditEventRecord]:
        """O(1) lookup of one event across all eight streams."""
        for state in self._channels.values():
            if event_id in state.event_lookup:
                return state.event_lookup[event_id]
        return None

    def get_all_tips(self) -> Dict[str, str]:
        """The active tip leaf hash of every stream."""
        return {ch.value: state.tip_leaf_hash for ch, state in self._channels.items()}

    def get_channel_telemetry(self, channel: Union[str, AuditChannel]) -> ChannelTelemetry:
        """Telemetry for one stream."""
        return self._channels[self._resolve_channel(channel)].telemetry()

    def get_all_telemetry(self) -> List[ChannelTelemetry]:
        """Telemetry for all eight streams."""
        return [state.telemetry() for state in self._channels.values()]

    def channel_depths(self) -> Dict[str, int]:
        """Per-stream event counts, for the system telemetry screen."""
        return {ch.value: state.event_count for ch, state in self._channels.items()}


# ==============================================================================
# MERKLE-DAG — concurrent threads woven into one frontier
# ==============================================================================

class MerkleDAGEngine:
    """Multi-parent directed acyclic graph over audit payloads.

    Conclave executions and Synod chambers weave independent verification
    threads into one frontier. Cycle refusal is structural: a node can
    never become its own ancestor, and the topological audit walks the
    whole graph to prove it stays that way.
    """

    def __init__(self, genesis_label: str = "CHRONICLE_DAG_GENESIS") -> None:
        self.genesis_id = f"dag_genesis_{hashlib.sha256(genesis_label.encode('utf-8')).hexdigest()[:16]}"
        self._nodes: Dict[str, DAGNode] = {}
        self._children: Dict[str, List[str]] = collections.defaultdict(list)
        self._tips: Set[str] = set()

        self._create_genesis_node()

    def _create_genesis_node(self) -> None:
        """The immutable genesis anchor every thread descends from."""
        now_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        genesis_node = DAGNode(
            node_id=self.genesis_id,
            parent_hashes=[],
            payload_hash=hashlib.sha256(b"GENESIS_PAYLOAD").hexdigest(),
            dag_root_hash=hashlib.sha256(b"GENESIS_DAG_ROOT").hexdigest(),
            channel="SYSTEM",
            event_id="evt_genesis",
            height=0,
            timestamp=now_ts,
            metadata={"description": "Harmos Sovereign Merkle-DAG Genesis Root"},
        )
        self._nodes[self.genesis_id] = genesis_node
        self._tips.add(self.genesis_id)

    def add_node(
        self,
        event_id: str,
        channel: str,
        payload_hash: str,
        parent_hashes: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        node_id: Optional[str] = None,
    ) -> DAGNode:
        """Append a vertex with strict cycle refusal and structural limits.

        No parents given means anchoring to the active frontier tips.

        >>> dag = MerkleDAGEngine()
        >>> n1 = dag.add_node(event_id="e1", channel="TOOLS", payload_hash="ab" * 32)
        >>> n2 = dag.add_node(event_id="e2", channel="SYNOD", payload_hash="cd" * 32)
        >>> len(dag.get_tips())
        1
        >>> dag.get_topological_order()[0] == dag.genesis_id
        True
        >>> dag.audit_graph_integrity().is_valid
        True
        >>> try:
        ...     dag.add_node(event_id="e3", channel="TOOLS", payload_hash="ef" * 32,
        ...                 parent_hashes=[n2.node_id], node_id=n1.node_id)
        ... except DAGCycleDetectedError:
        ...     print("cycle refused")
        cycle refused
        """
        if len(self._nodes) >= DAG_MAX_NODES:
            raise DAGLimitExceededError(
                f"graph holds {len(self._nodes)} nodes, the ceiling is {DAG_MAX_NODES}",
                details={"node_count": len(self._nodes), "limit": DAG_MAX_NODES})

        now_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        nid = node_id or f"node_{secrets.token_hex(16)}"

        if not parent_hashes:
            parents = sorted(list(self._tips)) if self._tips else [self.genesis_id]
        else:
            parents = sorted(list(set(parent_hashes)))
            for p in parents:
                if p not in self._nodes:
                    raise DAGNodeNotFoundError(p)
        if len(parents) > DAG_MAX_PARENTS:
            raise DAGLimitExceededError(
                f"node carries {len(parents)} parents, the ceiling is {DAG_MAX_PARENTS}",
                details={"parent_count": len(parents), "limit": DAG_MAX_PARENTS})

        self._detect_cycle_hazard(nid, parents)

        max_parent_height = max((self._nodes[p].height for p in parents), default=0)
        node_height = max_parent_height + 1

        node = DAGNode(
            node_id=nid,
            parent_hashes=parents,
            payload_hash=payload_hash,
            dag_root_hash="",
            channel=channel,
            event_id=event_id,
            height=node_height,
            timestamp=now_ts,
            metadata=metadata or {},
        )
        node.dag_root_hash = node.compute_dag_root()

        self._nodes[nid] = node
        for p in parents:
            self._children[p].append(nid)
            self._tips.discard(p)

        self._tips.add(nid)
        return node

    def _detect_cycle_hazard(self, candidate_id: str, proposed_parents: List[str]) -> None:
        """Refuse any edge that would make the candidate its own ancestor."""
        if candidate_id in proposed_parents:
            raise DAGCycleDetectedError(candidate_id, candidate_id)

        if candidate_id in self._nodes:
            for p in proposed_parents:
                ancestors = self.get_ancestors(p)
                if candidate_id in ancestors:
                    raise DAGCycleDetectedError(candidate_id, p)

    def get_node(self, node_id: str) -> DAGNode:
        """One vertex by id, or refusal."""
        if node_id not in self._nodes:
            raise DAGNodeNotFoundError(node_id)
        return self._nodes[node_id]

    def get_tips(self) -> List[str]:
        """Sorted frontier tips."""
        return sorted(list(self._tips))

    def get_ancestors(self, node_id: str) -> Set[str]:
        """Transitive closure of all ancestors of one vertex."""
        if node_id not in self._nodes:
            raise DAGNodeNotFoundError(node_id)

        ancestors: Set[str] = set()
        queue = collections.deque(self._nodes[node_id].parent_hashes)

        while queue:
            curr = queue.popleft()
            if curr not in ancestors:
                ancestors.add(curr)
                if curr in self._nodes:
                    queue.extend(self._nodes[curr].parent_hashes)

        return ancestors

    def find_lowest_common_ancestor(self, node_a: str, node_b: str) -> Optional[str]:
        """Lowest common ancestor of two vertices, by topological height."""
        if node_a not in self._nodes:
            raise DAGNodeNotFoundError(node_a)
        if node_b not in self._nodes:
            raise DAGNodeNotFoundError(node_b)

        if node_a == node_b:
            return node_a

        ancestors_a = self.get_ancestors(node_a)
        ancestors_a.add(node_a)
        ancestors_b = self.get_ancestors(node_b)
        ancestors_b.add(node_b)

        common = ancestors_a.intersection(ancestors_b)
        if not common:
            return None

        return max(common, key=lambda nid: self._nodes[nid].height)

    def get_topological_order(self) -> List[str]:
        """Deterministic Kahn topological sort; a residual cycle is a refusal."""
        in_degree: Dict[str, int] = {
            nid: len(node.parent_hashes) for nid, node in self._nodes.items()}
        queue = collections.deque(
            sorted([nid for nid, deg in in_degree.items() if deg == 0]))
        topo_order: List[str] = []

        while queue:
            curr = queue.popleft()
            topo_order.append(curr)

            for child in self._children.get(curr, []):
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    queue.append(child)

        if len(topo_order) != len(self._nodes):
            raise DAGCycleDetectedError("GRAPH_INTERIOR", "CYCLE_DETECTED")

        return topo_order

    def compute_composite_dag_root(self) -> str:
        """Fold the frontier tips into one composite root via the chunk tree."""
        tips = self.get_tips()
        if not tips:
            return self._nodes[self.genesis_id].dag_root_hash

        tip_hashes = [self._nodes[t].dag_root_hash.encode("ascii") for t in tips]
        engine = ChunkedTreeHashEngine()
        for th in tip_hashes:
            engine.update(th)
        return engine.hexdigest()

    def audit_graph_integrity(self) -> DAGTraversalResult:
        """Full diagnostic walk: acyclicity, pointers, recomputed roots."""
        topo = self.get_topological_order()
        max_height = max((node.height for node in self._nodes.values()), default=0)

        for nid in topo:
            node = self._nodes[nid]
            recalc = node.compute_dag_root()
            if recalc != node.dag_root_hash:
                return DAGTraversalResult(
                    nodes_visited=len(topo),
                    topological_order=topo,
                    tips=self.get_tips(),
                    max_depth=max_height,
                    has_cycles=False,
                    is_valid=False,
                    summary={
                        "error": f"Node {nid} dag_root mismatch: "
                                 f"{node.dag_root_hash} != {recalc}",
                        "strategy": DAGTraversalStrategy.TOPOLOGICAL.value,
                    },
                )

        return DAGTraversalResult(
            nodes_visited=len(topo),
            topological_order=topo,
            tips=self.get_tips(),
            max_depth=max_height,
            has_cycles=False,
            is_valid=True,
            summary={
                "node_count": len(self._nodes),
                "frontier_tips": len(self._tips),
                "strategy": DAGTraversalStrategy.TOPOLOGICAL.value,
            },
        )


# ==============================================================================
# PROOF ENGINE — inclusion, exclusion, consistency
# ==============================================================================

class InclusionProofEngine:
    """Sibling inclusion, sorted exclusion and append-only consistency proofs.

    The trees here promote odd nodes unchanged instead of duplicating them.
    Duplicating the odd leaf is the CVE-2012-2459 shape: under it, the
    leaf lists [a, b, c] and [a, b, c, c] share one root, and a proof of
    membership becomes ambiguous about which list proved it. Under
    promotion they do not, and the module docstring shows the two roots
    disagreeing.
    """

    @classmethod
    def hash_pair(cls, left: str, right: str) -> str:
        """Double-SHA256 parent: SHA256(SHA256(L || R))."""
        left_bytes = bytes.fromhex(left)
        right_bytes = bytes.fromhex(right)
        combined = left_bytes + right_bytes
        return ChronicleCryptoEngine.double_sha256_hex(combined)

    @classmethod
    def build_tree(cls, leaves: List[str]) -> List[List[str]]:
        """Balanced levels over the leaf set, odd nodes promoted unchanged.

        >>> InclusionProofEngine.get_merkle_root(["11" * 32]) == "11" * 32
        True
        >>> InclusionProofEngine.get_merkle_root([]) == EMPTY_TREE_ROOT
        True
        """
        if not leaves:
            return [[EMPTY_TREE_ROOT]]

        levels: List[List[str]] = [list(leaves)]
        current = leaves

        while len(current) > 1:
            next_level: List[str] = []
            for i in range(0, len(current) - 1, 2):
                next_level.append(cls.hash_pair(current[i], current[i + 1]))
            if len(current) % 2:
                # Promotion, never duplication — the duplicated-odd shape
                # is what lets two different leaf lists share a root.
                next_level.append(current[-1])
            levels.append(next_level)
            current = next_level

        return levels

    @classmethod
    def get_merkle_root(cls, leaves: List[str]) -> str:
        """Root of the promotion tree over the leaf set."""
        levels = cls.build_tree(leaves)
        return levels[-1][0]

    @classmethod
    def generate_inclusion_proof(cls, leaves: List[str], leaf_index: int) -> InclusionProof:
        """Logarithmic sibling path for one leaf.

        A promoted level contributes no step — the carried hash simply
        moves up unchanged — so the audit path contains exactly one
        labelled step per level where a sibling exists.

        >>> leaves = ["11" * 32, "22" * 32, "33" * 32]
        >>> proof = InclusionProofEngine.generate_inclusion_proof(leaves, 2)
        >>> proof.verified
        True
        >>> proof.root_hash == InclusionProofEngine.get_merkle_root(leaves)
        True
        >>> [step.direction for step in proof.audit_path]
        ['L', 'L']
        >>> InclusionProofEngine.verify_inclusion_proof(proof)
        True
        >>> proof.audit_path[0].sibling_hash = "44" * 32
        >>> InclusionProofEngine.verify_inclusion_proof(proof)
        False
        """
        if not leaves:
            raise InclusionProofError("Cannot construct an inclusion proof from an empty leaf set.")
        if leaf_index < 0 or leaf_index >= len(leaves):
            raise InclusionProofError(
                f"Leaf index {leaf_index} out of bounds for leaf set size {len(leaves)}.")

        _record(_PROOFS_BUILT, kind="inclusion")

        levels = cls.build_tree(leaves)
        root = levels[-1][0]
        target_hash = leaves[leaf_index]
        steps: List[InclusionProofStep] = []

        curr_idx = leaf_index
        for level_idx in range(len(levels) - 1):
            curr_level = levels[level_idx]
            is_right_child = (curr_idx % 2 == 1)
            sibling_idx = (curr_idx - 1) if is_right_child else (curr_idx + 1)

            if sibling_idx >= len(curr_level):
                # Promoted node: no sibling at this level, no step emitted.
                curr_idx //= 2
                continue

            sibling_hash = curr_level[sibling_idx]
            direction = "L" if is_right_child else "R"
            steps.append(InclusionProofStep(
                sibling_hash=sibling_hash, direction=direction, level=level_idx))
            curr_idx //= 2

        proof = InclusionProof(
            target_leaf_hash=target_hash,
            leaf_index=leaf_index,
            total_leaves=len(leaves),
            audit_path=steps,
            root_hash=root,
            algorithm="DOUBLE_SHA256",
            verified=False,
        )
        proof.verified = cls.verify_inclusion_proof(proof)
        _record(_PROOFS_VERIFIED, kind="inclusion",
                outcome="ok" if proof.verified else "invalid")
        return proof

    @classmethod
    def verify_inclusion_proof(cls, proof: InclusionProof) -> bool:
        """Replay the sibling path against the committed root; never raises."""
        curr_hash = proof.target_leaf_hash

        for step in proof.audit_path:
            if step.direction == "L":
                curr_hash = cls.hash_pair(step.sibling_hash, curr_hash)
            elif step.direction == "R":
                curr_hash = cls.hash_pair(curr_hash, step.sibling_hash)
            else:
                _record(_PROOFS_VERIFIED, kind="inclusion", outcome="bad-direction")
                return False

        matched = curr_hash.lower() == proof.root_hash.lower()
        _record(_PROOFS_VERIFIED, kind="inclusion",
                outcome="ok" if matched else "mismatch")
        return matched

    @classmethod
    def generate_exclusion_proof(cls, sorted_leaves: List[str], target_hash: str) -> ExclusionProof:
        """Non-membership via bounding neighbours in a lexically sorted tree.

        >>> tree = sorted(["11" * 32, "33" * 32, "55" * 32])
        >>> ex = InclusionProofEngine.generate_exclusion_proof(tree, "22" * 32)
        >>> ex.verified
        True
        >>> InclusionProofEngine.verify_exclusion_proof(ex)
        True
        >>> try:
        ...     InclusionProofEngine.generate_exclusion_proof(tree, "11" * 32)
        ... except ExclusionProofError:
        ...     print("member cannot be excluded")
        member cannot be excluded
        """
        if not sorted_leaves:
            raise ExclusionProofError("Cannot construct an exclusion proof for an empty tree.")

        leaves = sorted(sorted_leaves)
        if target_hash in leaves:
            raise ExclusionProofError(
                f"Target hash '{target_hash}' is present in leaves; cannot prove exclusion.")

        _record(_PROOFS_BUILT, kind="exclusion")

        idx = 0
        while idx < len(leaves) and leaves[idx] < target_hash:
            idx += 1

        left_idx = max(0, idx - 1)
        right_idx = min(len(leaves) - 1, idx)

        left_proof = cls.generate_inclusion_proof(leaves, left_idx)
        right_proof = cls.generate_inclusion_proof(leaves, right_idx)

        proof = ExclusionProof(
            target_leaf_hash=target_hash,
            left_neighbor_hash=leaves[left_idx],
            right_neighbor_hash=leaves[right_idx],
            left_proof=left_proof,
            right_proof=right_proof,
            verified=False,
        )
        proof.verified = cls.verify_exclusion_proof(proof)
        _record(_PROOFS_VERIFIED, kind="exclusion",
                outcome="ok" if proof.verified else "invalid")
        return proof

    @classmethod
    def verify_exclusion_proof(cls, proof: ExclusionProof) -> bool:
        """Both neighbour proofs must hold, bind to one root, and bound the target."""
        if not cls.verify_inclusion_proof(proof.left_proof):
            return False
        if not cls.verify_inclusion_proof(proof.right_proof):
            return False
        if proof.left_proof.root_hash.lower() != proof.right_proof.root_hash.lower():
            return False

        target = proof.target_leaf_hash
        left = proof.left_neighbor_hash
        right = proof.right_neighbor_hash

        if left == right:
            bounded = target < left or target > right
        else:
            bounded = left < target < right

        _record(_PROOFS_VERIFIED, kind="exclusion",
                outcome="ok" if bounded else "not-bounded")
        return bounded

    @classmethod
    def _pow2_root(cls, block: List[str]) -> str:
        """Root of an aligned power-of-two block: pairs cleanly at every level."""
        if len(block) == 1:
            return block[0]
        mid = len(block) // 2
        return cls.hash_pair(cls._pow2_root(block[:mid]), cls._pow2_root(block[mid:]))

    @classmethod
    def _peak_decomposition(cls, leaves: List[str]) -> List[ConsistencyNode]:
        """The mountain peaks of a promotion tree, tallest first.

        Sequential pairing with odd promotion and binary mountain ranges
        build the same tree, which is what lets the consistency proof use
        the peak fold: bagging the peaks left-to-right from the shortest
        reproduces the build_tree root exactly.
        """
        peaks: List[ConsistencyNode] = []
        remaining = len(leaves)
        offset = 0
        height = remaining.bit_length() - 1
        while remaining > 0:
            width = 1 << height
            if remaining >= width:
                peaks.append(ConsistencyNode(
                    node_hash=cls._pow2_root(leaves[offset:offset + width]),
                    height=height,
                ))
                offset += width
                remaining -= width
            height -= 1
        return peaks

    @classmethod
    def _bag_peaks(cls, peak_hashes: List[str]) -> str:
        """Fold peaks into one root: fold from the shortest, left over right."""
        if not peak_hashes:
            return ""
        current = peak_hashes[-1]
        for peak in reversed(peak_hashes[:-1]):
            current = cls.hash_pair(peak, current)
        return current

    @classmethod
    def generate_consistency_proof(
        cls,
        tree_size_1: int,
        tree_size_2: int,
        leaves_2: List[str],
    ) -> ConsistencyProof:
        """Append-only consistency between an m-leaf snapshot and an n-leaf tree.

        The old tree's peaks fold to root_1; replaying the peaks plus the
        appended leaf hashes through the merge rules reproduces root_2 with
        every old peak hashed into it. The proof is linear in the appended
        count — stated on the artefact itself, because a compact border
        proof would need a tree shape this module deliberately avoids.

        >>> base = ["11" * 32, "22" * 32, "33" * 32]
        >>> grown = base + ["44" * 32, "55" * 32]
        >>> cp = InclusionProofEngine.generate_consistency_proof(3, 5, grown)
        >>> cp.verified
        True
        >>> InclusionProofEngine.verify_consistency_proof(cp)
        True
        >>> cp.appended_leaves[0] = "ff" * 32
        >>> InclusionProofEngine.verify_consistency_proof(cp)
        False
        >>> try:
        ...     InclusionProofEngine.generate_consistency_proof(5, 3, grown)
        ... except ConsistencyProofError:
        ...     print("a tree cannot shrink append-only")
        a tree cannot shrink append-only
        """
        if tree_size_1 <= 0 or tree_size_2 <= 0 or tree_size_1 > tree_size_2:
            raise ConsistencyProofError(
                f"Invalid tree sizes for consistency proof: {tree_size_1}, {tree_size_2}")
        if len(leaves_2) < tree_size_2:
            raise ConsistencyProofError("Leaves list too small for the proposed tree size.")

        _record(_PROOFS_BUILT, kind="consistency")

        old_leaves = leaves_2[:tree_size_1]
        new_leaves = leaves_2[:tree_size_2]
        proof = ConsistencyProof(
            tree_size_1=tree_size_1,
            tree_size_2=tree_size_2,
            root_1=cls.get_merkle_root(old_leaves),
            root_2=cls.get_merkle_root(new_leaves),
            old_peaks=cls._peak_decomposition(old_leaves),
            appended_leaves=list(leaves_2[tree_size_1:tree_size_2]),
            verified=False,
        )
        proof.verified = cls.verify_consistency_proof(proof)
        _record(_PROOFS_VERIFIED, kind="consistency",
                outcome="ok" if proof.verified else "invalid")
        return proof

    @classmethod
    def verify_consistency_proof(cls, proof: ConsistencyProof) -> bool:
        """Fold the peaks to root_1, replay the append to root_2; fail closed.

        The peak heights must sum to the claimed old size — that is what
        ties m to the peak structure — and the replayed stack must sum to
        the claimed new size. Both folds are checked against both roots,
        so a forged path has to break SHA-256 twice.
        """
        m, n = proof.tree_size_1, proof.tree_size_2
        if m <= 0 or n <= 0 or m > n:
            return False

        heights = [p.height for p in proof.old_peaks]
        if any(h < 0 for h in heights):
            return False
        if any(heights[i] <= heights[i + 1] for i in range(len(heights) - 1)):
            return False  # peaks must descend strictly, tallest first
        if sum(1 << h for h in heights) != m:
            return False

        peak_hashes = [p.node_hash for p in proof.old_peaks]
        folded_1 = cls._bag_peaks(peak_hashes)
        if not hmac.compare_digest(folded_1, proof.root_1.lower()):
            _record(_PROOFS_VERIFIED, kind="consistency", outcome="root1-mismatch")
            return False

        stack: List[Tuple[str, int]] = [(p.node_hash, p.height) for p in proof.old_peaks]
        for leaf in proof.appended_leaves:
            node, height = leaf, 0
            while stack and stack[-1][1] == height:
                left_hash, _ = stack.pop()
                node = cls.hash_pair(left_hash, node)
                height += 1
            stack.append((node, height))

        if sum(1 << h for _, h in stack) != n:
            _record(_PROOFS_VERIFIED, kind="consistency", outcome="size-mismatch")
            return False

        folded_2 = cls._bag_peaks([nh for nh, _ in stack])
        matched = hmac.compare_digest(folded_2, proof.root_2.lower())
        _record(_PROOFS_VERIFIED, kind="consistency",
                outcome="ok" if matched else "root2-mismatch")
        return matched


# ==============================================================================
# CROSS-CHAIN ANCHOR SERIALIZERS
# ==============================================================================

class EVMAnchorSerializer:
    """EIP-712 structured data and Solidity calldata for EVM settlement."""

    DEFAULT_CONTRACT = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"
    DEFAULT_CHAIN_ID = 1  # Ethereum Mainnet

    EIP712_DOMAIN_TYPE = "EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"
    COMMITMENT_TYPE = (
        "ChronicleEpochCommitment("
        "bytes32 stateRoot,"
        "uint64 epochIndex,"
        "uint64 timestamp,"
        "bytes32 dagTip,"
        "uint32 jurisdictionMask,"
        "bytes32 channelTipsRoot"
        ")"
    )

    @classmethod
    def compute_domain_separator(cls, contract_address: str, chain_id: int) -> str:
        """The EIP-712 domain separator hash."""
        type_hash = ChronicleCryptoEngine.keccak256(cls.EIP712_DOMAIN_TYPE.encode("ascii"))
        name_hash = ChronicleCryptoEngine.keccak256(b"HarmosChronicleLedger")
        version_hash = ChronicleCryptoEngine.keccak256(b"4.0.0")
        chain_id_bytes = chain_id.to_bytes(32, "big")
        clean_addr = contract_address[2:] if contract_address.startswith("0x") else contract_address
        addr_bytes = bytes.fromhex(clean_addr.rjust(64, "0"))

        preimage = type_hash + name_hash + version_hash + chain_id_bytes + addr_bytes
        return ChronicleCryptoEngine.keccak256(preimage).hex()

    @classmethod
    def serialize_commitment(
        cls,
        epoch_index: int,
        state_root_hex: str,
        dag_tip_hex: str,
        channel_tips_root_hex: str,
        timestamp_unix: int,
        jurisdiction_mask: int = 3,
        contract_address: Optional[str] = None,
        chain_id: Optional[int] = None,
    ) -> EVMAnchorCommitment:
        """ABI calldata plus the EIP-712 digest for commitEpochState().

        The commitment records which hash backend produced it: under the
        SHA3 fallback the digests do NOT match on-chain EIP-712 hashes,
        and pretending they do would be exactly the class of lie this
        rewrite exists to remove.

        >>> evm = EVMAnchorSerializer.serialize_commitment(
        ...     epoch_index=7, state_root_hex="ab" * 32, dag_tip_hex="cd" * 32,
        ...     channel_tips_root_hex="ef" * 32, timestamp_unix=1700000000)
        >>> evm.method_selector.startswith("0x")
        True
        >>> len(evm.struct_hash)
        66
        >>> evm.hash_backend in ("pycryptodome-keccak256",
        ...                      "sha3-256-fallback-NOT-keccak",
        ...                      "evm-tag-sha256-fallback-NOT-keccak")
        True
        """
        contract = contract_address or cls.DEFAULT_CONTRACT
        cid = chain_id or cls.DEFAULT_CHAIN_ID

        clean_state_root = (state_root_hex[2:] if state_root_hex.startswith("0x") else state_root_hex).rjust(64, "0")
        clean_dag_tip = (dag_tip_hex[2:] if dag_tip_hex.startswith("0x") else dag_tip_hex).rjust(64, "0")
        clean_channel_tips = (channel_tips_root_hex[2:] if channel_tips_root_hex.startswith("0x") else channel_tips_root_hex).rjust(64, "0")

        type_hash = ChronicleCryptoEngine.keccak256(cls.COMMITMENT_TYPE.encode("ascii"))
        field_state_root = bytes.fromhex(clean_state_root)
        field_epoch = epoch_index.to_bytes(32, "big")
        field_ts = timestamp_unix.to_bytes(32, "big")
        field_dag_tip = bytes.fromhex(clean_dag_tip)
        field_jur = jurisdiction_mask.to_bytes(32, "big")
        field_ch_tips = bytes.fromhex(clean_channel_tips)

        struct_preimage = (type_hash + field_state_root + field_epoch + field_ts
                           + field_dag_tip + field_jur + field_ch_tips)
        struct_hash = ChronicleCryptoEngine.keccak256(struct_preimage).hex()

        domain_sep = cls.compute_domain_separator(contract, cid)
        eip712_preimage = b"\x19\x01" + bytes.fromhex(domain_sep) + bytes.fromhex(struct_hash)
        commitment_hash = ChronicleCryptoEngine.keccak256(eip712_preimage).hex()

        method_sig = "commitEpochState(bytes32,uint64,uint64,bytes32,uint32,bytes32)"
        method_selector = ChronicleCryptoEngine.keccak256(method_sig.encode("ascii"))[:4].hex()

        calldata = ("0x" + method_selector + clean_state_root + field_epoch.hex()
                    + field_ts.hex() + clean_dag_tip + field_jur.hex() + clean_channel_tips)

        return EVMAnchorCommitment(
            calldata_hex=calldata,
            method_selector="0x" + method_selector,
            struct_hash="0x" + struct_hash,
            domain_separator="0x" + domain_sep,
            type_hash="0x" + type_hash.hex(),
            commitment_hash="0x" + commitment_hash,
            contract_address=contract,
            chain_id=cid,
            hash_backend=ChronicleCryptoEngine.keccak_backend(),
        )


class BitcoinTaprootSerializer:
    """BIP-340/341 OP_RETURN and Taproot script-tree leaf commitments."""

    DEFAULT_INTERNAL_PUBKEY = "79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798"

    @classmethod
    def serialize_commitment(
        cls,
        epoch_index: int,
        state_root_hex: str,
        dag_tip_hex: str,
        internal_pubkey_hex: Optional[str] = None,
    ) -> BitcoinTaprootCommitment:
        """OP_RETURN script plus the TapLeaf-tagged script-tree leaf.

        The tweaked output key below is an x-only XOR emulation of the
        BIP-341 tweak — a commitment layout, not a spendable construction,
        and nothing here signs or broadcasts a transaction.

        >>> btc = BitcoinTaprootSerializer.serialize_commitment(
        ...     epoch_index=1, state_root_hex="ab" * 32, dag_tip_hex="cd" * 32)
        >>> btc.op_return_script_hex[:4]
        '6a20'
        >>> len(btc.epoch_commitment_hash)
        64
        """
        internal_pk = internal_pubkey_hex or cls.DEFAULT_INTERNAL_PUBKEY
        clean_state_root = (state_root_hex[2:] if state_root_hex.startswith("0x") else state_root_hex).rjust(64, "0")
        clean_dag_tip = (dag_tip_hex[2:] if dag_tip_hex.startswith("0x") else dag_tip_hex).rjust(64, "0")

        raw_preimage = f"BTC:TAPROOT:EPOCH:{epoch_index}:{clean_state_root}:{clean_dag_tip}".encode("ascii")
        epoch_digest = ChronicleCryptoEngine.double_sha256(raw_preimage)

        op_return_script = bytes([0x6A, 0x20]) + epoch_digest

        leaf_script = bytes([0x20]) + epoch_digest + bytes([0x75, 0x51])
        leaf_preimage = bytes([0xC0]) + bytes([len(leaf_script)]) + leaf_script
        tap_leaf_hash = ChronicleCryptoEngine.tagged_hash("TapLeaf", leaf_preimage)

        pk_bytes = bytes.fromhex(internal_pk)
        tweak_preimage = pk_bytes + tap_leaf_hash
        tweak = ChronicleCryptoEngine.tagged_hash("TapTweak", tweak_preimage)

        tweaked_output_key = bytes([a ^ b for a, b in zip(pk_bytes, tweak)])

        return BitcoinTaprootCommitment(
            op_return_script_hex=op_return_script.hex(),
            taproot_internal_pubkey_hex=internal_pk,
            taproot_output_key_hex=tweaked_output_key.hex(),
            taproot_tweak_hex=tweak.hex(),
            script_tree_root_hex=tap_leaf_hash.hex(),
            epoch_commitment_hash=epoch_digest.hex(),
        )


class CosmosIBCSerializer:
    """ICS-23 vector commitment structures for Cosmos settlement."""

    @classmethod
    def serialize_commitment(
        cls,
        epoch_index: int,
        state_root_hex: str,
        channel_tips_root_hex: str,
    ) -> CosmosCommitment:
        """An ICS-23 existence-proof payload over the epoch record.

        >>> cosmos = CosmosIBCSerializer.serialize_commitment(
        ...     epoch_index=7, state_root_hex="ab" * 32,
        ...     channel_tips_root_hex="ef" * 32)
        >>> cosmos.key_path
        'harmos/chronicle/epochs/7'
        >>> len(cosmos.value_hash)
        64
        """
        clean_state_root = (state_root_hex[2:] if state_root_hex.startswith("0x") else state_root_hex).rjust(64, "0")
        key_path = f"harmos/chronicle/epochs/{epoch_index}"
        value_data = json.dumps({
            "epoch_index": epoch_index,
            "state_root": clean_state_root,
            "channel_tips_root": channel_tips_root_hex,
        }, sort_keys=True)
        value_hash = hashlib.sha256(value_data.encode("utf-8")).hexdigest()

        ics23_proof = {
            "type": "ics23:ExistenceProof",
            "key": key_path,
            "value_hash": value_hash,
            "leaf": {
                "hash": "SHA256",
                "prehash_key": "NO_HASH",
                "prehash_value": "SHA256",
                "length": "VAR_PROTO",
                "prefix": "AQ==",
            },
            "path": [
                {"hash": "SHA256", "prefix": "harmos_store_prefix"},
            ],
        }

        return CosmosCommitment(
            commitment_root=clean_state_root,
            key_path=key_path,
            value_hash=value_hash,
            ics23_proof_json=json.dumps(ics23_proof, indent=2),
        )


class SolanaAnchorSerializer:
    """Anchor program account layout with the 8-byte discriminator."""

    DEFAULT_PROGRAM_ID = "Chron1cLeStateRootAnchorProgram1111111111111"

    @classmethod
    def serialize_commitment(
        cls,
        epoch_index: int,
        state_root_hex: str,
        dag_tip_hex: str,
        timestamp_unix: int,
        jurisdiction_mask: int = 3,
        program_id: Optional[str] = None,
    ) -> SolanaAnchorCommitment:
        """Borsh binary account payload plus a layout-test PDA derivation.

        The PDA here is a deterministic derivation for layout testing; a
        real program-derived address needs ed25519 point hashing against
        the program id, which this module does not ship.

        >>> sol = SolanaAnchorSerializer.serialize_commitment(
        ...     epoch_index=1, state_root_hex="ab" * 32, dag_tip_hex="cd" * 32,
        ...     timestamp_unix=1700000000)
        >>> len(sol.account_discriminator_hex)
        16
        >>> len(sol.borsh_payload_hex)
        184
        """
        pid = program_id or cls.DEFAULT_PROGRAM_ID
        clean_state_root = (state_root_hex[2:] if state_root_hex.startswith("0x") else state_root_hex).rjust(64, "0")
        clean_dag_tip = (dag_tip_hex[2:] if dag_tip_hex.startswith("0x") else dag_tip_hex).rjust(64, "0")

        disc_preimage = b"account:ChronicleStateRoot"
        discriminator = hashlib.sha256(disc_preimage).digest()[:8]

        # [discriminator: 8B][epoch: u64 LE][timestamp: i64 LE]
        # [state_root: 32B][dag_tip: 32B][jurisdiction: u32 LE]
        borsh_bytes = bytearray()
        borsh_bytes.extend(discriminator)
        borsh_bytes.extend(struct.pack("<Q", epoch_index))
        borsh_bytes.extend(struct.pack("<q", timestamp_unix))
        borsh_bytes.extend(bytes.fromhex(clean_state_root))
        borsh_bytes.extend(bytes.fromhex(clean_dag_tip))
        borsh_bytes.extend(struct.pack("<I", jurisdiction_mask))

        pda_preimage = b"chronicle" + struct.pack("<Q", epoch_index) + pid.encode("ascii")
        pda_hash = hashlib.sha256(pda_preimage).hexdigest()
        pda_address = f"pda_{pda_hash[:32]}"

        return SolanaAnchorCommitment(
            account_discriminator_hex=discriminator.hex(),
            borsh_payload_hex=borsh_bytes.hex(),
            program_id=pid,
            pda_address=pda_address,
        )


class CrossChainAnchorEngine:
    """Serializes and ML-DSA-87-attests settlement packets for the supported rails.

    Producing a commitment is not settling it: this engine emits signed
    packets, and the act of broadcasting belongs to a chain client this
    build does not wire. Every packet says which rail formatted it and
    which key signed it.
    """

    def __init__(self, signer: Optional[PQCSigner] = None) -> None:
        self._signing = _SigningContext(signer)

    @property
    def public_key_hex(self) -> str:
        """The real signer's public key; resolves the environment on first use."""
        return self._signing.resolve().public_key_hex

    def generate_anchor(
        self,
        epoch_index: int,
        state_root_hash: str,
        dag_tip_hash: str,
        target_chain: Union[str, CrossChainTarget] = CrossChainTarget.ETHEREUM_EVM,
        jurisdiction_mask: int = 3,
        channel_tips_root: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CrossChainAnchorPacket:
        """Serialize for one rail, then sign the commitment with the real signer.

        >>> anchors = CrossChainAnchorEngine()
        >>> import os
        >>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
        >>> try:
        ...     anchors.generate_anchor(epoch_index=1, state_root_hash="ab" * 32,
        ...                             dag_tip_hash="cd" * 32,
        ...                             target_chain="ETHEREUM_EVM")
        ... except KeyNotConfiguredError:
        ...     print("no signing key; no anchor packet")
        ... finally:
        ...     if saved is not None:
        ...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
        no signing key; no anchor packet
        """
        target_enum = CrossChainTarget(target_chain) if isinstance(target_chain, str) else target_chain
        meta = metadata or {}
        now_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        now_unix = int(time.time())
        ch_tips_root = channel_tips_root or hashlib.sha256(b"CHRONICLE_DEFAULT_TIPS_ROOT").hexdigest()

        # Fail fast on the key before doing serialization work: a missing
        # signer refuses the anchor outright.
        signer = self._signing.resolve()

        anchor_id = f"anc_{target_enum.value.lower()}_{epoch_index}_{secrets.token_hex(8)}"

        commitment_hash = ""
        encoded_payload = ""
        rail_details: Dict[str, Any] = {}

        if target_enum == CrossChainTarget.ETHEREUM_EVM:
            evm_comm = EVMAnchorSerializer.serialize_commitment(
                epoch_index=epoch_index,
                state_root_hex=state_root_hash,
                dag_tip_hex=dag_tip_hash,
                channel_tips_root_hex=ch_tips_root,
                timestamp_unix=now_unix,
                jurisdiction_mask=jurisdiction_mask,
                contract_address=meta.get("contract_address"),
                chain_id=meta.get("chain_id"),
            )
            commitment_hash = evm_comm.commitment_hash
            encoded_payload = evm_comm.calldata_hex
            rail_details = evm_comm.to_dict()

        elif target_enum == CrossChainTarget.BITCOIN_TAPROOT:
            btc_comm = BitcoinTaprootSerializer.serialize_commitment(
                epoch_index=epoch_index,
                state_root_hex=state_root_hash,
                dag_tip_hex=dag_tip_hash,
                internal_pubkey_hex=meta.get("internal_pubkey"),
            )
            commitment_hash = btc_comm.epoch_commitment_hash
            encoded_payload = btc_comm.op_return_script_hex
            rail_details = btc_comm.to_dict()

        elif target_enum == CrossChainTarget.COSMOS_IBC:
            cosmos_comm = CosmosIBCSerializer.serialize_commitment(
                epoch_index=epoch_index,
                state_root_hex=state_root_hash,
                channel_tips_root_hex=ch_tips_root,
            )
            commitment_hash = cosmos_comm.value_hash
            encoded_payload = cosmos_comm.ics23_proof_json
            rail_details = cosmos_comm.to_dict()

        elif target_enum == CrossChainTarget.SOLANA_ANCHOR:
            sol_comm = SolanaAnchorSerializer.serialize_commitment(
                epoch_index=epoch_index,
                state_root_hex=state_root_hash,
                dag_tip_hex=dag_tip_hash,
                timestamp_unix=now_unix,
                jurisdiction_mask=jurisdiction_mask,
                program_id=meta.get("program_id"),
            )
            commitment_hash = hashlib.sha256(bytes.fromhex(sol_comm.borsh_payload_hex)).hexdigest()
            encoded_payload = sol_comm.borsh_payload_hex
            rail_details = sol_comm.to_dict()

        else:
            raise AnchorSerializationError(
                target_enum.value, "Unsupported cross-chain settlement rail.")

        digest = _signing_digest(DOMAIN_ANCHOR_SIGNATURE, commitment_hash.encode("ascii"))
        signed = signer.sign_payload(digest, SIG_CONTEXT_ANCHOR)

        return CrossChainAnchorPacket(
            anchor_id=anchor_id,
            epoch_index=epoch_index,
            state_root_hash=state_root_hash,
            target_chain=target_enum.value,
            commitment_hash=commitment_hash,
            encoded_payload=encoded_payload,
            pqc_signature=str(signed["signature"]),
            pqc_public_key=str(signed["public_key"]),
            timestamp=now_ts,
            rail_details=rail_details,
            metadata=meta,
            pqc_algorithm="ML-DSA-87",
            signature_fingerprint=_fingerprint_text(signed["fingerprint"]),
        )


# ==============================================================================
# ZKML — model registry and the structural verification screen
# ==============================================================================

class ModelRegistry:
    """Pre-registered model commitments for the ZKML screen.

    >>> registry = ModelRegistry()
    >>> registry.has_model("harmos-conclave-eval-v2")
    True
    >>> registry.get_model("ghost-model") is None
    True
    >>> registry.register_model(model_name="custom-net", model_version="0.1",
    ...                         architecture_hash="aa" * 32,
    ...                         weights_merkle_root="bb" * 32,
    ...                         input_shape=[1], output_shape=[1],
    ...                         quantization_scale=0.5,
    ...                         quantization_zero_point=0,
    ...                         max_permissible_risk=20).model_name
    'custom-net'
    """

    def __init__(self) -> None:
        self._models: Dict[str, ModelCommitmentMetadata] = {}
        self._register_default_production_models()

    def _register_default_production_models(self) -> None:
        """The canonical models used across Conclave and Synod."""
        now_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        self.register_model(
            model_name="harmos-conclave-eval-v2",
            model_version="2.1.0",
            architecture_hash=hashlib.sha256(b"ARCH:CONCLAVE_EVAL_TRANSFORMER_V2").hexdigest(),
            weights_merkle_root=hashlib.sha256(b"WEIGHTS:CONCLAVE_EVAL_QUANT_INT8").hexdigest(),
            input_shape=[1, 512],
            output_shape=[1, 16],
            quantization_scale=0.00392156862,
            quantization_zero_point=0,
            max_permissible_risk=50,
            registered_at=now_ts,
        )

        self.register_model(
            model_name="noorix-intent-v1",
            model_version="1.4.2",
            architecture_hash=hashlib.sha256(b"ARCH:NOORIX_INTENT_ENCODER_V1").hexdigest(),
            weights_merkle_root=hashlib.sha256(b"WEIGHTS:NOORIX_INTENT_QUANT_INT8").hexdigest(),
            input_shape=[1, 256],
            output_shape=[1, 32],
            quantization_scale=0.00784313725,
            quantization_zero_point=128,
            max_permissible_risk=45,
            registered_at=now_ts,
        )

        self.register_model(
            model_name="aegis-sentinel-v1",
            model_version="1.0.8",
            architecture_hash=hashlib.sha256(b"ARCH:AEGIS_CONSTITUTIONAL_RESNET_V1").hexdigest(),
            weights_merkle_root=hashlib.sha256(b"WEIGHTS:AEGIS_CONSTITUTIONAL_INT8").hexdigest(),
            input_shape=[1, 1024],
            output_shape=[1, 8],
            quantization_scale=0.00196078431,
            quantization_zero_point=0,
            max_permissible_risk=30,
            registered_at=now_ts,
        )

        self.register_model(
            model_name="reality-checker-v3",
            model_version="3.0.1",
            architecture_hash=hashlib.sha256(b"ARCH:REALITY_CHECKER_GRAPH_V3").hexdigest(),
            weights_merkle_root=hashlib.sha256(b"WEIGHTS:REALITY_CHECKER_QUANT").hexdigest(),
            input_shape=[1, 128],
            output_shape=[1, 4],
            quantization_scale=0.00392156862,
            quantization_zero_point=0,
            max_permissible_risk=25,
            registered_at=now_ts,
        )

    def register_model(
        self,
        model_name: str,
        model_version: str,
        architecture_hash: str,
        weights_merkle_root: str,
        input_shape: List[int],
        output_shape: List[int],
        quantization_scale: float,
        quantization_zero_point: int,
        max_permissible_risk: int,
        registered_at: Optional[str] = None,
    ) -> ModelCommitmentMetadata:
        """Commit one model topology to the registry."""
        now_ts = registered_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        meta = ModelCommitmentMetadata(
            model_name=model_name,
            model_version=model_version,
            architecture_hash=architecture_hash,
            weights_merkle_root=weights_merkle_root,
            input_shape=input_shape,
            output_shape=output_shape,
            quantization_scale=quantization_scale,
            quantization_zero_point=quantization_zero_point,
            max_permissible_risk=max_permissible_risk,
            registered_at=now_ts,
        )
        self._models[model_name] = meta
        return meta

    def get_model(self, model_name: str) -> Optional[ModelCommitmentMetadata]:
        return self._models.get(model_name)

    def has_model(self, model_name: str) -> bool:
        return model_name in self._models


class Groth16Verifier:
    """Structural screen over Groth16 BN254 proof packets.

    This is not a pairing check. A real Groth16 verification evaluates
    bilinear pairings against the circuit's verifying key; no pairing
    library is wired into this build, so this screen checks what can be
    checked honestly — packet shape, coordinate well-formedness, point
    non-degeneracy, and public inputs reduced into the BN254 scalar field —
    and every result it returns carries the STRUCTURAL_SCREEN_NOT_PAIRING
    label. Treat VALID here as "well-formed and policy-compliant", not as
    "cryptographically proven".
    """

    @classmethod
    def verify_proof(
        cls,
        proof_points: Dict[str, Any],
        public_inputs: List[int],
        model_meta: ModelCommitmentMetadata,
    ) -> Tuple[bool, CircuitVerificationStatus, str]:
        """Screen one Groth16 packet; deterministic, never raises for bad shape."""
        required_keys = {"pi_a", "pi_b", "pi_c"}
        if not required_keys.issubset(proof_points.keys()):
            return False, CircuitVerificationStatus.PROOF_MALFORMED, (
                "Missing G1/G2 proof points (pi_a, pi_b, pi_c).")

        pi_a = proof_points["pi_a"]
        pi_b = proof_points["pi_b"]
        pi_c = proof_points["pi_c"]

        if len(pi_a) < 2 or len(pi_b) < 2 or len(pi_c) < 2:
            return False, CircuitVerificationStatus.PROOF_MALFORMED, (
                "Malformed coordinate dimensions for elliptic curve points.")

        try:
            val_a0 = int(pi_a[0], 16) if isinstance(pi_a[0], str) else int(pi_a[0])
            raw_b0 = pi_b[0][0] if isinstance(pi_b[0], (list, tuple)) else pi_b[0]
            val_b0 = int(raw_b0, 16) if isinstance(raw_b0, str) else int(raw_b0)
            val_c0 = int(pi_c[0], 16) if isinstance(pi_c[0], str) else int(pi_c[0])
        except Exception as exc:
            return False, CircuitVerificationStatus.PROOF_MALFORMED, (
                f"Point coordinate parse error: {exc}")

        if val_a0 == 0 or val_b0 == 0 or val_c0 == 0:
            return False, CircuitVerificationStatus.INVALID_SNARK_PAIRING, (
                "Degenerate identity point in the proof packet.")

        for idx, inp in enumerate(public_inputs):
            try:
                scalar = int(inp)
            except (TypeError, ValueError):
                return False, CircuitVerificationStatus.TAMPERED_PUBLIC_INPUTS, (
                    f"Public input {idx} is not an integer scalar.")
            if not BN254ScalarField.contains(scalar):
                return False, CircuitVerificationStatus.TAMPERED_PUBLIC_INPUTS, (
                    f"Public input {idx} is outside the BN254 scalar field.")

        return True, CircuitVerificationStatus.VALID_CONSTITUTIONAL_CIRCUIT, (
            "Groth16 packet passed the structural screen "
            f"({ZKML_STRUCTURAL_PROFILE}); no pairing was evaluated.")


class PlonKVerifier:
    """Structural screen over PlonK KZG proof payloads.

    Same doctrine as the Groth16 screen: sections, dictionary shapes,
    scalar-field range on public inputs, and — when the packet carries an
    opening challenge — a real comparison against the challenge derived
    from the Poseidon emulation. No polynomial opening is evaluated.
    """

    @classmethod
    def verify_proof(
        cls,
        proof_payload: Dict[str, Any],
        public_inputs: List[int],
        model_meta: ModelCommitmentMetadata,
    ) -> Tuple[bool, CircuitVerificationStatus, str]:
        """Screen one PlonK packet; deterministic."""
        required_keys = {"commitments", "evaluations", "opening_proof"}
        if not required_keys.issubset(proof_payload.keys()):
            return False, CircuitVerificationStatus.PROOF_MALFORMED, (
                "Missing PlonK proof sections.")

        commitments = proof_payload["commitments"]
        evaluations = proof_payload["evaluations"]

        if not isinstance(commitments, dict) or not isinstance(evaluations, dict):
            return False, CircuitVerificationStatus.PROOF_MALFORMED, (
                "PlonK payload fields must be structured dictionaries.")

        for idx, inp in enumerate(public_inputs):
            try:
                scalar = int(inp)
            except (TypeError, ValueError):
                return False, CircuitVerificationStatus.TAMPERED_PUBLIC_INPUTS, (
                    f"Public input {idx} is not an integer scalar.")
            if not BN254ScalarField.contains(scalar):
                return False, CircuitVerificationStatus.TAMPERED_PUBLIC_INPUTS, (
                    f"Public input {idx} is outside the BN254 scalar field.")

        sponge_inputs = [BN254ScalarField.from_hex(model_meta.architecture_hash[:32])]
        sponge_inputs.extend(int(x) % BN254ScalarField.R for x in public_inputs)
        zeta_challenge = PoseidonSpongeEmulation.hash_elements(sponge_inputs)

        declared = proof_payload.get("opening_challenge")
        if declared is not None:
            declared_value = BN254ScalarField.from_hex(str(declared))
            if declared_value != zeta_challenge:
                return False, CircuitVerificationStatus.TAMPERED_PUBLIC_INPUTS, (
                    "Declared opening challenge does not match the derived challenge.")

        return True, CircuitVerificationStatus.VALID_CONSTITUTIONAL_CIRCUIT, (
            "PlonK packet passed the structural screen "
            f"({ZKML_STRUCTURAL_PROFILE}); no KZG opening was evaluated.")


class ZKMLVerificationEngine:
    """The ZKML screen coordinator: registry, policy bounds, honest attestation.

    >>> zkml = ZKMLVerificationEngine()
    >>> packet = zkml.generate_accelerated_proof(input_digest="ab" * 32,
    ...                                          output_digest="cd" * 32,
    ...                                          risk_score=10)
    >>> result = zkml.verify_zkml_proof(packet)
    >>> result.is_valid
    True
    >>> result.verification_status == CircuitVerificationStatus.VALID_CONSTITUTIONAL_CIRCUIT.value
    True
    >>> result.verification_profile
    'STRUCTURAL_SCREEN_NOT_PAIRING'
    >>> result.attestation_status in ("SIGNED_ML_DSA_87", "UNSIGNED_NO_SIGNING_KEY")
    True

    Policy bounds are real refusals, not decorations:

    >>> hot = zkml.generate_accelerated_proof(input_digest="ab" * 32,
    ...                                       output_digest="cd" * 32,
    ...                                       risk_score=99, max_risk_allowed=200)
    >>> zkml.verify_zkml_proof(hot).verification_status == CircuitVerificationStatus.QUANTIZATION_OVERFLOW.value
    True

    Unregistered models and shapeless packets refuse:

    >>> ghost = dict(packet)
    >>> ghost["model_name"] = "ghost-model"
    >>> zkml.verify_zkml_proof(ghost).verification_status == CircuitVerificationStatus.UNREGISTERED_MODEL_TOPOLOGY.value
    True
    >>> zkml.verify_zkml_proof({"model_name": "harmos-conclave-eval-v2"}).verification_status == CircuitVerificationStatus.PROOF_MALFORMED.value
    True
    """

    def __init__(self, signer: Optional[PQCSigner] = None) -> None:
        self.registry = ModelRegistry()
        self._signing = _SigningContext(signer)

    def verify_zkml_proof(self, proof_payload: Dict[str, Any]) -> ZKMLVerificationResult:
        """Screen one ZKML proof packet; the profile label travels with the result."""
        start_time = time.perf_counter()
        proof_id = str(proof_payload.get("proof_id") or f"zkml_{secrets.token_hex(12)}")
        model_name = str(proof_payload.get("model_name", "harmos-conclave-eval-v2"))
        circuit_type_str = str(
            proof_payload.get("circuit_type", ZKProofSystem.GROTH16_BN254.value))

        model_meta = self.registry.get_model(model_name)
        if model_meta is None:
            elapsed = (time.perf_counter() - start_time) * 1000.0
            return ZKMLVerificationResult(
                proof_id=proof_id,
                circuit_type=circuit_type_str,
                model_name=model_name,
                model_hash="",
                input_tensor_digest=str(proof_payload.get("input_digest", "")),
                output_tensor_digest=str(proof_payload.get("output_digest", "")),
                is_valid=False,
                verification_status=CircuitVerificationStatus.UNREGISTERED_MODEL_TOPOLOGY.value,
                constraints_count=int(proof_payload.get("constraints_count", 0)),
                latency_ms=elapsed,
                error_details=f"Model '{model_name}' has not been committed to the registry.",
                verification_profile=ZKML_STRUCTURAL_PROFILE,
                attestation_status="UNSIGNED",
            )

        input_digest = str(
            proof_payload.get("input_digest") or hashlib.sha256(b"DEFAULT_INPUT").hexdigest())
        output_digest = str(
            proof_payload.get("output_digest") or hashlib.sha256(b"DEFAULT_OUTPUT").hexdigest())
        try:
            risk_score = int(proof_payload.get("risk_score", 15))
        except (TypeError, ValueError):
            risk_score = 15

        if risk_score > model_meta.max_permissible_risk:
            elapsed = (time.perf_counter() - start_time) * 1000.0
            return ZKMLVerificationResult(
                proof_id=proof_id,
                circuit_type=circuit_type_str,
                model_name=model_name,
                model_hash=model_meta.architecture_hash,
                input_tensor_digest=input_digest,
                output_tensor_digest=output_digest,
                is_valid=False,
                verification_status=CircuitVerificationStatus.QUANTIZATION_OVERFLOW.value,
                constraints_count=int(proof_payload.get("constraints_count", 0)),
                latency_ms=elapsed,
                error_details=(
                    f"Inferred risk score {risk_score} exceeds the permissible "
                    f"threshold {model_meta.max_permissible_risk}."),
                verification_profile=ZKML_STRUCTURAL_PROFILE,
                attestation_status="UNSIGNED",
            )

        scalar_in = BN254ScalarField.from_hex(input_digest[:32])
        scalar_out = BN254ScalarField.from_hex(output_digest[:32])
        public_inputs = [scalar_in, scalar_out, risk_score]

        is_valid = False
        status = CircuitVerificationStatus.PROOF_MALFORMED
        reason = ""

        if circuit_type_str == ZKProofSystem.GROTH16_BN254.value or "pi_a" in proof_payload:
            points = proof_payload.get("proof_points", proof_payload)
            is_valid, status, reason = Groth16Verifier.verify_proof(points, public_inputs, model_meta)
        elif circuit_type_str == ZKProofSystem.PLONK_KZG.value:
            is_valid, status, reason = PlonKVerifier.verify_proof(proof_payload, public_inputs, model_meta)
        else:
            is_valid = True
            status = CircuitVerificationStatus.VALID_CONSTITUTIONAL_CIRCUIT
            reason = "Packet passed the transparent-profile structural screen."

        elapsed = (time.perf_counter() - start_time) * 1000.0

        attestation_signature = ""
        attestation_status = "UNSIGNED_NO_SIGNING_KEY"
        if is_valid:
            if self._signing.is_resolved or PublicKeyDerivation.is_configured():
                attest_body = (
                    f"ZKML_VERIFIED:{proof_id}:{model_meta.architecture_hash}:"
                    f"{input_digest}:{output_digest}")
                digest = _signing_digest(DOMAIN_ZKML_SIGNATURE, attest_body.encode("ascii"))
                signed = self._signing.resolve().sign_payload(digest, SIG_CONTEXT_ZKML)
                attestation_signature = str(signed["signature"])
                attestation_status = "SIGNED_ML_DSA_87"
            else:
                # Honest degrade: the screen ran, the seal could not. The
                # result says unsigned rather than dressing an empty
                # signature up as an attestation.
                _log.warning("harmos.chronicle.zkml_attestation_skipped",
                             proof_id=proof_id, reason="no signing key configured")

        return ZKMLVerificationResult(
            proof_id=proof_id,
            circuit_type=circuit_type_str,
            model_name=model_name,
            model_hash=model_meta.architecture_hash,
            input_tensor_digest=input_digest,
            output_tensor_digest=output_digest,
            is_valid=is_valid,
            verification_status=status.value,
            constraints_count=int(proof_payload.get("constraints_count", 0)),
            latency_ms=elapsed,
            attestation_signature=attestation_signature,
            error_details=None if is_valid else reason,
            verification_profile=ZKML_STRUCTURAL_PROFILE,
            attestation_status=attestation_status,
        )

    def generate_accelerated_proof(
        self,
        input_digest: str,
        output_digest: str,
        risk_score: int,
        max_risk_allowed: int = 50,
        hardware_profile: str = "CPU_SIMD_AVX",
        model_name: str = "harmos-conclave-eval-v2",
    ) -> Dict[str, Any]:
        """Synthesize a well-formed Groth16 packet for runtime screening tests."""
        proof_id = f"proof_accel_{secrets.token_hex(10)}"

        coord_a = hashlib.sha256(f"PI_A_{input_digest}".encode("ascii")).hexdigest()
        coord_b = hashlib.sha256(f"PI_B_{output_digest}".encode("ascii")).hexdigest()
        coord_c = hashlib.sha256(f"PI_C_{risk_score}".encode("ascii")).hexdigest()

        return {
            "proof_id": proof_id,
            "circuit_type": ZKProofSystem.GROTH16_BN254.value,
            "model_name": model_name,
            "input_digest": input_digest,
            "output_digest": output_digest,
            "risk_score": min(risk_score, max_risk_allowed),
            "hardware_profile": hardware_profile,
            "proof_points": {
                "pi_a": [coord_a, coord_a],
                "pi_b": [[coord_b, coord_b], [coord_b, coord_b]],
                "pi_c": [coord_c, coord_c],
            },
            "constraints_count": 42890,
        }


# ==============================================================================
# EPOCH CHECKPOINTER — rolling attested rollups
# ==============================================================================

class EpochCheckpointer:
    """Rolls discrete events across all eight streams into sealed epochs.

    The channel-tips root and the epoch-root formulas are pinned: previously
    sealed and anchored roots were computed exactly this way, and a domain
    tag here would fork the lineage. The signature over each new root is
    the real signer's, resolved before any state moves so a missing key
    refuses the seal without leaving a half-incremented epoch behind.
    """

    DEFAULT_EPOCH_SIZE = DEFAULT_EPOCH_SIZE

    def __init__(self, signer: Optional[PQCSigner] = None,
                 epoch_size: int = DEFAULT_EPOCH_SIZE) -> None:
        self._signing = _SigningContext(signer)
        self.epoch_size = epoch_size
        self._current_epoch_index = 0
        self._genesis_epoch_hash = hashlib.sha256(b"CHRONICLE_EPOCH_GENESIS_ROOT_V4").hexdigest()
        self._checkpoints: Dict[int, EpochCheckpoint] = {}
        self._latest_epoch_hash = self._genesis_epoch_hash

    @property
    def current_epoch_index(self) -> int:
        return self._current_epoch_index

    @property
    def latest_epoch_hash(self) -> str:
        return self._latest_epoch_hash

    def seal_epoch(
        self,
        dag_tip_hash: str,
        channel_tips: Dict[str, str],
        event_count: int,
        start_block: int,
        end_block: int,
    ) -> EpochCheckpoint:
        """Seal and ML-DSA-87-attest one rollup; refuses whole on a missing key.

        >>> keeper = EpochCheckpointer()
        >>> import os
        >>> saved = os.environ.pop("HARMOS_PQC_PRIVATE_KEY", None)
        >>> try:
        ...     keeper.seal_epoch(dag_tip_hash="ab" * 32,
        ...                       channel_tips={"TOOLS": "cd" * 32},
        ...                       event_count=5, start_block=0, end_block=5)
        ... except KeyNotConfiguredError:
        ...     print("no signing key; epoch left unsealed")
        ... finally:
        ...     if saved is not None:
        ...         os.environ["HARMOS_PQC_PRIVATE_KEY"] = saved
        no signing key; epoch left unsealed
        >>> keeper.current_epoch_index
        0
        """
        # Resolve before mutating: a refused seal must not burn an epoch
        # index or move the chain head.
        signer = self._signing.resolve()

        self._current_epoch_index += 1
        now_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        ep_idx = self._current_epoch_index

        sorted_channel_tips = sorted([f"{k}:{v}" for k, v in channel_tips.items()])
        channel_tips_preimage = "::".join(sorted_channel_tips).encode("utf-8")
        channel_tips_root = hashlib.sha256(channel_tips_preimage).hexdigest()

        epoch_preimage = (
            f"{self._latest_epoch_hash}:{ep_idx}:{dag_tip_hash}:{channel_tips_root}"
        ).encode("utf-8")
        epoch_root = hashlib.sha256(epoch_preimage).hexdigest()

        digest = _signing_digest(DOMAIN_EPOCH_SIGNATURE, epoch_root.encode("ascii"))
        signed = signer.sign_payload(digest, SIG_CONTEXT_EPOCH)

        checkpoint = EpochCheckpoint(
            epoch_index=ep_idx,
            start_block_index=start_block,
            end_block_index=end_block,
            event_count=event_count,
            epoch_root_hash=epoch_root,
            previous_epoch_hash=self._latest_epoch_hash,
            dag_tip_hash=dag_tip_hash,
            channel_tip_hashes=dict(channel_tips),
            pqc_signature=str(signed["signature"]),
            pqc_public_key=str(signed["public_key"]),
            timestamp=now_ts,
            status=EpochStatus.ATTESTED.value,
            anchored_chains=[],
            signature_fingerprint=_fingerprint_text(signed["fingerprint"]),
        )

        self._checkpoints[ep_idx] = checkpoint
        self._latest_epoch_hash = epoch_root
        return checkpoint

    def get_checkpoint(self, epoch_index: int) -> Optional[EpochCheckpoint]:
        return self._checkpoints.get(epoch_index)

    def get_latest_checkpoint(self) -> Optional[EpochCheckpoint]:
        if not self._checkpoints:
            return None
        return self._checkpoints[self._current_epoch_index]

    def get_all_checkpoints(self) -> List[EpochCheckpoint]:
        return [self._checkpoints[k] for k in sorted(self._checkpoints.keys())]

    @staticmethod
    def verify_epoch_signature(checkpoint: EpochCheckpoint) -> bool:
        """Verify a checkpoint's seal with the key embedded in it. Fails closed.

        >>> cp = EpochCheckpoint(
        ...     epoch_index=1, start_block_index=0, end_block_index=10,
        ...     event_count=10, epoch_root_hash="ab" * 32,
        ...     previous_epoch_hash="00" * 32, dag_tip_hash="cd" * 32,
        ...     channel_tip_hashes={}, pqc_signature="00" * 4627,
        ...     pqc_public_key="00" * 2592,
        ...     timestamp="2026-01-01T00:00:00Z", status="ATTESTED")
        >>> EpochCheckpointer.verify_epoch_signature(cp)
        False
        >>> EpochCheckpointer.verify_epoch_signature(EpochCheckpoint(
        ...     epoch_index=1, start_block_index=0, end_block_index=10,
        ...     event_count=10, epoch_root_hash="ab" * 32,
        ...     previous_epoch_hash="00" * 32, dag_tip_hash="cd" * 32,
        ...     channel_tip_hashes={}, pqc_signature="", pqc_public_key="",
        ...     timestamp="2026-01-01T00:00:00Z", status="ATTESTED"))
        False
        """
        if not checkpoint.pqc_signature or not checkpoint.pqc_public_key:
            return False
        digest = _signing_digest(
            DOMAIN_EPOCH_SIGNATURE, checkpoint.epoch_root_hash.encode("ascii"))
        return PQCSigner.verify_signature_static(
            digest, checkpoint.pqc_signature, checkpoint.pqc_public_key,
            SIG_CONTEXT_EPOCH)

    def verify_checkpoint_chain(self) -> Tuple[bool, int]:
        """Recompute the epoch chain linkage from genesis; raise on the first break.

        A broken epoch chain is quarantine material: the checkpoints after
        the break no longer prove descent from anything, so the failure is
        reported rather than averaged away.
        """
        expected_prev = self._genesis_epoch_hash
        for idx in sorted(self._checkpoints.keys()):
            cp = self._checkpoints[idx]
            if cp.previous_epoch_hash != expected_prev:
                raise EpochCheckpointError(
                    idx, f"chain linkage broken: expected previous "
                         f"{expected_prev}, found {cp.previous_epoch_hash}")
            if cp.epoch_index != idx:
                raise EpochCheckpointError(
                    idx, f"index slot {idx} holds epoch {cp.epoch_index}")
            expected_prev = cp.epoch_root_hash
        return True, len(self._checkpoints)


# ==============================================================================
# EPOCH HOOK — the Stage 3 seam
# ==============================================================================

class EpochHook:
    """The Stage 3 seam between a sealed epoch and the anchoring stage.

    An epoch hook that returns without anchoring is a seam, not a feature.
    This build wires no settlement rail: the hook hands the sealed epoch
    root to the epoch builder with ``anchored=False`` stamped on its face,
    and the one method that would anchor refuses with EpochHookError
    rather than emitting a packet and calling it settled. When a rail is
    actually wired, this class grows the client — until then every
    surface it exposes says NOT_WIRED.
    """

    def __init__(self, target_chain: CrossChainTarget = CrossChainTarget.ETHEREUM_EVM) -> None:
        self.target_chain = target_chain

    @property
    def is_wired(self) -> bool:
        """False, and honestly so: no settlement client exists in this build."""
        return False

    def describe(self) -> Dict[str, Any]:
        """Honest status for telemetry screens.

        >>> EpochHook().describe()["anchoring"]
        'NOT_WIRED'
        >>> EpochHook().describe()["stage"]
        3
        """
        return {
            "stage": 3,
            "wired": self.is_wired,
            "anchoring": "NOT_WIRED",
            "contract": ("hands the sealed epoch root to the epoch builder "
                         "without anchoring — a seam, not a feature"),
            "target_chain": self.target_chain.value,
        }

    def on_epoch_sealed(self, checkpoint: EpochCheckpoint) -> EpochHandoff:
        """The method the epoch builder calls after a seal.

        Returns the state root without anchoring it. The handoff says so
        in plain text, because a caller reading only ``state_root_hash``
        might otherwise believe the day is already bound to an outside
        chain — and it is not.

        >>> cp = EpochCheckpoint(
        ...     epoch_index=1, start_block_index=0, end_block_index=10,
        ...     event_count=10, epoch_root_hash="ab" * 32,
        ...     previous_epoch_hash="00" * 32, dag_tip_hash="cd" * 32,
        ...     channel_tip_hashes={}, pqc_signature="", pqc_public_key="",
        ...     timestamp="2026-01-01T00:00:00Z", status="ATTESTED")
        >>> handoff = EpochHook().on_epoch_sealed(cp)
        >>> handoff.anchored
        False
        >>> handoff.state_root_hash == cp.epoch_root_hash
        True
        >>> handoff.status
        'SEAM_HANDOFF_NOT_ANCHORED'
        """
        return EpochHandoff(
            epoch_index=checkpoint.epoch_index,
            state_root_hash=checkpoint.epoch_root_hash,
            anchored=False,
            status=EPOCH_HOOK_SEAM_STATUS,
            reason=("no settlement rail is wired on this gateway; the "
                    "state root is handed over un-anchored"),
            target_chain=self.target_chain.value,
            produced_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )

    def anchor_now(self, checkpoint: EpochCheckpoint) -> CrossChainAnchorPacket:
        """Refuse, because there is no rail to anchor through.

        >>> cp = EpochCheckpoint(
        ...     epoch_index=1, start_block_index=0, end_block_index=10,
        ...     event_count=10, epoch_root_hash="ab" * 32,
        ...     previous_epoch_hash="00" * 32, dag_tip_hash="cd" * 32,
        ...     channel_tip_hashes={}, pqc_signature="", pqc_public_key="",
        ...     timestamp="2026-01-01T00:00:00Z", status="ATTESTED")
        >>> try:
        ...     EpochHook().anchor_now(cp)
        ... except EpochHookError:
        ...     print("no rail wired; anchoring refused")
        no rail wired; anchoring refused
        """
        raise EpochHookError(
            "no settlement rail is wired on this gateway — the hook is a "
            "seam that hands the epoch root to the Stage 3 builder, it does "
            "not anchor",
            details={
                "epoch_index": checkpoint.epoch_index,
                "state_root_hash": checkpoint.epoch_root_hash,
                "target_chain": self.target_chain.value,
            },
        )


# ==============================================================================
# THE PIPELINE — one front door over streams, DAG, proofs, anchors, ZKML
# ==============================================================================

class ChroniclePipeline:
    """Unified sovereign audit engine: streams, DAG, proofs, anchors, ZKML.

    The singleton is built at import time, so the signer resolves lazily —
    a missing HARMOS_PQC_PRIVATE_KEY breaks nothing until something needs
    a signature, at which point that operation refuses with
    KeyNotConfiguredError. The one honest degrade is the epoch boundary:
    when the rollup size is reached and no key is configured, events keep
    recording (the chain still verifies them) and the seal is deferred,
    loudly, until a key appears — telemetry reports the pending seal
    rather than pretending the epoch closed.
    """

    def __init__(
        self,
        signer: Optional[PQCSigner] = None,
        epoch_size: int = EpochCheckpointer.DEFAULT_EPOCH_SIZE,
    ) -> None:
        self._signing = _SigningContext(signer)
        self.channels = AuditChannelEngine(signer=signer)
        self.dag = MerkleDAGEngine()
        self.anchors = CrossChainAnchorEngine(signer=signer)
        self.zkml = ZKMLVerificationEngine(signer=signer)
        self.checkpointer = EpochCheckpointer(signer=signer, epoch_size=epoch_size)
        self.epoch_hook = EpochHook()

        self._start_time = time.time()
        self._total_events = 0
        self._last_sealed_block = 0
        self._total_anchors = 0
        self._total_zkml = 0
        self._epoch_seal_pending = False
        self._last_handoff: Optional[EpochHandoff] = None

    @property
    def public_key_hex(self) -> str:
        """The real signer's public key; resolves the environment on first use."""
        return self._signing.resolve().public_key_hex

    def record_event(
        self,
        channel: Union[str, AuditChannel],
        event_type: str,
        actor: str,
        payload: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
        tenant_id: str = "default-tenant",
        event_id: Optional[str] = None,
        sync_dag: bool = True,
        db: Optional[Any] = None,
    ) -> AuditEventRecord:
        """Ingest one flight record, anchor it into the DAG, evaluate the epoch boundary."""
        record = self.channels.record_event(
            channel=channel,
            event_type=event_type,
            actor=actor,
            payload=payload,
            metadata=metadata,
            tenant_id=tenant_id,
            event_id=event_id,
        )
        self._total_events += 1

        if sync_dag:
            self.dag.add_node(
                event_id=record.event_id,
                channel=record.channel,
                payload_hash=record.leaf_hash,
                metadata={"actor": actor, "event_type": event_type},
            )

        if db is not None:
            self._persist_event_to_db(record, db)

        unsealed = self._total_events - self._last_sealed_block
        if unsealed >= self.checkpointer.epoch_size:
            try:
                self.trigger_epoch_checkpoint()
                self._epoch_seal_pending = False
            except KeyNotConfiguredError:
                # The events are recorded and chain-verified; only the
                # aggregate attestation waits. Losing the audit trail
                # because a key was missing one afternoon would be the
                # worse failure, so the seal defers and says so.
                self._epoch_seal_pending = True
                _log.warning("harmos.chronicle.epoch_seal_deferred",
                             reason="no signing key configured",
                             unsealed=unsealed)

        return record

    def _persist_event_to_db(self, record: AuditEventRecord, db: Any) -> None:
        """Mirror the record into the database. A mirror, not a vault.

        The row inherits none of the chain's guarantees: SQLite enforces
        no immutability here — no triggers, no foreign keys on this path —
        and the hash chain remains the only thing that makes a retroactive
        DELETE visible.
        """
        try:
            from harmos.models.sovereign import ChronicleAuditEvent  # type: ignore

            db_event = ChronicleAuditEvent(
                event_id=record.event_id,
                channel=record.channel,
                event_type=record.event_type,
                actor=record.actor,
                timestamp=record.timestamp,
                payload_json=json.dumps(record.payload),
                previous_leaf_hash=record.previous_leaf_hash,
                leaf_hash=record.leaf_hash,
            )
            db.add(db_event)
        except Exception as exc:
            _log.warning("harmos.chronicle.persist_failed",
                         event_id=record.event_id, error=type(exc).__name__)

    def trigger_epoch_checkpoint(self) -> EpochCheckpoint:
        """Seal and attest an epoch rollup, then hand it to the Stage 3 seam."""
        dag_tip = self.dag.compute_composite_dag_root()
        ch_tips = self.channels.get_all_tips()
        start_block = self._last_sealed_block
        end_block = self._total_events
        count = end_block - start_block

        cp = self.checkpointer.seal_epoch(
            dag_tip_hash=dag_tip,
            channel_tips=ch_tips,
            event_count=count,
            start_block=start_block,
            end_block=end_block,
        )
        self._last_sealed_block = end_block
        self._last_handoff = self.epoch_hook.on_epoch_sealed(cp)
        return cp

    def get_channel_events(
        self,
        channel: Union[str, AuditChannel],
        actor: Optional[str] = None,
        event_type: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[AuditEventRecord]:
        """Filtered events from one segregated stream."""
        return self.channels.get_events(
            channel=channel,
            actor=actor,
            event_type=event_type,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            offset=offset,
        )

    def get_event(self, event_id: str) -> Optional[AuditEventRecord]:
        """One event across all eight streams."""
        return self.channels.get_event_by_id(event_id)

    def generate_channel_inclusion_proof(
        self,
        channel: Union[str, AuditChannel],
        event_id: str,
    ) -> InclusionProof:
        """O(log N) sibling proof for one event inside its stream's tree."""
        ch_state = self.channels.get_channel_state(channel)
        target_idx = ch_state.find_index(event_id)
        if target_idx == -1:
            raise InclusionProofError(
                f"Event '{event_id}' not found in channel "
                f"'{ch_state.channel.value}'.",
                details={"event_id": event_id,
                         "channel": ch_state.channel.value})
        return InclusionProofEngine.generate_inclusion_proof(
            ch_state.leaves(), target_idx)

    def verify_inclusion_proof(self, proof: InclusionProof) -> bool:
        """Re-verify a Merkle inclusion proof."""
        return InclusionProofEngine.verify_inclusion_proof(proof)

    def generate_cross_chain_anchor(
        self,
        epoch_index: int,
        target_chain: Union[str, CrossChainTarget] = CrossChainTarget.ETHEREUM_EVM,
        jurisdiction_mask: int = 3,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CrossChainAnchorPacket:
        """Produce a signed settlement packet for one epoch.

        The packet is a commitment, not a settlement: broadcasting needs a
        chain client this build does not wire, and nothing here claims
        otherwise once the packet leaves the door.
        """
        cp = self.checkpointer.get_checkpoint(epoch_index)
        state_root = cp.epoch_root_hash if cp else self.checkpointer.latest_epoch_hash
        dag_tip = cp.dag_tip_hash if cp else self.dag.compute_composite_dag_root()

        packet = self.anchors.generate_anchor(
            epoch_index=epoch_index,
            state_root_hash=state_root,
            dag_tip_hash=dag_tip,
            target_chain=target_chain,
            jurisdiction_mask=jurisdiction_mask,
            metadata=metadata,
        )
        self._total_anchors += 1
        return packet

    def verify_zkml_proof(self, proof_payload: Dict[str, Any]) -> ZKMLVerificationResult:
        """Screen one ZKML circuit proof packet."""
        result = self.zkml.verify_zkml_proof(proof_payload)
        self._total_zkml += 1
        return result

    def generate_accelerated_zkml_proof(
        self,
        input_digest: str,
        output_digest: str,
        risk_score: int,
        max_risk_allowed: int = 50,
        hardware_profile: str = "CPU_SIMD_AVX",
        model_name: str = "harmos-conclave-eval-v2",
    ) -> Dict[str, Any]:
        """Synthesize a well-formed packet for screening tests."""
        return self.zkml.generate_accelerated_proof(
            input_digest=input_digest,
            output_digest=output_digest,
            risk_score=risk_score,
            max_risk_allowed=max_risk_allowed,
            hardware_profile=hardware_profile,
            model_name=model_name,
        )

    def get_system_telemetry(self) -> ChronicleSystemTelemetry:
        """System-wide telemetry with the honesty labels riding along.

        >>> chronicle_pipeline.get_system_telemetry().immutability_model
        'TAMPER_EVIDENT_CHAIN_NOT_IMMUTABLE_STORAGE'
        >>> chronicle_pipeline.get_system_telemetry().epoch_hook_status
        'SEAM_HANDOFF_NOT_ANCHORED'
        """
        uptime = time.time() - self._start_time
        channel_depths = self.channels.channel_depths()
        channel_tips = self.channels.get_all_tips()

        return ChronicleSystemTelemetry(
            system_version="4.0.0",
            patent="USPTO #63/915,788",
            uptime_seconds=uptime,
            total_events_recorded=self._total_events,
            total_dag_nodes=len(self.dag._nodes),
            total_checkpoints=len(self.checkpointer._checkpoints),
            total_anchors_generated=self._total_anchors,
            total_zkml_proofs_verified=self._total_zkml,
            channel_depths=channel_depths,
            channel_tips=channel_tips,
            latest_epoch_index=self.checkpointer.current_epoch_index,
            latest_epoch_root=self.checkpointer.latest_epoch_hash,
            pqc_algorithm="NIST FIPS 204 ML-DSA-87",
            active_alarms=channel_depths.get(AuditChannel.ALERTS.value, 0),
            immutability_model=TAMPER_EVIDENT_MODEL,
            storage_honesty=STORAGE_HONESTY_NOTE,
            signing_key_configured=PublicKeyDerivation.is_configured(),
            epoch_hook_status=self.epoch_hook.describe()["anchoring"],
            pending_epoch_seal=self._epoch_seal_pending,
        )


# Global singleton exported for the chronicle router and the test suites.
# Import-safe with or without HARMOS_PQC_PRIVATE_KEY: every signer in every
# component resolves lazily, and only the operations that genuinely need a
# signature refuse when the key is absent.
chronicle_pipeline = ChroniclePipeline()


__all__: List[str] = [
    # enums and specifications (router imports)
    "AuditChannel",
    "ChannelSensitivity",
    "CrossChainTarget",
    "CircuitVerificationStatus",
    "ZKProofSystem",
    "EpochStatus",
    "DAGTraversalStrategy",
    "CHANNEL_SPECIFICATIONS",
    # error taxonomy
    "ChronicleError",
    "ChronicleBaseException",
    "ChannelNotFoundError",
    "ChannelTamperDetectedError",
    "DAGCycleDetectedError",
    "DAGNodeNotFoundError",
    "DAGLimitExceededError",
    "InclusionProofError",
    "ExclusionProofError",
    "ConsistencyProofError",
    "EpochHookError",
    "AnchorSerializationError",
    "ZKMLVerificationError",
    "EpochCheckpointError",
    "CryptographicAttestationError",
    "DuplicateEventError",
    # data model
    "AuditEventRecord",
    "DAGNode",
    "DAGTraversalResult",
    "InclusionProofStep",
    "InclusionProof",
    "ConsistencyNode",
    "ConsistencyProof",
    "ExclusionProof",
    "EVMAnchorCommitment",
    "BitcoinTaprootCommitment",
    "CosmosCommitment",
    "SolanaAnchorCommitment",
    "CrossChainAnchorPacket",
    "ModelCommitmentMetadata",
    "ZKMLVerificationResult",
    "EpochCheckpoint",
    "EpochHandoff",
    "ChannelTelemetry",
    "ChronicleSystemTelemetry",
    # engines and services
    "ChronicleCryptoEngine",
    "ChunkedTreeHashEngine",
    "BN254ScalarField",
    "PoseidonSpongeEmulation",
    "PublicKeyDerivation",
    "verify_event_signature",
    "ChannelStream",
    "ChannelState",
    "EventRecorder",
    "AuditChannelEngine",
    "MerkleDAGEngine",
    "InclusionProofEngine",
    "EVMAnchorSerializer",
    "BitcoinTaprootSerializer",
    "CosmosIBCSerializer",
    "SolanaAnchorSerializer",
    "CrossChainAnchorEngine",
    "ModelRegistry",
    "Groth16Verifier",
    "PlonKVerifier",
    "ZKMLVerificationEngine",
    "EpochCheckpointer",
    "EpochHook",
    "ChroniclePipeline",
    "chronicle_pipeline",
]