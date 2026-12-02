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

#[inline]
fn csub(a: Complex, b: Complex) -> Complex {
    (a.0 - b.0, a.1 - b.1)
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

// ── Direct purity (O(N²), no eigenvalues) ────────────────────────────────

/// Tr(ρ^1^) = Σ_{i,j} |ρ_ij|^1^ for Hermitian ρ. O(N²), no eigenvalues.
pub fn purity_direct(rho: &Matrix) -> f64 {
    let n = rho.len();
    let mut total = 0.0;
    for i in 0..n {
        for j in 0..n {
            total += cabs(rho[i][j]).powi(2);
        }
    }
    total
}

// ── Verified spectral decomposition (Option D, v2) ───────────────────────

/// Verify that ρ = U Λ U†, where Λ = diag(λ^1^,...,λₙ).
///
/// The prover computes the spectral decomposition off-circuit. The circuit
/// verifies:
///   1. ρ U = U Λ       (eigenpair equation)
///   2. U† U = I        (unitarity)
///   3. λᵢ ≥ 0          (non-negative)
///   4. Σ λᵢ = 1        (trace)
///
/// ANY valid decomposition is accepted. Eigenvectors are not unique,
/// especially under degeneracy.
pub fn verify_spectral_decomposition(
    rho: &Matrix,
    u: &Matrix,
    lambdas: &[f64],
    tol: f64,
) -> (bool, Vec<String>) {
    let n = rho.len();
    let mut failures = Vec::new();

    if u.len() != n || u.iter().any(|row| row.len() != n) {
        return (false, vec![format!("U must be {}×{}", n, n)]);
    }
    if lambdas.len() != n {
        return (false, vec![format!("lambdas must have {} entries", n)]);
    }

    // 1. ρ U = U Λ
    let rho_u = matmul(rho, u);
    for i in 0..n {
        for j in 0..n {
            let expected = cmul_scalar(u[i][j], lambdas[j]);
            if cabs(csub(rho_u[i][j], expected)) > tol {
                failures.push(format!("ρU ≠ UΛ at ({},{})", i, j));
            }
        }
    }

    // 2. U† U = I
    let mut u_dag = vec![vec![(0.0, 0.0); n]; n];
    for i in 0..n {
        for j in 0..n {
            u_dag[i][j] = cconj(u[j][i]);
        }
    }
    let u_dag_u = matmul(&u_dag, u);
    for i in 0..n {
        for j in 0..n {
            let expected = if i == j { (1.0, 0.0) } else { (0.0, 0.0) };
            if cabs(csub(u_dag_u[i][j], expected)) > tol {
                failures.push(format!("U†U ≠ I at ({},{})", i, j));
            }
        }
    }

    // 3. λᵢ ≥ 0
    for (i, &lam) in lambdas.iter().enumerate() {
        if lam < -tol {
            failures.push(format!("λ_{} = {} is negative", i, lam));
        }
    }

    // 4. Σ λᵢ = 1
    let total: f64 = lambdas.iter().sum();
    if (total - 1.0).abs() > tol {
        failures.push(format!("Σλᵢ = {}, expected 1", total));
    }

    (failures.is_empty(), failures)
}

/// S(ρ) = -Σ λᵢ ln λᵢ, with the convention 0 ln 0 = 0.
pub fn entropy_from_spectrum(lambdas: &[f64]) -> f64 {
    let mut total = 0.0;
    for &lam in lambdas {
        assert!(lam >= 0.0, "eigenvalue must be >= 0, got {}", lam);
        if lam > 0.0 {
            total += lam * lam.ln();
        }
    }
    -total
}

// ── Complex helpers (added for spectral verify) ──────────────────────

#[inline]
fn cabs(a: Complex) -> f64 {
    (a.0 * a.0 + a.1 * a.1).sqrt()
}

#[inline]
fn cconj(a: Complex) -> Complex {
    (a.0, -a.1)
}

#[inline]
fn cmul_scalar(a: Complex, s: f64) -> Complex {
    (a.0 * s, a.1 * s)
}
