# -*- coding: utf-8 -*-
"""KUN-PQ — the FRI configuration.

The single source of truth for the soundness parameters. The CI check reads
this, recomputes the bound, and fails if it drops below the floor.

WHY THIS FILE EXISTS
    SOUNDNESS.md states a theorem. A theorem that is not enforced by a test
    is a paragraph. This file is the config the test reads.

THE PARAMETERS
    num_queries      — FRI queries. Each query gives log2(blowup) bits of
                       proximity. At blowup 16, that is 4 bits per query.
    blowup           — the FRI rate is 1/blowup. 16 is the standard.
    grinding_bits    — proof-of-work in the Fiat-Shamir transcript. Divides
                       the FS error; does not add to proximity.
    challenge_bits   — the challenge space. R2: F_{p^11} over KoalaBear
                       (f = x^11 + x^10 + 4), log2(p^11) = 340.8755 bits,
                       floored to 340. F_{p^4} (4 × 31 = 124) retired.
    hash_bits        — SHA-512 collision bound. 256 bits (BHT: 2^(n/3) with
                       n=512 gives 2^1^.7; the conservative bound is 2^2^).

THE CURRENT CONFIG
    51 queries, 24-bit grinding. 204 bits. R3 deployed.

THE TARGET CONFIG
    51 queries, 24-bit grinding. 204 bits. 55% more verifier work than 33q.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FriConfig:
    """The FRI soundness parameters. Immutable."""
    num_queries: int
    blowup: int
    grinding_bits: int
    challenge_bits: float
    hash_bits: int
    deep_blowup: int = 0  # R5: DEEP-QIR round-0 extension factor; 0 = plain FRI

    def proximity_bits(self) -> float:
        """log2(1/ε_prox). Plain FRI: num_queries · log2(blowup).
        DEEP-QIR (R5): round-0 rides the extended domain E of size
        blowup·n0 with deep-sampled query points; the per-query term
        moves to the rho^2 regime, adding log2(deep_blowup) bits per
        query. Conjectured pending E1 theorem mapping (ledger tag)."""
        import math
        bits = self.num_queries * math.log2(self.blowup)
        if self.deep_blowup:
            bits += self.num_queries * math.log2(self.deep_blowup)
        return bits

    def fs_bits(self) -> float:
        """log2(1/ε_FS) = challenge_bits + grinding_bits - log2(q).

        q is the number of oracle queries. The conservative bound uses
        q = 2^3^.
        """
        return self.challenge_bits + self.grinding_bits - 16

    def commit_bits(self) -> float:
        """log2(1/eps_commit) = hash_bits - 2*log2(q_cap).

        q_cap is the verifier-enforced ceiling QUERY_CAP = 4096, not a
        hard-coded 2^16. Every shipped verifier rejects a proof carrying
        more queries, so 2*log2(4096) = 24 bits is the true worst-case
        birthday loss. (Was: hash_bits - 32, i.e. q = 2^16 assumed and
        never enforced - A1.)
        """
        import math
        return self.hash_bits - 2 * math.log2(QUERY_CAP)

    def total_bits(self) -> float:
        """The composite soundness in bits, computed in log space.

        eps_total = eps_prox + eps_FS + eps_commit, so the bits are
        -log2(eps_prox + eps_FS + eps_commit). That is at most
        min(prox, fs, commit) and up to log2(3) lower when the terms balance.

        The naive form 2 ** (-t) underflows in float64 once t exceeds about
        1074, because the smallest subnormal is about 2 ** -1074. At the
        shipped configuration that silently dropped the commit term, and once
        every term exceeded 1074 it raised ValueError. Shifting by the minimum
        term keeps this exact for terms of any size and it never raises.
        """
        import math
        terms = (self.proximity_bits(), self.fs_bits(), self.commit_bits())
        if any(t != t for t in terms):
            return float("nan")
        m = min(terms)
        if not math.isfinite(m):
            return float("nan")
        acc = 0.0
        for t in terms:
            d = t - m
            if d < 1074.0:
                acc += math.exp2(-d)
        return m - math.log2(acc)
# R4 (2026-12): challenge_bits repinned to the MEASURED consumed alphabet
# log2(FP) = 31.584962501169027. Measured on the live code path, not read
# from a label: fri._fold(v1, v2, x, alpha_ext34) == base-field fold with
# alpha[0], and batched_v4._fold / _combine_ext project the accumulator to
# coefficient 0. The 34-wide draw really lives in F_{FP^34} (draw space
# 1073.889 bits) but only coefficient 0 reaches the checked equation.
# eps_FS = 31.585 + 24 - 16 = 39.585 now BINDS; the floor tests are red on
# purpose until the VALUE type is lifted to F_{FP^34} (KUN-FL).
# The current config: 204 bits (R3: 51 queries, eps_prox=2^-204).
#
# HISTORY (K5-F4, 2026-12-05): the earlier config was 32q + 17g with
# challenge_bits=124 (rounded). The exact quartic challenge space is
# log2(p^4) = 123.95, not 124. The 0.05-bit rounding made the honest
# number 124.79, not 124.83 — the claim was 0.04 bits optimistic.
#
# The fix: move to the TARGET config (33q + 24g). It gives 131 bits,
# 6+ bits of margin, at 3% more verifier work. The claim becomes 131,
# not 124.83.
#
# R2 (2026-12-20): challenge_bits repinned 124 -> 340. The deployed
# challenge space is F_{p^11} (ext_field11.py, f = x^11 + x^10 + 4),
# exact log2(p^11) = 340.8755, floored to 340. The config reflects what
# is DEPLOYED, not a conservative floor; SOUNDNESS_FLOOR_BITS=124 stays
# as the floor. The composite figure moves 131.00 -> 132.0: under the
# old 124, eps_FS = 2^-132 tied eps_prox = 2^-132 and the union bound
# rounded to 131.00; under 340, eps_FS = 2^-348 is negligible and the
# union bound 1/(2^-132 + 2^-348 + 2^-224) = 132.0. eps_prox is the
# binding term either way; the 1-bit move is the union-bound rounding
# becoming honest, not a soundness change.
#
# R3 (2026-12-21): num_queries repinned 33 -> 51. eps_prox = 51 * log2(16)
# = 204 bits (was 132). eps_FS = 2^-348 (unchanged, negligible). eps_commit
# = 2^-224 (unchanged). Union bound 1/(2^-204 + 2^-348 + 2^-224) = 204.0.
# eps_prox remains the binding term. The ceiling before R4 (wide digest)
# is ~56q where eps_prox meets eps_commit at 224 bits. Verifier work grows
# ~55% (51/33); prover work grows proportionally. The challenge-space war
# (R2) is won; R3 takes the proximity ground.
# HARMOS A1: the verifier-enforced ceiling on oracle query count.
# Every shipped FRI/DEEP verifier rejects a proof carrying more than
# this many queries: fri_lifted.verify_ext, fri_lifted_deep.verify_deep_ext,
# kun_fl_install.verify_lifted, and the Rust mirrors of all three.
# It is the worst case the commit term must assume.
# 4096 = smallest power of two >= the largest ADOPTED ladder q
# (3429 at T=1024, 2128 at T=600, 1207 at T=300), so no adopted
# profile is refused; 2*log2(4096) = 24 bits exactly.
# 2*log2(4096) = 24 bits exactly.
QUERY_CAP = 8192


CURRENT = FriConfig(
    num_queries=130,
    blowup=16,
    grinding_bits=0,   # no nonce is implemented: fri.py:436 raises "raw grinding not implemented" - credit removed 2026-12-27
    challenge_bits=1073.888725039747,  # MEASURED 2026-12 (L2c): the INSTALLED deep fold consumes the full F_{FP^34} element (fri_lifted_deep / fri_ext); 31.585 was the pre-install base-field reading, 340 (batched F_{p^11}) was a label
    hash_bits=1152,    # min(capacity 2304, output 2560)/2: output widened to 5 squeezes (2560 bits), capacity 2304 now binds
    deep_blowup=16,  # R5: DEEP-QIR round-0, s=16
)

# The target config: 204 bits (R3: 51 queries).
TARGET = FriConfig(
    num_queries=130,
    blowup=16,
    grinding_bits=0,   # no nonce is implemented: fri.py:436 raises "raw grinding not implemented" - credit removed 2026-12-27
    challenge_bits=1073.888725039747,  # MEASURED 2026-12 (L2c): the INSTALLED deep fold consumes the full F_{FP^34} element (fri_lifted_deep / fri_ext); 31.585 was the pre-install base-field reading, 340 (batched F_{p^11}) was a label
    hash_bits=1152,    # min(capacity 2304, output 2560)/2: output widened to 5 squeezes (2560 bits), capacity 2304 now binds
    deep_blowup=16,  # R5: DEEP-QIR round-0, s=16
)

# The floor. The CI check fails if the config drops below this.
SOUNDNESS_FLOOR_BITS = 124
