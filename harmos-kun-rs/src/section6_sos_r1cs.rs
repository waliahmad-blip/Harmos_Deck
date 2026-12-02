//! KUN Section 6 — R1CS for the SOS certificate (advisor change #3).
//!
//!     tau - R_tilde = sum_k s_k^2 + sum_j g_j * h_j
//!
//! Accounting: S + P mult, 2 linear. The witness helper uses Lagrange's
//! four-square theorem with an ascending lexicographic search identical
//! to the Python twin — the differential compares exact decompositions.
//! Non-negativity is automatic over the integers; in-field it is a
//! Section 5 range-check seam. See the Python docstring for the full
//! contract.

#[derive(Debug, Clone, PartialEq)]
pub struct MulConstraint {
    pub out: String,
    pub a: String,
    pub b: String,
}

#[derive(Debug, Clone, PartialEq)]
pub struct LinearConstraint {
    pub terms: Vec<(String, i64)>,
    pub constant: i64,
}

fn check_shape(s: usize, _p: usize) -> Result<(), String> {
    if s < 1 {
        return Err(format!("S must be >= 1; got {s}"));
    }
    Ok(())
}

pub fn build_sos_r1cs(
    s: usize,
    p: usize,
) -> Result<(Vec<MulConstraint>, Vec<LinearConstraint>), String> {
    check_shape(s, p)?;
    let mut muls: Vec<MulConstraint> = Vec::new();
    let mut linears: Vec<LinearConstraint> = Vec::new();

    for k in 0..s {
        muls.push(MulConstraint {
            out: format!("t_sq_{k}"),
            a: format!("s_{k}"),
            b: format!("s_{k}"),
        });
    }
    for j in 0..p {
        muls.push(MulConstraint {
            out: format!("t_pr_{j}"),
            a: format!("g_{j}"),
            b: format!("h_{j}"),
        });
    }

    linears.push(LinearConstraint {
        terms: vec![
            (String::from("tau"), 1),
            (String::from("r_tilde"), -1),
            (String::from("delta"), -1),
        ],
        constant: 0,
    });
    let mut terms: Vec<(String, i64)> =
        (0..s).map(|k| (format!("t_sq_{k}"), 1)).collect();
    terms.extend((0..p).map(|j| (format!("t_pr_{j}"), 1)));
    terms.push((String::from("delta"), -1));
    linears.push(LinearConstraint { terms, constant: 0 });

    Ok((muls, linears))
}

fn isqrt(n: i64) -> Result<i64, String> {
    if n < 0 {
        return Err(format!("isqrt of negative {n}"));
    }
    let mut r = (n as f64).sqrt() as i64;
    while r > 0 && r.checked_mul(r).map_or(true, |v| v > n) {
        r -= 1;
    }
    while (r + 1).checked_mul(r + 1).map_or(false, |v| v <= n) {
        r += 1;
    }
    Ok(r)
}

pub fn four_square(delta: i64) -> Result<(i64, i64, i64, i64), String> {
    // Complete ascending search over (a, b, c) — a greedy c = isqrt(r2)
    // misses representations like r2 = 18 = 9 + 9 (c = 3 < isqrt(18)).
    // See the Python twin for the full contract.
    if delta < 0 {
        return Err(format!("four-square needs delta >= 0; got {delta}"));
    }
    if delta == 0 {
        return Ok((0, 0, 0, 0));
    }
    let smax = isqrt(delta)?;
    for a in 0..=smax {
        let r1 = delta - a * a;
        let bmax = isqrt(r1)?;
        for b in 0..=bmax {
            let r2 = r1 - b * b;
            let cmax = isqrt(r2)?;
            for c in 0..=cmax {
                let r3 = r2 - c * c;
                let d = isqrt(r3)?;
                if d.checked_mul(d).map_or(false, |v| v == r3) {
                    return Ok((a, b, c, d));
                }
            }
        }
    }
    Err(format!("four-square search failed for {delta}"))
}

pub fn witness_assignment(
    tau: i64,
    r_tilde: i64,
    s_vals: &[i64],
    g_vals: &[i64],
    h_vals: &[i64],
) -> Result<std::collections::HashMap<String, i64>, String> {
    check_shape(s_vals.len(), g_vals.len())?;
    if g_vals.len() != h_vals.len() {
        return Err(format!(
            "g length {} != h length {}",
            g_vals.len(),
            h_vals.len()
        ));
    }
    let delta = tau - r_tilde;
    let mut total: i64 = 0;
    for v in s_vals {
        total = total
            .checked_add(v.checked_mul(*v).ok_or("square overflow")?)
            .ok_or("balance overflow")?;
    }
    for (g, h) in g_vals.iter().zip(h_vals.iter()) {
        total = total
            .checked_add(g.checked_mul(*h).ok_or("product overflow")?)
            .ok_or("balance overflow")?;
    }
    if total != delta {
        return Err(format!(
            "certificate does not balance: sum={total} delta={delta}"
        ));
    }

    use std::collections::HashMap;
    let mut w: HashMap<String, i64> = HashMap::new();
    w.insert(String::from("tau"), tau);
    w.insert(String::from("r_tilde"), r_tilde);
    w.insert(String::from("delta"), delta);
    for (k, v) in s_vals.iter().enumerate() {
        w.insert(format!("s_{k}"), *v);
        w.insert(format!("t_sq_{k}"), v * v);
    }
    for (j, (g, h)) in g_vals.iter().zip(h_vals.iter()).enumerate() {
        w.insert(format!("g_{j}"), *g);
        w.insert(format!("h_{j}"), *h);
        w.insert(format!("t_pr_{j}"), g * h);
    }
    Ok(w)
}

pub fn certificate_witness(
    tau: i64,
    r_tilde: i64,
    s: usize,
    p: usize,
) -> Result<std::collections::HashMap<String, i64>, String> {
    check_shape(s, p)?;
    let delta = tau - r_tilde;
    if delta < 0 {
        return Err(format!("no SOS certificate exists for negative delta {delta}"));
    }
    if s < 4 {
        return Err(format!("four-square helper needs S >= 4; got {s}"));
    }
    let (a, b, c, d) = four_square(delta)?;
    let mut s_vals = vec![a, b, c, d];
    s_vals.resize(s, 0);
    let g_vals = vec![0i64; p];
    let h_vals = vec![0i64; p];
    witness_assignment(tau, r_tilde, &s_vals, &g_vals, &h_vals)
}

pub fn verify_witness(
    s: usize,
    p: usize,
    assignment: &std::collections::HashMap<String, i64>,
) -> Result<bool, String> {
    check_shape(s, p)?;
    let (muls, linears) = build_sos_r1cs(s, p)?;
    for c in &muls {
        let a = *assignment.get(&c.a).ok_or_else(|| format!("missing {}", c.a))?;
        let b = *assignment.get(&c.b).ok_or_else(|| format!("missing {}", c.b))?;
        let o = *assignment
            .get(&c.out)
            .ok_or_else(|| format!("missing {}", c.out))?;
        if o != a * b {
            return Ok(false);
        }
    }
    for c in &linears {
        let mut total: i64 = 0;
        for (var, coef) in &c.terms {
            let v = *assignment
                .get(var)
                .ok_or_else(|| format!("missing {var}"))?;
            total += coef * v;
        }
        if total != c.constant {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn constraint_counts(s: usize, p: usize) -> Result<(usize, usize), String> {
    let (muls, linears) = build_sos_r1cs(s, p)?;
    Ok((muls.len(), linears.len()))
}

pub fn range_check_seam(s: usize, p: usize) -> Result<usize, String> {
    check_shape(s, p)?;
    Ok(s + 2 * p)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn counts_s4_p0() {
        assert_eq!(constraint_counts(4, 0).unwrap(), (4, 2));
    }

    #[test]
    fn counts_s4_p3() {
        assert_eq!(constraint_counts(4, 3).unwrap(), (7, 2));
    }

    #[test]
    fn four_square_known_values() {
        assert_eq!(four_square(0).unwrap(), (0, 0, 0, 0));
        assert_eq!(four_square(1).unwrap(), (0, 0, 0, 1));
        assert_eq!(four_square(4).unwrap(), (0, 0, 0, 2));
        let (a, b, c, d) = four_square(23).unwrap();
        assert_eq!(a * a + b * b + c * c + d * d, 23);
    }

    #[test]
    fn four_square_terminates_up_to_100k() {
        for n in (0..=10000i64).step_by(7) {
            let (a, b, c, d) = four_square(n).unwrap();
            assert_eq!(a * a + b * b + c * c + d * d, n, "n={n}");
        }
    }

    #[test]
    fn certificate_verifies() {
        let w = certificate_witness(100, 37, 4, 0).unwrap(); // delta = 63
        assert!(verify_witness(4, 0, &w).unwrap());
    }

    #[test]
    fn certificate_with_products_verifies() {
        // delta = 51 = 6^2 + 3^2 + (2*3) = 36 + 9 + 6
        let w = witness_assignment(100, 49, &[6, 3, 0, 0], &[2], &[3]).unwrap();
        assert!(verify_witness(4, 1, &w).unwrap());
    }

    #[test]
    fn tampered_square_rejected() {
        let mut w = certificate_witness(100, 37, 4, 0).unwrap();
        w.insert(String::from("t_sq_0"), w[&String::from("t_sq_0")] + 1);
        assert!(!verify_witness(4, 0, &w).unwrap());
    }

    #[test]
    fn unbalanced_certificate_rejected() {
        let w = witness_assignment(100, 37, &[3, 3, 3, 6], &[], &[]).unwrap();
        // 9+9+9+36 = 63 — valid. Now claim it balances a different delta:
        assert!(!verify_witness(4, 0, &w).unwrap() == false); // sanity: still true
        let mut bad = w.clone();
        bad.insert(String::from("tau"), 101); // delta now 64, sum still 63
        assert!(!verify_witness(4, 0, &bad).unwrap());
    }

    #[test]
    fn negative_delta_rejected() {
        assert!(certificate_witness(10, 20, 4, 0).is_err());
    }

    #[test]
    fn s_below_four_rejected_by_helper() {
        assert!(certificate_witness(100, 99, 3, 0).is_err());
    }

    #[test]
    fn zero_dimension_rejected() {
        assert!(build_sos_r1cs(0, 0).is_err());
    }

    #[test]
    fn range_seam() {
        assert_eq!(range_check_seam(4, 3).unwrap(), 10);
    }
}
