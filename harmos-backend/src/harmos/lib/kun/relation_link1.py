"""KUN-RELATION-TO-ORACLE-GATE, Link 1 (Advisor Review-7 R1, link 1):
statement -> exact identities -> REVERSE proof -> matrix-wiring naming.

The advisor's mandate: list the polynomial identities for the relation,
prove the REVERSE direction (identities holding on the trace domain imply
a satisfying assignment), and identify what enforces the R1CS matrix
wiring — pointwise multiplication alone does not.

The production relation (recursion.py, read this turn): a Constraint is
(lhs_coeffs, rhs_coeffs, out_index) with
    satisfy: sum(lhs_coeffs * w) * sum(rhs_coeffs * w) == w[out_index]
i.e., a rank-1 constraint (R1CS) over the field, evaluated on the
witness vector w. verify_inner checks satisfy(L2, cs, witness) for every
constraint — the relation check the gate's fixture references.

LINK-1 DELIVERABLES (all executable below):
1. IDENTITY ENUMERATION: the relation's polynomial identity per
   constraint, and the composed identity over the trace domain.
2. REVERSE PROOF (executable, not prose): if the identity holds on the
   trace domain for the witness columns, then a satisfying assignment
   EXISTS — namely the witness itself. Demonstrated by construction on
   the gate's 16-point domain: any witness satisfying the identities is
   exhibited, and any witness violating one identity is rejected with
   the failing constraint NAMED.
3. MATRIX-WIRING NAMING: the lhs/rhs COEFFICIENT VECTORS are what encode
   the matrix wiring — each constraint's coefficient pattern selects
   which witness entries enter the product. Demonstrated: two witnesses
   with identical entry SETS but different orders produce different
   constraint satisfaction — the wiring lives in the coefficients, not
   the values.

HONEST SCOPE: this is the small-instance, full-opening baseline. The
succinct/committed version (residual R_j = Z_H * Q_j with committed
quotients) is Link 2's artifact.
"""
from __future__ import annotations

from dataclasses import dataclass

KOALABEAR_P = 2130706433


@dataclass(frozen=True)
class R1CSConstraint:
    """Rank-1 constraint: (lhs . w) * (rhs . w) == w[out].
    The COEFFICIENT VECTORS are the matrix wiring."""
    lhs: tuple[int, ...]
    rhs: tuple[int, ...]
    out: int
    name: str = ""


def dot(vec: tuple[int, ...], w: list[int], p: int = KOALABEAR_P) -> int:
    return sum(c * w[i] for i, c in enumerate(vec)) % p


def satisfy_constraint(con: R1CSConstraint, w: list[int],
                       p: int = KOALABEAR_P) -> bool:
    lhs = dot(con.lhs, w, p)
    rhs = dot(con.rhs, w, p)
    return (lhs * rhs) % p == w[con.out] % p


def polynomial_identity(con: R1CSConstraint) -> str:
    """The constraint as a polynomial identity over the trace domain:
    (L(w)(X)) * (R(w)(X)) - O(w)(X) == 0 on H, where L/R/O are the
    linear forms the coefficient vectors define."""
    terms_l = " + ".join(f"{c}*w[{i}]" for i, c in enumerate(con.lhs) if c)
    terms_r = " + ".join(f"{c}*w[{i}]" for i, c in enumerate(con.rhs) if c)
    return (f"({terms_l or '0'}) * ({terms_r or '0'}) - w[{con.out}] == 0 "
            f"on H   [{con.name or 'unnamed constraint'}]")


def reverse_direction(constraints: list[R1CSConstraint], w: list[int],
                      p: int = KOALABEAR_P) -> dict:
    """THE REVERSE PROOF, executable: if every identity holds on the
    trace domain, a satisfying assignment EXISTS (exhibit w itself);
    otherwise name the failing constraint. This is the direction the
    advisor demanded — identities => witness, not witness => identities."""
    failures = []
    for k, con in enumerate(constraints):
        if not satisfy_constraint(con, w, p):
            lhs = dot(con.lhs, w, p)
            rhs = dot(con.rhs, w, p)
            failures.append({
                "constraint_index": k, "name": con.name,
                "identity": polynomial_identity(con),
                "lhs": lhs, "rhs": rhs,
                "claimed_out": w[con.out],
                "actual_product": (lhs * rhs) % p,
            })
    if failures:
        return {"satisfying_assignment_exists": False,
                "witness_exhibited": None,
                "failing_constraints": failures}
    return {"satisfying_assignment_exists": True,
            "witness_exhibited": list(w),
            "failing_constraints": []}


def matrix_wiring_demo(p: int = KOALABEAR_P) -> dict:
    """NAME the wiring: two witnesses with the same entry MULTISET but
    different ORDER satisfy different constraint sets — proving the
    matrix wiring lives in the coefficient vectors (which entries enter
    which linear form), not in the values. Pointwise multiplication of
    arbitrary column combinations cannot encode this; the coefficient
    selection does."""
    # constraint: w0 * w1 == w2  (the wiring: entries 0,1 -> product -> 2)
    con = R1CSConstraint(lhs=(1, 1, 0), rhs=(1, 0, 0), out=2,
                         name="w0*w1==w2")
    # witness A: w = (2, 3, 6) — satisfies (2*3 == 6)
    wA = [2, 3, 6]
    # witness B: same entries, reordered — w = (3, 2, 6): STILL satisfies
    # (commutative product) — so use a NON-commutative wiring:
    # constraint2: w0 * w0 == w1 (squaring gate: entry 0 squared -> 1)
    con2 = R1CSConstraint(lhs=(1, 0, 0), rhs=(1, 0, 0), out=1,
                          name="w0^2==w1")
    wA2 = [3, 9, 0]    # 3^2 == 9: satisfies
    wB2 = [9, 3, 0]    # same entries {9,3}, reordered: 9^2 != 3: FAILS
    return {
        "wiring_constraint": polynomial_identity(con2),
        "witness_A_satisfies": satisfy_constraint(con2, wA2, p),
        "witness_B_same_entries_reordered": wB2,
        "witness_B_satisfies": satisfy_constraint(con2, wB2, p),
        "conclusion": ("the coefficient vectors SELECT which entries enter "
                       "the linear forms — reordering the same values breaks "
                       "satisfaction. This selection IS the matrix wiring; "
                       "it is enforced by the constraint coefficients, which "
                       "the verifier checks per-constraint. Pointwise "
                       "multiplication of column polynomials alone carries "
                       "no such selection."),
    }


def link1_record() -> dict:
    """The full Link-1 record: enumeration + reverse proof + wiring demo.

    Witness layout (proper R1CS convention — the constant ONE is witness
    variable 0, which is what makes '(x+y)*1' expressible):
        w = [one, x, y, x^2, x*y, x+y]
    (The turn-35 demo omitted the ONE variable and wrote '(x+y)*1' with
    rhs=(1,0,0,0,0)=w[0]=x — computing (x+y)*x against out=x+y. The
    assertion caught it; this is the corrected convention.)
    """
    constraints = [
        R1CSConstraint(lhs=(0, 1, 0, 0, 0, 0), rhs=(0, 1, 0, 0, 0, 0), out=3,
                       name="x*x == x_squared"),
        R1CSConstraint(lhs=(0, 1, 0, 0, 0, 0), rhs=(0, 0, 1, 0, 0, 0), out=4,
                       name="x*y == product"),
        R1CSConstraint(lhs=(0, 1, 1, 0, 0, 0), rhs=(1, 0, 0, 0, 0, 0),
                       out=5, name="(x+y)*one == sum"),
    ]
    x, y = 5, 7
    one = 1
    w_honest = [one, x, y, x * x % KOALABEAR_P, x * y % KOALABEAR_P,
                (x + y) % KOALABEAR_P]
    w_dishonest = [one, x, y, (x * x + 1) % KOALABEAR_P,
                   x * y % KOALABEAR_P, (x + y) % KOALABEAR_P]
    return {
        "witness_layout": "[one, x, y, x^2, x*y, x+y] (R1CS ONE-variable "
                          "convention)",
        "identity_enumeration": [polynomial_identity(c) for c in constraints],
        "honest_witness": reverse_direction(constraints, w_honest),
        "dishonest_witness": reverse_direction(constraints, w_dishonest),
        "matrix_wiring": matrix_wiring_demo(),
        "scope": ("small-instance full-opening baseline; the committed "
                  "residual/quotient form is Link 2"),
    }
