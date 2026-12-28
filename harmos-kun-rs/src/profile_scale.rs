//! KUN profile generator: given a quantum floor Q, compute the parameters.
//!
//! 2000 quantum bits is the FLOOR with no upper limit. Python is the reference;
//! this is the Rust production core, parity proven by the generated KAT below.
//! Fail closed on grinding credit, invalid QROM loss and QUERY_CAP overflow.
use crate::ext_field128 as E;

const LOG2_FP: f64 = E::FP as f64;
const T_ADVERSARY_BITS: f64 = 16.0;
const RATE_BITS: usize = 512;

use serde::Serialize;

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Profile {
    pub q_target: u64, pub q: u64, pub n0: usize, pub degree: usize,
    pub lanes: usize, pub capacity: usize, pub squeezes: usize, pub out_bits: usize,
    pub prox: f64, pub challenge: f64, pub fs: f64, pub hash_bits: usize,
    pub commit_minus_24: f64, pub quantum: f64, pub required_query_cap: u64,
}

pub fn next_pow2(n: u64) -> u64 {
    let mut p = 1u64;
    while p < n { p *= 2; }
    p
}

pub fn profile_for(q_target: u64, grinding: u64, l: f64, query_cap: u64) -> Result<Profile, String> {
    if q_target == 0 { return Err("zero_quantum_floor".to_string()); }
    if grinding != 0 { return Err("grinding_exceeds_implementation".to_string()); }
    if l < 0.0 || !l.is_finite() { return Err("invalid_qrom_loss".to_string()); }
    let q = q_target / 4 + 1;
    if q > query_cap { return Err("query_count_exceeds_cap".to_string()); }
    let log2_fp = LOG2_FP.log2();
    let degree = ((2.0 * q_target as f64 + T_ADVERSARY_BITS + 2.0 * l) / log2_fp).ceil() as usize;
    let mut lanes = ((3.0 * q_target as f64 + 512.0) / 64.0).ceil() as usize;
    lanes += (4 - (lanes % 4)) % 4;
    let capacity = lanes * 64 - 512;
    if capacity == 0 { return Err("invalid_capacity".to_string()); }
    let squeezes = (3 * q_target as usize + RATE_BITS - 1) / RATE_BITS;
    let out_bits = squeezes * RATE_BITS;
    let n0 = next_pow2(q) as usize;
    let prox = 8.0 * q as f64;
    let challenge = degree as f64 * log2_fp;
    let fs = challenge - T_ADVERSARY_BITS;
    let hash_bits = capacity.min(out_bits) / 2;
    let commit_minus_24 = hash_bits as f64 - 2.0 * (query_cap as f64).log2();
    let quantum = (4.0 * q as f64).min((fs - l) / 2.0).min(capacity as f64 / 3.0);
    Ok(Profile { q_target, q, n0, degree, lanes, capacity, squeezes, out_bits,
                 prox, challenge, fs, hash_bits, commit_minus_24, quantum,
                 required_query_cap: q })
}
const PY_PROFILES: &[(u64, u64, usize, usize, usize, usize, usize, usize, f64)] = &[
    (2000, 501, 512, 128, 104, 6144, 12, 6144, 2004.000000000000),
    (4000, 1001, 1024, 254, 196, 12032, 24, 12288, 4003.290237648466),
    (8000, 2001, 2048, 508, 384, 24064, 47, 24064, 8004.000000000000),
    (16000, 4001, 4096, 1014, 760, 48128, 94, 48128, 16004.000000000000),
    (32000, 8001, 8192, 2027, 1508, 96000, 188, 96256, 32000.000000000000),
    (50000, 12501, 16384, 3167, 2352, 150016, 293, 150016, 50004.000000000000),
    (100000, 25001, 32768, 6333, 4696, 300032, 586, 300032, 100004.000000000000),
];

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn parity_with_python_generator() {
        for &(qt, q, n0, degree, lanes, capacity, squeezes, out_bits, quantum) in PY_PROFILES {
            let p = profile_for(qt, 0, 0.0, u64::MAX).unwrap();
            assert_eq!(p.required_query_cap, q, "Q={}", qt);
            assert_eq!((p.q, p.n0, p.degree, p.lanes, p.capacity, p.squeezes, p.out_bits),
                       (q, n0, degree, lanes, capacity, squeezes, out_bits), "Q={}", qt);
            assert!((p.quantum - quantum).abs() < 1e-9, "Q={}", qt);
            assert!(p.quantum >= qt as f64, "Q={}", qt);
        }
    }
    #[test]
    fn q2000_matches_shipped_profile() {
        let p = profile_for(2000, 0, 0.0, crate::profile_kun2000::QUERY_CAP).unwrap();
        assert_eq!(p.q, crate::profile_kun2000::Q_PROOF as u64);
        assert_eq!(p.n0, crate::profile_kun2000::N0);
        assert_eq!(p.capacity, crate::wide_digest6144::CAPACITY_BITS);
        assert_eq!(p.lanes, crate::wide_digest6144::LANES);
    }
    #[test]
    fn no_ceiling_q100000_is_generated() {
        let p = profile_for(100000, 0, 0.0, u64::MAX).unwrap();
        assert_eq!(p.q_target, 100000);
        assert!(p.quantum >= 100000.0);
    }
    #[test]
    fn invalid_inputs_fail_closed() {
        let cap = crate::profile_kun2000::QUERY_CAP;
        assert!(profile_for(0, 0, 0.0, cap).is_err());
        assert!(profile_for(2000, 1, 0.0, cap).is_err());
        assert!(profile_for(2000, 0, -1.0, cap).is_err());
        assert!(profile_for(2000, 0, f64::NAN, cap).is_err());
        assert!(profile_for(20000, 0, 0.0, cap).is_err());
        assert!(profile_for(20000, 0, 0.0, u64::MAX).is_ok());
    }
}
