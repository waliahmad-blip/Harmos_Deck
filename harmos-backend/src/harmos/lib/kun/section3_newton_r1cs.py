"""KUN Section 3 — R1CS for Newton's identities.

    k * e_k = sum_{i=1..k} (-1)^(i-1) * e_{k-i} * p_i,   e_0 = 1

The al-Karaji trade: linear accumulation, not a determinant. The only
multiplications are the products e_{k-i} * p_i for i < k; the i = k term is
e_0 * p_k = p_k and costs nothing.

    multiplications = sum_{k=1..d} (k-1) = d(d-1)/2
    linear          = d

At d=7: 21 multiplication constraints, 7 linear. At d=9: 36 — the figure
§82.3 records for the Newton section. Leverrier-Faddeev costs d^4 = 2401 at
d=7 for the same information.

Aliasing warning (Khayyam, §82.3): p(lambda) = 0 proves lambda is an
eigenvalue. It does NOT prove the eigenvector. Section 4 carries that half.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


from harmos.lib.kun.r1cs_types import MulConstraint  # noqa: F401 — re-export (§104)


from harmos.lib.kun.r1cs_types import LinearConstraint  # noqa: F401 — re-export (§104)


def _check_dim(d: int) -> None:
    if d < 1:
        raise ValueError(f"d must be >= 1; got {d}")


def _sign(i: int) -> float:
    """(-1)^(i-1): +1 for odd i, -1 for even i."""
    return 1.0 if (i - 1) % 2 == 0 else -1.0


def build_newton_r1cs(d: int) -> tuple[list[MulConstraint], list[LinearConstraint]]:
    """Build the R1CS for Newton's identities at dimension d."""
    _check_dim(d)

    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []

    for k in range(1, d + 1):
        terms: list[tuple[str, float]] = []
        for i in range(1, k):
            t = f"t_{k}_{i}"
            muls.append(MulConstraint(t, f"e_{k - i}", f"p_{i}"))
            terms.append((t, -_sign(i)))
        terms.append((f"p_{k}", -_sign(k)))
        terms.append((f"e_{k}", float(k)))
        linears.append(LinearConstraint(tuple(terms), 0.0))

    return muls, linears


def elementary_from_power_sums(p: Sequence[float]) -> list[float]:
    """Derive e_1..e_d from p_1..p_d by Newton's identities."""
    d = len(p)
    if d == 0:
        raise ValueError("p must be non-empty")
    e = [0.0] * (d + 1)
    e[0] = 1.0
    for k in range(1, d + 1):
        s = 0.0
        for i in range(1, k + 1):
            s += _sign(i) * e[k - i] * float(p[i - 1])
        e[k] = s / float(k)
    return e[1:]


def elementary_from_eigenvalues(lam: Sequence[float]) -> list[float]:
    """Direct expansion of prod_i (x - lambda_i); the independent check."""
    d = len(lam)
    if d == 0:
        raise ValueError("lam must be non-empty")
    coeffs = [1.0]
    for x in lam:
        nxt = [0.0] * (len(coeffs) + 1)
        for j, c in enumerate(coeffs):
            nxt[j] += c
            nxt[j + 1] -= c * float(x)
        coeffs = nxt
    return [((-1) ** k) * c for k, c in enumerate(coeffs[1:], start=1)]


def power_sums_from_eigenvalues(lam: Sequence[float]) -> list[float]:
    """p_k = sum_i lambda_i^k."""
    d = len(lam)
    if d == 0:
        raise ValueError("lam must be non-empty")
    return [sum(float(x) ** k for x in lam) for k in range(1, d + 1)]


def char_poly_coeffs(e: Sequence[float]) -> list[float]:
    """Characteristic polynomial coefficients in ascending order.

    char poly = x^d - e_1 x^(d-1) + e_2 x^(d-2) - ... + (-1)^d e_d.
    Returns [c_0, c_1, ..., c_d] where c_k is the coefficient of x^k.
    """
    d = len(e)
    out = [0.0] * (d + 1)
    out[d] = 1.0
    for k in range(1, d + 1):
        out[d - k] = ((-1) ** k) * float(e[k - 1])
    return out


def witness_assignment(
    p: Sequence[float], e: Sequence[float] | None = None
) -> dict[str, float]:
    """Produce the full variable assignment for the R1CS."""
    d = len(p)
    if d == 0:
        raise ValueError("p must be non-empty")
    if e is None:
        e = elementary_from_power_sums(p)
    if len(e) != d:
        raise ValueError(f"e length {len(e)} does not match d={d}")

    w: dict[str, float] = {}
    for i in range(d):
        w[f"p_{i + 1}"] = float(p[i])
        w[f"e_{i + 1}"] = float(e[i])
    for k in range(1, d + 1):
        for i in range(1, k):
            w[f"t_{k}_{i}"] = w[f"e_{k - i}"] * w[f"p_{i}"]
    return w


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def verify_witness(
    p: Sequence[float],
    e: Sequence[float],
    assignment: dict[str, float],
    tol: float = 1e-9,
) -> bool:
    """Check every constraint holds on the given assignment."""
    muls, linears = build_newton_r1cs(len(p))
    import math

    try:
        if not math.isfinite(tol) or tol < 0 or len(e) != len(p):
            return False

        for i in range(len(p)):
            expected_p = float(p[i])
            expected_e = float(e[i])
            actual_p = assignment.get(f"p_{i + 1}")
            actual_e = assignment.get(f"e_{i + 1}")
            if (
                actual_p is None
                or actual_e is None
                or not math.isfinite(expected_p)
                or not math.isfinite(expected_e)
                or not math.isfinite(actual_p)
                or not math.isfinite(actual_e)
                or actual_p != expected_p
                or actual_e != expected_e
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
    return True


def constraint_counts(d: int) -> tuple[int, int]:
    """Return (multiplication constraints, linear constraints)."""
    muls, linears = build_newton_r1cs(d)
    return len(muls), len(linears)


def leverrier_faddeev_cost(d: int) -> int:
    """The d^4 cost Newton's identities replace, for the record."""
    _check_dim(d)
    return d * d * d * d
