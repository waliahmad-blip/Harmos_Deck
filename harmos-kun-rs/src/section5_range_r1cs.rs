//! KUN Section 5 — R1CS for fixed-point range discipline.
//!
//! Three ways to prove 0 <= v < 2^n_bits:
//!
//! 1. Bit decomposition: n boolean constraints, n+1 linear.
//! 2. Limb decomposition with boolean per limb: n mult, n+k+1 linear, k lookups.
//! 3. Limb decomposition with lookup: 0 mult, 1 linear, k lookups.
//!
//! At n=64: bit 64/65, limb(8) 64/73/8, lookup(8) 0/1/8 + lookup argument.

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

fn check_n(n_bits: usize) -> Result<(), String> {
    if n_bits < 1 { return Err(format!("n_bits must be >= 1; got {n_bits}")); }
    Ok(())
}

fn check_limb(limb_bits: usize) -> Result<(), String> {
    if limb_bits < 1 { return Err(format!("limb_bits must be >= 1; got {limb_bits}")); }
    Ok(())
}

fn limb_count(n_bits: usize, limb_bits: usize) -> usize {
    (n_bits + limb_bits - 1) / limb_bits
}

pub fn build_range_r1cs(
    n_bits: usize,
) -> Result<(Vec<MulConstraint>, Vec<LinearConstraint>), String> {
    check_n(n_bits)?;
    let mut muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();
    for i in 0..n_bits {
        let t = format!("t_bit_{i}");
        muls.push(MulConstraint { out: t.clone(), a: format!("bit_{i}"), b: format!("bit_{i}") });
        linears.push(LinearConstraint {
            terms: vec![(t, 1.0), (format!("bit_{i}"), -1.0)],
            constant: 0.0,
        });
    }
    let mut terms: Vec<(String, f64)> = (0..n_bits)
        .map(|i| (format!("bit_{i}"), (1u128 << i) as f64))
        .collect();
    terms.push((String::from("v"), -1.0));
    linears.push(LinearConstraint { terms, constant: 0.0 });
    Ok((muls, linears))
}

pub fn build_limb_range_r1cs(
    n_bits: usize,
    limb_bits: usize,
) -> Result<(Vec<MulConstraint>, Vec<LinearConstraint>, usize), String> {
    check_n(n_bits)?;
    check_limb(limb_bits)?;
    let k = limb_count(n_bits, limb_bits);
    let mut muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();
    for j in 0..k {
        for i in 0..limb_bits {
            let t = format!("t_bit_{j}_{i}");
            muls.push(MulConstraint {
                out: t.clone(),
                a: format!("bit_{j}_{i}"),
                b: format!("bit_{j}_{i}"),
            });
            linears.push(LinearConstraint {
                terms: vec![(t, 1.0), (format!("bit_{j}_{i}"), -1.0)],
                constant: 0.0,
            });
        }
        let mut terms: Vec<(String, f64)> = (0..limb_bits)
            .map(|i| (format!("bit_{j}_{i}"), (1u128 << i) as f64))
            .collect();
        terms.push((format!("limb_{j}"), -1.0));
        linears.push(LinearConstraint { terms, constant: 0.0 });
    }
    let mut terms: Vec<(String, f64)> = (0..k)
        .map(|j| (format!("limb_{j}"), (1u128 << (limb_bits * j)) as f64))
        .collect();
    terms.push((String::from("v"), -1.0));
    linears.push(LinearConstraint { terms, constant: 0.0 });
    Ok((muls, linears, k))
}

pub fn build_lookup_range_r1cs(
    n_bits: usize,
    limb_bits: usize,
) -> Result<(Vec<MulConstraint>, Vec<LinearConstraint>, usize), String> {
    check_n(n_bits)?;
    check_limb(limb_bits)?;
    let k = limb_count(n_bits, limb_bits);
    let muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();
    let mut terms: Vec<(String, f64)> = (0..k)
        .map(|j| (format!("limb_{j}"), (1u128 << (limb_bits * j)) as f64))
        .collect();
    terms.push((String::from("v"), -1.0));
    linears.push(LinearConstraint { terms, constant: 0.0 });
    Ok((muls, linears, k))
}

pub fn witness_assignment(value: u128, n_bits: usize) -> Result<HashMap<String, i128>, String> {
    check_n(n_bits)?;
    if value >= (1u128 << n_bits) {
        return Err(format!("value must be < 2^{n_bits}; got {value}"));
    }
    let mut w: HashMap<String, i128> = HashMap::new();
    w.insert(String::from("v"), value as i128);
    for i in 0..n_bits {
        let b = ((value >> i) & 1) as i128;
        w.insert(format!("bit_{i}"), b);
        w.insert(format!("t_bit_{i}"), b);
    }
    Ok(w)
}

pub fn limb_witness_assignment(
    value: u128,
    n_bits: usize,
    limb_bits: usize,
) -> Result<HashMap<String, i128>, String> {
    check_n(n_bits)?;
    check_limb(limb_bits)?;
    if value >= (1u128 << n_bits) {
        return Err(format!("value must be < 2^{n_bits}; got {value}"));
    }
    let k = limb_count(n_bits, limb_bits);
    let mask = (1u128 << limb_bits) - 1;
    let mut w: HashMap<String, i128> = HashMap::new();
    w.insert(String::from("v"), value as i128);
    for j in 0..k {
        let limb = (value >> (limb_bits * j)) & mask;
        w.insert(format!("limb_{j}"), limb as i128);
        for i in 0..limb_bits {
            let b = ((limb >> i) & 1) as i128;
            w.insert(format!("bit_{j}_{i}"), b);
            w.insert(format!("t_bit_{j}_{i}"), b);
        }
    }
    Ok(w)
}

pub fn lookup_witness_assignment(
    value: u128,
    n_bits: usize,
    limb_bits: usize,
) -> Result<HashMap<String, i128>, String> {
    check_n(n_bits)?;
    check_limb(limb_bits)?;
    if value >= (1u128 << n_bits) {
        return Err(format!("value must be < 2^{n_bits}; got {value}"));
    }
    let k = limb_count(n_bits, limb_bits);
    let mask = (1u128 << limb_bits) - 1;
    let mut w: HashMap<String, i128> = HashMap::new();
    w.insert(String::from("v"), value as i128);
    for j in 0..k {
        w.insert(format!("limb_{j}"), ((value >> (limb_bits * j)) & mask) as i128);
    }
    Ok(w)
}

fn close(a: f64, b: f64, tol: f64) -> bool { (a - b).abs() <= tol }

pub fn verify_witness(
    value: u128,
    n_bits: usize,
    assignment: &HashMap<String, i128>,
    tol: f64,
) -> Result<bool, String> {
    if value >= (1u128 << n_bits) { return Ok(false); }
    let (muls, linears) = build_range_r1cs(n_bits)?;
    for c in &muls {
        let a = *assignment.get(&c.a).ok_or_else(|| format!("missing {}", c.a))?;
        let b = *assignment.get(&c.b).ok_or_else(|| format!("missing {}", c.b))?;
        let o = *assignment.get(&c.out).ok_or_else(|| format!("missing {}", c.out))?;
        if !close(o as f64, (a * b) as f64, tol) { return Ok(false); }
    }
    for c in &linears {
        let mut total: i128 = 0;
        for (var, coef) in &c.terms {
            let v = *assignment.get(var).ok_or_else(|| format!("missing {var}"))?;
            total += (*coef as i128) * v;
        }
        if !close(total as f64, c.constant, tol) { return Ok(false); }
    }
    Ok(true)
}

pub fn verify_limb_witness(
    value: u128,
    n_bits: usize,
    limb_bits: usize,
    assignment: &HashMap<String, i128>,
    tol: f64,
) -> Result<bool, String> {
    if value >= (1u128 << n_bits) { return Ok(false); }
    let (muls, linears, _) = build_limb_range_r1cs(n_bits, limb_bits)?;
    for c in &muls {
        let a = *assignment.get(&c.a).ok_or_else(|| format!("missing {}", c.a))?;
        let b = *assignment.get(&c.b).ok_or_else(|| format!("missing {}", c.b))?;
        let o = *assignment.get(&c.out).ok_or_else(|| format!("missing {}", c.out))?;
        if !close(o as f64, (a * b) as f64, tol) { return Ok(false); }
    }
    for c in &linears {
        let mut total: i128 = 0;
        for (var, coef) in &c.terms {
            let v = *assignment.get(var).ok_or_else(|| format!("missing {var}"))?;
            total += (*coef as i128) * v;
        }
        if !close(total as f64, c.constant, tol) { return Ok(false); }
    }
    Ok(true)
}

pub fn verify_lookup_witness(
    value: u128,
    n_bits: usize,
    limb_bits: usize,
    assignment: &HashMap<String, i128>,
    tol: f64,
) -> Result<bool, String> {
    if value >= (1u128 << n_bits) { return Ok(false); }
    let k = limb_count(n_bits, limb_bits);
    for j in 0..k {
        let limb = *assignment.get(&format!("limb_{j}")).ok_or_else(|| format!("missing limb_{j}"))?;
        if limb < 0 || limb >= (1i128 << limb_bits) { return Ok(false); }
    }
    let mut total: i128 = 0;
    for j in 0..k {
        let limb = *assignment.get(&format!("limb_{j}")).ok_or_else(|| format!("missing limb_{j}"))?;
        total += limb * (1i128 << (limb_bits * j));
    }
    Ok(close(total as f64, value as f64, tol))
}

pub fn constraint_counts(n_bits: usize) -> Result<(usize, usize), String> {
    let (muls, linears) = build_range_r1cs(n_bits)?;
    Ok((muls.len(), linears.len()))
}

pub fn limb_constraint_counts(n_bits: usize, limb_bits: usize) -> Result<(usize, usize, usize), String> {
    let (muls, linears, k) = build_limb_range_r1cs(n_bits, limb_bits)?;
    Ok((muls.len(), linears.len(), k))
}

pub fn lookup_constraint_counts(n_bits: usize, limb_bits: usize) -> Result<(usize, usize, usize), String> {
    let (muls, linears, k) = build_lookup_range_r1cs(n_bits, limb_bits)?;
    Ok((muls.len(), linears.len(), k))
}

pub fn lookup_count(n_bits: usize, limb_bits: usize) -> Result<usize, String> {
    check_n(n_bits)?;
    check_limb(limb_bits)?;
    Ok(limb_count(n_bits, limb_bits))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bit_counts_at_n64() {
        let (muls, linears) = constraint_counts(64).unwrap();
        assert_eq!(muls, 64);
        assert_eq!(linears, 65);
    }

    #[test]
    fn limb_counts_at_n64_l8() {
        let (muls, linears, k) = limb_constraint_counts(64, 8).unwrap();
        assert_eq!(muls, 64);
        assert_eq!(linears, 73);
        assert_eq!(k, 8);
    }

    #[test]
    fn lookup_counts_at_n64_l8() {
        let (muls, linears, k) = lookup_constraint_counts(64, 8).unwrap();
        assert_eq!(muls, 0);
        assert_eq!(linears, 1);
        assert_eq!(k, 8);
    }

    #[test]
    fn lookup_is_cheaper_than_bit() {
        let (bit_muls, _) = constraint_counts(64).unwrap();
        let (lookup_muls, _, k) = lookup_constraint_counts(64, 8).unwrap();
        assert!(lookup_muls + 3 * k < bit_muls);
    }

    #[test]
    fn zero_verifies() {
        let w = witness_assignment(0, 64).unwrap();
        assert!(verify_witness(0, 64, &w, 0.0).unwrap());
    }

    #[test]
    fn max_verifies() {
        let max = (1u128 << 64) - 1;
        let w = witness_assignment(max, 64).unwrap();
        assert!(verify_witness(max, 64, &w, 0.0).unwrap());
    }

    #[test]
    fn out_of_range_rejected() {
        assert!(witness_assignment(1u128 << 64, 64).is_err());
    }

    #[test]
    fn limb_zero_verifies() {
        let w = limb_witness_assignment(0, 64, 8).unwrap();
        assert!(verify_limb_witness(0, 64, 8, &w, 0.0).unwrap());
    }

    #[test]
    fn limb_max_verifies() {
        let max = (1u128 << 64) - 1;
        let w = limb_witness_assignment(max, 64, 8).unwrap();
        assert!(verify_limb_witness(max, 64, 8, &w, 0.0).unwrap());
    }

    #[test]
    fn lookup_zero_verifies() {
        let w = lookup_witness_assignment(0, 64, 8).unwrap();
        assert!(verify_lookup_witness(0, 64, 8, &w, 0.0).unwrap());
    }

    #[test]
    fn lookup_max_verifies() {
        let max = (1u128 << 64) - 1;
        let w = lookup_witness_assignment(max, 64, 8).unwrap();
        assert!(verify_lookup_witness(max, 64, 8, &w, 0.0).unwrap());
    }

    #[test]
    fn n1_trivial() {
        let (muls, linears) = constraint_counts(1).unwrap();
        assert_eq!(muls, 1);
        assert_eq!(linears, 2);
    }

    #[test]
    fn zero_n_rejected() {
        assert!(build_range_r1cs(0).is_err());
    }

    #[test]
    fn zero_limb_rejected() {
        assert!(build_limb_range_r1cs(64, 0).is_err());
    }
}
