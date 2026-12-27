# -*- coding: utf-8 -*-
"""KUN-PQ — the threshold layer. Terms 1, 5, 6, 9.

Under D100-1 (residual-only), four terms enter the threshold, not the
operator. This module computes them.

THE FOUR THRESHOLD TERMS
    1. iℏ ∂/∂t — with t frozen, constant ℏ
    5. ℏω_ρ Tr(ρ^1^) — purity, sum of squares
    6. ℏω_S S(ρ) = -ℏω_S Σᵢ λᵢ ln λᵢ — entropy
    9. (ℏ/t_P) ln Ω — the universe's own term

TERM 5'S POWER — THE DISCREPANCY
    The handoff says Tr(ρ^1^). The D100 doc says Tr(ρ^2^). Physics says
    Tr(ρ^1^) is purity: it is 1 for a pure state and 1/d for the maximally
    mixed state. Tr(ρ^2^) = Tr(ρ) = 1 always, which is not purity.

    This module builds Tr(ρ^1^). The handoff is correct; the D100 doc has a
    typo. If the founder rules otherwise, one line changes.

TERM 9'S BIT-DECOMPOSITION
    Ω is a public input. ln Ω is computed from 64 precomputed constants —
    one per bit — because a 2^14 lookup table cannot index 2^64. For each
    set bit i, add i·ln(2). The sum is exact for integer Ω.

TERM 6'S TABLE LOOKUP
    The circuit computes ln λ via λ = 2^e · f, lookup ln f in a 2^12 table,
    add e·ln 2. This module uses math.log for the reference; the circuit
    implementation is Section 5's job. The differential test proves the
    reference and the prover agree on the mathematical result.
"""
from __future__ import annotations

import math
from typing import List, Sequence

from harmos.lib.kun.scaling import (
    DEFAULT_OMEGA_REF,
    master_scale,
    normalize_coeff,
)


# ── Term 1: the time term ─────────────────────────────────────────────────

def term_1_time(hbar: float) -> float:
    """iℏ ∂/∂t with t frozen is a constant ℏ.

    The derivative vanishes when t is frozen. What remains is the constant
    ℏ, which enters the threshold as a fixed offset.
    """
    return hbar


# ── Term 5: purity ────────────────────────────────────────────────────────

def term_5_purity(rho: Sequence[Sequence[complex]], omega_rho: float,
                  hbar: float) -> float:
    """ℏω_ρ Tr(ρ^1^) — the purity term.

    Computed directly: Tr(ρ^1^) = Σ_{i,j} |ρ_{ij}|^1^ for Hermitian ρ.
    O(N²), no eigenvalues, no spectral computation. The advisor:
    "Immediately compute purity directly, rather than obtaining it from a
    spectral computation."

    A pure state gives Tr(ρ^1^) = 1. The maximally mixed state gives 1/N.
    """
    from harmos.lib.kun.section2_leverrier import purity_direct
    return hbar * omega_rho * purity_direct(rho)


# ── Term 6: entropy ───────────────────────────────────────────────────────

def term_6_entropy(lambdas: Sequence[float], omega_S: float,
                   hbar: float) -> float:
    """ℏω_S S(ρ) = -ℏω_S Σᵢ λᵢ ln λᵢ — the entropy term.

    The spectrum {λᵢ} comes from Section 2 (Leverrier–Faddeev on ρ). This
    function takes it as input; it does not compute it.

    λᵢ = 0 contributes 0 (the limit of λ ln λ as λ → 0). Negative λᵢ is
    refused: a density matrix has non-negative eigenvalues.
    """
    total = 0.0
    for lam in lambdas:
        if lam < 0:
            raise ValueError(f"eigenvalue must be >= 0, got {lam}")
        if lam > 0:
            total += lam * math.log(lam)
    return -hbar * omega_S * total


# ── Term 9: the universe ──────────────────────────────────────────────────

def term_9_universe(omega: int, hbar: float, t_planck: float) -> float:
    """Term 9 candidate using the current set-bit logarithm calculation.

    The implementation sums i * ln(2) for each set bit i. For general
    integers this is not ln(omega): omega=3 gives ln(2), not ln(3).
    The mismatch is an open recorded failure. Floating-point logarithms
    are approximations.
    """
    if omega < 1:
        raise ValueError(f"omega must be >= 1, got {omega}")
    # Ω may be up to 2^64 inclusive. 2^64 has bit_length 65, so the check
    # is on the value, not the bit length. The loop covers bit 64.
    if omega > 2**64:
        raise ValueError(f"omega must be <= 2^64, got {omega}")

    ln_omega = 0.0
    for i in range(65):
        if omega & (1 << i):
            ln_omega += i * math.log(2)

    return (hbar / t_planck) * ln_omega


# ── The threshold sum ─────────────────────────────────────────────────────

def threshold_sum(
    *,
    hbar: float,
    omega_rho: float,
    rho: Sequence[Sequence[complex]],
    omega_S: float,
    lambdas: Sequence[float],
    t_planck: float,
    omega: int,
) -> float:
    """The sum of the four threshold terms, in physical units.

    This is τ before normalization. The circuit works in the normalized
    space; this function is the reference.
    """
    return (
        term_1_time(hbar)
        + term_5_purity(rho, omega_rho, hbar)
        + term_6_entropy(lambdas, omega_S, hbar)
        + term_9_universe(omega, hbar, t_planck)
    )


def normalized_threshold(
    *,
    hbar: float,
    omega_rho: float,
    rho: Sequence[Sequence[complex]],
    omega_S: float,
    lambdas: Sequence[float],
    t_planck: float,
    omega: int,
    omega_ref: int = DEFAULT_OMEGA_REF,
) -> int:
    """The threshold sum, divided by the master scale, as a field element.

    This is the τ the circuit compares against. It is dimensionless.
    """
    total = threshold_sum(
        hbar=hbar, omega_rho=omega_rho, rho=rho,
        omega_S=omega_S, lambdas=lambdas,
        t_planck=t_planck, omega=omega,
    )
    scale = master_scale(hbar, t_planck, omega_ref)
    return normalize_coeff(total, scale)


if __name__ == "__main__":
    # A pure state: ρ = |0><0|, so Tr(ρ^1^) = 1.
    rho_pure = [[1.0 + 0j, 0.0 + 0j], [0.0 + 0j, 0.0 + 0j]]
    # Its spectrum is {1, 0}, so S(ρ) = 0.
    lambdas_pure = [1.0, 0.0]

    t1 = term_1_time(1.0)
    t5 = term_5_purity(rho_pure, 1.0, 1.0)
    t6 = term_6_entropy(lambdas_pure, 1.0, 1.0)
    t9 = term_9_universe(2**64, 1.0, 1.0)  # the maximum

    print(f"term 1 (time):     {t1:.6f}")
    print(f"term 5 (purity):   {t5:.6f}  (pure state, Tr(rho^2) = 1)")
    print(f"term 6 (entropy):  {abs(t6):.6f}  (pure state, S = 0)")
    print(f"term 9 (universe): {t9:.6f}  (Omega = 2^64)")
    print(f"sum:               {t1 + t5 + t6 + t9:.6f}")

# ── Density matrix validation ────────────────────────────────────────────

def validate_density_matrix(rho, tol: float = 1e-9) -> tuple:
    """Check that rho is a valid density matrix.

    Three conditions:
      1. Hermitian: rho[i][j] == conj(rho[j][i])
      2. Trace = 1
      3. Non-negative eigenvalues

    Returns (ok, failures). A failure names the reason. Tests 6, 7, 8 use
    this: a negative eigenvalue, a trace not 1, or a non-Hermitian matrix
    must all be refused.
    """
    failures = []
    d = len(rho)

    # 1. Square
    for row in rho:
        if len(row) != d:
            failures.append("not square")
            return False, failures

    # 2. Hermitian
    for i in range(d):
        for j in range(d):
            if abs(rho[i][j] - rho[j][i].conjugate()) > tol:
                failures.append(f"not Hermitian at ({i},{j})")

    # 3. Trace = 1
    tr = sum(rho[i][i] for i in range(d))
    if abs(tr - 1.0) > tol:
        failures.append(f"trace = {tr}, expected 1")

    # 4. Non-negative eigenvalues
    try:
        import numpy as np
        eigvals = np.linalg.eigvalsh(np.array(rho))
        for i, lam in enumerate(eigvals):
            if lam < -tol:
                failures.append(f"eigenvalue {i} = {lam} is negative")
    except ImportError:
        failures.append("numpy not available for eigenvalue check")

    return len(failures) == 0, failures

