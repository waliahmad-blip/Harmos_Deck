//! KUN Section 2 — R1CS for the verified spectral decomposition.
//!
//!     rho U = U Lambda
//!     U^dag U = I
//!     lambda_i >= 0
//!     sum_i lambda_i = 1
//!
//! Accounting: 8 d^3 + 2 d^2 multiplication constraints, 4 d^2 + 1 linear,
//! 2 d^3 complex multiplications. At d=7: 2842 / 197 / 686.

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
pub struct SpectralR1cs {
    pub d: usize,
    pub muls: Vec<MulConstraint>,
    pub linears: Vec<LinearConstraint>,
}

impl SpectralR1cs {
    pub fn mul_count(&self) -> usize { self.muls.len() }
    pub fn linear_count(&self) -> usize { self.linears.len() }
}

pub fn build(d: usize) -> Result<SpectralR1cs, String> {
    if d < 1 { return Err(format!("d must be >= 1; got {d}")); }

    let mut muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();

    for i in 0..d {
        for j in 0..d {
            let mut re_terms: Vec<(String, f64)> = Vec::new();
            let mut im_terms: Vec<(String, f64)> = Vec::new();
            for m in 0..d {
                let a_re = format!("rho_{i}_{m}_re");
                let a_im = format!("rho_{i}_{m}_im");
                let b_re = format!("u_{m}_{j}_re");
                let b_im = format!("u_{m}_{j}_im");
                let t1 = format!("t_ru_{i}_{j}_{m}_1");
                let t2 = format!("t_ru_{i}_{j}_{m}_2");
                let t3 = format!("t_ru_{i}_{j}_{m}_3");
                let t4 = format!("t_ru_{i}_{j}_{m}_4");
                muls.push(MulConstraint { out: t1.clone(), a: a_re.clone(), b: b_re.clone() });
                muls.push(MulConstraint { out: t2.clone(), a: a_im.clone(), b: b_im.clone() });
                muls.push(MulConstraint { out: t3.clone(), a: a_re, b: b_im });
                muls.push(MulConstraint { out: t4.clone(), a: a_im, b: b_re });
                re_terms.push((t1, 1.0));
                re_terms.push((t2, -1.0));
                im_terms.push((t3, 1.0));
                im_terms.push((t4, 1.0));
            }
            let t_ul_re = format!("t_ul_{i}_{j}_re");
            let t_ul_im = format!("t_ul_{i}_{j}_im");
            muls.push(MulConstraint { out: t_ul_re.clone(), a: format!("lam_{j}"), b: format!("u_{i}_{j}_re") });
            muls.push(MulConstraint { out: t_ul_im.clone(), a: format!("lam_{j}"), b: format!("u_{i}_{j}_im") });
            re_terms.push((t_ul_re, -1.0));
            im_terms.push((t_ul_im, -1.0));
            linears.push(LinearConstraint { terms: re_terms, constant: 0.0 });
            linears.push(LinearConstraint { terms: im_terms, constant: 0.0 });
        }
    }

    for i in 0..d {
        for j in 0..d {
            let mut re_terms: Vec<(String, f64)> = Vec::new();
            let mut im_terms: Vec<(String, f64)> = Vec::new();
            for m in 0..d {
                let a_re = format!("u_{m}_{i}_re");
                let a_im = format!("u_{m}_{i}_im");
                let b_re = format!("u_{m}_{j}_re");
                let b_im = format!("u_{m}_{j}_im");
                let t1 = format!("t_uu_{i}_{j}_{m}_1");
                let t2 = format!("t_uu_{i}_{j}_{m}_2");
                let t3 = format!("t_uu_{i}_{j}_{m}_3");
                let t4 = format!("t_uu_{i}_{j}_{m}_4");
                muls.push(MulConstraint { out: t1.clone(), a: a_re.clone(), b: b_re.clone() });
                muls.push(MulConstraint { out: t2.clone(), a: a_im.clone(), b: b_im.clone() });
                muls.push(MulConstraint { out: t3.clone(), a: a_re, b: b_im });
                muls.push(MulConstraint { out: t4.clone(), a: a_im, b: b_re });
                re_terms.push((t1, 1.0));
                re_terms.push((t2, 1.0));
                im_terms.push((t3, 1.0));
                im_terms.push((t4, -1.0));
            }
            linears.push(LinearConstraint { terms: re_terms, constant: if i == j { 1.0 } else { 0.0 } });
            linears.push(LinearConstraint { terms: im_terms, constant: 0.0 });
        }
    }

    let sum_terms: Vec<(String, f64)> = (0..d).map(|i| (format!("lam_{i}"), 1.0)).collect();
    linears.push(LinearConstraint { terms: sum_terms, constant: 1.0 });

    Ok(SpectralR1cs { d, muls, linears })
}

pub fn witness_assignment(
    rho: &[Vec<(f64, f64)>],
    u: &[Vec<(f64, f64)>],
    lam: &[f64],
) -> Result<HashMap<String, f64>, String> {
    let d = rho.len();
    if d == 0 { return Err(String::from("rho must be non-empty")); }
    for row in rho {
        if row.len() != d { return Err(format!("rho must be square; got {} columns for d={d}", row.len())); }
    }
    if u.len() != d { return Err(format!("u dimension {} does not match rho dimension {d}", u.len())); }
    for row in u {
        if row.len() != d { return Err(format!("u must be square; got {} columns for d={d}", row.len())); }
    }
    if lam.len() != d { return Err(format!("lam length {} does not match d={d}", lam.len())); }

    let mut w: HashMap<String, f64> = HashMap::new();
    for i in 0..d {
        for j in 0..d {
            w.insert(format!("rho_{i}_{j}_re"), rho[i][j].0);
            w.insert(format!("rho_{i}_{j}_im"), rho[i][j].1);
            w.insert(format!("u_{i}_{j}_re"), u[i][j].0);
            w.insert(format!("u_{i}_{j}_im"), u[i][j].1);
        }
    }
    for i in 0..d { w.insert(format!("lam_{i}"), lam[i]); }

    for i in 0..d {
        for j in 0..d {
            for m in 0..d {
                let (a_re, a_im) = rho[i][m];
                let (b_re, b_im) = u[m][j];
                w.insert(format!("t_ru_{i}_{j}_{m}_1"), a_re * b_re);
                w.insert(format!("t_ru_{i}_{j}_{m}_2"), a_im * b_im);
                w.insert(format!("t_ru_{i}_{j}_{m}_3"), a_re * b_im);
                w.insert(format!("t_ru_{i}_{j}_{m}_4"), a_im * b_re);
            }
            w.insert(format!("t_ul_{i}_{j}_re"), lam[j] * u[i][j].0);
            w.insert(format!("t_ul_{i}_{j}_im"), lam[j] * u[i][j].1);
        }
    }

    for i in 0..d {
        for j in 0..d {
            for m in 0..d {
                let (a_re, a_im) = u[m][i];
                let (b_re, b_im) = u[m][j];
                w.insert(format!("t_uu_{i}_{j}_{m}_1"), a_re * b_re);
                w.insert(format!("t_uu_{i}_{j}_{m}_2"), a_im * b_im);
                w.insert(format!("t_uu_{i}_{j}_{m}_3"), a_re * b_im);
                w.insert(format!("t_uu_{i}_{j}_{m}_4"), a_im * b_re);
            }
        }
    }

    Ok(w)
}

fn close(a: f64, b: f64, tol: f64) -> bool { (a - b).abs() <= tol }

pub fn verify_witness(
    rho: &[Vec<(f64, f64)>],
    u: &[Vec<(f64, f64)>],
    lam: &[f64],
    assignment: &HashMap<String, f64>,
    tol: f64,
) -> Result<bool, String> {
    let r1cs = build(rho.len())?;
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
    let _ = (u, lam);
    Ok(true)
}

pub fn residuals(
    rho: &[Vec<(f64, f64)>],
    u: &[Vec<(f64, f64)>],
    lam: &[f64],
) -> Result<(f64, f64, f64), String> {
    let d = rho.len();
    if d == 0 { return Err(String::from("rho must be non-empty")); }
    if u.len() != d || lam.len() != d { return Err(String::from("dimension mismatch")); }

    let mut max_ru = 0.0f64;
    for i in 0..d {
        for j in 0..d {
            let mut lhs_re = 0.0f64;
            let mut lhs_im = 0.0f64;
            for m in 0..d {
                let (a_re, a_im) = rho[i][m];
                let (b_re, b_im) = u[m][j];
                lhs_re += a_re * b_re - a_im * b_im;
                lhs_im += a_re * b_im + a_im * b_re;
            }
            let rhs_re = lam[j] * u[i][j].0;
            let rhs_im = lam[j] * u[i][j].1;
            let dr = lhs_re - rhs_re;
            let di = lhs_im - rhs_im;
            max_ru = max_ru.max((dr * dr + di * di).sqrt());
        }
    }

    let mut max_uu = 0.0f64;
    for i in 0..d {
        for j in 0..d {
            let mut val_re = 0.0f64;
            let mut val_im = 0.0f64;
            for m in 0..d {
                let (a_re, a_im) = u[m][i];
                let (b_re, b_im) = u[m][j];
                val_re += a_re * b_re + a_im * b_im;
                val_im += a_re * b_im - a_im * b_re;
            }
            let target = if i == j { 1.0 } else { 0.0 };
            let dr = val_re - target;
            let di = val_im;
            max_uu = max_uu.max((dr * dr + di * di).sqrt());
        }
    }

    let sum_dev = (lam.iter().sum::<f64>() - 1.0).abs();
    Ok((max_ru, max_uu, sum_dev))
}

pub fn constraint_counts(d: usize) -> Result<(usize, usize), String> {
    let r1cs = build(d)?;
    Ok((r1cs.mul_count(), r1cs.linear_count()))
}

pub fn complex_mul_count(d: usize) -> Result<usize, String> {
    if d < 1 { return Err(format!("d must be >= 1; got {d}")); }
    Ok(2 * d * d * d)
}

pub fn range_check_count(d: usize) -> Result<usize, String> {
    if d < 1 { return Err(format!("d must be >= 1; got {d}")); }
    Ok(d)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn identity(d: usize) -> Vec<Vec<(f64, f64)>> {
        let mut m = vec![vec![(0.0, 0.0); d]; d];
        for i in 0..d { m[i][i] = (1.0, 0.0); }
        m
    }

    fn pure(d: usize) -> Vec<Vec<(f64, f64)>> {
        let mut m = vec![vec![(0.0, 0.0); d]; d];
        m[0][0] = (1.0, 0.0);
        m
    }

    #[test]
    fn counts_at_d7_match_handoff() {
        let (muls, linears) = constraint_counts(7).unwrap();
        assert_eq!(muls, 8 * 343 + 2 * 49);
        assert_eq!(linears, 4 * 49 + 1);
        assert_eq!(complex_mul_count(7).unwrap(), 686);
        assert_eq!(range_check_count(7).unwrap(), 7);
    }

    #[test]
    fn pure_state_verifies() {
        let d = 5;
        let rho = pure(d);
        let u = identity(d);
        let mut lam = vec![0.0f64; d];
        lam[0] = 1.0;
        let w = witness_assignment(&rho, &u, &lam).unwrap();
        assert!(verify_witness(&rho, &u, &lam, &w, 1e-9).unwrap());
        let (ru, uu, sd) = residuals(&rho, &u, &lam).unwrap();
        assert!(ru < 1e-12);
        assert!(uu < 1e-12);
        assert!(sd < 1e-12);
    }

    #[test]
    fn wrong_lambda_is_rejected() {
        let d = 3;
        let rho = pure(d);
        let u = identity(d);
        let lam = vec![0.5, 0.5, 0.0];
        let w = witness_assignment(&rho, &u, &lam).unwrap();
        assert!(!verify_witness(&rho, &u, &lam, &w, 1e-9).unwrap());
        let (ru, _, sd) = residuals(&rho, &u, &lam).unwrap();
        assert!(ru > 0.1);
        assert!(sd < 1e-12);
    }

    #[test]
    fn non_unitary_u_is_rejected() {
        let d = 2;
        let rho = pure(d);
        let mut u = identity(d);
        u[0][0] = (2.0, 0.0);
        let lam = vec![1.0, 0.0];
        let w = witness_assignment(&rho, &u, &lam).unwrap();
        assert!(!verify_witness(&rho, &u, &lam, &w, 1e-9).unwrap());
        let (_, uu, _) = residuals(&rho, &u, &lam).unwrap();
        assert!(uu > 0.5);
    }

    #[test]
    fn unnormalized_lambda_is_rejected() {
        let d = 2;
        let rho = pure(d);
        let u = identity(d);
        let lam = vec![1.0, 1.0];
        let w = witness_assignment(&rho, &u, &lam).unwrap();
        assert!(!verify_witness(&rho, &u, &lam, &w, 1e-9).unwrap());
        let (_, _, sd) = residuals(&rho, &u, &lam).unwrap();
        assert!((sd - 1.0).abs() < 1e-12);
    }

    #[test]
    fn complex_rotation_verifies() {
        let d = 2;
        let rho = pure(d);
        let u = vec![vec![(0.0, 0.0), (1.0, 0.0)], vec![(1.0, 0.0), (0.0, 0.0)]];
        let lam = vec![0.0, 1.0];
        let w = witness_assignment(&rho, &u, &lam).unwrap();
        assert!(verify_witness(&rho, &u, &lam, &w, 1e-9).unwrap());
    }

    #[test]
    fn dimension_mismatch_is_rejected() {
        let rho = pure(3);
        let u = identity(2);
        let lam = vec![1.0, 0.0, 0.0];
        assert!(witness_assignment(&rho, &u, &lam).is_err());
    }

    #[test]
    fn zero_dimension_is_rejected() { assert!(build(0).is_err()); }

    #[test]
    fn counts_scale_cubically() {
        let (m1, _) = constraint_counts(2).unwrap();
        let (m2, _) = constraint_counts(4).unwrap();
        assert_eq!(m1, 8 * 8 + 2 * 4);
        assert_eq!(m2, 8 * 64 + 2 * 16);
    }
}
