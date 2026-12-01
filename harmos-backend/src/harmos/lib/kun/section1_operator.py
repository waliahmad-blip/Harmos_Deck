# -*- coding: utf-8 -*-
"""KUN-PQ Section 1 — operator assembly (linear).

The operator has FIVE terms: 2, 3, 4, 7, 8. Four terms enter the threshold,
not the operator: 1 (time, constant), 5 (purity), 6 (entropy), 9 (universe).

THE FIVE OPERATOR TERMS
    2. -ℏ^1^/2m ∇^1^ — periodic tridiagonal Laplacian, 3-point stencil
    3. ℏω|0⟩⟨0| + ℏω^3^|1⟩⟨1| — diagonal, rows 0 and 1 only
    4. ℏω_Σ e^{-iH₀t/ℏ} — dense witness, entries supplied
    7. 8ℏδ(t-t₀)σ^3^ — the kick, Pauli-X on M sites × 2 components
    8. ℏ(6g₁+15g₂+40g₃+150s₁+300s₂+600s₃+100a₁+300a₂) — weight,
       constant diagonal + 150σ^3^ merged with term 7

FIELD
    KoalaBear (2^31 − 2^24 + 1). Every coefficient is a field element.

DIMENSION
    n = 7 (D100-3 floor). The operator is 2^7 × 2^7 = 128 × 128.
    M = 8 sites for the kick. 8 sites × 2 components = 16 rows.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple


# ── The field ──────────────────────────────────────────────────────────────

KOALABEAR_P = 2**31 - 2**24 + 1


def kb_reduce(x: int) -> int:
    """Reduce an integer into KoalaBear."""
    return x % KOALABEAR_P


# ── Sparse matrix ──────────────────────────────────────────────────────────

@dataclass
class SparseMatrix:
    """A sparse matrix over KoalaBear, stored as (row, col) -> coefficient."""
    dim: int
    entries: Dict[Tuple[int, int], int] = field(default_factory=dict)

    @classmethod
    def zeros(cls, dim: int) -> "SparseMatrix":
        return cls(dim=dim, entries={})

    def add_entry(self, row: int, col: int, coeff: int) -> None:
        key = (row, col)
        current = self.entries.get(key, 0)
        self.entries[key] = kb_reduce(current + coeff)

    def add_scaled(self, other: "SparseMatrix", scale: int) -> None:
        assert other.dim == self.dim, "dimension mismatch"
        for (row, col), coeff in other.entries.items():
            self.add_entry(row, col, kb_reduce(scale * coeff))

    def nnz(self) -> int:
        return sum(1 for v in self.entries.values() if v != 0)


# ── The five operator terms ────────────────────────────────────────────────

def term_2_laplacian(n: int, coeff: int) -> SparseMatrix:
    """Term 2: -ℏ^1^/2m ∇^1^ — periodic tridiagonal Laplacian.

    Each state couples to its two neighbours. The 3-point stencil is the
    standard second-derivative approximation:
        (f[i-1] - 2f[i] + f[i+1]) / h²
    which as a matrix is tridiagonal with 2 on the diagonal and -1 on the
    off-diagonals, scaled by the coefficient. Periodic boundary: state 0
    couples to state dim-1 and vice versa.
    """
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    c = kb_reduce(coeff)
    for i in range(dim):
        m.add_entry(i, i, kb_reduce(2 * c))
        m.add_entry(i, (i - 1) % dim, kb_reduce(-c))
        m.add_entry(i, (i + 1) % dim, kb_reduce(-c))
    return m


def term_3_projector(n: int, w0: int, w1: int) -> SparseMatrix:
    """Term 3: ℏω|0⟩⟨0| + ℏω^3^|1⟩⟨1| — the two-level projector.

    Diagonal, rows 0 and 1 only. Every other state is zero. This is the
    term that keeps the physics low-dimensional even when the lattice N
    grows.
    """
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    if dim > 0:
        m.add_entry(0, 0, kb_reduce(w0))
    if dim > 1:
        m.add_entry(1, 1, kb_reduce(w1))
    return m


def term_4_free_evolution(n: int, entries: List[Tuple[int, int, int]]) -> SparseMatrix:
    """Term 4: ℏω_Σ e^{-iH₀t/ℏ} — the free-evolution term.

    Precomputed constant pairs off-circuit. The circuit constrains the
    matrix by unitarity; the assembly just places the supplied entries.
    Out-of-range entries are skipped, not raised.
    """
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    for row, col, coeff in entries:
        if 0 <= row < dim and 0 <= col < dim:
            m.add_entry(row, col, kb_reduce(coeff))
    return m


def term_7_kick(n: int, M: int, coeff: int) -> SparseMatrix:
    """Term 7: 8ℏδ(t-t₀)σ^3^ — the kick.

    σ^3^ is the Pauli-X matrix. It flips a qubit. It acts on every site,
    both components. M=8 sites × 2 components = 16 rows.

    This is why D100-2 says sixteen rows, not one. One row says "the kick
    fired". Sixteen rows say "the kick reached site 5, component 2". Test 2
    (perturb one ψ cell by 1 ulp → reject) needs the sixteen.
    """
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    for site in range(M):
        for component in range(2):
            bit = site * 2 + component
            if bit >= n:
                continue
            for i in range(dim):
                j = i ^ (1 << bit)
                m.add_entry(i, j, kb_reduce(coeff))
    return m


def term_8_weight(n: int, M: int, g1: int, g2: int, g3: int,
                  s1: int, s2: int, s3: int, a1: int, a2: int) -> SparseMatrix:
    """Term 8: ℏ(6g₁+15g₂+40g₃+150s₁+300s₂+600s₃+100a₁+300a₂) — the weight.

    Two pieces:
      - the constant sum, a diagonal (scalar times identity)
      - 150σ^3^, merged with term 7's kick structure

    The 150σ^3^ is merged explicitly so no one "fixes" it by removing the
    duplicate. The docs say so: "merged with term 7's 150 sigma_1
    explicitly so no one fixes it."
    """
    dim = 2**n
    m = SparseMatrix.zeros(dim)
    constant = kb_reduce(
        6 * g1 + 15 * g2 + 40 * g3
        + 150 * s1 + 300 * s2 + 600 * s3
        + 100 * a1 + 300 * a2
    )
    for i in range(dim):
        m.add_entry(i, i, constant)
    kick = term_7_kick(n, M, 150)
    m.add_scaled(kick, 1)
    return m


# ── The assembly ───────────────────────────────────────────────────────────

def assemble_operator(n: int, params: Dict[str, int]) -> SparseMatrix:
    """Build K̂ from the five operator terms.

    Under D100-1 (residual-only), four terms enter the threshold, not the
    operator: term 1 (time, constant), term 5 (purity), term 6 (entropy),
    term 9 (universe). So K̂ has five terms: 2, 3, 4, 7, 8.

    The assembly is linear: K̂ = Σ (coefficient × structure). No field
    multiplications between terms. That is why Section 1 costs ~0 mult gates.
    """
    dim = 2**n
    K = SparseMatrix.zeros(dim)

    K.add_scaled(term_2_laplacian(n, params["laplacian_coeff"]), 1)
    K.add_scaled(term_3_projector(n, params["w0"], params["w1"]), 1)
    K.add_scaled(term_4_free_evolution(n, params.get("free_entries", [])), 1)
    K.add_scaled(term_7_kick(n, params["m_sites"], params["kick"]), 1)
    K.add_scaled(term_8_weight(
        n, params["m_sites"],
        params["g1"], params["g2"], params["g3"],
        params["s1"], params["s2"], params["s3"],
        params["a1"], params["a2"],
    ), 1)

    return K


if __name__ == "__main__":
    params = {
        "laplacian_coeff": 1, "w0": 1, "w1": 2, "free_entries": [],
        "kick": 1, "m_sites": 8,
        "g1": 1, "g2": 1, "g3": 1, "s1": 1, "s2": 1, "s3": 1,
        "a1": 1, "a2": 1,
    }
    K = assemble_operator(7, params)
    print(f"n=7, dim={K.dim}, nnz={K.nnz()}")
