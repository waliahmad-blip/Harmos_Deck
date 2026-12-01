//! KUN-PQ Section 1 — operator assembly (linear).
//!
//! Builds K̂ from the six operator terms. Under D100-1 (residual-only), the
//! three scalars (terms 5, 6, 9) enter the threshold, not the operator. So
//! K̂ has six terms, not nine.
//!
//! The assembly is linear: K̂ = Σ (coefficient × sparse structure). No
//! multiplications between field elements, only scalar-times-matrix. That is
//! why Section 1 costs ~0 mult gates.
//!
//! TERMS 2, 3, 4, 8 ARE PLACEHOLDERS. The docs list nine terms but the
//! Python reference and this file both stub four of them until the founder
//! reads the docs in full and corrects them. Terms 1 and 7 are real.

use crate::field;
use crate::sparse::SparseMatrix;

/// Term 1: J·s — a scalar times the identity.
pub fn term_1_js(n: usize, j: u32, s: u32) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);
    let coeff = field::mul(j, s);
    for i in 0..dim {
        m.add_entry(i, i, coeff);
    }
    m
}

/// Term 2 — PLACEHOLDER. Read from the docs, founder corrects.
pub fn term_2(n: usize, coeff: u32) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);
    for i in 0..dim {
        m.add_entry(i, i, coeff);
    }
    m
}

/// Term 3 — PLACEHOLDER. Read from the docs, founder corrects.
pub fn term_3(n: usize, coeff: u32) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);
    for i in 0..dim {
        m.add_entry(i, i, coeff);
    }
    m
}

/// Term 4 — PLACEHOLDER. Read from the docs, founder corrects.
pub fn term_4(n: usize, coeff: u32) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);
    for i in 0..dim {
        m.add_entry(i, i, coeff);
    }
    m
}

/// Term 7: 8ℏδ(t−t₀)σ^1^ — the kick.
///
/// σ^1^ is the Pauli-X matrix. It flips a qubit. It acts on every site, both
/// components. M=8 sites × 2 components = 16 rows.
///
/// This is why D100-2 says sixteen rows, not one. One row says "the kick
/// fired". Sixteen rows say "the kick reached site 5, component 2". Test 2
/// (perturb one ψ cell by 1 ulp → reject) needs the sixteen.
pub fn term_7_kick(n: usize, m_sites: usize, coeff: u32) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);
    for site in 0..m_sites {
        for component in 0..2 {
            let bit = site * 2 + component;
            if bit >= n {
                continue;
            }
            for i in 0..dim {
                let j = i ^ (1usize << bit);
                m.add_entry(i, j, coeff);
            }
        }
    }
    m
}

/// Term 8 — PLACEHOLDER. Read from the docs, founder corrects.
pub fn term_8(n: usize, coeff: u32) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);
    for i in 0..dim {
        m.add_entry(i, i, coeff);
    }
    m
}

/// The parameters the assembly needs. One struct, not nine arguments.
#[derive(Clone, Debug)]
pub struct OperatorParams {
    pub j: u32,
    pub s: u32,
    pub t2: u32,
    pub t3: u32,
    pub t4: u32,
    pub kick: u32,
    pub m_sites: usize,
    pub t8: u32,
}

impl Default for OperatorParams {
    fn default() -> Self {
        OperatorParams {
            j: 1,
            s: 1,
            t2: 1,
            t3: 1,
            t4: 1,
            kick: 1,
            m_sites: 8,
            t8: 1,
        }
    }
}

/// Build K̂ from the six operator terms.
pub fn assemble_operator(n: usize, params: &OperatorParams) -> SparseMatrix {
    let dim = 1usize << n;
    let mut k = SparseMatrix::zeros(dim);

    k.add_scaled(&term_1_js(n, params.j, params.s), 1);
    k.add_scaled(&term_2(n, params.t2), 1);
    k.add_scaled(&term_3(n, params.t3), 1);
    k.add_scaled(&term_4(n, params.t4), 1);
    k.add_scaled(&term_7_kick(n, params.m_sites, params.kick), 1);
    k.add_scaled(&term_8(n, params.t8), 1);

    k
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn term_1_is_diagonal() {
        let m = term_1_js(3, 2, 3);
        assert_eq!(m.dim, 8);
        for i in 0..8 {
            assert_eq!(m.entries.get(&(i, i)).copied(), Some(6));
        }
    }

    #[test]
    fn term_7_flips_bits() {
        let m = term_7_kick(4, 2, 1);
        // 2 sites × 2 components = 4 bits flipped.
        // Each row i has an entry at i ^ (1 << bit) for each bit.
        for i in 0..16 {
            for bit in 0..4 {
                let j = i ^ (1usize << bit);
                assert_eq!(
                    m.entries.get(&(i, j)).copied(),
                    Some(1),
                    "i={} bit={}",
                    i,
                    bit
                );
            }
        }
    }

    #[test]
    fn assemble_is_deterministic() {
        let params = OperatorParams::default();
        let a = assemble_operator(3, &params);
        let b = assemble_operator(3, &params);
        assert_eq!(a.sorted_entries(), b.sorted_entries());
    }

    #[test]
    fn assemble_nnz_is_bounded() {
        let params = OperatorParams::default();
        let k = assemble_operator(3, &params);
        // Diagonal terms (1, 2, 3, 4, 8) collapse to one diagonal.
        // Kick adds 4 bits × 8 rows = 32 entries.
        // Total is at most 8 (diagonal) + 32 (kick) = 40.
        assert!(k.nnz() <= 40, "nnz={}", k.nnz());
    }
}
