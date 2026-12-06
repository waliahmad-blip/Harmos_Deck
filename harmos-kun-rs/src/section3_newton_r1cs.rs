//! KUN Section 3 — R1CS for Newton's identities.
//!
//!     k * e_k = sum_{i=1..k} (-1)^(i-1) * e_{k-i} * p_i,   e_0 = 1
//!
//! The al-Karaji trade: linear accumulation, not a determinant. The only
//! multiplications are the products e_{k-i} * p_i for i < k.
//!
//! Accounting: d(d-1)/2 multiplication constraints, d linear. At d=7: 21 / 7.
//! At d=9: 36. Leverrier-Faddeev costs d^4 = 2401 at d=7 for the same info.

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
pub struct NewtonR1cs {
    pub d: usize,
    pub muls: Vec<MulConstraint>,
    pub linears: Vec<LinearConstraint>,
}

impl NewtonR1cs {
    pub fn mul_count(&self) -> usize { self.muls.len() }
    pub fn linear_count(&self) -> usize { self.linears.len() }
}

fn sign(i: usize) -> f64 {
    if (i - 1) % 2 == 0 { 1.0 } else { -1.0 }
}

pub fn build(d: usize) -> Result<NewtonR1cs, String> {
    if d < 1 { return Err(format!("d must be >= 1; got {d}")); }

    let mut muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();

    for k in 1..=d {
        let mut terms: Vec<(String, f64)> = Vec::new();
        for i in 1..k {
            let t = format!("t_{k}_{i}");
            muls.push(MulConstraint { out: t.clone(), a: format!("e_{}", k - i), b: format!("p_{i}") });
            terms.push((t, -sign(i)));
        }
        terms.push((format!("p_{k}"), -sign(k)));
        terms.push((format!("e_{k}"), k as f64));
        linears.push(LinearConstraint { terms, constant: 0.0 });
    }

    Ok(NewtonR1cs { d, muls, linears })
}

pub fn elementary_from_power_sums(p: &[f64]) -> Result<Vec<f64>, String> {
    let d = p.len();
    if d == 0 { return Err(String::from("p must be non-empty")); }
    let mut e = vec![0.0f64; d + 1];
    e[0] = 1.0;
    for k in 1..=d {
        let mut s = 0.0f64;
        for i in 1..=k {
            s += sign(i) * e[k - i] * p[i - 1];
        }
        e[k] = s / (k as f64);
    }
    Ok(e[1..].to_vec())
}

pub fn elementary_from_eigenvalues(lam: &[f64]) -> Result<Vec<f64>, String> {
    let d = lam.len();
    if d == 0 { return Err(String::from("lam must be non-empty")); }
    let mut coeffs: Vec<f64> = vec![1.0];
    for x in lam {
        let mut nxt = vec![0.0f64; coeffs.len() + 1];
        for (j, c) in coeffs.iter().enumerate() {
            nxt[j] += c;
            nxt[j + 1] -= c * x;
        }
        coeffs = nxt;
    }
    // e_k = (-1)^k * coeffs[k]  (coeffs are descending: [1, -e_1, e_2, ...])
    Ok(coeffs[1..].iter().enumerate().map(|(idx, c)| {
        let k = idx + 1;
        if k % 2 == 0 { *c } else { -*c }
    }).collect())
}

pub fn power_sums_from_eigenvalues(lam: &[f64]) -> Result<Vec<f64>, String> {
    let d = lam.len();
    if d == 0 { return Err(String::from("lam must be non-empty")); }
    let mut out = Vec::with_capacity(d);
    for k in 1..=d {
        let mut s = 0.0f64;
        for x in lam { s += x.powi(k as i32); }
        out.push(s);
    }
    Ok(out)
}

pub fn char_poly_coeffs(e: &[f64]) -> Vec<f64> {
    // Ascending: c_k = (-1)^(d-k) * e_{d-k}, c_d = 1
    let d = e.len();
    let mut out = vec![0.0f64; d + 1];
    out[d] = 1.0;
    for k in 1..=d {
        let sign_k = if k % 2 == 0 { 1.0 } else { -1.0 };
        out[d - k] = sign_k * e[k - 1];
    }
    out
}

pub fn witness_assignment(
    p: &[f64],
    e: Option<&[f64]>,
) -> Result<HashMap<String, f64>, String> {
    let d = p.len();
    if d == 0 { return Err(String::from("p must be non-empty")); }
    let derived;
    let e_slice: &[f64] = match e {
        Some(v) => {
            if v.len() != d { return Err(format!("e length {} does not match d={d}", v.len())); }
            v
        }
        None => {
            derived = elementary_from_power_sums(p)?;
            &derived
        }
    };

    let mut w: HashMap<String, f64> = HashMap::new();
    for i in 0..d {
        w.insert(format!("p_{}", i + 1), p[i]);
        w.insert(format!("e_{}", i + 1), e_slice[i]);
    }
    for k in 1..=d {
        for i in 1..k {
            let a = *w.get(&format!("e_{}", k - i)).expect("e");
            let b = *w.get(&format!("p_{i}")).expect("p");
            w.insert(format!("t_{k}_{i}"), a * b);
        }
    }
    Ok(w)
}

fn close(a: f64, b: f64, tol: f64) -> bool { (a - b).abs() <= tol }

pub fn verify_witness(
    p: &[f64],
    e: &[f64],
    assignment: &HashMap<String, f64>,
    tol: f64,
) -> Result<bool, String> {
    let r1cs = build(p.len())?;
    if !tol.is_finite() || tol < 0.0 || e.len() != p.len() {
        return Ok(false);
    }

    for i in 0..p.len() {
        if !p[i].is_finite() || !e[i].is_finite() {
            return Ok(false);
        }
        let p_key = format!("p_{}", i + 1);
        let e_key = format!("e_{}", i + 1);
        match (assignment.get(&p_key), assignment.get(&e_key)) {
            (Some(actual_p), Some(actual_e))
                if actual_p.is_finite()
                    && actual_e.is_finite()
                    && *actual_p == p[i]
                    && *actual_e == e[i] => {}
            _ => return Ok(false),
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
            let v = *assignment.get(var).ok_or_else(|| format!("missing {var}"))?;
            total += coef * v;
        }
        if !close(total, c.constant, tol) { return Ok(false); }
    }
    Ok(true)
}

pub fn constraint_counts(d: usize) -> Result<(usize, usize), String> {
    let r1cs = build(d)?;
    Ok((r1cs.mul_count(), r1cs.linear_count()))
}

pub fn leverrier_faddeev_cost(d: usize) -> Result<usize, String> {
    if d < 1 { return Err(format!("d must be >= 1; got {d}")); }
    Ok(d * d * d * d)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn counts_at_d7_match_handoff() {
        let (muls, linears) = constraint_counts(7).unwrap();
        assert_eq!(muls, 7 * 6 / 2);
        assert_eq!(linears, 7);
        assert_eq!(leverrier_faddeev_cost(7).unwrap(), 2401);
    }

    #[test]
    fn counts_at_d9_match_section_82_3() {
        let (muls, _) = constraint_counts(9).unwrap();
        assert_eq!(muls, 36);
    }

    #[test]
    fn newton_matches_direct_expansion() {
        let lam = [0.4, 0.3, 0.2, 0.1];
        let p = power_sums_from_eigenvalues(&lam).unwrap();
        let e_newton = elementary_from_power_sums(&p).unwrap();
        let e_direct = elementary_from_eigenvalues(&lam).unwrap();
        for (a, b) in e_newton.iter().zip(e_direct.iter()) {
            assert!((a - b).abs() < 1e-12, "{a} vs {b}");
        }
    }

    #[test]
    fn witness_verifies_for_valid_input() {
        let lam = [0.5, 0.3, 0.2];
        let p = power_sums_from_eigenvalues(&lam).unwrap();
        let e = elementary_from_power_sums(&p).unwrap();
        let w = witness_assignment(&p, Some(&e)).unwrap();
        assert!(verify_witness(&p, &e, &w, 1e-9).unwrap());
    }

    #[test]
    fn tampered_e_is_rejected() {
        let lam = [0.5, 0.3, 0.2];
        let p = power_sums_from_eigenvalues(&lam).unwrap();
        let mut e = elementary_from_power_sums(&p).unwrap();
        e[1] += 0.25;
        let w = witness_assignment(&p, Some(&e)).unwrap();
        assert!(!verify_witness(&p, &e, &w, 1e-9).unwrap());
    }

    #[test]
    fn char_poly_roots_are_the_eigenvalues() {
        let lam = [0.6, 0.3, 0.1];
        let p = power_sums_from_eigenvalues(&lam).unwrap();
        let e = elementary_from_power_sums(&p).unwrap();
        let coeffs = char_poly_coeffs(&e);
        for x in lam {
            let mut v = 0.0f64;
            for (k, c) in coeffs.iter().enumerate() {
                v += c * x.powi(k as i32);
            }
            assert!(v.abs() < 1e-12, "root {x} gives {v}");
        }
    }

    #[test]
    fn d1_is_trivial() {
        let p = [1.0];
        let e = elementary_from_power_sums(&p).unwrap();
        assert!((e[0] - 1.0).abs() < 1e-12);
        let (muls, linears) = constraint_counts(1).unwrap();
        assert_eq!(muls, 0);
        assert_eq!(linears, 1);
    }

    #[test]
    fn zero_dimension_is_rejected() { assert!(build(0).is_err()); }

    #[test]
    fn empty_p_is_rejected() { assert!(elementary_from_power_sums(&[]).is_err()); }

    #[test]
    fn e_length_mismatch_is_rejected() {
        let p = [1.0, 0.5];
        let e = [1.0];
        assert!(witness_assignment(&p, Some(&e)).is_err());
    }
}

#[cfg(test)]
mod k5_newton_input_binding_tests {
    use super::verify_witness;
    use std::collections::HashMap;

    fn fixture() -> HashMap<String, f64> {
        let mut witness = HashMap::new();
        witness.insert("p_1".to_string(), 1.0);
        witness.insert("p_2".to_string(), 1.0);
        witness.insert("e_1".to_string(), 1.0);
        witness.insert("e_2".to_string(), 0.0);
        witness.insert("t_2_1".to_string(), 1.0);
        witness
    }

    #[test]
    fn binds_public_inputs_exactly_and_rejects_invalid_values() {
        let p = [1.0, 1.0];
        let e = [1.0, 0.0];
        let witness = fixture();
        let tol = 1e-9;

        assert_eq!(verify_witness(&p, &e, &witness, tol), Ok(true));
        assert_eq!(verify_witness(&[2.0, 1.0], &e, &witness, tol), Ok(false));
        assert_eq!(verify_witness(&p, &[7.0, 8.0], &witness, tol), Ok(false));
        assert_eq!(
            verify_witness(&[1.0 + 5e-10, 1.0], &e, &witness, tol),
            Ok(false)
        );
        assert_eq!(
            verify_witness(&p, &[1.0 + 5e-10, 0.0], &witness, tol),
            Ok(false)
        );
        assert_eq!(verify_witness(&p, &[1.0], &witness, tol), Ok(false));
        assert_eq!(verify_witness(&[f64::NAN, 1.0], &e, &witness, tol), Ok(false));
        assert_eq!(verify_witness(&p, &[f64::INFINITY, 0.0], &witness, tol), Ok(false));
        assert_eq!(verify_witness(&p, &e, &witness, f64::NAN), Ok(false));
        assert_eq!(verify_witness(&p, &e, &witness, -1.0), Ok(false));

        let mut missing = witness.clone();
        missing.remove("p_1");
        assert_eq!(verify_witness(&p, &e, &missing, tol), Ok(false));

        let mut nonfinite = witness.clone();
        nonfinite.insert("e_1".to_string(), f64::NAN);
        assert_eq!(verify_witness(&p, &e, &nonfinite, tol), Ok(false));

        assert!(verify_witness(&[], &[], &witness, tol).is_err());
    }
}
