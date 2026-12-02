"""KUN Section 5 — R1CS for fixed-point range discipline.

Every value that enters the circuit as a field element must be proven to lie
in a declared interval. At KoalaBear (31-bit prime), a 64-bit value needs
limb decomposition. This module builds the range check three ways:

1. Bit decomposition (baseline): n boolean constraints, n+1 linear.
2. Limb decomposition with boolean per limb: n boolean constraints,
   n+k+1 linear, k lookups if lookup mode.
3. Limb decomposition with lookup: 0 mult (limb variables free), 1 linear,
   k lookups. The caller adds the lookup argument (~3k mult for Plookup).

At n=64: bit decomposition costs 64 mult, 65 linear. Limb decomposition
with limb_bits=8 costs 64 mult, 73 linear, 8 lookups. Lookup mode costs
0 mult, 1 linear, 8 lookups, plus the lookup argument (~24 mult for
Plookup). The lookup variant is ~2.7x cheaper than bit decomposition.

The boolean constraint is t = b * b, then t = b, so b^2 = b, so b in {0,1}.
The reconstruction is v = sum b_i * 2^i, so v in [0, 2^n_bits).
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


def _check_n(n_bits: int) -> None:
    if n_bits < 1:
        raise ValueError(f"n_bits must be >= 1; got {n_bits}")


def _check_limb(limb_bits: int) -> None:
    if limb_bits < 1:
        raise ValueError(f"limb_bits must be >= 1; got {limb_bits}")


def _limb_count(n_bits: int, limb_bits: int) -> int:
    return (n_bits + limb_bits - 1) // limb_bits


def build_range_r1cs(n_bits: int) -> tuple[list[MulConstraint], list[LinearConstraint]]:
    """Bit decomposition: n boolean constraints, n+1 linear."""
    _check_n(n_bits)
    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []
    for i in range(n_bits):
        t = f"t_bit_{i}"
        muls.append(MulConstraint(t, f"bit_{i}", f"bit_{i}"))
        linears.append(LinearConstraint(((t, 1.0), (f"bit_{i}", -1.0)), 0.0))
    terms = [(f"bit_{i}", float(1 << i)) for i in range(n_bits)]
    terms.append(("v", -1.0))
    linears.append(LinearConstraint(tuple(terms), 0.0))
    return muls, linears


def build_limb_range_r1cs(
    n_bits: int, limb_bits: int
) -> tuple[list[MulConstraint], list[LinearConstraint], int]:
    """Limb decomposition with boolean per limb: n mult, n+k+1 linear, k lookups."""
    _check_n(n_bits)
    _check_limb(limb_bits)
    k = _limb_count(n_bits, limb_bits)
    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []
    for j in range(k):
        for i in range(limb_bits):
            t = f"t_bit_{j}_{i}"
            muls.append(MulConstraint(t, f"bit_{j}_{i}", f"bit_{j}_{i}"))
            linears.append(
                LinearConstraint(((t, 1.0), (f"bit_{j}_{i}", -1.0)), 0.0)
            )
        terms = [(f"bit_{j}_{i}", float(1 << i)) for i in range(limb_bits)]
        terms.append((f"limb_{j}", -1.0))
        linears.append(LinearConstraint(tuple(terms), 0.0))
    terms = [(f"limb_{j}", float(1 << (limb_bits * j))) for j in range(k)]
    terms.append(("v", -1.0))
    linears.append(LinearConstraint(tuple(terms), 0.0))
    return muls, linears, k


def build_lookup_range_r1cs(
    n_bits: int, limb_bits: int
) -> tuple[list[MulConstraint], list[LinearConstraint], int]:
    """Limb decomposition with lookup: 0 mult, 1 linear, k lookups.

    The caller adds the lookup argument (~3k mult for Plookup).
    """
    _check_n(n_bits)
    _check_limb(limb_bits)
    k = _limb_count(n_bits, limb_bits)
    muls: list[MulConstraint] = []
    linears: list[LinearConstraint] = []
    terms = [(f"limb_{j}", float(1 << (limb_bits * j))) for j in range(k)]
    terms.append(("v", -1.0))
    linears.append(LinearConstraint(tuple(terms), 0.0))
    return muls, linears, k


def witness_assignment(value: int, n_bits: int) -> dict[str, int]:
    """Bit witness: v and its n_bits bits."""
    _check_n(n_bits)
    if value < 0:
        raise ValueError(f"value must be >= 0; got {value}")
    if value >= (1 << n_bits):
        raise ValueError(f"value must be < 2^{n_bits}; got {value}")
    w: dict[str, int] = {"v": value}
    for i in range(n_bits):
        b = (value >> i) & 1
        w[f"bit_{i}"] = b
        w[f"t_bit_{i}"] = b
    return w


def limb_witness_assignment(
    value: int, n_bits: int, limb_bits: int
) -> dict[str, int]:
    """Limb witness: v, its limbs, and each limb's bits."""
    _check_n(n_bits)
    _check_limb(limb_bits)
    if value < 0:
        raise ValueError(f"value must be >= 0; got {value}")
    if value >= (1 << n_bits):
        raise ValueError(f"value must be < 2^{n_bits}; got {value}")
    k = _limb_count(n_bits, limb_bits)
    mask = (1 << limb_bits) - 1
    w: dict[str, int] = {"v": value}
    for j in range(k):
        limb = (value >> (limb_bits * j)) & mask
        w[f"limb_{j}"] = limb
        for i in range(limb_bits):
            b = (limb >> i) & 1
            w[f"bit_{j}_{i}"] = b
            w[f"t_bit_{j}_{i}"] = b
    return w


def lookup_witness_assignment(
    value: int, n_bits: int, limb_bits: int
) -> dict[str, int]:
    """Lookup witness: v and its limbs only (no bits)."""
    _check_n(n_bits)
    _check_limb(limb_bits)
    if value < 0:
        raise ValueError(f"value must be >= 0; got {value}")
    if value >= (1 << n_bits):
        raise ValueError(f"value must be < 2^{n_bits}; got {value}")
    k = _limb_count(n_bits, limb_bits)
    mask = (1 << limb_bits) - 1
    w: dict[str, int] = {"v": value}
    for j in range(k):
        w[f"limb_{j}"] = (value >> (limb_bits * j)) & mask
    return w


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def verify_witness(
    value: int, n_bits: int, assignment: dict[str, int], tol: float = 0.0
) -> bool:
    """Bit verification: every constraint holds exactly."""
    if value < 0 or value >= (1 << n_bits):
        return False
    muls, linears = build_range_r1cs(n_bits)
    for c in muls:
        if not _close(assignment[c.out], assignment[c.a] * assignment[c.b], tol):
            return False
    for c in linears:
        total = sum(int(coef) * assignment[var] for var, coef in c.terms)
        if not _close(total, int(c.constant), tol):
            return False
    return True


def verify_limb_witness(
    value: int,
    n_bits: int,
    limb_bits: int,
    assignment: dict[str, int],
    tol: float = 0.0,
) -> bool:
    """Limb verification: every constraint holds exactly."""
    if value < 0 or value >= (1 << n_bits):
        return False
    muls, linears, _ = build_limb_range_r1cs(n_bits, limb_bits)
    for c in muls:
        if not _close(assignment[c.out], assignment[c.a] * assignment[c.b], tol):
            return False
    for c in linears:
        total = sum(int(coef) * assignment[var] for var, coef in c.terms)
        if not _close(total, int(c.constant), tol):
            return False
    return True


def verify_lookup_witness(
    value: int,
    n_bits: int,
    limb_bits: int,
    assignment: dict[str, int],
    tol: float = 0.0,
) -> bool:
    """Lookup verification: reconstruction and limb range only."""
    if value < 0 or value >= (1 << n_bits):
        return False
    k = _limb_count(n_bits, limb_bits)
    for j in range(k):
        limb = assignment[f"limb_{j}"]
        if limb < 0 or limb >= (1 << limb_bits):
            return False
    total = sum(assignment[f"limb_{j}"] * (1 << (limb_bits * j)) for j in range(k))
    return _close(total, value, tol)


def constraint_counts(n_bits: int) -> tuple[int, int]:
    """Bit decomposition: (mult, linear)."""
    muls, linears = build_range_r1cs(n_bits)
    return len(muls), len(linears)


def limb_constraint_counts(n_bits: int, limb_bits: int) -> tuple[int, int, int]:
    """Limb decomposition with boolean: (mult, linear, lookups)."""
    muls, linears, k = build_limb_range_r1cs(n_bits, limb_bits)
    return len(muls), len(linears), k


def lookup_constraint_counts(n_bits: int, limb_bits: int) -> tuple[int, int, int]:
    """Limb decomposition with lookup: (mult, linear, lookups)."""
    muls, linears, k = build_lookup_range_r1cs(n_bits, limb_bits)
    return len(muls), len(linears), k


def lookup_count(n_bits: int, limb_bits: int) -> int:
    """Number of lookups the caller must add."""
    _check_n(n_bits)
    _check_limb(limb_bits)
    return _limb_count(n_bits, limb_bits)
