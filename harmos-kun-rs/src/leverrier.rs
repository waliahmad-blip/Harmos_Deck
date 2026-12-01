//! KUN-PQ Section 2 — power sums via Leverrier–Faddeev, on ρ only.
//!
//! The advisor found Section 2 was half redundant. Leverrier–Faddeev runs
//! ONCE, on ρ, because the entropy term needs the spectrum. The separate
//! spectral argument for M is dropped.
//!
//! d is frozen at 4. The Faddeev cost grows as d⁴. At d = 4 the matrix is
//! 4×4 and the cost is ~192 mult gates. At d coupled to N = 11 it would be
//! 2048×2048 and impossible.
//!
//! Complex quantities are (re, im) pairs. There is no sqrt(-1) in the field.

/// A complex number as (re, im).
pub type Complex = (f64, f64);

/// A d×d complex matrix, row-major.
pub type Matrix = Vec<Vec<Complex>>;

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

/// Complex matrix multiply. The cost is d³ complex mults.
pub fn matmul(a: &Matrix, b: &Matrix) -> Matrix {
    let d = a.len();
    let mut c = vec![vec![(0.0, 0.0); d]; d];
    for i in 0..d {
        for j in 0..d {
            let mut acc = (0.0, 0.0);
            for k in 0..d {
                acc = cadd(acc, cmul(a[i][k], b[k][j]));
            }
            c[i][j] = acc;
        }
    }
    c
}

/// The trace: sum of diagonal entries.
pub fn trace(a: &Matrix) -> Complex {
    let d = a.len();
    let mut acc = (0.0, 0.0);
    for i in 0..d {
        acc = cadd(acc, a[i][i]);
    }
    acc
}

/// p_k = Tr(ρ^k) for k = 1..d.
pub fn power_sums(rho: &Matrix, d: usize) -> Vec<Complex> {
    assert_eq!(rho.len(), d, "rho must be {}×{}", d, d);
    let mut sums = Vec::with_capacity(d);
    let mut current = rho.clone();
    for _ in 0..d {
        sums.push(trace(&current));
        current = matmul(&current, rho);
    }
    sums
}

/// The characteristic polynomial coefficients c_1..c_d via Leverrier–Faddeev.
pub fn leverrier_faddeev(rho: &Matrix, d: usize) -> Vec<Complex> {
    assert_eq!(rho.len(), d, "rho must be {}×{}", d, d);

    let mut m: Matrix = vec![vec![(0.0, 0.0); d]; d];
    for i in 0..d {
        m[i][i] = (1.0, 0.0);
    }

    let mut coeffs = Vec::with_capacity(d);
    for k in 1..=d {
        let rho_m = matmul(rho, &m);
        let tr = trace(&rho_m);
        let c_k = (-tr.0 / k as f64, -tr.1 / k as f64);
        coeffs.push(c_k);

        let mut next = vec![vec![(0.0, 0.0); d]; d];
        for i in 0..d {
            for j in 0..d {
                let diag = if i == j { c_k } else { (0.0, 0.0) };
                next[i][j] = cadd(rho_m[i][j], diag);
            }
        }
        m = next;
    }
    coeffs
}

#[cfg(test)]
mod tests {
    use super::*;

    fn pure_state(d: usize) -> Matrix {
        let mut m = vec![vec![(0.0, 0.0); d]; d];
        m[0][0] = (1.0, 0.0);
        m
    }

    fn mixed_state(d: usize) -> Matrix {
        let mut m = vec![vec![(0.0, 0.0); d]; d];
        for i in 0..d {
            m[i][i] = (1.0 / d as f64, 0.0);
        }
        m
    }

    #[test]
    fn pure_state_p1_is_one() {
        let p = power_sums(&pure_state(4), 4);
        assert!((p[0].0 - 1.0).abs() < 1e-12);
    }

    #[test]
    fn pure_state_p2_is_one() {
        // Tr(ρ^1^) = 1 for a pure state.
        let p = power_sums(&pure_state(4), 4);
        assert!((p[1].0 - 1.0).abs() < 1e-12);
    }

    #[test]
    fn mixed_state_p2_is_one_over_d() {
        // Tr(ρ^1^) = 1/d for the maximally mixed state.
        let p = power_sums(&mixed_state(4), 4);
        assert!((p[1].0 - 0.25).abs() < 1e-12);
    }

    #[test]
    fn power_sums_are_deterministic() {
        let a = power_sums(&mixed_state(4), 4);
        let b = power_sums(&mixed_state(4), 4);
        assert_eq!(a, b);
    }

    #[test]
    fn leverrier_c1_is_minus_trace() {
        // c_1 = -Tr(ρ) = -1 for any density matrix.
        let c = leverrier_faddeev(&mixed_state(4), 4);
        assert!((c[0].0 - (-1.0)).abs() < 1e-12);
    }

    #[test]
    fn leverrier_pure_state_c1_is_minus_one() {
        let c = leverrier_faddeev(&pure_state(4), 4);
        assert!((c[0].0 - (-1.0)).abs() < 1e-12);
    }
}
