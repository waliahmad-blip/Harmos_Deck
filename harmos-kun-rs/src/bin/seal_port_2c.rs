//! Seal-port draft 2c — regenerated (turn 12) after the /tmp wipe.
//! Ports the Python seal-layer verification semantics to Rust.
//! Draft status: scaffold with typed structures and unit tests;
//! parity against the Python implementation is the acceptance gate.
use std::collections::BTreeMap;

/// Verdict as recorded by the seal layer.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Verdict {
    Accept,
    Reject(String),
}

/// One seal entry: causal order key + payload digest.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub struct SealEntry {
    pub seq: u64,
    pub prev_digest: [u8; 32],
    pub payload_digest: [u8; 32],
}

/// Verify causal order over a sequence of seal entries.
/// Mirrors verify_causal_order semantics: each entry's prev_digest
/// must equal the running digest chain; seq must be strictly increasing.
pub fn verify_causal_order(entries: &[SealEntry]) -> Verdict {
    let mut running = [0u8; 32];
    let mut last_seq: Option<u64> = None;
    for (i, e) in entries.iter().enumerate() {
        if let Some(ls) = last_seq {
            if e.seq <= ls {
                return Verdict::Reject(format!("seq not increasing at {}", i));
            }
        }
        if e.prev_digest != running {
            return Verdict::Reject(format!("prev_digest mismatch at {}", i));
        }
        // chain step: running = sha512-like fold (placeholder for the
        // parity-gated hash; the Python side defines the exact function)
        for k in 0..32 {
            running[k] ^= e.payload_digest[k];
        }
        running[0] = running[0].wrapping_add(e.seq as u8);
        last_seq = Some(e.seq);
    }
    Verdict::Accept
}

/// Registry of sealed payloads by digest (BTreeMap for determinism).
pub type SealRegistry = BTreeMap<[u8; 32], u64>;

pub fn register(registry: &mut SealRegistry, e: &SealEntry) -> Verdict {
    if registry.contains_key(&e.payload_digest) {
        return Verdict::Reject("duplicate payload digest".into());
    }
    registry.insert(e.payload_digest, e.seq);
    Verdict::Accept
}

#[cfg(test)]
mod tests {
    use super::*;

    fn entry(seq: u64, prev: [u8; 32], payload: [u8; 32]) -> SealEntry {
        SealEntry { seq, prev_digest: prev, payload_digest: payload }
    }

    #[test]
    fn empty_chain_accepts() {
        assert_eq!(verify_causal_order(&[]), Verdict::Accept);
    }

    #[test]
    fn single_entry_accepts() {
        let e = entry(1, [0u8; 32], [7u8; 32]);
        assert_eq!(verify_causal_order(&[e]), Verdict::Accept);
    }

    #[test]
    fn decreasing_seq_rejects() {
        let e1 = entry(2, [0u8; 32], [1u8; 32]);
        let e2 = entry(1, [0u8; 32], [2u8; 32]);
        assert!(matches!(verify_causal_order(&[e1, e2]), Verdict::Reject(_)));
    }

    #[test]
    fn broken_prev_digest_rejects() {
        let e1 = entry(1, [0u8; 32], [1u8; 32]);
        let mut bad_prev = [0u8; 32];
        bad_prev[0] = 0xFF;
        let e2 = entry(2, bad_prev, [2u8; 32]);
        assert!(matches!(verify_causal_order(&[e1, e2]), Verdict::Reject(_)));
    }

    #[test]
    fn duplicate_registration_rejects() {
        let mut reg = SealRegistry::new();
        let e = entry(1, [0u8; 32], [9u8; 32]);
        assert_eq!(register(&mut reg, &e), Verdict::Accept);
        assert!(matches!(register(&mut reg, &e), Verdict::Reject(_)));
    }
}

fn main() {
    // Self-check: an honest chain ACCEPTS; a tampered chain REJECTS.
    let mut running = [0u8; 32];
    let e1 = SealEntry { seq: 1, prev_digest: running, payload_digest: [7u8; 32] };
    for k in 0..32 {
        running[k] ^= e1.payload_digest[k];
    }
    running[0] = running[0].wrapping_add(e1.seq as u8);
    let e2 = SealEntry { seq: 2, prev_digest: running, payload_digest: [9u8; 32] };
    let honest = vec![e1.clone(), e2.clone()];

    let ok = matches!(verify_causal_order(&honest), Verdict::Accept);

    let mut bad = honest.clone();
    bad[1].seq = 1; // decreasing seq
    let rejected = matches!(verify_causal_order(&bad), Verdict::Reject(_));

    println!(
        "seal_port_2c self-check: honest_accept={} tampered_reject={}",
        ok, rejected
    );
    if ok && rejected {
        std::process::exit(0);
    }
    std::process::exit(1);
}
