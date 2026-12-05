"""Fixed-point exp table over KoalaBear — the nonlinearity primitive (P3).

Governing spec: docs/STACK-STRENGTH.md §6.4 ("LogUp lookups — softmax,
RMSNorm, SiLU, GELU") and docs/CBOM.md §3.4.

All four ML nonlinearities need exp. In a prime-field circuit exp is a
LOOKUP, not a transcendental: the input is scaled to a fixed-point
domain, the table holds exp at that grid, and membership is proved with
the LogUp-style grand-product argument (the section5 lookup argument is
the R1CS form; here the table itself and its witness are the artifact
the argument consumes).

DESIGN.
  domain:  x_fp in [0, X_FP_MAX], representing x in [0, X_MAX] with
           SCALE = 2^2^ fixed-point fraction bits.
  table:   exp_fp[x_fp] = round(e^(x_fp / SCALE) * SCALE) mod P —
           i.e. exp in the same fixed-point representation.
  range:   X_MAX = 10 covers softmax's numerically stable domain
           (inputs are shifted by the row max first, so x - max <= 0;
           we table exp(-x) for x in [0, 10] and compose with the shift).

HONEST BOUNDARY. 12 fraction bits gives max abs error ~2.4e-4 on exp —
fine for softmax classification, not for training. The table is 4096
entries; the LogUp cost is O(1) per lookup amortized.
"""
from __future__ import annotations

import math

from harmos.lib.kun.poseidon2_hb import P

FRAC_BITS = 12
SCALE = 1 << FRAC_BITS          # 4096
X_MAX = 10
TABLE_SIZE = X_MAX * SCALE + 1  # 40961 entries

# exp(-x) in fixed point: the softmax-stable orientation.
EXP_NEG_FP: list[int] = [round(math.exp(-i / SCALE) * SCALE) % P
                         for i in range(TABLE_SIZE)]


def to_fp(x: float) -> int:
    """Float -> fixed point, clamped to the table domain."""
    v = int(round(x * SCALE))
    return max(0, min(X_MAX * SCALE, v))


def from_fp(v: int) -> float:
    return v / SCALE


def exp_neg_lookup(x_fp: int) -> int:
    """The table read. In-circuit this is the LogUp membership proof."""
    if not 0 <= x_fp < TABLE_SIZE:
        raise ValueError(f"x_fp={x_fp} outside [0, {TABLE_SIZE - 1}]")
    return EXP_NEG_FP[x_fp]


def exp_neg_reference(x: float) -> int:
    """Ground truth: exp(-x) in fixed point, computed directly."""
    return round(math.exp(-x) * SCALE) % P


def table_max_abs_error() -> float:
    """The honest accuracy number, in fixed-point units."""
    worst = 0.0
    for i in range(0, TABLE_SIZE, 97):        # stride sample, ~420 points
        truth = math.exp(-i / SCALE) * SCALE
        err = abs(EXP_NEG_FP[i] - truth)
        worst = max(worst, err)
    return worst
