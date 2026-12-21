# -*- coding: utf-8 -*-
"""Raw-layer and batching-layer FRI configuration (reset).

Separation discipline:
- RawFriConfig is Harmos-field only (FP = 3221225473, two-adicity 30).
  Its challenge alphabet is at most log2(FP) = 31.584962501169027 bits.
  That is an alphabet size, NOT a soundness bound.
- BatchingConfig is KoalaBear only (P = 2130706433, F_{p^11}).
  Its numbers never enter raw-layer formulas.

Raw grinding is not implemented in the raw path, so grinding_bits must
be 0. The raw proximity figure is UNESTABLISHED: proximity_bits()
returns None and total_bits() raises. Do not cite 204, 224, or 408
from the historical conflated FriConfig as established results.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

HARMOS_FP = 3221225473
HARMOS_TWO_ADICITY = 30
HARMOS_GENERATOR = 5
KOALABEAR_P = 2130706433
KOALABEAR_EXTENSION_DEGREE = 11
KOALABEAR_EXTENSION_POLYNOMIAL = "x^11 + x^10 + 4"


def _is_pow2(v: int) -> bool:
    return v >= 1 and (v & (v - 1)) == 0


@dataclass(frozen=True)
class RawFriConfig:
    domain_size: int
    degree_bound: int
    blowup: int
    num_queries: int
    grinding_bits: int = 0
    hash_bits: int = 256
    field_prime: int = HARMOS_FP
    two_adicity: int = HARMOS_TWO_ADICITY
    generator: int = HARMOS_GENERATOR
    figure_status: str = "UNESTABLISHED"

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if self.field_prime != HARMOS_FP:
            raise ValueError("RawFriConfig is Harmos-field only")
        if not _is_pow2(self.domain_size) or self.domain_size < 2:
            raise ValueError(f"domain_size must be a power of two >= 2; got {self.domain_size}")
        if self.domain_size > (1 << self.two_adicity):
            raise ValueError("domain_size exceeds the Harmos-field two-adicity")
        if self.degree_bound < 1:
            raise ValueError(f"degree_bound must be >= 1; got {self.degree_bound}")
        if not _is_pow2(self.blowup) or self.blowup < 1:
            raise ValueError(f"blowup must be a power of two >= 1; got {self.blowup}")
        if self.domain_size < self.blowup * self.degree_bound:
            raise ValueError(
                f"domain_size {self.domain_size} < blowup*degree_bound "
                f"{self.blowup}*{self.degree_bound}={self.blowup * self.degree_bound}"
            )
        if self.num_queries < 1:
            raise ValueError(f"num_queries must be >= 1; got {self.num_queries}")
        if self.grinding_bits != 0:
            raise ValueError(
                "raw grinding is not implemented in the raw path; "
                "grinding_bits must be 0"
            )
        if self.hash_bits <= 0:
            raise ValueError(f"hash_bits must be positive; got {self.hash_bits}")

    def challenge_alphabet_bits(self) -> float:
        """log2(FP): alphabet size only, not a soundness bound."""
        return math.log2(self.field_prime)

    def fs_bits(self) -> float:
        """Arithmetic only: log2(FP) + grinding - log2(q). Not established."""
        return self.challenge_alphabet_bits() + self.grinding_bits - math.log2(self.num_queries)

    def commit_bits(self) -> float:
        """Arithmetic only: hash_bits - 2*log2(q). Not established."""
        return self.hash_bits - 2 * math.log2(self.num_queries)

    def proximity_bits(self) -> None:
        """UNESTABLISHED: no degree/rate proximity bound is claimed."""
        return None

    def total_bits(self) -> float:
        raise NotImplementedError(
            "raw-layer figure UNESTABLISHED: proximity term not established"
        )


@dataclass(frozen=True)
class BatchingConfig:
    field_prime: int = KOALABEAR_P
    extension_degree: int = KOALABEAR_EXTENSION_DEGREE
    extension_polynomial: str = KOALABEAR_EXTENSION_POLYNOMIAL

    def __post_init__(self) -> None:
        if self.field_prime != KOALABEAR_P:
            raise ValueError("BatchingConfig is KoalaBear only")
        if self.extension_degree != KOALABEAR_EXTENSION_DEGREE:
            raise ValueError("BatchingConfig extension degree must be 11")

    def challenge_bits_exact(self) -> float:
        return self.extension_degree * math.log2(self.field_prime)

    def challenge_bits_floor(self) -> int:
        return math.floor(self.challenge_bits_exact())


# Configuration only - not a soundness claim. degree < 16 over n0=256
# with blowup 16, 51 queries, no grinding credit.
CURRENT_RAW = RawFriConfig(domain_size=256, degree_bound=16, blowup=16, num_queries=51)
CURRENT_BATCHING = BatchingConfig()
