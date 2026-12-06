//! KUN-PQ Section 5 — fixed-point range discipline.
//!
//! KoalaBear is 2^31 − 2^24 + 1 ≈ 2.13e9. Any value larger wraps silently.
//! A product of two 31-bit values is 62 bits — it fits in the intermediate,
//! but the result must be reduced. If the circuit does not prove the
//! reduction happened correctly, a value can wrap and the proof accepts a
//! wrong witness.
//!
//! THE TECHNIQUE
//!     Decompose every value into limbs. Prove each limb is in
//!     [0, 2^limb_bits). Prove the reconstruction equals the original.
//!
//! WHY 16-BIT LIMBS
//!     A 16-bit limb fits in a 31-bit field with room for the sum of two
//!     limbs (32 bits) and the product of two limbs (32 bits). 8-bit limbs
//!     would need 4 limbs per value; 16-bit needs 2.

#[cfg(test)]
use crate::field;


/// 16-bit limbs. A 31-bit value needs 2 limbs.
pub const LIMB_BITS: u32 = 16;
pub const LIMB_MASK: u64 = (1u64 << LIMB_BITS) - 1;
pub const LIMBS_PER_VALUE: usize = 2;

/// Split a value into limbs, least-significant first.
pub fn limb_decompose(value: u64) -> Vec<u64> {
    let mut limbs = Vec::with_capacity(LIMBS_PER_VALUE);
    for i in 0..LIMBS_PER_VALUE {
        limbs.push((value >> (i as u32 * LIMB_BITS)) & LIMB_MASK);
    }
    limbs
}

/// Put the limbs back together. The inverse of limb_decompose.
pub fn limb_recompose(limbs: &[u64]) -> u64 {
    let mut value = 0u64;
    for (i, &limb) in limbs.iter().enumerate() {
        value |= limb << (i as u32 * LIMB_BITS);
    }
    value
}

/// True when the limb is in [0, 2^limb_bits).
pub fn limb_in_range(limb: u64) -> bool {
    limb <= LIMB_MASK
}

/// Prove that value < 2^max_bits. Returns (ok, limbs).
pub fn range_check(value: u64, max_bits: u32) -> (bool, Vec<u64>) {
    if value >= (1u64 << max_bits) {
        return (false, Vec::new());
    }
    let limbs = limb_decompose(value);
    for &limb in &limbs {
        if !limb_in_range(limb) {
            return (false, limbs);
        }
    }
    if limb_recompose(&limbs) != value {
        return (false, limbs);
    }
    (true, limbs)
}

/// Prove that product = quotient · modulus + remainder.
pub fn prove_reduction(product: u64, modulus: u64) -> (u64, u64) {
    (product / modulus, product % modulus)
}

/// Verify the reduction proof.
pub fn prove_reduction_holds(product: u64, quotient: u64, remainder: u64,
                             modulus: u64) -> bool {
    if remainder >= modulus {
        return false;
    }
    product == quotient * modulus + remainder
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn small_value_fits() {
        let (ok, limbs) = range_check(12345, 31);
        assert!(ok);
        assert_eq!(limb_recompose(&limbs), 12345);
    }

    #[test]
    fn value_at_2_31_does_not_fit() {
        let (ok, _) = range_check(1u64 << 31, 31);
        assert!(!ok);
    }

    #[test]
    fn value_at_2_31_minus_1_fits() {
        let (ok, _) = range_check((1u64 << 31) - 1, 31);
        assert!(ok);
    }

    #[test]
    fn limb_decompose_recompose_roundtrip() {
        for v in [0u64, 1, 65535, 65536, 123456, (1u64 << 31) - 1] {
            let limbs = limb_decompose(v);
            assert_eq!(limb_recompose(&limbs), v, "v={}", v);
        }
    }

    #[test]
    fn reduction_holds_for_a_product() {
        let a = 1_000_000u64;
        let b = 1_000_000u64;
        let product = a * b;
        let (q, r) = prove_reduction(product, field::P);
        assert!(prove_reduction_holds(product, q, r, field::P));
    }

    #[test]
    fn wrong_quotient_fails() {
        let product = 1_000_000u64 * 1_000_000u64;
        let (q, r) = prove_reduction(product, field::P);
        assert!(!prove_reduction_holds(product, q + 1, r, field::P));
    }

    #[test]
    fn remainder_at_modulus_fails() {
        let product = 1_000_000u64 * 1_000_000u64;
        let (q, _) = prove_reduction(product, field::P);
        assert!(!prove_reduction_holds(product, q, field::P, field::P));
    }
}
