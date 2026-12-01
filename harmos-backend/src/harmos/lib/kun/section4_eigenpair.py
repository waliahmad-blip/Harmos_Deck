# -*- coding: utf-8 -*-
"""KUN-PQ Section 4 — eigenpair residual, Half B only.

WHY HALF B ONLY
    The advisor found Section 4 was half redundant. Half A (characteristic
    root via Horner over e_1..e_n) exists only to justify λ. But Half B
    (‖Mv − λv‖ ≤ τ per-coordinate) already forces λ to behave like an
    eigenvalue whenever M is Hermitian — and term 3's projector structure
    plus test 8 (non-Hermitian ρ rejected) keeps everything in the Hermitian
    world.

    So Section 4 is Half B only: given M, v, λ, verify that Mv = λv within
    τ per coordinate. That is the eigenpair. The circuit does not compute
    roots; it verifies the equation.

WHAT THIS PROVES
    "Here is a witness v and a λ such that Mv = λv within τ." That is the
    eigenpair. The residual is the proof.

THE ALIASING WARNING (Khayyam)
    p(λ) = 0 proves λ is an eigenvalue. It does NOT prove your v. An impostor
    witness can ride a correct λ. You need BOTH halves — the characteristic
    root AND the per-coordinate eigenpair residual. Half A is dropped because
    Half B already forces λ; but the per-coordinate check is what catches the
    impostor v.

THE COST
    d² complex mults for Mv, d complex mults for λv, d subtractions, d
    magnitude checks. At d = 4 that is 16 + 4 + 4 + 4 = 28 complex ops, or
    ~112 real mults. The doc says ~144 mult gates; the difference is the
    magnitude check (two real mults per component).
"""
from __future__ import annotations

import math
from typing import List, Sequence, Tuple

Complex = complex
Matrix = List[List[Complex]]
Vector = List[Complex]


def matvec(M: Matrix, v: Vector) -> Vector:
    """Complex matrix-vector multiply. The cost is d² complex mults."""
    d = len(M)
    if len(v) != d:
        raise ValueError(f"v must have {d} components, got {len(v)}")
    out: Vector = []
    for i in range(d):
        acc = complex(0.0, 0.0)
        for j in range(d):
            acc += M[i][j] * v[j]
        out.append(acc)
    return out


def eigenpair_residual(M: Matrix, v: Vector, lam: Complex) -> Vector:
    """The residual vector Mv − λv, one component per row.

    This is the thing the circuit checks. Each component must be ≤ τ in
    magnitude. If any is larger, the witness is not an eigenpair.
    """
    Mv = matvec(M, v)
    return [Mv[i] - lam * v[i] for i in range(len(v))]


def eigenpair_residual_norm(M: Matrix, v: Vector, lam: Complex) -> float:
    """The max component magnitude of the residual.

    The circuit checks per-coordinate, so the max is the right summary: if
    the max is ≤ τ, every component is.
    """
    r = eigenpair_residual(M, v, lam)
    return max(abs(z) for z in r) if r else 0.0


def is_eigenpair(M: Matrix, v: Vector, lam: Complex, tau: float) -> bool:
    """True when Mv = λv within τ per coordinate.

    This is the circuit's check. It does not compute roots; it verifies the
    equation the witness claims.
    """
    return eigenpair_residual_norm(M, v, lam) <= tau


def eigenpair_residual_real(M: Matrix, v: Vector, lam: Complex
                            ) -> List[Tuple[float, float]]:
    """The residual as (re, im) pairs, for the Rust differential."""
    r = eigenpair_residual(M, v, lam)
    return [(z.real, z.imag) for z in r]


if __name__ == "__main__":
    d = 4
    # A diagonal matrix with eigenvalues 1, 2, 3, 4.
    M: Matrix = [[complex(float(i + 1), 0.0) if i == j else complex(0.0, 0.0)
                  for j in range(d)] for i in range(d)]

    # The eigenvector for λ = 3 is e_3 (the third basis vector).
    v: Vector = [complex(0.0, 0.0)] * d
    v[2] = complex(1.0, 0.0)
    lam = complex(3.0, 0.0)

    r = eigenpair_residual(M, v, lam)
    print(f"eigenpair (λ=3, v=e_3):")
    print(f"  residual: {[f'{z.real:.2e}' for z in r]}")
    print(f"  max: {eigenpair_residual_norm(M, v, lam):.2e}")
    print(f"  is eigenpair (τ=1e-9): {is_eigenpair(M, v, lam, 1e-9)}")

    # A wrong λ: 3.5 instead of 3.
    lam_wrong = complex(3.5, 0.0)
    print(f"\nwrong λ=3.5:")
    print(f"  max residual: {eigenpair_residual_norm(M, v, lam_wrong):.2e}")
    print(f"  is eigenpair (τ=1e-9): {is_eigenpair(M, v, lam_wrong, 1e-9)}")

    # A wrong v: e_2 instead of e_3.
    v_wrong: Vector = [complex(0.0, 0.0)] * d
    v_wrong[1] = complex(1.0, 0.0)
    print(f"\nwrong v=e_2, λ=3:")
    print(f"  max residual: {eigenpair_residual_norm(M, v_wrong, lam):.2e}")
    print(f"  is eigenpair (τ=1e-9): {is_eigenpair(M, v_wrong, lam, 1e-9)}")
