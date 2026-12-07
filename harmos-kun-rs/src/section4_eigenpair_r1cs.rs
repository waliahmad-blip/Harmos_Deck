//! KUN Section 4 — R1CS for the eigenpair residual (Half B only).
//!
//!     r_ij = sum_m M_im v_mj - lambda_j v_ij
//!     ||r_j||^1^ = sum_i |r_ij|^2^ <= tau^2
//!
//! The slack variable carries the gap: sum_i |r_ij|^1^ + slack_j = tau^2.
//! Non-negativity of slack_j is the range check Section 5 owns.
//!
//! Accounting at d=7: 4d^3 + 4d^2 = 1568 mult constraints, 3d^2 + d = 154
//! linear, d = 7 range checks.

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
pub struct EigenpairR1cs {
    pub d: usize,
    pub muls: Vec<MulConstraint>,
    pub linears: Vec<LinearConstraint>,
}

impl EigenpairR1cs {
    pub fn mul_count(&self) -> usize { self.muls.len() }
    pub fn linear_count(&self) -> usize { self.linears.len() }
}

pub fn build(d: usize) -> Result<EigenpairR1cs, String> {
    if d < 1 { return Err(format!("d must be >= 1; got {d}")); }

    let mut muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();

    for j in 0..d {
        for i in 0..d {
            let mut re_terms: Vec<(String, f64)> = Vec::new();
            let mut im_terms: Vec<(String, f64)> = Vec::new();
            for m in 0..d {
                let a_re = format!("m_{i}_{m}_re");
                let a_im = format!("m_{i}_{m}_im");
                let b_re = format!("v_{m}_{j}_re");
                let b_im = format!("v_{m}_{j}_im");
                let t1 = format!("t_mv_{i}_{j}_{m}_1");
                let t2 = format!("t_mv_{i}_{j}_{m}_2");
                let t3 = format!("t_mv_{i}_{j}_{m}_3");
                let t4 = format!("t_mv_{i}_{j}_{m}_4");
                muls.push(MulConstraint { out: t1.clone(), a: a_re.clone(), b: b_re.clone() });
                muls.push(MulConstraint { out: t2.clone(), a: a_im.clone(), b: b_im.clone() });
                muls.push(MulConstraint { out: t3.clone(), a: a_re, b: b_im });
                muls.push(MulConstraint { out: t4.clone(), a: a_im, b: b_re });
                re_terms.push((t1, 1.0));
                re_terms.push((t2, -1.0));
                im_terms.push((t3, 1.0));
                im_terms.push((t4, 1.0));
            }
            let t_lam_re = format!("t_lam_{i}_{j}_re");
            let t_lam_im = format!("t_lam_{i}_{j}_im");
            muls.push(MulConstraint { out: t_lam_re.clone(), a: format!("lam_{j}"), b: format!("v_{i}_{j}_re") });
            muls.push(MulConstraint { out: t_lam_im.clone(), a: format!("lam_{j}"), b: format!("v_{i}_{j}_im") });
            re_terms.push((t_lam_re, -1.0));
            im_terms.push((t_lam_im, -1.0));
            re_terms.push((format!("r_{i}_{j}_re"), -1.0));
            im_terms.push((format!("r_{i}_{j}_im"), -1.0));
            linears.push(LinearConstraint { terms: re_terms, constant: 0.0 });
            linears.push(LinearConstraint { terms: im_terms, constant: 0.0 });
        }
    }

    for j in 0..d {
        for i in 0..d {
            let t_re = format!("sq_{i}_{j}_re");
            let t_im = format!("sq_{i}_{j}_im");
            muls.push(MulConstraint { out: t_re.clone(), a: format!("r_{i}_{j}_re"), b: format!("r_{i}_{j}_re") });
            muls.push(MulConstraint { out: t_im.clone(), a: format!("r_{i}_{j}_im"), b: format!("r_{i}_{j}_im") });
            linears.push(LinearConstraint {
                terms: vec![(t_re, 1.0), (t_im, 1.0), (format!("sq_{i}_{j}"), -1.0)],
                constant: 0.0,
            });
        }
    }

    for j in 0..d {
        let mut terms: Vec<(String, f64)> = (0..d).map(|i| (format!("sq_{i}_{j}"), 1.0)).collect();
        terms.push((format!("slack_{j}"), 1.0));
        terms.push((String::from("tau_sq"), -1.0));
        linears.push(LinearConstraint { terms, constant: 0.0 });
    }

    Ok(EigenpairR1cs { d, muls, linears })
}

pub fn witness_assignment(
    m: &[Vec<(f64, f64)>],
    v: &[Vec<(f64, f64)>],
    lam: &[f64],
    tau_sq: f64,
) -> Result<HashMap<String, f64>, String> {
    let d = m.len();
    if d == 0 { return Err(String::from("m must be non-empty")); }
    for row in m {
        if row.len() != d { return Err(format!("m must be square; got {} columns for d={d}", row.len())); }
    }
    if v.len() != d { return Err(format!("v dimension {} does not match m dimension {d}", v.len())); }
    for row in v {
        if row.len() != d { return Err(format!("v must be square; got {} columns for d={d}", row.len())); }
    }
    if lam.len() != d { return Err(format!("lam length {} does not match d={d}", lam.len())); }
    if tau_sq < 0.0 { return Err(format!("tau_sq must be >= 0; got {tau_sq}")); }

    let mut w: HashMap<String, f64> = HashMap::new();
    for i in 0..d {
        for j in 0..d {
            w.insert(format!("m_{i}_{j}_re"), m[i][j].0);
            w.insert(format!("m_{i}_{j}_im"), m[i][j].1);
            w.insert(format!("v_{i}_{j}_re"), v[i][j].0);
            w.insert(format!("v_{i}_{j}_im"), v[i][j].1);
        }
    }
    for j in 0..d { w.insert(format!("lam_{j}"), lam[j]); }
    w.insert(String::from("tau_sq"), tau_sq);

    for j in 0..d {
        for i in 0..d {
            for mm in 0..d {
                let (a_re, a_im) = m[i][mm];
                let (b_re, b_im) = v[mm][j];
                w.insert(format!("t_mv_{i}_{j}_{mm}_1"), a_re * b_re);
                w.insert(format!("t_mv_{i}_{j}_{mm}_2"), a_im * b_im);
                w.insert(format!("t_mv_{i}_{j}_{mm}_3"), a_re * b_im);
                w.insert(format!("t_mv_{i}_{j}_{mm}_4"), a_im * b_re);
            }
            w.insert(format!("t_lam_{i}_{j}_re"), lam[j] * v[i][j].0);
            w.insert(format!("t_lam_{i}_{j}_im"), lam[j] * v[i][j].1);
            let mut r_re = 0.0f64;
            let mut r_im = 0.0f64;
            for mm in 0..d {
                let (a_re, a_im) = m[i][mm];
                let (b_re, b_im) = v[mm][j];
                r_re += a_re * b_re - a_im * b_im;
                r_im += a_re * b_im + a_im * b_re;
            }
            r_re -= lam[j] * v[i][j].0;
            r_im -= lam[j] * v[i][j].1;
            w.insert(format!("r_{i}_{j}_re"), r_re);
            w.insert(format!("r_{i}_{j}_im"), r_im);
            w.insert(format!("sq_{i}_{j}_re"), r_re * r_re);
            w.insert(format!("sq_{i}_{j}_im"), r_im * r_im);
            w.insert(format!("sq_{i}_{j}"), r_re * r_re + r_im * r_im);
        }
    }

    for j in 0..d {
        let mut total = 0.0f64;
        for i in 0..d {
            total += *w.get(&format!("sq_{i}_{j}")).expect("sq");
        }
        w.insert(format!("slack_{j}"), tau_sq - total);
    }

    Ok(w)
}

fn close(a: f64, b: f64, tol: f64) -> bool { (a - b).abs() <= tol }

pub fn verify_witness(
    m: &[Vec<(f64, f64)>],
    v: &[Vec<(f64, f64)>],
    lam: &[f64],
    tau_sq: f64,
    assignment: &HashMap<String, f64>,
    tol: f64,
) -> Result<bool, String> {
    let d = m.len();
    let r1cs = build(d)?;
    if !tol.is_finite()
        || tol < 0.0
        || !tau_sq.is_finite()
        || tau_sq < 0.0
        || v.len() != d
        || lam.len() != d
        || m.iter().any(|row| row.len() != d)
        || v.iter().any(|row| row.len() != d)
    {
        return Ok(false);
    }

    let bound = |name: String, expected: f64| -> bool {
        expected.is_finite()
            && assignment
                .get(&name)
                .map_or(false, |actual| actual.is_finite() && *actual == expected)
    };

    if !bound("tau_sq".to_string(), tau_sq) {
        return Ok(false);
    }
    for i in 0..d {
        if !bound(format!("lam_{}", i), lam[i]) {
            return Ok(false);
        }
        for j in 0..d {
            if !bound(format!("m_{}_{}_re", i, j), m[i][j].0)
                || !bound(format!("m_{}_{}_im", i, j), m[i][j].1)
                || !bound(format!("v_{}_{}_re", i, j), v[i][j].0)
                || !bound(format!("v_{}_{}_im", i, j), v[i][j].1)
            {
                return Ok(false);
            }
        }
    }

    for c in &r1cs.muls {
        let a = *assignment.get(&c.a).ok_or_else(|| format!("missing {}", c.a))?;
        let b = *assignment.get(&c.b).ok_or_else(|| format!("missing {}", c.b))?;
        let o = *assignment.get(&c.out).ok_or_else(|| format!("missing {}", c.out))?;
        if !close(o, a * b, tol) { return Ok(false); }
    }
    for c in &r1cs.linears {
        let mut total = 0.0f64;
        for (var, coef) in &c.terms {
            let val = *assignment.get(var).ok_or_else(|| format!("missing {var}"))?;
            total += coef * val;
        }
        if !close(total, c.constant, tol) { return Ok(false); }
    }
    for j in 0..d {
        let s = *assignment.get(&format!("slack_{j}")).ok_or_else(|| format!("missing slack_{j}"))?;
        if s < -tol { return Ok(false); }
    }
    let _ = (v, lam, tau_sq);
    Ok(true)
}

pub fn residuals(
    m: &[Vec<(f64, f64)>],
    v: &[Vec<(f64, f64)>],
    lam: &[f64],
) -> Result<Vec<f64>, String> {
    let d = m.len();
    if d == 0 { return Err(String::from("m must be non-empty")); }
    if v.len() != d || lam.len() != d { return Err(String::from("dimension mismatch")); }

    let mut out = Vec::with_capacity(d);
    for j in 0..d {
        let mut s = 0.0f64;
        for i in 0..d {
            let mut r_re = 0.0f64;
            let mut r_im = 0.0f64;
            for mm in 0..d {
                let (a_re, a_im) = m[i][mm];
                let (b_re, b_im) = v[mm][j];
                r_re += a_re * b_re - a_im * b_im;
                r_im += a_re * b_im + a_im * b_re;
            }
            r_re -= lam[j] * v[i][j].0;
            r_im -= lam[j] * v[i][j].1;
            s += r_re * r_re + r_im * r_im;
        }
        out.push(s);
    }
    Ok(out)
}

pub fn constraint_counts(d: usize) -> Result<(usize, usize), String> {
    let r1cs = build(d)?;
    Ok((r1cs.mul_count(), r1cs.linear_count()))
}

pub fn complex_mul_count(d: usize) -> Result<usize, String> {
    if d < 1 { return Err(format!("d must be >= 1; got {d}")); }
    Ok(d * d * d)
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

    #[test]
    fn counts_at_d7_match_handoff() {
        let (muls, linears) = constraint_counts(7).unwrap();
        assert_eq!(muls, 4 * 343 + 4 * 49);
        assert_eq!(linears, 3 * 49 + 7);
        assert_eq!(complex_mul_count(7).unwrap(), 343);
        assert_eq!(range_check_count(7).unwrap(), 7);
    }

    #[test]
    fn identity_eigenpairs_verify() {
        let d = 4;
        let m = identity(d);
        let v = identity(d);
        let lam = vec![1.0f64; d];
        let tau_sq = 1e-18;
        let w = witness_assignment(&m, &v, &lam, tau_sq).unwrap();
        assert!(verify_witness(&m, &v, &lam, tau_sq, &w, 1e-9).unwrap());
        let r = residuals(&m, &v, &lam).unwrap();
        for x in r { assert!(x < 1e-24); }
    }

    #[test]
    fn wrong_lambda_is_rejected() {
        let d = 3;
        let m = identity(d);
        let v = identity(d);
        let lam = vec![2.0, 2.0, 2.0];
        let tau_sq = 1e-18;
        let w = witness_assignment(&m, &v, &lam, tau_sq).unwrap();
        assert!(!verify_witness(&m, &v, &lam, tau_sq, &w, 1e-9).unwrap());
        let r = residuals(&m, &v, &lam).unwrap();
        for x in r { assert!(x > 0.5); }
    }

    #[test]
    fn tau_too_small_is_rejected() {
        let d = 2;
        let m = identity(d);
        let v = identity(d);
        let lam = vec![2.0, 2.0];
        let tau_sq = 1e-18;
        let w = witness_assignment(&m, &v, &lam, tau_sq).unwrap();
        assert!(!verify_witness(&m, &v, &lam, tau_sq, &w, 1e-9).unwrap());
    }

    #[test]
    fn tau_large_enough_accepts() {
        let d = 2;
        let m = identity(d);
        let v = identity(d);
        let lam = vec![2.0, 2.0];
        let tau_sq = 10.0;
        let w = witness_assignment(&m, &v, &lam, tau_sq).unwrap();
        assert!(verify_witness(&m, &v, &lam, tau_sq, &w, 1e-9).unwrap());
    }

    #[test]
    fn dimension_mismatch_is_rejected() {
        let m = identity(3);
        let v = identity(2);
        let lam = vec![1.0, 1.0, 1.0];
        assert!(witness_assignment(&m, &v, &lam, 1.0).is_err());
    }

    #[test]
    fn zero_dimension_is_rejected() { assert!(build(0).is_err()); }

    #[test]
    fn negative_tau_sq_is_rejected() {
        let m = identity(2);
        let v = identity(2);
        let lam = vec![1.0, 1.0];
        assert!(witness_assignment(&m, &v, &lam, -1.0).is_err());
    }

    #[test]
    fn counts_scale_cubically() {
        let (m1, _) = constraint_counts(2).unwrap();
        let (m2, _) = constraint_counts(4).unwrap();
        assert_eq!(m1, 4 * 8 + 4 * 4);
        assert_eq!(m2, 4 * 64 + 4 * 16);
    }
}

#[cfg(test)]
mod section4_public_input_binding_tests {
    use super::{verify_witness, witness_assignment};

    #[test]
    fn rejects_changed_public_inputs_and_invalid_values() {
        let m = vec![
            vec![(1.0, 0.0), (0.0, 0.0)],
            vec![(0.0, 0.0), (1.0, 0.0)],
        ];
        let v = m.clone();
        let lam = vec![1.0, 1.0];
        let witness = witness_assignment(&m, &v, &lam, 0.0).unwrap();
        let tol = 1e-9;

        assert!(verify_witness(&m, &v, &lam, 0.0, &witness, tol).unwrap());

        let mut changed_m = m.clone();
        changed_m[0][0].0 = 2.0;
        assert!(!verify_witness(&changed_m, &v, &lam, 0.0, &witness, tol).unwrap());

        let mut close_m = m.clone();
        close_m[0][0].0 += 5e-10;
        assert!(!verify_witness(&close_m, &v, &lam, 0.0, &witness, tol).unwrap());

        let mut changed_v = v.clone();
        changed_v[0][0].0 = 2.0;
        assert!(!verify_witness(&m, &changed_v, &lam, 0.0, &witness, tol).unwrap());

        let changed_lam = vec![2.0, 1.0];
        assert!(!verify_witness(&m, &v, &changed_lam, 0.0, &witness, tol).unwrap());
        assert!(!verify_witness(&m, &v, &lam, -1.0, &witness, tol).unwrap());
        assert!(!verify_witness(&m, &v, &lam, 1e-12, &witness, tol).unwrap());

        let mut missing = witness.clone();
        missing.remove("m_0_0_re");
        assert!(!verify_witness(&m, &v, &lam, 0.0, &missing, tol).unwrap());

        let mut nonfinite = witness.clone();
        nonfinite.insert("lam_0".to_string(), f64::NAN);
        assert!(!verify_witness(&m, &v, &lam, 0.0, &nonfinite, tol).unwrap());
        assert!(!verify_witness(&m, &v, &lam, 0.0, &witness, f64::NAN).unwrap());
    }
}

#[cfg(test)]
mod k6_non_strict_residual_decision_tests {
    use super::{verify_witness, witness_assignment};

    #[test]
    fn checks_boundary_and_distinct_eigenvalue_and_threshold() {
        let d = 8;
        let mut vectors = vec![vec![(0.0, 0.0); d]; d];
        for i in 0..d {
            vectors[i][i] = (1.0, 0.0);
        }

        let cases = [
            (2.0, 1.0, 1.0, true),
            (1.5, 1.0, 1.0, true),
            (3.0, 1.0, 1.0, false),
            (1.0, 1.0, 0.0, true),
            (2.0, 1.5, 0.25, true),
        ];
        for (diagonal, eigenvalue, tau_sq, expected) in cases {
            let mut matrix = vec![vec![(0.0, 0.0); d]; d];
            for i in 0..d {
                matrix[i][i] = (diagonal, 0.0);
            }
            let eigenvalues = vec![eigenvalue; d];
            let witness = witness_assignment(
                &matrix, &vectors, &eigenvalues, tau_sq
            ).unwrap();
            assert_eq!(
                verify_witness(
                    &matrix, &vectors, &eigenvalues, tau_sq, &witness, 0.0
                ).unwrap(),
                expected
            );
        }
    }
}
