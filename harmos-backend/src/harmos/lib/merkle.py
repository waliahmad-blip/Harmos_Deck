# -*- coding: utf-8 -*-
"""
Merkle tree and ML-DSA-87 signer for HARMOS receipts.

This module is the cryptographic core of the receipt system. Every agent
action becomes a receipt. Receipts are reduced to canonical digests, hashed
into a Merkle tree, grouped into per-epoch batches, and signed with ML-DSA-87
(FIPS 204). The anchoring worker only ever sees the 32-byte batch root that
this module produces, so anything that changes how that root is computed is a
change to every receipt already anchored. See Ledger section 4.2 for receipt
canonicalisation, 4.3 for epoch batching, 6.1 for key custody and rotation,
and 6.4 for the verification policy.

The module owns the only signer in the source tree, ``PQCSigner``. Nothing
else may produce signatures. The signer refuses to start without a seed. The
seed comes from the ``HARMOS_PQC_PRIVATE_KEY`` environment variable or from an
explicit hex argument, and a missing seed raises ``MissingKeyError`` instead of
falling back to anything.

Design invariants held by this file
-----------------------------------

1. Domain separation. Every hash input is prefixed with a versioned domain
   tag: leaves, interior nodes, the empty tree, receipts, batch roots, key
   fingerprints, canonical JSON and anchor payloads all use distinct tags.
   Two different meanings can never share one SHA-256 preimage.

2. Unambiguous encodings. Receipt fields and batch names are length-prefixed
   before hashing. Concatenations that could be read two ways are impossible
   by construction, and the canonical JSON encoder admits exactly one byte
   string per value.

3. Fail closed. Every verification path (single proof, multi-proof, signature,
   manifest, anchor) returns ``False`` on malformed input instead of raising.
   Raising is reserved for construction paths, where the caller is local and
   can react; ``False`` is for data from outside, where the only safe answer
   is "not verified".

4. Promotion, not duplication. An odd node at any tree level is promoted to
   the next level unchanged, which is what keeps the CVE-2012-2459 shape
   (duplicate-the-last-leaf) out of the roots.

5. One signer. ``PQCSigner`` is the only signature producer. Key rotation is
   in-place on the signer and append-only on the ring and registry, so old
   receipts stay verifiable forever.

Tree construction, promoting an odd node unchanged rather than duplicating it:

>>> tree = MerkleTree(["a", "b", "c"])
>>> len(tree)
3
>>> tree.root == MerkleTree(["a", "b", "c"]).root
True
>>> tree.root != MerkleTree(["a", "b", "c", "c"]).root
True

An empty tree has a defined root rather than an error:

>>> MerkleTree().root == EMPTY_ROOT
True

Proofs verify without any tree state:

>>> proof = tree.get_proof(2)
>>> verify_merkle_proof("c", proof, tree.root)
True
>>> verify_merkle_proof("x", proof, tree.root)
False

Multi-leaf proofs cover several leaves at once:

>>> tree4 = MerkleTree(["a", "b", "c", "d"])
>>> multi = tree4.multi_proof([1, 3])
>>> multi.verify(tree4.root)
True
>>> multi.verify(tree4.root_hex)
True

Canonical JSON has exactly one encoding per value:

>>> canonical_json_bytes({"b": 1, "a": [None, "x"]})
b'{"a":[null,"x"],"b":1}'

Epoch days derive straight from wall-clock time:

>>> EpochClock.day_from_timestamp(86400 * 3 + 17)
3

Signing and verification with a throwaway key generated for the call:

>>> signer = PQCSigner(os.urandom(SEED_BYTES).hex())
>>> sig = signer.sign(b"receipt body")
>>> len(sig) == SIGNATURE_HEX_LEN
True
>>> signer.verify_signature(hashlib.sha256(b"receipt body").digest(), sig)
False
>>> digest = hashlib.sha256(b"receipt body").digest()
>>> signer.verify_signature(digest, signer.sign(digest))
True

Batches carry their own identity, so the same receipts under a different epoch
day produce a different root:

>>> batch = MerkleBatch("day-20000", 20000)
>>> batch.add(digest)
0
>>> len(batch)
1
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import hmac
import importlib.util
import json
import os
import re
import time
import typing
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa


# ==============================================================================
# LOGGING SHIM
#
# structlog is the preferred sink. When it is absent the stdlib logger is
# wrapped in the same keyword-argument shape so no call site needs to change.
# ==============================================================================

try:
    import structlog

    _log: Any = structlog.get_logger("harmos.merkle")
except ImportError:
    import logging as _logging

    class _StdlibLog:
        """Structlog-shaped keyword logging over the stdlib logger."""

        def __init__(self, name: str) -> None:
            self._inner = _logging.getLogger(name)

        def _emit(self, level: int, event: str, fields: dict[str, Any]) -> None:
            if fields:
                self._inner.log(level, "%s %s", event, fields)
            else:
                self._inner.log(level, "%s", event)

        def debug(self, event: str, **fields: Any) -> None:
            self._emit(_logging.DEBUG, event, fields)

        def info(self, event: str, **fields: Any) -> None:
            self._emit(_logging.INFO, event, fields)

        def warning(self, event: str, **fields: Any) -> None:
            self._emit(_logging.WARNING, event, fields)

        def error(self, event: str, **fields: Any) -> None:
            self._emit(_logging.ERROR, event, fields)

    _log = _StdlibLog("harmos.merkle")


# ==============================================================================
# METRICS SHIM
#
# Prometheus counters and histograms when the client is installed, inert
# stand-ins when it is not. Metric failures must never break cryptography,
# so every emission is guarded.
# ==============================================================================

class _NullMetric:
    """Stands in for a prometheus metric when the client is unavailable."""

    def labels(self, *args: Any, **kwargs: Any) -> _NullMetric:
        return self

    def inc(self, amount: float = 1.0) -> None:
        return None

    def observe(self, value: float) -> None:
        return None


try:
    from prometheus_client import Counter as _PromCounter
    from prometheus_client import Histogram as _PromHistogram
except ImportError:
    _PromCounter = None
    _PromHistogram = None


def _counter(name: str, doc: str, labels: Sequence[str]) -> Any:
    if _PromCounter is None:
        return _NullMetric()
    try:
        return _PromCounter(name, doc, labelnames=list(labels))
    except ValueError:
        return _NullMetric()


def _histogram(name: str, doc: str, buckets: Sequence[float]) -> Any:
    if _PromHistogram is None:
        return _NullMetric()
    try:
        return _PromHistogram(name, doc, buckets=list(buckets))
    except ValueError:
        return _NullMetric()


_SIGN_TOTAL = _counter(
    "harmos_pqc_sign_total",
    "ML-DSA-87 signing attempts by outcome",
    ["outcome"],
)

_VERIFY_TOTAL = _counter(
    "harmos_pqc_verify_total",
    "ML-DSA-87 verification attempts by outcome",
    ["outcome"],
)

_MERKLE_TOTAL = _counter(
    "harmos_merkle_ops_total",
    "Merkle tree operations by operation and outcome",
    ["op", "outcome"],
)

_BATCH_TOTAL = _counter(
    "harmos_batch_ops_total",
    "Receipt batch operations by operation and outcome",
    ["op", "outcome"],
)

_SIGN_SECONDS = _histogram(
    "harmos_pqc_sign_seconds",
    "Wall time spent inside the ML-DSA-87 sign call",
    (0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25),
)


def _record(counter: Any, **labels: str) -> None:
    try:
        counter.labels(**labels).inc()
    except Exception:
        return None


def _record_time(histogram: Any, seconds: float) -> None:
    try:
        histogram.observe(seconds)
    except Exception:
        return None


# ==============================================================================
# CONSTANTS
#
# The byte sizes are the FIPS 204 ML-DSA-87 parameter set. They are asserted
# by an embedded self-test because a library upgrade that silently changed
# them would invalidate every stored signature.
# ==============================================================================

SIGNATURE_BYTES: typing.Final = 4627
PUBLIC_KEY_BYTES: typing.Final = 2592
SEED_BYTES: typing.Final = 32
DIGEST_BYTES: typing.Final = 32
SIGNATURE_HEX_LEN: typing.Final = SIGNATURE_BYTES * 2
PUBLIC_KEY_HEX_LEN: typing.Final = PUBLIC_KEY_BYTES * 2
SEED_HEX_LEN: typing.Final = SEED_BYTES * 2
FINGERPRINT_HEX_LEN: typing.Final = 16
MAX_CONTEXT_BYTES: typing.Final = 255
SECONDS_PER_DAY: typing.Final = 86400

ALGORITHM_NAME: typing.Final = "ML-DSA-87"
KEY_ENV_VAR: typing.Final = "HARMOS_PQC_PRIVATE_KEY"

# Domain separation tags. Each ends in a NUL byte so that a tag can never be
# a prefix of another tag under a longer message.
DOMAIN_LEAF: typing.Final = b"harmos/merkle/leaf/v1\x00"
DOMAIN_NODE: typing.Final = b"harmos/merkle/node/v1\x00"
DOMAIN_EMPTY: typing.Final = b"harmos/merkle/empty/v1\x00"
DOMAIN_RECEIPT: typing.Final = b"harmos/receipt/canonical/v1\x00"
DOMAIN_BATCH: typing.Final = b"harmos/batch/root/v1\x00"
DOMAIN_FINGERPRINT: typing.Final = b"harmos/key/fingerprint/v1\x00"
DOMAIN_CANONICAL_JSON: typing.Final = b"harmos/canonical/json/v1\x00"
DOMAIN_SIGNED_MANIFEST: typing.Final = b"harmos/batch/manifest/v1\x00"
DOMAIN_ANCHOR: typing.Final = b"harmos/anchor/record/v1\x00"

# ML-DSA context strings bind signatures to a purpose. A receipt-body
# signature can never be replayed as an anchor and vice versa.
ANCHOR_CONTEXT: typing.Final = b"harmos/anchor/v1"

EMPTY_ROOT: typing.Final = hashlib.sha256(DOMAIN_EMPTY).digest()
EMPTY_ROOT_HEX: typing.Final = EMPTY_ROOT.hex()

POSITION_LEFT: typing.Final = "L"
POSITION_RIGHT: typing.Final = "R"

_POSITIONS: typing.Final = frozenset((POSITION_LEFT, POSITION_RIGHT))

RECEIPT_FIELD_ORDER: typing.Final = (
    "receipt_id",
    "nonce",
    "code_manifest_hash",
    "merkle_leaf_hash",
)

RECEIPT_FIELD_MAX_CHARS: typing.Final = 1024

BATCH_ID_PATTERN: typing.Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
MECH_PATTERN: typing.Final = re.compile(r"[a-z][a-z0-9_]{0,31}")
FINGERPRINT_PATTERN: typing.Final = re.compile(r"[0-9a-f]{16}")
_HEX_PATTERN: typing.Final = re.compile(r"(?:[0-9a-fA-F]{2})*")

_MAX_EPOCH_DAY: typing.Final = (1 << 63) - 1

REQUIRED_MANIFEST_KEYS: typing.Final = (
    "version",
    "batch_id",
    "epoch_day",
    "count",
    "digests",
    "tree_root",
    "batch_root",
)

__version__: typing.Final = "1.5.0"


# ==============================================================================
# EXCEPTION HIERARCHY
# ==============================================================================

class MerkleError(Exception):
    """Base for failures in tree construction, proofs and batches."""


class EmptyTreeError(MerkleError):
    """A proof was requested from a tree with no leaves."""


class IndexOutOfRangeError(MerkleError, IndexError):
    """A leaf index is not a valid position in the tree."""


class InvalidDigestLengthError(MerkleError, ValueError):
    """A digest is not 32 bytes after decoding."""


class InvalidProofPositionError(MerkleError, ValueError):
    """A proof step names a side other than L or R."""


class LeafTypeError(MerkleError, TypeError):
    """A leaf is neither str nor bytes-like."""


class HexDecodeError(MerkleError, ValueError):
    """Text that should be hexadecimal is not."""


class ProofDecodeError(MerkleError, ValueError):
    """A wire-format proof could not be parsed."""


class DuplicateReceiptError(MerkleError, ValueError):
    """The same receipt digest was added to a batch twice."""


class BatchIdError(MerkleError, ValueError):
    """A batch identifier breaks the naming rule."""


class EpochDayError(MerkleError, ValueError):
    """An epoch day is negative or out of range."""


class BatchRootMismatchError(MerkleError):
    """A manifest's recorded root does not match its receipt list."""


class ReceiptFieldError(MerkleError, ValueError):
    """A receipt field is empty, oversized or contains a NUL byte."""


class CanonicalJsonError(MerkleError, ValueError):
    """A value has no canonical JSON encoding."""


class ManifestShapeError(MerkleError, ValueError):
    """A batch manifest is missing required keys or has a bad version."""


class AnchorRecordError(MerkleError, ValueError):
    """An anchor record could not be parsed or breaks its invariants."""


class PQCSignerError(Exception):
    """Base for failures in key handling, signing and key registries."""


class MissingKeyError(PQCSignerError):
    """No signing seed was supplied and the environment has none."""


class MalformedSeedError(PQCSignerError, ValueError):
    """The signing seed is not valid hexadecimal."""


class SeedLengthError(PQCSignerError, ValueError):
    """The signing seed is not 32 bytes."""


class SignatureLengthError(PQCSignerError, ValueError):
    """A signature is not 4,627 bytes."""


class PublicKeyLengthError(PQCSignerError, ValueError):
    """A public key is not 2,592 bytes."""


class SignatureEncodingError(PQCSignerError, ValueError):
    """A signature string is not valid hexadecimal."""


class PublicKeyEncodingError(PQCSignerError, ValueError):
    """A public key string is not valid hexadecimal."""


class SigningFailedError(PQCSignerError, RuntimeError):
    """The cryptography library refused to produce a signature."""


class ContextLengthError(PQCSignerError, ValueError):
    """A signing context is longer than 255 bytes."""


class ContextTypeError(PQCSignerError, TypeError):
    """A signing context is neither None nor bytes-like."""


class DataTypeError(PQCSignerError, TypeError):
    """Input data is neither str nor bytes-like."""


class EnvelopeMismatchError(PQCSignerError, ValueError):
    """A signature envelope's fingerprint does not match its public key."""


class RotationError(PQCSignerError):
    """A key rotation request cannot be carried out."""


class UnknownFingerprintError(PQCSignerError, ValueError):
    """No key with the given fingerprint is held."""


class KeyRingEmptyError(PQCSignerError):
    """The key ring has no active signer."""


class KeyRegistryError(PQCSignerError):
    """A citadel_keys operation failed."""


class CustodyClosedError(PQCSignerError):
    """A closed seed custody was asked for its wiped seed."""


# ==============================================================================
# LOW-LEVEL VALIDATION PRIMITIVES
# ==============================================================================

def _expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _decode_hex(value: Any, label: str, error: type[Exception]) -> bytes:
    """Decode hex text, rejecting whitespace, prefixes and odd lengths."""
    if not isinstance(value, str):
        raise error(f"{label} must be hex text, got {type(value).__name__}")
    if _HEX_PATTERN.fullmatch(value) is None:
        raise error(f"{label} is not even-length hexadecimal")
    return bytes.fromhex(value)


def _require_length(data: bytes, expected: int, label: str, error: type[Exception]) -> bytes:
    if len(data) != expected:
        raise error(f"{label} must be {expected} bytes, got {len(data)}")
    return data


def _decode_wire(
    value: Any,
    nbytes: int,
    label: str,
    length_error: type[Exception],
    encoding_error: type[Exception],
) -> bytes:
    """Accept raw bytes or hex text and enforce the byte length either way.

    The hex-text length is checked before decoding so that an oversized
    string is rejected without being parsed.
    """
    if isinstance(value, str):
        if len(value) != nbytes * 2:
            raise length_error(
                f"{label} has {len(value)} hex characters, expected {nbytes * 2}"
            )
        return _decode_hex(value, label, encoding_error)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return _require_length(bytes(value), nbytes, label, length_error)
    raise DataTypeError(f"{label} must be bytes or hex text, not {type(value).__name__}")


def require_signature(data: bytes) -> bytes:
    """Return the signature unchanged if it is exactly 4,627 bytes."""
    return _require_length(data, SIGNATURE_BYTES, "signature", SignatureLengthError)


def require_public_key(data: bytes) -> bytes:
    """Return the public key unchanged if it is exactly 2,592 bytes."""
    return _require_length(data, PUBLIC_KEY_BYTES, "public key", PublicKeyLengthError)


def require_seed(data: bytes) -> bytes:
    """Return the seed unchanged if it is exactly 32 bytes."""
    return _require_length(data, SEED_BYTES, "signing seed", SeedLengthError)


def _digest_bytes(value: Any) -> bytes:
    if isinstance(value, str):
        raw = _decode_hex(value, "digest", HexDecodeError)
    elif isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value)
    else:
        raise InvalidDigestLengthError(
            f"digest must be bytes or hex text, not {type(value).__name__}"
        )
    if len(raw) != DIGEST_BYTES:
        raise InvalidDigestLengthError(f"digest must be 32 bytes, got {len(raw)}")
    return raw


def _message_bytes(data: Any) -> bytes:
    if isinstance(data, str):
        return data.encode("utf-8")
    if isinstance(data, (bytes, bytearray, memoryview)):
        return bytes(data)
    raise DataTypeError(f"data must be str or bytes, not {type(data).__name__}")


def _check_context(context: Any) -> bytes | None:
    if context is None:
        return None
    if not isinstance(context, (bytes, bytearray, memoryview)):
        raise ContextTypeError(
            f"context must be bytes or None, not {type(context).__name__}"
        )
    raw = bytes(context)
    if len(raw) > MAX_CONTEXT_BYTES:
        raise ContextLengthError(
            f"context is {len(raw)} bytes, the limit is {MAX_CONTEXT_BYTES}"
        )
    return raw


def _validated_index(value: Any) -> int:
    """Reject booleans and non-integers before they reach leaf arithmetic."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise IndexOutOfRangeError(f"leaf index must be int, not {type(value).__name__}")
    return value


def _level_count(leaf_count: int) -> int:
    """Number of levels in a promotion tree holding ``leaf_count`` leaves."""
    if leaf_count <= 1:
        return 1
    levels = 1
    while leaf_count > 1:
        leaf_count = (leaf_count + 1) // 2
        levels += 1
    return levels


def _sql_text(statement: str) -> Any:
    """Import SQLAlchemy only when a registry query actually runs."""
    from sqlalchemy import text as sa_text

    return sa_text(statement)


class SessionLike(typing.Protocol):
    """The subset of a SQLAlchemy session the key registry relies on."""

    def execute(self, statement: Any, params: Mapping[str, Any] | None = None) -> Any: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


# ==============================================================================
# KEY FINGERPRINTS AND SIGNATURE ENVELOPES
# ==============================================================================

@dataclass(frozen=True)
class KeyFingerprint:
    """First 16 hex characters of SHA-256 over the domain-tagged public key.

    Fingerprints are short labels for humans and logs. They are not identities
    in the cryptographic sense; always compare full public keys when it counts.
    """

    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or FINGERPRINT_PATTERN.fullmatch(self.value) is None:
            raise ValueError("fingerprint must be 16 lowercase hex characters")

    @classmethod
    def from_public_key(cls, public_key: bytes) -> KeyFingerprint:
        raw = require_public_key(bytes(public_key))
        full = hashlib.sha256(DOMAIN_FINGERPRINT + raw).hexdigest()
        return cls(full[:FINGERPRINT_HEX_LEN])

    def matches(self, public_key: bytes) -> bool:
        return KeyFingerprint.from_public_key(public_key) == self

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class SignatureEnvelope:
    """A signature bundled with the key that made it and that key's fingerprint.

    The constructor checks the fingerprint against the public key so an
    envelope cannot carry a label that points at a different key. The optional
    ``created_at`` second-count lets the verification policy judge freshness;
    a zero means "no claim is being made about time".
    """

    signature: bytes
    public_key: bytes
    fingerprint: KeyFingerprint
    algorithm: str = ALGORITHM_NAME
    created_at: int = 0

    def __post_init__(self) -> None:
        require_signature(self.signature)
        require_public_key(self.public_key)
        if self.algorithm != ALGORITHM_NAME:
            raise EnvelopeMismatchError(f"unexpected algorithm {self.algorithm!r}")
        if not self.fingerprint.matches(self.public_key):
            raise EnvelopeMismatchError("envelope fingerprint does not match its public key")
        if (
            isinstance(self.created_at, bool)
            or not isinstance(self.created_at, int)
            or self.created_at < 0
        ):
            raise EnvelopeMismatchError("created_at must be a non-negative integer")

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "signature": self.signature.hex(),
            "public_key": self.public_key.hex(),
            "fingerprint": self.fingerprint.value,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SignatureEnvelope:
        if data.get("algorithm") != ALGORITHM_NAME:
            raise EnvelopeMismatchError(f"unexpected algorithm {data.get('algorithm')!r}")
        signature = _decode_hex(data.get("signature"), "signature", SignatureEncodingError)
        public = _decode_hex(data.get("public_key"), "public key", PublicKeyEncodingError)
        created_at = data.get("created_at", 0)
        if (
            isinstance(created_at, bool)
            or not isinstance(created_at, int)
            or created_at < 0
        ):
            raise EnvelopeMismatchError("created_at must be a non-negative integer")
        return cls(
            signature,
            public,
            KeyFingerprint(str(data.get("fingerprint"))),
            ALGORITHM_NAME,
            int(created_at),
        )


# ==============================================================================
# CANONICAL JSON
#
# Ledger 4.2: receipt payloads that arrive as JSON are reduced through this
# encoder before they touch a digest. Exactly one byte string per value means
# a receipt body can be re-canonicalised years later and produce the same
# receipt digest that was signed at receipt time.
# ==============================================================================

def _canonical_json_encode(value: Any, parts: list[str]) -> None:
    if value is None:
        parts.append("null")
        return
    if isinstance(value, bool):
        raise CanonicalJsonError("booleans are outside the canonical receipt vocabulary")
    if isinstance(value, int):
        parts.append(str(value))
        return
    if isinstance(value, str):
        parts.append(json.dumps(value, ensure_ascii=True, separators=(",", ":")))
        return
    if isinstance(value, (list, tuple)):
        parts.append("[")
        for position, item in enumerate(value):
            if position:
                parts.append(",")
            _canonical_json_encode(item, parts)
        parts.append("]")
        return
    if isinstance(value, Mapping):
        parts.append("{")
        keys = list(value.keys())
        for key in keys:
            if not isinstance(key, str):
                raise CanonicalJsonError(
                    f"mapping keys must be str, not {type(key).__name__}"
                )
        for position, key in enumerate(sorted(keys)):
            if position:
                parts.append(",")
            parts.append(json.dumps(key, ensure_ascii=True, separators=(",", ":")))
            parts.append(":")
            _canonical_json_encode(value[key], parts)
        parts.append("}")
        return
    raise CanonicalJsonError(f"{type(value).__name__} has no canonical JSON encoding")


def canonical_json_bytes(value: Any) -> bytes:
    """Encode a JSON-compatible value with one possible byte representation.

    Rules: object keys are emitted in sorted order, whitespace is fixed to the
    compact separators, strings escape to ASCII, floats and bools are refused
    (floats because their repr is platform history, bools because receipts
    carry no booleans and accepting them invites encoding drift).
    """
    parts: list[str] = []
    _canonical_json_encode(value, parts)
    return "".join(parts).encode("ascii")


def canonical_json_digest(value: Any) -> bytes:
    """Domain-tagged SHA-256 over the canonical JSON encoding."""
    return hashlib.sha256(DOMAIN_CANONICAL_JSON + canonical_json_bytes(value)).digest()


# ==============================================================================
# RECEIPT DIGESTS
# ==============================================================================

@dataclass(frozen=True)
class ReceiptDigest:
    """Canonical digest of the four receipt fields that the signature covers.

    The field order in RECEIPT_FIELD_ORDER is part of the signed format.
    Reordering it, or changing how a field is encoded, changes every digest
    that has ever been signed. Each field is length-prefixed with a 4-byte
    big-endian count so that concatenation cannot be ambiguous.
    """

    receipt_id: str
    nonce: str
    code_manifest_hash: str
    merkle_leaf_hash: str

    def __post_init__(self) -> None:
        for name in RECEIPT_FIELD_ORDER:
            value = getattr(self, name)
            if not isinstance(value, str):
                raise ReceiptFieldError(f"{name} must be str, not {type(value).__name__}")
            if not value:
                raise ReceiptFieldError(f"{name} is empty")
            if len(value) > RECEIPT_FIELD_MAX_CHARS:
                raise ReceiptFieldError(f"{name} exceeds {RECEIPT_FIELD_MAX_CHARS} characters")
            if "\x00" in value:
                raise ReceiptFieldError(f"{name} contains a NUL byte")

    def canonical_bytes(self) -> bytes:
        parts = [DOMAIN_RECEIPT]
        for name in RECEIPT_FIELD_ORDER:
            encoded = getattr(self, name).encode("utf-8")
            parts.append(len(encoded).to_bytes(4, "big"))
            parts.append(encoded)
        return b"".join(parts)

    def digest(self) -> bytes:
        return hashlib.sha256(self.canonical_bytes()).digest()

    def hexdigest(self) -> str:
        return self.digest().hex()

    def to_mapping(self) -> dict[str, str]:
        return {name: getattr(self, name) for name in RECEIPT_FIELD_ORDER}

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> ReceiptDigest:
        missing = [name for name in RECEIPT_FIELD_ORDER if name not in data]
        if missing:
            raise ReceiptFieldError(f"receipt is missing fields: {', '.join(missing)}")
        return cls(**{name: data[name] for name in RECEIPT_FIELD_ORDER})

    @classmethod
    def from_json(cls, text: str | bytes) -> ReceiptDigest:
        """Parse a JSON receipt body and canonicalise it into a digest."""
        try:
            parsed = json.loads(text)
        except (TypeError, ValueError) as exc:
            raise ReceiptFieldError(f"receipt body is not valid JSON: {exc}") from exc
        if not isinstance(parsed, Mapping):
            raise ReceiptFieldError("receipt body must be a JSON object")
        return cls.from_mapping(parsed)


# ==============================================================================
# MERKLE HASHING PRIMITIVES
# ==============================================================================

def normalise_leaf(value: str | bytes | bytearray | memoryview) -> bytes:
    """Turn a leaf into the byte string that gets domain-hashed.

    Text is encoded as UTF-8. Anything else that is not bytes-like is refused
    rather than coerced, because coercion is how two different leaf sets end
    up with one root.
    """
    if isinstance(value, str):
        return value.encode("utf-8")
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value)
    raise LeafTypeError(f"leaf must be str or bytes, not {type(value).__name__}")


def leaf_hash(leaf: bytes) -> bytes:
    return hashlib.sha256(DOMAIN_LEAF + leaf).digest()


def node_hash(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(DOMAIN_NODE + left + right).digest()


def leaf_hash_hex(leaf: str | bytes) -> str:
    return leaf_hash(normalise_leaf(leaf)).hex()


def node_hash_hex(left: str, right: str) -> str:
    return node_hash(_digest_bytes(left), _digest_bytes(right)).hex()


# ==============================================================================
# PROOF WIRE FORMAT
# ==============================================================================

def proof_to_wire(steps: Iterable[tuple[str, bytes]]) -> list[list[str]]:
    """Encode proof steps as JSON-friendly [side, sibling_hex] pairs."""
    return [[side, sibling.hex()] for side, sibling in steps]


def proof_from_wire(wire: Any) -> list[tuple[str, bytes]]:
    """Decode the output of proof_to_wire, refusing anything malformed."""
    if not isinstance(wire, (list, tuple)):
        raise ProofDecodeError("proof must be a list of [side, sibling] pairs")
    steps: list[tuple[str, bytes]] = []
    for item in wire:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ProofDecodeError("proof step must be a two-element pair")
        side, sibling_hex = item
        if side not in _POSITIONS:
            raise ProofDecodeError(f"unknown proof position {side!r}")
        try:
            sibling = _digest_bytes(sibling_hex)
        except MerkleError as exc:
            raise ProofDecodeError(str(exc)) from exc
        steps.append((side, sibling))
    return steps


@dataclass(frozen=True)
class MerkleProof:
    """A self-contained inclusion proof for one leaf."""

    leaf: bytes
    index: int
    steps: tuple[tuple[str, bytes], ...]

    def root_from(self) -> bytes:
        current = leaf_hash(self.leaf)
        for side, sibling in self.steps:
            if side == POSITION_LEFT:
                current = node_hash(sibling, current)
            else:
                current = node_hash(current, sibling)
        return current

    def verify(self, root: bytes | str) -> bool:
        return verify_merkle_proof(self.leaf, list(self.steps), root)

    def to_wire(self) -> dict[str, Any]:
        return {
            "leaf": self.leaf.hex(),
            "index": self.index,
            "steps": proof_to_wire(self.steps),
        }

    @classmethod
    def from_wire(cls, data: Mapping[str, Any]) -> MerkleProof:
        try:
            leaf = bytes.fromhex(str(data["leaf"]))
            index = int(data["index"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ProofDecodeError("proof wire data is missing leaf or index") from exc
        return cls(leaf, index, tuple(proof_from_wire(data.get("steps", []))))


# ==============================================================================
# MERKLE TREE
# ==============================================================================

class MerkleTree:
    """Binary Merkle tree over domain-separated leaf hashes.

    An odd node at any level is promoted to the next level unchanged. It is
    not paired with a copy of itself. Pairing with a copy is what allows
    CVE-2012-2459: the leaf lists [a, b, c] and [a, b, c, c] would then share a
    root. With promotion they do not.

    The levels are built on first use and rebuilt after any mutation.
    """

    def __init__(self, leaves: Iterable[str | bytes] = ()) -> None:
        self._leaves: list[bytes] = [normalise_leaf(item) for item in leaves]
        self._levels: list[list[bytes]] | None = None

    def append(self, leaf: str | bytes) -> int:
        self._leaves.append(normalise_leaf(leaf))
        self._levels = None
        _record(_MERKLE_TOTAL, op="append", outcome="ok")
        return len(self._leaves) - 1

    def extend(self, leaves: Iterable[str | bytes]) -> None:
        for leaf in leaves:
            self.append(leaf)

    def _build(self) -> list[list[bytes]]:
        if self._levels is None:
            level = [leaf_hash(item) for item in self._leaves]
            levels = [level]
            while len(level) > 1:
                parent: list[bytes] = []
                for pos in range(0, len(level) - 1, 2):
                    parent.append(node_hash(level[pos], level[pos + 1]))
                if len(level) % 2:
                    parent.append(level[-1])
                levels.append(parent)
                level = parent
            self._levels = levels
        return self._levels

    @property
    def root(self) -> bytes:
        if not self._leaves:
            return EMPTY_ROOT
        return self._build()[-1][0]

    @property
    def root_hex(self) -> str:
        return self.root.hex()

    @property
    def height(self) -> int:
        """Levels above the leaves; 0 for one leaf and for the empty tree."""
        if not self._leaves:
            return 0
        return len(self._build()) - 1

    def prefix_root(self, count: int) -> bytes:
        """Root of the tree over the first ``count`` leaves, in order.

        Appending leaves never changes a prefix root, which is what lets an
        epoch batch be checkpointed while receipts keep arriving.
        """
        count = _validated_index(count)
        if not 0 <= count <= len(self._leaves):
            _record(_MERKLE_TOTAL, op="prefix_root", outcome="range")
            raise IndexOutOfRangeError(
                f"prefix length {count} is outside 0..{len(self._leaves)}"
            )
        if count == 0:
            return EMPTY_ROOT
        _record(_MERKLE_TOTAL, op="prefix_root", outcome="ok")
        return MerkleTree(self._leaves[:count]).root

    def get_proof(self, index: int) -> list[tuple[str, bytes]]:
        """Return sibling steps from leaf to root.

        A step is (side, sibling), where side is the position of the sibling.
        A promoted node has no sibling at that level and contributes no step.
        """
        if not self._leaves:
            _record(_MERKLE_TOTAL, op="proof", outcome="empty")
            raise EmptyTreeError("no proof exists for an empty tree")
        index = _validated_index(index)
        if not 0 <= index < len(self._leaves):
            _record(_MERKLE_TOTAL, op="proof", outcome="range")
            raise IndexOutOfRangeError(
                f"leaf index {index} is outside 0..{len(self._leaves) - 1}"
            )
        steps: list[tuple[str, bytes]] = []
        pos = index
        for level in self._build()[:-1]:
            sibling = pos ^ 1
            if sibling < len(level):
                side = POSITION_RIGHT if pos % 2 == 0 else POSITION_LEFT
                steps.append((side, level[sibling]))
            pos //= 2
        _record(_MERKLE_TOTAL, op="proof", outcome="ok")
        return steps

    def prove(self, index: int) -> MerkleProof:
        steps = self.get_proof(index)
        return MerkleProof(self._leaves[index], index, tuple(steps))

    def multi_proof(self, indices: Iterable[int]) -> MerkleMultiProof:
        """Build one proof covering several leaves at once.

        The proof carries the minimal set of sibling nodes: any sibling that
        is itself one of the requested leaves is omitted, because the verifier
        recomputes it from the leaf. Promoted nodes contribute no step, exactly
        as in single-leaf proofs.
        """
        if not self._leaves:
            _record(_MERKLE_TOTAL, op="multi_proof", outcome="empty")
            raise EmptyTreeError("no proof exists for an empty tree")
        wanted = sorted({_validated_index(index) for index in indices})
        if not wanted:
            _record(_MERKLE_TOTAL, op="multi_proof", outcome="range")
            raise IndexOutOfRangeError("multi-proof needs at least one leaf index")
        for index in wanted:
            if not 0 <= index < len(self._leaves):
                _record(_MERKLE_TOTAL, op="multi_proof", outcome="range")
                raise IndexOutOfRangeError(
                    f"leaf index {index} is outside 0..{len(self._leaves) - 1}"
                )
        levels = self._build()
        positions: set[int] = set(wanted)
        collected: list[tuple[tuple[str, bytes], ...]] = []
        for level in levels[:-1]:
            steps: list[tuple[str, bytes]] = []
            next_positions: set[int] = set()
            for pos in sorted(positions):
                next_positions.add(pos >> 1)
                sibling = pos ^ 1
                if sibling in positions:
                    continue
                if sibling >= len(level):
                    continue
                side = POSITION_RIGHT if pos % 2 == 0 else POSITION_LEFT
                steps.append((side, level[sibling]))
            collected.append(tuple(steps))
            positions = next_positions
        leaves = tuple(self._leaves[index] for index in wanted)
        _record(_MERKLE_TOTAL, op="multi_proof", outcome="ok")
        return MerkleMultiProof(leaves, tuple(wanted), tuple(collected), len(self._leaves))

    def index_of(self, leaf: str | bytes) -> int:
        """Return the first index holding this leaf, or raise IndexOutOfRangeError."""
        wanted = normalise_leaf(leaf)
        try:
            return self._leaves.index(wanted)
        except ValueError:
            raise IndexOutOfRangeError("leaf is not in the tree") from None

    def leaves_hex(self) -> list[str]:
        return [item.hex() for item in self._leaves]

    def snapshot(self) -> dict[str, Any]:
        return {"leaves": self.leaves_hex(), "root": self.root_hex}

    def __len__(self) -> int:
        return len(self._leaves)

    def __iter__(self) -> Iterator[bytes]:
        return iter(list(self._leaves))

    def __contains__(self, leaf: object) -> bool:
        if not isinstance(leaf, (str, bytes, bytearray, memoryview)):
            return False
        return normalise_leaf(leaf) in self._leaves

    def __repr__(self) -> str:
        return f"MerkleTree(leaves={len(self._leaves)}, root={self.root_hex[:12]}...)"


# ==============================================================================
# MULTI-LEAF PROOFS
# ==============================================================================

@dataclass(frozen=True)
class MerkleMultiProof:
    """A self-contained inclusion proof for several leaves of one tree.

    ``nodes`` is one tuple of (side, sibling) steps per non-root level, in the
    order a verifier consumes them. ``tree_size`` pins the tree shape so the
    verifier can reconstruct level sizes, including which nodes were promoted.
    """

    leaves: tuple[bytes, ...]
    indices: tuple[int, ...]
    nodes: tuple[tuple[tuple[str, bytes], ...], ...]
    tree_size: int

    def __post_init__(self) -> None:
        if isinstance(self.tree_size, bool) or not isinstance(self.tree_size, int) or self.tree_size < 1:
            raise ProofDecodeError("tree_size must be a positive integer")
        if len(self.indices) != len(self.leaves):
            raise ProofDecodeError("indices and leaves must be parallel sequences")
        if not self.indices:
            raise ProofDecodeError("multi-proof needs at least one leaf")
        previous = -1
        for index in self.indices:
            if isinstance(index, bool) or not isinstance(index, int):
                raise ProofDecodeError("indices must be integers")
            if index <= previous:
                raise ProofDecodeError("indices must be strictly increasing")
            if not 0 <= index < self.tree_size:
                raise ProofDecodeError(f"index {index} is outside the tree")
            previous = index
        for level in self.nodes:
            for side, sibling in level:
                if side not in _POSITIONS:
                    raise ProofDecodeError(f"unknown proof position {side!r}")
                if len(sibling) != DIGEST_BYTES:
                    raise ProofDecodeError("proof sibling must be 32 bytes")
        if len(self.nodes) != _level_count(self.tree_size) - 1:
            raise ProofDecodeError("node level count does not match the tree size")

    def verify(self, root: bytes | str) -> bool:
        return verify_multi_inclusion(self.indices, self.leaves, self.nodes, root, self.tree_size)

    def to_wire(self) -> dict[str, Any]:
        return {
            "indices": list(self.indices),
            "leaves": [leaf.hex() for leaf in self.leaves],
            "tree_size": self.tree_size,
            "nodes": [
                [[side, sibling.hex()] for side, sibling in level]
                for level in self.nodes
            ],
        }

    @classmethod
    def from_wire(cls, data: Mapping[str, Any]) -> MerkleMultiProof:
        try:
            raw_indices = data["indices"]
            raw_leaves = data["leaves"]
            raw_nodes = data["nodes"]
            size = int(data["tree_size"])
            indices = tuple(int(item) for item in raw_indices)
            leaves = tuple(bytes.fromhex(str(item)) for item in raw_leaves)
            levels: list[tuple[tuple[str, bytes], ...]] = []
            for level in raw_nodes:
                steps: list[tuple[str, bytes]] = []
                for side, sibling in level:
                    steps.append((str(side), bytes.fromhex(str(sibling))))
                levels.append(tuple(steps))
        except (KeyError, TypeError, ValueError) as exc:
            raise ProofDecodeError(f"multi-proof wire data is malformed: {exc}") from exc
        return cls(leaves, indices, tuple(levels), size)


def verify_multi_inclusion(
    indices: Sequence[int],
    leaves: Sequence[str | bytes],
    level_nodes: Sequence[Sequence[Sequence[Any]]],
    root: bytes | str,
    tree_size: int,
) -> bool:
    """Check a multi-leaf inclusion proof. Never raises; bad input is False.

    The verifier rebuilds level sizes from ``tree_size`` (promotion shape),
    replays the proof-generation discipline to consume sibling nodes in a
    deterministic order, and requires every emitted node to be consumed.
    A node with the wrong side label, a stray extra node, a duplicated index
    or an index outside the tree all produce False.
    """
    try:
        if isinstance(tree_size, bool) or not isinstance(tree_size, int) or tree_size < 1:
            return False
        if len(indices) != len(leaves):
            return False
        leaf_map: dict[int, bytes] = {}
        for index, leaf in zip(indices, leaves):
            if isinstance(index, bool) or not isinstance(index, int):
                return False
            if index in leaf_map:
                return False
            if not 0 <= index < tree_size:
                return False
            leaf_map[index] = leaf_hash(normalise_leaf(leaf))
        if not leaf_map:
            return False
        sizes = [tree_size]
        while sizes[-1] > 1:
            sizes.append((sizes[-1] + 1) // 2)
        if len(level_nodes) != len(sizes) - 1:
            return False
        hashes: dict[tuple[int, int], bytes] = {
            (0, index): value for index, value in leaf_map.items()
        }
        positions: set[int] = set(leaf_map)
        for level_index in range(len(sizes) - 1):
            nodes = level_nodes[level_index]
            consumed = 0
            next_positions: set[int] = set()
            for pos in sorted(positions):
                next_positions.add(pos >> 1)
                sibling = pos ^ 1
                if sibling in positions:
                    continue
                if sibling >= sizes[level_index]:
                    continue
                if consumed >= len(nodes):
                    return False
                step = nodes[consumed]
                consumed += 1
                if not isinstance(step, (list, tuple)) or len(step) != 2:
                    return False
                side, sibling_value = step
                expected = POSITION_RIGHT if pos % 2 == 0 else POSITION_LEFT
                if side != expected:
                    return False
                hashes[(level_index, sibling)] = _digest_bytes(sibling_value)
            if consumed != len(nodes):
                return False
            for parent in sorted(next_positions):
                left = parent * 2
                right = left + 1
                h_left = hashes.get((level_index, left))
                h_right = hashes.get((level_index, right))
                if h_left is not None and h_right is not None:
                    hashes[(level_index + 1, parent)] = node_hash(h_left, h_right)
                elif h_left is not None and right >= sizes[level_index]:
                    hashes[(level_index + 1, parent)] = h_left
                else:
                    return False
            positions = next_positions
        if positions != {0}:
            return False
        expected_root = _digest_bytes(root)
        return hmac.compare_digest(hashes.get((len(sizes) - 1, 0), b""), expected_root)
    except Exception:
        return False


# ==============================================================================
# SINGLE-PROOF VERIFICATION
# ==============================================================================

def verify_merkle_proof(
    leaf: str | bytes,
    proof: Sequence[tuple[str, Any]],
    root: bytes | str,
) -> bool:
    """Check an inclusion proof. Never raises; any malformed input is False.

    Each proof step is (side, sibling), where side is "L" or "R" and sibling
    is 32 bytes or 64 hex characters. Hex parse errors, wrong digest lengths,
    unknown sides and library exceptions all produce False.
    """
    try:
        current = leaf_hash(normalise_leaf(leaf))
        for side, sibling_value in proof:
            if side not in _POSITIONS:
                _record(_MERKLE_TOTAL, op="verify", outcome="bad_position")
                return False
            sibling = _digest_bytes(sibling_value)
            if side == POSITION_LEFT:
                current = node_hash(sibling, current)
            else:
                current = node_hash(current, sibling)
        expected = _digest_bytes(root)
        matched = hmac.compare_digest(current, expected)
    except Exception:
        _record(_MERKLE_TOTAL, op="verify", outcome="rejected")
        return False
    _record(_MERKLE_TOTAL, op="verify", outcome="ok" if matched else "mismatch")
    return matched


# ==============================================================================
# EPOCH CLOCK AND FRESHNESS POLICY
#
# Ledger 4.3: a batch belongs to one epoch day. The clock is the only place
# that decides which day a timestamp falls in, so batching and verification
# cannot disagree about day boundaries.
# ==============================================================================

class EpochClock:
    """Wall-clock to epoch-day conversions."""

    @staticmethod
    def day_from_timestamp(timestamp: int) -> int:
        if isinstance(timestamp, bool) or not isinstance(timestamp, int):
            raise EpochDayError("timestamp must be an integer count of seconds")
        if timestamp < 0:
            raise EpochDayError(f"timestamp {timestamp} predates the epoch")
        return timestamp // SECONDS_PER_DAY

    @staticmethod
    def day_from_wall_clock(seconds: float | None = None) -> int:
        now = time.time() if seconds is None else seconds
        if isinstance(now, bool) or not isinstance(now, (int, float)):
            raise EpochDayError("wall clock seconds must be numeric")
        if now < 0:
            raise EpochDayError(f"wall clock {now} predates the epoch")
        return int(now) // SECONDS_PER_DAY

    @staticmethod
    def day_start(day: int) -> int:
        return _validate_epoch_day(day) * SECONDS_PER_DAY

    @staticmethod
    def day_bounds(day: int) -> tuple[int, int]:
        start = EpochClock.day_start(day)
        return start, start + SECONDS_PER_DAY - 1


@dataclass(frozen=True)
class EpochPolicy:
    """Freshness window for epoch days (Ledger 4.3 and 6.4)."""

    max_age_days: int = 3

    def __post_init__(self) -> None:
        if isinstance(self.max_age_days, bool) or not isinstance(self.max_age_days, int):
            raise EpochDayError("max_age_days must be an integer")
        if self.max_age_days < 0:
            raise EpochDayError("max_age_days cannot be negative")

    def check_day(self, epoch_day: int, now_day: int | None = None) -> bool:
        try:
            day = _validate_epoch_day(epoch_day)
            current = (
                EpochClock.day_from_wall_clock()
                if now_day is None
                else _validate_epoch_day(now_day)
            )
        except EpochDayError:
            return False
        return current - self.max_age_days <= day <= current

    def reasons(self, epoch_day: int, now_day: int | None = None) -> list[str]:
        if self.check_day(epoch_day, now_day):
            return []
        return [
            f"epoch day {epoch_day} is outside the {self.max_age_days}-day freshness window"
        ]


# ==============================================================================
# BATCH ROOT BINDING AND VALIDATION
# ==============================================================================

def _batch_root(batch_id: str, epoch_day: int, tree_root: bytes) -> bytes:
    """Bind the tree root to the batch name and epoch day.

    The batch name is length-prefixed with two bytes, the epoch day is eight
    bytes big-endian, and the tree root is fixed-width. The encoding is
    unambiguous, so the batch root can be recomputed from the receipt list
    together with the batch identity.
    """
    name = batch_id.encode("utf-8")
    return hashlib.sha256(
        DOMAIN_BATCH
        + len(name).to_bytes(2, "big")
        + name
        + epoch_day.to_bytes(8, "big")
        + tree_root
    ).digest()


def _validate_batch_id(batch_id: Any) -> str:
    if not isinstance(batch_id, str) or BATCH_ID_PATTERN.fullmatch(batch_id) is None:
        raise BatchIdError(
            "batch_id must be 1-128 characters of letters, digits, dot, dash or underscore"
        )
    return batch_id


def _validate_epoch_day(epoch_day: Any) -> int:
    if isinstance(epoch_day, bool) or not isinstance(epoch_day, int):
        raise EpochDayError("epoch_day must be an integer")
    if not 0 <= epoch_day <= _MAX_EPOCH_DAY:
        raise EpochDayError(f"epoch_day {epoch_day} is out of range")
    return epoch_day


# ==============================================================================
# MERKLE BATCH
# ==============================================================================

class MerkleBatch:
    """A named, ordered set of receipt digests with one reproducible root.

    Digests are kept in insertion order and the order is part of the root.
    Two batches with the same receipts in a different order have different
    roots. Adding the same digest twice is refused, because a receipt that
    appears twice in a batch is a replay.
    """

    def __init__(self, batch_id: str, epoch_day: int) -> None:
        self.batch_id = _validate_batch_id(batch_id)
        self.epoch_day = _validate_epoch_day(epoch_day)
        self._digests: list[bytes] = []
        self._seen: set[bytes] = set()
        self._tree: MerkleTree | None = None

    @classmethod
    def for_day(cls, epoch_day: int) -> MerkleBatch:
        """Build the canonical batch for one epoch day: ``day-<epoch_day>``."""
        day = _validate_epoch_day(epoch_day)
        return cls(f"day-{day}", day)

    def add(self, receipt: ReceiptDigest | bytes | str) -> int:
        digest = receipt.digest() if isinstance(receipt, ReceiptDigest) else _digest_bytes(receipt)
        if digest in self._seen:
            _record(_BATCH_TOTAL, op="add", outcome="duplicate")
            raise DuplicateReceiptError("receipt digest is already in this batch")
        self._seen.add(digest)
        self._digests.append(digest)
        self._tree = None
        _record(_BATCH_TOTAL, op="add", outcome="ok")
        return len(self._digests) - 1

    def extend(self, receipts: Iterable[ReceiptDigest | bytes | str]) -> None:
        for receipt in receipts:
            self.add(receipt)

    def _tree_for(self) -> MerkleTree:
        if self._tree is None:
            self._tree = MerkleTree(self._digests)
        return self._tree

    @property
    def tree_root(self) -> bytes:
        return self._tree_for().root

    def root(self) -> bytes:
        return _batch_root(self.batch_id, self.epoch_day, self.tree_root)

    def root_hex(self) -> str:
        return self.root().hex()

    def proof(self, index: int) -> list[tuple[str, bytes]]:
        return self._tree_for().get_proof(index)

    def multi_proof(self, indices: Iterable[int]) -> MerkleMultiProof:
        return self._tree_for().multi_proof(indices)

    def verify(self, digest: bytes | str, steps: Sequence[tuple[str, Any]]) -> bool:
        """Check that a digest is in this batch's tree using the given steps."""
        try:
            leaf = _digest_bytes(digest)
        except Exception:
            _record(_BATCH_TOTAL, op="verify", outcome="rejected")
            return False
        ok = verify_merkle_proof(leaf, steps, self.tree_root)
        _record(_BATCH_TOTAL, op="verify", outcome="ok" if ok else "invalid")
        return ok

    def manifest(self) -> dict[str, Any]:
        """Everything needed to recompute the root from the receipt list alone."""
        return {
            "version": 1,
            "batch_id": self.batch_id,
            "epoch_day": self.epoch_day,
            "count": len(self._digests),
            "digests": [item.hex() for item in self._digests],
            "tree_root": self.tree_root.hex(),
            "batch_root": self.root_hex(),
        }

    @classmethod
    def from_manifest(cls, data: Mapping[str, Any]) -> MerkleBatch:
        """Rebuild a batch and refuse it if the recorded roots disagree."""
        batch = cls(str(data.get("batch_id", "")), data.get("epoch_day", -1))
        for item in data.get("digests", []):
            batch.add(item)
        if data.get("count") not in (None, len(batch)):
            _record(_BATCH_TOTAL, op="restore", outcome="count_mismatch")
            raise BatchRootMismatchError("manifest count does not match its digest list")
        recorded = data.get("batch_root")
        if recorded is not None and recorded != batch.root_hex():
            _record(_BATCH_TOTAL, op="restore", outcome="root_mismatch")
            _log.warning("batch.root_mismatch", batch_id=batch.batch_id)
            raise BatchRootMismatchError("manifest batch_root does not match its digests")
        _record(_BATCH_TOTAL, op="restore", outcome="ok")
        return batch

    def __len__(self) -> int:
        return len(self._digests)

    def __iter__(self) -> Iterator[bytes]:
        return iter(list(self._digests))

    def __repr__(self) -> str:
        return (
            f"MerkleBatch(batch_id={self.batch_id!r}, "
            f"epoch_day={self.epoch_day}, count={len(self)})"
        )


# ==============================================================================
# SIGNED BATCH MANIFESTS
#
# A manifest is self-describing; a signed manifest is a manifest plus the
# ML-DSA-87 signature over its domain-tagged canonical encoding. Verifiers
# recompute the batch from the digest list first, so a signature can never
# vouch for a manifest whose own roots are inconsistent.
# ==============================================================================

def manifest_payload_bytes(manifest: Mapping[str, Any]) -> bytes:
    """Domain-tagged canonical encoding of a batch manifest."""
    missing = [key for key in REQUIRED_MANIFEST_KEYS if key not in manifest]
    if missing:
        raise ManifestShapeError(f"manifest is missing keys: {', '.join(missing)}")
    if manifest.get("version") != 1:
        raise ManifestShapeError(f"unsupported manifest version {manifest.get('version')!r}")
    return DOMAIN_SIGNED_MANIFEST + canonical_json_bytes(dict(manifest))


@dataclass(frozen=True)
class SignedBatchManifest:
    """A batch manifest together with the signature that commits to it."""

    manifest: Mapping[str, Any]
    signature: bytes
    public_key: bytes
    fingerprint: str
    algorithm: str = ALGORITHM_NAME

    def __post_init__(self) -> None:
        if self.algorithm != ALGORITHM_NAME:
            raise EnvelopeMismatchError(f"unexpected algorithm {self.algorithm!r}")
        require_signature(self.signature)
        require_public_key(self.public_key)
        if not KeyFingerprint(self.fingerprint).matches(self.public_key):
            raise EnvelopeMismatchError("manifest fingerprint does not match its public key")
        manifest_payload_bytes(self.manifest)
        object.__setattr__(self, "manifest", dict(self.manifest))

    def payload_bytes(self) -> bytes:
        return manifest_payload_bytes(self.manifest)

    def verify(self, public_key: bytes | str | None = None) -> bool:
        """Re-derive the batch, then check the signature over the payload."""
        try:
            MerkleBatch.from_manifest(self.manifest)
        except MerkleError:
            _record(_BATCH_TOTAL, op="verify_signed_manifest", outcome="manifest_inconsistent")
            return False
        key = self.public_key if public_key is None else public_key
        ok = PQCSigner.verify_message(self.payload_bytes(), self.signature, key)
        _record(_BATCH_TOTAL, op="verify_signed_manifest", outcome="ok" if ok else "invalid")
        return ok

    def to_dict(self) -> dict[str, Any]:
        return {
            "manifest": dict(self.manifest),
            "algorithm": self.algorithm,
            "signature": self.signature.hex(),
            "public_key": self.public_key.hex(),
            "fingerprint": self.fingerprint,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SignedBatchManifest:
        manifest = data.get("manifest")
        if not isinstance(manifest, Mapping):
            raise ManifestShapeError("signed manifest payload must be a mapping")
        signature = _decode_hex(data.get("signature"), "signature", SignatureEncodingError)
        public = _decode_hex(data.get("public_key"), "public key", PublicKeyEncodingError)
        return cls(
            manifest,
            signature,
            public,
            str(data.get("fingerprint")),
            str(data.get("algorithm", ALGORITHM_NAME)),
        )


def sign_batch_manifest(batch: MerkleBatch, signer: PQCSigner) -> SignedBatchManifest:
    """Sign a batch's manifest with the given signer."""
    manifest = batch.manifest()
    signature_hex = signer.sign(manifest_payload_bytes(manifest))
    envelope = SignedBatchManifest(
        manifest,
        bytes.fromhex(signature_hex),
        signer.public_key_bytes,
        KeyFingerprint(signer.fingerprint),
    )
    _log.info(
        "batch.manifest_signed",
        batch_id=batch.batch_id,
        fingerprint=signer.fingerprint,
    )
    return envelope


# ==============================================================================
# ANCHOR RECORDS AND THE VERIFICATION POLICY
#
# The anchoring worker only ever sees the 32-byte batch root. AnchorRecord is
# the full statement it stores: the root, the batch identity, the receipt
# count and the signature over the root under the anchor context. Ledger 6.4
# is enforced by VerificationPolicy before any cryptographic work happens.
# ==============================================================================

@dataclass(frozen=True)
class AnchorRecord:
    """A signed statement that one batch root is ready to be anchored."""

    batch_id: str
    epoch_day: int
    count: int
    batch_root_hex: str
    signature_hex: str
    public_key_hex: str
    fingerprint: str
    algorithm: str = ALGORITHM_NAME
    created_at: int = 0

    def __post_init__(self) -> None:
        _validate_batch_id(self.batch_id)
        _validate_epoch_day(self.epoch_day)
        if isinstance(self.count, bool) or not isinstance(self.count, int) or self.count < 0:
            raise AnchorRecordError("count must be a non-negative integer")
        root = _digest_bytes(self.batch_root_hex)
        object.__setattr__(self, "batch_root_hex", root.hex())
        signature = _decode_wire(
            self.signature_hex,
            SIGNATURE_BYTES,
            "signature",
            SignatureLengthError,
            SignatureEncodingError,
        )
        object.__setattr__(self, "signature_hex", signature.hex())
        public = _decode_wire(
            self.public_key_hex,
            PUBLIC_KEY_BYTES,
            "public key",
            PublicKeyLengthError,
            PublicKeyEncodingError,
        )
        object.__setattr__(self, "public_key_hex", public.hex())
        if not isinstance(self.fingerprint, str) or FINGERPRINT_PATTERN.fullmatch(self.fingerprint) is None:
            raise AnchorRecordError("fingerprint must be 16 lowercase hex characters")
        if self.algorithm != ALGORITHM_NAME:
            raise AnchorRecordError(f"unexpected algorithm {self.algorithm!r}")
        if not KeyFingerprint(self.fingerprint).matches(public):
            raise EnvelopeMismatchError("anchor fingerprint does not match its public key")
        if (
            isinstance(self.created_at, bool)
            or not isinstance(self.created_at, int)
            or self.created_at < 0
        ):
            raise AnchorRecordError("created_at must be a non-negative integer")

    def batch_root(self) -> bytes:
        return bytes.fromhex(self.batch_root_hex)

    def verify(self, public_key: bytes | str | None = None) -> bool:
        """Check the anchor signature over the batch root under the anchor context."""
        key = self.public_key_hex if public_key is None else public_key
        return PQCSigner.verify_signature_static(
            self.batch_root(), self.signature_hex, key, ANCHOR_CONTEXT
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "epoch_day": self.epoch_day,
            "count": self.count,
            "batch_root": self.batch_root_hex,
            "algorithm": self.algorithm,
            "signature": self.signature_hex,
            "public_key": self.public_key_hex,
            "fingerprint": self.fingerprint,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AnchorRecord:
        try:
            return cls(
                batch_id=str(data["batch_id"]),
                epoch_day=int(data["epoch_day"]),
                count=int(data["count"]),
                batch_root_hex=str(data["batch_root"]),
                signature_hex=str(data["signature"]),
                public_key_hex=str(data["public_key"]),
                fingerprint=str(data["fingerprint"]),
                algorithm=str(data.get("algorithm", ALGORITHM_NAME)),
                created_at=int(data.get("created_at", 0)),
            )
        except KeyError as exc:
            raise AnchorRecordError(f"anchor record is missing key {exc.args[0]!r}") from exc
        except (TypeError, ValueError) as exc:
            raise AnchorRecordError(f"anchor record field is malformed: {exc}") from exc


def anchor_batch(
    batch: MerkleBatch,
    signer: PQCSigner,
    created_at: int | None = None,
) -> AnchorRecord:
    """Sign a batch root under the anchor context and wrap it in a record."""
    root = batch.root()
    signature_hex = signer.sign(root, ANCHOR_CONTEXT)
    record = AnchorRecord(
        batch_id=batch.batch_id,
        epoch_day=batch.epoch_day,
        count=len(batch),
        batch_root_hex=root.hex(),
        signature_hex=signature_hex,
        public_key_hex=signer.public_key_hex,
        fingerprint=signer.fingerprint,
        created_at=int(time.time()) if created_at is None else int(created_at),
    )
    _log.info(
        "batch.anchored",
        batch_id=batch.batch_id,
        epoch_day=batch.epoch_day,
        fingerprint=signer.fingerprint,
    )
    return record


@dataclass(frozen=True)
class VerificationPolicy:
    """Ledger 6.4: what an anchor or envelope must satisfy before crypto runs.

    ``allowed_fingerprints`` empty means "any known key shape"; listing keys
    pins verification to a specific custody generation. ``max_age_seconds``
    only applies to records that claim a creation time; a record with
    ``created_at == 0`` makes no freshness claim and is not judged on age.
    """

    allowed_fingerprints: frozenset[str] = frozenset()
    max_age_seconds: int | None = None
    min_count: int = 1
    enforce_algorithm: bool = True

    def __post_init__(self) -> None:
        if self.max_age_seconds is not None and (
            isinstance(self.max_age_seconds, bool)
            or not isinstance(self.max_age_seconds, int)
            or self.max_age_seconds < 0
        ):
            raise ValueError("max_age_seconds must be a non-negative integer or None")
        if isinstance(self.min_count, bool) or not isinstance(self.min_count, int) or self.min_count < 0:
            raise ValueError("min_count must be a non-negative integer")
        for fingerprint in self.allowed_fingerprints:
            if not isinstance(fingerprint, str) or FINGERPRINT_PATTERN.fullmatch(fingerprint) is None:
                raise ValueError(
                    "allowed_fingerprints must contain 16 lowercase hex characters"
                )

    def check_envelope(
        self,
        envelope: SignatureEnvelope,
        now: int | None = None,
    ) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        if self.enforce_algorithm and envelope.algorithm != ALGORITHM_NAME:
            reasons.append(f"algorithm {envelope.algorithm!r} is not {ALGORITHM_NAME!r}")
        if self.allowed_fingerprints and envelope.fingerprint.value not in self.allowed_fingerprints:
            reasons.append(
                f"fingerprint {envelope.fingerprint.value} is not on the allow-list"
            )
        if self.max_age_seconds is not None and envelope.created_at > 0:
            current = int(time.time()) if now is None else int(now)
            age = current - envelope.created_at
            if age > self.max_age_seconds:
                reasons.append(
                    f"signature is stale: age {age}s exceeds limit {self.max_age_seconds}s"
                )
        return (not reasons), reasons

    def check_anchor(
        self,
        record: AnchorRecord,
        now: int | None = None,
    ) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        if self.enforce_algorithm and record.algorithm != ALGORITHM_NAME:
            reasons.append(f"algorithm {record.algorithm!r} is not {ALGORITHM_NAME!r}")
        if self.allowed_fingerprints and record.fingerprint not in self.allowed_fingerprints:
            reasons.append(f"fingerprint {record.fingerprint} is not on the allow-list")
        if record.count < self.min_count:
            reasons.append(
                f"batch holds {record.count} receipts, policy requires at least {self.min_count}"
            )
        if self.max_age_seconds is not None and record.created_at > 0:
            current = int(time.time()) if now is None else int(now)
            age = current - record.created_at
            if age > self.max_age_seconds:
                reasons.append(
                    f"signature is stale: age {age}s exceeds limit {self.max_age_seconds}s"
                )
        return (not reasons), reasons


def verify_anchor_record(
    record: AnchorRecord,
    policy: VerificationPolicy | None = None,
    now: int | None = None,
) -> tuple[bool, list[str]]:
    """Run the policy, then the cryptography, and merge the reasons."""
    active_policy = policy if policy is not None else VerificationPolicy()
    ok, reasons = active_policy.check_anchor(record, now)
    if not PQCSigner.verify_signature_static(
        record.batch_root(),
        record.signature_hex,
        record.public_key_hex,
        ANCHOR_CONTEXT,
    ):
        reasons = list(reasons) + ["signature does not verify under the recorded public key"]
        ok = False
    return ok, reasons


# ==============================================================================
# THE SIGNER
# ==============================================================================

class PQCSigner:
    """The one ML-DSA-87 signer in the source tree.

    Construction requires a 32-byte seed. ``private_bytes_raw()`` on the
    library key returns that seed, not the expanded secret key, which is why
    custody stores the seed. The signer keeps only the library key object and
    the public key bytes. The seed is not retained as an attribute.

    ML-DSA signing is randomized. Signing the same message twice produces two
    different valid signatures, so tests and caches must not compare
    signatures byte-for-byte.
    """

    __slots__ = ("_key", "_public_raw", "_fingerprint", "_retired")

    def __init__(self, seed_hex: str | None = None) -> None:
        if seed_hex is None:
            seed_hex = os.environ.get(KEY_ENV_VAR, "").strip()
        if not seed_hex:
            raise MissingKeyError(
                f"{KEY_ENV_VAR} is not set; the signer needs a seed and has no default"
            )
        seed = require_seed(_decode_hex(seed_hex, "signing seed", MalformedSeedError))
        self._key = mldsa.MLDSA87PrivateKey.from_seed_bytes(seed)
        self._public_raw = require_public_key(self._key.public_key().public_bytes_raw())
        self._fingerprint = KeyFingerprint.from_public_key(self._public_raw).value
        self._retired: list[str] = []

    @classmethod
    def from_seed(cls, seed_hex: str) -> PQCSigner:
        if not seed_hex:
            raise MissingKeyError("from_seed needs a non-empty seed")
        return cls(seed_hex)

    @classmethod
    def from_env(cls) -> PQCSigner:
        return cls(None)

    @property
    def public_key_bytes(self) -> bytes:
        return self._public_raw

    @property
    def public_key_hex(self) -> str:
        return self._public_raw.hex()

    @property
    def fingerprint(self) -> str:
        return self._fingerprint

    @property
    def retired_fingerprints(self) -> tuple[str, ...]:
        return tuple(self._retired)

    def sign(self, data: str | bytes | bytearray | memoryview, context: bytes | None = None) -> str:
        """Sign arbitrary data and return the signature as 9,254 hex characters.

        The length check runs on every call. A library that returned something
        other than 4,627 bytes would otherwise pass a short signature to the
        rest of the system.
        """
        message = _message_bytes(data)
        ctx = _check_context(context)
        started = time.perf_counter()
        try:
            signature = self._key.sign(message, ctx)
        except Exception as exc:
            _record(_SIGN_TOTAL, outcome="error")
            raise SigningFailedError(
                f"{ALGORITHM_NAME} signing failed: {type(exc).__name__}"
            ) from exc
        _record_time(_SIGN_SECONDS, time.perf_counter() - started)
        if len(signature) != SIGNATURE_BYTES:
            _record(_SIGN_TOTAL, outcome="bad_length")
            _log.error("pqc.signature_length", got=len(signature), want=SIGNATURE_BYTES)
            raise SignatureLengthError(
                f"signature is {len(signature)} bytes, expected {SIGNATURE_BYTES}"
            )
        _record(_SIGN_TOTAL, outcome="ok")
        return signature.hex()

    def sign_payload(
        self,
        digest: bytes | str,
        context: bytes | None = None,
    ) -> dict[str, str]:
        """Sign a 32-byte receipt digest and return the wire payload."""
        message = _digest_bytes(digest)
        return {
            "algorithm": ALGORITHM_NAME,
            "signature": self.sign(message, context),
            "public_key": self.public_key_hex,
            "fingerprint": self._fingerprint,
        }

    def signature_envelope(
        self,
        digest: bytes | str,
        context: bytes | None = None,
        created_at: int | None = None,
    ) -> SignatureEnvelope:
        message = _digest_bytes(digest)
        signature = bytes.fromhex(self.sign(message, context))
        return SignatureEnvelope(
            signature,
            self._public_raw,
            KeyFingerprint(self._fingerprint),
            ALGORITHM_NAME,
            0 if created_at is None else int(created_at),
        )

    @staticmethod
    def verify_signature_static(
        digest: bytes | str,
        sig: bytes | str,
        pub_key: bytes | str,
        context: bytes | None = None,
    ) -> bool:
        """Verify a signature over a 32-byte digest. Returns False on any failure."""
        try:
            message = _digest_bytes(digest)
        except Exception:
            _record(_VERIFY_TOTAL, outcome="bad_digest")
            return False
        return _verify_core(message, sig, pub_key, context)

    @staticmethod
    def verify_message(
        data: str | bytes | bytearray | memoryview,
        sig: bytes | str,
        pub_key: bytes | str,
        context: bytes | None = None,
    ) -> bool:
        """Verify a signature over arbitrary data. Returns False on any failure."""
        try:
            message = _message_bytes(data)
        except Exception:
            _record(_VERIFY_TOTAL, outcome="bad_data")
            return False
        return _verify_core(message, sig, pub_key, context)

    def verify_signature(
        self,
        digest: bytes | str,
        sig: bytes | str,
        context: bytes | None = None,
    ) -> bool:
        return PQCSigner.verify_signature_static(digest, sig, self._public_raw, context)

    def rotate(self, new_seed_hex: str) -> PQCSigner:
        """Replace this signer's key in place and return self.

        The previous fingerprint moves to retired_fingerprints. Keys that
        signed earlier receipts stay verifiable through a KeyRing or the
        citadel_keys history, not through this object.
        """
        if not new_seed_hex:
            raise RotationError("rotation needs an explicit new seed")
        replacement = PQCSigner(new_seed_hex)
        if replacement._fingerprint == self._fingerprint:
            raise RotationError("new seed produces the current key")
        self._retired.append(self._fingerprint)
        self._key = replacement._key
        self._public_raw = replacement._public_raw
        self._fingerprint = replacement._fingerprint
        _log.info("pqc.rotated", fingerprint=self._fingerprint)
        return self

    def __repr__(self) -> str:
        return f"PQCSigner(algorithm={ALGORITHM_NAME}, fingerprint={self._fingerprint!r})"


def _verify_core(message: bytes, sig: Any, pub: Any, context: Any) -> bool:
    label = "rejected"
    try:
        signature = _decode_wire(
            sig, SIGNATURE_BYTES, "signature", SignatureLengthError, SignatureEncodingError
        )
        public = _decode_wire(
            pub, PUBLIC_KEY_BYTES, "public key", PublicKeyLengthError, PublicKeyEncodingError
        )
        ctx = _check_context(context)
        key = mldsa.MLDSA87PublicKey.from_public_bytes(public)
        key.verify(signature, message, ctx)
        label = "ok"
    except (SignatureLengthError, PublicKeyLengthError):
        label = "bad_length"
    except (SignatureEncodingError, PublicKeyEncodingError):
        label = "bad_encoding"
    except InvalidSignature:
        label = "invalid"
    except Exception:
        label = "rejected"
    _record(_VERIFY_TOTAL, outcome=label)
    return label == "ok"


# ==============================================================================
# KEY REGISTRY (citadel_keys)
# ==============================================================================

@dataclass(frozen=True)
class KeyRecord:
    """One row of citadel_keys, with the public key kept as hex."""

    mech: str
    public_key: str
    fingerprint: str
    created_at: int
    retired_at: int | None

    @property
    def active(self) -> bool:
        return self.retired_at is None

    @classmethod
    def from_row(cls, row: Sequence[Any]) -> KeyRecord:
        mech, public_key, fingerprint, created_at, retired_at = tuple(row)
        return cls(
            mech=str(mech),
            public_key=str(public_key),
            fingerprint=str(fingerprint),
            created_at=int(created_at),
            retired_at=None if retired_at is None else int(retired_at),
        )


_SELECT_ACTIVE = (
    "SELECT mech, public_key, fingerprint, created_at, retired_at "
    "FROM citadel_keys WHERE mech = :mech AND retired_at IS NULL "
    "ORDER BY created_at DESC LIMIT 1"
)

_SELECT_HISTORY = (
    "SELECT mech, public_key, fingerprint, created_at, retired_at "
    "FROM citadel_keys WHERE mech = :mech "
    "ORDER BY created_at ASC, fingerprint ASC"
)

_RETIRE_ACTIVE = (
    "UPDATE citadel_keys SET retired_at = :now "
    "WHERE mech = :mech AND retired_at IS NULL"
)

_RETIRE_ONE = (
    "UPDATE citadel_keys SET retired_at = :now "
    "WHERE mech = :mech AND fingerprint = :fingerprint AND retired_at IS NULL"
)

_INSERT_KEY = (
    "INSERT INTO citadel_keys (mech, public_key, fingerprint, created_at, retired_at) "
    "VALUES (:mech, :public_key, :fingerprint, :created_at, NULL)"
)

KEYS_TABLE: typing.Final = "citadel_keys"
KEYS_SCHEMA_COLUMNS: typing.Final = ("mech", "public_key", "fingerprint", "created_at", "retired_at")


class KeyRegistry:
    """Reads and writes the citadel_keys table through a caller-supplied session factory.

    This class does not import harmos.database. The caller decides which
    database and session it gets. Each method opens one session and closes
    it when done.
    """

    def __init__(self, session_factory: Callable[[], SessionLike]) -> None:
        self._session_factory = session_factory

    @staticmethod
    def schema_sql() -> str:
        return (
            "CREATE TABLE IF NOT EXISTS citadel_keys (\n"
            "    mech TEXT NOT NULL,\n"
            "    public_key TEXT NOT NULL,\n"
            "    fingerprint TEXT NOT NULL,\n"
            "    created_at INTEGER NOT NULL,\n"
            "    retired_at INTEGER\n"
            ")"
        )

    def active(self, mech: str) -> KeyRecord | None:
        with self._session_factory() as session:
            row = session.execute(_sql_text(_SELECT_ACTIVE), {"mech": mech}).first()
        return None if row is None else KeyRecord.from_row(row)

    def history(self, mech: str) -> list[KeyRecord]:
        with self._session_factory() as session:
            rows = session.execute(_sql_text(_SELECT_HISTORY), {"mech": mech}).all()
        return [KeyRecord.from_row(row) for row in rows]

    def register(
        self,
        mech: str,
        public_key_hex: str,
        created_at: int | None = None,
    ) -> KeyRecord:
        """Insert a new active key and retire the previous one for this mechanism.

        Both statements run in one transaction. A failure rolls back, so the
        mechanism is never left with no active key because of a partial write.
        """
        if not isinstance(mech, str) or MECH_PATTERN.fullmatch(mech) is None:
            raise KeyRegistryError("mech must be a lowercase identifier")
        raw = _decode_hex(public_key_hex, "public key", PublicKeyEncodingError)
        require_public_key(raw)
        fingerprint = KeyFingerprint.from_public_key(raw).value
        now = int(time.time()) if created_at is None else int(created_at)
        try:
            with self._session_factory() as session:
                try:
                    session.execute(_sql_text(_RETIRE_ACTIVE), {"mech": mech, "now": now})
                    session.execute(
                        _sql_text(_INSERT_KEY),
                        {
                            "mech": mech,
                            "public_key": public_key_hex.lower(),
                            "fingerprint": fingerprint,
                            "created_at": now,
                        },
                    )
                    session.commit()
                except Exception:
                    session.rollback()
                    raise
        except Exception as exc:
            _log.warning("registry.register_failed", mech=mech)
            raise KeyRegistryError(f"could not register a key for {mech!r}") from exc
        _log.info("registry.registered", mech=mech, fingerprint=fingerprint)
        return KeyRecord(mech, public_key_hex.lower(), fingerprint, now, None)

    def retire(self, mech: str, fingerprint: str, retired_at: int | None = None) -> bool:
        now = int(time.time()) if retired_at is None else int(retired_at)
        with self._session_factory() as session:
            try:
                result = session.execute(
                    _sql_text(_RETIRE_ONE),
                    {"mech": mech, "fingerprint": fingerprint, "now": now},
                )
                session.commit()
            except Exception:
                session.rollback()
                raise
        return bool(getattr(result, "rowcount", 0))


# ==============================================================================
# KEY RING
# ==============================================================================

class KeyRing:
    """Several signers with one active. Old keys stay available for verification.

    Rotation changes which key signs new receipts. It does not remove the old
    key from the ring, so receipts signed before the rotation still verify.
    """

    def __init__(self, signers: Iterable[PQCSigner] = ()) -> None:
        self._by_fingerprint: dict[str, PQCSigner] = {}
        self._order: list[str] = []
        self._active_fingerprint: str | None = None
        for signer in signers:
            self.add(signer)

    def add(self, signer: PQCSigner) -> str:
        if not isinstance(signer, PQCSigner):
            raise PQCSignerError("only PQCSigner instances can join a key ring")
        fingerprint = signer.fingerprint
        if fingerprint in self._by_fingerprint:
            return fingerprint
        self._by_fingerprint[fingerprint] = signer
        self._order.append(fingerprint)
        if self._active_fingerprint is None:
            self._active_fingerprint = fingerprint
        return fingerprint

    def get(self, fingerprint: str) -> PQCSigner:
        try:
            return self._by_fingerprint[fingerprint]
        except KeyError:
            raise UnknownFingerprintError(f"no key with fingerprint {fingerprint!r}") from None

    def activate(self, fingerprint: str) -> PQCSigner:
        signer = self.get(fingerprint)
        self._active_fingerprint = fingerprint
        _log.info("keyring.activated", fingerprint=fingerprint)
        return signer

    @property
    def active(self) -> PQCSigner:
        if self._active_fingerprint is None:
            raise KeyRingEmptyError("the key ring has no active signer")
        return self._by_fingerprint[self._active_fingerprint]

    def sign(self, data: str | bytes | bytearray | memoryview, context: bytes | None = None) -> str:
        return self.active.sign(data, context)

    def verify_which(
        self,
        digest: bytes | str,
        sig: bytes | str,
        context: bytes | None = None,
    ) -> str | None:
        """Return the fingerprint of the key that verifies, newest first, or None."""
        for fingerprint in reversed(self._order):
            signer = self._by_fingerprint[fingerprint]
            if PQCSigner.verify_signature_static(digest, sig, signer.public_key_bytes, context):
                return fingerprint
        return None

    def verify_any(
        self,
        digest: bytes | str,
        sig: bytes | str,
        context: bytes | None = None,
    ) -> bool:
        return self.verify_which(digest, sig, context) is not None

    def fingerprints(self) -> list[str]:
        return list(self._order)

    def snapshot(self) -> dict[str, Any]:
        return {
            "active": self._active_fingerprint,
            "keys": [
                {"fingerprint": fp, "public_key": self._by_fingerprint[fp].public_key_hex}
                for fp in self._order
            ],
        }

    def __len__(self) -> int:
        return len(self._order)

    def __contains__(self, fingerprint: object) -> bool:
        return fingerprint in self._by_fingerprint

    def __iter__(self) -> Iterator[PQCSigner]:
        return iter([self._by_fingerprint[fp] for fp in self._order])


# ==============================================================================
# KEY CUSTODY HELPERS
#
# Ledger 6.1. Seeds are 32 bytes from the OS CSPRNG, they enter memory only
# through SeedCustody, and custody wipes its copy on close. Nothing here can
# make a wiped seed come back; the best it can do is make the old bytes hard
# for a later reader to find in RAM.
# ==============================================================================

def generate_seed_hex() -> str:
    """A fresh 32-byte signing seed as 64 lowercase hex characters."""
    return os.urandom(SEED_BYTES).hex()


def validate_seed_hex(seed_hex: str) -> str:
    """Decode, length-check and re-encode a seed, returning canonical hex."""
    raw = require_seed(_decode_hex(seed_hex, "signing seed", MalformedSeedError))
    return raw.hex()


def load_seed_hex(seed_hex: str | None = None) -> str:
    """Resolve a seed from an explicit argument or the environment, or refuse.

    There is no generated fallback. A missing seed is an operational error,
    not an opportunity to invent a key nobody asked for.
    """
    if seed_hex is not None:
        if not isinstance(seed_hex, str):
            raise MalformedSeedError(f"seed must be hex text, not {type(seed_hex).__name__}")
        if not seed_hex:
            raise MissingKeyError("an empty seed was supplied")
        return validate_seed_hex(seed_hex)
    env_value = os.environ.get(KEY_ENV_VAR, "").strip()
    if not env_value:
        raise MissingKeyError(f"{KEY_ENV_VAR} is not set; no fallback seed exists")
    return validate_seed_hex(env_value)


def zeroize(buffer: bytearray) -> None:
    """Best-effort in-place overwrite of a mutable buffer.

    CPython cannot guarantee that the old bytes leave RAM; what this does
    guarantee is that the object the caller still holds no longer contains
    the secret. Writes go through a memoryview so the store cannot be folded
    away by a hypothetical optimiser.
    """
    if not isinstance(buffer, bytearray):
        raise TypeError(f"zeroize expects a bytearray, not {type(buffer).__name__}")
    if not buffer:
        return
    view = memoryview(buffer)
    try:
        for offset in range(len(buffer)):
            view[offset] = 0
    finally:
        view.release()


class SeedCustody:
    """Short-lived holder for a signing seed that wipes itself on close."""

    __slots__ = ("_seed", "_closed")

    def __init__(self, seed_hex: str | None = None) -> None:
        resolved = load_seed_hex(seed_hex)
        self._seed: bytes = require_seed(
            _decode_hex(resolved, "signing seed", MalformedSeedError)
        )
        self._closed = False

    def _require_open(self) -> None:
        if self._closed:
            raise CustodyClosedError("seed custody is closed and the seed has been wiped")

    def hex(self) -> str:
        self._require_open()
        return self._seed.hex()

    def make_signer(self) -> PQCSigner:
        self._require_open()
        return PQCSigner(self.hex())

    def close(self) -> None:
        if self._closed:
            return
        holder = bytearray(self._seed)
        zeroize(holder)
        self._seed = b""
        self._closed = True

    def __enter__(self) -> SeedCustody:
        self._require_open()
        return self

    def __exit__(self, *exc: object) -> bool:
        self.close()
        return False

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def __repr__(self) -> str:
        state = "closed" if self._closed else "open"
        return f"SeedCustody({state})"


# ==============================================================================
# BOUNDARY SWEEPS AND TAMPER HARNESS
# ==============================================================================

SIGNATURE_LENGTH_CASES: typing.Final = (0, 1, 4626, 4627, 4628, 9254)
PUBLIC_KEY_LENGTH_CASES: typing.Final = (0, 1, 2591, 2592, 2593)
SEED_LENGTH_CASES: typing.Final = (0, 1, 31, 32, 33)


def _guard_accepts(guard: Callable[[bytes], bytes], probe: bytes) -> bool:
    try:
        guard(probe)
    except Exception:
        return False
    return True


def _probe_signer() -> PQCSigner:
    return PQCSigner(os.urandom(SEED_BYTES).hex())


def sweep_signature_lengths(signer: PQCSigner | None = None) -> list[tuple[str, bool]]:
    """Check the signature length guard, and that verify rejects each length."""
    probe_signer = signer or _probe_signer()
    digest = hashlib.sha256(b"boundary sweep").digest()
    results: list[tuple[str, bool]] = []
    for size in SIGNATURE_LENGTH_CASES:
        accepted = _guard_accepts(require_signature, bytes(size))
        results.append((f"guard signature length {size}", accepted == (size == SIGNATURE_BYTES)))
        rejected = not PQCSigner.verify_signature_static(
            digest, bytes(size), probe_signer.public_key_bytes
        )
        results.append((f"verify rejects signature length {size}", rejected))
    return results


def sweep_public_key_lengths(signer: PQCSigner | None = None) -> list[tuple[str, bool]]:
    """Check the public key length guard across the boundary sizes."""
    probe_signer = signer or _probe_signer()
    digest = hashlib.sha256(b"boundary sweep").digest()
    results: list[tuple[str, bool]] = []
    for size in PUBLIC_KEY_LENGTH_CASES:
        accepted = _guard_accepts(require_public_key, bytes(size))
        results.append((f"guard public key length {size}", accepted == (size == PUBLIC_KEY_BYTES)))
        rejected = not PQCSigner.verify_signature_static(
            digest, probe_signer.sign(digest), bytes(size)
        )
        results.append((f"verify rejects public key length {size}", rejected))
    return results


def sweep_seed_lengths() -> list[tuple[str, bool]]:
    """Check the seed length guard. The constructor is not run on probe seeds."""
    results: list[tuple[str, bool]] = []
    for size in SEED_LENGTH_CASES:
        accepted = _guard_accepts(require_seed, bytes(size))
        results.append((f"guard seed length {size}", accepted == (size == SEED_BYTES)))
    return results


def tamper_every_signature_byte(
    digest: bytes,
    signature: bytes,
    public_key: bytes,
    context: bytes | None = None,
) -> tuple[int, int]:
    """Flip one bit at every signature offset. Returns (rejected, total)."""
    rejected = 0
    for offset in range(len(signature)):
        mutated = bytearray(signature)
        mutated[offset] ^= 0x01
        if not PQCSigner.verify_signature_static(digest, bytes(mutated), public_key, context):
            rejected += 1
    return rejected, len(signature)


def tamper_every_message_byte(
    message: bytes,
    signature: bytes,
    public_key: bytes,
    context: bytes | None = None,
) -> tuple[int, int]:
    """Flip one bit at every message offset. Returns (rejected, total)."""
    rejected = 0
    for offset in range(len(message)):
        mutated = bytearray(message)
        mutated[offset] ^= 0x80
        if not PQCSigner.verify_message(bytes(mutated), signature, public_key, context):
            rejected += 1
    return rejected, len(message)


def leaf_and_node_never_collide(samples: Iterable[bytes]) -> bool:
    """Confirm domain separation for 64-byte samples split into two child digests.

    The same 64 bytes must hash differently as a leaf and as an interior node.
    They must also differ from a plain SHA-256 of the same bytes, so that no
    context-free hash can be used to forge either kind.
    """
    for raw in samples:
        if len(raw) != 2 * DIGEST_BYTES:
            return False
        left, right = raw[:DIGEST_BYTES], raw[DIGEST_BYTES:]
        as_leaf = leaf_hash(raw)
        as_node = node_hash(left, right)
        if as_leaf == as_node or as_leaf == hashlib.sha256(raw).digest():
            return False
        if node_hash(left, right) == leaf_hash(left + right):
            return False
    return True


# ==============================================================================
# SELF-TEST FRAMEWORK
# ==============================================================================

_SELF_TEST_REGISTRY: list[tuple[str, Callable[[], str]]] = []


def _self_test(fn: Callable[[], str]) -> Callable[[], str]:
    _SELF_TEST_REGISTRY.append((fn.__name__.removeprefix("check_"), fn))
    return fn


@dataclass(frozen=True)
class SelfTestResult:
    """Outcome of a single embedded check."""

    name: str
    passed: bool
    detail: str = ""
    seconds: float = 0.0


@dataclass
class SelfTestReport:
    """Collected results of run_self_test()."""

    results: list[SelfTestResult] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed_count(self) -> int:
        return sum(1 for result in self.results if result.passed)

    @property
    def ok(self) -> bool:
        return self.total > 0 and self.passed_count == self.total

    def lines(self) -> list[str]:
        out: list[str] = []
        for result in self.results:
            status = "ok  " if result.passed else "FAIL"
            line = f"{status} {result.name}"
            if not result.passed and result.detail:
                line += f": {result.detail}"
            out.append(line)
        out.append(f"{self.passed_count}/{self.total} passed")
        return out


@contextlib.contextmanager
def _without_env(name: str) -> Iterator[None]:
    saved = os.environ.pop(name, None)
    try:
        yield
    finally:
        if saved is not None:
            os.environ[name] = saved


class _RecordingSession:
    """A stand-in session that records statements instead of running them."""

    def __init__(self, statements: list[str]) -> None:
        self._statements = statements

    def __enter__(self) -> _RecordingSession:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def execute(self, statement: Any, params: Mapping[str, Any] | None = None) -> _FakeResult:
        self._statements.append(str(statement))
        return _FakeResult()

    def commit(self) -> None:
        self._statements.append("COMMIT")

    def rollback(self) -> None:
        self._statements.append("ROLLBACK")


class _FakeResult:
    rowcount = 1

    def first(self) -> None:
        return None

    def all(self) -> list[Any]:
        return []


# ==============================================================================
# EMBEDDED SELF-TESTS
# ==============================================================================

@_self_test
def check_constants() -> str:
    _expect(SIGNATURE_BYTES == 4627, "signature size drifted")
    _expect(SIGNATURE_HEX_LEN == 9254, "signature hex size drifted")
    _expect(PUBLIC_KEY_BYTES == 2592, "public key size drifted")
    _expect(PUBLIC_KEY_HEX_LEN == 5184, "public key hex size drifted")
    _expect(SEED_BYTES == 32 and SEED_HEX_LEN == 64, "seed size drifted")
    _expect(EMPTY_ROOT == hashlib.sha256(DOMAIN_EMPTY).digest(), "EMPTY_ROOT not from empty domain")
    _expect(KEY_ENV_VAR == "HARMOS_PQC_PRIVATE_KEY", "environment variable renamed")
    _expect(SECONDS_PER_DAY == 86400, "day length drifted")
    return "sizes and empty domain as specified"


@_self_test
def check_signature_length_guards() -> str:
    failures = [name for name, passed in sweep_signature_lengths() if not passed]
    _expect(not failures, f"failed: {failures}")
    return f"{len(SIGNATURE_LENGTH_CASES) * 2} signature probes"


@_self_test
def check_public_key_length_guards() -> str:
    failures = [name for name, passed in sweep_public_key_lengths() if not passed]
    _expect(not failures, f"failed: {failures}")
    return f"{len(PUBLIC_KEY_LENGTH_CASES) * 2} public key probes"


@_self_test
def check_seed_length_guards() -> str:
    failures = [name for name, passed in sweep_seed_lengths() if not passed]
    _expect(not failures, f"failed: {failures}")
    return f"{len(SEED_LENGTH_CASES)} seed probes"


@_self_test
def check_missing_key_refused() -> str:
    with _without_env(KEY_ENV_VAR):
        try:
            PQCSigner()
        except MissingKeyError as exc:
            _expect(KEY_ENV_VAR in str(exc), "error does not name the environment variable")
        else:
            raise AssertionError("signer constructed without a key")
    try:
        PQCSigner("")
    except MissingKeyError:
        pass
    else:
        raise AssertionError("empty seed accepted")
    return "refused with and without environment key"


@_self_test
def check_sign_roundtrip() -> str:
    signer = _probe_signer()
    message = hashlib.sha256(b"roundtrip").digest()
    signature = signer.sign(message)
    _expect(len(signature) == SIGNATURE_HEX_LEN, "hex signature has wrong length")
    _expect(signer.verify_signature(message, signature), "valid signature rejected")
    return "9254 hex characters, verified"


@_self_test
def check_sign_is_randomised() -> str:
    signer = _probe_signer()
    message = hashlib.sha256(b"same message").digest()
    first, second = signer.sign(message), signer.sign(message)
    _expect(first != second, "two signatures of one message were identical")
    _expect(signer.verify_signature(message, first), "first signature rejected")
    _expect(signer.verify_signature(message, second), "second signature rejected")
    return "two distinct valid signatures"


@_self_test
def check_wrong_message() -> str:
    signer = _probe_signer()
    digest = hashlib.sha256(b"original").digest()
    other = hashlib.sha256(b"substitute").digest()
    signature = signer.sign(digest)
    _expect(not signer.verify_signature(other, signature), "signature verified for another message")
    return "substituted message rejected"


@_self_test
def check_wrong_context() -> str:
    signer = _probe_signer()
    digest = hashlib.sha256(b"context").digest()
    signature = signer.sign(digest, b"receipts")
    _expect(
        PQCSigner.verify_signature_static(digest, signature, signer.public_key_bytes, b"receipts"),
        "matching context rejected",
    )
    _expect(
        not PQCSigner.verify_signature_static(digest, signature, signer.public_key_bytes, b"other"),
        "wrong context accepted",
    )
    _expect(
        not PQCSigner.verify_signature_static(digest, signature, signer.public_key_bytes, None),
        "missing context accepted",
    )
    return "context binds the signature"


@_self_test
def check_seed_roundtrip() -> str:
    seed = os.urandom(SEED_BYTES).hex()
    first = PQCSigner(seed)
    second = PQCSigner.from_seed(seed)
    _expect(first.fingerprint == second.fingerprint, "same seed gave different fingerprints")
    _expect(first.public_key_hex == second.public_key_hex, "same seed gave different keys")
    digest = hashlib.sha256(b"seed").digest()
    _expect(first.verify_signature(digest, second.sign(digest)), "cross-instance signature rejected")
    return f"fingerprint {first.fingerprint} stable across instances"


@_self_test
def check_fail_closed_inputs() -> str:
    signer = _probe_signer()
    digest = hashlib.sha256(b"closed").digest()
    good = signer.sign(digest)
    pub = signer.public_key_hex
    bad_inputs = [
        ("non-hex signature", "zz" * (SIGNATURE_BYTES)),
        ("odd-length signature", good[:-1]),
        ("short signature", good[:-2]),
        ("none signature", None),
        ("integer signature", 12345),
        ("object public key", object()),
        ("short public key", pub[:-2]),
        ("none public key", None),
    ]
    for label, value in bad_inputs:
        sig_arg = value if "public" not in label else good
        pub_arg = pub if "public" not in label else value
        _expect(
            PQCSigner.verify_signature_static(digest, sig_arg, pub_arg) is False,
            f"{label} did not fail closed",
        )
    _expect(
        PQCSigner.verify_signature_static("not-hex-digest", good, pub) is False,
        "bad digest text did not fail closed",
    )
    return f"{len(bad_inputs) + 1} malformed inputs returned False"


@_self_test
def check_tamper_signature_bytes() -> str:
    signer = _probe_signer()
    digest = hashlib.sha256(b"tamper").digest()
    signature = bytes.fromhex(signer.sign(digest))
    rejected, total = tamper_every_signature_byte(digest, signature, signer.public_key_bytes)
    _expect(rejected == total, f"{total - rejected} of {total} altered signatures accepted")
    return f"all {total} byte positions rejected"


@_self_test
def check_tamper_message_bytes() -> str:
    signer = _probe_signer()
    message = b"receipt-body:" + os.urandom(36)
    signature = bytes.fromhex(signer.sign(message))
    rejected, total = tamper_every_message_byte(message, signature, signer.public_key_bytes)
    _expect(rejected == total, f"{total - rejected} of {total} altered messages accepted")
    return f"all {total} message positions rejected"


@_self_test
def check_merkle_proofs_all_indices() -> str:
    checked = 0
    for size in range(1, 34):
        leaves = [f"leaf-{i}" for i in range(size)]
        tree = MerkleTree(leaves)
        for index in range(size):
            proof = tree.get_proof(index)
            _expect(verify_merkle_proof(leaves[index], proof, tree.root), f"size {size} index {index}")
            checked += 1
    return f"{checked} proofs across sizes 1-33"


@_self_test
def check_merkle_tamper_detection() -> str:
    leaves = [f"t-{i}" for i in range(9)]
    tree = MerkleTree(leaves)
    proof = tree.get_proof(4)
    _expect(len(proof) >= 2, "proof unexpectedly short")
    side, sibling = proof[0]
    flipped = bytes([sibling[0] ^ 0x01]) + sibling[1:]
    _expect(not verify_merkle_proof(leaves[4], [(side, flipped)] + proof[1:], tree.root), "altered sibling accepted")
    swapped = [("R" if side == "L" else "L", sibling)] + proof[1:]
    _expect(not verify_merkle_proof(leaves[4], swapped, tree.root), "swapped side accepted")
    _expect(not verify_merkle_proof(leaves[5], proof, tree.root), "wrong leaf accepted")
    _expect(not verify_merkle_proof(leaves[4], [("X", sibling)] + proof[1:], tree.root), "unknown side accepted")
    return "sibling, side and leaf tampering rejected"


@_self_test
def check_odd_leaf_promotion() -> str:
    a, b, c = leaf_hash(b"a"), leaf_hash(b"b"), leaf_hash(b"c")
    tree = MerkleTree(["a", "b", "c"])
    _expect(tree.root == node_hash(node_hash(a, b), c), "three-leaf root is not promotion-shaped")
    duplicated = MerkleTree(["a", "b", "c", "c"])
    _expect(tree.root != duplicated.root, "odd leaf duplicated: CVE-2012-2459 shape")
    _expect(tree.get_proof(2) == [(POSITION_LEFT, node_hash(a, b))], "promoted leaf proof wrong")
    return "odd leaf promoted, not duplicated"


@_self_test
def check_empty_tree() -> str:
    tree = MerkleTree()
    _expect(tree.root == EMPTY_ROOT, "empty root is not EMPTY_ROOT")
    _expect(len(tree) == 0, "empty tree has length")
    for call in (lambda: tree.get_proof(0), lambda: MerkleTree(["x"]).get_proof(5)):
        try:
            call()
        except MerkleError:
            continue
        raise AssertionError("proof request did not raise")
    return "defined empty root; proofs refused"


@_self_test
def check_domain_separation() -> str:
    samples = [os.urandom(2 * DIGEST_BYTES) for _ in range(64)]
    _expect(leaf_and_node_never_collide(samples), "leaf and node digests collided")
    _expect(not leaf_and_node_never_collide([b"short"]), "wrong-size sample was accepted")
    return "64 samples, leaf, node and plain digests all distinct"


@_self_test
def check_batch_roundtrip() -> str:
    signer = _probe_signer()
    batch = MerkleBatch("day-20001", 20001)
    receipts = [
        ReceiptDigest(f"rcpt-{i}", os.urandom(8).hex(), "manifest-hash", f"leaf-{i}")
        for i in range(5)
    ]
    batch.extend(receipts)
    restored = MerkleBatch.from_manifest(batch.manifest())
    _expect(restored.root() == batch.root(), "restored batch root differs")
    steps = batch.proof(3)
    _expect(batch.verify(receipts[3].digest(), steps), "batch proof rejected")
    _expect(not batch.verify(receipts[2].digest(), steps), "proof accepted for another receipt")
    try:
        batch.add(receipts[0])
    except DuplicateReceiptError:
        pass
    else:
        raise AssertionError("duplicate receipt accepted")
    signed = signer.sign_payload(batch.root())
    _expect(
        signer.verify_signature(batch.root(), signed["signature"]),
        "batch root signature rejected",
    )
    return "manifest restore, proof, duplicate refusal, signed batch root"


@_self_test
def check_batch_root_binds_metadata() -> str:
    digests = [hashlib.sha256(bytes([i])).digest() for i in range(3)]
    first = MerkleBatch("day-1", 100)
    first.extend(digests)
    same_day_other_epoch = MerkleBatch("day-1", 101)
    same_day_other_epoch.extend(digests)
    other_name = MerkleBatch("day-2", 100)
    other_name.extend(digests)
    _expect(first.tree_root == same_day_other_epoch.tree_root, "tree root depends on epoch")
    _expect(first.root() != same_day_other_epoch.root(), "batch root ignores epoch day")
    _expect(first.root() != other_name.root(), "batch root ignores batch id")
    for bad_id in ("", "../escape", "x" * 200):
        try:
            MerkleBatch(bad_id, 1)
        except BatchIdError:
            continue
        raise AssertionError(f"batch id {bad_id[:12]!r} accepted")
    try:
        MerkleBatch("day-1", -1)
    except EpochDayError:
        pass
    else:
        raise AssertionError("negative epoch day accepted")
    return "batch root binds batch id and epoch day"


@_self_test
def check_manifest_tamper_refused() -> str:
    batch = MerkleBatch("day-30", 30)
    batch.extend(hashlib.sha256(bytes([i])).digest() for i in range(4))
    manifest = batch.manifest()
    manifest["digests"][0] = hashlib.sha256(b"forged").hexdigest()
    try:
        MerkleBatch.from_manifest(manifest)
    except BatchRootMismatchError:
        return "altered digest list refused on restore"
    raise AssertionError("tampered manifest restored")


@_self_test
def check_registry_shape() -> str:
    if importlib.util.find_spec("sqlalchemy") is None:
        return "skipped: sqlalchemy not installed"
    statements: list[str] = []
    registry = KeyRegistry(lambda: _RecordingSession(statements))
    signer = _probe_signer()
    record = registry.register("signer", signer.public_key_hex, created_at=1000)
    _expect(record.fingerprint == signer.fingerprint and record.active, "record shape wrong")
    _expect(statements and statements[0].startswith("UPDATE citadel_keys"), "retire not first")
    _expect(
        any(s.startswith("INSERT INTO citadel_keys") for s in statements),
        "insert statement missing",
    )
    _expect("COMMIT" in statements, "registration not committed")
    schema = KeyRegistry.schema_sql()
    for column in KEYS_SCHEMA_COLUMNS:
        _expect(column in schema, f"schema lacks column {column}")
    row = ("signer", signer.public_key_hex, signer.fingerprint, 1000, None)
    _expect(KeyRecord.from_row(row).active, "row with null retired_at not active")
    return "register retires then inserts in one transaction"


@_self_test
def check_keyring_rotation() -> str:
    old = _probe_signer()
    new = _probe_signer()
    ring = KeyRing([old])
    ring.add(new)
    digest = hashlib.sha256(b"rotation").digest()
    old_sig = old.sign(digest)
    ring.activate(new.fingerprint)
    _expect(ring.active.fingerprint == new.fingerprint, "activation ignored")
    new_sig = ring.sign(digest)
    _expect(ring.verify_any(digest, old_sig), "pre-rotation receipt no longer verifies")
    _expect(ring.verify_which(digest, new_sig) == new.fingerprint, "new signature attributed wrongly")
    _expect(len(ring) == 2 and old.fingerprint in ring, "ring lost the old key")
    try:
        ring.get("0" * 16)
    except UnknownFingerprintError:
        pass
    else:
        raise AssertionError("unknown fingerprint resolved")
    return "old key verifies after rotation; new key signs"


@_self_test
def check_rotate_returns_self() -> str:
    signer = _probe_signer()
    before = signer.fingerprint
    seed = os.urandom(SEED_BYTES).hex()
    _expect(signer.rotate(seed) is signer, "rotate did not return self")
    _expect(signer.fingerprint == PQCSigner(seed).fingerprint, "rotated key is wrong")
    _expect(before in signer.retired_fingerprints, "previous fingerprint not retained")
    try:
        signer.rotate(seed)
    except RotationError:
        pass
    else:
        raise AssertionError("rotation to the current key accepted")
    try:
        signer.rotate("")
    except RotationError:
        return "returns self; previous key retained; no-op rotation refused"
    raise AssertionError("empty rotation seed accepted")


@_self_test
def check_repr_hides_seed() -> str:
    seed = os.urandom(SEED_BYTES).hex()
    signer = PQCSigner(seed)
    _expect(seed not in repr(signer), "repr leaked the seed")
    _expect(signer.fingerprint in repr(signer), "repr omits the fingerprint")
    return "repr shows fingerprint, never the seed"


@_self_test
def check_leaf_normalisation() -> str:
    _expect(normalise_leaf("abc") == normalise_leaf(b"abc") == b"abc", "str and bytes differ")
    _expect(MerkleTree(["x"]).root == MerkleTree([b"x"]).root, "leaf forms hash differently")
    try:
        normalise_leaf(3)
    except LeafTypeError:
        return "str and bytes agree; other types refused"
    raise AssertionError("integer leaf accepted")


@_self_test
def check_proof_wire_roundtrip() -> str:
    tree = MerkleTree(["p", "q", "r", "s", "t"])
    proof = tree.prove(4)
    restored = MerkleProof.from_wire(proof.to_wire())
    _expect(restored.verify(tree.root), "wire-decoded proof rejected")
    _expect(
        not verify_merkle_proof("p", [("Z", "00" * 32)], tree.root),
        "unknown side accepted",
    )
    try:
        proof_from_wire([["L", "zz"]])
    except ProofDecodeError:
        return "round-trip verifies; malformed wire refused"
    raise AssertionError("malformed wire proof accepted")


@_self_test
def check_canonical_json() -> str:
    first = canonical_json_bytes({"b": 1, "a": [None, "x"]})
    second = canonical_json_bytes({"a": [None, "x"], "b": 1})
    _expect(first == second, "key order changed the canonical encoding")
    _expect(first == b'{"a":[null,"x"],"b":1}', "canonical encoding drifted")
    _expect(
        canonical_json_digest({"z": 0})
        == hashlib.sha256(DOMAIN_CANONICAL_JSON + b'{"z":0}').digest(),
        "canonical digest forgot the domain tag",
    )
    for broken in ({"v": 1.5}, {"v": True}, {"v": object()}, {1: "x"}, {"v": bytearray()}):
        try:
            canonical_json_bytes(broken)
        except CanonicalJsonError:
            continue
        raise AssertionError(f"non-canonical value encoded: {broken!r}")
    return "one byte string per value; floats, bools and exotic types refused"


@_self_test
def check_receipt_digest_validation() -> str:
    good = ReceiptDigest("rid-1", "nonce-1", "cm-1", "ml-1")
    _expect(len(good.digest()) == DIGEST_BYTES, "receipt digest is not 32 bytes")
    _expect(good.hexdigest() == good.digest().hex(), "hexdigest disagrees with digest")
    try:
        ReceiptDigest.from_mapping(
            {"receipt_id": "r", "nonce": "n", "code_manifest_hash": "c"}
        )
    except ReceiptFieldError:
        pass
    else:
        raise AssertionError("missing field accepted")
    for broken in ("", "x" * (RECEIPT_FIELD_MAX_CHARS + 1), "bad\x00nul"):
        try:
            ReceiptDigest("rid", broken, "cm", "ml")
        except ReceiptFieldError:
            continue
        raise AssertionError("bad field value accepted")
    try:
        ReceiptDigest(1, "n", "c", "m")  # type: ignore[arg-type]
    except ReceiptFieldError:
        pass
    else:
        raise AssertionError("non-string field accepted")
    return "receipt fields enforce type, length and content rules"


@_self_test
def check_receipt_length_prefixing() -> str:
    first = ReceiptDigest("ab", "c", "cm", "ml")
    second = ReceiptDigest("a", "bc", "cm", "ml")
    _expect(first.digest() != second.digest(), "length prefixes failed to disambiguate fields")
    round_trip = ReceiptDigest.from_mapping(first.to_mapping())
    _expect(round_trip.digest() == first.digest(), "mapping roundtrip changed the digest")
    via_json = ReceiptDigest.from_json(json.dumps(first.to_mapping()))
    _expect(via_json.digest() == first.digest(), "JSON roundtrip changed the digest")
    return "field boundaries are unambiguous and roundtrips are stable"


@_self_test
def check_receipt_from_json() -> str:
    mapping = {
        "receipt_id": "json-1",
        "nonce": "n-1",
        "code_manifest_hash": "cm-1",
        "merkle_leaf_hash": "ml-1",
    }
    via_mapping = ReceiptDigest.from_mapping(mapping)
    via_json = ReceiptDigest.from_json(json.dumps(mapping))
    _expect(via_mapping.digest() == via_json.digest(), "JSON and mapping paths disagree")
    _expect(via_json.hexdigest() == via_mapping.digest().hex(), "hexdigest path disagrees")
    for broken in ("", "[]", "{", '{"receipt_id": 1}'):
        try:
            ReceiptDigest.from_json(broken)
        except ReceiptFieldError:
            continue
        raise AssertionError(f"bad JSON accepted: {broken!r}")
    return "JSON receipts canonicalise or refuse"


@_self_test
def check_epoch_clock() -> str:
    _expect(EpochClock.day_from_timestamp(0) == 0, "epoch day zero wrong")
    _expect(EpochClock.day_from_timestamp(SECONDS_PER_DAY - 1) == 0, "last second of day zero wrong")
    _expect(EpochClock.day_from_timestamp(SECONDS_PER_DAY) == 1, "first second of day one wrong")
    _expect(
        EpochClock.day_bounds(1) == (SECONDS_PER_DAY, 2 * SECONDS_PER_DAY - 1),
        "day bounds wrong",
    )
    _expect(EpochClock.day_start(3) == 3 * SECONDS_PER_DAY, "day start wrong")
    _expect(
        EpochClock.day_from_wall_clock(SECONDS_PER_DAY * 123 + 5) == 123,
        "wall clock day wrong",
    )
    current = EpochClock.day_from_wall_clock()
    _expect(0 <= current <= _MAX_EPOCH_DAY, "wall clock day out of range")
    for broken in (True, -1, 1.0, "5", None):
        try:
            EpochClock.day_from_timestamp(broken)  # type: ignore[arg-type]
        except EpochDayError:
            continue
        raise AssertionError(f"broken timestamp accepted: {broken!r}")
    return "epoch days derive from timestamps and refuse nonsense"


@_self_test
def check_epoch_policy() -> str:
    policy = EpochPolicy(max_age_days=3)
    _expect(policy.check_day(20000, now_day=20002), "fresh day refused")
    _expect(policy.check_day(20000, now_day=20003), "boundary day refused")
    _expect(not policy.check_day(20000, now_day=20004), "stale day accepted")
    _expect(not policy.check_day(20004, now_day=20002), "future day accepted")
    _expect(policy.check_day(20002, now_day=20002), "current day refused")
    reasons = policy.reasons(20000, now_day=20010)
    _expect(reasons and "freshness" in reasons[0], "reason text missing")
    _expect(not policy.reasons(20002, now_day=20002), "clean day produced reasons")
    for broken in (-4, True):
        try:
            EpochPolicy(max_age_days=broken)  # type: ignore[arg-type]
        except EpochDayError:
            continue
        raise AssertionError("negative or boolean window accepted")
    return "freshness window enforced at the boundaries"


@_self_test
def check_prefix_root() -> str:
    leaves = [f"pr-{i}" for i in range(7)]
    tree = MerkleTree(leaves)
    for count in range(1, len(leaves) + 1):
        _expect(
            tree.prefix_root(count) == MerkleTree(leaves[:count]).root,
            f"prefix root for {count} leaves disagrees with a fresh tree",
        )
    _expect(tree.prefix_root(0) == EMPTY_ROOT, "zero-length prefix is not EMPTY_ROOT")
    _expect(tree.prefix_root(len(leaves)) == tree.root, "full prefix is not the root")
    for broken in (-1, len(leaves) + 1):
        try:
            tree.prefix_root(broken)
        except IndexOutOfRangeError:
            continue
        raise AssertionError(f"prefix length {broken} accepted")
    return "prefix roots match fresh trees at every length"


@_self_test
def check_tree_snapshot_and_height() -> str:
    tree = MerkleTree(["a", "b", "c"])
    snapshot = tree.snapshot()
    _expect(snapshot["leaves"] == ["61", "62", "63"], "leaf hexes drifted")
    _expect(snapshot["root"] == tree.root_hex, "snapshot root disagrees with the tree")
    restored = MerkleTree([bytes.fromhex(item) for item in snapshot["leaves"]])
    _expect(restored.root == tree.root, "snapshot does not rebuild the tree")
    _expect(list(tree) == [b"a", b"b", b"c"], "iteration order changed")
    _expect(tree.index_of("b") == 1, "index_of found the wrong slot")
    try:
        tree.index_of("missing")
    except IndexOutOfRangeError:
        pass
    else:
        raise AssertionError("unknown leaf resolved")
    _expect("a" in tree and b"a" in tree, "known leaves missing")
    _expect(5 not in tree and None not in tree, "foreign values reported as leaves")
    _expect(MerkleTree(["solo"]).height == 0, "single-leaf height wrong")
    _expect(MerkleTree(["a", "b", "c", "d"]).height == 2, "four-leaf height wrong")
    _expect(MerkleTree().height == 0, "empty tree claims height")
    tree.append("d")
    tree.extend(["e", "f"])
    _expect(len(tree) == 6, "append/extend miscounted")
    _expect(tree.prefix_root(3) == restored.root, "appending changed an old prefix root")
    return "snapshots, iteration, height and prefix roots all agree"


@_self_test
def check_multi_proofs() -> str:
    checked = 0
    for size in range(1, 18):
        leaves = [f"mp-{i}" for i in range(size)]
        tree = MerkleTree(leaves)
        foreign = MerkleTree([f"fx-{i}" for i in range(size)])
        subsets: list[list[int]] = [
            [0],
            [size - 1],
            list(range(size)),
            [0, size - 1],
            list(range(0, size, 2)),
        ]
        for subset in subsets:
            proof = tree.multi_proof(subset)
            _expect(proof.verify(tree.root), f"size {size} subset {subset} rejected")
            _expect(
                not proof.verify(foreign.root),
                f"size {size} subset {subset} verified a foreign root",
            )
            checked += 1
    return f"{checked} multi-proofs across sizes 1-17"


@_self_test
def check_multi_proof_tamper() -> str:
    tree = MerkleTree([f"mt-{i}" for i in range(6)])
    proof = tree.multi_proof([1, 4])
    root = tree.root
    _expect(proof.verify(root), "clean multi-proof rejected")
    mutations = 0
    for li, level in enumerate(proof.nodes):
        for ni, (side, sibling) in enumerate(level):
            altered = bytes([sibling[0] ^ 0x01]) + sibling[1:]
            levels = [list(inner) for inner in proof.nodes]
            levels[li][ni] = (side, altered)
            rebuilt = tuple(tuple(inner) for inner in levels)
            _expect(
                not verify_multi_inclusion(proof.indices, proof.leaves, rebuilt, root, proof.tree_size),
                f"mutated node at level {li} step {ni} accepted",
            )
            mutations += 1
            flipped_side = POSITION_LEFT if side == POSITION_RIGHT else POSITION_RIGHT
            levels = [list(inner) for inner in proof.nodes]
            levels[li][ni] = (flipped_side, sibling)
            rebuilt = tuple(tuple(inner) for inner in levels)
            _expect(
                not verify_multi_inclusion(proof.indices, proof.leaves, rebuilt, root, proof.tree_size),
                "swapped multi-proof side accepted",
            )
    _expect(
        not verify_multi_inclusion(proof.indices, proof.leaves, proof.nodes, root, proof.tree_size + 1),
        "wrong tree size accepted",
    )
    swapped_leaves = (proof.leaves[1], proof.leaves[0]) + tuple(proof.leaves[2:])
    _expect(
        not verify_multi_inclusion(proof.indices, swapped_leaves, proof.nodes, root, proof.tree_size),
        "swapped leaves accepted",
    )
    return f"{mutations} node mutations rejected"


@_self_test
def check_multi_proof_wire_roundtrip() -> str:
    tree = MerkleTree(["w0", "w1", "w2", "w3", "w4"])
    proof = tree.multi_proof([1, 3])
    wire = proof.to_wire()
    restored = MerkleMultiProof.from_wire(wire)
    _expect(restored.verify(tree.root), "wire-restored multi-proof rejected")
    _expect(
        restored.indices == proof.indices and restored.tree_size == proof.tree_size,
        "wire changed the proof shape",
    )
    for bad in (
        {},
        {"indices": [1], "leaves": ["00"], "tree_size": 5, "nodes": []},
        {"indices": [1, 3], "leaves": ["00", "11" * 32, "22" * 32], "tree_size": 5, "nodes": []},
        {"indices": "nope", "leaves": [], "tree_size": 5, "nodes": []},
    ):
        try:
            MerkleMultiProof.from_wire(bad)
        except ProofDecodeError:
            continue
        raise AssertionError(f"malformed wire multi-proof accepted: {bad!r}")
    return "wire multi-proofs round-trip and refuse malformed input"


@_self_test
def check_multi_proof_input_errors() -> str:
    tree = MerkleTree(["a", "b", "c"])
    for bad in ([], [3], [-1], [0.5], [True], ["0"]):
        try:
            tree.multi_proof(bad)
        except (EmptyTreeError, IndexOutOfRangeError):
            continue
        raise AssertionError(f"multi_proof accepted {bad!r}")
    empty = MerkleTree()
    try:
        empty.multi_proof([0])
    except EmptyTreeError:
        pass
    else:
        raise AssertionError("empty tree produced a multi-proof")
    proof = tree.multi_proof([2, 2, 0])
    _expect(proof.indices == (0, 2), "indices were not deduplicated and sorted")
    _expect(proof.verify(tree.root), "deduplicated multi-proof failed")
    return "multi-proof input validation holds"


@_self_test
def check_batch_order_matters() -> str:
    digests = [hashlib.sha256(bytes([i])).digest() for i in range(4)]
    forward = MerkleBatch("order-a", 12)
    forward.extend(digests)
    backward = MerkleBatch("order-a", 12)
    backward.extend(reversed(digests))
    _expect(forward.tree_root != backward.tree_root, "reversal kept the tree root")
    _expect(forward.root() != backward.root(), "reversal kept the batch root")
    proof_forward = forward.proof(0)
    proof_backward = backward.proof(0)
    _expect(forward.verify(digests[0], proof_forward), "forward proof rejected")
    _expect(backward.verify(digests[3], proof_backward), "backward proof rejected")
    _expect(not forward.verify(digests[3], proof_backward), "cross-tree proof accepted")
    _expect(forward.root_hex() != backward.root_hex(), "hex roots collided")
    return "insertion order is part of the batch root"


@_self_test
def check_manifest_shape() -> str:
    batch = MerkleBatch("day-90", 90)
    batch.extend(hashlib.sha256(bytes([i])).digest() for i in range(3))
    manifest = batch.manifest()
    _expect(manifest["version"] == 1, "manifest version drifted")
    _expect(manifest["count"] == len(manifest["digests"]) == 3, "count and digest list disagree")
    for key in REQUIRED_MANIFEST_KEYS:
        _expect(key in manifest, f"manifest lacks {key}")
    for broken in ({}, {"version": 1}, {key: None for key in REQUIRED_MANIFEST_KEYS[:3]}):
        try:
            manifest_payload_bytes(broken)
        except (ManifestShapeError, CanonicalJsonError):
            continue
        raise AssertionError("shapeless manifest encoded")
    payload = manifest_payload_bytes(manifest)
    _expect(payload.startswith(DOMAIN_SIGNED_MANIFEST), "payload lacks the manifest domain tag")
    _expect(manifest_payload_bytes(dict(manifest)) == payload, "manifest encoding is not deterministic")
    return "manifest keys enforced; encoding deterministic"


@_self_test
def check_signed_manifest_roundtrip() -> str:
    signer = _probe_signer()
    batch = MerkleBatch("day-21001", 21001)
    batch.extend(hashlib.sha256(bytes([i])).digest() for i in range(4))
    signed = sign_batch_manifest(batch, signer)
    _expect(signed.verify(), "clean manifest rejected")
    _expect(signed.verify(signer.public_key_hex), "explicit key rejected")
    _expect(signed.payload_bytes().startswith(DOMAIN_SIGNED_MANIFEST), "payload lost its domain tag")
    foreign = _probe_signer()
    _expect(not signed.verify(foreign.public_key_bytes), "foreign key accepted the manifest")
    wire = signed.to_dict()
    restored = SignedBatchManifest.from_dict(wire)
    _expect(restored.verify(), "wire-restored manifest rejected")
    bad_algorithm = dict(wire)
    bad_algorithm["algorithm"] = "ML-DSA-44"
    try:
        SignedBatchManifest.from_dict(bad_algorithm)
    except EnvelopeMismatchError:
        pass
    else:
        raise AssertionError("foreign algorithm accepted")
    return "manifests sign, verify and survive the wire"


@_self_test
def check_signed_manifest_tamper() -> str:
    signer = _probe_signer()
    batch = MerkleBatch("day-91", 91)
    batch.extend(hashlib.sha256(bytes([i])).digest() for i in range(3))
    signed = sign_batch_manifest(batch, signer)
    _expect(signed.verify(), "clean manifest rejected")
    digest_swap = dict(signed.manifest)
    digest_swap["digests"] = list(digest_swap["digests"])
    digest_swap["digests"][1] = hashlib.sha256(b"replaced").hexdigest()
    forged = SignedBatchManifest(
        digest_swap, signed.signature, signed.public_key, KeyFingerprint(signed.fingerprint)
    )
    _expect(not forged.verify(), "digest swap verified")
    count_bump = dict(signed.manifest)
    count_bump["count"] = 99
    forged_count = SignedBatchManifest(
        count_bump, signed.signature, signed.public_key, KeyFingerprint(signed.fingerprint)
    )
    _expect(not forged_count.verify(), "count bump verified")
    return "digest and count tampering both refused"


@_self_test
def check_anchor_record() -> str:
    signer = _probe_signer()
    batch = MerkleBatch("day-22000", 22000)
    batch.extend(hashlib.sha256(bytes([i])).digest() for i in range(3))
    record = anchor_batch(batch, signer, created_at=1000)
    _expect(record.batch_root_hex == batch.root_hex(), "anchor root drifted from the batch")
    _expect(record.count == len(batch), "anchor count drifted")
    _expect(record.algorithm == ALGORITHM_NAME, "anchor algorithm drifted")
    _expect(record.verify(), "own anchor rejected")
    _expect(record.verify(signer.public_key_hex), "explicit key anchor rejected")
    foreign = _probe_signer()
    _expect(not record.verify(foreign.public_key_bytes), "foreign key accepted an anchor")
    bare = signer.sign(batch.root())
    contextless = AnchorRecord(
        batch_id=batch.batch_id,
        epoch_day=batch.epoch_day,
        count=len(batch),
        batch_root_hex=batch.root_hex(),
        signature_hex=bare,
        public_key_hex=signer.public_key_hex,
        fingerprint=signer.fingerprint,
        created_at=1000,
    )
    _expect(not contextless.verify(), "context-free signature accepted as an anchor")
    ok, reasons = verify_anchor_record(record, VerificationPolicy(min_count=1), now=1000)
    _expect(ok, f"valid anchor refused: {reasons}")
    ok, reasons = verify_anchor_record(record, VerificationPolicy(min_count=10), now=1000)
    _expect(not ok and any("receipts" in reason for reason in reasons), "undersized batch accepted")
    ok, reasons = verify_anchor_record(record, VerificationPolicy(max_age_seconds=10), now=2000)
    _expect(not ok and any("stale" in reason for reason in reasons), "stale anchor accepted")
    restored = AnchorRecord.from_dict(record.to_dict())
    _expect(restored == record, "wire roundtrip changed the anchor record")
    _expect(restored.verify(), "wire-restored anchor rejected")
    missing = dict(record.to_dict())
    missing.pop("signature")
    try:
        AnchorRecord.from_dict(missing)
    except AnchorRecordError:
        pass
    else:
        raise AssertionError("anchor without a signature parsed")
    return "anchor signing, policy checks and wire roundtrip hold"


@_self_test
def check_verification_policy() -> str:
    signer = _probe_signer()
    digest = hashlib.sha256(b"policy").digest()
    envelope = signer.signature_envelope(digest, created_at=1000)
    open_policy = VerificationPolicy(min_count=0)
    ok, reasons = open_policy.check_envelope(envelope, now=1000)
    _expect(ok, f"open policy refused a fresh envelope: {reasons}")
    locked = VerificationPolicy(
        allowed_fingerprints=frozenset({signer.fingerprint}), min_count=0
    )
    ok, reasons = locked.check_envelope(envelope, now=1000)
    _expect(ok, f"allow-list refused its own key: {reasons}")
    ok, reasons = VerificationPolicy(
        allowed_fingerprints=frozenset({"0" * 16}), min_count=0
    ).check_envelope(envelope, now=1000)
    _expect(
        not ok and any("allow-list" in reason for reason in reasons),
        "foreign fingerprint passed the allow-list",
    )
    ok, reasons = VerificationPolicy(max_age_seconds=60, min_count=0).check_envelope(
        envelope, now=2000
    )
    _expect(
        not ok and any("stale" in reason for reason in reasons),
        "stale envelope passed the freshness window",
    )
    for factory in (
        lambda: VerificationPolicy(max_age_seconds=-1),
        lambda: VerificationPolicy(min_count=-2),
        lambda: VerificationPolicy(allowed_fingerprints=frozenset({"zz"})),
        lambda: VerificationPolicy(max_age_seconds=True),  # type: ignore[arg-type]
    ):
        try:
            factory()
        except ValueError:
            continue
        raise AssertionError("policy accepted an invalid parameter")
    return "allow-lists, freshness and parameter validation enforced"


@_self_test
def check_signature_envelope_roundtrip() -> str:
    signer = _probe_signer()
    digest = hashlib.sha256(b"envelope-roundtrip").digest()
    envelope = signer.signature_envelope(digest)
    _expect(envelope.fingerprint.value == signer.fingerprint, "envelope fingerprint drifted")
    wire = envelope.to_dict()
    _expect(wire["algorithm"] == ALGORITHM_NAME, "envelope algorithm drifted")
    restored = SignatureEnvelope.from_dict(wire)
    _expect(restored == envelope, "wire roundtrip changed the envelope")
    _expect(
        PQCSigner.verify_signature_static(digest, restored.signature, restored.public_key),
        "restored envelope signature rejected",
    )
    wrong_algo = dict(wire)
    wrong_algo["algorithm"] = "ML-DSA-44"
    try:
        SignatureEnvelope.from_dict(wrong_algo)
    except EnvelopeMismatchError:
        pass
    else:
        raise AssertionError("foreign algorithm accepted")
    wrong_fp = dict(wire)
    wrong_fp["fingerprint"] = "0" * 16
    try:
        SignatureEnvelope.from_dict(wrong_fp)
    except EnvelopeMismatchError:
        pass
    else:
        raise AssertionError("mismatched fingerprint accepted")
    return "wire envelope roundtrip verified; mislabelling refused"


@_self_test
def check_keyring_snapshot_and_order() -> str:
    ring = KeyRing()
    _expect(len(ring) == 0, "empty ring has length")
    try:
        ring.active
    except KeyRingEmptyError:
        pass
    else:
        raise AssertionError("empty ring produced an active signer")
    first = _probe_signer()
    second = _probe_signer()
    third = _probe_signer()
    for signer in (first, second, third):
        ring.add(signer)
    _expect(
        ring.fingerprints() == [first.fingerprint, second.fingerprint, third.fingerprint],
        "insertion order lost",
    )
    _expect(ring.active.fingerprint == first.fingerprint, "first key is not active by default")
    ring.activate(third.fingerprint)
    snapshot = ring.snapshot()
    _expect(snapshot["active"] == third.fingerprint, "snapshot active fingerprint wrong")
    _expect(
        [item["fingerprint"] for item in snapshot["keys"]] == ring.fingerprints(),
        "snapshot keys disagree with the ring order",
    )
    _expect(
        ring.add(first) == first.fingerprint and len(ring) == 3,
        "re-adding duplicated the key",
    )
    try:
        ring.add(object())  # type: ignore[arg-type]
    except PQCSignerError:
        pass
    else:
        raise AssertionError("foreign object joined the ring")
    digest = hashlib.sha256(b"ring-order").digest()
    _expect(
        ring.verify_which(digest, second.sign(digest)) == second.fingerprint,
        "second key not attributed",
    )
    _expect(first.fingerprint in ring and "0" * 16 not in ring, "membership test broken")
    return "ring order, snapshots and attribution behave"


@_self_test
def check_registry_retire_flow() -> str:
    if importlib.util.find_spec("sqlalchemy") is None:
        return "skipped: sqlalchemy not installed"
    statements: list[str] = []
    registry = KeyRegistry(lambda: _RecordingSession(statements))
    _expect(registry.active("signer") is None, "probe session reported an active key")
    _expect(registry.history("signer") == [], "probe session reported history")
    retired = registry.retire("signer", "a" * 16)
    _expect(retired, "retire claimed no rows were touched")
    _expect(
        any(statement.startswith("UPDATE citadel_keys") for statement in statements),
        "no retire statement recorded",
    )
    _expect("COMMIT" in statements, "retire was not committed")
    _expect("ROLLBACK" not in statements, "retire rolled back")
    return "retire updates, commits and reports rowcount"


@_self_test
def check_fingerprint_discipline() -> str:
    for broken in ("", "ABCDEF0123456789", "0" * 15, "0" * 17, "g" * 16, 123):
        try:
            KeyFingerprint(broken)  # type: ignore[arg-type]
        except ValueError:
            continue
        raise AssertionError(f"malformed fingerprint accepted: {broken!r}")
    signer = _probe_signer()
    fingerprint = KeyFingerprint.from_public_key(signer.public_key_bytes)
    _expect(fingerprint.value == signer.fingerprint, "from_public_key disagrees with the signer")
    _expect(fingerprint.matches(signer.public_key_bytes), "fingerprint refuses its own key")
    _expect(str(fingerprint) == fingerprint.value, "str(fingerprint) is not the value")
    other = _probe_signer()
    _expect(not fingerprint.matches(other.public_key_bytes), "fingerprint matched a foreign key")
    return "fingerprints are checked for shape and key binding"


@_self_test
def check_seed_custody() -> str:
    seed = generate_seed_hex()
    _expect(len(seed) == SEED_HEX_LEN, "generated seed has the wrong length")
    _expect(validate_seed_hex(seed) == seed, "generated seed failed validation")
    custody = SeedCustody(seed)
    _expect(custody.hex() == seed, "custody mangled the seed")
    signer = custody.make_signer()
    _expect(signer.fingerprint == PQCSigner(seed).fingerprint, "custody built the wrong signer")
    digest = hashlib.sha256(b"custody").digest()
    _expect(signer.verify_signature(digest, signer.sign(digest)), "custody-built signer cannot sign")
    custody.close()
    try:
        custody.hex()
    except CustodyClosedError:
        pass
    else:
        raise AssertionError("closed custody still hands out seeds")
    try:
        custody.make_signer()
    except CustodyClosedError:
        pass
    else:
        raise AssertionError("closed custody still builds signers")
    with SeedCustody(seed) as live:
        _expect(live.hex() == seed, "context manager mangled the seed")
    buffer = bytearray(b"sensitive")
    zeroize(buffer)
    _expect(bytes(buffer) == b"\x00" * len(buffer), "zeroize left bytes behind")
    try:
        zeroize("not a bytearray")  # type: ignore[arg-type]
    except TypeError:
        pass
    else:
        raise AssertionError("zeroize accepted a non-mutable value")
    os.environ[KEY_ENV_VAR] = seed
    try:
        _expect(load_seed_hex() == seed, "environment seed ignored")
    finally:
        os.environ.pop(KEY_ENV_VAR, None)
    with _without_env(KEY_ENV_VAR):
        try:
            load_seed_hex(None)
        except MissingKeyError:
            pass
        else:
            raise AssertionError("missing seed did not raise")
    return "seed generation, custody, zeroize and loading all behave"


@_self_test
def check_verify_never_raises() -> str:
    tree = MerkleTree(["fz-0", "fz-1", "fz-2"])
    root = tree.root
    junk_proofs: list[Any] = [
        [],
        [("L", None)],
        [("L", 5)],
        [(None, "00" * 32)],
        [("L", "zz" + "00" * 31)],
        [("L", "0" * 63)],
        [("X", "00" * 32)],
        [("L", "00" * 32), ("R", "11" * 32), ("R", "22" * 32)],
        "not-a-list",
        42,
        None,
        [("L", "00" * 32, "extra")],
    ]
    for proof in junk_proofs:
        _expect(verify_merkle_proof("fz-0", proof, root) is False, f"junk proof accepted: {proof!r}")
        _expect(
            verify_merkle_proof("fz-0", proof, root.hex()) is False,
            f"junk proof accepted against hex root: {proof!r}",
        )
    _expect(verify_merkle_proof(None, [], root) is False, "None leaf accepted")
    _expect(verify_merkle_proof(3, [], root) is False, "integer leaf accepted")
    _expect(verify_merkle_proof("fz-0", [], "not-hex") is False, "bad root accepted")
    junk_multi: list[Any] = [
        ([0], ["fz-0"], [], root, 0),
        ([0], ["fz-0"], [], root, -1),
        ([0], [], [], root, 1),
        ([], [], [], root, 1),
        ([0, 0], ["fz-0", "fz-0"], [], root, 1),
        ([1], ["fz-0"], [], root, 1),
        (["0"], ["fz-0"], [], root, 1),
        ([0], [3], [], root, 1),
        ([0], ["fz-0"], [[("L", "00" * 32)]], root, 1),
    ]
    for indices, leaves, nodes, candidate_root, size in junk_multi:
        _expect(
            verify_multi_inclusion(indices, leaves, nodes, candidate_root, size) is False,
            f"junk multi-proof accepted: {(indices, size)}",
        )
    return f"{len(junk_proofs) * 2 + 3 + len(junk_multi)} malformed inputs all returned False"


@_self_test
def check_null_metrics_never_raise() -> str:
    metric = _NullMetric()
    _expect(metric.labels("x") is metric, "null metric labels did not return itself")
    metric.inc()
    metric.inc(3.5)
    metric.observe(0.25)
    metric.labels(op="append", outcome="ok").inc()
    _record(_NullMetric(), outcome="probe")
    _record_time(_NullMetric(), 0.001)

    class _ExplodingMetric:
        def labels(self, *args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("labels exploded")

        def inc(self, amount: float = 1.0) -> None:
            raise RuntimeError("inc exploded")

        def observe(self, value: float) -> None:
            raise RuntimeError("observe exploded")

    _record(_ExplodingMetric(), outcome="probe")
    _record_time(_ExplodingMetric(), 0.001)
    return "null and broken metrics never propagate"


@_self_test
def check_merkle_proof_root_from() -> str:
    tree = MerkleTree(["rp-0", "rp-1", "rp-2", "rp-3"])
    proof = tree.prove(2)
    _expect(proof.root_from() == tree.root, "root_from disagrees with the tree")
    _expect(proof.verify(tree.root_hex), "hex root refused")
    _expect(proof.index == 2 and proof.leaf == b"rp-2", "proof carries the wrong leaf")
    restored = MerkleProof.from_wire(proof.to_wire())
    _expect(restored == proof, "wire roundtrip changed the proof")
    _expect(restored.root_from() == tree.root, "restored proof computes a different root")
    return "root_from, hex roots and wire roundtrip agree"


# ==============================================================================
# RUNNER AND CLI
# ==============================================================================

def run_self_test(names: Sequence[str] | None = None) -> SelfTestReport:
    """Run every embedded check and collect the results. Never raises."""
    report = SelfTestReport()
    for name, fn in _SELF_TEST_REGISTRY:
        if names and name not in names:
            continue
        started = time.perf_counter()
        try:
            detail = fn() or ""
            passed = True
        except Exception as exc:
            passed = False
            detail = f"{type(exc).__name__}: {exc}"
        report.results.append(
            SelfTestResult(name, passed, detail, time.perf_counter() - started)
        )
    return report


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point: run the embedded self-test suite."""
    import argparse

    parser = argparse.ArgumentParser(
        prog="python -m harmos.merkle",
        description="Run the embedded cryptographic self-test suite.",
    )
    parser.add_argument("--list", action="store_true", help="list registered self-tests and exit")
    parser.add_argument(
        "--only", metavar="NAME", nargs="*", default=None, help="run only the named self-tests"
    )
    parser.add_argument(
        "--quiet", action="store_true", help="print only failures and the summary"
    )
    args = parser.parse_args(argv)

    if args.list:
        for name, _fn in _SELF_TEST_REGISTRY:
            print(name)
        return 0

    report = run_self_test(args.only)
    if not args.quiet:
        for line in report.lines():
            print(line)
    else:
        for result in report.results:
            if not result.passed:
                print(f"FAIL {result.name}: {result.detail}")
        print(f"{report.passed_count}/{report.total} passed")
    return 0 if report.ok else 1


if __name__ == "__main__":
    import sys

    sys.exit(main())


# ==============================================================================
# PUBLIC SURFACE
# ==============================================================================

# The sweep files import KeyNotConfiguredError. The class is named
# MissingKeyError here. One class, two spellings — the alias keeps both
# call sites honest without a rename sweep.
KeyNotConfiguredError = MissingKeyError


__all__: typing.Final = (
    # version
    "__version__",
    # hashing and trees
    "MerkleTree",
    "MerkleProof",
    "MerkleMultiProof",
    "verify_merkle_proof",
    "verify_multi_inclusion",
    "leaf_hash",
    "node_hash",
    "leaf_hash_hex",
    "node_hash_hex",
    "normalise_leaf",
    "proof_to_wire",
    "proof_from_wire",
    "EMPTY_ROOT",
    "EMPTY_ROOT_HEX",
    "POSITION_LEFT",
    "POSITION_RIGHT",
    # receipts
    "ReceiptDigest",
    "canonical_json_bytes",
    "canonical_json_digest",
    # batches
    "MerkleBatch",
    "manifest_payload_bytes",
    "SignedBatchManifest",
    "sign_batch_manifest",
    "anchor_batch",
    "AnchorRecord",
    "verify_anchor_record",
    "EpochClock",
    "EpochPolicy",
    # signer and keys
    "PQCSigner",
    "SignatureEnvelope",
    "KeyFingerprint",
    "KeyRing",
    "KeyRegistry",
    "KeyRecord",
    "VerificationPolicy",
    "SeedCustody",
    "generate_seed_hex",
    "load_seed_hex",
    "validate_seed_hex",
    "zeroize",
    # guards
    "require_signature",
    "require_public_key",
    "require_seed",
    # self-test machinery
    "run_self_test",
    "SelfTestReport",
    "SelfTestResult",
    "sweep_signature_lengths",
    "sweep_public_key_lengths",
    "sweep_seed_lengths",
    "tamper_every_signature_byte",
    "tamper_every_message_byte",
    "leaf_and_node_never_collide",
    # merkle errors
    "MerkleError",
    "EmptyTreeError",
    "IndexOutOfRangeError",
    "InvalidDigestLengthError",
    "InvalidProofPositionError",
    "LeafTypeError",
    "HexDecodeError",
    "ProofDecodeError",
    "DuplicateReceiptError",
    "BatchIdError",
    "EpochDayError",
    "BatchRootMismatchError",
    "ReceiptFieldError",
    "CanonicalJsonError",
    "ManifestShapeError",
    "KeyNotConfiguredError",
    "AnchorRecordError",
    # signer errors
    "PQCSignerError",
    "MissingKeyError",
    "MalformedSeedError",
    "SeedLengthError",
    "SignatureLengthError",
    "PublicKeyLengthError",
    "SignatureEncodingError",
    "PublicKeyEncodingError",
    "SigningFailedError",
    "ContextLengthError",
    "ContextTypeError",
    "DataTypeError",
    "EnvelopeMismatchError",
    "RotationError",
    "UnknownFingerprintError",
    "KeyRingEmptyError",
    "KeyRegistryError",
    "CustodyClosedError",
)