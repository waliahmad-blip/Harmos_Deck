"""KUN — biorthogonality R1CS (Appendix B §8, test 3 of the twelve).

The KUN operator is non-Hermitian. A bare residual check admits spurious
near-solutions: a witness pair (phi, psi) with <phi|psi> = 1 + epsilon
satisfies <phi|K|psi> = E_res <phi|psi> for a slightly wrong E_res, and the
error hides inside epsilon. The constraint instead demands exact
biorthogonality:

    <phi|psi> = 1                    (equality, not a nonzero check)
    <phi|K|psi> = E_res              (since <phi|psi> = 1)

assert_satisfied fails if <phi|psi> != 1 — precisely test 3 of the twelve.

Constraint accounting. One complex multiplication is four real
multiplications. conj(phi_m) * psi_m = phi_re*psi_re + phi_im*psi_im is two
real multiplications per component.

    <phi|psi>            : 4d mult,  2 linear (re = 1, im = 0)
    (K psi)_i            : 4d^2 mult, 2d linear (component assembly)
    <phi|K psi>          : 4d mult,  0 linear
    eigenvalue equation  : 0 mult,   2 linear (re = E_res_re, im = E_res_im)

    total: 4d^2 + 8d mult, 2d + 8 linear

At d=7: 252 mult, 22 linear. At d=4: 96 mult, 16 linear.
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


def build_biorthogonality_r1cs(
    d: int,
) -> tuple[list[MulConstraint], list[LinearConstraint]]:
    """Build the biorthogonality R1CS at dimension d."""
    _check_dim(d)

    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []

    # <phi|psi> = sum conj(phi_m) psi_m
    #   Re = phi_re*psi_re + phi_im*psi_im
    #   Im = phi_re*psi_im - phi_im*psi_re
    norm_re_terms: list[tuple[str, float]] = []
    norm_im_terms: list[tuple[str, float]] = []
    for m in range(d):
        t1 = f"t_ip_{m}_1"
        t2 = f"t_ip_{m}_2"
        t3 = f"t_ip_{m}_3"
        t4 = f"t_ip_{m}_4"
        muls.append(MulConstraint(t1, f"phi_{m}_re", f"psi_{m}_re"))
        muls.append(MulConstraint(t2, f"phi_{m}_im", f"psi_{m}_im"))
        muls.append(MulConstraint(t3, f"phi_{m}_re", f"psi_{m}_im"))
        muls.append(MulConstraint(t4, f"phi_{m}_im", f"psi_{m}_re"))
        norm_re_terms.append((t1, 1.0))
        norm_re_terms.append((t2, 1.0))
        norm_im_terms.append((t3, 1.0))
        norm_im_terms.append((t4, -1.0))
    norm_re_terms.append(("ip_re", -1.0))
    norm_im_terms.append(("ip_im", -1.0))
    linears.append(LinearConstraint(tuple(norm_re_terms), 0.0))
    linears.append(LinearConstraint(tuple(norm_im_terms), 0.0))
    linears.append(LinearConstraint((("ip_re", 1.0),), 1.0))
    linears.append(LinearConstraint((("ip_im", 1.0),), 0.0))

    # (K psi)_i = sum_m K_im psi_m
    for i in range(d):
        re_terms: list[tuple[str, float]] = []
        im_terms: list[tuple[str, float]] = []
        for m in range(d):
            a_re = f"k_{i}_{m}_re"
            a_im = f"k_{i}_{m}_im"
            b_re = f"psi_{m}_re"
            b_im = f"psi_{m}_im"
            t1 = f"t_kp_{i}_{m}_1"
            t2 = f"t_kp_{i}_{m}_2"
            t3 = f"t_kp_{i}_{m}_3"
            t4 = f"t_kp_{i}_{m}_4"
            muls.append(MulConstraint(t1, a_re, b_re))
            muls.append(MulConstraint(t2, a_im, b_im))
            muls.append(MulConstraint(t3, a_re, b_im))
            muls.append(MulConstraint(t4, a_im, b_re))
            re_terms.append((t1, 1.0))
            re_terms.append((t2, -1.0))
            im_terms.append((t3, 1.0))
            im_terms.append((t4, 1.0))
        re_terms.append((f"kp_{i}_re", -1.0))
        im_terms.append((f"kp_{i}_im", -1.0))
        linears.append(LinearConstraint(tuple(re_terms), 0.0))
        linears.append(LinearConstraint(tuple(im_terms), 0.0))

    # <phi|K psi> = sum_i conj(phi_i) (K psi)_i
    #   Re(conj(phi)*kp) = phi_re*kp_re + phi_im*kp_im
    #   Im(conj(phi)*kp) = phi_re*kp_im - phi_im*kp_re
    br_re_terms: list[tuple[str, float]] = []
    br_im_terms: list[tuple[str, float]] = []
    for i in range(d):
        t1 = f"t_br_{i}_1"
        t2 = f"t_br_{i}_2"
        t3 = f"t_br_{i}_3"
        t4 = f"t_br_{i}_4"
        muls.append(MulConstraint(t1, f"phi_{i}_re", f"kp_{i}_re"))
        muls.append(MulConstraint(t2, f"phi_{i}_im", f"kp_{i}_im"))
        muls.append(MulConstraint(t3, f"phi_{i}_re", f"kp_{i}_im"))
        muls.append(MulConstraint(t4, f"phi_{i}_im", f"kp_{i}_re"))
        br_re_terms.append((t1, 1.0))
        br_re_terms.append((t2, 1.0))
        br_im_terms.append((t3, 1.0))
        br_im_terms.append((t4, -1.0))
    br_re_terms.append(("braket_re", -1.0))
    br_im_terms.append(("braket_im", -1.0))
    linears.append(LinearConstraint(tuple(br_re_terms), 0.0))
    linears.append(LinearConstraint(tuple(br_im_terms), 0.0))

    # <phi|K psi> = E_res  (valid because <phi|psi> = 1 is enforced above)
    linears.append(
        LinearConstraint((("braket_re", 1.0), ("eres_re", -1.0)), 0.0)
    )
    linears.append(
        LinearConstraint((("braket_im", 1.0), ("eres_im", -1.0)), 0.0)
    )

    return muls, linears


def witness_assignment(
    k: Matrix, phi: Sequence[complex], psi: Sequence[complex], eres: complex
) -> dict[str, float]:
    """Produce the full variable assignment for the R1CS."""
    d = _check_square(k, "k")
    if len(phi) != d:
        raise ValueError(f"phi length {len(phi)} does not match d={d}")
    if len(psi) != d:
        raise ValueError(f"psi length {len(psi)} does not match d={d}")

    w: dict[str, float] = {}
    for i in range(d):
        for j in range(d):
            w[f"k_{i}_{j}_re"] = k[i][j].real
            w[f"k_{i}_{j}_im"] = k[i][j].imag
    for m in range(d):
        w[f"phi_{m}_re"] = phi[m].real
        w[f"phi_{m}_im"] = phi[m].imag
        w[f"psi_{m}_re"] = psi[m].real
        w[f"psi_{m}_im"] = psi[m].imag
    w["eres_re"] = eres.real
    w["eres_im"] = eres.imag

    for m in range(d):
        w[f"t_ip_{m}_1"] = phi[m].real * psi[m].real
        w[f"t_ip_{m}_2"] = phi[m].imag * psi[m].imag
        w[f"t_ip_{m}_3"] = phi[m].real * psi[m].imag
        w[f"t_ip_{m}_4"] = phi[m].imag * psi[m].real

    ip = sum(phi[m].conjugate() * psi[m] for m in range(d))
    w["ip_re"] = ip.real
    w["ip_im"] = ip.imag

    for i in range(d):
        for m in range(d):
            a = k[i][m]
            b = psi[m]
            w[f"t_kp_{i}_{m}_1"] = a.real * b.real
            w[f"t_kp_{i}_{m}_2"] = a.imag * b.imag
            w[f"t_kp_{i}_{m}_3"] = a.real * b.imag
            w[f"t_kp_{i}_{m}_4"] = a.imag * b.real
    kp = [
        sum(k[i][m] * psi[m] for m in range(d))
        for i in range(d)
    ]
    for i in range(d):
        w[f"kp_{i}_re"] = kp[i].real
        w[f"kp_{i}_im"] = kp[i].imag

    for i in range(d):
        w[f"t_br_{i}_1"] = phi[i].real * kp[i].real
        w[f"t_br_{i}_2"] = phi[i].imag * kp[i].imag
        w[f"t_br_{i}_3"] = phi[i].real * kp[i].imag
        w[f"t_br_{i}_4"] = phi[i].imag * kp[i].real
    braket = sum(phi[i].conjugate() * kp[i] for i in range(d))
    w["braket_re"] = braket.real
    w["braket_im"] = braket.imag

    return w


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def verify_witness(
    k: Matrix,
    phi: Sequence[complex],
    psi: Sequence[complex],
    eres: complex,
    assignment: dict[str, float],
    tol: float = 1e-9,
) -> bool:
    """Check every constraint on the assignment.

    The normalization equalities (<phi|psi> = 1 exactly) are part of the
    linear set, so a witness with <phi|psi> = 1 + epsilon fails here —
    test 3 of the twelve.
    """
    d = len(k)
    muls, linears = build_biorthogonality_r1cs(d)
    for c in muls:
        if c.out not in assignment:
            continue
        if not _close(assignment[c.out], assignment[c.a] * assignment[c.b], tol):
            return False
    for c in linears:
        total = 0.0
        for var, coef in c.terms:
            if var not in assignment:
                return False
            total += coef * assignment[var]
        if not _close(total, c.constant, tol):
            return False
    return True


def inner_product(
    phi: Sequence[complex], psi: Sequence[complex]
) -> complex:
    """<phi|psi> = sum conj(phi_m) psi_m."""
    if len(phi) != len(psi):
        raise ValueError("phi and psi lengths differ")
    return sum(phi[m].conjugate() * psi[m] for m in range(len(phi)))


def braket_residual(
    k: Matrix, phi: Sequence[complex], psi: Sequence[complex]
) -> complex:
    """<phi|K|psi>."""
    d = len(k)
    if len(phi) != d or len(psi) != d:
        raise ValueError("dimension mismatch")
    kp = [sum(k[i][m] * psi[m] for m in range(d)) for i in range(d)]
    return sum(phi[i].conjugate() * kp[i] for i in range(d))


def constraint_counts(d: int) -> tuple[int, int]:
    """Return (multiplication constraints, linear constraints)."""
    muls, linears = build_biorthogonality_r1cs(d)
    return len(muls), len(linears)
