# -*- coding: utf-8 -*-
"""KUN-PQ Section 2 — power sums, purity, and verified spectral decomposition.

THE DIMENSION IS N
    The KLEIN bound (0 <= S(rho) <= ln N) proves rho is an N×N density
    matrix. The entropy ceiling is ln N, so rho is N-dimensional. Not 2×2,
    not 4×4.

    v1: cap N=7. The Faddeev cost is N^4 = 2,401 mults, within the 2^12
    budget. v2: verified spectral decomposition, O(N^3), not O(N^4).

WHAT THIS MODULE PROVIDES
    power_sums(rho, d)              — p_k = Tr(rho^k), d must equal len(rho)
    leverrier_faddeev(rho, d)       — characteristic polynomial, O(d^4)
    purity_direct(rho)              — Tr(rho^2) = sum |rho_ij|^2, O(N^2)
    verify_spectral_decomposition() — Option D: verify rho = U Lambda U^dag
    entropy_from_spectrum(lambdas)  — S(rho) = -sum lambda_i ln lambda_i

THE d=2 FAST PATH
    power_sums_d2 and leverrier_faddeev_d2 are TEST UTILITIES ONLY. They are
    valid exclusively for explicit 2×2 unit tests. They are NOT reachable
    from the general circuit.

WHY VERIFIED SPECTRAL DECOMPOSITION, NOT LANCZOS
    Lanczos is a prover-side algorithm. A fixed iteration count does not
    guarantee all eigenvalues were found; convergence depends on spectral
    gaps; full reorthogonalization adds cost. You would end up proving that
    Lanczos converged — harder than proving the answer.

    Option D: the prover computes the spectral decomposition off-circuit
    (LAPACK, ARPACK, Lanczos). The circuit verifies rho U = U Lambda,
    U^dag U = I, lambda_i >= 0, sum lambda_i = 1. Together these imply
    rho = U Lambda U^dag, so the supplied lambdas really are the eigenvalues.

    ANY valid decomposition is accepted. Eigenvectors are not unique,
    especially under degeneracy. The spectrum is what determines purity and
    entropy, not the basis.
"""
from __future__ import annotations

import math
from typing import List, Sequence, Tuple

Complex = complex
Matrix = List[List[Complex]]


# ── Matrix helpers ────────────────────────────────────────────────────────

def matmul(A: Matrix, B: Matrix) -> Matrix:
    """Complex matrix multiply. The cost is d^3 complex mults."""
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
    """p_k = Tr(rho^k) for k = 1..d.

    d MUST equal len(rho). The density matrix is N×N, not 2×2 and not 4×4.
    The KLEIN bound (0 <= S(rho) <= ln N) proves it: the entropy ceiling is
    ln N, so rho is N-dimensional.

    The cost is (d-1) matrix multiplications, each d^3 complex mults. At
    d = 7 that is 6 × 343 = 2,058 complex mults.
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
    """The power sums as (re, im) pairs, for the Rust differential."""
    sums = power_sums(rho, d)
    return [(z.real, z.imag) for z in sums]


# ── The Leverrier–Faddeev recursion ──────────────────────────────────────

def leverrier_faddeev(rho: Matrix, d: int) -> List[Complex]:
    """The characteristic polynomial coefficients c_1..c_d.

    d MUST equal len(rho). See power_sums for why.

    Leverrier–Faddeev:
        M_0 = I
        c_k = -(1/k) Tr(rho · M_{k-1})
        M_k = rho · M_{k-1} + c_k · I

    The characteristic polynomial is lambda^d + c_1 lambda^{d-1} + ... + c_d.
    """
    if len(rho) != d:
        raise ValueError(f"rho must be {d}×{d}")

    I: Matrix = [[complex(1.0, 0.0) if i == j else complex(0.0, 0.0)
                  for j in range(d)] for i in range(d)]
    M = I
    coeffs: List[Complex] = []

    for k in range(1, d + 1):
        rho_M = matmul(rho, M)
        c_k = -trace(rho_M) / k
        coeffs.append(c_k)
        M = [[rho_M[i][j] + (c_k if i == j else 0j) for j in range(d)]
             for i in range(d)]

    return coeffs


# ── Direct purity (O(N^2), no eigenvalues) ───────────────────────────────

def purity_direct(rho: Matrix) -> float:
    """Tr(rho^2) = sum_{i,j} |rho_ij|^1^ for Hermitian rho.

    O(N^2), no eigenvalues, no spectral computation. This is the correct way
    to compute purity. The advisor: "Immediately compute purity directly,
    rather than obtaining it from a spectral computation."

    For a pure state, Tr(rho^2) = 1. For the maximally mixed state, 1/N.
    """
    n = len(rho)
    total = 0.0
    for i in range(n):
        for j in range(n):
            total += abs(rho[i][j]) ** 2
    return total


# ── Verified spectral decomposition (Option D, v2) ───────────────────────

def verify_spectral_decomposition(
    rho: Matrix,
    U: Matrix,
    lambdas: Sequence[float],
    tol: float = 1e-9,
) -> Tuple[bool, List[str]]:
    """Verify that rho = U Lambda U^dag, where Lambda = diag(lambda_1,...,lambda_n).

    The prover computes the spectral decomposition off-circuit. The circuit
    verifies:

      1. rho U = U Lambda       (eigenpair equation)
      2. U^dag U = I            (unitarity)
      3. lambda_i >= 0          (non-negative)
      4. sum lambda_i = 1       (trace)

    Together these imply rho = U Lambda U^dag, so the supplied lambdas really
    are the eigenvalues, and S(rho) = -sum lambda_i ln lambda_i is correct.

    ANY valid decomposition is accepted. Eigenvectors are not unique,
    especially under degeneracy. The spectrum is what determines purity and
    entropy, not the basis.

    Returns (ok, failures). A failure names the reason.
    """
    n = len(rho)
    failures: List[str] = []

    if len(U) != n or any(len(row) != n for row in U):
        return False, [f"U must be {n}×{n}, got {len(U)}×{len(U[0]) if U else 0}"]
    if len(lambdas) != n:
        return False, [f"lambdas must have {n} entries, got {len(lambdas)}"]

    # 1. rho U = U Lambda
    rho_U = matmul(rho, U)
    U_Lambda = [[U[i][j] * lambdas[j] for j in range(n)] for i in range(n)]
    for i in range(n):
        for j in range(n):
            if abs(rho_U[i][j] - U_Lambda[i][j]) > tol:
                failures.append(
                    f"rho U != U Lambda at ({i},{j}): "
                    f"{rho_U[i][j]} vs {U_Lambda[i][j]}")

    # 2. U^dag U = I
    U_dag = [[U[j][i].conjugate() for j in range(n)] for i in range(n)]
    U_dag_U = matmul(U_dag, U)
    for i in range(n):
        for j in range(n):
            expected = 1.0 if i == j else 0.0
            if abs(U_dag_U[i][j] - expected) > tol:
                failures.append(
                    f"U^dag U != I at ({i},{j}): {U_dag_U[i][j]} vs {expected}")

    # 3. lambda_i >= 0
    for i, lam in enumerate(lambdas):
        if lam < -tol:
            failures.append(f"lambda_{i} = {lam} is negative")

    # 4. sum lambda_i = 1
    total = sum(lambdas)
    if abs(total - 1.0) > tol:
        failures.append(f"sum lambda_i = {total}, expected 1")

    return len(failures) == 0, failures


def entropy_from_spectrum(lambdas: Sequence[float]) -> float:
    """S(rho) = -sum lambda_i ln lambda_i, with the convention 0 ln 0 = 0.

    The convention is explicit: a zero eigenvalue contributes 0, not NaN.
    The advisor warned: "the derivative of x ln x contains ln x + 1, so naive
    fixed-point error propagation can become unbounded near lambda=0." The
    convention handles the value; the error bound is Section 5's job.
    """
    total = 0.0
    for lam in lambdas:
        if lam < 0:
            raise ValueError(f"eigenvalue must be >= 0, got {lam}")
        if lam > 0:
            total += lam * math.log(lam)
    return -total


# ── The d=2 fast path — TEST UTILITY ONLY ───────────────────────────────

def power_sums_d2(rho: Matrix) -> List[Complex]:
    """TEST UTILITY ONLY — p_1 = Tr(rho), p_2 = Tr(rho^2) for a 2×2 matrix.

    NOT reachable from the general circuit. The density matrix is N×N, not
    2×2. This function exists only for explicit 2×2 unit tests.
    """
    if len(rho) != 2 or len(rho[0]) != 2:
        raise ValueError(f"rho must be 2×2, got {len(rho)}×{len(rho[0])}")

    p1 = rho[0][0] + rho[1][1]
    p2 = (rho[0][0] * rho[0][0]
          + 2 * rho[0][1] * rho[1][0]
          + rho[1][1] * rho[1][1])
    return [p1, p2]


def leverrier_faddeev_d2(rho: Matrix) -> List[Complex]:
    """TEST UTILITY ONLY — the characteristic polynomial for a 2×2 matrix.

    NOT reachable from the general circuit. See power_sums_d2.
    """
    if len(rho) != 2 or len(rho[0]) != 2:
        raise ValueError(f"rho must be 2×2, got {len(rho)}×{len(rho[0])}")

    c1 = -(rho[0][0] + rho[1][1])
    c2 = rho[0][0] * rho[1][1] - rho[0][1] * rho[1][0]
    return [c1, c2]


if __name__ == "__main__":
    n = 7
    rho = [[complex(1.0 / n if i == j else 0.0, 0.0) for j in range(n)]
           for i in range(n)]
    print(f"N={n} purity: {purity_direct(rho):.6f}  (expected {1.0/n:.6f})")

    U = [[complex(1.0 if i == j else 0.0, 0.0) for j in range(n)]
         for i in range(n)]
    lambdas = [1.0 / n] * n
    ok, failures = verify_spectral_decomposition(rho, U, lambdas)
    print(f"N={n} spectral verify: {ok}")
    if not ok:
        for f in failures[:3]:
            print(f"  {f}")
    print(f"N={n} entropy: {entropy_from_spectrum(lambdas):.6f}  (expected {math.log(n):.6f})")
