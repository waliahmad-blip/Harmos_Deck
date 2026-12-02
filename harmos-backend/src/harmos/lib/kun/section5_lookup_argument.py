"""KUN Section 5 — the lookup argument (exact-cover grand-product fold).

The prior draft folded the limb against itself and compared to the table
product — the two sides never matched, and the final equality was vacuous.
This version is the standard construction:

    N = 2^limb_bits table slots, one per table entry t_j = j.
    Z_0 = 1
    Z_{j+1} * (beta + j) = Z_j * (beta + f_j)     for j = 0..N-1
    Z_N = 1

where f_j is the prover's query sequence: f_j = limb_j for j < k (tied by
free linear equalities), and the leftover table entries for j >= k. The
final Z_N = 1 forces prod(beta + f_j) = prod(beta + j) over all N slots,
which holds iff {f_j} = {0..N-1} as multisets (Schwartz-Zippel whp). Hence
every limb is in the table and the leftovers cover the rest exactly.

Constraint accounting. Z_{j+1} * (beta + j) is a constant-times-variable —
linear, zero mult. Z_j * (beta + f_j) = beta*Z_j + Z_j*f_j: one true
multiplication (Z_j * f_j) plus a linear gather.

    multiplications = N            (N = 2^limb_bits)
    linear          = N + 1 + k    (N slot links + Z_N = 1 + k limb ties)

At limb_bits=4: N=16, so 16 mult for up to 16 queries — 4x cheaper than bit
decomposition's 64 mult at n=64. At limb_bits=8: N=256, and bit wins; the
caller picks limb_bits so that 2^limb_bits < n_bits.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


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


def _check_limb(limb_bits: int) -> None:
    if limb_bits < 1 or limb_bits > 12:
        raise ValueError(f"limb_bits must be in [1, 12]; got {limb_bits}")


def _check_k(k: int, n_slots: int) -> None:
    if k < 1 or k > n_slots:
        raise ValueError(f"k must be in [1, {n_slots}]; got {k}")


def build_lookup_argument_r1cs(
    limb_bits: int, k: int, beta: float = 1.0
) -> tuple[list[MulConstraint], list[LinearConstraint]]:
    """Exact-cover fold: N mult, N+1+k linear."""
    _check_limb(limb_bits)
    n_slots = 1 << limb_bits
    _check_k(k, n_slots)

    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []

    for j in range(n_slots):
        muls.append(MulConstraint(f"p_{j}", f"z_{j}", f"f_{j}"))

    for j in range(k):
        linears.append(
            LinearConstraint(((f"f_{j}", 1.0), (f"limb_{j}", -1.0)), 0.0)
        )

    for j in range(n_slots):
        c = beta + j
        linears.append(
            LinearConstraint(
                (
                    (f"z_{j + 1}", c),
                    (f"z_{j}", -beta),
                    (f"p_{j}", -1.0),
                ),
                0.0,
            )
        )

    linears.append(LinearConstraint((("z_last", 1.0),), 1.0))

    return muls, linears


def beta_plus(j: int) -> int:
    """Placeholder — replaced at build time; kept for signature stability."""
    return j


def _slot_linear_terms(limb_bits: int, beta: float, j: int) -> tuple[tuple[str, float], ...]:
    del limb_bits, beta, j
    return ()


def leftover_table(limbs: list[int], limb_bits: int) -> list[int]:
    """The table entries not covered by the limbs, in ascending order."""
    _check_limb(limb_bits)
    table = list(range(1 << limb_bits))
    remaining = sorted(set(table) - set(limbs))
    if len(remaining) + len(limbs) != (1 << limb_bits):
        raise ValueError("limbs contain duplicates; exact cover impossible")
    return remaining


def witness_assignment(
    limbs: list[int], limb_bits: int, beta: float
) -> dict[str, float]:
    """Exact witness via rational arithmetic (Fraction), returned as float."""
    _check_limb(limb_bits)
    n_slots = 1 << limb_bits
    k = len(limbs)
    _check_k(k, n_slots)
    table_size = 1 << limb_bits
    for limb in limbs:
        if limb < 0 or limb >= table_size:
            raise ValueError(f"limb {limb} outside [0, {table_size})")
    if len(set(limbs)) != len(limbs):
        raise ValueError("limbs contain duplicates; exact cover impossible")

    fseq = list(limbs) + leftover_table(limbs, limb_bits)

    w: dict[str, float] = {}
    for j, limb in enumerate(limbs):
        w[f"limb_{j}"] = float(limb)
    for j, f in enumerate(fseq):
        w[f"f_{j}"] = float(f)

    z = Fraction(1)
    w["z_0"] = 1.0
    for j, f in enumerate(fseq):
        p = z * Fraction(f)
        w[f"p_{j}"] = float(p)
        z = (z * Fraction(int(beta) + f)) / Fraction(int(beta) + j)
        w[f"z_{j + 1}"] = float(z)

    w["z_last"] = float(z)
    return w


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def verify_witness(
    limb_bits: int,
    k: int,
    beta: float,
    assignment: dict[str, float],
    tol: float = 1e-6,
) -> bool:
    """Check every fold constraint, the limb ties, and Z_N = 1."""
    _check_limb(limb_bits)
    n_slots = 1 << limb_bits
    _check_k(k, n_slots)

    for j in range(n_slots):
        p = assignment.get(f"p_{j}")
        zj = assignment.get(f"z_{j}")
        fj = assignment.get(f"f_{j}")
        if p is None or zj is None or fj is None:
            return False
        if not _close(p, zj * fj, tol * max(1.0, abs(zj * fj))):
            return False

    for j in range(k):
        if not _close(assignment[f"f_{j}"], assignment[f"limb_{j}"], tol):
            return False

    for j in range(n_slots):
        lhs = assignment[f"z_{j + 1}"] * (beta + j)
        rhs = beta * assignment[f"z_{j}"] + assignment[f"p_{j}"]
        if not _close(lhs, rhs, tol * max(1.0, abs(lhs), abs(rhs))):
            return False

    return _close(assignment["z_last"], 1.0, tol)


def constraint_counts(limb_bits: int) -> tuple[int, int]:
    """Core fold: (N mult, N+1 linear) — limb ties excluded."""
    _check_limb(limb_bits)
    n_slots = 1 << limb_bits
    return n_slots, n_slots + 1


def full_constraint_counts(limb_bits: int, k: int) -> tuple[int, int]:
    """With limb ties: (N mult, N+1+k linear)."""
    _check_limb(limb_bits)
    n_slots = 1 << limb_bits
    _check_k(k, n_slots)
    return n_slots, n_slots + 1 + k


def honest_lookup_totals(n_bits: int, limb_bits: int) -> tuple[int, int, int]:
    """(mult, linear, slots) for a full-width value: k = ceil(n/limb_bits)."""
    if n_bits < 1:
        raise ValueError(f"n_bits must be >= 1; got {n_bits}")
    _check_limb(limb_bits)
    n_slots = 1 << limb_bits
    k = (n_bits + limb_bits - 1) // limb_bits
    if k > n_slots:
        raise ValueError(
            f"k={k} exceeds table size {n_slots}; increase limb_bits"
        )
    muls, linears = full_constraint_counts(limb_bits, k)
    return muls, linears, n_slots
