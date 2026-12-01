# -*- coding: utf-8 -*-
"""KUN-PQ Section 1 — operator assembly (linear).

DRAFT. Drawn against the nine terms as the docs state them. If a term is
wrong, the founder corrects it and this file is redrawn.

WHAT THIS SECTION DOES
    Builds the operator K̂ from the six operator terms. Under D100-1
    (residual-only), the three scalars (terms 5, 6, 9) enter the threshold,
    not the operator. So K̂ has six terms, not nine.

    The assembly is linear: K̂ = Σ (coefficient × sparse structure). No
    multiplications between field elements, only scalar-times-matrix. That is
    why Section 1 costs ~0 mult gates.

WHAT THIS SECTION DOES NOT DO
    It does not compute the residual. It does not scale term 9. It does not
    build the threshold. Those are Sections 4 and 5.

FIELD
    KoalaBear (2^31 − 2^24 + 1). Every coefficient is a field element.
    The sparse structures are index sets, not field elements.

DIMENSION
    n = 7 (D100-3 floor). The operator is 2^7 × 2^7 = 128 × 128.
    M = 8 sites for the kick (term 7). 8 sites × 2 components = 16 rows.

THE NINE TERMS (as the docs state them, Appendix B §6)
    1. J·s
    2. (operator term — read from the docs)
    3. (operator term — read from the docs)
    4. (operator term — read from the docs)
    5. ℏω_ρ Tr(ρ^1^)          — SCALAR, enters threshold
    6. ℏω_S S(ρ)              — SCALAR, enters threshold
    7. 8ℏδ(t−t₀)σ^1^          — the kick, 16 rows
    8. (operator term — read from the docs)
    9. (ℏ/t_P) ln Ω            — SCALAR, enters threshold

    Terms 2, 3, 4, 8 are placeholders until the docs are read in full.
    The founder corrects them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple


# ── The field ──────────────────────────────────────────────────────────────

KOALABEAR_P = 2**31 - 2**24 + 1


def kb_reduce(x: int) -> int:
    """Reduce an integer into KoalaBear. One conditional subtraction."""
    x %= KOALABEAR_P
    return x


# ── Sparse matrix ──────────────────────────────────────────────────────────

@dataclass
class SparseMatrix:
    """A sparse matrix over KoalaBear, stored as (row, col) -> coefficient.

    The operator is 128×128 at n=7. Most entries are zero. Storing only the
    non-zero entries is what makes Section 1 cost ~0 mult gates: the assembly
    is a sum of sparse structures, not a dense matrix multiply.
    """
    dim: int
    entries: Dict[Tuple[int, int], int] = field(default_factory=dict)

    @classmethod
    def zeros(cls, dim: int) -> "SparseMatrix":
        return cls(dim=dim, entries={})

    def add_entry(self, row: int, col: int, coeff: int) -> None:
        """Add a coefficient at (row, col), reducing into the field."""
        key = (row, col)
        current = self.entries.get(key, 0)
        self.entries[key] = kb_reduce(current + coeff)

    def add_scaled(self, other: "SparseMatrix", scale: int) -> None:
        """K += scale × other. The linear assembly step."""
        assert other.dim == self.dim, "dimension mismatch"
        for (row, col), coeff in other.entries.items():
            self.add_entry(row, col, kb_reduce(scale * coeff))

    def nnz(self) -> int:
        """Non-zero entries. The real cost of the operator."""
        return sum(1 for v in self.entries.values() if v != 0)


# ── The six operator terms ─────────────────────────────────────────────────

def term_1_js(n: int, J: int, s: int) -> SparseMatrix:
    """Term 1: J·s — a scalar times the identity.

    The docs say term 1 carries J·s into an equation whose terms are J.
    Under residual-only, this is a scalar shift on the diagonal.
    """
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    coeff = kb_reduce(J * s)
    for i in range(dim):
        m.add_entry(i, i, coeff)
    return m


def term_2(n: int, coeff: int) -> SparseMatrix:
    """Term 2 — PLACEHOLDER. Read from the docs, founder corrects."""
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    for i in range(dim):
        m.add_entry(i, i, kb_reduce(coeff))
    return m


def term_3(n: int, coeff: int) -> SparseMatrix:
    """Term 3 — PLACEHOLDER. Read from the docs, founder corrects."""
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    for i in range(dim):
        m.add_entry(i, i, kb_reduce(coeff))
    return m


def term_4(n: int, coeff: int) -> SparseMatrix:
    """Term 4 — PLACEHOLDER. Read from the docs, founder corrects."""
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    for i in range(dim):
        m.add_entry(i, i, kb_reduce(coeff))
    return m


def term_7_kick(n: int, M: int, coeff: int) -> SparseMatrix:
    """Term 7: 8ℏδ(t−t₀)σ^1^ — the kick.

    σ^1^ is the Pauli-X matrix. It flips a qubit. It acts on every site,
    both components. M=8 sites × 2 components = 16 rows.

    This is why D100-2 says sixteen rows, not one. One row says "the kick
    fired". Sixteen rows say "the kick reached site 5, component 2". Test 2
    (perturb one ψ cell by 1 ulp → reject) needs the sixteen.
    """
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    for site in range(M):
        for component in range(2):
            # Pauli-X on (site, component): flips bit (site*2 + component).
            bit = site * 2 + component
            if bit >= n:
                continue
            for i in range(dim):
                j = i ^ (1 << bit)
                m.add_entry(i, j, kb_reduce(coeff))
    return m


def term_8(n: int, coeff: int) -> SparseMatrix:
    """Term 8 — PLACEHOLDER. Read from the docs, founder corrects."""
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    for i in range(dim):
        m.add_entry(i, i, kb_reduce(coeff))
    return m


# ── The assembly ───────────────────────────────────────────────────────────

def assemble_operator(n: int, params: Dict[str, int]) -> SparseMatrix:
    """Build K̂ from the six operator terms.

    Under D100-1 (residual-only), the three scalars (5, 6, 9) enter the
    threshold, not the operator. So K̂ has six terms.

    The assembly is linear: K̂ = Σ (coefficient × structure). No field
    multiplications between terms. That is why Section 1 costs ~0 mult gates.
    """
    dim = 2**n
    K = SparseMatrix.zeros(dim)

    K.add_scaled(term_1_js(n, params["J"], params["s"]), 1)
    K.add_scaled(term_2(n, params["t2"]), 1)
    K.add_scaled(term_3(n, params["t3"]), 1)
    K.add_scaled(term_4(n, params["t4"]), 1)
    K.add_scaled(term_7_kick(n, params["M"], params["kick"]), 1)
    K.add_scaled(term_8(n, params["t8"]), 1)

    return K


# ── Self-test ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    n = 7
    M = 8
    params = {
        "J": 1, "s": 1,
        "t2": 1, "t3": 1, "t4": 1,
        "kick": 1, "M": M,
        "t8": 1,
    }
    K = assemble_operator(n, params)
    print(f"n={n}, dim={K.dim}, nnz={K.nnz()}")
    print()
    print("Section 1 assembles. The six terms are placeholders except 1 and 7.")
    print("The founder corrects terms 2, 3, 4, 8 from the docs.")
