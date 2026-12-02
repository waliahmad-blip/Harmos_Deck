"""KUN Section 2 — R1CS for the verified spectral decomposition.

The prover computes the eigendecomposition of rho off-circuit. The circuit
verifies it:

    rho U = U Lambda
    U^dag U = I
    lambda_i >= 0
    sum_i lambda_i = 1

rho U is d^3 complex multiplications; U Lambda is d^2 real-scalar
multiplications (two real multiplications each, since lambda is real); U^dag U
is d^3 complex multiplications. One complex multiplication is four real
multiplications, hence four R1CS multiplication constraints.

    multiplications = 4 d^3 + 2 d^2 + 4 d^3 = 8 d^3 + 2 d^2
    linear          = 2 d^2 + 2 d^2 + 1 = 4 d^2 + 1

At d=7: 2842 multiplication constraints, 197 linear constraints, and
2 d^3 = 686 complex multiplications.

Non-negativity of lambda is a range check, owned by Section 5. This module
reports how many range checks the caller must add; it does not build them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

Matrix = Sequence[Sequence[complex]]


@dataclass(frozen=True)
class MulConstraint:
    """One R1CS multiplication: out == a * b."""

    out: str
    a: str
    b: str


@dataclass(frozen=True)
class LinearConstraint:
    """One R1CS linear relation: sum(coeff * var) == constant."""

    terms: tuple[tuple[str, float], ...]
    constant: float


def _check_dim(d: int) -> None:
    if d < 1:
        raise ValueError(f"d must be >= 1; got {d}")


def _check_square(m: Matrix, name: str) -> int:
    d = len(m)
    if d == 0:
        raise ValueError(f"{name} must be non-empty")
    for row in m:
        if len(row) != d:
            raise ValueError(
                f"{name} must be square; got {len(row)} columns for d={d}"
            )
    return d


def build_spectral_r1cs(d: int) -> tuple[list[MulConstraint], list[LinearConstraint]]:
    """Build the R1CS for the verified spectral decomposition at dimension d."""
    _check_dim(d)

    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []

    for i in range(d):
        for j in range(d):
            re_terms: list[tuple[str, float]] = []
            im_terms: list[tuple[str, float]] = []
            for m in range(d):
                a_re = f"rho_{i}_{m}_re"
                a_im = f"rho_{i}_{m}_im"
                b_re = f"u_{m}_{j}_re"
                b_im = f"u_{m}_{j}_im"
                t1 = f"t_ru_{i}_{j}_{m}_1"
                t2 = f"t_ru_{i}_{j}_{m}_2"
                t3 = f"t_ru_{i}_{j}_{m}_3"
                t4 = f"t_ru_{i}_{j}_{m}_4"
                muls.append(MulConstraint(t1, a_re, b_re))
                muls.append(MulConstraint(t2, a_im, b_im))
                muls.append(MulConstraint(t3, a_re, b_im))
                muls.append(MulConstraint(t4, a_im, b_re))
                re_terms.append((t1, 1.0))
                re_terms.append((t2, -1.0))
                im_terms.append((t3, 1.0))
                im_terms.append((t4, 1.0))
            t_ul_re = f"t_ul_{i}_{j}_re"
            t_ul_im = f"t_ul_{i}_{j}_im"
            muls.append(MulConstraint(t_ul_re, f"lam_{j}", f"u_{i}_{j}_re"))
            muls.append(MulConstraint(t_ul_im, f"lam_{j}", f"u_{i}_{j}_im"))
            re_terms.append((t_ul_re, -1.0))
            im_terms.append((t_ul_im, -1.0))
            linears.append(LinearConstraint(tuple(re_terms), 0.0))
            linears.append(LinearConstraint(tuple(im_terms), 0.0))

    for i in range(d):
        for j in range(d):
            re_terms = []
            im_terms = []
            for m in range(d):
                a_re = f"u_{m}_{i}_re"
                a_im = f"u_{m}_{i}_im"
                b_re = f"u_{m}_{j}_re"
                b_im = f"u_{m}_{j}_im"
                t1 = f"t_uu_{i}_{j}_{m}_1"
                t2 = f"t_uu_{i}_{j}_{m}_2"
                t3 = f"t_uu_{i}_{j}_{m}_3"
                t4 = f"t_uu_{i}_{j}_{m}_4"
                muls.append(MulConstraint(t1, a_re, b_re))
                muls.append(MulConstraint(t2, a_im, b_im))
                muls.append(MulConstraint(t3, a_re, b_im))
                muls.append(MulConstraint(t4, a_im, b_re))
                re_terms.append((t1, 1.0))
                re_terms.append((t2, 1.0))
                im_terms.append((t3, 1.0))
                im_terms.append((t4, -1.0))
            linears.append(
                LinearConstraint(tuple(re_terms), 1.0 if i == j else 0.0)
            )
            linears.append(LinearConstraint(tuple(im_terms), 0.0))

    linears.append(
        LinearConstraint(tuple((f"lam_{i}", 1.0) for i in range(d)), 1.0)
    )

    return muls, linears


def witness_assignment(
    rho: Matrix, u: Matrix, lam: Sequence[float]
) -> dict[str, float]:
    """Produce the full variable assignment for the R1CS."""
    d = _check_square(rho, "rho")
    du = _check_square(u, "u")
    if du != d:
        raise ValueError(f"u dimension {du} does not match rho dimension {d}")
    if len(lam) != d:
        raise ValueError(f"lam length {len(lam)} does not match d={d}")

    w: dict[str, float] = {}
    for i in range(d):
        for j in range(d):
            w[f"rho_{i}_{j}_re"] = rho[i][j].real
            w[f"rho_{i}_{j}_im"] = rho[i][j].imag
            w[f"u_{i}_{j}_re"] = u[i][j].real
            w[f"u_{i}_{j}_im"] = u[i][j].imag
    for i in range(d):
        w[f"lam_{i}"] = float(lam[i])

    for i in range(d):
        for j in range(d):
            for m in range(d):
                a = rho[i][m]
                b = u[m][j]
                w[f"t_ru_{i}_{j}_{m}_1"] = a.real * b.real
                w[f"t_ru_{i}_{j}_{m}_2"] = a.imag * b.imag
                w[f"t_ru_{i}_{j}_{m}_3"] = a.real * b.imag
                w[f"t_ru_{i}_{j}_{m}_4"] = a.imag * b.real
            w[f"t_ul_{i}_{j}_re"] = float(lam[j]) * u[i][j].real
            w[f"t_ul_{i}_{j}_im"] = float(lam[j]) * u[i][j].imag

    for i in range(d):
        for j in range(d):
            for m in range(d):
                a_re = u[m][i].real
                a_im = u[m][i].imag
                b_re = u[m][j].real
                b_im = u[m][j].imag
                w[f"t_uu_{i}_{j}_{m}_1"] = a_re * b_re
                w[f"t_uu_{i}_{j}_{m}_2"] = a_im * b_im
                w[f"t_uu_{i}_{j}_{m}_3"] = a_re * b_im
                w[f"t_uu_{i}_{j}_{m}_4"] = a_im * b_re

    return w


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def verify_witness(
    rho: Matrix,
    u: Matrix,
    lam: Sequence[float],
    assignment: dict[str, float],
    tol: float = 1e-9,
) -> bool:
    """Check every constraint holds on the given assignment."""
    muls, linears = build_spectral_r1cs(len(rho))
    for c in muls:
        if not _close(assignment[c.out], assignment[c.a] * assignment[c.b], tol):
            return False
    for c in linears:
        total = sum(coef * assignment[var] for var, coef in c.terms)
        if not _close(total, c.constant, tol):
            return False
    return True


def residuals(
    rho: Matrix, u: Matrix, lam: Sequence[float]
) -> tuple[float, float, float]:
    """Return (max |rho U - U Lambda|, max |U^dag U - I|, |sum lam - 1|)."""
    d = _check_square(rho, "rho")
    du = _check_square(u, "u")
    if du != d:
        raise ValueError(f"u dimension {du} does not match rho dimension {d}")
    if len(lam) != d:
        raise ValueError(f"lam length {len(lam)} does not match d={d}")

    max_ru = 0.0
    for i in range(d):
        for j in range(d):
            lhs = sum(rho[i][m] * u[m][j] for m in range(d))
            rhs = complex(float(lam[j]), 0.0) * u[i][j]
            max_ru = max(max_ru, abs(lhs - rhs))

    max_uu = 0.0
    for i in range(d):
        for j in range(d):
            val = sum(u[m][i].conjugate() * u[m][j] for m in range(d))
            target = 1.0 if i == j else 0.0
            max_uu = max(max_uu, abs(val - target))

    sum_dev = abs(sum(float(x) for x in lam) - 1.0)
    return max_ru, max_uu, sum_dev


def constraint_counts(d: int) -> tuple[int, int]:
    """Return (multiplication constraints, linear constraints)."""
    muls, linears = build_spectral_r1cs(d)
    return len(muls), len(linears)


def complex_mul_count(d: int) -> int:
    """Number of complex multiplications the circuit performs."""
    _check_dim(d)
    return 2 * d * d * d


def range_check_count(d: int) -> int:
    """Number of non-negativity range checks Section 5 must add for lambda."""
    _check_dim(d)
    return d
