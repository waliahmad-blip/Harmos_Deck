# -*- coding: utf-8 -*-
"""KUN-PQ Section 2 — power sums via Leverrier–Faddeev, on ρ only.

WHY ρ ONLY
    The advisor found Section 2 was half redundant. Half A of Section 4
    (characteristic root via Horner) exists only to justify λ. But Half B
    (‖Mv − λv‖ ≤ τ) already forces λ to behave like an eigenvalue whenever M
    is Hermitian. Term 3's projector structure plus test 8 (non-Hermitian ρ
    rejected) keeps everything in the Hermitian world.

    So Leverrier–Faddeev runs ONCE, on ρ, because the entropy term (term 6)
    genuinely needs the spectrum {λᵢ}. The separate spectral argument for M
    is dropped.

WHAT THIS COMPUTES
    The power sums p_k = Tr(ρ^k) for k = 1..d. These feed Newton's
    identities (Section 3), which give the elementary symmetric polynomials
    e_k, which give the characteristic polynomial, which gives the spectrum.

WHY d IS FROZEN
    d is the density matrix dimension, not the lattice size N. The Faddeev
    cost grows as d⁴. At d = 4, the matrix is 4×4 and the cost is ~192 mult
    gates. At d coupled to N = 11, it would be 2048×2048 and impossible.

    d = 4 is the charter decision. N grows; d does not.

THE COMPLEX ENCODING
    Every complex quantity is a pair (re, im). There is no sqrt(-1) in the
    field. Complex multiplication is four real multiplications, two
    additions, one gate. Conjugation (re, -im) is free.
"""
from __future__ import annotations

from typing import List, Sequence, Tuple

Complex = complex
Matrix = List[List[Complex]]


# ── Matrix helpers ────────────────────────────────────────────────────────

def matmul(A: Matrix, B: Matrix) -> Matrix:
    """Complex matrix multiply. The cost is d³ complex mults."""
    d = len(A)
    C: Matrix = [[0j] * d for _ in range(d)]
    for i in range(d):
        for j in range(d):
            acc = 0j
            for k in range(d):
                acc += A[i][k] * B[k][j]
            C[i][j] = acc
    return C


def trace(A: Matrix) -> Complex:
    """The trace: sum of diagonal entries."""
    return sum(A[i][i] for i in range(len(A)))


# ── The power sums ────────────────────────────────────────────────────────

def power_sums(rho: Matrix, d: int) -> List[Complex]:
    """p_k = Tr(ρ^k) for k = 1..d.

    The first power sum is Tr(ρ), which is 1 for a density matrix. The
    second is Tr(ρ^1^), which is purity. The rest feed Newton's identities.

    The cost is (d-1) matrix multiplications, each d³ complex mults. At
    d = 4 that is 3 × 64 = 192 complex mults, or 768 real mults.
    """
    if len(rho) != d:
        raise ValueError(f"rho must be {d}×{d}, got {len(rho)}×{len(rho[0])}")

    sums: List[Complex] = []
    current = rho
    for _ in range(d):
        sums.append(trace(current))
        current = matmul(current, rho)
    return sums


def power_sums_real(rho: Matrix, d: int) -> List[Tuple[float, float]]:
    """The power sums as (re, im) pairs, for the Rust differential.

    The circuit works in (re, im) pairs. This is the same computation,
    returned in the shape the prover uses.
    """
    sums = power_sums(rho, d)
    return [(z.real, z.imag) for z in sums]


# ── The Leverrier–Faddeev recursion ──────────────────────────────────────

def leverrier_faddeev(rho: Matrix, d: int) -> List[Complex]:
    """The characteristic polynomial coefficients c_1..c_d.

    Leverrier–Faddeev:
        M_0 = I
        c_k = -(1/k) Tr(ρ · M_{k-1})
        M_k = ρ · M_{k-1} + c_k · I

    The characteristic polynomial is λ^d + c_1 λ^{d-1} + ... + c_d.

    This is the O(d⁴) path. The power sums + Newton (Section 3) is the
    O(d³) path. Both give the same coefficients; the differential test
    proves it.
    """
    if len(rho) != d:
        raise ValueError(f"rho must be {d}×{d}")

    # The identity matrix is 1 + 0i on the diagonal, not 1j. 1j is the
    # imaginary unit; using it makes the identity i·I, and every coefficient
    # comes out imaginary. The Rust side uses (1.0, 0.0) and is correct.
    I: Matrix = [[complex(1.0, 0.0) if i == j else complex(0.0, 0.0)
                  for j in range(d)] for i in range(d)]
    M = I
    coeffs: List[Complex] = []

    for k in range(1, d + 1):
        rho_M = matmul(rho, M)
        c_k = -trace(rho_M) / k
        coeffs.append(c_k)
        # M_k = ρ · M_{k-1} + c_k · I
        M = [[rho_M[i][j] + (c_k if i == j else 0j) for j in range(d)]
             for i in range(d)]

    return coeffs


if __name__ == "__main__":
    # A pure state: ρ = |0><0|. Spectrum {1, 0, 0, 0}.
    rho_pure: Matrix = [
        [1.0 + 0j, 0.0 + 0j, 0.0 + 0j, 0.0 + 0j],
        [0.0 + 0j, 0.0 + 0j, 0.0 + 0j, 0.0 + 0j],
        [0.0 + 0j, 0.0 + 0j, 0.0 + 0j, 0.0 + 0j],
        [0.0 + 0j, 0.0 + 0j, 0.0 + 0j, 0.0 + 0j],
    ]
    d = 4
    p = power_sums(rho_pure, d)
    print(f"pure state power sums: {[f'{z.real:.4f}' for z in p]}")
    print(f"  p_1 = Tr(ρ) = {p[0].real:.4f}  (should be 1)")
    print(f"  p_2 = Tr(ρ^1^) = {p[1].real:.4f}  (should be 1, purity)")

    # A maximally mixed state: ρ = I/4. Spectrum {0.25, 0.25, 0.25, 0.25}.
    rho_mixed: Matrix = [
        [0.25 + 0j if i == j else 0.0 + 0j for j in range(d)]
        for i in range(d)
    ]
    p = power_sums(rho_mixed, d)
    print(f"mixed state power sums: {[f'{z.real:.4f}' for z in p]}")
    print(f"  p_1 = Tr(ρ) = {p[0].real:.4f}  (should be 1)")
    print(f"  p_2 = Tr(ρ^1^) = {p[1].real:.4f}  (should be 0.25, purity)")

    # The Leverrier–Faddeev coefficients.
    c = leverrier_faddeev(rho_mixed, d)
    print(f"mixed state char poly coeffs: {[f'{z.real:.4f}' for z in c]}")
    print(f"  c_1 = -Tr(ρ) = {c[0].real:.4f}  (should be -1)")
