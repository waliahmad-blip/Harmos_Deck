//! KUN-FL Stage 1b: lifted FRI fold/commit primitive over F_{FP^34}.
//! Byte-exact mirror of harmos-backend/src/harmos/lib/kun/fri_ext.py (Stage 1a).
//!
//! GOLDEN RULE: a folded value is a 34-coefficient element and is compared AS
//! AN ELEMENT. No consumer may index [0].
//!
//! INVERSION NOTE: the fold's scalar factors are 1/2 and 1/(2x) with x a
//! base-field domain point. Embedding is a field homomorphism, so the inverse
//! of an embedded base-field element IS the embedded base-field inverse: no
//! general extension-field inversion is needed here. A general inverse is
//! deferred to Stage 1c if a non-base-field inversion appears.

use crate::challenge_sites_ext34 as cs;
use crate::ext_field34 as ef;

pub const DIGEST_DOMAIN: &[u8] = b"kun/fri/deep/v5";
pub const LEAF_PREFIX: &[u8] = b"kun/fri/deep/leaf/v5";
pub const NODE_PREFIX: &[u8] = b"kun/fri/deep/node/v5";
pub const TAG_ALPHA: &[u8] = b"kun/fri/deep/alpha/v5";

/// Base-field multiply (FP = 3*2^30 + 1).
pub fn fp_mul(a: u64, b: u64) -> u64 {
    ((a as u128 * b as u128) % ef::FP as u128) as u64
}

/// Base-field power by squaring.
pub fn fp_pow(mut a: u64, mut e: u64) -> u64 {
    let mut r: u64 = 1;
    a %= ef::FP;
    while e > 0 {
        if e & 1 == 1 {
            r = fp_mul(r, a);
        }
        a = fp_mul(a, a);
        e >>= 1;
    }
    r
}

/// Base-field inverse by Fermat. Self-tested: fp_mul(a, fp_inv(a)) == 1.
pub fn fp_inv(a: u64) -> u64 {
    let a = a % ef::FP;
    if a == 0 {
        return 0;
    }
    fp_pow(a, ef::FP - 2)
}

pub fn embed(v: u64) -> ef::Elem {
    let mut e = ef::ZERO;
    e[0] = v % ef::FP;
    e
}

pub fn consumed_alphabet_bits() -> f64 {
    (ef::DEG as f64) * (ef::FP as f64).log2()
}

pub fn fs_alpha_ext34(round_index: u32, root: &[u8]) -> ef::Elem {
    cs::ext34_draw(TAG_ALPHA, &[root, &round_index.to_be_bytes()])
}

pub fn fold_ext(v1: &ef::Elem, v2: &ef::Elem, x: u64, alpha: &ef::Elem) -> ef::Elem {
    let inv2 = fp_inv(2);
    let inv2x = fp_inv(fp_mul(2, x % ef::FP));
    let s = ef::scalar(inv2, &ef::add(v1, v2));
    let d = ef::scalar(inv2x, &ef::sub(v1, v2));
    ef::add(&s, &ef::mul(alpha, &d))
}

pub fn fold_residual(v1: &ef::Elem, v2: &ef::Elem, x: u64, alpha: &ef::Elem,
                     claimed: &ef::Elem) -> ef::Elem {
    ef::sub(&fold_ext(v1, v2, x, alpha), claimed)
}

pub fn fold_accepts(v1: &ef::Elem, v2: &ef::Elem, x: u64, alpha: &ef::Elem,
                    claimed: &ef::Elem) -> bool {
    fold_residual(v1, v2, x, alpha, claimed) == ef::ZERO
}

pub fn leaf_payload(v: &ef::Elem) -> Vec<u8> {
    let mut out = Vec::with_capacity(LEAF_PREFIX.len() + 4 * ef::DEG);
    out.extend_from_slice(LEAF_PREFIX);
    for c in v.iter() {
        out.extend_from_slice(&((*c % ef::FP) as u32).to_be_bytes());
    }
    out
}

pub fn leaf_hash(v: &ef::Elem) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    crate::kun_digest::hash_digest(&leaf_payload(v), DIGEST_DOMAIN)
}

pub fn node_hash(left: &[u8; crate::kun_digest::DIGEST_BYTES], right: &[u8; crate::kun_digest::DIGEST_BYTES]) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut buf = Vec::with_capacity(NODE_PREFIX.len() + 384);
    buf.extend_from_slice(NODE_PREFIX);
    buf.extend_from_slice(left);
    buf.extend_from_slice(right);
    crate::kun_digest::hash_digest(&buf, DIGEST_DOMAIN)
}

pub fn merkle_root(leaves: &[[u8; crate::kun_digest::DIGEST_BYTES]]) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut level: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = leaves.to_vec();
    while level.len() > 1 {
        let mut next: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = Vec::with_capacity(level.len() / 2);
        let mut i = 0usize;
        while i + 1 < level.len() {
            next.push(node_hash(&level[i], &level[i + 1]));
            i += 2;
        }
        level = next;
    }
    level[0]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fp_inv_roundtrip() {
        for a in [1u64, 2, 3, 7, 123456789, ef::FP - 1] {
            assert_eq!(fp_mul(a, fp_inv(a)), 1);
        }
    }

    #[test]
    fn fold_is_linear() {
        let alpha = fs_alpha_ext34(1, b"alpha-test");
        let x = 12345u64;
        let (a1, a2, b1, b2) = (embed(11), embed(22), embed(33), embed(44));
        let lhs = ef::add(&fold_ext(&a1, &a2, x, &alpha), &fold_ext(&b1, &b2, x, &alpha));
        let rhs = fold_ext(&ef::add(&a1, &b1), &ef::add(&a2, &b2), x, &alpha);
        assert_eq!(lhs, rhs);
    }

    #[test]
    fn coeff0_only_value_is_rejected() {
        let alpha = fs_alpha_ext34(3, b"reject-test");
        let x = 777u64;
        let (v1, v2) = (embed(5), embed(9));
        let honest = fold_ext(&v1, &v2, x, &alpha);
        assert!(fold_accepts(&v1, &v2, x, &alpha, &honest));
        let mut bad = honest;
        bad[17] = (bad[17] + 1) % ef::FP;
        assert!(bad[0] == honest[0]);
        assert!(!fold_accepts(&v1, &v2, x, &alpha, &bad));
    }

    #[test]
    fn leaf_commits_every_coefficient() {
        let mut base = ef::ONE;
        base[5] = 42;
        let mut other = base;
        other[20] = (other[20] + 1) % ef::FP;
        assert_ne!(leaf_hash(&base), leaf_hash(&other));
    }

    #[test]
    fn leaf_payload_len_is_136_plus_prefix() {
        assert_eq!(leaf_payload(&embed(7)).len(), LEAF_PREFIX.len() + 136);
    }
}
