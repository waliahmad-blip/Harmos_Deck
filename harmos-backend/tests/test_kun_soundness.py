# -*- coding: utf-8 -*-
"""KUN-PQ soundness — the CI check.

SOUNDNESS.md states a theorem. This test enforces it. If the FRI config
drops below the floor, the build fails.

WHY THIS FILE EXISTS
    The advisor found that SOUNDNESS.md referenced this file but it did not
    exist. A theorem that is not enforced by a test is a paragraph. This is
    the enforcement.

WHAT IT CHECKS
    1. The current config is at least 124 bits.
    2. The target config is at least 128 bits.
    3. The proximity term is computed correctly.
    4. The FS term is computed correctly.
    5. The commit term is computed correctly.
    6. The total is the sum, not the minimum.
"""
from __future__ import annotations

import math

import pytest

from harmos.lib.kun.fri_config import (
    CURRENT,
    SOUNDNESS_FLOOR_BITS,
    TARGET,
    FriConfig,
)


# ═══════════════════════════════════════════════════════════════════════════
# The floor
# ═══════════════════════════════════════════════════════════════════════════

def test_current_config_meets_the_floor() -> None:
    """The current config is at least 124 bits."""
    bits = CURRENT.total_bits()
    assert bits >= SOUNDNESS_FLOOR_BITS, (
        f"Soundness dropped to {bits:.1f} bits, floor is {SOUNDNESS_FLOOR_BITS}")


def test_target_config_reaches_128() -> None:
    """The target config is at least 128 bits."""
    bits = TARGET.total_bits()
    assert bits >= 128, (
        f"Target soundness is {bits:.1f} bits, expected >= 128")


# ═══════════════════════════════════════════════════════════════════════════
# The individual terms
# ═══════════════════════════════════════════════════════════════════════════

def test_proximity_bits() -> None:
    """ε_prox = blowup^(-num_queries), so bits = num_queries · log2(blowup)."""
    expected = CURRENT.num_queries * math.log2(CURRENT.blowup)
    assert abs(CURRENT.proximity_bits() - expected) < 1e-9


def test_fs_bits() -> None:
    """ε_FS = q / (2^challenge · 2^grinding), so bits = challenge + grinding - log2(q)."""
    expected = CURRENT.challenge_bits + CURRENT.grinding_bits - 16
    assert abs(CURRENT.fs_bits() - expected) < 1e-9


def test_commit_bits() -> None:
    """ε_commit = q^2 / 2^hash, so bits = hash - 2·log2(q)."""
    expected = CURRENT.hash_bits - 32
    assert abs(CURRENT.commit_bits() - expected) < 1e-9


# ═══════════════════════════════════════════════════════════════════════════
# The composition
# ═══════════════════════════════════════════════════════════════════════════

def test_total_is_the_sum_not_the_minimum() -> None:
    """The total is 1/(ε_prox + ε_FS + ε_commit), not min(1/ε)."""
    eps_prox = 2 ** (-CURRENT.proximity_bits())
    eps_fs = 2 ** (-CURRENT.fs_bits())
    eps_commit = 2 ** (-CURRENT.commit_bits())
    expected = -math.log2(eps_prox + eps_fs + eps_commit)
    assert abs(CURRENT.total_bits() - expected) < 1e-9


def test_total_is_dominated_by_the_smallest_term() -> None:
    """The total is at most the minimum of the three terms."""
    bits = CURRENT.total_bits()
    smallest = min(
        CURRENT.proximity_bits(),
        CURRENT.fs_bits(),
        CURRENT.commit_bits(),
    )
    assert bits <= smallest + 1e-9, (
        f"total {bits:.1f} exceeds the smallest term {smallest:.1f}")


# ═══════════════════════════════════════════════════════════════════════════
# The 40-queries trap
# ═══════════════════════════════════════════════════════════════════════════

def test_40_queries_alone_does_not_reach_128() -> None:
    """The earlier SOUNDNESS.md said 40 queries reaches 128. It does not.

    More queries reduce ε_prox below ε_FS, but ε_FS is the floor. The FS
    term must be reduced directly.
    """
    config = FriConfig(
        num_queries=40,
        blowup=16,
        grinding_bits=16,
        challenge_bits=124,
        hash_bits=256,
    )
    bits = config.total_bits()
    assert bits < 128, (
        f"40 queries alone gave {bits:.1f} bits — the earlier claim was wrong")
    # 40 queries with 16-bit grinding gives 123.999... bits, not 124.
    # The tolerance is 0.1 bits, which is the rounding error.
    assert bits >= 123.9, (
        f"40 queries gave {bits:.1f} bits, below 123.9")


def test_33_queries_24_bit_grind_reaches_128() -> None:
    """The corrected recommendation: 33 queries + 24-bit grinding."""
    bits = TARGET.total_bits()
    assert bits >= 128, f"33q+24g gave {bits:.1f} bits, expected >= 128"
    assert bits >= 130, f"33q+24g gave {bits:.1f} bits, expected >= 130"


# ═══════════════════════════════════════════════════════════════════════════
# The config is immutable
# ═══════════════════════════════════════════════════════════════════════════

def test_config_is_frozen() -> None:
    """The config is immutable. A mutable config is a config that drifts."""
    with pytest.raises(Exception):
        CURRENT.num_queries = 64  # type: ignore
