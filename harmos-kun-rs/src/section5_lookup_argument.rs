//! KUN Section 5 — the lookup argument (exact-cover grand-product fold).
//!
//!     N = 2^limb_bits slots, table entry t_j = j.
//!     Z_0 = 1
//!     Z_{j+1} * (beta + j) = Z_j * (beta + f_j)
//!     Z_N = 1
//!
//! f_j = limb_j for j < k (free linear tie), leftover table entries after.
//! Z_N = 1 forces {f_j} = {0..N-1} whp, so every limb is in the table.
//!
//! Accounting: N mult (Z_j * f_j), N+1+k linear. At limb_bits=4: 16 mult
//! for up to 16 queries — 4x cheaper than bit decomposition at n=64.

use std::collections::HashMap;

#[derive(Debug, Clone, PartialEq)]
pub struct MulConstraint {
    pub out: String,
    pub a: String,
    pub b: String,
}

#[derive(Debug, Clone, PartialEq)]
pub struct LinearConstraint {
    pub terms: Vec<(String, f64)>,
    pub constant: f64,
}

fn check_limb(limb_bits: usize) -> Result<(), String> {
    if limb_bits < 1 || limb_bits > 12 {
        return Err(format!("limb_bits must be in [1, 12]; got {limb_bits}"));
    }
    Ok(())
}

fn check_k(k: usize, n_slots: usize) -> Result<(), String> {
    if k < 1 || k > n_slots {
        return Err(format!("k must be in [1, {n_slots}]; got {k}"));
    }
    Ok(())
}

pub fn build_lookup_argument_r1cs(
    limb_bits: usize,
    k: usize,
    beta: f64,
) -> Result<(Vec<MulConstraint>, Vec<LinearConstraint>), String> {
    check_limb(limb_bits)?;
    let n_slots = 1usize << limb_bits;
    check_k(k, n_slots)?;

    let mut muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();

    for j in 0..n_slots {
        muls.push(MulConstraint {
            out: format!("p_{j}"),
            a: format!("z_{j}"),
            b: format!("f_{j}"),
        });
    }

    for j in 0..k {
        linears.push(LinearConstraint {
            terms: vec![(format!("f_{j}"), 1.0), (format!("limb_{j}"), -1.0)],
            constant: 0.0,
        });
    }

    for j in 0..n_slots {
        let c = beta + j as f64;
        linears.push(LinearConstraint {
            terms: vec![
                (format!("z_{}", j + 1), c),
                (format!("z_{j}"), -beta),
                (format!("p_{j}"), -1.0),
            ],
            constant: 0.0,
        });
    }

    linears.push(LinearConstraint {
        terms: vec![(String::from("z_last"), 1.0)],
        constant: 1.0,
    });

    Ok((muls, linears))
}

pub fn leftover_table(limbs: &[usize], limb_bits: usize) -> Result<Vec<usize>, String> {
    check_limb(limb_bits)?;
    let n = 1usize << limb_bits;
    let mut seen = vec![false; n];
    for l in limbs {
        if *l >= n {
            return Err(format!("limb {l} outside [0, {n})"));
        }
        if seen[*l] {
            return Err(format!("duplicate limb {l}; exact cover impossible"));
        }
        seen[*l] = true;
    }
    Ok((0..n).filter(|j| !seen[*j]).collect())
}

pub fn witness_assignment(
    limbs: &[usize],
    limb_bits: usize,
    beta: f64,
) -> Result<HashMap<String, f64>, String> {
    check_limb(limb_bits)?;
    let n_slots = 1usize << limb_bits;
    let k = limbs.len();
    check_k(k, n_slots)?;
    let leftover = leftover_table(limbs, limb_bits)?;
    let fseq: Vec<usize> = limbs.iter().copied().chain(leftover).collect();

    let mut w: HashMap<String, f64> = HashMap::new();
    for (j, limb) in limbs.iter().enumerate() {
        w.insert(format!("limb_{j}"), *limb as f64);
    }
    for (j, f) in fseq.iter().enumerate() {
        w.insert(format!("f_{j}"), *f as f64);
    }

    let mut z = 1.0f64;
    w.insert(String::from("z_0"), z);
    for (j, f) in fseq.iter().enumerate() {
        let p = z * (*f as f64);
        w.insert(format!("p_{j}"), p);
        z = z * (beta + *f as f64) / (beta + j as f64);
        w.insert(format!("z_{}", j + 1), z);
    }
    w.insert(String::from("z_last"), z);
    Ok(w)
}

fn close_rel(a: f64, b: f64, tol: f64) -> bool {
    let scale = 1.0f64.max(a.abs()).max(b.abs());
    (a - b).abs() <= tol * scale
}

pub fn verify_witness(
    limb_bits: usize,
    k: usize,
    beta: f64,
    assignment: &HashMap<String, f64>,
    tol: f64,
) -> Result<bool, String> {
    check_limb(limb_bits)?;
    let n_slots = 1usize << limb_bits;
    check_k(k, n_slots)?;

    for j in 0..n_slots {
        let p = *assignment.get(&format!("p_{j}")).ok_or("missing p")?;
        let zj = *assignment.get(&format!("z_{j}")).ok_or("missing z")?;
        let fj = *assignment.get(&format!("f_{j}")).ok_or("missing f")?;
        if !close_rel(p, zj * fj, tol) {
            return Ok(false);
        }
    }

    for j in 0..k {
        let f = *assignment.get(&format!("f_{j}")).ok_or("missing f")?;
        let l = *assignment.get(&format!("limb_{j}")).ok_or("missing limb")?;
        if !close_rel(f, l, tol) {
            return Ok(false);
        }
    }

    for j in 0..n_slots {
        let lhs = assignment[&format!("z_{}", j + 1)] * (beta + j as f64);
        let rhs = beta * assignment[&format!("z_{j}")] + assignment[&format!("p_{j}")];
        if !close_rel(lhs, rhs, tol) {
            return Ok(false);
        }
    }

    let z_last = *assignment.get("z_last").ok_or("missing z_last")?;
    Ok(close_rel(z_last, 1.0, tol))
}

pub fn constraint_counts(limb_bits: usize) -> Result<(usize, usize), String> {
    check_limb(limb_bits)?;
    let n = 1usize << limb_bits;
    Ok((n, n + 1))
}

pub fn full_constraint_counts(limb_bits: usize, k: usize) -> Result<(usize, usize), String> {
    check_limb(limb_bits)?;
    let n = 1usize << limb_bits;
    check_k(k, n)?;
    Ok((n, n + 1 + k))
}

pub fn honest_lookup_totals(n_bits: usize, limb_bits: usize) -> Result<(usize, usize, usize), String> {
    if n_bits < 1 {
        return Err(format!("n_bits must be >= 1; got {n_bits}"));
    }
    check_limb(limb_bits)?;
    let n_slots = 1usize << limb_bits;
    let k = (n_bits + limb_bits - 1) / limb_bits;
    if k > n_slots {
        return Err(format!("k={k} exceeds table size {n_slots}; increase limb_bits"));
    }
    let (m, l) = full_constraint_counts(limb_bits, k)?;
    Ok((m, l, n_slots))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn counts_at_b4() {
        let (muls, linears) = constraint_counts(4).unwrap();
        assert_eq!(muls, 16);
        assert_eq!(linears, 17);
    }

    #[test]
    fn full_counts_at_b4_k8() {
        let (muls, linears) = full_constraint_counts(4, 8).unwrap();
        assert_eq!(muls, 16);
        assert_eq!(linears, 25);
    }

    #[test]
    fn honest_totals_at_n64_b4() {
        let (muls, linears, slots) = honest_lookup_totals(64, 4).unwrap();
        assert_eq!(muls, 16);
        assert_eq!(slots, 16);
        assert!(linears > 16);
    }

    #[test]
    fn lookup_beats_bit_at_b4_n64() {
        let (muls, _, _) = honest_lookup_totals(64, 4).unwrap();
        assert!(muls < 64);
    }

    #[test]
    fn bit_beats_lookup_at_b8_n64() {
        let (muls, _, _) = honest_lookup_totals(64, 8).unwrap();
        assert!(muls > 64);
    }

    #[test]
    fn valid_exact_cover_folds_to_one() {
        let limbs = vec![3usize, 7, 0, 15, 1, 2, 13, 5];
        let w = witness_assignment(&limbs, 4, 3.0).unwrap();
        assert!(verify_witness(4, 8, 3.0, &w, 1e-6).unwrap());
    }

    #[test]
    fn full_cover_no_leftover() {
        let limbs: Vec<usize> = (0..16).collect();
        let w = witness_assignment(&limbs, 4, 3.0).unwrap();
        assert!(verify_witness(4, 16, 3.0, &w, 1e-6).unwrap());
    }

    #[test]
    fn out_of_table_limb_is_rejected() {
        assert!(witness_assignment(&[16usize], 4, 3.0).is_err());
    }

    #[test]
    fn duplicate_limbs_are_rejected() {
        assert!(witness_assignment(&[3usize, 3], 4, 3.0).is_err());
    }

    #[test]
    fn tampered_z_is_rejected() {
        let limbs = vec![3usize, 7, 0, 15];
        let mut w = witness_assignment(&limbs, 4, 3.0).unwrap();
        w.insert(String::from("z_last"), 42.0);
        assert!(!verify_witness(4, 4, 3.0, &w, 1e-6).unwrap());
    }

    #[test]
    fn tampered_f_breaks_limb_tie() {
        let limbs = vec![3usize, 7, 0, 15];
        let mut w = witness_assignment(&limbs, 4, 3.0).unwrap();
        w.insert(String::from("f_0"), 9.0);
        assert!(!verify_witness(4, 4, 3.0, &w, 1e-6).unwrap());
    }

    #[test]
    fn zero_limb_bits_rejected() {
        assert!(constraint_counts(0).is_err());
    }

    #[test]
    fn k_exceeding_slots_rejected() {
        assert!(full_constraint_counts(2, 5).is_err());
    }
}
