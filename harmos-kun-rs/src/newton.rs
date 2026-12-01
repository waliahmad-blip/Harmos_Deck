//! KUN-PQ Section 3 — Newton's identities.
//!
//! Section 2 gives the power sums p_k = Tr(ρ^k). Section 3 turns them into
//! the elementary symmetric polynomials e_k, which give the characteristic
//! polynomial, which gives the spectrum.
//!
//! The al-Karaji trade: Newton's identities are O(d²), Leverrier–Faddeev is
//! O(d⁴). At d = 4 that is 10 operations instead of 256.
//!
//! THE IDENTITY
//!     k · e_k = Σ_{i=1}^{k} (-1)^{i-1} · e_{k-i} · p_i
//!
//! with e_0 = 1.

use crate::leverrier::Complex;

/// The elementary symmetric polynomials e_1..e_d.
pub fn newton_identities(power_sums: &[Complex], d: usize) -> Vec<Complex> {
    assert_eq!(power_sums.len(), d, "need {} power sums", d);

    // e[0] = 1, e[k] = the k-th elementary symmetric polynomial.
    let mut e: Vec<Complex> = Vec::with_capacity(d + 1);
    e.push((1.0, 0.0));

    for k in 1..=d {
        let mut acc = (0.0, 0.0);
        for i in 1..=k {
            let sign = if (i - 1) % 2 == 0 { 1.0 } else { -1.0 };
            let term = cmul_scalar(e[k - i], sign);
            let prod = cmul(term, power_sums[i - 1]);
            acc = cadd(acc, prod);
        }
        e.push(cdiv_scalar(acc, k as f64));
    }
    e[1..].to_vec() // drop e_0
}

/// The characteristic polynomial coefficients c_1..c_d.
///
/// c_k = (-1)^k · e_k. For a Hermitian ρ, every c_k is real.
pub fn char_poly_from_newton(power_sums: &[Complex], d: usize) -> Vec<Complex> {
    let e = newton_identities(power_sums, d);
    (1..=d)
        .map(|k| {
            let sign = if k % 2 == 0 { 1.0 } else { -1.0 };
            cmul_scalar(e[k - 1], sign)
        })
        .collect()
}

// ── Complex helpers ──────────────────────────────────────────────────────

#[inline]
fn cmul(a: Complex, b: Complex) -> Complex {
    (a.0 * b.0 - a.1 * b.1, a.0 * b.1 + a.1 * b.0)
}

#[inline]
fn cadd(a: Complex, b: Complex) -> Complex {
    (a.0 + b.0, a.1 + b.1)
}

#[inline]
fn cmul_scalar(a: Complex, s: f64) -> Complex {
    (a.0 * s, a.1 * s)
}

#[inline]
fn cdiv_scalar(a: Complex, s: f64) -> Complex {
    (a.0 / s, a.1 / s)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::leverrier::{leverrier_faddeev, power_sums};

    fn mixed_state(d: usize) -> Vec<Vec<Complex>> {
        let mut m = vec![vec![(0.0, 0.0); d]; d];
        for i in 0..d {
            m[i][i] = (1.0 / d as f64, 0.0);
        }
        m
    }

    #[test]
    fn newton_matches_faddeev_at_d4() {
        let d = 4;
        let rho = mixed_state(d);
        let p = power_sums(&rho, d);
        let c_newton = char_poly_from_newton(&p, d);
        let c_faddeev = leverrier_faddeev(&rho, d);
        for (a, b) in c_newton.iter().zip(c_faddeev.iter()) {
            assert!((a.0 - b.0).abs() < 1e-12, "real parts differ: {:?} vs {:?}", a, b);
            assert!((a.1 - b.1).abs() < 1e-12, "imag parts differ: {:?} vs {:?}", a, b);
        }
    }

    #[test]
    fn newton_matches_faddeev_at_d2() {
        let d = 2;
        let rho = mixed_state(d);
        let p = power_sums(&rho, d);
        let c_newton = char_poly_from_newton(&p, d);
        let c_faddeev = leverrier_faddeev(&rho, d);
        for (a, b) in c_newton.iter().zip(c_faddeev.iter()) {
            assert!((a.0 - b.0).abs() < 1e-12);
        }
    }

    #[test]
    fn newton_matches_faddeev_at_d6() {
        let d = 6;
        let rho = mixed_state(d);
        let p = power_sums(&rho, d);
        let c_newton = char_poly_from_newton(&p, d);
        let c_faddeev = leverrier_faddeev(&rho, d);
        for (a, b) in c_newton.iter().zip(c_faddeev.iter()) {
            assert!((a.0 - b.0).abs() < 1e-10);
        }
    }

    #[test]
    fn e1_is_p1() {
        let d = 4;
        let rho = mixed_state(d);
        let p = power_sums(&rho, d);
        let e = newton_identities(&p, d);
        assert!((e[0].0 - p[0].0).abs() < 1e-12);
    }

    #[test]
    fn coefficients_are_real_for_hermitian() {
        let d = 4;
        let rho = mixed_state(d);
        let p = power_sums(&rho, d);
        let c = char_poly_from_newton(&p, d);
        for (i, z) in c.iter().enumerate() {
            assert!(z.1.abs() < 1e-12, "c_{} has imaginary part {}", i + 1, z.1);
        }
    }
}
