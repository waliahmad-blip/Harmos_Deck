//! Sparse matrix over KoalaBear.
//!
//! The operator is 128×128 at n=7. Most entries are zero. Storing only the
//! non-zero entries is what makes Section 1 cost ~0 mult gates: the assembly
//! is a sum of sparse structures, not a dense matrix multiply.

use std::collections::HashMap;

use crate::field;

/// A sparse matrix over KoalaBear, stored as (row, col) -> coefficient.
#[derive(Clone, Debug)]
pub struct SparseMatrix {
    pub dim: usize,
    pub entries: HashMap<(usize, usize), u32>,
}

impl SparseMatrix {
    pub fn zeros(dim: usize) -> Self {
        SparseMatrix {
            dim,
            entries: HashMap::new(),
        }
    }

    /// Add a coefficient at (row, col), reducing into the field.
    pub fn add_entry(&mut self, row: usize, col: usize, coeff: u32) {
        let key = (row, col);
        let current = self.entries.get(&key).copied().unwrap_or(0);
        self.entries.insert(key, field::add(current, coeff));
    }

    /// K += scale × other. The linear assembly step.
    pub fn add_scaled(&mut self, other: &SparseMatrix, scale: u32) {
        assert_eq!(other.dim, self.dim, "dimension mismatch");
        for (&(row, col), &coeff) in other.entries.iter() {
            self.add_entry(row, col, field::mul(scale, coeff));
        }
    }

    /// Non-zero entries. The real cost of the operator.
    pub fn nnz(&self) -> usize {
        self.entries.values().filter(|&&v| v != 0).count()
    }

    /// Entries as a sorted vector, for deterministic output.
    pub fn sorted_entries(&self) -> Vec<(usize, usize, u32)> {
        let mut v: Vec<(usize, usize, u32)> = self
            .entries
            .iter()
            .filter(|(_, &c)| c != 0)
            .map(|(&(r, c), &coeff)| (r, c, coeff))
            .collect();
        v.sort();
        v
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn zeros_has_no_entries() {
        let m = SparseMatrix::zeros(8);
        assert_eq!(m.nnz(), 0);
    }

    #[test]
    fn add_entry_accumulates() {
        let mut m = SparseMatrix::zeros(8);
        m.add_entry(0, 0, 5);
        m.add_entry(0, 0, 3);
        assert_eq!(m.entries.get(&(0, 0)).copied(), Some(8));
    }

    #[test]
    fn add_entry_wraps_at_prime() {
        let mut m = SparseMatrix::zeros(8);
        m.add_entry(0, 0, (field::P - 1) as u32);
        m.add_entry(0, 0, 1);
        assert_eq!(m.entries.get(&(0, 0)).copied(), Some(0));
    }

    #[test]
    fn add_scaled_multiplies() {
        let mut a = SparseMatrix::zeros(8);
        a.add_entry(1, 2, 10);
        let mut b = SparseMatrix::zeros(8);
        b.add_scaled(&a, 3);
        assert_eq!(b.entries.get(&(1, 2)).copied(), Some(30));
    }

    #[test]
    fn nnz_ignores_zero_entries() {
        let mut m = SparseMatrix::zeros(8);
        m.add_entry(0, 0, 5);
        m.add_entry(1, 1, 0);
        assert_eq!(m.nnz(), 1);
    }
}
