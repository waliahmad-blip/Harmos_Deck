"""RFC 6962-shaped Merkle roots over receipt digests, plus inclusion paths.

Each day's receipts are hashed to 64-byte digests and folded into a single epoch
root; that root is the only value committed outside this system, and an inclusion
path is how one receipt proves it belongs to it. Leaves and interior nodes are
domain-separated with 0x00 and 0x01 prefixes so that a leaf hash can never be
replayed as a node hash. Every function here is pure: same arguments, same bytes,
no I/O, no environment, no clock.

Leaves are ordered by sorted digest value, not by arrival. Receipt rows come back
from SQLite in whatever order the query planner chooses, so a root that depended
on iteration order would differ between two runs over identical data and could
not be re-derived by anyone checking the commitment. Sorting makes the root a
function of the set rather than of the traversal.

An epoch with no receipts deliberately has no root. Raising is the honest
behaviour: committing an empty epoch would anchor nothing while looking as though
it anchored something.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Iterable, Sequence

__all__ = [
    "CHECKPOINT_DOMAIN",
    "ConsistencyRangeError",
    "DIGEST_BYTES",
    "DIGEST_HEX_LEN",
    "DigestFormatError",
    "DigestHexError",
    "DigestLengthError",
    "DigestNotInEpochError",
    "DigestTypeError",
    "DuplicateDigestError",
    "EmptyEpochError",
    "EpochError",
    "InclusionPathError",
    "LeafCountError",
    "checkpoint_leaf",
    "consistency_path",
    "epoch_root",
    "epoch_root_bytes",
    "inclusion_path",
    "log_inclusion_path",
    "leaf_hash",
    "node_hash",
    "normalise_digest",
    "normalize_digests",
    "root_at_size",
    "root_from_path",
    "verify_consistency",
    "verify_inclusion",
]

DIGEST_BYTES = 64
DIGEST_HEX_LEN = 128

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")

# Both levels of the log use the same 0x00/0x01 structure, so a checkpoint leaf and
# a receipt leaf would otherwise be the same kind of object. This domain string plus
# the day number inside the preimage keeps them distinct families.
CHECKPOINT_DOMAIN: bytes = b"harmos/epoch/checkpoint/v2-sha512\x00"


# --------------------------------------------------------------------------
# Failures
# --------------------------------------------------------------------------


class EpochError(Exception):
    """Base class for every rejection this module can raise."""


class EmptyEpochError(EpochError, ValueError):
    """An epoch with no receipts has nothing to anchor and gets no root."""


class DigestFormatError(EpochError, ValueError):
    """A digest, or an element of a digest collection, has the wrong shape."""


class DigestLengthError(DigestFormatError):
    """A digest has the wrong number of bytes or hexadecimal characters."""


class DigestHexError(DigestFormatError):
    """A string digest contains characters outside the hexadecimal alphabet."""


class DigestTypeError(DigestFormatError, TypeError):
    """A digest is neither a hexadecimal string nor a bytes-like object."""


class DuplicateDigestError(EpochError, ValueError):
    """The same digest appeared more than once in one epoch."""


class InclusionPathError(EpochError, ValueError):
    """An inclusion path does not have the length the tree shape requires."""


class LeafCountError(EpochError, ValueError):
    """leaf_count is not at least one, or index falls outside it."""


class DigestNotInEpochError(EpochError, ValueError):
    """The digest being proved is not a member of the supplied epoch."""


class ConsistencyRangeError(EpochError, ValueError):
    """The two sizes cannot be compared, or one leaf sequence is not a prefix of the other."""


# --------------------------------------------------------------------------
# Boundary validation
# --------------------------------------------------------------------------


def normalise_digest(value: str | bytes | bytearray | memoryview) -> bytes:
    """Return one digest as exactly 64 raw bytes.

    A string must be 128 hexadecimal characters in either case; a buffer must
    already be 64 bytes. A wrong-length string fails on length before its
    characters are inspected, so a truncated digest is never misreported as a
    hex problem, and a right-length string with a stray character fails loudly
    rather than being half-parsed.
    """
    if isinstance(value, str):
        if len(value) != DIGEST_HEX_LEN:
            raise DigestLengthError(
                f"hex digest must be {DIGEST_HEX_LEN} characters, "
                f"got {len(value)}"
            )
        offenders = sorted({char for char in value if char not in _HEX_DIGITS})
        if offenders:
            raise DigestHexError(
                f"digest contains non-hexadecimal characters {offenders[:4]!r}"
            )
        return bytes.fromhex(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value)
        if len(raw) != DIGEST_BYTES:
            raise DigestLengthError(
                f"raw digest must be {DIGEST_BYTES} bytes, got {len(raw)}"
            )
        return raw
    raise DigestTypeError(
        f"digest must be str or bytes-like, got {type(value).__name__}"
    )


def normalize_digests(
    values: Iterable[str | bytes], allow_duplicates: bool = False
) -> list[bytes]:
    """Validate, sort and de-duplicate a collection of digests.

    The result is ordered by raw byte value, so it depends only on which digests
    were supplied. A single string or buffer is rejected instead of being
    iterated element by element, and a one-shot generator is consumed exactly
    once. Duplicates raise unless allow_duplicates is True, because two receipts
    sharing a digest means something upstream is broken and an anchor should
    refuse rather than silently absorb it.
    """
    if isinstance(values, (str, bytes, bytearray, memoryview)):
        raise DigestTypeError(
            "expected a collection of digests, got a single "
            f"{type(values).__name__}"
        )
    try:
        supplied = list(values)
    except TypeError as exc:
        raise DigestTypeError(
            f"expected an iterable of digests, got {type(values).__name__}"
        ) from exc

    digests = [normalise_digest(value) for value in supplied]
    digests.sort()
    if not allow_duplicates:
        for previous, current in zip(digests, digests[1:]):
            if previous == current:
                raise DuplicateDigestError(
                    f"duplicate digest {current.hex()} appears more than once"
                )
    return digests


# --------------------------------------------------------------------------
# Hashes
# --------------------------------------------------------------------------


def _leaf_hash(digest: bytes) -> bytes:
    return hashlib.sha512(_LEAF_PREFIX + digest).digest()


def _node_hash(left: bytes, right: bytes) -> bytes:
    return hashlib.sha512(_NODE_PREFIX + left + right).digest()


def leaf_hash(digest: bytes) -> bytes:
    """RFC 6962-shaped leaf hash: SHA512(0x00 || digest).

    The 0x00 prefix is what stops a leaf from ever being replayed as an interior
    node. Rejects a digest that is not 64 bytes with DigestLengthError.
    """
    return _leaf_hash(normalise_digest(digest))


def node_hash(left: bytes, right: bytes) -> bytes:
    """RFC 6962-shaped interior node hash: SHA512(0x01 || left || right).

    Both arguments must be 64-byte hashes; anything else raises DigestLengthError.
    """
    return _node_hash(normalise_digest(left), normalise_digest(right))


# --------------------------------------------------------------------------
# Tree shape
# --------------------------------------------------------------------------


def _split(count: int) -> int:
    """Largest power of two strictly less than count. Only called with count > 1."""
    return 1 << ((count - 1).bit_length() - 1)


def _subtree_root(leaves: Sequence[bytes], lo: int, hi: int) -> bytes:
    count = hi - lo
    if count == 1:
        return _leaf_hash(leaves[lo])
    split = _split(count)
    return _node_hash(
        _subtree_root(leaves, lo, lo + split),
        _subtree_root(leaves, lo + split, hi),
    )


def _subtree_path(leaves: Sequence[bytes], lo: int, hi: int, index: int) -> list[bytes]:
    count = hi - lo
    if count == 1:
        return []
    split = _split(count)
    mid = lo + split
    if index < mid:
        return _subtree_path(leaves, lo, mid, index) + [_subtree_root(leaves, mid, hi)]
    return _subtree_path(leaves, mid, hi, index) + [_subtree_root(leaves, lo, mid)]


def _path_length(index: int, leaf_count: int) -> int:
    """Sibling count between one leaf and the root, from the split rule alone."""
    depth = 0
    while leaf_count > 1:
        split = _split(leaf_count)
        if index < split:
            leaf_count = split
        else:
            index -= split
            leaf_count -= split
        depth += 1
    return depth


def _check_position(index: int, leaf_count: int) -> None:
    if isinstance(index, bool) or not isinstance(index, int):
        raise LeafCountError(f"index must be an int, got {type(index).__name__}")
    if isinstance(leaf_count, bool) or not isinstance(leaf_count, int):
        raise LeafCountError(
            f"leaf_count must be an int, got {type(leaf_count).__name__}"
        )
    if leaf_count < 1:
        raise LeafCountError(f"leaf_count must be at least 1, got {leaf_count}")
    if index < 0 or index >= leaf_count:
        raise LeafCountError(
            f"index {index} is outside 0..{leaf_count - 1}"
        )


def _normalise_path(path: Iterable[str]) -> list[bytes]:
    if isinstance(path, (str, bytes, bytearray, memoryview)):
        raise InclusionPathError(
            f"path must be a collection of hashes, got a single "
            f"{type(path).__name__}"
        )
    try:
        elements = list(path)
    except TypeError as exc:
        raise InclusionPathError(
            f"path must be iterable, got {type(path).__name__}"
        ) from exc
    return [normalise_digest(element) for element in elements]


# --------------------------------------------------------------------------
# Roots
# --------------------------------------------------------------------------


def epoch_root_bytes(
    digests: Iterable[str | bytes], allow_duplicates: bool = False
) -> bytes:
    """Fold one epoch's receipts into a single 64-byte root.

    Raises EmptyEpochError when no receipts are supplied, DuplicateDigestError
    when a digest repeats and allow_duplicates is False, and the DigestFormatError
    family when an element is malformed.
    """
    leaves = normalize_digests(digests, allow_duplicates=allow_duplicates)
    if not leaves:
        raise EmptyEpochError("epoch contains 0 receipts and has no root")
    return _subtree_root(leaves, 0, len(leaves))


def epoch_root(digests: Iterable[str | bytes], allow_duplicates: bool = False) -> str:
    """The epoch root as 128 lowercase hexadecimal characters."""
    return epoch_root_bytes(digests, allow_duplicates=allow_duplicates).hex()


# --------------------------------------------------------------------------
# Inclusion
# --------------------------------------------------------------------------


def inclusion_path(digests: Iterable[str | bytes], digest: str | bytes) -> list[str]:
    """Sibling hashes proving one digest belongs to this epoch, deepest first.

    The path carries no left/right flags. Orientation is re-derived by the
    verifier from index and leaf_count, so a party who rewrites the wire format
    cannot flip a branch without changing the root. Raises
    DigestNotInEpochError when the digest is absent, EmptyEpochError when there
    are no receipts, and DuplicateDigestError when the epoch is ambiguous.
    """
    leaves = normalize_digests(digests)
    if not leaves:
        raise EmptyEpochError("epoch contains 0 receipts and has no path")
    target = normalise_digest(digest)
    try:
        index = leaves.index(target)
    except ValueError as exc:
        raise DigestNotInEpochError(
            f"digest {target.hex()} is not in this epoch"
        ) from exc
    return [sibling.hex() for sibling in _subtree_path(leaves, 0, len(leaves), index)]


def root_from_path(
    digest: str | bytes,
    index: int,
    leaf_count: int,
    path: Iterable[str],
) -> str:
    """Recompute an epoch root from one digest, its position and its path.

    The strict sibling of verify_inclusion: it raises LeafCountError for a
    non-positive leaf_count or an out-of-range index, InclusionPathError when the
    path length does not match what the tree shape requires, and the
    DigestFormatError family for malformed digests or path elements.
    """
    leaf = normalise_digest(digest)
    _check_position(index, leaf_count)
    siblings = _normalise_path(path)
    expected = _path_length(index, leaf_count)
    if len(siblings) != expected:
        raise InclusionPathError(
            f"index {index} of {leaf_count} leaves needs {expected} path "
            f"elements, got {len(siblings)}"
        )

    directions: list[bool] = []
    cursor_index = index
    cursor_count = leaf_count
    while cursor_count > 1:
        split = _split(cursor_count)
        went_left = cursor_index < split
        directions.append(went_left)
        if went_left:
            cursor_count = split
        else:
            cursor_index -= split
            cursor_count -= split

    current = _leaf_hash(leaf)
    for sibling, went_left in zip(siblings, reversed(directions)):
        if went_left:
            current = _node_hash(current, sibling)
        else:
            current = _node_hash(sibling, current)
    return current.hex()


def verify_inclusion(
    digest: str | bytes,
    index: int,
    leaf_count: int,
    path: Iterable[str],
    root: str | bytes,
) -> bool:
    """Report whether one digest is included in the tree that produced `root`.

    Never raises. A malformed digest, a path of the wrong length for the given
    index and leaf_count, an out-of-range index or a non-positive leaf_count all
    return False, so a hostile caller receives a rejection rather than a
    traceback. Comparison uses hmac.compare_digest and the path length is derived
    from the tree shape, so a missing or padded element is refused rather than
    tolerated.
    """
    try:
        computed = root_from_path(digest, index, leaf_count, path)
        expected = normalise_digest(root).hex()
    except Exception:  # noqa: BLE001 - returning False is the documented contract
        return False
    return hmac.compare_digest(computed, expected)

# --------------------------------------------------------------------------
# Consistency
# --------------------------------------------------------------------------
#
# Inclusion proves one digest sits in one tree. Consistency proves one tree is a
# prefix of another, and without it an operator can present two histories that each
# verify on their own while no auditor can see that they forked.
#
# Unlike everything above, these take their leaves in the caller's order and never
# sort. At the checkpoint level the leaves are day roots appended in epoch_day order,
# and sorting them by hash value would destroy the append-only structure the proof
# exists to demonstrate.


def _normalise_log(leaves: Iterable[str | bytes]) -> list[bytes]:
    """Validate leaves as a sequence, preserving the order supplied."""
    if isinstance(leaves, (str, bytes, bytearray, memoryview)):
        raise DigestTypeError(
            f"expected a sequence of leaves, got a single {type(leaves).__name__}"
        )
    try:
        supplied = list(leaves)
    except TypeError as exc:
        raise DigestTypeError(
            f"expected an iterable of leaves, got {type(leaves).__name__}"
        ) from exc
    return [normalise_digest(leaf) for leaf in supplied]


def _subproof(
    leaves: Sequence[bytes], lo: int, hi: int, m: int, complete: bool
) -> list[bytes]:
    """RFC 6962 SUBPROOF over leaves[lo:hi] for the older size m."""
    count = hi - lo
    if m == count:
        return [] if complete else [_subtree_root(leaves, lo, hi)]
    split = _split(count)
    mid = lo + split
    if m <= split:
        return _subproof(leaves, lo, mid, m, complete) + [
            _subtree_root(leaves, mid, hi)
        ]
    return _subproof(leaves, mid, hi, m - split, False) + [
        _subtree_root(leaves, lo, mid)
    ]


def root_at_size(leaves: Iterable[str | bytes], size: int) -> str:
    """Root of the first `size` leaves, in the order they were supplied.

    Raises LeafCountError when size is not an int, is below one, or exceeds the
    number of leaves, and the DigestFormatError family for a malformed leaf.
    """
    if isinstance(size, bool) or not isinstance(size, int):
        raise LeafCountError(f"size must be an int, got {type(size).__name__}")
    ordered = _normalise_log(leaves)
    if size < 1:
        raise LeafCountError(f"size must be at least 1, got {size}")
    if size > len(ordered):
        raise LeafCountError(
            f"size {size} exceeds the {len(ordered)} leaves supplied"
        )
    return _subtree_root(ordered, 0, size).hex()


def consistency_path(
    old_leaves: Iterable[str | bytes], new_leaves: Iterable[str | bytes]
) -> list[str]:
    """RFC 6962 consistency proof, deepest first, with no direction flags.

    The older sequence must be a prefix of the newer one, because that is the only
    relationship a consistency proof can describe; two unrelated sets get
    ConsistencyRangeError rather than a proof of nothing. The verifier re-derives
    orientation from the two sizes alone, so a rewritten wire format cannot flip a
    branch without changing a root.
    """
    old = _normalise_log(old_leaves)
    new = _normalise_log(new_leaves)
    if not old or not new:
        raise ConsistencyRangeError("both tree sizes must be at least 1")
    if len(old) > len(new):
        raise ConsistencyRangeError(
            f"old size {len(old)} exceeds new size {len(new)}"
        )
    if new[: len(old)] != old:
        raise ConsistencyRangeError(
            "the older leaf sequence is not a prefix of the newer one"
        )
    return [node.hex() for node in _subproof(new, 0, len(new), len(old), True)]


def verify_consistency(
    old_size: int,
    new_size: int,
    old_root: str | bytes,
    new_root: str | bytes,
    path: Iterable[str],
) -> bool:
    """Report whether the tree of new_size extends the one of old_size.

    Never raises, matching verify_inclusion: a malformed root, a path that cannot
    describe the two sizes, or arithmetic that runs off the end all return False.
    """
    try:
        if isinstance(old_size, bool) or not isinstance(old_size, int):
            return False
        if isinstance(new_size, bool) or not isinstance(new_size, int):
            return False
        if old_size < 1 or new_size < 1 or old_size > new_size:
            return False
        old_digest = normalise_digest(old_root)
        new_digest = normalise_digest(new_root)
        nodes = _normalise_path(path)
        if old_size == new_size:
            return not nodes and hmac.compare_digest(old_digest, new_digest)
        if not nodes:
            return False

        # The older root is implicit when the older size is a power of two, and
        # carried explicitly in the proof when it is not.
        proof = [old_digest, *nodes] if old_size & (old_size - 1) == 0 else nodes

        first = old_size - 1
        last = new_size - 1
        while first & 1:
            first >>= 1
            last >>= 1

        old_running = new_running = proof[0]
        for node in proof[1:]:
            if last == 0:
                return False
            if first & 1 or first == last:
                old_running = _node_hash(node, old_running)
                new_running = _node_hash(node, new_running)
                while first and not first & 1:
                    first >>= 1
                    last >>= 1
            else:
                new_running = _node_hash(new_running, node)
            first >>= 1
            last >>= 1

        return (
            last == 0
            and hmac.compare_digest(old_running, old_digest)
            and hmac.compare_digest(new_running, new_digest)
        )
    except Exception:  # noqa: BLE001 - returning False is the documented contract
        return False

def log_inclusion_path(leaves: Iterable[str | bytes], index: int) -> list[str]:
    """Inclusion path for the leaf at `index` of a log, in supplied order.

    inclusion_path() is for the sorted-set day tree: it sorts the digests and
    finds the one being proved. A checkpoint log is append-ordered by day, so
    its path is taken at a position, not looked up by value. The path shape is
    the same RFC 6962 split, so root_from_path and verify_inclusion check it.
    """
    ordered = _normalise_log(leaves)
    _check_position(index, len(ordered))
    return [node.hex() for node in _subtree_path(ordered, 0, len(ordered), index)]


def checkpoint_leaf(epoch_day: int, day_root: str | bytes) -> str:
    """The leaf a checkpoint tree stores for one day, as lowercase hexadecimal.

    The day number is inside the preimage, so a checkpoint leaf cannot be moved
    onto another day, and CHECKPOINT_DOMAIN keeps it a different family from a
    receipt leaf. Without that, the two levels share a hash structure and a proof
    from one would be indistinguishable from a proof in the other.
    """
    if isinstance(epoch_day, bool) or not isinstance(epoch_day, int):
        raise LeafCountError(
            f"epoch_day must be an int, got {type(epoch_day).__name__}"
        )
    if epoch_day < 0:
        raise LeafCountError(f"epoch_day must be non-negative, got {epoch_day}")
    root = normalise_digest(day_root)
    return hashlib.sha512(
        CHECKPOINT_DOMAIN + epoch_day.to_bytes(4, "big") + root
    ).hexdigest()
