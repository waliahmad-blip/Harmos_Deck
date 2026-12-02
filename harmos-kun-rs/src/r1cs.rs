//! KUN-PQ — the R1CS constraint system.
//!
//! An R1CS is a set of constraints of the form (A·w)(B·w) = (C·w), where w
//! is the witness vector. The first element of w is always 1 (the constant).
//!
//! WHAT THIS IS
//!     The circuit. Sections 1-6 compute the math; this encodes it as
//!     constraints. Without it, nothing gets proven.
//!
//! THE MATMUL CELL
//!     C[i][j] = Σ_k A[i][k]·B[k][j]. For k=2:
//!         p_0 = A[0]·B[0]
//!         p_1 = A[1]·B[1]
//!         C   = p_0 + p_1
//!     Three constraints. The witness carries the products and the sum.
//!
//! WHY THIS SHAPE
//!     A constraint is one multiplication. The sum is a linear combination,
//!     which is free. So the matmul cell costs k multiplications, not k².

use crate::field;

/// A linear combination: Σ coeff_i · w[var_i].
#[derive(Clone, Debug, Default)]
pub struct LinearCombination {
    pub terms: Vec<(u32, u32)>, // (variable index, coefficient)
}

impl LinearCombination {
    pub fn new() -> Self {
        LinearCombination { terms: Vec::new() }
    }

    pub fn add_term(&mut self, var: u32, coeff: u32) {
        self.terms.push((var, coeff));
    }

    pub fn constant(var: u32) -> Self {
        let mut lc = LinearCombination::new();
        lc.add_term(var, 1);
        lc
    }

    /// Evaluate the linear combination against a witness.
    pub fn eval(&self, witness: &[u32]) -> u32 {
        let mut acc = 0u32;
        for &(var, coeff) in &self.terms {
            acc = field::add(acc, field::mul(coeff, witness[var as usize]));
        }
        acc
    }
}

/// One constraint: (A·w)(B·w) = (C·w).
#[derive(Clone, Debug)]
pub struct Constraint {
    pub a: LinearCombination,
    pub b: LinearCombination,
    pub c: LinearCombination,
    pub label: String,
}

/// The constraint system.
#[derive(Clone, Debug, Default)]
pub struct R1CS {
    pub constraints: Vec<Constraint>,
}

impl R1CS {
    pub fn new() -> Self {
        R1CS { constraints: Vec::new() }
    }

    pub fn add_constraint(
        &mut self,
        a: LinearCombination,
        b: LinearCombination,
        c: LinearCombination,
        label: &str,
    ) {
        self.constraints.push(Constraint {
            a, b, c,
            label: label.to_string(),
        });
    }

    /// Check every constraint against the witness.
    ///
    /// Returns Ok(()) if all hold, Err(label) if one fails. The label names
    /// the constraint, so a failure is found, not guessed.
    pub fn check(&self, witness: &[u32]) -> Result<(), String> {
        for c in &self.constraints {
            let a = c.a.eval(witness);
            let b = c.b.eval(witness);
            let cc = c.c.eval(witness);
            let lhs = field::mul(a, b);
            if lhs != cc {
                return Err(format!(
                    "constraint '{}' failed: ({})({}) = {} != {}",
                    c.label, a, b, lhs, cc
                ));
            }
        }
        Ok(())
    }

    pub fn num_constraints(&self) -> usize {
        self.constraints.len()
    }
}

/// The witness builder. Allocates variables and stores their values.
///
/// Index 0 is always the constant 1. Every other index is a variable.
#[derive(Clone, Debug)]
pub struct WitnessBuilder {
    pub values: Vec<u32>,
}

impl WitnessBuilder {
    pub fn new() -> Self {
        WitnessBuilder { values: vec![1] }
    }

    /// Allocate one variable with a value. Returns its index.
    pub fn alloc(&mut self, value: u32) -> u32 {
        let idx = self.values.len() as u32;
        self.values.push(value);
        idx
    }

    /// Allocate several variables. Returns their indices.
    pub fn alloc_many(&mut self, values: &[u32]) -> Vec<u32> {
        values.iter().map(|&v| self.alloc(v)).collect()
    }
}

/// Add the constraints for C[i][j] = Σ_k A[i][k]·B[k][j].
///
/// The witness must carry the intermediate products and the sum. This
/// function allocates them and returns the index of the sum.
///
/// The caller sets the values after allocation. The constraints are:
///     p_k = A[i][k]·B[k][j]   for each k
///     C     = Σ_k p_k
pub fn matmul_cell(
    r1cs: &mut R1CS,
    witness: &mut WitnessBuilder,
    a_vars: &[u32],
    b_vars: &[u32],
    k: usize,
    i: usize,
    j: usize,
    label: &str,
) -> u32 {
    assert_eq!(a_vars.len(), k, "a_vars must have k entries");
    assert_eq!(b_vars.len(), k, "b_vars must have k entries");

    // Allocate the products and the sum. The caller sets the values.
    let product_vars: Vec<u32> = (0..k).map(|_| witness.alloc(0)).collect();
    let sum_var = witness.alloc(0);

    // Constraint for each product: p_k = A[i][k]·B[k][j].
    for idx in 0..k {
        let mut a_lc = LinearCombination::new();
        a_lc.add_term(a_vars[idx], 1);
        let mut b_lc = LinearCombination::new();
        b_lc.add_term(b_vars[idx], 1);
        let mut c_lc = LinearCombination::new();
        c_lc.add_term(product_vars[idx], 1);
        r1cs.add_constraint(
            a_lc, b_lc, c_lc,
            &format!("{}_product_{}", label, idx),
        );
    }

    // Constraint for the sum: (Σ p_k)·(1) = C.
    let mut sum_lc = LinearCombination::new();
    for &p in &product_vars {
        sum_lc.add_term(p, 1);
    }
    let mut one_lc = LinearCombination::new();
    one_lc.add_term(0, 1); // the constant 1
    let mut c_lc = LinearCombination::new();
    c_lc.add_term(sum_var, 1);
    r1cs.add_constraint(sum_lc, one_lc, c_lc, &format!("{}_sum", label));

    sum_var
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn empty_r1cs_passes() {
        let r = R1CS::new();
        assert!(r.check(&[1]).is_ok());
    }

    #[test]
    fn one_constraint_passes() {
        // 2 * 3 = 6
        let mut w = WitnessBuilder::new();
        let a = w.alloc(2);
        let b = w.alloc(3);
        let c = w.alloc(6);
        let mut r = R1CS::new();
        r.add_constraint(
            LinearCombination::constant(a),
            LinearCombination::constant(b),
            LinearCombination::constant(c),
            "2*3=6",
        );
        assert!(r.check(&w.values).is_ok());
    }

    #[test]
    fn one_constraint_fails() {
        // 2 * 3 = 7 (wrong)
        let mut w = WitnessBuilder::new();
        let a = w.alloc(2);
        let b = w.alloc(3);
        let c = w.alloc(7);
        let mut r = R1CS::new();
        r.add_constraint(
            LinearCombination::constant(a),
            LinearCombination::constant(b),
            LinearCombination::constant(c),
            "2*3=7",
        );
        assert!(r.check(&w.values).is_err());
    }

    #[test]
    fn matmul_cell_with_correct_witness() {
        // A = [1, 2], B = [3, 4] -> C = 1*3 + 2*4 = 11.
        let mut w = WitnessBuilder::new();
        let a_vars = w.alloc_many(&[1, 2]);
        let b_vars = w.alloc_many(&[3, 4]);
        let mut r = R1CS::new();
        let c = matmul_cell(&mut r, &mut w, &a_vars, &b_vars, 2, 0, 0, "matmul");

        // The builder allocated products at indices 5, 6 and the sum at 7.
        w.values[5] = 3;  // 1*3
        w.values[6] = 8;  // 2*4
        w.values[7] = 11; // 3+8

        assert!(r.check(&w.values).is_ok());
        assert_eq!(w.values[c as usize], 11);
    }

    #[test]
    fn matmul_cell_with_wrong_witness_fails() {
        let mut w = WitnessBuilder::new();
        let a_vars = w.alloc_many(&[1, 2]);
        let b_vars = w.alloc_many(&[3, 4]);
        let mut r = R1CS::new();
        let _ = matmul_cell(&mut r, &mut w, &a_vars, &b_vars, 2, 0, 0, "matmul");

        w.values[5] = 3;
        w.values[6] = 8;
        w.values[7] = 12; // wrong sum

        assert!(r.check(&w.values).is_err());
    }

    #[test]
    fn matmul_cell_with_wrong_product_fails() {
        let mut w = WitnessBuilder::new();
        let a_vars = w.alloc_many(&[1, 2]);
        let b_vars = w.alloc_many(&[3, 4]);
        let mut r = R1CS::new();
        let _ = matmul_cell(&mut r, &mut w, &a_vars, &b_vars, 2, 0, 0, "matmul");

        w.values[5] = 4;  // wrong: 1*3 = 3, not 4
        w.values[6] = 8;
        w.values[7] = 12;

        assert!(r.check(&w.values).is_err());
    }

    #[test]
    fn matmul_cell_zero() {
        let mut w = WitnessBuilder::new();
        let a_vars = w.alloc_many(&[0, 0]);
        let b_vars = w.alloc_many(&[0, 0]);
        let mut r = R1CS::new();
        let _ = matmul_cell(&mut r, &mut w, &a_vars, &b_vars, 2, 0, 0, "matmul");

        w.values[5] = 0;
        w.values[6] = 0;
        w.values[7] = 0;

        assert!(r.check(&w.values).is_ok());
    }
}

// ── Section 2 R1CS — purity ──────────────────────────────────────────────

/// Add constraints for Tr(ρ^1^) = Σ_{i,j} (re_ij² + im_ij²).
pub fn purity_constraints(
    r1cs: &mut R1CS,
    witness: &mut WitnessBuilder,
    rho_re: &[Vec<u32>],
    rho_im: &[Vec<u32>],
    d: usize,
) -> u32 {
    let mut re_vars = vec![vec![0u32; d]; d];
    let mut im_vars = vec![vec![0u32; d]; d];
    for i in 0..d {
        for j in 0..d {
            re_vars[i][j] = witness.alloc(rho_re[i][j]);
            im_vars[i][j] = witness.alloc(rho_im[i][j]);
        }
    }

    let mut sq_vars = Vec::new();
    for i in 0..d {
        for j in 0..d {
            let re = rho_re[i][j];
            let im = rho_im[i][j];

            let re_sq = witness.alloc(field::mul(re, re));
            r1cs.add_constraint(
                LinearCombination::constant(re_vars[i][j]),
                LinearCombination::constant(re_vars[i][j]),
                LinearCombination::constant(re_sq),
                &format!("purity_re_sq_{}_{}", i, j),
            );

            let im_sq = witness.alloc(field::mul(im, im));
            r1cs.add_constraint(
                LinearCombination::constant(im_vars[i][j]),
                LinearCombination::constant(im_vars[i][j]),
                LinearCombination::constant(im_sq),
                &format!("purity_im_sq_{}_{}", i, j),
            );

            sq_vars.push(re_sq);
            sq_vars.push(im_sq);
        }
    }

    let mut purity = 0u32;
    for i in 0..d {
        for j in 0..d {
            purity = field::add(
                purity,
                field::add(
                    field::mul(rho_re[i][j], rho_re[i][j]),
                    field::mul(rho_im[i][j], rho_im[i][j]),
                ),
            );
        }
    }
    let purity_var = witness.alloc(purity);

    let mut sum_lc = LinearCombination::new();
    for &v in &sq_vars {
        sum_lc.add_term(v, 1);
    }
    let mut one_lc = LinearCombination::new();
    one_lc.add_term(0, 1);
    let mut c_lc = LinearCombination::new();
    c_lc.add_term(purity_var, 1);
    r1cs.add_constraint(sum_lc, one_lc, c_lc, "purity_sum");

    purity_var
}
