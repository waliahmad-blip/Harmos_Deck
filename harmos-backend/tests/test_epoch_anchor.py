"""Tests for `harmos.lib.epoch` — the RFC 6962-shaped receipt-digest index.

The epoch section below is complete: sorted-leaf Merkle roots, inclusion-path
construction, inclusion verification, and a conformance section against
`harmos.lib.merkle` (same tree shape, versioned domain prefixes, insertion
order preserved).

The anchors section covers `harmos.lib.anchors_ots` — OpenTimestamps submission
of an epoch root to two calendars and resolution of a proof against a Bitcoin
node — and `scripts.anchor_epoch`, the cron entrypoint that seals one UTC day.
Both run against loopback fakes: a real calendar is never contacted and a real
node is never required, because a test that needs the internet is a test that
fails for reasons unrelated to the code.

Everything here is deterministic: fixed seeds, no clock, no filesystem, no
network, no environment.
"""

from __future__ import annotations

import ast
import asyncio
import hashlib
import importlib
import itertools
import json
import os
import random
import re
import socket
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from opentimestamps.core.notary import (
    BitcoinBlockHeaderAttestation,
    PendingAttestation,
)
from opentimestamps.core.serialize import BytesSerializationContext
from opentimestamps.core.timestamp import Timestamp

from harmos.database import _build_async_engine, engine_for
from harmos.lib import anchors_ots as ots
from harmos.lib import epoch, merkle
from harmos.services.sentinel_service import (
    AnomalySeverity,
    SentinelError,
    classify_stale_epochs,
)
from scripts import anchor_epoch as anchor_script
from scripts import check_anchors as check_script

# ---------------------------------------------------------------------------
# Fixed inputs and local reference implementations
# ---------------------------------------------------------------------------

_SEED = 20261030
_POOL_SIZE = 64


def _make_digests(count: int, seed: int = _SEED) -> list[bytes]:
    """Deterministic 32-byte digests, unrelated to any fixture on disk."""
    rng = random.Random(seed)
    return [
        bytes(rng.getrandbits(8) for _ in range(epoch.DIGEST_BYTES))
        for _ in range(count)
    ]


_POOL = sorted(_make_digests(_POOL_SIZE))
_ABSENT = _make_digests(1, seed=_SEED + 1)[0]


def _leaves(count: int) -> list[bytes]:
    """The first `count` pooled digests, already in sorted order."""
    return _POOL[:count]


def _largest_pow2_below(count: int) -> int:
    """Largest power of two strictly below `count`, derived by doubling.

    Deliberately not the module's own helper: this is the independent statement
    of the split rule that the known-answer test checks against.
    """
    split = 1
    while split * 2 < count:
        split *= 2
    return split


def _reference_root(leaves: list[bytes]) -> bytes:
    """RFC 6962 root computed from scratch with the documented 0x00/0x01 rule."""
    if len(leaves) == 1:
        return hashlib.sha512(b"\x00" + leaves[0]).digest()
    split = _largest_pow2_below(len(leaves))
    left = _reference_root(leaves[:split])
    right = _reference_root(leaves[split:])
    return hashlib.sha512(b"\x01" + left + right).digest()


def _merkle_reference_root(leaves: list[bytes]) -> bytes:
    """Same shape as _reference_root, but with the merkle module's prefixes."""
    if len(leaves) == 1:
        return hashlib.sha512(merkle.DOMAIN_LEAF + leaves[0]).digest()
    split = _largest_pow2_below(len(leaves))
    left = _merkle_reference_root(leaves[:split])
    right = _merkle_reference_root(leaves[split:])
    return hashlib.sha512(merkle.DOMAIN_NODE + left + right).digest()


def _height(index: int, leaf_count: int) -> int:
    """Sibling count implied by the split rule, written out independently."""
    depth = 0
    while leaf_count > 1:
        split = _largest_pow2_below(leaf_count)
        if index < split:
            leaf_count = split
        else:
            index -= split
            leaf_count -= split
        depth += 1
    return depth


def _flip_hex_char(element: str, position: int) -> str:
    replacement = "0" if element[position] != "0" else "1"
    return element[:position] + replacement + element[position + 1 :]


# ---------------------------------------------------------------------------
# 1. Primitives
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("digest", _leaves(4))
def test_leaf_hash_matches_reference(digest: bytes) -> None:
    assert epoch.leaf_hash(digest) == hashlib.sha512(b"\x00" + digest).digest()


def test_leaf_hash_accepts_hex_text() -> None:
    digest = _POOL[0]
    assert epoch.leaf_hash(digest.hex()) == epoch.leaf_hash(digest)


@pytest.mark.parametrize(("left", "right"), list(itertools.combinations(_leaves(4), 2)))
def test_node_hash_matches_reference(left: bytes, right: bytes) -> None:
    expected = hashlib.sha512(b"\x01" + left + right).digest()
    assert epoch.node_hash(left, right) == expected


@pytest.mark.parametrize(("left", "right"), list(itertools.combinations(_leaves(5), 2)))
def test_node_hash_is_not_commutative(left: bytes, right: bytes) -> None:
    assert epoch.node_hash(left, right) != epoch.node_hash(right, left)


def test_leaf_hash_never_equals_node_hash() -> None:
    leaves = _leaves(6)
    leaf_hashes = {epoch.leaf_hash(d) for d in leaves}
    node_hashes = {epoch.node_hash(a, b) for a, b in itertools.combinations(leaves, 2)}
    assert leaf_hashes.isdisjoint(node_hashes)


def test_leaf_hash_returns_32_bytes() -> None:
    result = epoch.leaf_hash(_POOL[0])
    assert isinstance(result, bytes)
    assert len(result) == epoch.DIGEST_BYTES


# ---------------------------------------------------------------------------
# 2. normalise_digest
# ---------------------------------------------------------------------------


def test_normalise_digest_accepts_all_equivalent_forms() -> None:
    raw = _POOL[7]
    assert epoch.normalise_digest(raw.hex()) == raw
    assert epoch.normalise_digest(raw.hex().upper()) == raw
    assert epoch.normalise_digest(raw) == raw
    assert epoch.normalise_digest(bytearray(raw)) == raw
    assert epoch.normalise_digest(memoryview(raw)) == raw


@pytest.mark.parametrize("length", [63, 65, 0, 128])
def test_normalise_digest_rejects_wrong_byte_length(length: int) -> None:
    with pytest.raises(epoch.DigestLengthError, match=rf"got {length}\b"):
        epoch.normalise_digest(b"\x00" * length)


@pytest.mark.parametrize("length", [127, 129, 0, 126])
def test_normalise_digest_rejects_wrong_hex_length(length: int) -> None:
    with pytest.raises(epoch.DigestLengthError, match=rf"got {length}\b"):
        epoch.normalise_digest("a" * length)


@pytest.mark.parametrize("text", ["zz" * 64, "a" * 127 + "g", "-" * 128])
def test_normalise_digest_rejects_non_hex_characters(text: str) -> None:
    with pytest.raises(epoch.DigestHexError, match="non-hexadecimal"):
        epoch.normalise_digest(text)


def test_normalise_digest_rejects_non_ascii_string() -> None:
    with pytest.raises(epoch.DigestHexError, match="non-hexadecimal"):
        epoch.normalise_digest("\u00e9" * epoch.DIGEST_HEX_LEN)


@pytest.mark.parametrize(
    ("value", "type_name"),
    [(12345, "int"), (None, "NoneType"), ([b"x" * 32], "list"), (3.5, "float")],
)
def test_normalise_digest_rejects_wrong_types(value: object, type_name: str) -> None:
    with pytest.raises(epoch.DigestTypeError, match=rf"got {type_name}\b"):
        epoch.normalise_digest(value)  # type: ignore[arg-type]


def test_normalise_digest_rejects_bool_without_coercion() -> None:
    with pytest.raises(epoch.DigestTypeError, match="got bool"):
        epoch.normalise_digest(True)  # type: ignore[arg-type]
    assert isinstance(epoch.DigestTypeError("x"), TypeError)


# ---------------------------------------------------------------------------
# 3. normalize_digests
# ---------------------------------------------------------------------------


def test_normalize_digests_sorts_bytewise() -> None:
    shuffled = list(reversed(_leaves(6)))
    result = epoch.normalize_digests(shuffled)
    assert result == sorted(_leaves(6))
    assert result == [epoch.normalise_digest(value) for value in sorted(_leaves(6))]


def test_normalize_digests_rejects_duplicates() -> None:
    duplicated = [_POOL[0], _POOL[1], _POOL[0]]
    with pytest.raises(epoch.DuplicateDigestError, match=re.escape(_POOL[0].hex())):
        epoch.normalize_digests(duplicated)


def test_normalize_digests_allows_duplicates_when_requested() -> None:
    duplicated = [_POOL[0], _POOL[1], _POOL[0]]
    result = epoch.normalize_digests(duplicated, allow_duplicates=True)
    assert len(result) == len(duplicated)
    assert result == epoch.normalize_digests(duplicated, allow_duplicates=True)


def test_normalize_digests_empty_is_list_but_root_raises() -> None:
    assert epoch.normalize_digests([]) == []
    with pytest.raises(epoch.EmptyEpochError):
        epoch.epoch_root([])


def test_normalize_digests_consumes_generator_once() -> None:
    source = _leaves(3)
    generator = (digest for digest in source)
    assert epoch.normalize_digests(generator) == sorted(source)
    with pytest.raises(StopIteration):
        next(generator)


def test_normalize_digests_validates_every_element() -> None:
    values = [_POOL[0], _POOL[1], b"\x00" * 63, _POOL[2]]
    with pytest.raises(epoch.DigestLengthError, match="got 63"):
        epoch.normalize_digests(values)


def test_normalize_digests_rejects_a_single_buffer() -> None:
    with pytest.raises(epoch.DigestTypeError):
        epoch.normalize_digests(_POOL[0])  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 4. epoch_root / epoch_root_bytes
# ---------------------------------------------------------------------------


def test_epoch_root_single_leaf() -> None:
    digest = _POOL[3]
    assert epoch.epoch_root([digest]) == epoch.leaf_hash(digest).hex()


def test_epoch_root_hex_shape_and_bytes_agreement() -> None:
    leaves = _leaves(7)
    root_hex = epoch.epoch_root(leaves)
    root_bytes = epoch.epoch_root_bytes(leaves)
    assert isinstance(root_hex, str)
    assert len(root_hex) == epoch.DIGEST_HEX_LEN
    assert root_hex == root_hex.lower()
    assert isinstance(root_bytes, bytes)
    assert len(root_bytes) == epoch.DIGEST_BYTES
    assert root_bytes.hex() == root_hex


@pytest.mark.parametrize("size", list(range(2, 13)))
def test_epoch_root_is_order_invariant(size: int) -> None:
    leaves = _leaves(size)
    expected = epoch.epoch_root(leaves)
    rng = random.Random(_SEED + size)
    for _ in range(20):
        shuffled = leaves[:]
        rng.shuffle(shuffled)
        assert epoch.epoch_root(shuffled) == expected


def test_epoch_root_survives_reversal() -> None:
    leaves = _leaves(9)
    reversed_leaves = list(reversed(leaves))
    assert reversed_leaves != leaves
    assert epoch.epoch_root(reversed_leaves) == epoch.epoch_root(leaves)


def test_epoch_root_rejects_duplicates_by_default() -> None:
    leaves = [_POOL[2], _POOL[5], _POOL[2]]
    with pytest.raises(epoch.DuplicateDigestError, match=re.escape(_POOL[2].hex())):
        epoch.epoch_root(leaves)


def test_epoch_root_allow_duplicates_is_stable() -> None:
    leaves = [_POOL[2], _POOL[5], _POOL[2], _POOL[5]]
    first = epoch.epoch_root(leaves, allow_duplicates=True)
    second = epoch.epoch_root(list(reversed(leaves)), allow_duplicates=True)
    assert first == second


def test_allow_duplicates_root_is_multiset_not_set() -> None:
    # A repeated digest is a second leaf at a second position, so the tree grows
    # and the root cannot equal the root of the de-duplicated set. Asserting the
    # opposite would pin a false contract.
    digest, other = _POOL[2], _POOL[5]
    with_duplicate = epoch.epoch_root([digest, other, digest], allow_duplicates=True)
    without_duplicate = epoch.epoch_root([digest, other])
    assert with_duplicate != without_duplicate


def test_epoch_root_empty_raises() -> None:
    with pytest.raises(epoch.EmptyEpochError, match="0 receipts"):
        epoch.epoch_root([])
    with pytest.raises(epoch.EmptyEpochError, match="0 receipts"):
        epoch.epoch_root_bytes([])


def test_epoch_root_known_answer_five_leaves() -> None:
    # Split of five leaves is four-plus-one; the left four split two-plus-two.
    # Computed here from hashlib only, so a wrong split rule fails this test
    # while leaving the self-consistency tests green.
    leaves = _leaves(5)
    assert _largest_pow2_below(5) == 4
    left_four = _reference_root(leaves[:4])
    right_one = _reference_root(leaves[4:])
    expected = hashlib.sha512(b"\x01" + left_four + right_one).hexdigest()
    assert expected == _reference_root(leaves).hex()
    assert epoch.epoch_root(leaves) == expected


# ---------------------------------------------------------------------------
# 5. inclusion_path
# ---------------------------------------------------------------------------


def test_inclusion_path_length_matches_split_height() -> None:
    for leaf_count in range(1, 18):
        leaves = _leaves(leaf_count)
        for index in range(leaf_count):
            path = epoch.inclusion_path(leaves, leaves[index])
            assert len(path) == _height(index, leaf_count), (
                f"n={leaf_count} index={index}"
            )


def test_inclusion_path_elements_are_lowercase_hex() -> None:
    leaves = _leaves(11)
    path = epoch.inclusion_path(leaves, leaves[6])
    for element in path:
        assert len(element) == epoch.DIGEST_HEX_LEN
        assert element == element.lower()
        assert all(char in "0123456789abcdef" for char in element)


def test_inclusion_path_is_deterministic() -> None:
    leaves = _leaves(10)
    first = epoch.inclusion_path(leaves, leaves[4])
    second = epoch.inclusion_path(leaves, leaves[4])
    assert first == second


def test_inclusion_path_ignores_input_order() -> None:
    leaves = _leaves(12)
    target = leaves[3]
    expected = epoch.inclusion_path(leaves, target)
    rng = random.Random(_SEED + 99)
    for _ in range(10):
        shuffled = leaves[:]
        rng.shuffle(shuffled)
        assert epoch.inclusion_path(shuffled, target) == expected


def test_inclusion_path_missing_digest_raises() -> None:
    with pytest.raises(epoch.DigestNotInEpochError, match=re.escape(_ABSENT.hex())):
        epoch.inclusion_path(_leaves(6), _ABSENT)


def test_inclusion_path_single_leaf_is_empty() -> None:
    digest = _POOL[0]
    assert epoch.inclusion_path([digest], digest) == []


# ---------------------------------------------------------------------------
# 6. verify_inclusion
# ---------------------------------------------------------------------------


def test_round_trip_all_shapes() -> None:
    for leaf_count in range(1, 18):
        leaves = _leaves(leaf_count)
        root = epoch.epoch_root(leaves)
        for index in range(leaf_count):
            path = epoch.inclusion_path(leaves, leaves[index])
            outcome = epoch.verify_inclusion(leaves[index], index, leaf_count, path, root)
            assert outcome is True, f"n={leaf_count} index={index} path={path}"


def test_tampered_path_element_is_always_rejected() -> None:
    checked = 0
    for leaf_count in (2, 3, 4, 5, 8, 9):
        leaves = _leaves(leaf_count)
        root = epoch.epoch_root(leaves)
        for index in range(leaf_count):
            path = epoch.inclusion_path(leaves, leaves[index])
            for position, element in enumerate(path):
                for char_index in range(len(element)):
                    tampered = list(path)
                    tampered[position] = _flip_hex_char(element, char_index)
                    outcome = epoch.verify_inclusion(
                        leaves[index], index, leaf_count, tampered, root
                    )
                    assert outcome is False, (
                        f"n={leaf_count} index={index} element={position} char={char_index}"
                    )
                    checked += 1
    assert checked > 1000


def test_wrong_root_is_rejected() -> None:
    leaves = _leaves(6)
    other_root = epoch.epoch_root(sorted(_make_digests(6, seed=_SEED + 7)))
    for index in (0, 3, 5):
        path = epoch.inclusion_path(leaves, leaves[index])
        assert epoch.verify_inclusion(leaves[index], index, 6, path, other_root) is False


def test_wrong_index_is_rejected() -> None:
    size = 4
    leaves = _leaves(size)
    root = epoch.epoch_root(leaves)
    path = epoch.inclusion_path(leaves, leaves[0])
    # Same path length, different index.
    assert epoch.verify_inclusion(leaves[0], 1, size, path, root) is False
    # Different index whose required path length also changes.
    odd = _leaves(5)
    odd_root = epoch.epoch_root(odd)
    odd_path = epoch.inclusion_path(odd, odd[0])
    assert epoch.verify_inclusion(odd[0], 4, 5, odd_path, odd_root) is False


def test_path_length_off_by_one_is_rejected() -> None:
    size = 4
    leaves = _leaves(size)
    root = epoch.epoch_root(leaves)
    path = epoch.inclusion_path(leaves, leaves[1])
    assert epoch.verify_inclusion(leaves[1], 1, size, path[:-1], root) is False
    assert epoch.verify_inclusion(leaves[1], 1, size, path + [path[-1]], root) is False
    assert epoch.verify_inclusion(leaves[1], 1, size, [], root) is False


@pytest.mark.parametrize(
    ("index", "leaf_count"),
    [(4, 4), (5, 4), (-1, 4), (0, 0), (0, -5), (-3, -5)],
)
def test_out_of_range_positions_are_rejected(index: int, leaf_count: int) -> None:
    leaves = _leaves(4)
    root = epoch.epoch_root(leaves)
    path = epoch.inclusion_path(leaves, leaves[0])
    assert epoch.verify_inclusion(leaves[0], index, leaf_count, path, root) is False


@pytest.mark.parametrize(
    "path_element",
    ["zz" * 64, "a" * 127, "a" * 129, "g" * 128, ""],
)
def test_malformed_path_entries_are_rejected(path_element: str) -> None:
    size = 2
    leaves = _leaves(size)
    root = epoch.epoch_root(leaves)
    assert epoch.verify_inclusion(leaves[0], 0, size, [path_element], root) is False


def test_short_digest_is_rejected() -> None:
    leaves = _leaves(2)
    root = epoch.epoch_root(leaves)
    path = epoch.inclusion_path(leaves, leaves[0])
    assert epoch.verify_inclusion(leaves[0][:63], 0, 2, path, root) is False


@pytest.mark.parametrize(
    ("digest", "index", "leaf_count", "path", "root"),
    [
        (None, 0, 1, [], "00" * 64),
        (0, 0, 1, [], "00" * 64),
        (3.14, 0, 1, [], "00" * 64),
        ("", 0, 1, [], "00" * 64),
        ("zz", 0, 1, [], "00" * 64),
        (b"", 0, 1, [], "00" * 64),
        ({}, 0, 1, [], "00" * 64),
        (_POOL[0], 0, 1, [], None),
        (_POOL[0], 0, 1, [], []),
        (_POOL[0], 0, 1, [], 12),
        (_POOL[0], 0, 1, "not-a-path", epoch.leaf_hash(_POOL[0]).hex()),
        (_POOL[0], 0, 1, (x for x in ["zz"]), epoch.leaf_hash(_POOL[0]).hex()),
        (_POOL[0], 0, 1, None, epoch.leaf_hash(_POOL[0]).hex()),
        (_POOL[0], 0, 0, [], epoch.leaf_hash(_POOL[0]).hex()),
    ],
    ids=lambda value: type(value).__name__,
)
def test_hostile_inputs_return_false(
    digest: object, index: object, leaf_count: object, path: object, root: object
) -> None:
    outcome = epoch.verify_inclusion(digest, index, leaf_count, path, root)  # type: ignore[arg-type]
    assert outcome is False
    assert isinstance(outcome, bool)


def test_verify_inclusion_returns_exact_bool() -> None:
    leaves = _leaves(2)
    root = epoch.epoch_root(leaves)
    path = epoch.inclusion_path(leaves, leaves[0])
    accepted = epoch.verify_inclusion(leaves[0], 0, 2, path, root)
    rejected = epoch.verify_inclusion(leaves[1], 0, 2, path, root)
    assert accepted is True
    assert rejected is False
    assert isinstance(accepted, bool)
    assert isinstance(rejected, bool)


# ---------------------------------------------------------------------------
# 7. root_from_path — the strict sibling
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("leaf_count", "index"), [(1, 0), (2, 0), (2, 1), (4, 0)])
def test_root_from_path_matches_epoch_root_on_honest_path(
    leaf_count: int, index: int
) -> None:
    leaves = _leaves(leaf_count)
    path = epoch.inclusion_path(leaves, leaves[index])
    rebuilt = epoch.root_from_path(leaves[index], index, leaf_count, path)
    assert rebuilt == epoch.epoch_root(leaves)


@pytest.mark.parametrize(
    ("index", "leaf_count", "fragment"),
    [
        (4, 4, "outside 0..3"),
        (9, 4, "outside 0..3"),
        (-1, 4, "outside 0..3"),
        (0, 0, "at least 1, got 0"),
        (0, -1, "at least 1, got -1"),
    ],
)
def test_root_from_path_rejects_bad_position(
    index: int, leaf_count: int, fragment: str
) -> None:
    leaves = _leaves(4)
    with pytest.raises(epoch.LeafCountError, match=re.escape(fragment)):
        epoch.root_from_path(leaves[0], index, leaf_count, [])


@pytest.mark.parametrize(
    ("index", "leaf_count", "type_name"),
    [(True, 2, "bool"), (0, True, "bool"), (1.0, 2, "float"), (0, 2.0, "float")],
)
def test_root_from_path_rejects_non_int_position(
    index: object, leaf_count: object, type_name: str
) -> None:
    leaves = _leaves(2)
    with pytest.raises(epoch.LeafCountError, match=rf"got {type_name}\b"):
        epoch.root_from_path(leaves[0], index, leaf_count, [])  # type: ignore[arg-type]


def test_root_from_path_rejects_path_length_mismatch() -> None:
    leaves = _leaves(4)
    path = epoch.inclusion_path(leaves, leaves[0])
    assert len(path) == 2
    with pytest.raises(
        epoch.InclusionPathError, match=r"needs 2 path elements, got 1"
    ):
        epoch.root_from_path(leaves[0], 0, 4, path[:-1])
    with pytest.raises(
        epoch.InclusionPathError, match=r"needs 2 path elements, got 3"
    ):
        epoch.root_from_path(leaves[0], 0, 4, path + [path[-1]])


@pytest.mark.parametrize(
    ("digest", "expected"),
    [("zz" * 64, epoch.DigestHexError), (b"\x00" * 63, epoch.DigestLengthError)],
)
def test_root_from_path_rejects_malformed_digest(
    digest: object, expected: type[Exception]
) -> None:
    with pytest.raises(expected):
        epoch.root_from_path(digest, 0, 1, [])  # type: ignore[arg-type]


def test_root_from_path_errors_are_epoch_errors() -> None:
    leaves = _leaves(4)
    probes = [
        lambda: epoch.root_from_path(leaves[0], 4, 4, []),
        lambda: epoch.root_from_path(leaves[0], 0, 0, []),
        lambda: epoch.root_from_path(leaves[0], 0, 4, []),
        lambda: epoch.root_from_path("zz" * 64, 0, 1, []),
        lambda: epoch.root_from_path(leaves[0], 0, 1, ["zz" * 64]),
    ]
    raised = 0
    for probe in probes:
        with pytest.raises(epoch.EpochError) as excinfo:
            probe()
        assert isinstance(excinfo.value, epoch.EpochError)
        raised += 1
    assert raised == len(probes)


# ---------------------------------------------------------------------------
# 8. Conformance against harmos.lib.merkle
# ---------------------------------------------------------------------------


def test_merkle_shape_equivalence() -> None:
    # Same split rule, same leaf order, different domain prefixes. If this fails,
    # one of the two modules builds a different tree and that is a real finding.
    for size in range(1, 17):
        leaves = _leaves(size)
        expected = _merkle_reference_root(leaves).hex()
        assert expected == merkle.MerkleTree(list(leaves)).root.hex(), f"n={size}"


def test_prefix_divergence() -> None:
    # Different domain prefixes by design, so a stored anchor must record which
    # convention produced it.
    for size in range(2, 9):
        leaves = _leaves(size)
        assert epoch.epoch_root(leaves) != merkle.MerkleTree(list(leaves)).root.hex()


def test_order_divergence() -> None:
    # epoch.py sorts because SQLite returns rows in arbitrary order and an anchor
    # must be reproducible; MerkleTree preserves caller order by contract.
    for size in (4, 5):
        leaves = _leaves(size)
        shuffled = list(reversed(leaves))
        assert shuffled != leaves
        assert epoch.epoch_root(shuffled) == epoch.epoch_root(leaves)
        assert (
            merkle.MerkleTree(shuffled).root.hex()
            != merkle.MerkleTree(leaves).root.hex()
        )


def test_empty_tree_divergence() -> None:
    # Deliberate and pinned: an epoch with no receipts must not produce a root.
    assert merkle.MerkleTree([]).root == merkle.EMPTY_ROOT
    with pytest.raises(epoch.EmptyEpochError):
        epoch.epoch_root([])


# ---------------------------------------------------------------------------
# 9. Meta: every exception in the taxonomy is reachable
# ---------------------------------------------------------------------------

_TAXONOMY = (
    epoch.EpochError,
    epoch.EmptyEpochError,
    epoch.DigestFormatError,
    epoch.DigestLengthError,
    epoch.DigestHexError,
    epoch.DigestTypeError,
    epoch.DuplicateDigestError,
    epoch.InclusionPathError,
    epoch.LeafCountError,
    epoch.DigestNotInEpochError,
)

_ABSTRACT_BASES = frozenset({epoch.EpochError, epoch.DigestFormatError})

_PROBES = (
    (lambda: epoch.epoch_root([]), epoch.EmptyEpochError),
    (lambda: epoch.normalise_digest(b"\x00" * 63), epoch.DigestLengthError),
    (lambda: epoch.normalise_digest("zz" * 64), epoch.DigestHexError),
    (lambda: epoch.normalise_digest(3.5), epoch.DigestTypeError),
    (lambda: epoch.epoch_root([_POOL[0], _POOL[0]]), epoch.DuplicateDigestError),
    (lambda: epoch.root_from_path(_leaves(4)[0], 0, 4, []), epoch.InclusionPathError),
    (lambda: epoch.root_from_path(_leaves(4)[0], 4, 4, []), epoch.LeafCountError),
    (lambda: epoch.inclusion_path(_leaves(4), _ABSENT), epoch.DigestNotInEpochError),
)


def test_every_exception_is_reachable() -> None:
    raised: set[type[BaseException]] = set()
    for probe, expected in _PROBES:
        with pytest.raises(expected) as excinfo:
            probe()
        assert type(excinfo.value) is expected, (
            f"{expected.__name__} probe raised {type(excinfo.value).__name__}"
        )
        raised.add(type(excinfo.value))

    concrete = [cls for cls in _TAXONOMY if cls not in _ABSTRACT_BASES]
    for cls in concrete:
        assert cls in raised, f"{cls.__name__} is never raised by any probe"

    for cls in _TAXONOMY:
        assert any(issubclass(found, cls) for found in raised), (
            f"{cls.__name__} is not a superclass of anything raised here"
        )

    assert len(_TAXONOMY) == 10
    assert issubclass(epoch.EmptyEpochError, ValueError)
    assert issubclass(epoch.DigestTypeError, TypeError)
    assert issubclass(epoch.DigestLengthError, epoch.DigestFormatError)
    assert issubclass(epoch.DigestHexError, epoch.DigestFormatError)

    # --- anchors_ots (calendar submission, Bitcoin-side verification) and
# --- anchor_epoch (the cron entrypoint that seals one UTC day) --------------

_OTS_ROOT_HEX = hashlib.sha256(b"anchors-ots-suite-root").hexdigest()
_OTS_ROOT_BYTES = bytes.fromhex(_OTS_ROOT_HEX)
_ANCHOR_DAY = "20260704"
_EMPTY_ANCHOR_DAY = "20260705"

_EPOCH_ANCHOR_COLUMN_NAMES = frozenset(
    {
        "id",
        "anchor_id",
        "epoch_day",
        "merkle_root",
        "root_domain",
        "receipt_count",
        "leaf_set_digest",
        "calendar_urls",
        "status",
        "block_height",
        "submitted_at",
        "completed_at",
        "created_at",
    }
)
_ANCHOR_PROOF_COLUMN_NAMES = frozenset(
    {
        "id",
        "proof_id",
        "anchor_id",
        "calendar_url",
        "proof_format",
        "proof_bytes",
        "proof_sha256",
        "proof_bytes_len",
        "pending_attestations",
        "bitcoin_height",
        "received_at",
        "created_at",
    }
)


@pytest.fixture(autouse=True)
def loopback_only_sockets(monkeypatch):
    # No test in this section may reach a real calendar or a real node: a
    # stray production URL in a slip of configuration fails here, loudly,
    # instead of quietly touching the internet from a test run.
    real_connect = socket.socket.connect

    def _connect(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if host not in ("127.0.0.1", "::1", "localhost"):
            raise AssertionError(
                f"test attempted to connect to non-loopback address: {address!r}"
            )
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", _connect)


class _FakeCalendarServer:
    """Loopback stand-in for one OpenTimestamps calendar endpoint: a fixed
    payload served as application/octet-stream, or a bare status code."""

    def __init__(self, payload: bytes = b"", status: int = 200) -> None:
        self._payload = payload
        self._status = status
        self.url = ""

    def __enter__(self) -> "_FakeCalendarServer":
        payload, status = self._payload, self._status

        class _Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                if length:
                    self.rfile.read(length)
                if status == 200:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                else:
                    self.send_response(status)
                    self.send_header("Content-Length", "0")
                    self.end_headers()

            def log_message(self, *args) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.02},
            daemon=True,
        )
        self._thread.start()
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)
        return False


class _FakeBitcoinNodeServer:
    """Loopback JSON-RPC 1.0 node answering getblockcount/getblockheader."""

    def __init__(self, blockcount: int = 200) -> None:
        self._blockcount = blockcount
        self.url = ""

    def __enter__(self) -> "_FakeBitcoinNodeServer":
        blockcount = self._blockcount

        class _Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                try:
                    request = json.loads(raw)
                except ValueError:
                    request = {}
                if not isinstance(request, dict):
                    request = {}
                method = request.get("method")
                if method == "getblockcount":
                    result: Any = blockcount
                elif method == "getblockheader":
                    result = {
                        "hash": "00" * 32,
                        "height": blockcount,
                        "confirmations": 1,
                    }
                else:
                    result = None
                body = json.dumps(
                    {"result": result, "error": None, "id": request.get("id")}
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.02},
            daemon=True,
        )
        self._thread.start()
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)
        return False


def _pending_ots_proof(root: bytes) -> bytes:
    stamp = Timestamp(root)
    stamp.attestations.add(PendingAttestation("http://127.0.0.1:1"))
    context = BytesSerializationContext()
    stamp.serialize(context)
    # opentimestamps 0.5.0 spells this getbytes(); not getvalue/get_bytes.
    return context.getbytes()


def _complete_ots_proof(root: bytes, height: int) -> bytes:
    stamp = Timestamp(root)
    stamp.attestations.add(BitcoinBlockHeaderAttestation(height))
    context = BytesSerializationContext()
    stamp.serialize(context)
    return context.getbytes()


def _build_anchor_temp_db(directory: Path) -> Path:
    """Temporary database mirroring migrations/versions/0014_anchors_proofs.py.

    The column types are not decorative: the script writes floats into the
    timestamp columns and an integer into epoch_day, so a fixture that models
    them as DateTime and String produces failures that look like logic bugs.
    """
    directory.mkdir(parents=True, exist_ok=True)
    db_path = directory / "anchor_stage_tests.db"
    metadata = sa.MetaData()
    sa.Table(
        "epoch_anchors",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("anchor_id", sa.String(40), nullable=False, unique=True),
        sa.Column("epoch_day", sa.Integer, nullable=False, unique=True),
        sa.Column("merkle_root", sa.String(64), nullable=False),
        sa.Column("root_domain", sa.String(48), nullable=False),
        sa.Column("receipt_count", sa.Integer, nullable=False),
        sa.Column("leaf_set_digest", sa.String(64), nullable=False),
        sa.Column("calendar_urls", sa.Text, nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("block_height", sa.Integer, nullable=True),
        sa.Column("submitted_at", sa.Float, nullable=False),
        sa.Column("completed_at", sa.Float, nullable=True),
        sa.Column("created_at", sa.Float, nullable=False),
    )
    sa.Table(
        "anchor_proofs",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("proof_id", sa.String(40), nullable=False, unique=True),
        sa.Column("anchor_id", sa.String(40), nullable=False),
        sa.Column("calendar_url", sa.String(255), nullable=False),
        sa.Column("proof_format", sa.String(24), nullable=False),
        sa.Column("proof_bytes", sa.LargeBinary, nullable=False),
        sa.Column("proof_sha256", sa.String(64), nullable=False),
        sa.Column("proof_bytes_len", sa.Integer, nullable=False),
        sa.Column("pending_attestations", sa.Integer, nullable=False),
        sa.Column("bitcoin_height", sa.Integer, nullable=True),
        sa.Column("received_at", sa.Float, nullable=False),
        sa.Column("created_at", sa.Float, nullable=False),
        sa.UniqueConstraint("anchor_id", "calendar_url", name="uq_anchor_proofs_calendar"),
    )
    sa.Table(
        "ask_receipts",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("receipt_id", sa.String(40), nullable=False, unique=True),
        sa.Column("receipt_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.Float, nullable=False),
    )
    engine = sa.create_engine(f"sqlite:///{db_path}")
    try:
        metadata.create_all(engine)
    finally:
        engine.dispose()
    return db_path


@pytest.fixture()
def anchor_temp_db(tmp_path: Path) -> Path:
    return _build_anchor_temp_db(tmp_path)


class _AnchorScriptSettings:
    """Replacement for harmos.config.Settings: the cron script must write
    only to the temporary database this section builds."""

    def __init__(self, sqlite_path: str) -> None:
        self.USE_SQLITE = True
        self.SQLITE_PATH = sqlite_path
        self.DATABASE_URL = f"sqlite+aiosqlite:///{sqlite_path}"
        self.DATABASE_URL_SYNC = f"sqlite:///{sqlite_path}"
        # The engine contract in harmos.database reads all seven fields on both branches.
        # Supplying three of them turned every script test into an AttributeError that
        # looked like a regression in the script itself.
        self.DB_ECHO = False
        self.DB_POOL_SIZE = 5
        self.DB_MAX_OVERFLOW = 10


@pytest.fixture()
def anchor_script_settings(monkeypatch, anchor_temp_db: Path) -> Path:
    # The script calls Settings(), so the patched attribute must be callable —
    # an instance here raises TypeError before a single row is written.
    monkeypatch.setattr(
        anchor_script,
        "Settings",
        lambda: _AnchorScriptSettings(str(anchor_temp_db)),
    )
    return anchor_temp_db


def _insert_anchor_receipts(db_path: Path, day: str, hashes) -> None:
    """ask_receipts has no epoch_day column. The script selects a day by UTC
    bounds on created_at, so the fixture must place rows inside that window."""
    digits = day.replace("-", "")
    stamp = datetime(
        int(digits[0:4]),
        int(digits[4:6]),
        int(digits[6:8]),
        12,
        0,
        0,
        tzinfo=timezone.utc,
    ).timestamp()
    engine = sa.create_engine(f"sqlite:///{db_path}")
    try:
        with engine.begin() as connection:
            connection.execute(
                sa.text(
                    "INSERT INTO ask_receipts (receipt_id, receipt_hash, created_at) "
                    "VALUES (:receipt_id, :receipt_hash, :created_at)"
                ),
                [
                    {
                        "receipt_id": f"receipt-{index:05d}",
                        "receipt_hash": receipt_hash,
                        "created_at": stamp + index,
                    }
                    for index, receipt_hash in enumerate(hashes)
                ],
            )
    finally:
        engine.dispose()


def _fetch_anchor_rows(db_path: Path):
    engine = sa.create_engine(f"sqlite:///{db_path}")
    try:
        with engine.connect() as connection:
            anchors = [
                dict(row)
                for row in connection.execute(
                    sa.text("SELECT * FROM epoch_anchors")
                ).mappings().all()
            ]
            proofs = [
                dict(row)
                for row in connection.execute(
                    sa.text("SELECT * FROM anchor_proofs")
                ).mappings().all()
            ]
    finally:
        engine.dispose()
    return anchors, proofs


def _anchor_receipt_hashes(count: int, label: str):
    return [
        hashlib.sha512(f"{label}:{index}".encode()).hexdigest()
        for index in range(count)
    ]


def _expected_anchor_root(hashes) -> str:
    digests = [epoch.normalise_digest(receipt_hash) for receipt_hash in sorted(hashes)]
    root = epoch.epoch_root(digests)
    # leaf_hash yields bytes, so epoch_root is assumed to as well; the
    # comparison only ever wants hex, whichever container arrives.
    return root.hex() if isinstance(root, bytes) else str(root)


def _script_ots_env(
    monkeypatch,
    alice: str,
    bob: str,
    rpc_url: str = "http://127.0.0.1:1",
    rpc_user: str = "rpcuser",
    rpc_password: str = "rpcpass",
) -> None:
    monkeypatch.delenv("HARMOS_OTS_CALENDARS", raising=False)
    for name, value in (
        ("HARMOS_OTS_CALENDAR_ALICE", alice),
        ("HARMOS_OTS_CALENDAR_BOB", bob),
        ("HARMOS_OTS_BITCOIN_RPC_URL", rpc_url),
        ("HARMOS_OTS_BITCOIN_RPC_USER", rpc_user),
        ("HARMOS_OTS_BITCOIN_RPC_PASSWORD", rpc_password),
    ):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)


def _full_ots_env(**overrides):
    env = {
        "HARMOS_OTS_CALENDAR_ALICE": "http://127.0.0.1:9/alice",
        "HARMOS_OTS_CALENDAR_BOB": "http://127.0.0.1:9/bob",
        "HARMOS_OTS_BITCOIN_RPC_URL": "http://127.0.0.1:1",
        "HARMOS_OTS_BITCOIN_RPC_USER": "rpcuser",
        "HARMOS_OTS_BITCOIN_RPC_PASSWORD": "rpcpass",
    }
    env.update(overrides)
    return env


# --- anchors_ots -----------------------------------------------------------


def test_submit_root_rejects_non_hex_root():
    with pytest.raises(ots.MalformedRoot):
        ots.submit_root("ABC", ["http://127.0.0.1:9"])


def test_submit_root_unreachable_calendar_raises_calendars_slot():
    with pytest.raises(ots.UnconfirmedResource) as excinfo:
        ots.submit_root(
            _OTS_ROOT_HEX, ["http://127.0.0.1:1"], timeout=1.0, attempts=1
        )
    assert excinfo.value.slot == "HARMOS_OTS_CALENDARS"


def test_submit_root_one_accepting_calendar_yields_proof():
    payload = _pending_ots_proof(_OTS_ROOT_BYTES)
    with _FakeCalendarServer(payload=payload) as good, _FakeCalendarServer(
        status=400
    ) as bad:
        submission = ots.submit_root(
            _OTS_ROOT_HEX, [good.url, bad.url], timeout=2.0
        )
    assert len(submission.verdicts) == 2
    assert sum(1 for verdict in submission.verdicts if verdict.accepted) == 1
    assert submission.proof


def test_submit_root_all_calendars_refusing_raises_with_verdict_errors():
    with _FakeCalendarServer(status=400) as first, _FakeCalendarServer(
        status=400
    ) as second:
        with pytest.raises(ots.NoCalendarAccepted) as excinfo:
            ots.submit_root(_OTS_ROOT_HEX, [first.url, second.url], timeout=2.0)
    verdicts = excinfo.value.verdicts
    assert len(verdicts) == 2
    for verdict in verdicts:
        assert verdict.accepted is False
        assert isinstance(verdict.error, str) and verdict.error


def test_verify_proof_pending_proof_unreachable_rpc_stays_incomplete():
    proof = _pending_ots_proof(_OTS_ROOT_BYTES)
    rpc = ots.BitcoinRpc("http://127.0.0.1:1", "rpcuser", "rpcpass", timeout=1.0)
    status = ots.verify_proof(proof, rpc, timeout=1.0)
    assert status.complete is False
    assert status.pending >= 1
    assert status.block_height is None
    assert status.error is None


def test_verify_proof_attestation_below_tip_confirms_at_height():
    proof = _complete_ots_proof(_OTS_ROOT_BYTES, 100)
    with _FakeBitcoinNodeServer(blockcount=200) as node:
        rpc = ots.BitcoinRpc(node.url, "rpcuser", "rpcpass", timeout=2.0)
        status = ots.verify_proof(proof, rpc, timeout=2.0)
    assert status.complete is True
    assert status.block_height == 100


def test_verify_proof_attestation_above_tip_is_not_confirmation():
    # A proof asserting block 100 against a node whose tip is 50 describes a
    # block the chain does not know about; confirming it would trust the
    # proof over the chain, so the verdict must stay unconfirmed.
    proof = _complete_ots_proof(_OTS_ROOT_BYTES, 100)
    with _FakeBitcoinNodeServer(blockcount=50) as node:
        rpc = ots.BitcoinRpc(node.url, "rpcuser", "rpcpass", timeout=2.0)
        status = ots.verify_proof(proof, rpc, timeout=2.0)
    assert status.complete is False
    assert status.block_height is None


def test_load_config_missing_rpc_password_names_the_slot():
    env = _full_ots_env()
    del env["HARMOS_OTS_BITCOIN_RPC_PASSWORD"]
    with pytest.raises(ots.UnconfirmedResource) as excinfo:
        ots.load_config(env)
    assert excinfo.value.slot == "HARMOS_OTS_BITCOIN_RPC_PASSWORD"


def test_load_config_single_calendar_names_the_calendars_slot():
    env = _full_ots_env(HARMOS_OTS_CALENDARS="http://127.0.0.1:9/only")
    with pytest.raises(ots.UnconfirmedResource) as excinfo:
        ots.load_config(env)
    assert excinfo.value.slot == "HARMOS_OTS_CALENDARS"


def test_verify_proof_rejects_malformed_proof_bytes():
    rpc = ots.BitcoinRpc("http://127.0.0.1:1", "rpcuser", "rpcpass", timeout=1.0)
    with pytest.raises(ots.MalformedProof):
        ots.verify_proof(b"not-an-ots-proof", rpc, timeout=1.0)
    with pytest.raises(ots.MalformedProof):
        ots.verify_proof(b"", rpc, timeout=1.0)


def test_anchor_schema_fixture_matches_expected_columns(anchor_temp_db):
    # The fixture hand-copies the anchor schema instead of reading the
    # migration, so a drifting copy must fail loudly here rather than
    # letting every anchor_epoch test fail mysteriously later.
    engine = sa.create_engine(f"sqlite:///{anchor_temp_db}")
    try:
        inspector = sa.inspect(engine)
        anchor_columns = {
            column["name"] for column in inspector.get_columns("epoch_anchors")
        }
        proof_columns = {
            column["name"] for column in inspector.get_columns("anchor_proofs")
        }
        receipt_columns = {
            column["name"] for column in inspector.get_columns("ask_receipts")
        }
    finally:
        engine.dispose()
    assert anchor_columns == _EPOCH_ANCHOR_COLUMN_NAMES
    assert proof_columns == _ANCHOR_PROOF_COLUMN_NAMES
    assert {"receipt_id", "receipt_hash"} <= receipt_columns


# --- anchor_epoch ----------------------------------------------------------


def test_anchor_epoch_dry_run_on_empty_day_writes_nothing(
    monkeypatch, anchor_script_settings
):
    _script_ots_env(monkeypatch, "http://127.0.0.1:1", "http://127.0.0.1:1")
    code = anchor_script.main(["--dry-run", "--epoch-day", _EMPTY_ANCHOR_DAY])
    assert code == 0
    anchors, proofs = _fetch_anchor_rows(anchor_script_settings)
    assert anchors == []
    assert proofs == []


def test_anchor_epoch_single_receipt_root_is_the_leaf_hash(
    monkeypatch, anchor_script_settings
):
    hashes = _anchor_receipt_hashes(1, "single-receipt")
    expected_root = epoch.leaf_hash(epoch.normalise_digest(hashes[0])).hex()
    _insert_anchor_receipts(anchor_script_settings, _ANCHOR_DAY, hashes)
    payload = _pending_ots_proof(bytes.fromhex(expected_root))
    with _FakeCalendarServer(payload=payload) as good, _FakeCalendarServer(
        status=400
    ) as bad:
        _script_ots_env(monkeypatch, good.url, bad.url)
        code = anchor_script.main(["--epoch-day", _ANCHOR_DAY])
    assert code == 0
    anchors, _proofs = _fetch_anchor_rows(anchor_script_settings)
    assert len(anchors) == 1
    assert anchors[0]["merkle_root"] == expected_root


def test_anchor_epoch_root_independent_of_insertion_order(
    tmp_path, monkeypatch, anchor_script_settings
):
    hashes = _anchor_receipt_hashes(10, "ordered-ten")
    expected_root = _expected_anchor_root(hashes)
    shuffled = list(hashes)
    random.Random(2026).shuffle(shuffled)
    assert sorted(shuffled) == sorted(hashes)
    payload = _pending_ots_proof(bytes.fromhex(expected_root))

    _insert_anchor_receipts(anchor_script_settings, _ANCHOR_DAY, hashes)
    with _FakeCalendarServer(payload=payload) as good, _FakeCalendarServer(
        status=400
    ) as bad:
        _script_ots_env(monkeypatch, good.url, bad.url)
        assert anchor_script.main(["--epoch-day", _ANCHOR_DAY]) == 0
    anchors, _proofs = _fetch_anchor_rows(anchor_script_settings)
    assert len(anchors) == 1
    first_root = anchors[0]["merkle_root"]
    assert first_root == expected_root

    second_db = _build_anchor_temp_db(tmp_path / "second-run")
    _insert_anchor_receipts(second_db, _ANCHOR_DAY, shuffled)
    monkeypatch.setattr(
        anchor_script, "Settings", lambda: _AnchorScriptSettings(str(second_db))
    )
    with _FakeCalendarServer(payload=payload) as good, _FakeCalendarServer(
        status=400
    ) as bad:
        _script_ots_env(monkeypatch, good.url, bad.url)
        assert anchor_script.main(["--epoch-day", _ANCHOR_DAY]) == 0
    second_anchors, _second_proofs = _fetch_anchor_rows(second_db)
    assert len(second_anchors) == 1
    assert second_anchors[0]["merkle_root"] == expected_root
    assert second_anchors[0]["merkle_root"] == first_root


def test_anchor_epoch_malformed_receipt_hash_exits_two(
    monkeypatch, anchor_script_settings
):
    _insert_anchor_receipts(anchor_script_settings, _ANCHOR_DAY, ["a" * 127])
    _script_ots_env(monkeypatch, "http://127.0.0.1:1", "http://127.0.0.1:1")
    code = anchor_script.main(["--epoch-day", _ANCHOR_DAY])
    assert code == 2
    anchors, proofs = _fetch_anchor_rows(anchor_script_settings)
    assert anchors == []
    assert proofs == []


def test_anchor_epoch_all_calendars_refusing_exits_three(
    monkeypatch, anchor_script_settings
):
    _insert_anchor_receipts(
        anchor_script_settings, _ANCHOR_DAY, _anchor_receipt_hashes(3, "refused")
    )
    with _FakeCalendarServer(status=400) as first, _FakeCalendarServer(
        status=400
    ) as second:
        _script_ots_env(monkeypatch, first.url, second.url)
        code = anchor_script.main(["--epoch-day", _ANCHOR_DAY])
    assert code == 3
    anchors, proofs = _fetch_anchor_rows(anchor_script_settings)
    assert anchors == []
    assert proofs == []


def test_anchor_epoch_one_accepting_calendar_writes_pending_rows(
    monkeypatch, anchor_script_settings
):
    hashes = _anchor_receipt_hashes(3, "accepted")
    expected_root = _expected_anchor_root(hashes)
    _insert_anchor_receipts(anchor_script_settings, _ANCHOR_DAY, hashes)
    payload = _pending_ots_proof(bytes.fromhex(expected_root))
    with _FakeCalendarServer(payload=payload) as good, _FakeCalendarServer(
        status=400
    ) as bad:
        _script_ots_env(monkeypatch, good.url, bad.url)
        code = anchor_script.main(["--epoch-day", _ANCHOR_DAY])
    assert code == 0
    anchors, proofs = _fetch_anchor_rows(anchor_script_settings)
    assert len(anchors) == 1
    assert anchors[0]["status"] == "pending"
    assert anchors[0]["block_height"] is None
    assert len(proofs) == 1
    assert (
        proofs[0]["proof_sha256"]
        == hashlib.sha256(proofs[0]["proof_bytes"]).hexdigest()
    )


def test_anchor_epoch_second_run_reports_already_anchored(
    monkeypatch, anchor_script_settings
):
    hashes = _anchor_receipt_hashes(2, "idempotent")
    expected_root = _expected_anchor_root(hashes)
    _insert_anchor_receipts(anchor_script_settings, _ANCHOR_DAY, hashes)
    payload = _pending_ots_proof(bytes.fromhex(expected_root))
    with _FakeCalendarServer(payload=payload) as good, _FakeCalendarServer(
        status=400
    ) as bad:
        _script_ots_env(monkeypatch, good.url, bad.url)
        first_code = anchor_script.main(["--epoch-day", _ANCHOR_DAY])
        second_code = anchor_script.main(["--epoch-day", _ANCHOR_DAY])
    assert first_code == 0
    assert second_code == 4
    anchors, proofs = _fetch_anchor_rows(anchor_script_settings)
    assert len(anchors) == 1
    assert len(proofs) == 1


def test_anchor_epoch_missing_rpc_password_exits_one_naming_slot(
    monkeypatch, anchor_script_settings, capsys, caplog
):
    _insert_anchor_receipts(
        anchor_script_settings, _ANCHOR_DAY, _anchor_receipt_hashes(2, "config")
    )
    _script_ots_env(
        monkeypatch,
        "http://127.0.0.1:1",
        "http://127.0.0.1:1",
        rpc_password=None,
    )
    code = anchor_script.main(["--epoch-day", _ANCHOR_DAY])
    assert code == 1
    captured = capsys.readouterr()
    assert "HARMOS_OTS_BITCOIN_RPC_PASSWORD" in (
        captured.out + captured.err + caplog.text
    )


def test_anchor_epoch_dry_run_prints_root_without_writing(
    monkeypatch, anchor_script_settings, capsys
):
    hashes = _anchor_receipt_hashes(4, "dry-run")
    expected_root = _expected_anchor_root(hashes)
    _insert_anchor_receipts(anchor_script_settings, _ANCHOR_DAY, hashes)
    _script_ots_env(monkeypatch, "http://127.0.0.1:1", "http://127.0.0.1:1")
    code = anchor_script.main(["--dry-run", "--epoch-day", _ANCHOR_DAY])
    assert code == 0
    captured = capsys.readouterr()
    assert expected_root in captured.out + captured.err
    anchors, proofs = _fetch_anchor_rows(anchor_script_settings)
    assert anchors == []
    assert proofs == []


def test_anchor_epoch_pending_anchor_never_claims_confirmation(
    monkeypatch, anchor_script_settings
):
    hashes = _anchor_receipt_hashes(3, "honest-pending")
    expected_root = _expected_anchor_root(hashes)
    _insert_anchor_receipts(anchor_script_settings, _ANCHOR_DAY, hashes)
    payload = _pending_ots_proof(bytes.fromhex(expected_root))
    with _FakeCalendarServer(payload=payload) as good, _FakeCalendarServer(
        status=400
    ) as bad:
        _script_ots_env(monkeypatch, good.url, bad.url)
        code = anchor_script.main(["--epoch-day", _ANCHOR_DAY])
    assert code == 0
    anchors, proofs = _fetch_anchor_rows(anchor_script_settings)
    assert len(anchors) == 1
    assert len(proofs) == 1
    for row in anchors:
        assert row["status"] != "complete"
        assert row["block_height"] is None
    for row in proofs:
        assert row["bitcoin_height"] is None

# --- SENTINEL 26h unanchored-epoch alarm ------------------------------------


def _insert_epoch_anchor(
    db_path: Path,
    *,
    epoch_day: int,
    status: str,
    submitted_at: float,
) -> str:
    anchor_id = hashlib.sha256(f"{epoch_day}:{status}".encode()).hexdigest()[:40]
    engine = sa.create_engine(f"sqlite:///{db_path}")
    try:
        with engine.begin() as connection:
            connection.execute(
                sa.text(
                    "INSERT INTO epoch_anchors (anchor_id, epoch_day, merkle_root, "
                    "root_domain, receipt_count, leaf_set_digest, calendar_urls, "
                    "status, block_height, submitted_at, completed_at, created_at) "
                    "VALUES (:anchor_id, :epoch_day, :merkle_root, :root_domain, "
                    ":receipt_count, :leaf_set_digest, :calendar_urls, :status, "
                    ":block_height, :submitted_at, :completed_at, :created_at)"
                ),
                {
                    "anchor_id": anchor_id,
                    "epoch_day": epoch_day,
                    "merkle_root": "ab" * 64,
                    "root_domain": "rfc6962/v1",
                    "receipt_count": 1,
                    "leaf_set_digest": "cd" * 64,
                    "calendar_urls": '["http://127.0.0.1:1"]',
                    "status": status,
                    "block_height": 100 if status == "complete" else None,
                    "submitted_at": submitted_at,
                    "completed_at": submitted_at if status == "complete" else None,
                    "created_at": submitted_at,
                },
            )
    finally:
        engine.dispose()
    return anchor_id


def _anchor_row(
    *, status: str, submitted_at: float, epoch_day: int = 20260704
) -> dict[str, object]:
    return {
        "anchor_id": "a" * 40,
        "epoch_day": epoch_day,
        "merkle_root": "ab" * 64,
        "status": status,
        "submitted_at": submitted_at,
    }


@pytest.fixture()
def check_anchors_settings(monkeypatch, anchor_temp_db: Path) -> Path:
    monkeypatch.setattr(
        check_script, "Settings", lambda: _AnchorScriptSettings(str(anchor_temp_db))
    )
    return anchor_temp_db


def test_stale_classifier_flags_pending_past_26h() -> None:
    now = 1_800_000_000.0
    alerts = classify_stale_epochs(
        [_anchor_row(status="pending", submitted_at=now - 27 * 3600)], now=now
    )
    assert len(alerts) == 1
    assert alerts[0]["epoch_day"] == 20260704
    assert alerts[0]["age_hours"] == 27.0
    assert alerts[0]["severity"] == AnomalySeverity.HIGH.value


def test_stale_classifier_ignores_fresh_pending() -> None:
    now = 1_800_000_000.0
    alerts = classify_stale_epochs(
        [_anchor_row(status="pending", submitted_at=now - 2 * 3600)], now=now
    )
    assert alerts == []


def test_stale_classifier_ignores_complete_and_failed() -> None:
    now = 1_800_000_000.0
    rows = [
        _anchor_row(status="complete", submitted_at=now - 40 * 3600),
        _anchor_row(status="failed", submitted_at=now - 40 * 3600, epoch_day=20260703),
    ]
    assert classify_stale_epochs(rows, now=now) == []


def test_stale_classifier_escalates_past_double_threshold() -> None:
    now = 1_800_000_000.0
    alerts = classify_stale_epochs(
        [_anchor_row(status="pending", submitted_at=now - 53 * 3600)], now=now
    )
    assert alerts[0]["severity"] == AnomalySeverity.CRITICAL.value


def test_stale_classifier_orders_by_age_descending() -> None:
    now = 1_800_000_000.0
    rows = [
        _anchor_row(status="pending", submitted_at=now - 28 * 3600, epoch_day=20260703),
        _anchor_row(status="pending", submitted_at=now - 50 * 3600, epoch_day=20260702),
    ]
    alerts = classify_stale_epochs(rows, now=now)
    assert [alert["epoch_day"] for alert in alerts] == [20260702, 20260703]


def test_stale_classifier_rejects_non_numeric_timestamp() -> None:
    with pytest.raises(SentinelError):
        classify_stale_epochs(
            [
                {
                    "anchor_id": "a" * 40,
                    "epoch_day": 20260704,
                    "merkle_root": "ab" * 64,
                    "status": "pending",
                    "submitted_at": "not-a-number",
                }
            ],
            now=1_800_000_000.0,
        )


def test_check_anchors_forged_stale_epoch_exits_three(check_anchors_settings):
    now = 1_800_000_000.0
    _insert_epoch_anchor(
        check_anchors_settings,
        epoch_day=20260704,
        status="pending",
        submitted_at=now - 27 * 3600,
    )
    assert check_script.main(["--now", str(now), "--json"]) == 3


def test_check_anchors_quiet_day_exits_zero(check_anchors_settings):
    now = 1_800_000_000.0
    assert check_script.main(["--now", str(now), "--json"]) == 0


def test_check_anchors_fresh_pending_exits_zero(check_anchors_settings):
    now = 1_800_000_000.0
    _insert_epoch_anchor(
        check_anchors_settings,
        epoch_day=20260704,
        status="pending",
        submitted_at=now - 2 * 3600,
    )
    assert check_script.main(["--now", str(now), "--json"]) == 0


def test_check_anchors_complete_epoch_exits_zero(check_anchors_settings):
    now = 1_800_000_000.0
    _insert_epoch_anchor(
        check_anchors_settings,
        epoch_day=20260704,
        status="complete",
        submitted_at=now - 40 * 3600,
    )
    assert check_script.main(["--now", str(now), "--json"]) == 0


def test_check_anchors_threshold_override_shortens_window(check_anchors_settings):
    now = 1_800_000_000.0
    _insert_epoch_anchor(
        check_anchors_settings,
        epoch_day=20260704,
        status="pending",
        submitted_at=now - 2 * 3600,
    )
    code = check_script.main(
        ["--now", str(now), "--threshold-hours", "1.0", "--json"]
    )
    assert code == 3

def test_anchor_epoch_writes_one_proof_row_per_accepting_calendar(
    monkeypatch, anchor_script_settings
):
    hashes = _anchor_receipt_hashes(3, "two-calendars")
    payload = _pending_ots_proof(bytes.fromhex(_expected_anchor_root(hashes)))
    _insert_anchor_receipts(anchor_script_settings, _ANCHOR_DAY, hashes)
    with _FakeCalendarServer(payload=payload) as first, _FakeCalendarServer(
        payload=payload
    ) as second:
        _script_ots_env(monkeypatch, first.url, second.url)
        code = anchor_script.main(["--epoch-day", _ANCHOR_DAY])
    assert code == 0
    anchors, proofs = _fetch_anchor_rows(anchor_script_settings)
    assert len(anchors) == 1
    assert len(proofs) == 2
    assert {row["calendar_url"] for row in proofs} == {first.url, second.url}
    for row in proofs:
        assert (
            row["proof_sha256"]
            == hashlib.sha256(row["proof_bytes"]).hexdigest()
        )

# ---------------------------------------------------------------------------
# Stage 4 — SQLite foreign keys are enforced, not merely declared
# ---------------------------------------------------------------------------
#
# 0014 declares anchor_proofs.anchor_id -> epoch_anchors.anchor_id. SQLite ignores that
# on any connection that never asks for enforcement, so the declaration alone was worth
# nothing. These tests exist to keep it worth something.

_BACKEND_ROOT = Path(__file__).resolve().parents[1]

_INSERT_ANCHOR = sa.text(
    "INSERT INTO epoch_anchors ("
    " anchor_id, epoch_day, merkle_root, root_domain, receipt_count,"
    " leaf_set_digest, calendar_urls, status, submitted_at, created_at"
    ") VALUES ("
    " :anchor_id, :epoch_day, :merkle_root, :root_domain, :receipt_count,"
    " :leaf_set_digest, :calendar_urls, :status, :submitted_at, :created_at"
    ")"
)

_INSERT_PROOF = sa.text(
    "INSERT INTO anchor_proofs ("
    " proof_id, anchor_id, calendar_url, proof_format, proof_bytes,"
    " proof_sha256, proof_bytes_len, pending_attestations, received_at, created_at"
    ") VALUES ("
    " :proof_id, :anchor_id, :calendar_url, :proof_format, :proof_bytes,"
    " :proof_sha256, :proof_bytes_len, :pending_attestations, :received_at, :created_at"
    ")"
)


@contextmanager
def _temporary_env(name: str, value: str) -> Iterator[None]:
    previous = os.environ.get(name)
    os.environ[name] = value
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = previous


@pytest.fixture(scope="module")
def migrated_database(tmp_path_factory) -> Path:
    """A database built by the shipped migration chain, once per module.

    The constraint under test is written by 0014, so the schema has to be the one 0014
    produces. A sa.Table replica would enforce whatever DDL the test author typed and say
    nothing about what ships.
    """
    db_path = tmp_path_factory.mktemp("fk_enforcement") / "migrated.db"
    config = Config()
    config.set_main_option("script_location", str(_BACKEND_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    with _temporary_env("HARMOS_DB_URL", f"sqlite:///{db_path}"), _temporary_env("HARMOS_ALLOW_DESTRUCTIVE", "1"):
        command.upgrade(config, "head")
    return db_path


def _app_engine(db_path: Path) -> sa.Engine:
    """The engine the cron writer builds, not a convenient stand-in."""
    return engine_for(_AnchorScriptSettings(str(db_path)))


def _anchor_values(anchor_id: str, epoch_day: int) -> dict[str, Any]:
    return {
        "anchor_id": anchor_id,
        "epoch_day": epoch_day,
        "merkle_root": "0" * 64,
        "root_domain": "harmos/epoch/v1",
        "receipt_count": 1,
        "leaf_set_digest": "1" * 64,
        "calendar_urls": '["https://alice.btc.calendar.example"]',
        "status": "pending",
        "submitted_at": 1783123200.0,
        "created_at": 1783123200.0,
    }


def _proof_values(proof_id: str, anchor_id: str, calendar_url: str) -> dict[str, Any]:
    payload = b"\x00fk-enforcement-payload"
    return {
        "proof_id": proof_id,
        "anchor_id": anchor_id,
        "calendar_url": calendar_url,
        "proof_format": "ots-pending",
        "proof_bytes": payload,
        "proof_sha256": hashlib.sha256(payload).hexdigest(),
        "proof_bytes_len": len(payload),
        "pending_attestations": 2,
        "received_at": 1783123200.0,
        "created_at": 1783123200.0,
    }


def test_foreign_key_pragma_is_on_for_every_connection(migrated_database: Path) -> None:
    engine = _app_engine(migrated_database)
    try:
        with engine.connect() as first:
            assert first.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        with engine.connect() as second:
            # The pragma is per connection. A listener that fires once is the same bug
            # wearing a different coat, so the second connection is asserted too.
            assert second.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
    finally:
        engine.dispose()


def test_anchor_proof_with_a_real_parent_is_accepted(migrated_database: Path) -> None:
    engine = _app_engine(migrated_database)
    anchor_id = "anc-control-0001"
    try:
        with engine.begin() as conn:
            conn.execute(_INSERT_ANCHOR, _anchor_values(anchor_id, 20260704))
            conn.execute(
                _INSERT_PROOF,
                _proof_values(
                    "prf-control-0001", anchor_id, "https://alice.example/accepted"
                ),
            )
            stored = conn.execute(
                sa.text("SELECT COUNT(*) FROM anchor_proofs WHERE anchor_id = :a"),
                {"a": anchor_id},
            ).scalar()
        assert stored == 1
    finally:
        engine.dispose()


def test_orphan_anchor_proof_is_refused_by_the_database(
    migrated_database: Path,
) -> None:
    engine = _app_engine(migrated_database)
    try:
        with pytest.raises(sa.exc.IntegrityError) as excinfo:
            with engine.begin() as conn:
                conn.execute(
                    _INSERT_PROOF,
                    _proof_values(
                        "prf-orphan-0001",
                        "anc-never-inserted",
                        "https://alice.example/orphan",
                    ),
                )
        # Every other 0014 constraint is satisfied, so the FK is the only thing that can
        # have fired. The type alone would not prove that: NOT NULL raises the same one.
        assert isinstance(excinfo.value.orig, sqlite3.IntegrityError)
        assert "FOREIGN KEY constraint failed" in str(excinfo.value.orig)
    finally:
        engine.dispose()


_ENGINE_FACTORIES = frozenset({"create_engine", "create_async_engine"})


def _engine_factory_called(func: ast.expr) -> str | None:
    """The factory name behind a call, for both `create_engine(...)` and `sa.create_engine(...)`.

    The bare-name form is what a new script reaches for after `from sqlalchemy import
    create_engine`, and an attribute-only match steps straight past it.
    """
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return None


# Engine construction outside harmos.database, each with its reason. The gate's
# subject is the application database: a bare create_engine there loses the FK
# pragma silently. These three build an engine for something else.
_ENGINE_SITES_ALLOWED: dict[str, str] = {
    "src/harmos/cli/verify.py": (
        "Opens a dump file or an arbitrary --db URL, not the application database."
    ),
    "scripts/sweep_engines.py": (
        "Cron sweep. Resolves HARMOS_DB_URL from pqc.env after import, so it cannot "
        "use the settings-bound factory. Targets Postgres, where FK is always on."
    ),
    "scripts/kun_root_ceremony.py": (
        "Founder-only ceremony tool. Same reason: URL resolved at run time."
    ),
    "scripts/reseal_realms_v2.py": (
        "Re-seal tool. Resolves HARMOS_DB_URL at run time and normalizes a bare "
        "sqlite:// to sqlite+aiosqlite:// itself, so it cannot use the "
        "settings-bound factory."
    ),
}


def test_no_module_builds_an_engine_outside_database() -> None:
    """A bare create_engine anywhere else silently loses the foreign key pragma."""
    factory = _BACKEND_ROOT / "src" / "harmos" / "database.py"
    offenders: list[str] = []
    scanned = 0
    for root in (_BACKEND_ROOT / "src", _BACKEND_ROOT / "scripts"):
        for path in sorted(root.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            calls = [
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and _engine_factory_called(node.func) in _ENGINE_FACTORIES
            ]
            if path == factory:
                # Where those calls belong. Finding them here is also the proof that the
                # walk can see them at all: a scan that matches nothing reports a clean
                # tree no matter what the tree contains.
                assert calls, "scanner found no engine construction in the factory itself"
                continue
            scanned += 1
            offenders.extend(
                f"{path.relative_to(_BACKEND_ROOT)}:{node.lineno}" for node in calls
            )
    assert scanned > 0
    unexpected = [o for o in offenders if o.split(":", 1)[0] not in _ENGINE_SITES_ALLOWED]
    assert not unexpected, (
        "engine construction outside harmos.database:\n  " + "\n  ".join(unexpected)
    )
    seen = {o.split(":", 1)[0] for o in offenders}
    stale = sorted(set(_ENGINE_SITES_ALLOWED) - seen)
    assert not stale, f"allowlist entries that no longer build an engine: {stale}"

# ---------------------------------------------------------------------------
# Stage 4 — the threat model is executable, not a document
# ---------------------------------------------------------------------------
#
# THREAT_MODEL.md names an assumption per row and the test that holds it up. These
# three gates keep that true: the migration chain really builds, the verifier really
# imports nothing from us, and every cited node id really resolves.

# Move this whenever a migration is added; the test asserts the fresh
# chain stamps exactly this head.
def _migration_head() -> str:
    """The chain's head, read from the scripts rather than typed.

    A hardcoded head goes stale the moment a migration lands, and the failure it
    produces (a stamp mismatch) looks like a broken chain when the chain is fine.
    """
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config()
    config.set_main_option("script_location", str(_BACKEND_ROOT / "migrations"))
    head = ScriptDirectory.from_config(config).get_current_head()
    assert head, "the migration chain has no head"
    return head


_MIGRATION_HEAD = _migration_head()


def test_fresh_migration_chain_builds_and_stamps_head(migrated_database: Path) -> None:
    connection = sqlite3.connect(migrated_database)
    try:
        stamps = connection.execute("SELECT version_num FROM alembic_version").fetchall()
        tables = connection.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table'"
        ).fetchone()[0]
        orphans = connection.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        connection.close()

    # The stamp is the part a rolled-back run never leaves behind. DDL autocommits on
    # pysqlite, the version INSERT does not, so an unstamped database looks half-built
    # and replays from 0001 on the next upgrade.
    assert stamps == [(_MIGRATION_HEAD,)]
    assert tables > 70
    assert orphans == []


def test_verifier_scripts_import_nothing_from_harmos() -> None:
    verifiers = [
        _BACKEND_ROOT / "scripts" / "verify_receipt_signature.py",
    ]
    leaked: list[str] = []
    for path in verifiers:
        assert path.is_file(), f"{path.name} is missing"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                leaked.extend(
                    f"{path.name}:{node.lineno} import {alias.name}"
                    for alias in node.names
                    if alias.name.split(".")[0] == "harmos"
                )
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if module.split(".")[0] == "harmos":
                    leaked.append(f"{path.name}:{node.lineno} from {module}")

    # Independence is the whole argument. A verdict produced by our own routines says
    # only that our routines agree with themselves.
    assert leaked == []


_THREAT_DOCUMENT = _BACKEND_ROOT / "THREAT_MODEL.md"
_THREAT_STATUSES = frozenset({"TESTED", "PARTIAL", "OPEN", "RETIRED"})


def _threat_rows() -> list[list[str]]:
    rows: list[list[str]] = []
    for line in _THREAT_DOCUMENT.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 6 and re.fullmatch(r"T\d+", cells[0]):
            rows.append(cells)
    return rows


def _unresolved(node: str) -> str | None:
    """None when the node id names a real callable, otherwise why it does not."""
    module_path, _, attribute = node.partition("::")
    if not module_path or not attribute:
        return f"{node!r} is not a module::test node id"
    try:
        target: Any = importlib.import_module(
            module_path.replace("/", ".").removesuffix(".py")
        )
    except Exception as exc:
        return f"{node!r} does not import: {exc}"
    for part in attribute.split("::"):
        target = getattr(target, part, None)
        if target is None:
            return f"{node!r} has no attribute {part!r}"
    return None if callable(target) else f"{node!r} is not callable"


def test_threat_model_rows_cite_tests_that_exist() -> None:
    assert _THREAT_DOCUMENT.is_file(), "THREAT_MODEL.md is missing"
    rows = _threat_rows()
    assert len(rows) >= 29, f"parsed only {len(rows)} threat rows"

    problems: list[str] = []
    for tid, _assumption, _if_false, enforced, cited, status in rows:
        if status not in _THREAT_STATUSES:
            problems.append(f"{tid}: unknown status {status!r}")
        # A placeholder must never ship: an unfilled row is a claim with no owner.
        if "TODO" in enforced or "TODO" in cited:
            problems.append(f"{tid}: placeholder left in the row")
            continue
        cited_tests = [cell.strip("` ") for cell in cited.split(",")]
        cited_tests = [cell for cell in cited_tests if cell and cell != "none"]
        if status == "TESTED" and not cited_tests:
            problems.append(f"{tid}: TESTED but cites no test")
        # A RETIRED row names the control that used to exist. Its cited test
        # was deleted with the subject, so resolving it would fail by design.
        if status == "RETIRED":
            continue
        for node in cited_tests:
            reason = _unresolved(node)
            if reason is not None:
                problems.append(f"{tid}: {reason}")

    assert "TESTED" in {row[5] for row in rows}, "no TESTED row: the scan is vacuous"
    assert problems == []
def test_foreign_key_pragma_is_on_for_an_async_connection(migrated_database: Path) -> None:
    """The listener attaches to the sync engine inside the async wrapper, so prove it there.

    Nothing else in this suite opens an async connection. That is exactly how a broken
    connect listener survived 167 sync-only tests and only surfaced in the live modules.
    """
    engine = _build_async_engine(_AnchorScriptSettings(str(migrated_database)))
    try:

        async def pragma_state() -> int:
            async with engine.connect() as connection:
                result = await connection.exec_driver_sql("PRAGMA foreign_keys")
                return int(result.scalar())

        assert asyncio.run(pragma_state()) == 1
    finally:
        asyncio.run(engine.dispose())


# ---------------------------------------------------------------------------
# Tier 1A — consistency proofs over the checkpoint log
# ---------------------------------------------------------------------------
#
# These leaves are day roots in the real system. Here they are plain digests, in
# supplied order, which is the only relationship the functions care about.

_CONSISTENCY_SIZES = list(range(1, 18))


def _log_leaves(count: int, seed: str = "consistency") -> list[str]:
    return [
        hashlib.sha512(f"{seed}-{index}".encode()).hexdigest() for index in range(count)
    ]


_CONSISTENCY_PAIRS = [
    (old, new)
    for old in _CONSISTENCY_SIZES
    for new in _CONSISTENCY_SIZES
    if old <= new
]


@pytest.mark.parametrize("old_size, new_size", _CONSISTENCY_PAIRS)
def test_consistency_proof_round_trips_for_every_size_pair(old_size, new_size):
    leaves = _log_leaves(new_size)
    path = epoch.consistency_path(leaves[:old_size], leaves)
    assert epoch.verify_consistency(
        old_size,
        new_size,
        epoch.root_at_size(leaves, old_size),
        epoch.root_at_size(leaves, new_size),
        path,
    )


def test_consistency_proof_grows_by_one_leaf():
    leaves = _log_leaves(6)
    path = epoch.consistency_path(leaves[:5], leaves)
    assert epoch.verify_consistency(
        5, 6, epoch.root_at_size(leaves, 5), epoch.root_at_size(leaves, 6), path
    )


def test_consistency_proof_grows_by_five_leaves():
    leaves = _log_leaves(10)
    path = epoch.consistency_path(leaves[:5], leaves)
    assert epoch.verify_consistency(
        5, 10, epoch.root_at_size(leaves, 5), epoch.root_at_size(leaves, 10), path
    )


def test_same_size_proof_is_empty_and_still_verifies():
    leaves = _log_leaves(5)
    root = epoch.root_at_size(leaves, 5)
    assert epoch.consistency_path(leaves, leaves) == []
    assert epoch.verify_consistency(5, 5, root, root, [])


def test_forged_consistency_proof_is_rejected():
    leaves = _log_leaves(7)
    # A genuine proof for 5 -> 7 must not satisfy a claim of 5 -> 6.
    path = epoch.consistency_path(leaves[:5], leaves)
    assert (
        epoch.verify_consistency(
            5, 6, epoch.root_at_size(leaves, 5), epoch.root_at_size(leaves, 6), path
        )
        is False
    )


@pytest.mark.parametrize("size", [2, 3, 4, 5, 8, 9])
def test_any_flipped_path_character_is_rejected(size):
    leaves = _log_leaves(size)
    path = epoch.consistency_path(leaves[: size - 1], leaves)
    old_root = epoch.root_at_size(leaves, size - 1)
    new_root = epoch.root_at_size(leaves, size)
    for element_index, element in enumerate(path):
        for position, character in enumerate(element):
            replacement = "0" if character != "0" else "1"
            tampered = list(path)
            tampered[element_index] = (
                element[:position] + replacement + element[position + 1 :]
            )
            assert (
                epoch.verify_consistency(size - 1, size, old_root, new_root, tampered)
                is False
            ), f"flip at element {element_index} position {position} verified"


@pytest.mark.parametrize(
    "old_size, new_size, path",
    [
        (-1, 5, []),
        (0, 5, []),
        (6, 5, []),
        (2, 5, []),
        (1, 1, ["zz" * 64]),
        (2, 4, "not-a-path"),
    ],
)
def test_verify_consistency_refuses_without_raising(old_size, new_size, path):
    leaves = _log_leaves(8)
    assert (
        epoch.verify_consistency(
            old_size,
            new_size,
            epoch.root_at_size(leaves, 1),
            epoch.root_at_size(leaves, 5),
            path,
        )
        is False
    )


def test_verify_consistency_refuses_hostile_roots():
    leaves = _log_leaves(4)
    good = epoch.root_at_size(leaves, 4)
    for hostile in (None, "", "zz", b"", [], 3.14, "a" * 62, "a" * 10_000):
        assert epoch.verify_consistency(2, 4, hostile, good, []) is False
        assert epoch.verify_consistency(2, 4, good, hostile, []) is False


def test_consistency_range_error_is_raised():
    leaves = _log_leaves(6)
    with pytest.raises(epoch.ConsistencyRangeError):
        epoch.consistency_path([], leaves)
    with pytest.raises(epoch.ConsistencyRangeError):
        epoch.consistency_path(leaves, leaves[:3])
    with pytest.raises(epoch.ConsistencyRangeError):
        epoch.consistency_path(_log_leaves(4, "a-different-log"), leaves)


# ---------------------------------------------------------------------------
# Tier 1B — the two Merkle implementations, compared rather than assumed
# ---------------------------------------------------------------------------
#
# epoch.py uses RFC 6962 splits with bare 0x00/0x01 prefixes; merkle.py promotes
# the odd node and uses versioned prefixes. The claim is that they build the same
# tree shape and differ only in domain separation. These tests check the claim.


def _sorted_leaves(count: int, seed: str = "differential") -> list[str]:
    digests = [
        hashlib.sha512(f"{seed}-{index}".encode()).hexdigest() for index in range(count)
    ]
    return sorted(digests)


def _local_root(leaves: list[bytes]) -> bytes:
    """RFC 6962 split, written out, over merkle.py's domain prefixes."""
    if len(leaves) == 1:
        return hashlib.sha512(merkle.DOMAIN_LEAF + leaves[0]).digest()
    split = 1 << ((len(leaves) - 1).bit_length() - 1)
    return hashlib.sha512(
        merkle.DOMAIN_NODE
        + _local_root(leaves[:split])
        + _local_root(leaves[split:])
    ).digest()


@pytest.mark.parametrize("count", range(1, 17))
def test_both_implementations_build_the_same_tree_shape(count):
    leaves = _sorted_leaves(count)
    raw = [bytes.fromhex(leaf) for leaf in leaves]
    # Same 64 bytes on both sides: normalise_leaf encodes text as UTF-8, so hex
    # strings would hash ASCII and compare two different inputs.
    assert merkle.MerkleTree(raw).root.hex() == _local_root(raw).hex()


@pytest.mark.parametrize("count", range(2, 9))
def test_the_prefixes_are_what_makes_the_roots_differ(count):
    leaves = _sorted_leaves(count)
    raw = [bytes.fromhex(leaf) for leaf in leaves]
    assert epoch.epoch_root(leaves) != merkle.MerkleTree(raw).root.hex()


def test_order_changes_the_merkle_root_and_not_the_epoch_root():
    leaves = _sorted_leaves(6)
    shuffled = list(leaves)
    shuffled = list(leaves)
    random.Random(20261106).shuffle(shuffled)
    assert shuffled != leaves
    raw = [bytes.fromhex(leaf) for leaf in leaves]
    raw_shuffled = [bytes.fromhex(leaf) for leaf in shuffled]
    assert merkle.MerkleTree(raw_shuffled).root != merkle.MerkleTree(raw).root
    assert epoch.epoch_root(shuffled) == epoch.epoch_root(leaves)


@pytest.mark.parametrize("count", range(1, 18))
def test_every_position_round_trips(count):
    leaves = _sorted_leaves(count)
    root = epoch.epoch_root(leaves)
    for index, leaf in enumerate(sorted(leaves)):
        path = epoch.inclusion_path(leaves, leaf)
        assert path == epoch.inclusion_path(leaves, leaf)
        for element in path:
            assert len(element) == epoch.DIGEST_HEX_LEN
            assert element == element.lower()
            assert all(character in "0123456789abcdef" for character in element)
        assert epoch.verify_inclusion(leaf, index, count, path, root) is True


@pytest.mark.parametrize("count", [2, 3, 4, 5, 8, 9])
def test_every_flipped_inclusion_character_is_rejected(count):
    leaves = _sorted_leaves(count)
    root = epoch.epoch_root(leaves)
    index = count - 1
    leaf = sorted(leaves)[index]
    path = epoch.inclusion_path(leaves, leaf)
    for element_index, element in enumerate(path):
        for position, character in enumerate(element):
            tampered = list(path)
            tampered[element_index] = (
                element[:position]
                + ("0" if character != "0" else "1")
                + element[position + 1 :]
            )
            assert (
                epoch.verify_inclusion(leaf, index, count, tampered, root) is False
            ), f"flip at element {element_index} position {position} verified"


def test_verify_inclusion_never_raises():
    leaves = _sorted_leaves(4)
    root = epoch.epoch_root(leaves)
    leaf = sorted(leaves)[0]
    for hostile in (None, "", "zz", b"", [], 3.14, "a" * 10_000):
        assert epoch.verify_inclusion(hostile, 0, 4, [], root) is False
        assert epoch.verify_inclusion(leaf, 0, 4, [hostile], root) is False
        assert epoch.verify_inclusion(leaf, 0, 4, [], hostile) is False
    for hostile_index in (-1, 4, 99, True, "0", None):
        assert epoch.verify_inclusion(leaf, hostile_index, 4, [], root) is False

# ---------------------------------------------------------------------------
# Level separation — a checkpoint leaf is not a receipt leaf
# ---------------------------------------------------------------------------


def test_checkpoint_leaf_is_deterministic_lowercase_hex():
    root = hashlib.sha512(b"day-root").hexdigest()
    leaf = epoch.checkpoint_leaf(20260704, root)
    assert leaf == epoch.checkpoint_leaf(20260704, root)
    assert len(leaf) == epoch.DIGEST_HEX_LEN
    assert leaf == leaf.lower()


def test_checkpoint_leaf_changes_with_the_day_and_with_the_root():
    first = hashlib.sha512(b"root-one").hexdigest()
    second = hashlib.sha512(b"root-two").hexdigest()
    assert epoch.checkpoint_leaf(20260704, first) != epoch.checkpoint_leaf(20260705, first)
    assert epoch.checkpoint_leaf(20260704, first) != epoch.checkpoint_leaf(20260704, second)


def test_checkpoint_leaf_is_not_a_receipt_leaf():
    root = hashlib.sha512(b"day-root").hexdigest()
    assert epoch.checkpoint_leaf(20260704, root) != root
    assert epoch.checkpoint_leaf(20260704, root) != epoch.leaf_hash(root).hex()


def test_checkpoint_leaf_rejects_a_bad_day_or_root():
    root = hashlib.sha512(b"day-root").hexdigest()
    for bad_day in (-1, True, "20260704", 3.5, None):
        with pytest.raises(epoch.LeafCountError):
            epoch.checkpoint_leaf(bad_day, root)
    for bad_root in ("", "zz", "a" * 62, None):
        with pytest.raises(epoch.EpochError):
            epoch.checkpoint_leaf(20260704, bad_root)

# ==============================================================================
# PLANE REGISTRY GATE — harmos.lib.planes must cover every mounted /v1/ prefix
# ==============================================================================


def _mounted_v1_prefixes_from_openapi() -> set[str]:
    from harmos.main import app

    return {
        p.split("/")[2]
        for p in app.openapi()["paths"]
        if p.startswith("/v1/")
    }


def test_plane_registry_covers_every_mounted_prefix_exactly_once() -> None:
    from collections import Counter

    from harmos.lib.planes import PLANES, SURFACES

    mounted = _mounted_v1_prefixes_from_openapi()
    assert mounted, "app.openapi() exposes no /v1/ prefixes; the gate would pass vacuously"

    registered = Counter([p.key for p in PLANES] + list(SURFACES))
    duplicates = sorted(k for k, n in registered.items() if n > 1)
    assert not duplicates, f"prefixes registered more than once: {duplicates}"

    stragglers = sorted(p for p in mounted if registered[p] != 1)
    assert not stragglers, f"mounted prefixes in neither PLANES nor SURFACES: {stragglers}"


def test_plane_registry_registers_nothing_on_faith() -> None:
    from harmos.lib.planes import NON_HTTP, PLANES, SURFACES

    http_prefixes = _mounted_v1_prefixes_from_openapi()
    assert http_prefixes, "app.openapi() exposes no /v1/ prefixes; the gate would pass vacuously"

    # WebSocket routes never appear in the OpenAPI schema, so the registry names them.
    # The declaration is checked rather than trusted: a name in NON_HTTP that the schema
    # does serve is a stale claim, and it fails here.
    served = sorted(NON_HTTP & http_prefixes)
    assert not served, f"declared non-HTTP prefixes that the schema serves: {served}"

    registered = {p.key for p in PLANES} | set(SURFACES)
    mounted = http_prefixes | set(NON_HTTP)

    unmounted = sorted(registered - mounted)
    assert not unmounted, f"registered prefixes that are not mounted: {unmounted}"

    uncovered = sorted(mounted - registered)
    assert not uncovered, f"mounted routes outside the registry: {uncovered}"


def test_plane_count_equals_describe_length() -> None:
    from harmos.lib.planes import PLANES, describe, plane_count

    described = describe()
    assert plane_count() == len(described)
    assert [d["key"] for d in described] == [p.key for p in PLANES]


def test_plane_registry_imports_no_environment() -> None:
    import subprocess
    import sys

    code = (
        "import sys, harmos.lib.planes; "
        "print(','.join(sorted(m for m in "
        "('harmos.database', 'sqlalchemy', 'fastapi', 'httpx') if m in sys.modules)))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    assert result.stdout.strip() == "", (
        f"importing harmos.lib.planes pulled in: {result.stdout.strip()}"
    )
