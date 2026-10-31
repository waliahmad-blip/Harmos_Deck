"""Merkle tree and ML-DSA-87 signer for HARMOS receipts.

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
import os
import re
import time
import typing
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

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


SIGNATURE_BYTES: typing.Final = 4627
PUBLIC_KEY_BYTES: typing.Final = 2592
SEED_BYTES: typing.Final = 32
DIGEST_BYTES: typing.Final = 32
SIGNATURE_HEX_LEN: typing.Final = SIGNATURE_BYTES * 2
PUBLIC_KEY_HEX_LEN: typing.Final = PUBLIC_KEY_BYTES * 2
SEED_HEX_LEN: typing.Final = SEED_BYTES * 2
FINGERPRINT_HEX_LEN: typing.Final = 16
MAX_CONTEXT_BYTES: typing.Final = 255
ALGORITHM_NAME: typing.Final = "ML-DSA-87"
KEY_ENV_VAR: typing.Final = "HARMOS_PQC_PRIVATE_KEY"

DOMAIN_LEAF: typing.Final = b"harmos/merkle/leaf/v1\x00"
DOMAIN_NODE: typing.Final = b"harmos/merkle/node/v1\x00"
DOMAIN_EMPTY: typing.Final = b"harmos/merkle/empty/v1\x00"
DOMAIN_RECEIPT: typing.Final = b"harmos/receipt/canonical/v1\x00"
DOMAIN_BATCH: typing.Final = b"harmos/batch/root/v1\x00"
DOMAIN_FINGERPRINT: typing.Final = b"harmos/key/fingerprint/v1\x00"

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


def _sql_text(statement: str) -> Any:
    """Import SQLAlchemy only when a registry query actually runs."""
    from sqlalchemy import text as sa_text

    return sa_text(statement)


class SessionLike(typing.Protocol):
    """The subset of a SQLAlchemy session the key registry relies on."""

    def execute(self, statement: Any, params: Mapping[str, Any] | None = None) -> Any: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


@dataclass(frozen=True)
class KeyFingerprint:
    """First 16 hex characters of SHA-256 over the domain-tagged public key.

    Fingerprints are short labels for humans and logs. They are not identities
    in the cryptographic sense; always compare full public keys when it counts.
    """

    value: str

    def __post_init__(self) -> None:
        if FINGERPRINT_PATTERN.fullmatch(self.value) is None:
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
    envelope cannot carry a label that points at a different key.
    """

    signature: bytes
    public_key: bytes
    fingerprint: KeyFingerprint

    def __post_init__(self) -> None:
        require_signature(self.signature)
        require_public_key(self.public_key)
        if not self.fingerprint.matches(self.public_key):
            raise EnvelopeMismatchError("envelope fingerprint does not match its public key")

    def to_dict(self) -> dict[str, str]:
        return {
            "algorithm": ALGORITHM_NAME,
            "signature": self.signature.hex(),
            "public_key": self.public_key.hex(),
            "fingerprint": self.fingerprint.value,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SignatureEnvelope:
        if data.get("algorithm") != ALGORITHM_NAME:
            raise EnvelopeMismatchError(f"unexpected algorithm {data.get('algorithm')!r}")
        signature = _decode_hex(data.get("signature"), "signature", SignatureEncodingError)
        public = _decode_hex(data.get("public_key"), "public key", PublicKeyEncodingError)
        return cls(signature, public, KeyFingerprint(str(data.get("fingerprint"))))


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

    def get_proof(self, index: int) -> list[tuple[str, bytes]]:
        """Return sibling steps from leaf to root.

        A step is (side, sibling), where side is the position of the sibling.
        A promoted node has no sibling at that level and contributes no step.
        """
        if not self._leaves:
            _record(_MERKLE_TOTAL, op="proof", outcome="empty")
            raise EmptyTreeError("no proof exists for an empty tree")
        if isinstance(index, bool) or not isinstance(index, int):
            raise IndexOutOfRangeError(f"leaf index must be int, not {type(index).__name__}")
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
        return f"MerkleBatch(batch_id={self.batch_id!r}, epoch_day={self.epoch_day}, count={len(self)})"


_SELF_TEST_REGISTRY: list[tuple[str, Callable[[], str]]] = []


def _self_test(fn: Callable[[], str]) -> Callable[[], str]:
    _SELF_TEST_REGISTRY.append((fn.__name__.removeprefix("check_"), fn))
    return fn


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
    ) -> SignatureEnvelope:
        message = _digest_bytes(digest)
        signature = bytes.fromhex(self.sign(message, context))
        return SignatureEnvelope(
            signature,
            self._public_raw,
            KeyFingerprint(self._fingerprint),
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


@_self_test
def check_constants() -> str:
    _expect(SIGNATURE_BYTES == 4627, "signature size drifted")
    _expect(SIGNATURE_HEX_LEN == 9254, "signature hex size drifted")
    _expect(PUBLIC_KEY_BYTES == 2592, "public key size drifted")
    _expect(PUBLIC_KEY_HEX_LEN == 5184, "public key hex size drifted")
    _expect(SEED_BYTES == 32 and SEED_HEX_LEN == 64, "seed size drifted")
    _expect(EMPTY_ROOT == hashlib.sha256(DOMAIN_EMPTY).digest(), "EMPTY_ROOT not from empty domain")
    _expect(KEY_ENV_VAR == "HARMOS_PQC_PRIVATE_KEY", "environment variable renamed")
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


if __name__ == "__main__":
    import sys

    _report = run_self_test()
    for _line in _report.lines():
        print(_line)
    sys.exit(0 if _report.ok else 1)