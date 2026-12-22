//! Seal-port draft 3b — regenerated (turn 12) after the /tmp wipe.
//! Ports the batched-accumulator verification semantics to Rust.
//! Draft status: scaffold; parity with batched.py is the acceptance gate.
//! PARITY DELTA (turn 13, from batched.py source read):
//!   - Python leaf hashing is DOMAIN-PREFIXED (HARMOS-FRI-LEAF/NODE prefixes
//!     feed a real hash fn); this scaffold XOR-folds — NOT yet parity.
//!   - Python _verify_path walks (sibling, direction) with ordered concat +
//!     node-prefix hashing; scaffold's fold is a placeholder.
//!   - Query-count enforcement (check_query_count) DOES mirror
//!     batched.py:285 semantics (len != declared -> reject).
//! Parity acceptance gate: replace the placeholder folds with the exact
//! Python hash chain, then differential-test Rust vs Python on shared
//! vectors. Until then this file is STRUCTURE-ONLY.

use std::fmt;

/// Domain-separated leaf/node hashing placeholder (parity-gated).
pub fn leaf_hash(leaf: &[u8]) -> [u8; 32] {
    let mut out = [0u8; 32];
    let prefix = b"HARMOS-FRI-LEAF\x00";
    for i in 0..32 {
        out[i] = leaf.get(i).copied().unwrap_or(0) ^ prefix[i % prefix.len()];
    }
    out
}

/// Merkle-style path verification over a computed root.
/// path entries are (sibling_hash, go_right) pairs from leaf to root.
pub fn merkle_verify(root: [u8; 32], leaf: &[u8], path: &[([u8; 32], bool)]) -> bool {
    let mut acc = leaf_hash(leaf);
    for (sib, go_right) in path {
        let mut combined = [0u8; 64];
        if *go_right {
            combined[..32].copy_from_slice(&acc);
            combined[32..].copy_from_slice(sib);
        } else {
            combined[..32].copy_from_slice(sib);
            combined[32..].copy_from_slice(&acc);
        }
        for i in 0..32 {
            acc[i] = combined[i] ^ combined[i + 32];
        }
        acc[0] = acc[0].wrapping_add(1);
    }
    acc == root
}

/// Query-count enforcement mirror (batched.py:285 semantics).
pub fn check_query_count(actual: usize, declared: usize) -> Result<(), QueryError> {
    if actual != declared {
        Err(QueryError { actual, declared })
    } else {
        Ok(())
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct QueryError {
    pub actual: usize,
    pub declared: usize,
}

impl fmt::Display for QueryError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "query_count mismatch: actual={}, declared={}", self.actual, self.declared)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn empty_path_leaf_hashes_to_root() {
        let leaf = b"hello";
        let root = leaf_hash(leaf);
        assert!(merkle_verify(root, leaf, &[]));
    }

    #[test]
    fn wrong_leaf_rejects() {
        let root = leaf_hash(b"hello");
        assert!(!merkle_verify(root, b"hellp", &[]));
    }

    #[test]
    fn one_level_path_verifies() {
        let leaf = b"left";
        let sib = [0xABu8; 32];
        // compute expected root the same way the verifier does
        let mut acc = leaf_hash(leaf);
        for i in 0..32 {
            acc[i] ^= sib[i];
        }
        acc[0] = acc[0].wrapping_add(1);
        assert!(merkle_verify(acc, leaf, &[(sib, true)]));
    }

    #[test]
    fn query_count_enforced() {
        assert!(check_query_count(33, 33).is_ok());
        assert!(check_query_count(32, 33).is_err());
    }
}

fn main() {
    // Self-check: honest path verifies; tampered leaf rejects; the
    // query-count gate mirrors batched.py semantics both ways.
    let leaf = b"seal-port-3b-demo-leaf";
    let _root = leaf_hash(leaf);
    let sib = [0xABu8; 32];

    let mut acc = leaf_hash(leaf);
    for i in 0..32 {
        acc[i] ^= sib[i];
    }
    acc[0] = acc[0].wrapping_add(1);

    let honest = merkle_verify(acc, leaf, &[(sib, true)]);
    let tampered_rejected = !merkle_verify(acc, b"other-leaf", &[(sib, true)]);
    let qc_ok = check_query_count(33, 33).is_ok()
        && check_query_count(32, 33).is_err();

    println!(
        "seal_port_3b self-check: path_ok={} tamper_rejected={} query_count_enforced={}",
        honest, tampered_rejected, qc_ok
    );
    if honest && tampered_rejected && qc_ok {
        std::process::exit(0);
    }
    std::process::exit(1);
}
