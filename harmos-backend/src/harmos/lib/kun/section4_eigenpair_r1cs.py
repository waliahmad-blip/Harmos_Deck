"""KUN Section 4 — R1CS for the eigenpair residual (Half B only).

Advisor change #4: Half A (the characteristic root via Horner) is dropped.
Section 2's spectral verify already forces lambda to behave like an eigenvalue
whenever M is Hermitian. What remains is the residual check:

    r_ij = sum_m M_im v_mj - lambda_j v_ij
    ||r_j||^1^ = sum_i |r_ij|^2^ <= tau^2

The slack variable carries the gap: sum_i |r_ij|^1^ + slack_j = tau^2. The
non-negativity of slack_j is the range check Section 5 owns; this module
reports how many the caller must add.

    multiplications = 4 d^3 (M v) + 2 d^2 (lambda v) + 2 d^2 (|r|^1^)
                    = 4 d^3 + 4 d^2
    linear          = 2 d^2 (residual) + d^2 (squares) + d (per-column total)
                    = 3 d^2 + d
    range checks    = d

At d=7: 1568 multiplication constraints, 154 linear, 7 range checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

Matrix = Sequence[Sequence[complex]]


from harmos.lib.kun.r1cs_types import MulConstraint  # noqa: F401 — re-export (§104)


from harmos.lib.kun.r1cs_types import LinearConstraint  # noqa: F401 — re-export (§104)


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


def build_eigenpair_r1cs(d: int) -> tuple[list[MulConstraint], list[LinearConstraint]]:
    """Build the R1CS for the eigenpair residual at dimension d."""
    _check_dim(d)

    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []

    for j in range(d):
        for i in range(d):
            re_terms: list[tuple[str, float]] = []
            im_terms: list[tuple[str, float]] = []
            for m in range(d):
                a_re = f"m_{i}_{m}_re"
                a_im = f"m_{i}_{m}_im"
                b_re = f"v_{m}_{j}_re"
                b_im = f"v_{m}_{j}_im"
                t1 = f"t_mv_{i}_{j}_{m}_1"
                t2 = f"t_mv_{i}_{j}_{m}_2"
                t3 = f"t_mv_{i}_{j}_{m}_3"
                t4 = f"t_mv_{i}_{j}_{m}_4"
                muls.append(MulConstraint(t1, a_re, b_re))
                muls.append(MulConstraint(t2, a_im, b_im))
                muls.append(MulConstraint(t3, a_re, b_im))
                muls.append(MulConstraint(t4, a_im, b_re))
                re_terms.append((t1, 1.0))
                re_terms.append((t2, -1.0))
                im_terms.append((t3, 1.0))
                im_terms.append((t4, 1.0))
            t_lam_re = f"t_lam_{i}_{j}_re"
            t_lam_im = f"t_lam_{i}_{j}_im"
            muls.append(MulConstraint(t_lam_re, f"lam_{j}", f"v_{i}_{j}_re"))
            muls.append(MulConstraint(t_lam_im, f"lam_{j}", f"v_{i}_{j}_im"))
            re_terms.append((t_lam_re, -1.0))
            im_terms.append((t_lam_im, -1.0))
            re_terms.append((f"r_{i}_{j}_re", -1.0))
            im_terms.append((f"r_{i}_{j}_im", -1.0))
            linears.append(LinearConstraint(tuple(re_terms), 0.0))
            linears.append(LinearConstraint(tuple(im_terms), 0.0))

    for j in range(d):
        for i in range(d):
            t_re = f"sq_{i}_{j}_re"
            t_im = f"sq_{i}_{j}_im"
            muls.append(MulConstraint(t_re, f"r_{i}_{j}_re", f"r_{i}_{j}_re"))
            muls.append(MulConstraint(t_im, f"r_{i}_{j}_im", f"r_{i}_{j}_im"))
            linears.append(
                LinearConstraint(
                    ((t_re, 1.0), (t_im, 1.0), (f"sq_{i}_{j}", -1.0)), 0.0
                )
            )

    for j in range(d):
        terms: list[tuple[str, float]] = [
            (f"sq_{i}_{j}", 1.0) for i in range(d)
        ]
        terms.append((f"slack_{j}", 1.0))
        terms.append(("tau_sq", -1.0))
        linears.append(LinearConstraint(tuple(terms), 0.0))

    return muls, linears


def witness_assignment(
    m: Matrix, v: Matrix, lam: Sequence[float], tau_sq: float
) -> dict[str, float]:
    """Produce the full variable assignment for the R1CS."""
    d = _check_square(m, "m")
    dv = _check_square(v, "v")
    if dv != d:
        raise ValueError(f"v dimension {dv} does not match m dimension {d}")
    if len(lam) != d:
        raise ValueError(f"lam length {len(lam)} does not match d={d}")
    if tau_sq < 0.0:
        raise ValueError(f"tau_sq must be >= 0; got {tau_sq}")

    w: dict[str, float] = {}
    for i in range(d):
        for j in range(d):
            w[f"m_{i}_{j}_re"] = m[i][j].real
            w[f"m_{i}_{j}_im"] = m[i][j].imag
            w[f"v_{i}_{j}_re"] = v[i][j].real
            w[f"v_{i}_{j}_im"] = v[i][j].imag
    for j in range(d):
        w[f"lam_{j}"] = float(lam[j])
    w["tau_sq"] = float(tau_sq)

    for j in range(d):
        for i in range(d):
            for mm in range(d):
                a = m[i][mm]
                b = v[mm][j]
                w[f"t_mv_{i}_{j}_{mm}_1"] = a.real * b.real
                w[f"t_mv_{i}_{j}_{mm}_2"] = a.imag * b.imag
                w[f"t_mv_{i}_{j}_{mm}_3"] = a.real * b.imag
                w[f"t_mv_{i}_{j}_{mm}_4"] = a.imag * b.real
            w[f"t_lam_{i}_{j}_re"] = float(lam[j]) * v[i][j].real
            w[f"t_lam_{i}_{j}_im"] = float(lam[j]) * v[i][j].imag
            r_re = 0.0
            r_im = 0.0
            for mm in range(d):
                a = m[i][mm]
                b = v[mm][j]
                r_re += a.real * b.real - a.imag * b.imag
                r_im += a.real * b.imag + a.imag * b.real
            r_re -= float(lam[j]) * v[i][j].real
            r_im -= float(lam[j]) * v[i][j].imag
            w[f"r_{i}_{j}_re"] = r_re
            w[f"r_{i}_{j}_im"] = r_im
            w[f"sq_{i}_{j}_re"] = r_re * r_re
            w[f"sq_{i}_{j}_im"] = r_im * r_im
            w[f"sq_{i}_{j}"] = r_re * r_re + r_im * r_im

    for j in range(d):
        total = sum(w[f"sq_{i}_{j}"] for i in range(d))
        w[f"slack_{j}"] = float(tau_sq) - total

    return w


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def verify_witness(
    m: Matrix,
    v: Matrix,
    lam: Sequence[float],
    tau_sq: float,
    assignment: dict[str, float],
    tol: float = 1e-9,
) -> bool:
    """Check every constraint and every range check on the assignment."""
    d = len(m)
    muls, linears = build_eigenpair_r1cs(d)
    import math

    try:
        if (
            not math.isfinite(tol)
            or tol < 0
            or not math.isfinite(tau_sq)
            or tau_sq < 0
            or len(v) != d
            or len(lam) != d
            or any(len(row) != d for row in m)
            or any(len(row) != d for row in v)
        ):
            return False

        def bound(name, expected):
            actual = assignment.get(name)
            return (
                actual is not None
                and math.isfinite(expected)
                and math.isfinite(actual)
                and actual == expected
            )

        if not bound("tau_sq", tau_sq):
            return False
        for i in range(d):
            if not bound(f"lam_{i}", lam[i]):
                return False
            for j in range(d):
                if (
                    not bound(f"m_{i}_{j}_re", m[i][j].real)
                    or not bound(f"m_{i}_{j}_im", m[i][j].imag)
                    or not bound(f"v_{i}_{j}_re", v[i][j].real)
                    or not bound(f"v_{i}_{j}_im", v[i][j].imag)
                ):
                    return False
    except (AttributeError, TypeError, ValueError, OverflowError):
        return False

    for c in muls:
        if not _close(assignment[c.out], assignment[c.a] * assignment[c.b], tol):
            return False
    for c in linears:
        total = sum(coef * assignment[var] for var, coef in c.terms)
        if not _close(total, c.constant, tol):
            return False
    for j in range(d):
        if assignment[f"slack_{j}"] < -tol:
            return False
    return True


def residuals(m: Matrix, v: Matrix, lam: Sequence[float]) -> list[float]:
    """Return ||r_j||^1^ for each column j."""
    d = _check_square(m, "m")
    dv = _check_square(v, "v")
    if dv != d:
        raise ValueError(f"v dimension {dv} does not match m dimension {d}")
    if len(lam) != d:
        raise ValueError(f"lam length {len(lam)} does not match d={d}")

    out: list[float] = []
    for j in range(d):
        s = 0.0
        for i in range(d):
            r = sum(m[i][mm] * v[mm][j] for mm in range(d))
            r -= complex(float(lam[j]), 0.0) * v[i][j]
            s += abs(r) ** 2
        out.append(s)
    return out


def constraint_counts(d: int) -> tuple[int, int]:
    """Return (multiplication constraints, linear constraints)."""
    muls, linears = build_eigenpair_r1cs(d)
    return len(muls), len(linears)


def complex_mul_count(d: int) -> int:
    """Number of complex multiplications the circuit performs (M v only)."""
    _check_dim(d)
    return d * d * d


def range_check_count(d: int) -> int:
    """Number of non-negativity range checks Section 5 must add for slack."""
    _check_dim(d)
    return d
