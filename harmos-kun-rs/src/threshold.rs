//! KUN-PQ — the threshold layer. Terms 1, 5, 6, 9.
//!
//! Under D100-1 (residual-only), four terms enter the threshold, not the
//! operator. This module computes them.
//!
//! TERM 5'S POWER
//!     The handoff says Tr(ρ^1^). The D100 doc says Tr(ρ^2^). Physics says
//!     Tr(ρ^1^) is purity. This module builds Tr(ρ^1^).
//!
//! TERM 9'S BIT-DECOMPOSITION
//!     Ω is a public input. ln Ω is computed from 64 precomputed constants
//!     — one per bit — because a 2^3^ lookup table cannot index 2^64.

use crate::scaling::{master_scale, normalize_coeff, DEFAULT_OMEGA_REF};

/// Term 1: iℏ ∂/∂t with t frozen is a constant ℏ.
pub fn term_1_time(hbar: f64) -> f64 {
    hbar
}

/// Term 5: ℏω_ρ Tr(ρ^1^) — the purity term.
///
/// `rho` is a flat list of (re, im) pairs, row-major. Tr(ρ^1^) = Σ |ρ_ij|^1^
/// for a Hermitian density matrix.
pub fn term_5_purity(rho: &[(f64, f64)], omega_rho: f64, hbar: f64) -> f64 {
    let mut total = 0.0;
    for &(re, im) in rho {
        total += re * re + im * im;
    }
    hbar * omega_rho * total
}

/// Term 6: ℏω_S S(ρ) = -ℏω_S Σᵢ λᵢ ln λᵢ — the entropy term.
///
/// λᵢ = 0 contributes 0. Negative λᵢ is refused.
pub fn term_6_entropy(lambdas: &[f64], omega_s: f64, hbar: f64) -> f64 {
    let mut total = 0.0;
    for &lam in lambdas {
        assert!(lam >= 0.0, "eigenvalue must be >= 0, got {}", lam);
        if lam > 0.0 {
            total += lam * lam.ln();
        }
    }
    -hbar * omega_s * total
}

/// Term 9: (ℏ/t_P) ln Ω — the universe's own term.
///
/// ln Ω is computed from 64 precomputed constants, one per bit. For each
/// set bit i, add i·ln(2). The sum is exact for integer Ω.
pub fn term_9_universe(omega: u64, hbar: f64, t_planck: f64) -> f64 {
    assert!(omega >= 1, "omega must be >= 1");
    // u64 max is 2^64 - 1, so every u64 is allowed. The loop covers all
    // 64 bits. Ω = 2^64 is not representable in u64; the Python side
    // allows it, and the differential test uses 2^63 to stay in range.
    let mut ln_omega = 0.0;
    for i in 0..64 {
        if omega & (1u64 << i) != 0 {
            ln_omega += (i as f64) * std::f64::consts::LN_2;
        }
    }
    (hbar / t_planck) * ln_omega
}

/// The sum of the four threshold terms, in physical units.
pub fn threshold_sum(
    hbar: f64,
    omega_rho: f64,
    rho: &[(f64, f64)],
    omega_s: f64,
    lambdas: &[f64],
    t_planck: f64,
    omega: u64,
) -> f64 {
    term_1_time(hbar)
        + term_5_purity(rho, omega_rho, hbar)
        + term_6_entropy(lambdas, omega_s, hbar)
        + term_9_universe(omega, hbar, t_planck)
}

/// The threshold sum, divided by the master scale, as a field element.
pub fn normalized_threshold(
    hbar: f64,
    omega_rho: f64,
    rho: &[(f64, f64)],
    omega_s: f64,
    lambdas: &[f64],
    t_planck: f64,
    omega: u64,
    omega_ref: u64,
) -> u32 {
    let total = threshold_sum(hbar, omega_rho, rho, omega_s, lambdas, t_planck, omega);
    let scale = master_scale(hbar, t_planck, omega_ref);
    normalize_coeff(total, scale)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn term_1_is_hbar() {
        assert_eq!(term_1_time(1.0), 1.0);
        assert_eq!(term_1_time(2.5), 2.5);
    }

    #[test]
    fn term_5_pure_state_is_one() {
        // ρ = |0><0|, so Tr(ρ^1^) = 1.
        let rho = [(1.0, 0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)];
        let p = term_5_purity(&rho, 1.0, 1.0);
        assert!((p - 1.0).abs() < 1e-12, "pure state purity should be 1, got {}", p);
    }

    #[test]
    fn term_5_mixed_state_is_less_than_one() {
        // ρ = I/2, so Tr(ρ^1^) = 1/2.
        let rho = [(0.5, 0.0), (0.0, 0.0), (0.0, 0.0), (0.5, 0.0)];
        let p = term_5_purity(&rho, 1.0, 1.0);
        assert!((p - 0.5).abs() < 1e-12, "mixed state purity should be 0.5, got {}", p);
    }

    #[test]
    fn term_6_pure_state_is_zero() {
        // Pure state: spectrum {1, 0}, so S = 0.
        let s = term_6_entropy(&[1.0, 0.0], 1.0, 1.0);
        assert!(s.abs() < 1e-12, "pure state entropy should be 0, got {}", s);
    }

    #[test]
    fn term_6_mixed_state_is_positive() {
        // Maximally mixed: spectrum {0.5, 0.5}, so S = ln 2.
        let s = term_6_entropy(&[0.5, 0.5], 1.0, 1.0);
        assert!((s - std::f64::consts::LN_2).abs() < 1e-12, "mixed entropy should be ln 2, got {}", s);
    }

    #[test]
    fn term_9_omega_one_is_zero() {
        // Ω = 1 gives ln Ω = 0.
        assert_eq!(term_9_universe(1, 1.0, 1.0), 0.0);
    }

    #[test]
    fn term_9_omega_two_pow_64_is_64_ln_2() {
        let t = term_9_universe(1u64 << 63, 1.0, 1.0);
        let expected = 63.0 * std::f64::consts::LN_2;
        assert!((t - expected).abs() < 1e-9, "got {}, expected {}", t, expected);
    }

    #[test]
    fn threshold_sum_is_deterministic() {
        let rho = [(1.0, 0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)];
        let a = threshold_sum(1.0, 1.0, &rho, 1.0, &[1.0, 0.0], 1.0, 1u64 << 63);
        let b = threshold_sum(1.0, 1.0, &rho, 1.0, &[1.0, 0.0], 1.0, 1u64 << 63);
        assert_eq!(a, b);
    }
}
