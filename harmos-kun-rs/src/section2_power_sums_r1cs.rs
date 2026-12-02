//! KUN Section 2 — R1CS for the power sums p_k = Tr(rho^k).
//!
//! One complex multiplication is four real multiplications, hence four R1CS
//! multiplication constraints. Computing rho^k takes (k-1) matrix products,
//! each of d^3 complex multiplications. The trace is a linear sum of the
//! diagonal and costs two linear constraints.
//!
//! At d=7, k=2: 4 * 7^3 = 1372 multiplication constraints, 2 * 7^2 + 2 = 100
//! linear constraints, 343 complex multiplications.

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

#[derive(Debug, Clone, PartialEq)]
pub struct PowerSumR1cs {
    pub d: usize,
    pub k: usize,
    pub muls: Vec<MulConstraint>,
    pub linears: Vec<LinearConstraint>,
}

impl PowerSumR1cs {
    pub fn mul_count(&self) -> usize { self.muls.len() }
    pub fn linear_count(&self) -> usize { self.linears.len() }
}

pub fn build(d: usize, k: usize) -> Result<PowerSumR1cs, String> {
    if d < 1 { return Err(format!("d must be >= 1; got {d}")); }
    if k < 1 { return Err(format!("k must be >= 1; got {k}")); }

    let mut muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();

    let mut prev = String::from("rho");
    for step in 2..=k {
        let cur = format!("p{step}");
        for i in 0..d {
            for j in 0..d {
                let mut re_terms: Vec<(String, f64)> = Vec::new();
                let mut im_terms: Vec<(String, f64)> = Vec::new();
                for m in 0..d {
                    let a_re = format!("{prev}_{i}_{m}_re");
                    let a_im = format!("{prev}_{i}_{m}_im");
                    let b_re = format!("rho_{m}_{j}_re");
                    let b_im = format!("rho_{m}_{j}_im");
                    let t1 = format!("t_{step}_{i}_{j}_{m}_1");
                    let t2 = format!("t_{step}_{i}_{j}_{m}_2");
                    let t3 = format!("t_{step}_{i}_{j}_{m}_3");
                    let t4 = format!("t_{step}_{i}_{j}_{m}_4");
                    muls.push(MulConstraint { out: t1.clone(), a: a_re.clone(), b: b_re.clone() });
                    muls.push(MulConstraint { out: t2.clone(), a: a_im.clone(), b: b_im.clone() });
                    muls.push(MulConstraint { out: t3.clone(), a: a_re, b: b_im });
                    muls.push(MulConstraint { out: t4.clone(), a: a_im, b: b_re });
                    re_terms.push((t1, 1.0));
                    re_terms.push((t2, -1.0));
                    im_terms.push((t3, 1.0));
                    im_terms.push((t4, 1.0));
                }
                re_terms.push((format!("{cur}_{i}_{j}_re"), -1.0));
                im_terms.push((format!("{cur}_{i}_{j}_im"), -1.0));
                linears.push(LinearConstraint { terms: re_terms, constant: 0.0 });
                linears.push(LinearConstraint { terms: im_terms, constant: 0.0 });
            }
        }
        prev = cur;
    }

    let mut trace_re: Vec<(String, f64)> = (0..d)
        .map(|i| (format!("{prev}_{i}_{i}_re"), 1.0))
        .collect();
    trace_re.push((String::from("trace_re"), -1.0));
    let mut trace_im: Vec<(String, f64)> = (0..d)
        .map(|i| (format!("{prev}_{i}_{i}_im"), 1.0))
        .collect();
    trace_im.push((String::from("trace_im"), -1.0));
    linears.push(LinearConstraint { terms: trace_re, constant: 0.0 });
    linears.push(LinearConstraint { terms: trace_im, constant: 0.0 });

    Ok(PowerSumR1cs { d, k, muls, linears })
}

pub fn witness_assignment(
    rho: &[Vec<(f64, f64)>],
    k: usize,
) -> Result<HashMap<String, f64>, String> {
    let d = rho.len();
    if d == 0 { return Err(String::from("rho must be non-empty")); }
    for row in rho {
        if row.len() != d {
            return Err(format!("rho must be square; got {} columns for d={d}", row.len()));
        }
    }
    if k < 1 { return Err(format!("k must be >= 1; got {k}")); }

    let mut w: HashMap<String, f64> = HashMap::new();
    for i in 0..d {
        for j in 0..d {
            w.insert(format!("rho_{i}_{j}_re"), rho[i][j].0);
            w.insert(format!("rho_{i}_{j}_im"), rho[i][j].1);
        }
    }

    let mut prev: Vec<Vec<(f64, f64)>> = rho.to_vec();
    for step in 2..=k {
        let mut nxt: Vec<Vec<(f64, f64)>> = vec![vec![(0.0, 0.0); d]; d];
        for i in 0..d {
            for j in 0..d {
                let mut s_re = 0.0f64;
                let mut s_im = 0.0f64;
                for m in 0..d {
                    let (a_re, a_im) = prev[i][m];
                    let (b_re, b_im) = rho[m][j];
                    w.insert(format!("t_{step}_{i}_{j}_{m}_1"), a_re * b_re);
                    w.insert(format!("t_{step}_{i}_{j}_{m}_2"), a_im * b_im);
                    w.insert(format!("t_{step}_{i}_{j}_{m}_3"), a_re * b_im);
                    w.insert(format!("t_{step}_{i}_{j}_{m}_4"), a_im * b_re);
                    s_re += a_re * b_re - a_im * b_im;
                    s_im += a_re * b_im + a_im * b_re;
                }
                nxt[i][j] = (s_re, s_im);
                w.insert(format!("p{step}_{i}_{j}_re"), s_re);
                w.insert(format!("p{step}_{i}_{j}_im"), s_im);
            }
        }
        prev = nxt;
    }

    let mut trace_re = 0.0f64;
    let mut trace_im = 0.0f64;
    for i in 0..d {
        trace_re += prev[i][i].0;
        trace_im += prev[i][i].1;
    }
    w.insert(String::from("trace_re"), trace_re);
    w.insert(String::from("trace_im"), trace_im);
    Ok(w)
}

fn close(a: f64, b: f64, tol: f64) -> bool { (a - b).abs() <= tol }

pub fn verify_witness(
    rho: &[Vec<(f64, f64)>],
    k: usize,
    assignment: &HashMap<String, f64>,
    tol: f64,
) -> Result<bool, String> {
    let r1cs = build(rho.len(), k)?;
    for c in &r1cs.muls {
        let a = *assignment.get(&c.a).ok_or_else(|| format!("missing {}", c.a))?;
        let b = *assignment.get(&c.b).ok_or_else(|| format!("missing {}", c.b))?;
        let o = *assignment.get(&c.out).ok_or_else(|| format!("missing {}", c.out))?;
        if !close(o, a * b, tol) { return Ok(false); }
    }
    for c in &r1cs.linears {
        let mut total = 0.0f64;
        for (var, coef) in &c.terms {
            let v = *assignment.get(var).ok_or_else(|| format!("missing {var}"))?;
            total += coef * v;
        }
        if !close(total, c.constant, tol) { return Ok(false); }
    }
    Ok(true)
}

pub fn constraint_counts(d: usize, k: usize) -> Result<(usize, usize), String> {
    let r1cs = build(d, k)?;
    Ok((r1cs.mul_count(), r1cs.linear_count()))
}

pub fn complex_mul_count(d: usize, k: usize) -> Result<usize, String> {
    if d < 1 { return Err(format!("d must be >= 1; got {d}")); }
    if k < 1 { return Err(format!("k must be >= 1; got {k}")); }
    if k == 1 { return Ok(0); }
    Ok((k - 1) * d * d * d)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn identity(d: usize) -> Vec<Vec<(f64, f64)>> {
        let mut m = vec![vec![(0.0, 0.0); d]; d];
        for i in 0..d { m[i][i] = (1.0, 0.0); }
        m
    }

    #[test]
    fn counts_at_d7_k2_match_handoff() {
        let (muls, linears) = constraint_counts(7, 2).unwrap();
        assert_eq!(muls, 4 * 7 * 7 * 7);
        assert_eq!(linears, 2 * 7 * 7 + 2);
        assert_eq!(complex_mul_count(7, 2).unwrap(), 343);
    }

    #[test]
    fn identity_trace_is_dimension() {
        let rho = identity(7);
        let w = witness_assignment(&rho, 2).unwrap();
        assert!((w["trace_re"] - 7.0).abs() < 1e-12);
        assert!(w["trace_im"].abs() < 1e-12);
        assert!(verify_witness(&rho, 2, &w, 1e-9).unwrap());
    }

    #[test]
    fn zero_matrix_trace_is_zero() {
        let rho = vec![vec![(0.0, 0.0); 3]; 3];
        let w = witness_assignment(&rho, 2).unwrap();
        assert_eq!(w["trace_re"], 0.0);
        assert_eq!(w["trace_im"], 0.0);
        assert!(verify_witness(&rho, 2, &w, 1e-9).unwrap());
    }

    #[test]
    fn tampered_trace_is_rejected() {
        let rho = identity(3);
        let mut w = witness_assignment(&rho, 2).unwrap();
        w.insert(String::from("trace_re"), 99.0);
        assert!(!verify_witness(&rho, 2, &w, 1e-9).unwrap());
    }

    #[test]
    fn k1_has_no_multiplications() {
        let (muls, linears) = constraint_counts(5, 1).unwrap();
        assert_eq!(muls, 0);
        assert_eq!(linears, 2);
    }

    #[test]
    fn k3_counts_scale_linearly() {
        let (m2, _) = constraint_counts(4, 2).unwrap();
        let (m3, _) = constraint_counts(4, 3).unwrap();
        assert_eq!(m3, 2 * m2);
    }

    #[test]
    fn complex_mul_count_matches_constraint_quarter() {
        for d in 1..=6 {
            for k in 1..=4 {
                let (muls, _) = constraint_counts(d, k).unwrap();
                assert_eq!(muls, 4 * complex_mul_count(d, k).unwrap());
            }
        }
    }

    #[test]
    fn non_square_rho_is_rejected() {
        let rho = vec![vec![(1.0, 0.0), (0.0, 0.0)]];
        assert!(witness_assignment(&rho, 2).is_err());
    }

    #[test]
    fn zero_dimension_is_rejected() { assert!(build(0, 2).is_err()); }

    #[test]
    fn zero_k_is_rejected() { assert!(build(3, 0).is_err()); }
}
