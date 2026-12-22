"""KUN-FL Stage 1a: property tests for the lifted fold/commit primitive.

No pinned golden literals: every assertion is a property of the code path, so
a future lift or a future regression cannot hide behind a stale vector.
"""
import math
import os
import random
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
for _p in (os.path.join(_ROOT, "src"), _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from harmos.lib.kun import ext_field34 as ef  # noqa: E402
from harmos.lib.kun import challenge_sites as cs  # noqa: E402
from harmos.lib.kun import fri as F  # noqa: E402
from harmos.lib.kun import fri_ext as X  # noqa: E402

FP = ef.FP
DEG = ef.DEG


def _rand_elem(rng):
    return tuple(rng.randrange(FP) for _ in range(DEG))


def test_fold_returns_a_full_element():
    rng = random.Random(1)
    a = X.fs_alpha_ext34(0, b"\x00" * 32)
    out = X.fold_ext(rng.randrange(FP), rng.randrange(FP), rng.randrange(1, FP), a)
    assert isinstance(out, tuple) and len(out) == DEG
    assert all(0 <= c < FP for c in out)


def test_fold_is_linear_in_the_values():
    rng = random.Random(2)
    a = X.fs_alpha_ext34(1, b"\x11" * 32)
    x = rng.randrange(1, FP)
    for _ in range(50):
        v1, v2, u1, u2 = (rng.randrange(FP) for _ in range(4))
        lhs = ef.add(X.fold_ext(v1, v2, x, a), X.fold_ext(u1, u2, x, a))
        rhs = X.fold_ext((v1 + u1) % FP, (v2 + u2) % FP, x, a)
        assert lhs == rhs


def test_fold_is_homogeneous_over_the_base_field():
    rng = random.Random(3)
    a = X.fs_alpha_ext34(2, b"\x22" * 32)
    x = rng.randrange(1, FP)
    for _ in range(50):
        c, v1, v2 = rng.randrange(1, FP), rng.randrange(FP), rng.randrange(FP)
        lhs = X.fold_ext((c * v1) % FP, (c * v2) % FP, x, a)
        rhs = ef.mul(X.embed(c), X.fold_ext(v1, v2, x, a))
        assert lhs == rhs


def test_tampered_high_coefficient_is_rejected():
    """The exact failure mode of the shipped path: a value that matches at
    coefficient 0 but not as an element MUST be rejected."""
    rng = random.Random(4)
    a = X.fs_alpha_ext34(3, b"\x33" * 32)
    x = rng.randrange(1, FP)
    v1, v2 = rng.randrange(FP), rng.randrange(FP)
    honest = X.fold_ext(v1, v2, x, a)
    assert X.fold_accepts(v1, v2, x, a, honest) is True
    for i in range(1, DEG):
        bad = list(honest)
        bad[i] = (bad[i] + 1) % FP
        bad = tuple(bad)
        assert bad[0] == honest[0]          # the old projected checker would pass this
        assert X.fold_accepts(v1, v2, x, a, bad) is False
        assert X.fold_residual(v1, v2, x, a, bad) != ef.ZERO


def test_consumed_alphabet_is_the_ext_width():
    bits = X.consumed_alphabet_bits()
    assert abs(bits - cs.challenge_space_bits_ext34()) < 1e-9
    assert abs(bits - DEG * math.log2(FP)) < 1e-12
    assert bits > 1000.0


def test_leaf_commits_every_coefficient():
    rng = random.Random(5)
    base = _rand_elem(rng)
    for i in range(DEG):
        other = list(base)
        other[i] = (other[i] + 1) % FP
        assert X.leaf_hash(base) != X.leaf_hash(tuple(other))


def test_leaf_payload_is_prefix_plus_136_bytes():
    e = X.embed(7)
    assert len(X.leaf_payload(e)) == len(X.LEAF_PREFIX) + 4 * DEG
    assert len(X.leaf_payload(e)) == len(X.LEAF_PREFIX) + 136


def test_domain_separation_against_the_shipped_paths():
    root = b"\x44" * 64
    assert X.fs_alpha_ext34(2, root) != cs.alpha_ext34(root, 2)
    assert X.leaf_hash(5) != F.leaf_hash(5)
    assert X.DIGEST_DOMAIN != b"kun/fri/deep/v4"


def test_merkle_root_is_deterministic_and_order_sensitive():
    rng = random.Random(6)
    leaves = [X.leaf_hash(rng.randrange(FP)) for _ in range(8)]
    assert X.merkle_root(leaves) == X.merkle_root(list(leaves))
    swapped = list(leaves)
    swapped[0], swapped[1] = swapped[1], swapped[0]
    assert X.merkle_root(leaves) != X.merkle_root(swapped)
