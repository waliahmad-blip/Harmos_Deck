#!/usr/bin/env python3
"""E1 — the Jacobian rank test.

Omar Khayyam (1048-1131) solved cubics by intersecting a parabola with a circle.
The solution is the point where two curves meet. A constraint system is the same
object: the witness is a point that lies on every constraint surface. If the
intersection is a point, the witness is pinned. If it is a curve, free directions
exist and a prover can move along them.

A null direction of the Jacobian is a FIRST-ORDER statement. That is not enough,
because a second-order term can close a first-order gap. This tool therefore
classifies each null direction by measuring how its residual scales with the step
size:

    residual ~ eps^0        the constraint does not see the direction  -> REAL
    residual ~ eps^2        the constraint closes it at second order   -> LINEARISED

The scaling is measured, not assumed: the residual is computed at eps and at
eps/2, and the observed order is log2(r(eps)/r(eps/2)). An earlier version of
this file compared the residual against a fixed tolerance and produced two
different verdicts for the same residual value on opposite sides of the boundary.
That is the failure this scaling test removes.

Why this matters for HARMOS: two holes were found by hand. The joint
Omega/E_res shift annihilates the epsilon_P ln Omega term, so the 64-bit
decomposition constrains nothing that reaches accept/reject. The psi/phi
rescaling leaves the normalisation free first-order but closed second-order, so
it is NOT the hole it first appears to be. This tool must distinguish the two,
and it must never report one as the other.

Ledger: E1, D90, D108, Section 20. Exempt-declared tooling per D23.

Usage
-----
    python3 scripts/rank_test.py --self-test
    python3 scripts/rank_test.py --list
    python3 scripts/rank_test.py --system omega-e-shift
    python3 scripts/rank_test.py --all
    python3 scripts/rank_test.py --all --json

Exit codes
----------
    0   every system PINNED, or free only at first order (LINEARISED-ONLY)
    1   usage, input or internal error
    3   at least one REAL under-constraint found

Dependencies
------------
    Standard library only. No numpy, so the tool runs anywhere the backend runs.

Tolerances
----------
    RANK_TOL           1e-9    pivot threshold; below this a pivot counts as 0
    FD_STEP            1e-6    central-difference step, scaled by max(1, |x_j|)
    FINITE_EPS         1e-3    displacement along a null direction
    EXACT_NULL_TOL     1e-12   residual treated as machine zero -> exact null
    CLOSURE_ORDER_MIN  1.5     observed order at or above this means the
                               direction is closed by a second-order term
    These are numerical thresholds with no security meaning. They are constants
    rather than arguments because a tolerance a caller can tune is a verdict a
    caller can choose.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

EXIT_OK: Final = 0
EXIT_ERROR: Final = 1
EXIT_HOLE: Final = 3

RANK_TOL: Final = 1e-9
FD_STEP: Final = 1e-6
FINITE_EPS: Final = 1e-3
EXACT_NULL_TOL: Final = 1e-12
CLOSURE_ORDER_MIN: Final = 1.5

STATE_REAL: Final = "REAL"
STATE_LINEARISED: Final = "LINEARISED"
STATE_DEGENERATE: Final = "DEGENERATE"


class RankTestError(Exception):
    """Base class. Every failure below derives from this."""


class SystemNotFound(RankTestError):
    """A --system name that is not registered."""


class BadWitness(RankTestError):
    """The witness has the wrong arity, or a residual is not finite."""


class DegenerateSystem(RankTestError):
    """The residual vector is empty, so the question is not well posed."""


@dataclass(frozen=True)
class System:
    """One constraint system to test.

    variables    one name per unknown, in witness order, so a null direction can
                 be reported as names rather than column indices.
    residual     maps a witness to residuals, all zero at a valid witness.
                 Inequalities are NOT modelled; an active-set treatment is a
                 separate problem and pretending otherwise would overstate what
                 this proves.
    witness      a point where every residual is zero.
    description  what the system is and what a null direction means.
    """

    name: str
    variables: tuple[str, ...]
    residual: Callable[[Sequence[float]], list[float]]
    witness: tuple[float, ...]
    description: str


@dataclass(frozen=True)
class Closure:
    """How one null direction behaves at finite displacement.

    residual_at_eps  worst absolute residual after displacing by FINITE_EPS
    order            observed exponent, log2(r(eps)/r(eps/2)); inf when exact
    state            REAL | LINEARISED | DEGENERATE
    """

    residual_at_eps: float
    order: float
    state: str


def jacobian(system: System, x: Sequence[float]) -> list[list[float]]:
    """Central-difference Jacobian, shape (m, n).

    Central differences rather than forward differences because the truncation
    error is O(h^2) instead of O(h), and a rank test is exactly where a
    first-order error appears as a spurious pivot.
    """
    n = len(x)
    base = system.residual(x)
    m = len(base)
    if m == 0:
        raise DegenerateSystem(f"{system.name}: residual vector is empty")
    for v in base:
        if not math.isfinite(v):
            raise BadWitness(f"{system.name}: non-finite residual at the witness")

    out: list[list[float]] = [[0.0] * n for _ in range(m)]
    for j in range(n):
        h = FD_STEP * max(1.0, abs(x[j]))
        xp = list(x)
        xm = list(x)
        xp[j] += h
        xm[j] -= h
        rp = system.residual(xp)
        rm = system.residual(xm)
        if len(rp) != m or len(rm) != m:
            raise BadWitness(
                f"{system.name}: residual arity changed under perturbation "
                f"(hostile system, refusing)"
            )
        inv = 1.0 / (2.0 * h)
        for i in range(m):
            out[i][j] = (rp[i] - rm[i]) * inv
    return out


def rref(
    matrix: Sequence[Sequence[float]], tol: float = RANK_TOL
) -> tuple[list[list[float]], list[int]]:
    """Reduced row echelon form by Gauss-Jordan with partial pivoting.

    Returns (reduced, pivot_columns). The pivot count IS the rank, so no
    separate rank computation exists and the two cannot disagree.
    """
    a = [list(row) for row in matrix]
    rows = len(a)
    cols = len(a[0]) if rows else 0
    pivots: list[int] = []
    r = 0
    for c in range(cols):
        best: int | None = None
        best_abs = tol
        for i in range(r, rows):
            if abs(a[i][c]) > best_abs:
                best = i
                best_abs = abs(a[i][c])
        if best is None:
            continue
        a[r], a[best] = a[best], a[r]
        pv = a[r][c]
        a[r] = [v / pv for v in a[r]]
        for i in range(rows):
            if i == r:
                continue
            f = a[i][c]
            if abs(f) > tol:
                a[i] = [ai - f * bi for ai, bi in zip(a[i], a[r], strict=False)]
        pivots.append(c)
        r += 1
        if r == rows:
            break
    return a, pivots


def null_space(
    reduced: Sequence[Sequence[float]], pivots: Sequence[int], n: int
) -> list[list[float]]:
    """Basis of the null space, one vector per free column.

    For each free column f: set d[f] = 1 and, for every pivot row i whose pivot
    column is p, set d[p] = -reduced[i][f]. Independence is by construction.
    """
    pivot_set = set(pivots)
    basis: list[list[float]] = []
    for f in range(n):
        if f in pivot_set:
            continue
        d = [0.0] * n
        d[f] = 1.0
        for i, p in enumerate(pivots):
            d[p] = -float(reduced[i][f])
        basis.append(d)
    return basis


def _worst_residual(
    system: System, x: Sequence[float], d: Sequence[float], eps: float
) -> float:
    """Worst absolute residual after displacing by +/- eps along d."""
    worst = 0.0
    for sign in (1.0, -1.0):
        moved = [a + sign * eps * b for a, b in zip(x, d, strict=False)]
        for v in system.residual(moved):
            if not math.isfinite(v):
                return math.inf
            worst = max(worst, abs(v))
    return worst


def finite_check(
    system: System, x: Sequence[float], direction: Sequence[float]
) -> Closure:
    """Classify one null direction by how its residual scales with step size.

    Measured, not assumed. The residual is evaluated at FINITE_EPS and at
    FINITE_EPS/2, and the observed order is log2(r(eps) / r(eps/2)):

        order ~ 2   the direction is closed by a second-order term
                    -> LINEARISED, not a hole
        order ~ 0   the constraint does not see the direction at any scale
                    -> REAL hole
        r(eps)=0    exact null direction -> REAL hole at every order

    Comparing against a fixed tolerance instead would put eps^2 = 1e-6 exactly
    on the threshold at FINITE_EPS = 1e-3, and floating-point noise would then
    decide the verdict. That is the defect this replaces.
    """
    scale = max((abs(v) for v in direction), default=0.0)
    if scale == 0.0:
        return Closure(0.0, 0.0, STATE_DEGENERATE)

    d = [v / scale for v in direction]
    r_full = _worst_residual(system, x, d, FINITE_EPS)

    if not math.isfinite(r_full):
        return Closure(math.inf, 0.0, STATE_REAL)
    if r_full <= EXACT_NULL_TOL:
        return Closure(r_full, math.inf, STATE_REAL)

    r_half = _worst_residual(system, x, d, FINITE_EPS / 2.0)
    if r_half <= 0.0 or not math.isfinite(r_half):
        return Closure(r_full, 0.0, STATE_REAL)

    order = math.log2(r_full / r_half)
    state = STATE_LINEARISED if order >= CLOSURE_ORDER_MIN else STATE_REAL
    return Closure(r_full, order, state)


def _normalisation_only(x: Sequence[float]) -> list[float]:
    return [x[1] * x[0] - 1.0]


def _pinned_demo(x: Sequence[float]) -> list[float]:
    return [x[0] - 1.0, x[1] - 2.0]


def _omega_e_shift(x: Sequence[float]) -> list[float]:
    return [x[1] - x[0]]


def _residual_homogeneous(x: Sequence[float]) -> list[float]:
    return [x[0] * x[0] + x[1] * x[1] - 1.0]


REGISTRY: dict[str, System] = {
    "pinned-demo": System(
        name="pinned-demo",
        variables=("a", "b"),
        residual=_pinned_demo,
        witness=(1.0, 2.0),
        description=(
            "Two independent equalities, two unknowns. Expected nullity 0. "
            "This is the control: if it ever reports a free direction, every "
            "other result is worthless."
        ),
    ),
    "normalisation-only": System(
        name="normalisation-only",
        variables=("psi", "phi"),
        residual=_normalisation_only,
        witness=(1.0, 1.0),
        description=(
            "phi*psi = 1. Rank 1, nullity 1, direction scale psi up and phi "
            "down. The residual at eps is eps^2, so the direction is CLOSED by "
            "a second-order term: LINEARISED, not a hole. What it does show is "
            "that the normalisation does not pin psi's MAGNITUDE, so a norm "
            "constraint is still required."
        ),
    ),
    "omega-e-shift": System(
        name="omega-e-shift",
        variables=("ln_omega", "e_res"),
        residual=_omega_e_shift,
        witness=(0.0, 0.0),
        description=(
            "e_res - eps_P ln Omega = 0. The null direction moves ln_Omega and "
            "E_res together and the residual is exactly zero at every scale, so "
            "this is a REAL hole: the joint shift annihilates the shift term and "
            "the 64-bit decomposition constrains nothing that reaches "
            "accept/reject."
        ),
    ),
    "residual-homogeneous": System(
        name="residual-homogeneous",
        variables=("psi_0", "psi_1"),
        residual=_residual_homogeneous,
        witness=(1.0, 0.0),
        description=(
            "A unit-norm constraint, evaluated at a degenerate point where the "
            "tangent direction is free at first order and closed at second, so "
            "LINEARISED. Listed to prove the tool does not call every non-zero "
            "nullity a hole."
        ),
    ),
}


def run_system(system: System) -> dict:
    """Evaluate one system. Returns a report; never raises for a finding."""
    x = list(system.witness)
    n = len(x)
    if n != len(system.variables):
        raise BadWitness(
            f"{system.name}: witness arity {n} != variable count "
            f"{len(system.variables)}"
        )

    j = jacobian(system, x)
    reduced, pivots = rref(j)
    rank = len(pivots)
    nullity = n - rank
    basis = null_space(reduced, pivots, n)

    directions: list[dict] = []
    real = 0
    linearised = 0

    for raw in basis:
        magnitude = max((abs(v) for v in raw), default=0.0)
        unit = [v / magnitude for v in raw] if magnitude else raw
        closure = finite_check(system, x, unit)
        if closure.state == STATE_REAL:
            real += 1
        elif closure.state == STATE_LINEARISED:
            linearised += 1
        directions.append(
            {
                "direction": {
                    var: round(val, 6)
                    for var, val in zip(system.variables, unit, strict=False)
                    if abs(val) > RANK_TOL
                },
                "residual_at_eps": closure.residual_at_eps,
                "closure_order": closure.order,
                "state": closure.state,
            }
        )

    if nullity == 0:
        verdict = "PINNED"
    elif real > 0:
        verdict = "UNDER-CONSTRAINED"
    else:
        verdict = "LINEARISED-ONLY"

    return {
        "system": system.name,
        "unknowns": n,
        "constraints": len(j),
        "rank": rank,
        "nullity": nullity,
        "verdict": verdict,
        "real_holes": real,
        "linearised_directions": linearised,
        "directions": directions,
        "description": system.description,
    }


def self_test() -> int:
    """Prove every detector fires, in both directions.

    A gate that reports clean because it matched nothing is a failure mode this
    project has hit twice (D55 section 2). So this asserts that the control is
    PINNED, that a REAL hole is found, and that a linearly-free direction is
    correctly NOT called a hole.
    """
    failures: list[str] = []

    control = run_system(REGISTRY["pinned-demo"])
    if control["verdict"] != "PINNED" or control["nullity"] != 0:
        failures.append(
            f"control: expected PINNED/nullity 0, got {control['verdict']}/"
            f"{control['nullity']}"
        )
    else:
        print("  ok  control reports PINNED, nullity 0")

    shift = run_system(REGISTRY["omega-e-shift"])
    if shift["real_holes"] < 1:
        failures.append(
            f"shift: expected a REAL hole, got {shift['verdict']} with "
            f"{shift['real_holes']} real"
        )
    else:
        named = shift["directions"][0]["direction"]
        order = shift["directions"][0]["closure_order"]
        print(f"  ok  shift reports a REAL hole at order {order}")
        print(f"      direction: {named}")

    scale = run_system(REGISTRY["normalisation-only"])
    if scale["nullity"] != 1:
        failures.append(
            f"normalisation: expected nullity 1, got {scale['nullity']}"
        )
    elif scale["real_holes"] != 0 or scale["verdict"] != "LINEARISED-ONLY":
        failures.append(
            f"normalisation: expected LINEARISED-ONLY, got {scale['verdict']}"
        )
    else:
        order = scale["directions"][0]["closure_order"]
        print(f"  ok  normalisation reports LINEARISED at order {order}, not a hole")

    if failures:
        print("\nSELF-TEST FAILED")
        for f in failures:
            print(f"  {f}")
        return EXIT_ERROR

    print("\nSELF-TEST PASSED - all three detectors fire")
    return EXIT_OK


def print_report(report: dict) -> None:
    print(f"\n== {report['system']} ==")
    print(
        f"   unknowns {report['unknowns']}   constraints {report['constraints']}"
        f"   rank {report['rank']}   nullity {report['nullity']}"
    )
    print(f"   VERDICT: {report['verdict']}")
    if not report["directions"]:
        print("   no free directions")
        return
    for i, d in enumerate(report["directions"], 1):
        order = d["closure_order"]
        order_text = "exact" if math.isinf(order) else f"{order:.2f}"
        print(f"   direction {i}: {d['direction']}")
        print(
            f"       residual at eps {d['residual_at_eps']:.3e}"
            f"   order {order_text}   {d['state']}"
        )
    print(f"   {report['description']}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="E1 - Jacobian rank test for under-constraint detection",
    )
    parser.add_argument("--self-test", action="store_true",
                        help="prove every detector fires, then exit")
    parser.add_argument("--list", action="store_true",
                        help="list registered systems")
    parser.add_argument("--system", metavar="NAME",
                        help="evaluate one registered system")
    parser.add_argument("--all", action="store_true",
                        help="evaluate every registered system")
    parser.add_argument("--json", action="store_true",
                        help="emit machine-readable output")
    args = parser.parse_args(argv)

    try:
        if args.self_test:
            return self_test()

        if args.list:
            for name, s in REGISTRY.items():
                print(
                    f"{name:24} {len(s.variables)} unknowns  "
                    f"{len(s.residual(s.witness))} constraints"
                )
            return EXIT_OK

        if args.system:
            if args.system not in REGISTRY:
                raise SystemNotFound(f"unknown system {args.system!r}; try --list")
            systems = [REGISTRY[args.system]]
        elif args.all:
            systems = list(REGISTRY.values())
        else:
            parser.print_help()
            return EXIT_ERROR

        reports = [run_system(s) for s in systems]

        if args.json:
            print(json.dumps(reports, indent=2))
        else:
            for r in reports:
                print_report(r)

        holes = sum(r["real_holes"] for r in reports)
        if holes:
            print(
                f"\n{holes} REAL under-constraint(s) across {len(reports)} "
                f"system(s)"
            )
            return EXIT_HOLE
        return EXIT_OK

    except RankTestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except Exception as exc:  # noqa: BLE001 - converted to an exit code, never swallowed
        print(f"internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())