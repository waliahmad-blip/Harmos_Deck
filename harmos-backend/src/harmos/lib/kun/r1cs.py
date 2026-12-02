# -*- coding: utf-8 -*-
"""KUN-PQ — the R1CS constraint system.

An R1CS is a set of constraints of the form (A·w)(B·w) = (C·w), where w is
the witness vector. The first element of w is always 1 (the constant).

WHAT THIS IS
    The circuit. Sections 1-6 compute the math; this encodes it as
    constraints. Without it, nothing gets proven.

THE MATMUL CELL
    C[i][j] = Σ_k A[i][k]·B[k][j]. For k=2:
        p_0 = A[0]·B[0]
        p_1 = A[1]·B[1]
        C   = p_0 + p_1
    Three constraints. The witness carries the products and the sum.

WHY THIS SHAPE
    A constraint is one multiplication. The sum is a linear combination,
    which is free. So the matmul cell costs k multiplications, not k².
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple

from harmos.lib.kun.section1_operator import KOALABEAR_P, kb_reduce


# ── Linear combination ────────────────────────────────────────────────────

@dataclass
class LinearCombination:
    """Σ coeff_i · w[var_i]."""
    terms: List[Tuple[int, int]] = field(default_factory=list)

    def add_term(self, var: int, coeff: int) -> None:
        self.terms.append((var, coeff))

    @classmethod
    def constant(cls, var: int) -> "LinearCombination":
        lc = cls()
        lc.add_term(var, 1)
        return lc

    def eval(self, witness: List[int]) -> int:
        acc = 0
        for var, coeff in self.terms:
            acc = kb_reduce(acc + kb_reduce(coeff * witness[var]))
        return acc


# ── Constraint ────────────────────────────────────────────────────────────

@dataclass
class Constraint:
    """One constraint: (A·w)(B·w) = (C·w)."""
    a: LinearCombination
    b: LinearCombination
    c: LinearCombination
    label: str


# ── The constraint system ─────────────────────────────────────────────────

@dataclass
class R1CS:
    """The constraint system."""
    constraints: List[Constraint] = field(default_factory=list)

    def add_constraint(
        self,
        a: LinearCombination,
        b: LinearCombination,
        c: LinearCombination,
        label: str,
    ) -> None:
        self.constraints.append(Constraint(a=a, b=b, c=c, label=label))

    def check(self, witness: List[int]) -> None:
        """Check every constraint against the witness.

        Raises AssertionError with the label if one fails. The label names
        the constraint, so a failure is found, not guessed.
        """
        for c in self.constraints:
            a = c.a.eval(witness)
            b = c.b.eval(witness)
            cc = c.c.eval(witness)
            lhs = kb_reduce(a * b)
            assert lhs == cc, (
                f"constraint '{c.label}' failed: ({a})({b}) = {lhs} != {cc}")

    def num_constraints(self) -> int:
        return len(self.constraints)


# ── The witness builder ───────────────────────────────────────────────────

@dataclass
class WitnessBuilder:
    """Allocates variables and stores their values.

    Index 0 is always the constant 1. Every other index is a variable.
    """
    values: List[int] = field(default_factory=lambda: [1])

    def alloc(self, value: int) -> int:
        idx = len(self.values)
        self.values.append(kb_reduce(value))
        return idx

    def alloc_many(self, values: List[int]) -> List[int]:
        return [self.alloc(v) for v in values]


# ── The matmul cell ───────────────────────────────────────────────────────

def matmul_cell(
    r1cs: R1CS,
    witness: WitnessBuilder,
    a_vars: List[int],
    b_vars: List[int],
    k: int,
    i: int,
    j: int,
    label: str,
) -> int:
    """Add the constraints for C[i][j] = Σ_k A[i][k]·B[k][j].

    The witness must carry the intermediate products and the sum. This
    function allocates them and returns the index of the sum.

    The caller sets the values after allocation. The constraints are:
        p_k = A[i][k]·B[k][j]   for each k
        C     = Σ_k p_k
    """
    assert len(a_vars) == k, "a_vars must have k entries"
    assert len(b_vars) == k, "b_vars must have k entries"

    # Allocate the products and the sum. The caller sets the values.
    product_vars = [witness.alloc(0) for _ in range(k)]
    sum_var = witness.alloc(0)

    # Constraint for each product: p_k = A[i][k]·B[k][j].
    for idx in range(k):
        a_lc = LinearCombination()
        a_lc.add_term(a_vars[idx], 1)
        b_lc = LinearCombination()
        b_lc.add_term(b_vars[idx], 1)
        c_lc = LinearCombination()
        c_lc.add_term(product_vars[idx], 1)
        r1cs.add_constraint(a_lc, b_lc, c_lc, f"{label}_product_{idx}")

    # Constraint for the sum: (Σ p_k)·(1) = C.
    sum_lc = LinearCombination()
    for p in product_vars:
        sum_lc.add_term(p, 1)
    one_lc = LinearCombination()
    one_lc.add_term(0, 1)  # the constant 1
    c_lc = LinearCombination()
    c_lc.add_term(sum_var, 1)
    r1cs.add_constraint(sum_lc, one_lc, c_lc, f"{label}_sum")

    return sum_var


if __name__ == "__main__":
    # A = [1, 2], B = [3, 4] -> C = 1*3 + 2*4 = 11.
    w = WitnessBuilder()
    a_vars = w.alloc_many([1, 2])
    b_vars = w.alloc_many([3, 4])
    r = R1CS()
    c = matmul_cell(r, w, a_vars, b_vars, 2, 0, 0, "matmul")

    w.values[5] = 3
    w.values[6] = 8
    w.values[7] = 11

    r.check(w.values)
    print(f"correct witness: {w.values[c]} = 11, constraints: {r.num_constraints()}")

    # Wrong sum.
    w.values[7] = 12
    try:
        r.check(w.values)
        print("wrong witness: ACCEPTED (bug)")
    except AssertionError as e:
        print(f"wrong witness: REFUSED — {e}")


# ── Section 2 R1CS — purity ──────────────────────────────────────────────

def purity_constraints(r1cs, witness, rho_re, rho_im, d):
    """Add constraints for Tr(ρ^1^) = Σ_{i,j} (re_ij² + im_ij²).

    The purity term (term 5) is ℏω_ρ Tr(ρ^1^). For each entry, re² and im²
    are separate multiplications; the sum is linear.

    Returns the purity variable index.
    """
    re_vars = [[0] * d for _ in range(d)]
    im_vars = [[0] * d for _ in range(d)]
    for i in range(d):
        for j in range(d):
            re_vars[i][j] = witness.alloc(rho_re[i][j])
            im_vars[i][j] = witness.alloc(rho_im[i][j])

    sq_vars = []
    for i in range(d):
        for j in range(d):
            re = rho_re[i][j]
            im = rho_im[i][j]

            re_sq = witness.alloc(kb_reduce(re * re))
            r1cs.add_constraint(
                LinearCombination.constant(re_vars[i][j]),
                LinearCombination.constant(re_vars[i][j]),
                LinearCombination.constant(re_sq),
                f"purity_re_sq_{i}_{j}",
            )

            im_sq = witness.alloc(kb_reduce(im * im))
            r1cs.add_constraint(
                LinearCombination.constant(im_vars[i][j]),
                LinearCombination.constant(im_vars[i][j]),
                LinearCombination.constant(im_sq),
                f"purity_im_sq_{i}_{j}",
            )

            sq_vars.append(re_sq)
            sq_vars.append(im_sq)

    purity = 0
    for i in range(d):
        for j in range(d):
            purity = kb_reduce(purity + kb_reduce(rho_re[i][j] ** 2 + rho_im[i][j] ** 2))
    purity_var = witness.alloc(purity)

    sum_lc = LinearCombination()
    for v in sq_vars:
        sum_lc.add_term(v, 1)
    one_lc = LinearCombination()
    one_lc.add_term(0, 1)
    c_lc = LinearCombination()
    c_lc.add_term(purity_var, 1)
    r1cs.add_constraint(sum_lc, one_lc, c_lc, "purity_sum")

    return purity_var
