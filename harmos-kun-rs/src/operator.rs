//! KUN-PQ Section 1 — operator assembly (linear).
//!
//! The operator has FIVE terms: 2, 3, 4, 7, 8. Four terms enter the
//! threshold, not the operator: 1 (time, constant), 5 (purity), 6 (entropy),
//! 9 (universe).

use crate::field;
use crate::sparse::SparseMatrix;

/// Term 2: -ℏ^1^/2m ∇^1^ — periodic tridiagonal Laplacian.
pub fn term_2_laplacian(n: usize, coeff: u32) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);
    let c = coeff;
    for i in 0..dim {
        m.add_entry(i, i, field::add(c, c));
        m.add_entry(i, (i + dim - 1) % dim, field::neg(c));
        m.add_entry(i, (i + 1) % dim, field::neg(c));
    }
    m
}

/// Term 3: ℏω|0⟩⟨0| + ℏω^3^|1⟩⟨1| — diagonal, rows 0 and 1 only.
pub fn term_3_projector(n: usize, w0: u32, w1: u32) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);
    if dim > 0 {
        m.add_entry(0, 0, w0);
    }
    if dim > 1 {
        m.add_entry(1, 1, w1);
    }
    m
}

/// Term 4: ℏω_Σ e^{-iH₀t/ℏ} — dense witness, entries supplied.
pub fn term_4_free_evolution(n: usize, entries: &[(usize, usize, u32)]) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);
    for &(row, col, coeff) in entries {
        if row < dim && col < dim {
            m.add_entry(row, col, coeff);
        }
    }
    m
}

/// Term 7: 8ℏδ(t-t₀)σ^3^ — the kick, Pauli-X on M sites × 2 components.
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

/// Term 8: ℏ(6g₁+15g₂+40g₃+150s₁+300s₂+600s₃+100a₁+300a₂) — the weight.
pub fn term_8_weight(
    n: usize,
    m_sites: usize,
    g1: u32, g2: u32, g3: u32,
    s1: u32, s2: u32, s3: u32,
    a1: u32, a2: u32,
) -> SparseMatrix {
    let dim = 1usize << n;
    let mut m = SparseMatrix::zeros(dim);

    let mut constant = 0u32;
    constant = field::add(constant, field::mul(6, g1));
    constant = field::add(constant, field::mul(15, g2));
    constant = field::add(constant, field::mul(40, g3));
    constant = field::add(constant, field::mul(150, s1));
    constant = field::add(constant, field::mul(300, s2));
    constant = field::add(constant, field::mul(600, s3));
    constant = field::add(constant, field::mul(100, a1));
    constant = field::add(constant, field::mul(300, a2));

    for i in 0..dim {
        m.add_entry(i, i, constant);
    }

    let kick = term_7_kick(n, m_sites, 150);
    m.add_scaled(&kick, 1);
    m
}

/// The parameters the assembly needs.
#[derive(Clone, Debug)]
pub struct OperatorParams {
    pub laplacian_coeff: u32,
    pub w0: u32,
    pub w1: u32,
    pub free_entries: Vec<(usize, usize, u32)>,
    pub kick: u32,
    pub m_sites: usize,
    pub g1: u32, pub g2: u32, pub g3: u32,
    pub s1: u32, pub s2: u32, pub s3: u32,
    pub a1: u32, pub a2: u32,
}

impl Default for OperatorParams {
    fn default() -> Self {
        OperatorParams {
            laplacian_coeff: 1,
            w0: 1, w1: 2,
            free_entries: Vec::new(),
            kick: 1,
            m_sites: 8,
            g1: 1, g2: 1, g3: 1,
            s1: 1, s2: 1, s3: 1,
            a1: 1, a2: 1,
        }
    }
}

/// Build K̂ from the five operator terms.
pub fn assemble_operator(n: usize, params: &OperatorParams) -> SparseMatrix {
    let dim = 1usize << n;
    let mut k = SparseMatrix::zeros(dim);

    k.add_scaled(&term_2_laplacian(n, params.laplacian_coeff), 1);
    k.add_scaled(&term_3_projector(n, params.w0, params.w1), 1);
    k.add_scaled(&term_4_free_evolution(n, &params.free_entries), 1);
    k.add_scaled(&term_7_kick(n, params.m_sites, params.kick), 1);
    k.add_scaled(&term_8_weight(
        n, params.m_sites,
        params.g1, params.g2, params.g3,
        params.s1, params.s2, params.s3,
        params.a1, params.a2,
    ), 1);

    k
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn term_2_is_tridiagonal() {
        let m = term_2_laplacian(3, 1);
        assert_eq!(m.dim, 8);
        for i in 0..8 {
            assert_eq!(m.entries.get(&(i, i)).copied(), Some(2));
            assert_eq!(m.entries.get(&(i, (i + 7) % 8)).copied(), Some(field::neg(1)));
            assert_eq!(m.entries.get(&(i, (i + 1) % 8)).copied(), Some(field::neg(1)));
        }
    }

    #[test]
    fn term_3_is_two_rows() {
        let m = term_3_projector(3, 5, 7);
        assert_eq!(m.entries.get(&(0, 0)).copied(), Some(5));
        assert_eq!(m.entries.get(&(1, 1)).copied(), Some(7));
        assert_eq!(m.entries.get(&(2, 2)).copied(), None);
    }

    #[test]
    fn term_7_flips_bits() {
        let m = term_7_kick(4, 2, 1);
        for i in 0..16 {
            for bit in 0..4 {
                let j = i ^ (1usize << bit);
                assert_eq!(m.entries.get(&(i, j)).copied(), Some(1));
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
}
