"""KUN Section 2 — R1CS for the power sums p_k = Tr(rho^k).

The purity term (term 5) is hbar*w_rho*Tr(rho^2). The entropy term (term 6)
needs the full spectrum, which Leverrier-Faddeev derives from p_1..p_d. This
module builds the R1CS that proves a claimed p_k is the trace of rho^k.

One complex multiplication is four real multiplications, hence four R1CS
multiplication constraints. Computing rho^k takes (k-1) matrix products, each
of d^3 complex multiplications. The trace is a linear sum of the diagonal and
costs two linear constraints (real and imaginary parts).

At d=7, k=2: 4 * 7^3 = 1372 multiplication constraints, 2 * 7^2 + 2 = 100
linear constraints. The 343 complex multiplications match the handoff's figure
for Section 2's power-sum step.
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


def _check_k(k: int) -> None:
    if k < 1:
        raise ValueError(f"k must be >= 1; got {k}")


def _check_square(rho: Matrix) -> int:
    d = len(rho)
    if d == 0:
        raise ValueError("rho must be non-empty")
    for row in rho:
        if len(row) != d:
            raise ValueError(f"rho must be square; got {len(row)} columns for d={d}")
    return d


def build_power_sum_r1cs(
    d: int, k: int
) -> tuple[list[MulConstraint], list[LinearConstraint]]:
    """Build the R1CS for p_k = Tr(rho^k) at dimension d."""
    _check_dim(d)
    _check_k(k)

    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []

    prev = "rho"
    for step in range(2, k + 1):
        cur = f"p{step}"
        for i in range(d):
            for j in range(d):
                re_terms: list[tuple[str, float]] = []
                im_terms: list[tuple[str, float]] = []
                for m in range(d):
                    a_re = f"{prev}_{i}_{m}_re"
                    a_im = f"{prev}_{i}_{m}_im"
                    b_re = f"rho_{m}_{j}_re"
                    b_im = f"rho_{m}_{j}_im"
                    t1 = f"t_{step}_{i}_{j}_{m}_1"
                    t2 = f"t_{step}_{i}_{j}_{m}_2"
                    t3 = f"t_{step}_{i}_{j}_{m}_3"
                    t4 = f"t_{step}_{i}_{j}_{m}_4"
                    muls.append(MulConstraint(t1, a_re, b_re))
                    muls.append(MulConstraint(t2, a_im, b_im))
                    muls.append(MulConstraint(t3, a_re, b_im))
                    muls.append(MulConstraint(t4, a_im, b_re))
                    re_terms.append((t1, 1.0))
                    re_terms.append((t2, -1.0))
                    im_terms.append((t3, 1.0))
                    im_terms.append((t4, 1.0))
                re_terms.append((f"{cur}_{i}_{j}_re", -1.0))
                im_terms.append((f"{cur}_{i}_{j}_im", -1.0))
                linears.append(LinearConstraint(tuple(re_terms), 0.0))
                linears.append(LinearConstraint(tuple(im_terms), 0.0))
        prev = cur

    trace_re = tuple((f"{prev}_{i}_{i}_re", 1.0) for i in range(d)) + (
        ("trace_re", -1.0),
    )
    trace_im = tuple((f"{prev}_{i}_{i}_im", 1.0) for i in range(d)) + (
        ("trace_im", -1.0),
    )
    linears.append(LinearConstraint(trace_re, 0.0))
    linears.append(LinearConstraint(trace_im, 0.0))

    return muls, linears


def witness_assignment(rho: Matrix, k: int) -> dict[str, float]:
    """Produce the full variable assignment for the R1CS from rho."""
    d = _check_square(rho)
    _check_k(k)

    w: dict[str, float] = {}
    for i in range(d):
        for j in range(d):
            w[f"rho_{i}_{j}_re"] = rho[i][j].real
            w[f"rho_{i}_{j}_im"] = rho[i][j].imag

    prev = [list(row) for row in rho]
    for step in range(2, k + 1):
        nxt = [[0j] * d for _ in range(d)]
        for i in range(d):
            for j in range(d):
                s = 0j
                for m in range(d):
                    a = prev[i][m]
                    b = rho[m][j]
                    w[f"t_{step}_{i}_{j}_{m}_1"] = a.real * b.real
                    w[f"t_{step}_{i}_{j}_{m}_2"] = a.imag * b.imag
                    w[f"t_{step}_{i}_{j}_{m}_3"] = a.real * b.imag
                    w[f"t_{step}_{i}_{j}_{m}_4"] = a.imag * b.real
                    s += a * b
                nxt[i][j] = s
                w[f"p{step}_{i}_{j}_re"] = s.real
                w[f"p{step}_{i}_{j}_im"] = s.imag
        prev = nxt

    trace = sum(prev[i][i] for i in range(d))
    w["trace_re"] = trace.real
    w["trace_im"] = trace.imag
    return w


def _close(a: float, b: float, tol: float, scale: float | None = None) -> bool:
    """Compare two floats with a tolerance scaled by the accumulation.

    THE FINDING (2026-12-06): the P7 counterexample at d=4, gen=743934 has
    a residual of 2.6e-09 on a linear constraint whose terms are up to
    22.6 million. residual / float64_epsilon = 11,796,480 — that is not
    accumulation, it is catastrophic cancellation. The real part of a complex
    product of two numbers with magnitude 4760 is O(1), but the intermediate
    products are O(22.6 million). The condition number is 22.6 million.

    The scale must be the sum of the absolute term magnitudes that produced
    `a`, not the magnitude of `a` itself. A sum of large terms that cancels
    to a small result has a residual bounded by epsilon times the term
    magnitudes, not by epsilon times the result.

    When scale is None, fall back to max(1, |a|, |b|) — correct for a
    multiplication constraint, where there is no accumulation.
    """
    if scale is None:
        scale = max(1.0, abs(a), abs(b))
    return abs(a - b) <= tol * scale


def verify_witness(
    rho: Matrix, k: int, assignment: dict[str, float], tol: float = 1e-9
) -> bool:
    """Check every constraint holds on the given assignment.

    THE FINDING (2026-12-06): a linear constraint's residual is bounded by
    epsilon times the sum of the absolute term magnitudes, not by epsilon
    times the result. When the terms are large and the result is small
    (catastrophic cancellation), an absolute tolerance on the result is
    meaningless. The scale is computed from the terms.
    """
    muls, linears = build_power_sum_r1cs(len(rho), k)
    for c in muls:
        if not _close(assignment[c.out], assignment[c.a] * assignment[c.b], tol):
            return False
    for c in linears:
        total = sum(coef * assignment[var] for var, coef in c.terms)
        # the backward-error bound: sum of |coef * value|, not |total|
        scale = sum(abs(coef * assignment[var]) for var, coef in c.terms)
        if not _close(total, c.constant, tol, scale=scale):
            return False
    return True


def constraint_counts(d: int, k: int) -> tuple[int, int]:
    """Return (multiplication constraints, linear constraints)."""
    muls, linears = build_power_sum_r1cs(d, k)
    return len(muls), len(linears)


def complex_mul_count(d: int, k: int) -> int:
    """Number of complex multiplications the circuit performs."""
    _check_dim(d)
    _check_k(k)
    if k == 1:
        return 0
    return (k - 1) * d * d * d
