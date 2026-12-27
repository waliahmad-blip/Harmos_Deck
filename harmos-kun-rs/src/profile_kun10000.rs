//! KUN-10000 profile: identity, parameters and the ledger (floor 2000 quantum bits).
use crate::ext_field768 as E;
use crate::wide_digest30208 as W;

pub const PROFILE_ID: &str = "KUN-10000-v1";
pub const LEDGER_VERSION: &str = "kun-ledger-v10";
pub const TRANSCRIPT_VERSION: &str = "kun-transcript-v8-10000";
pub const WIRE_VERSION: &str = "v9-10000";

pub const Q_PROOF: usize = 2501;
pub const N0: usize = 4096;
pub const BLOWUP: u32 = 16;
pub const DEEP_BLOWUP: u32 = 16;
pub const GRINDING: u32 = 0;
pub const T_ADVERSARY_BITS: u32 = 16;
pub const QUERY_CAP: u64 = 4096;
pub const FLOOR_QUANTUM_BITS: u64 = 10000;
pub const DEEP_DOMAIN: &[u8] = b"kun/fri/deep/v8-10000";
pub const LEAF_PREFIX: &[u8] = b"HARMOS-FRI-LEAF-10000\x00";
pub const NODE_PREFIX: &[u8] = b"HARMOS-FRI-NODE-10000\x00";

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
        assert!((l.quantum - 10004.0).abs() < 1e-9, "{:?}", l);
    }

    #[test]
    fn classical_ledger() {
        let l = ledger_terms();
        assert!((l.prox - 20008.0).abs() < 1e-9);
        assert!((l.commit - 15080.0).abs() < 1e-9);
        assert!((l.classical - 15080.0).abs() < 1e-9);
    }

    #[test]
    fn h1_explicit_l_budgets() {
        let t = ledger_terms();
        assert!((l_max_for_floor() - (t.fs - 2.0 * FLOOR_QUANTUM_BITS as f64)).abs() < 1e-9);
        assert!((l_max_for_printed_quantum() - (t.fs - 2.0 * t.quantum)).abs() < 1e-9);
        assert!(l_max_for_floor() > l_max_for_printed_quantum());
    }

    #[test]
    fn profile_constants() {
        assert_eq!(Q_PROOF, 2501);
        assert_eq!(N0, 4096);
        assert_eq!(W::LANES, 480);
        assert_eq!(W::CAPACITY_BITS, 30208);
        assert_eq!(W::OUT_BYTES, 3776);
    }
}
