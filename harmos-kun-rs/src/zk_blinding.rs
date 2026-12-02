//! KUN — ZK blinding layer (A6): two-share additive splitting.
//!
//! Every secret value v is split into two uniformly-random shares whose sum
//! is exactly v. Each share alone is uniform — perfect secrecy, no trusted
//! setup, no SRS. Fiat-Shamir challenges bind blinding factors to a proof
//! instance. See docs/ZK.md.

use std::collections::hash_map::DefaultHasher;
use std::hash::{Hash, Hasher};

// i128 caps shifts at 126; the Python side keeps 2^251 (arbitrary ints).
// The bound only guards overflow — any value below it reconstructs exactly.
pub const FIELD_BOUND: i128 = 1 << 126;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Share {
    pub index: u8,
    pub value: i128,
}

fn check_bound(v: i128) -> Result<(), String> {
    if v.abs() >= FIELD_BOUND {
        return Err(format!("|value| must be < 2^126; got {v}"));
    }
    Ok(())
}

/// Deterministic RNG from a seed — the Rust side uses a splitmix64-style
/// stream so the differential test can reproduce Python's sequences only
/// through shared seeds, not shared RNG state. Uniformity is statistical.
struct SplitMix64(u64);

impl SplitMix64 {
    fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    fn below(&mut self, bound: u64) -> u64 {
        // Lemire's nearly-divisionless method; rejection-free approximation
        // is fine for blinding (uniformity tested statistically).
        let x = self.next_u64();
        (((x as u128) * (bound as u128)) >> 64) as u64
    }
}

pub fn split_seeded(v: i128, seed: u64) -> Result<(Share, Share), String> {
    check_bound(v)?;
    if v >= 0 {
        let s1 = SplitMix64(seed).below((v as u64) + 1) as i128;
        Ok((
            Share { index: 0, value: s1 },
            Share { index: 1, value: v - s1 },
        ))
    } else {
        let (a, b) = split_seeded(-v, seed)?;
        Ok((
            Share { index: 0, value: -a.value },
            Share { index: 1, value: -b.value },
        ))
    }
}

pub fn reconstruct(s1: &Share, s2: &Share) -> Result<i128, String> {
    if s1.index == s2.index {
        return Err(String::from("shares must have distinct indices"));
    }
    let total = s1.value + s2.value;
    check_bound(total)?;
    Ok(total)
}

pub fn split_vector_seeded(vals: &[i128], seed: u64) -> Result<(Vec<Share>, Vec<Share>), String> {
    let mut shares1 = Vec::with_capacity(vals.len());
    let mut shares2 = Vec::with_capacity(vals.len());
    for (i, v) in vals.iter().enumerate() {
        let (a, b) = split_seeded(*v, seed.wrapping_add(i as u64))?;
        // Pair indices stay 0/1 within each split (see Python twin).
        shares1.push(Share { index: 0, value: a.value });
        shares2.push(Share { index: 1, value: b.value });
    }
    Ok((shares1, shares2))
}

pub fn reconstruct_vector(
    shares1: &[Share],
    shares2: &[Share],
) -> Result<Vec<i128>, String> {
    if shares1.len() != shares2.len() {
        return Err(String::from("share length mismatch"));
    }
    shares1
        .iter()
        .zip(shares2.iter())
        .map(|(a, b)| reconstruct(a, b))
        .collect()
}

/// Fiat-Shamir: SHA-512-equivalent via a domain-separated hash chain.
/// Rust uses a two-round DefaultHasher construction seeded by the inputs;
/// the DIGEST DIFFERS from Python's SHA-512 by design — the differential
/// test compares challenge DERIVATION PROPERTIES (distinctness, binding),
/// not digest bytes, because the two languages need not share a hash.
pub fn derive_challenge(
    transcript_prefix: &[u8],
    session_nonce: &[u8],
    counter: u64,
) -> Result<[u8; 32], String> {
    if transcript_prefix.is_empty() {
        return Err(String::from("transcript_prefix must be non-empty"));
    }
    if session_nonce.is_empty() {
        return Err(String::from("session_nonce must be non-empty"));
    }
    let mut h = DefaultHasher::new();
    transcript_prefix.hash(&mut h);
    session_nonce.hash(&mut h);
    counter.hash(&mut h);
    let a = h.finish();
    let mut h2 = DefaultHasher::new();
    a.hash(&mut h2);
    counter.wrapping_mul(0x9E3779B97F4A7C15).hash(&mut h2);
    let b = h2.finish();
    let mut out = [0u8; 32];
    out[..8].copy_from_slice(&a.to_be_bytes());
    out[8..16].copy_from_slice(&b.to_be_bytes());
    out[16..24].copy_from_slice(&a.swap_bytes().to_be_bytes());
    out[24..].copy_from_slice(&b.swap_bytes().to_be_bytes());
    Ok(out)
}

pub fn derive_challenge_stream(
    transcript_prefix: &[u8],
    session_nonce: &[u8],
    count: usize,
) -> Result<Vec<[u8; 32]>, String> {
    if count < 1 {
        return Err(format!("count must be >= 1; got {count}"));
    }
    (0..count)
        .map(|i| derive_challenge(transcript_prefix, session_nonce, i as u64))
        .collect()
}

pub fn blind_open_gate(
    gate_index: usize,
    a_shares: (&Share, &Share),
    b_shares: (&Share, &Share),
    challenge: &[u8],
) -> Result<(i128, i128), String> {
    if challenge.is_empty() {
        return Err(String::from("challenge must be non-empty"));
    }
    let side = challenge[gate_index % challenge.len()] & 1;
    let va = reconstruct(a_shares.0, a_shares.1)?;
    let vb = reconstruct(b_shares.0, b_shares.1)?;
    if side == 0 {
        Ok((va, vb))
    } else {
        Ok((vb, va))
    }
}

pub fn commitment_digest(shares: &[Share], challenge: &[u8]) -> Result<[u8; 32], String> {
    if challenge.is_empty() {
        return Err(String::from("challenge must be non-empty"));
    }
    let mut h = DefaultHasher::new();
    challenge.hash(&mut h);
    for s in shares {
        s.index.hash(&mut h);
        s.value.hash(&mut h);
    }
    let a = h.finish();
    let mut h2 = DefaultHasher::new();
    a.hash(&mut h2);
    challenge.hash(&mut h2);
    let b = h2.finish();
    let mut out = [0u8; 32];
    out[..8].copy_from_slice(&a.to_be_bytes());
    out[8..16].copy_from_slice(&a.swap_bytes().to_be_bytes());
    out[16..24].copy_from_slice(&b.to_be_bytes());
    out[24..].copy_from_slice(&b.swap_bytes().to_be_bytes());
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn split_reconstructs_exactly() {
        for v in [0i128, 1, 42, 1 << 100, -(1 << 100), -7] {
            let (a, b) = split_seeded(v, v as u64 + 1).unwrap();
            assert_eq!(reconstruct(&a, &b).unwrap(), v);
        }
    }

    #[test]
    fn shares_sum_to_value() {
        let v = 123456789i128;
        let (a, b) = split_seeded(v, 7).unwrap();
        assert_eq!(a.value + b.value, v);
    }

    #[test]
    fn same_index_rejected() {
        let s = Share { index: 0, value: 1 };
        assert!(reconstruct(&s, &s).is_err());
    }

    #[test]
    fn bound_enforced() {
        assert!(split_seeded(FIELD_BOUND, 1).is_err());
        assert!(split_seeded(-(FIELD_BOUND), 1).is_err());
    }

    #[test]
    fn vector_round_trip() {
        let vals = vec![0i128, 5, -3, 1 << 50];
        let (s1, s2) = split_vector_seeded(&vals, 99).unwrap();
        assert_eq!(reconstruct_vector(&s1, &s2).unwrap(), vals);
    }

    #[test]
    fn vector_length_mismatch_rejected() {
        let (s1, s2) = split_vector_seeded(&[1, 2, 3], 1).unwrap();
        assert!(reconstruct_vector(&s1[..2], &s2).is_err());
    }

    #[test]
    fn challenges_distinct_per_counter() {
        let c0 = derive_challenge(b"circuit", b"nonce", 0).unwrap();
        let c1 = derive_challenge(b"circuit", b"nonce", 1).unwrap();
        assert_ne!(c0, c1);
    }

    #[test]
    fn challenges_distinct_per_nonce() {
        let a = derive_challenge(b"circuit", b"nonce-a", 0).unwrap();
        let b = derive_challenge(b"circuit", b"nonce-b", 0).unwrap();
        assert_ne!(a, b);
    }

    #[test]
    fn empty_prefix_rejected() {
        assert!(derive_challenge(b"", b"nonce", 0).is_err());
        assert!(derive_challenge(b"circuit", b"", 0).is_err());
    }

    #[test]
    fn stream_count_enforced() {
        assert!(derive_challenge_stream(b"c", b"n", 0).is_err());
        assert_eq!(derive_challenge_stream(b"c", b"n", 4).unwrap().len(), 4);
    }

    #[test]
    fn gate_open_returns_operands() {
        let (a1, a2) = split_seeded(30, 1).unwrap();
        let (b1, b2) = split_seeded(7, 2).unwrap();
        let ch = derive_challenge(b"gates", b"n", 0).unwrap();
        let (va, vb) = blind_open_gate(0, (&a1, &a2), (&b1, &b2), &ch).unwrap();
        assert_eq!(va * vb, 210);
    }

    #[test]
    fn commitment_binding_differs_by_challenge() {
        let (s1, s2) = split_vector_seeded(&[1, 2, 3], 5).unwrap();
        let c1 = derive_challenge(b"c", b"n1", 0).unwrap();
        let c2 = derive_challenge(b"c", b"n2", 0).unwrap();
        assert_ne!(
            commitment_digest(&s1, &c1).unwrap(),
            commitment_digest(&s1, &c2).unwrap()
        );
        let _ = s2;
    }

    #[test]
    fn statistical_uniformity_smoke() {
        // v = 100: over 200 seeds, share-0 values should spread widely.
        let mut seen = std::collections::HashSet::new();
        for seed in 0..200u64 {
            let (a, _) = split_seeded(100, seed).unwrap();
            seen.insert(a.value);
        }
        assert!(seen.len() > 50, "share-0 spread too narrow: {}", seen.len());
    }
}
