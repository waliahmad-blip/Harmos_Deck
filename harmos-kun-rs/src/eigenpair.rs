//! KUN-PQ Section 4 — eigenpair residual, Half B only.
//!
//! The advisor found Section 4 was half redundant. Half A (characteristic
//! root via Horner) exists only to justify λ. Half B (‖Mv − λv‖ ≤ τ
//! per-coordinate) already forces λ to be an eigenvalue whenever M is
//! Hermitian.
//!
//! So Section 4 is Half B only: given M, v, λ, verify that Mv = λv within
//! τ per coordinate. That is the eigenpair.
//!
//! THE ALIASING WARNING (Khayyam)
//!     p(λ) = 0 proves λ is an eigenvalue. It does NOT prove your v. An
//!     impostor witness can ride a correct λ. The per-coordinate check is
//!     what catches the impostor v.

use crate::leverrier::{Complex, Matrix};

/// Complex multiply: (a+bi)(c+di) = (ac-bd) + (ad+bc)i.
#[inline]
fn cmul(a: Complex, b: Complex) -> Complex {
    (a.0 * b.0 - a.1 * b.1, a.0 * b.1 + a.1 * b.0)
}

/// Complex add.
#[inline]
fn cadd(a: Complex, b: Complex) -> Complex {
    (a.0 + b.0, a.1 + b.1)
}

/// Complex subtract.
#[inline]
fn csub(a: Complex, b: Complex) -> Complex {
    (a.0 - b.0, a.1 - b.1)
}

/// Complex magnitude.
#[inline]
fn cabs(a: Complex) -> f64 {
    (a.0 * a.0 + a.1 * a.1).sqrt()
}

/// Complex matrix-vector multiply. The cost is d² complex mults.
pub fn matvec(m: &Matrix, v: &[Complex]) -> Vec<Complex> {
    let d = m.len();
    assert_eq!(v.len(), d, "v must have {} components", d);
    let mut out = Vec::with_capacity(d);
    for i in 0..d {
        let mut acc = (0.0, 0.0);
        for j in 0..d {
            acc = cadd(acc, cmul(m[i][j], v[j]));
        }
        out.push(acc);
    }
    out
}

/// The residual vector Mv − λv, one component per row.
pub fn eigenpair_residual(m: &Matrix, v: &[Complex], lam: Complex) -> Vec<Complex> {
    let mv = matvec(m, v);
    mv.iter()
        .zip(v.iter())
        .map(|(&mvi, &vi)| csub(mvi, cmul(lam, vi)))
        .collect()
}

/// The max component magnitude of the residual.
pub fn eigenpair_residual_norm(m: &Matrix, v: &[Complex], lam: Complex) -> f64 {
    let r = eigenpair_residual(m, v, lam);
    r.iter().map(|&z| cabs(z)).fold(0.0_f64, f64::max)
}

/// True when Mv = λv within τ per coordinate.
pub fn is_eigenpair(m: &Matrix, v: &[Complex], lam: Complex, tau: f64) -> bool {
    eigenpair_residual_norm(m, v, lam) <= tau
}

#[cfg(test)]
mod tests {
    use super::*;

    fn diagonal(d: usize) -> Matrix {
        let mut m = vec![vec![(0.0, 0.0); d]; d];
        for i in 0..d {
            m[i][i] = ((i + 1) as f64, 0.0);
        }
        m
    }

    fn basis(d: usize, i: usize) -> Vec<Complex> {
        let mut v = vec![(0.0, 0.0); d];
        v[i] = (1.0, 0.0);
        v
    }

    #[test]
    fn correct_eigenpair_has_zero_residual() {
        let m = diagonal(4);
        let v = basis(4, 2); // e_3
        let lam = (3.0, 0.0);
        assert!(eigenpair_residual_norm(&m, &v, lam) < 1e-12);
    }

    #[test]
    fn wrong_lambda_has_nonzero_residual() {
        let m = diagonal(4);
        let v = basis(4, 2);
        let lam = (3.5, 0.0);
        assert!(eigenpair_residual_norm(&m, &v, lam) > 0.1);
    }

    #[test]
    fn wrong_vector_has_nonzero_residual() {
        let m = diagonal(4);
        let v = basis(4, 1); // e_2, not e_3
        let lam = (3.0, 0.0);
        assert!(eigenpair_residual_norm(&m, &v, lam) > 0.1);
    }

    #[test]
    fn is_eigenpair_accepts_correct() {
        let m = diagonal(4);
        let v = basis(4, 2);
        assert!(is_eigenpair(&m, &v, (3.0, 0.0), 1e-9));
    }

    #[test]
    fn is_eigenpair_rejects_wrong_lambda() {
        let m = diagonal(4);
        let v = basis(4, 2);
        assert!(!is_eigenpair(&m, &v, (3.5, 0.0), 1e-9));
    }

    #[test]
    fn is_eigenpair_rejects_wrong_vector() {
        let m = diagonal(4);
        let v = basis(4, 1);
        assert!(!is_eigenpair(&m, &v, (3.0, 0.0), 1e-9));
    }

    #[test]
    fn residual_is_deterministic() {
        let m = diagonal(4);
        let v = basis(4, 2);
        let a = eigenpair_residual(&m, &v, (3.0, 0.0));
        let b = eigenpair_residual(&m, &v, (3.0, 0.0));
        assert_eq!(a, b);
    }
}
