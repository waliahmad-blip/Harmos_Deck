//! KUN — biorthogonality R1CS (Appendix B §8, test 3 of the twelve).
//!
//! The KUN operator is non-Hermitian. A bare residual check admits spurious
//! near-solutions: a witness with <phi|psi> = 1 + epsilon satisfies
//! <phi|K|psi> = E_res <phi|psi> for a slightly wrong E_res. The constraint
//! demands exact biorthogonality:
//!
//!     <phi|psi> = 1                    (equality, not a nonzero check)
//!     <phi|K|psi> = E_res              (since <phi|psi> = 1)
//!
//! Accounting: 4d^2 + 8d mult, 2d + 8 linear. At d=7: 252 / 22.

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

pub fn build(d: usize) -> Result<(Vec<MulConstraint>, Vec<LinearConstraint>), String> {
    if d < 1 {
        return Err(format!("d must be >= 1; got {d}"));
    }

    let mut muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();

    // <phi|psi> = sum conj(phi_m) psi_m
    //   Re = phi_re*psi_re + phi_im*psi_im, Im = phi_re*psi_im - phi_im*psi_re
    let mut norm_re: Vec<(String, f64)> = Vec::new();
    let mut norm_im: Vec<(String, f64)> = Vec::new();
    for m in 0..d {
        let t1 = format!("t_ip_{m}_1");
        let t2 = format!("t_ip_{m}_2");
        let t3 = format!("t_ip_{m}_3");
        let t4 = format!("t_ip_{m}_4");
        muls.push(MulConstraint {
            out: t1.clone(),
            a: format!("phi_{m}_re"),
            b: format!("psi_{m}_re"),
        });
        muls.push(MulConstraint {
            out: t2.clone(),
            a: format!("phi_{m}_im"),
            b: format!("psi_{m}_im"),
        });
        muls.push(MulConstraint {
            out: t3.clone(),
            a: format!("phi_{m}_re"),
            b: format!("psi_{m}_im"),
        });
        muls.push(MulConstraint {
            out: t4.clone(),
            a: format!("phi_{m}_im"),
            b: format!("psi_{m}_re"),
        });
        norm_re.push((t1, 1.0));
        norm_re.push((t2, 1.0));
        norm_im.push((t3, 1.0));
        norm_im.push((t4, -1.0));
    }
    norm_re.push((String::from("ip_re"), -1.0));
    norm_im.push((String::from("ip_im"), -1.0));
    linears.push(LinearConstraint { terms: norm_re, constant: 0.0 });
    linears.push(LinearConstraint { terms: norm_im, constant: 0.0 });
    linears.push(LinearConstraint {
        terms: vec![(String::from("ip_re"), 1.0)],
        constant: 1.0,
    });
    linears.push(LinearConstraint {
        terms: vec![(String::from("ip_im"), 1.0)],
        constant: 0.0,
    });

    // (K psi)_i
    for i in 0..d {
        let mut re_terms: Vec<(String, f64)> = Vec::new();
        let mut im_terms: Vec<(String, f64)> = Vec::new();
        for m in 0..d {
            let a_re = format!("k_{i}_{m}_re");
            let a_im = format!("k_{i}_{m}_im");
            let b_re = format!("psi_{m}_re");
            let b_im = format!("psi_{m}_im");
            let t1 = format!("t_kp_{i}_{m}_1");
            let t2 = format!("t_kp_{i}_{m}_2");
            let t3 = format!("t_kp_{i}_{m}_3");
            let t4 = format!("t_kp_{i}_{m}_4");
            muls.push(MulConstraint { out: t1.clone(), a: a_re.clone(), b: b_re.clone() });
            muls.push(MulConstraint { out: t2.clone(), a: a_im.clone(), b: b_im.clone() });
            muls.push(MulConstraint { out: t3.clone(), a: a_re, b: b_im });
            muls.push(MulConstraint { out: t4.clone(), a: a_im, b: b_re });
            re_terms.push((t1, 1.0));
            re_terms.push((t2, -1.0));
            im_terms.push((t3, 1.0));
            im_terms.push((t4, 1.0));
        }
        re_terms.push((format!("kp_{i}_re"), -1.0));
        im_terms.push((format!("kp_{i}_im"), -1.0));
        linears.push(LinearConstraint { terms: re_terms, constant: 0.0 });
        linears.push(LinearConstraint { terms: im_terms, constant: 0.0 });
    }

    // <phi|K psi> — Re = phi_re*kp_re + phi_im*kp_im, Im = phi_re*kp_im - phi_im*kp_re
    let mut br_re: Vec<(String, f64)> = Vec::new();
    let mut br_im: Vec<(String, f64)> = Vec::new();
    for i in 0..d {
        let t1 = format!("t_br_{i}_1");
        let t2 = format!("t_br_{i}_2");
        let t3 = format!("t_br_{i}_3");
        let t4 = format!("t_br_{i}_4");
        muls.push(MulConstraint {
            out: t1.clone(),
            a: format!("phi_{i}_re"),
            b: format!("kp_{i}_re"),
        });
        muls.push(MulConstraint {
            out: t2.clone(),
            a: format!("phi_{i}_im"),
            b: format!("kp_{i}_im"),
        });
        muls.push(MulConstraint {
            out: t3.clone(),
            a: format!("phi_{i}_re"),
            b: format!("kp_{i}_im"),
        });
        muls.push(MulConstraint {
            out: t4.clone(),
            a: format!("phi_{i}_im"),
            b: format!("kp_{i}_re"),
        });
        br_re.push((t1, 1.0));
        br_re.push((t2, 1.0));
        br_im.push((t3, 1.0));
        br_im.push((t4, -1.0));
    }
    br_re.push((String::from("braket_re"), -1.0));
    br_im.push((String::from("braket_im"), -1.0));
    linears.push(LinearConstraint { terms: br_re, constant: 0.0 });
    linears.push(LinearConstraint { terms: br_im, constant: 0.0 });

    // <phi|K psi> = E_res
    linears.push(LinearConstraint {
        terms: vec![
            (String::from("braket_re"), 1.0),
            (String::from("eres_re"), -1.0),
        ],
        constant: 0.0,
    });
    linears.push(LinearConstraint {
        terms: vec![
            (String::from("braket_im"), 1.0),
            (String::from("eres_im"), -1.0),
        ],
        constant: 0.0,
    });

    Ok((muls, linears))
}

pub fn witness_assignment(
    k: &[Vec<(f64, f64)>],
    phi: &[(f64, f64)],
    psi: &[(f64, f64)],
    eres: (f64, f64),
) -> Result<HashMap<String, f64>, String> {
    let d = k.len();
    if d == 0 {
        return Err(String::from("k must be non-empty"));
    }
    for row in k {
        if row.len() != d {
            return Err(format!("k must be square; got {} for d={d}", row.len()));
        }
    }
    if phi.len() != d || psi.len() != d {
        return Err(String::from("phi/psi length mismatch"));
    }

    let mut w: HashMap<String, f64> = HashMap::new();
    for i in 0..d {
        for j in 0..d {
            w.insert(format!("k_{i}_{j}_re"), k[i][j].0);
            w.insert(format!("k_{i}_{j}_im"), k[i][j].1);
        }
    }
    for m in 0..d {
        w.insert(format!("phi_{m}_re"), phi[m].0);
        w.insert(format!("phi_{m}_im"), phi[m].1);
        w.insert(format!("psi_{m}_re"), psi[m].0);
        w.insert(format!("psi_{m}_im"), psi[m].1);
    }
    w.insert(String::from("eres_re"), eres.0);
    w.insert(String::from("eres_im"), eres.1);

    for m in 0..d {
        w.insert(format!("t_ip_{m}_1"), phi[m].0 * psi[m].0);
        w.insert(format!("t_ip_{m}_2"), phi[m].1 * psi[m].1);
        w.insert(format!("t_ip_{m}_3"), phi[m].0 * psi[m].1);
        w.insert(format!("t_ip_{m}_4"), phi[m].1 * psi[m].0);
    }

    // ip = sum conj(phi) psi
    let mut ip_re = 0.0f64;
    let mut ip_im = 0.0f64;
    for m in 0..d {
        let (pr, pi) = phi[m];
        let (sr, si) = psi[m];
        ip_re += pr * sr + pi * si;
        ip_im += pr * si - pi * sr;
    }
    w.insert(String::from("ip_re"), ip_re);
    w.insert(String::from("ip_im"), ip_im);

    // kp_i = sum_m k_im psi_m
    for i in 0..d {
        for m in 0..d {
            let (a_re, a_im) = k[i][m];
            let (b_re, b_im) = psi[m];
            w.insert(format!("t_kp_{i}_{m}_1"), a_re * b_re);
            w.insert(format!("t_kp_{i}_{m}_2"), a_im * b_im);
            w.insert(format!("t_kp_{i}_{m}_3"), a_re * b_im);
            w.insert(format!("t_kp_{i}_{m}_4"), a_im * b_re);
        }
    }
    let mut kp: Vec<(f64, f64)> = vec![(0.0, 0.0); d];
    for i in 0..d {
        let mut re = 0.0f64;
        let mut im = 0.0f64;
        for m in 0..d {
            let (a_re, a_im) = k[i][m];
            let (b_re, b_im) = psi[m];
            re += a_re * b_re - a_im * b_im;
            im += a_re * b_im + a_im * b_re;
        }
        kp[i] = (re, im);
        w.insert(format!("kp_{i}_re"), re);
        w.insert(format!("kp_{i}_im"), im);
    }

    // braket = sum conj(phi_i) kp_i
    for i in 0..d {
        w.insert(format!("t_br_{i}_1"), phi[i].0 * kp[i].0);
        w.insert(format!("t_br_{i}_2"), phi[i].1 * kp[i].1);
        w.insert(format!("t_br_{i}_3"), phi[i].0 * kp[i].1);
        w.insert(format!("t_br_{i}_4"), phi[i].1 * kp[i].0);
    }
    let mut br_re = 0.0f64;
    let mut br_im = 0.0f64;
    for i in 0..d {
        let (pr, pi) = phi[i];
        let (kr, ki) = kp[i];
        br_re += pr * kr + pi * ki;
        br_im += pr * ki - pi * kr;
    }
    w.insert(String::from("braket_re"), br_re);
    w.insert(String::from("braket_im"), br_im);

    Ok(w)
}

fn close(a: f64, b: f64, tol: f64) -> bool {
    (a - b).abs() <= tol
}

pub fn verify_witness(
    d: usize,
    assignment: &HashMap<String, f64>,
    tol: f64,
) -> Result<bool, String> {
    let (muls, linears) = build(d)?;
    for c in &muls {
        let a = *assignment.get(&c.a).ok_or_else(|| format!("missing {}", c.a))?;
        let b = *assignment.get(&c.b).ok_or_else(|| format!("missing {}", c.b))?;
        let o = *assignment.get(&c.out).ok_or_else(|| format!("missing {}", c.out))?;
        if !close(o, a * b, tol) {
            return Ok(false);
        }
    }
    for c in &linears {
        let mut total = 0.0f64;
        for (var, coef) in &c.terms {
            let v = *assignment.get(var).ok_or_else(|| format!("missing {var}"))?;
            total += coef * v;
        }
        if !close(total, c.constant, tol) {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn constraint_counts(d: usize) -> Result<(usize, usize), String> {
    let (muls, linears) = build(d)?;
    Ok((muls.len(), linears.len()))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn identity(d: usize) -> Vec<Vec<(f64, f64)>> {
        let mut m = vec![vec![(0.0, 0.0); d]; d];
        for i in 0..d {
            m[i][i] = (1.0, 0.0);
        }
        m
    }

    fn unit(d: usize) -> Vec<(f64, f64)> {
        let mut v = vec![(0.0, 0.0); d];
        v[0] = (1.0, 0.0);
        v
    }

    #[test]
    fn counts_at_d7() {
        let (muls, linears) = constraint_counts(7).unwrap();
        assert_eq!(muls, 4 * 49 + 8 * 7);
        assert_eq!(linears, 2 * 7 + 8);
    }

    #[test]
    fn counts_at_d4() {
        let (muls, linears) = constraint_counts(4).unwrap();
        assert_eq!(muls, 96);
        assert_eq!(linears, 16);
    }

    #[test]
    fn exact_pair_verifies() {
        let d = 4;
        let k = identity(d);
        let phi = unit(d);
        let psi = unit(d);
        let w = witness_assignment(&k, &phi, &psi, (1.0, 0.0)).unwrap();
        assert!(verify_witness(d, &w, 1e-9).unwrap());
    }

    #[test]
    fn unnormalized_phi_is_rejected() {
        // test 3 of the twelve: <phi|psi> = 1 + epsilon -> reject
        let d = 3;
        let k = identity(d);
        let mut phi = unit(d);
        phi[0].0 = 1.0 + 1e-6;
        let psi = unit(d);
        let w = witness_assignment(&k, &phi, &psi, (1.0, 0.0)).unwrap();
        assert!(!verify_witness(d, &w, 1e-9).unwrap());
    }

    #[test]
    fn wrong_eres_is_rejected() {
        let d = 3;
        let k = identity(d);
        let phi = unit(d);
        let psi = unit(d);
        let w = witness_assignment(&k, &phi, &psi, (2.0, 0.0)).unwrap();
        assert!(!verify_witness(d, &w, 1e-9).unwrap());
    }

    #[test]
    fn complex_phase_pair_verifies() {
        // phi = psi = (1/sqrt2)(1, i)/... normalized so <phi|psi> = 1
        let d = 2;
        let k = identity(d);
        let s = 1.0f64 / 2.0f64.sqrt();
        let psi = vec![(s, 0.0), (0.0, s)];
        let phi = psi.clone();
        // <phi|psi> = |psi_0|^1^ + |psi_1|^1^ = 1
        let w = witness_assignment(&k, &phi, &psi, (1.0, 0.0)).unwrap();
        assert!(verify_witness(d, &w, 1e-9).unwrap());
    }

    #[test]
    fn nontrivial_k_verifies() {
        // K = diag(2, 3), phi = psi = e_0, E_res = 2
        let d = 2;
        let mut k = identity(d);
        k[0][0] = (2.0, 0.0);
        k[1][1] = (3.0, 0.0);
        let phi = unit(d);
        let psi = unit(d);
        let w = witness_assignment(&k, &phi, &psi, (2.0, 0.0)).unwrap();
        assert!(verify_witness(d, &w, 1e-9).unwrap());
    }

    #[test]
    fn zero_dimension_rejected() {
        assert!(build(0).is_err());
    }

    #[test]
    fn length_mismatch_rejected() {
        let k = identity(3);
        let phi = unit(2);
        let psi = unit(3);
        assert!(witness_assignment(&k, &phi, &psi, (1.0, 0.0)).is_err());
    }
}
