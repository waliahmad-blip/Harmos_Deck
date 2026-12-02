"""KUN Section 6 — R1CS for the SOS certificate (advisor change #3).

The Method of Ascending Certificate lands as algebra, not history: the
prover exhibits, offline, a sum-of-squares decomposition

    tau - R_tilde = sum_k s_k^2 + sum_j g_j * h_j

valid on the constraint variety. The circuit verifies only the expansion —
descent stays off-circuit as a search heuristic. What enters the proof is
an identity, not a trajectory (§85.2).

Constraint accounting:

    multiplications = S + P    (S squares, P products)
    linear          = 2        (delta = tau - R_tilde; balance equation)

Non-negativity: over the integers each s_k^2 is automatically >= 0, so the
balance equation with a valid decomposition implies tau - R_tilde >= 0 —
soundness by arithmetic. In the field setting, non-negativity is a range
check owned by Section 5 (one per s_k and per product sign discipline);
this module reports that count as a seam, it does not build the checks.

Witness helper. Lagrange's four-square theorem: every non-negative integer
is a sum of four integer squares. The helper finds the lexicographically
first (a, b, c, d) by ascending search — identical in Python and Rust, so
the differential compares exact decompositions. Requires S >= 4; larger S
pads with zero squares, products pad with zero pairs (a zero product is a
legitimate certificate term).
"""

from __future__ import annotations

from dataclasses import dataclass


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


def _check_shape(s: int, p: int) -> None:
    if s < 1:
        raise ValueError(f"S must be >= 1; got {s}")
    if p < 0:
        raise ValueError(f"P must be >= 0; got {p}")


def build_sos_r1cs(
    s: int, p: int
) -> tuple[list[MulConstraint], list[LinearConstraint]]:
    """Build the SOS-certificate R1CS: S+P mult, 2 linear."""
    _check_shape(s, p)

    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []

    for k in range(s):
        muls.append(MulConstraint(f"t_sq_{k}", f"s_{k}", f"s_{k}"))
    for j in range(p):
        muls.append(MulConstraint(f"t_pr_{j}", f"g_{j}", f"h_{j}"))

    # delta = tau - r_tilde
    linears.append(
        LinearConstraint((("tau", 1.0), ("r_tilde", -1.0), ("delta", -1.0)), 0.0)
    )
    # balance: sum(t_sq) + sum(t_pr) = delta
    terms: list[tuple[str, float]] = [(f"t_sq_{k}", 1.0) for k in range(s)]
    terms += [(f"t_pr_{j}", 1.0) for j in range(p)]
    terms.append(("delta", -1.0))
    linears.append(LinearConstraint(tuple(terms), 0.0))

    return muls, linears


def _isqrt(n: int) -> int:
    if n < 0:
        raise ValueError(f"isqrt of negative {n}")
    r = int(n ** 0.5)
    while r * r > n:
        r -= 1
    while (r + 1) * (r + 1) <= n:
        r += 1
    return r


def four_square(delta: int) -> tuple[int, int, int, int]:
    """Lexicographically first (a, b, c, d) with a^2+b^2+c^2+d^2 = delta.

    Complete ascending search over (a, b, c): for each pair, every c in
    [0, isqrt(r2)] is tried and the remainder checked for being a perfect
    square. A greedy c = isqrt(r2) is NOT sufficient — e.g. r2 = 18 = 9+9
    has its only two-square representation at c = 3 < isqrt(18) = 4. The
    full c loop is what makes the search complete; Lagrange guarantees it
    terminates. Identical iteration order in Rust — the differential
    compares exact tuples.
    """
    if delta < 0:
        raise ValueError(f"four-square needs delta >= 0; got {delta}")
    if delta == 0:
        return (0, 0, 0, 0)
    for a in range(_isqrt(delta) + 1):
        r1 = delta - a * a
        for b in range(_isqrt(r1) + 1):
            r2 = r1 - b * b
            for c in range(_isqrt(r2) + 1):
                r3 = r2 - c * c
                d = _isqrt(r3)
                if d * d == r3:
                    return (a, b, c, d)
    raise AssertionError(f"four-square search failed for {delta}")  # unreachable


def witness_assignment(
    tau: int,
    r_tilde: int,
    s_vals: list[int],
    g_vals: list[int],
    h_vals: list[int],
) -> dict[str, int]:
    """Full assignment from an explicit certificate.

    Exactly len(s_vals) squares and len(g_vals) == len(h_vals) products
    must be supplied; the balance is checked exactly (integer arithmetic).
    """
    _check_shape(len(s_vals), len(g_vals))
    if len(g_vals) != len(h_vals):
        raise ValueError(
            f"g length {len(g_vals)} != h length {len(h_vals)}"
        )
    delta = tau - r_tilde
    total = sum(v * v for v in s_vals) + sum(
        g * h for g, h in zip(g_vals, h_vals)
    )
    if total != delta:
        raise ValueError(
            f"certificate does not balance: sum={total} delta={delta}"
        )

    w: dict[str, int] = {"tau": tau, "r_tilde": r_tilde, "delta": delta}
    for k, v in enumerate(s_vals):
        w[f"s_{k}"] = v
        w[f"t_sq_{k}"] = v * v
    for j, (g, h) in enumerate(zip(g_vals, h_vals)):
        w[f"g_{j}"] = g
        w[f"h_{j}"] = h
        w[f"t_pr_{j}"] = g * h
    return w


def certificate_witness(
    tau: int, r_tilde: int, s: int, p: int
) -> dict[str, int]:
    """Construct a valid certificate via four-square + zero padding.

    Requires s >= 4 (Lagrange) and delta >= 0. Products pad with zero
    pairs — legitimate terms contributing nothing.
    """
    _check_shape(s, p)
    delta = tau - r_tilde
    if delta < 0:
        raise ValueError(
            f"no SOS certificate exists for negative delta {delta}"
        )
    if s < 4:
        raise ValueError(f"four-square helper needs S >= 4; got {s}")
    a, b, c, d = four_square(delta)
    s_vals = [a, b, c, d] + [0] * (s - 4)
    g_vals = [0] * p
    h_vals = [0] * p
    return witness_assignment(tau, r_tilde, s_vals, g_vals, h_vals)


def verify_witness(
    s: int,
    p: int,
    assignment: dict[str, int],
) -> bool:
    """Check every constraint exactly (integer arithmetic, tol = 0)."""
    _check_shape(s, p)
    muls, linears = build_sos_r1cs(s, p)
    for c in muls:
        try:
            if assignment[c.out] != assignment[c.a] * assignment[c.b]:
                return False
        except KeyError:
            return False
    for c in linears:
        total = 0
        for var, coef in c.terms:
            try:
                total += int(coef) * assignment[var]
            except KeyError:
                return False
        if total != int(c.constant):
            return False
    return True


def constraint_counts(s: int, p: int) -> tuple[int, int]:
    """Return (multiplication constraints, linear constraints)."""
    muls, linears = build_sos_r1cs(s, p)
    return len(muls), len(linears)


def range_check_seam(s: int, p: int) -> int:
    """Range checks Section 5 owns when this circuit moves into a field."""
    _check_shape(s, p)
    return s + 2 * p  # each s_k, each g_j, each h_j
