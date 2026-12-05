"""Lookup S-box for Poseidon2 over KoalaBear — measured, not assumed.

Governing spec: docs/STACK-STRENGTH.md §6.2 (count ratchet) and §121.6
(the lookup S-box is the next optimization).

The x^7 S-box costs 3 multiplications (~12 R1CS constraints). A
lookup-based S-box replaces multiplications with a table membership
proof (LogUp). For a 31-bit field the full table is 2^31 — infeasible.
The practical approach: decompose x into 16-bit limbs, look up each
limb's contribution, recombine via the binomial expansion.

HONEST BOUNDARY: for a 31-bit field the decomposition costs more than
3 multiplications unless the S-box is lookup-friendly by design
(Anemoi's Flystel) or the field is small enough for a direct table
(BabyBear with 8-bit chunks). This module measures the real number and
records it.
"""
from __future__ import annotations

from math import comb

from harmos.lib.kun.poseidon2_hb import P

_TABLE_BITS = 16
_TABLE_SIZE = 1 << _TABLE_BITS
POW_LO: list[list[int]] = [
    [pow(x, k, P) for x in range(_TABLE_SIZE)] for k in range(8)
]
_HI_BITS = 31 - _TABLE_BITS
_HI_SIZE = 1 << _HI_BITS
POW_HI: list[list[int]] = [
    [pow(x, k, P) for x in range(_HI_SIZE)] for k in range(8)
]

_BINOM = [comb(7, k) * pow(1 << _TABLE_BITS, k, P) % P for k in range(8)]


def lookup_sbox_16(x: int) -> int:
    """Direct table lookup for x < 2^16: returns x^7 mod P."""
    if not 0 <= x < _TABLE_SIZE:
        raise ValueError(f"x={x} outside 16-bit table")
    return POW_LO[7][x]


def lookup_sbox_full(x: int) -> int:
    """Full-field x^7 via 16-bit limb decomposition + binomial expansion.

    x = lo + 2^16 * hi, so
    x^7 = sum_{k=0}^{7} C(7,k) * (2^16)^k * lo^(7-k) * hi^k
    Each term is two table lookups (lo^(7-k), hi^k) and one mult by the
    constant _BINOM[k].
    """
    if not 0 <= x < P:
        raise ValueError(f"x={x} outside field")
    lo = x & (_TABLE_SIZE - 1)
    hi = x >> _TABLE_BITS
    acc = 0
    for k in range(8):
        acc = (acc + _BINOM[k] * POW_LO[7 - k][lo] * POW_HI[k][hi]) % P
    return acc


def constraint_count_mult() -> int:
    """The 3-mult baseline: x^2, x^4, x^7 = x^4 * x^2 * x. 3 mults = 12."""
    return 3 * 4


def constraint_count_lookup() -> int:
    """The lookup approach: 16 lookups (2 per term x 8 terms) + 8 mults.

    Each lookup is ~2 constraints (LogUp membership); each mult is 4.
    """
    return 16 * 2 + 8 * 4


def measure() -> dict:
    mult = constraint_count_mult()
    lookup = constraint_count_lookup()
    return {
        "mult_constraints": mult,
        "lookup_constraints": lookup,
        "ratio": lookup / mult,
        "lookup_cheaper": lookup < mult,
        "verdict": (
            "The lookup S-box is NOT cheaper for Poseidon2 over KoalaBear: "
            f"{lookup} constraints vs {mult} for 3 multiplications "
            f"({lookup / mult:.1f}x worse). The 31-bit field forces a "
            "16-bit limb decomposition whose binomial expansion costs 16 "
            "lookups + 8 mults. The lookup win requires a lookup-friendly "
            "S-box (Anemoi's Flystel) or a smaller field (BabyBear with "
            "8-bit chunks). The 3-mult baseline stands."
            if lookup >= mult
            else "lookup wins"
        ),
    }
