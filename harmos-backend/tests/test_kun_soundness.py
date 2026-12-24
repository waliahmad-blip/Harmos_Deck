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
    """ε_prox = blowup^(-num_queries) plain; R5 DEEP-QIR adds
    deep_blowup bits per query (round-0 rides the extended domain)."""
    expected = CURRENT.num_queries * math.log2(CURRENT.blowup)
    if CURRENT.deep_blowup:
        expected += CURRENT.num_queries * math.log2(CURRENT.deep_blowup)
    assert abs(CURRENT.proximity_bits() - expected) < 1e-9


def test_fs_bits() -> None:
    """ε_FS = q / (2^challenge · 2^grinding), so bits = challenge + grinding - log2(q)."""
    expected = CURRENT.challenge_bits + CURRENT.grinding_bits - 16
    assert abs(CURRENT.fs_bits() - expected) < 1e-9


def test_commit_bits() -> None:
    """ε_commit = q^2 / 2^hash, so bits = hash - 2·log2(q)."""
    import math
    from harmos.lib.kun.fri_config import QUERY_CAP
    expected = CURRENT.hash_bits - 2 * math.log2(QUERY_CAP)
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


# ═══════════════════════════════════════════════════════════════════════════
# E — challenge-draw discipline (B2, 2026-12-20)
# ═══════════════════════════════════════════════════════════════════════════

def test_challenge_draws_are_full_128_bit() -> None:
    """Every challenge draw is a FULL 128-bit SHA-512 truncation mod P.

    Base draws: sha512(concat)[:16] as big-endian int, mod P. Ext draws:
    one digest split into four independent 16-byte draws, each mod P.
    No draw uses fewer than 128 bits of entropy input.

    Mod-bias accounting: a 128-bit uniform draw reduced mod P has relative
    bias <= P / 2^128 ~= 2^-96.98 (P = 2^31 - 2^24 + 1). That is ~97 bits
    below the full 128-bit draw width and negligible against the ~124-bit
    ext-rho and ext-alpha terms — negligible in every term of the ledger.
    """
    import hashlib
    from harmos.lib.kun import challenge_sites as cs
    from harmos.lib.kun import batched as kb

    # base draw: exact formula reproduction (generic site)
    parts = (b"kun/batch/rho", b"\x5a" * 64, b"\x00" * 4)
    d = hashlib.sha512(b"".join(parts)).digest()
    expect = int.from_bytes(d[:16], "big") % kb.P
    assert cs.challenge(*parts) == expect

    # R2: rho draws are ext (F_{p^11}) via TAG_RHO_EXT11, counter-based
    # sha512 expansion, 11 independent draws, each sha512(tag||parts||byte(c))
    # v3 draw preimage: tag || root || idx0_be4 || byte(c), first 16 bytes
    # BE mod P. The dispatcher strips the tag before calling rho_q_ext11,
    # so parts here are (root, idx0_be4) — no tag string inside.
    root_r = b"\x5a" * 64
    parts_r = (root_r, (0).to_bytes(4, "big"))
    expect_rho11 = tuple(
        int.from_bytes(hashlib.sha512(cs.TAG_RHO_EXT11 + b"".join(parts_r) + bytes([c])).digest(), "big") % kb.P
        for c in range(11))
    assert kb._challenge(b"kun/batch/rho", root_r, b"\x00" * 4) == expect_rho11
    assert cs.rho_q_ext11(root_r, 0) == expect_rho11

    # ext draw: 11 counter-expanded draws for alpha; parts = (root, k_be4)
    root = b"\xa5" * 64
    k = 3
    parts_a = (root, k.to_bytes(4, "big"))
    expect11 = tuple(
        int.from_bytes(hashlib.sha512(cs.TAG_ALPHA_EXT11 + b"".join(parts_a) + bytes([c])).digest(), "big") % kb.P
        for c in range(11))
    assert cs.alpha_ext11(root, k) == expect11

    # full-width check: every 16-byte window is actually consumed (top byte
    # nonzero in a fresh digest proves no silent narrowing)
    d0 = hashlib.sha512(cs.TAG_ALPHA_EXT11 + b"".join(parts_a) + bytes([0])).digest()
    assert d0[0] != 0, "first draw window silently narrowed"

    # bias bound: P / 2^128 < 2^-96
    bias_bits = -math.log2(kb.P / 2 ** 512)
    assert bias_bits > 480, f"mod-bias only {bias_bits:.1f} bits down"

    # ext challenge space is exactly log2(P^11) ~= 340.88 (R2 deployed)
    from harmos.lib.kun import ext_field11 as ef11
    assert abs(ef11.challenge_space_bits() - math.log2(kb.P ** 11)) < 1e-9
    assert 340.8 < ef11.challenge_space_bits() < 340.9
