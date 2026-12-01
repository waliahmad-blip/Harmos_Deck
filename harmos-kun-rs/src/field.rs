//! KoalaBear field arithmetic — 2^31 − 2^24 + 1.
//!
//! One prime, one reduction. The whole field fits in a u32. Every operation
//! is a u64 intermediate and one modulo. That is the entire implementation.
//!
//! WHY HAND-WRITTEN, NOT PLONKY3
//!     plonky3 ships SIMD KoalaBear. It is faster and battle-tested. But for
//!     a differential test against the Python reference, a 50-line auditable
//!     implementation is better: if the two disagree, the bug is in one of
//!     two small files, not in a dependency. The prover swaps to plonky3 when
//!     Section 5 is drawn; this file stays as the reference.

/// The KoalaBear prime: 2^31 − 2^24 + 1.
pub const P: u64 = 2_130_706_433;

/// Reduce an integer into the field.
#[inline]
pub fn reduce(x: u64) -> u32 {
    (x % P) as u32
}

/// Field addition.
#[inline]
pub fn add(a: u32, b: u32) -> u32 {
    reduce(a as u64 + b as u64)
}

/// Field subtraction.
#[inline]
pub fn sub(a: u32, b: u32) -> u32 {
    reduce(a as u64 + P - b as u64)
}

/// Field multiplication. The intermediate is at most (2^31)^2 = 2^62, which
/// fits in u64 with room to spare.
#[inline]
pub fn mul(a: u32, b: u32) -> u32 {
    reduce(a as u64 * b as u64)
}

/// Field negation.
#[inline]
pub fn neg(a: u32) -> u32 {
    if a == 0 { 0 } else { (P - a as u64) as u32 }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn prime_is_correct() {
        assert_eq!(P, (1u64 << 31) - (1u64 << 24) + 1);
    }

    #[test]
    fn add_wraps() {
        let a = (P - 1) as u32;
        assert_eq!(add(a, 1), 0);
    }

    #[test]
    fn sub_wraps() {
        assert_eq!(sub(0, 1), (P - 1) as u32);
    }

    #[test]
    fn mul_identity() {
        assert_eq!(mul(12345, 1), 12345);
    }

    #[test]
    fn mul_zero() {
        assert_eq!(mul(12345, 0), 0);
    }

    #[test]
    fn neg_is_additive_inverse() {
        for a in [0u32, 1, 2, 1000, (P - 1) as u32] {
            assert_eq!(add(a, neg(a)), 0, "a={}", a);
        }
    }

    #[test]
    fn distributes() {
        let a = 12345u32;
        let b = 67890u32;
        let c = 11111u32;
        assert_eq!(mul(a, add(b, c)), add(mul(a, b), mul(a, c)));
    }
}
