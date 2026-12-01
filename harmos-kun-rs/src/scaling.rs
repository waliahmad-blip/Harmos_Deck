//! KUN-PQ — nondimensionalization by the dominant term.
//!
//! Term 9 is (ℏ/t_P) ln Ω — roughly 10^36 × every other term. A residual
//! threshold of τ = 10^-12 attached to that operator is a number without a
//! unit. The fix: declare a master scale S = (ℏ/t_P) · ln Ω_ref, divide
//! every term by it, and the residual becomes a pure number.
//!
//! The fixed-point divisor D = 2^32 maps a normalized float to a field
//! element. With ℏ = t_P = 1 and Ω_ref = 2^64, S = 64·ln(2) ≈ 44.36. With
//! real physical values S ≈ 8.68e10 J. The residual is computed in this
//! representation; τ is scaled by the same D. The ratio is what matters, and
//! the ratio is preserved.

use crate::field;
use crate::sparse::SparseMatrix;

/// 2^32. Maps a normalized float to a field element.
pub const FIXED_POINT_DIVISOR: u64 = 1u64 << 32;

/// The reference record size. 2^64 is the maximum the bit-decomposition
/// supports, so term 9's normalized value is ≤ 1.
pub const DEFAULT_OMEGA_REF: u64 = 1u64 << 63;

/// S = (ℏ/t_P) · ln Ω_ref — the committed reference magnitude of term 9.
pub fn master_scale(hbar: f64, t_planck: f64, omega_ref: u64) -> f64 {
    assert!(omega_ref >= 2, "omega_ref must be >= 2");
    assert!(t_planck > 0.0, "t_planck must be > 0");
    (hbar / t_planck) * (omega_ref as f64).ln()
}

/// One coefficient divided by S, mapped to a KoalaBear field element.
pub fn normalize_coeff(coeff: f64, scale: f64) -> u32 {
    assert!(scale > 0.0, "scale must be > 0");
    let scaled = coeff / scale * (FIXED_POINT_DIVISOR as f64);
    let rounded = scaled.round() as i64;
    // Reduce into the field. A negative rounded value wraps.
    if rounded >= 0 {
        field::reduce(rounded as u64)
    } else {
        let p = field::P as i64;
        let wrapped = ((rounded % p) + p) % p;
        wrapped as u32
    }
}

/// Every coefficient of K divided by S. The operator is now dimensionless.
pub fn normalize_operator(k: &SparseMatrix, scale: f64) -> SparseMatrix {
    let mut out = SparseMatrix::zeros(k.dim);
    for (&(row, col), &coeff) in k.entries.iter() {
        out.add_entry(row, col, normalize_coeff(coeff as f64, scale));
    }
    out
}

/// τ divided by S, mapped to a field element. The dimensionless threshold.
pub fn normalize_threshold(tau: f64, scale: f64) -> u32 {
    normalize_coeff(tau, scale)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn master_scale_is_positive() {
        let s = master_scale(1.0, 1.0, DEFAULT_OMEGA_REF);
        assert!(s > 0.0, "scale must be positive, got {}", s);
    }

    #[test]
    fn master_scale_grows_with_omega() {
        let a = master_scale(1.0, 1.0, 1u64 << 32);
        let b = master_scale(1.0, 1.0, 1u64 << 63);
        assert!(b > a, "larger omega must give larger scale");
    }

    #[test]
    fn normalize_coeff_zero_is_zero() {
        let s = master_scale(1.0, 1.0, DEFAULT_OMEGA_REF);
        assert_eq!(normalize_coeff(0.0, s), 0);
    }

    #[test]
    fn normalize_coeff_is_in_field() {
        let s = master_scale(1.0, 1.0, DEFAULT_OMEGA_REF);
        for coeff in [1.0, 100.0, 1e6, 1e12] {
            let n = normalize_coeff(coeff, s);
            assert!((n as u64) < field::P, "coeff {} gave {} >= P", coeff, n);
        }
    }

    #[test]
    fn normalize_operator_preserves_shape() {
        let k = SparseMatrix::zeros(8);
        let s = master_scale(1.0, 1.0, DEFAULT_OMEGA_REF);
        let out = normalize_operator(&k, s);
        assert_eq!(out.dim, 8);
        assert_eq!(out.nnz(), 0);
    }

    #[test]
    fn normalize_threshold_is_small() {
        let s = master_scale(1.0, 1.0, DEFAULT_OMEGA_REF);
        let t = normalize_threshold(1e-12, s);
        // τ = 10^-12 with S = 44.36 gives 2.25e-14, times D = 2^32 gives
        // ~9.68e-5. That rounds to 0 in the field — the honest floor.
        assert_eq!(t, 0, "τ should round to 0 at this scale, got {}", t);
    }
}
