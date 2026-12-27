//! KUN-2000 profile: identity, parameters and the ledger (floor 2000 quantum bits).
use crate::ext_field128 as E;
use crate::wide_digest6144 as W;

pub const PROFILE_ID: &str = "KUN-2000-v1";
pub const LEDGER_VERSION: &str = "kun-ledger-v2";
pub const TRANSCRIPT_VERSION: &str = "kun-transcript-v5-2000";
pub const WIRE_VERSION: &str = "v6-2000";

pub const Q_PROOF: usize = 501;
pub const N0: usize = 512;
pub const BLOWUP: u32 = 16;
pub const DEEP_BLOWUP: u32 = 16;
pub const GRINDING: u32 = 0;
pub const T_ADVERSARY_BITS: u32 = 16;
pub const QUERY_CAP: u64 = 4096;
pub const FLOOR_QUANTUM_BITS: u64 = 2000;
pub const DEEP_DOMAIN: &[u8] = b"kun/fri/deep/v5-2000";
pub const LEAF_PREFIX: &[u8] = b"HARMOS-FRI-LEAF-2000\x00";
pub const NODE_PREFIX: &[u8] = b"HARMOS-FRI-NODE-2000\x00";

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Ledger {
    pub prox: f64,
    pub challenge_bits: f64,
    pub fs: f64,
    pub hash_bits: u64,
    pub commit: f64,
    pub classical: f64,
    pub quantum: f64,
}

pub fn ledger_terms() -> Ledger {
    let q = Q_PROOF as f64;
    let prox = q * ((BLOWUP as f64).log2() + (DEEP_BLOWUP as f64).log2());
    let challenge = (E::DEG as f64) * (E::FP as f64).log2();
    let fs = challenge + GRINDING as f64 - T_ADVERSARY_BITS as f64;
    let hash_bits = (W::CAPACITY_BITS.min(W::OUT_BYTES * 8) / 2) as u64;
    let commit = hash_bits as f64 - 2.0 * (QUERY_CAP as f64).log2();
    let classical = prox.min(fs).min(commit);
    let quantum = (4.0 * q)
        .min(fs / 2.0)
        .min(W::CAPACITY_BITS as f64 / 3.0)
        .min((W::OUT_BYTES * 8) as f64 / 3.0);
    Ledger { prox, challenge_bits: challenge, fs, hash_bits, commit, classical, quantum }
}

/// Largest explicit QROM loss L (with grinding = 0) that still meets the 2000 floor.
pub fn l_max_for_floor() -> f64 {
    ledger_terms().fs - 2.0 * FLOOR_QUANTUM_BITS as f64
}

/// Difference between fs and twice the printed quantum term (the L budget for 2004).
pub fn l_max_for_printed_quantum() -> f64 {
    let l = ledger_terms();
    l.fs - 2.0 * l.quantum
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn quantum_floor_is_met() {
        let l = ledger_terms();
        assert!(l.quantum >= FLOOR_QUANTUM_BITS as f64, "{:?}", l);
        assert!((l.quantum - 2004.0).abs() < 1e-9, "{:?}", l);
    }

    #[test]
    fn classical_ledger() {
        let l = ledger_terms();
        assert!((l.prox - 4008.0).abs() < 1e-9);
        assert!((l.commit - 3048.0).abs() < 1e-9);
        assert!((l.classical - 3048.0).abs() < 1e-9);
    }

    #[test]
    fn h1_explicit_l_budgets() {
        assert!((l_max_for_floor() - 26.875200149635475).abs() < 1e-9);
        assert!((l_max_for_printed_quantum() - 18.875200149635475).abs() < 1e-9);
        assert!(l_max_for_floor() > l_max_for_printed_quantum());
    }

    #[test]
    fn profile_constants() {
        assert_eq!(Q_PROOF, 501);
        assert_eq!(N0, 512);
        assert_eq!(W::LANES, 104);
        assert_eq!(W::CAPACITY_BITS, 6144);
        assert_eq!(W::OUT_BYTES, 768);
    }
}
