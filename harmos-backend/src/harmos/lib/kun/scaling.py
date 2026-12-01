# -*- coding: utf-8 -*-
"""KUN-PQ — nondimensionalization by the dominant term.

WHY THIS EXISTS
    Term 9 is (ℏ/t_P) ln Ω — roughly 10^36 × every other term. A residual
    threshold of τ = 10^-12 attached to an operator whose ninth term
    outweighs the rest by 10^1^ is a number without a unit. The convergence
    story inherits that ambiguity.

    The fix: declare a master scale S = (ℏ/t_P) · ln Ω_ref, divide every
    term by it, and the residual becomes a pure number. Term 9 stops being a
    10^36 monster because it becomes the denominator, not a summand.

WHAT THIS DOES
    master_scale()      — S, the committed reference magnitude of term 9
    normalize_coeff()   — one coefficient divided by S, mapped to a field
                          element through a fixed-point divisor D
    normalize_operator()— every coefficient of a SparseMatrix divided by S
    normalize_threshold()— τ divided by S, the dimensionless threshold

THE FIXED-POINT DIVISOR
    S is a float. With ℏ = t_P = 1 and Ω_ref = 2^64, S = 64·ln(2) ≈ 44.36.
    With real physical values (ℏ = 1.054571817e-34 J·s, t_P = 5.391247e-44 s)
    S ≈ 8.68e10 J. A coefficient divided by S is small; the divisor
    D = 2^32 maps it to a field element: normalized = round(coeff / S * D).
    The residual is computed in this fixed-point representation, and τ is
    scaled by the same D. The ratio is what matters, and the ratio is
    preserved.

WHAT THIS DOES NOT DO
    It does not compute the residual. It does not build the threshold. It
    prepares the coefficients so Sections 2–6 work in dimensionless space.

THE ADVISOR'S WORDS
    "Renormalize the operator once, off-circuit, by declaring a master scale
    S = (ℏ/t_P)·ln Ω_ref — the term that dominates — and rewrite all nine
    terms as dimensionless ratios τᵢ/S with an explicitly committed divisor,
    so the residual R̃ is a pure number."
"""
from __future__ import annotations

import math
from typing import Dict

from harmos.lib.kun.section1_operator import (
    KOALABEAR_P,
    SparseMatrix,
    kb_reduce,
)


# ── The fixed-point divisor ────────────────────────────────────────────────

# 2^2^. Maps a normalized float (around 10^-43) to a field element. The
# residual is computed in this representation; τ is scaled by the same D.
FIXED_POINT_DIVISOR = 2**32

# The reference record size. 2^64 is the maximum the bit-decomposition
# supports, so term 9's normalized value is ≤ 1 and every other term is
# tiny. A parameter, not a constant: change it and the scale changes.
DEFAULT_OMEGA_REF = 2**64


# ── The master scale ──────────────────────────────────────────────────────

def master_scale(hbar: float, t_planck: float, omega_ref: int) -> float:
    """S = (ℏ/t_P) · ln Ω_ref — the committed reference magnitude of term 9.

    This is the denominator. Every term is divided by it. The residual is
    then a pure number, and τ = 10^-12 means something invariant under unit
    drift.
    """
    if omega_ref < 2:
        raise ValueError(f"omega_ref must be >= 2, got {omega_ref}")
    if t_planck <= 0:
        raise ValueError(f"t_planck must be > 0, got {t_planck}")
    return (hbar / t_planck) * math.log(omega_ref)


# ── Normalization ─────────────────────────────────────────────────────────

def normalize_coeff(coeff: float, scale: float) -> int:
    """One coefficient divided by S, mapped to a KoalaBear field element.

    normalized = round(coeff / S * D), reduced into the field. A coefficient
    of 10^1^ with S of 10^43 gives 10^-7, times D = 2^2^ gives ~430. That
    fits in KoalaBear with room.
    """
    if scale <= 0:
        raise ValueError(f"scale must be > 0, got {scale}")
    scaled = coeff / scale * FIXED_POINT_DIVISOR
    return kb_reduce(round(scaled))


def normalize_operator(K: SparseMatrix, scale: float) -> SparseMatrix:
    """Every coefficient of K divided by S. The operator is now dimensionless.

    The assembly is linear, so dividing every coefficient is equivalent to
    dividing the operator. The result is a SparseMatrix whose entries are
    field elements in the fixed-point representation.
    """
    out = SparseMatrix.zeros(K.dim)
    for (row, col), coeff in K.entries.items():
        out.add_entry(row, col, normalize_coeff(coeff, scale))
    return out


def normalize_threshold(tau: float, scale: float) -> int:
    """τ divided by S, mapped to a field element. The dimensionless threshold.

    τ = 10^-12 with S = 44.36 gives 2.25e-14, times D = 2^3^ gives
    ~9.68e-5. That rounds to 0 in the field — which is the honest floor. The
    arithmetic cannot distinguish 9.68e-5 from 0 at this divisor. That is
    what R_floor means: where the arithmetic stops being able to tell the
    difference, not where the work stops.
    """
    return normalize_coeff(tau, scale)


# ── The full normalization ────────────────────────────────────────────────

def normalize_all(
    K: SparseMatrix,
    tau: float,
    *,
    hbar: float = 1.0,
    t_planck: float = 1.0,
    omega_ref: int = DEFAULT_OMEGA_REF,
) -> Dict[str, object]:
    """Normalize the operator and the threshold in one call.

    Returns a dict with the scale, the normalized operator, the normalized
    threshold, and the fixed-point divisor. Every downstream section works
    in this dimensionless space.
    """
    S = master_scale(hbar, t_planck, omega_ref)
    return {
        "scale": S,
        "divisor": FIXED_POINT_DIVISOR,
        "omega_ref": omega_ref,
        "operator": normalize_operator(K, S),
        "threshold": normalize_threshold(tau, S),
    }


if __name__ == "__main__":
    from harmos.lib.kun import assemble_operator

    params = {
        "laplacian_coeff": 1, "w0": 1, "w1": 2, "free_entries": [],
        "kick": 1, "m_sites": 8,
        "g1": 1, "g2": 1, "g3": 1, "s1": 1, "s2": 1, "s3": 1,
        "a1": 1, "a2": 1,
    }
    K = assemble_operator(3, params)
    out = normalize_all(K, tau=1e-12, hbar=1.0, t_planck=1.0)
    print(f"scale: {out['scale']:.6e}")
    print(f"divisor: {out['divisor']}")
    print(f"operator nnz: {out['operator'].nnz()}")
    print(f"threshold: {out['threshold']}")
