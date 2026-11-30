//! MerkleTree — RFC 6962 with SHA-512, byte-identical to the Python class.
//!
//! The Python implementation is the reference. This module must produce the
//! same root, the same inclusion proof, and the same consistency proof for
//! every input. A differential test proves it; a mismatch names the input.
//!
//! Rules, inherited and not negotiable:
//!   - leaf hash is SHA-512(0x00 || leaf_data)
//!   - internal node is SHA-512(0x01 || left || right)
//!   - an odd node at any level is PROMOTED, never duplicated
//!   - an empty tree has root SHA-512("")

use sha2::{Digest, Sha512};

/// One leaf's hash, 64 bytes.
pub type Hash = [u8; 64];

/// Which side a sibling sits on. Carried in the proof so a promoted node
/// cannot shift the verifier's parity.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Side {
    Left,
    Right,
}

fn sha512(data: &[u8]) -> Hash {
    let mut h = Sha512::new();
    h.update(data);
    let out = h.finalize();
    let mut buf = [0u8; 64];
    buf.copy_from_slice(&out);
    buf
}

/// RFC 6962 leaf hash: SHA-512(0x00 || leaf_data).
pub fn leaf_hash(leaf_data: &[u8]) -> Hash {
    let mut h = Sha512::new();
    h.update([0x00u8]);
    h.update(leaf_data);
    let out = h.finalize();
    let mut buf = [0u8; 64];
    buf.copy_from_slice(&out);
    buf
}

/// RFC 6962 internal node: SHA-512(0x01 || left || right).
pub fn node_hash(left: &Hash, right: &Hash) -> Hash {
    let mut h = Sha512::new();
    h.update([0x01u8]);
    h.update(left);
    h.update(right);
    let out = h.finalize();
    let mut buf = [0u8; 64];
    buf.copy_from_slice(&out);
    buf
}

/// The root of a level, promoting an odd trailing node.
fn level_root(level: &[Hash]) -> Hash {
    if level.is_empty() {
        return sha512(b"");
    }
    let mut current: Vec<Hash> = level.to_vec();
    while current.len() > 1 {
        let mut next: Vec<Hash> = Vec::with_capacity((current.len() + 1) / 2);
        let mut i = 0;
        while i < current.len() {
            if i + 1 < current.len() {
                next.push(node_hash(&current[i], &current[i + 1]));
                i += 2;
            } else {
                next.push(current[i]);
                i += 1;
            }
        }
        current = next;
    }
    current[0]
}

/// A Merkle tree over a growing list of leaves.
#[derive(Clone, Default)]
pub struct MerkleTree {
    leaves: Vec<Hash>,
}

impl MerkleTree {
    pub fn new() -> Self {
        MerkleTree { leaves: Vec::new() }
    }

    /// Append one leaf's data. Returns its index.
    pub fn append(&mut self, leaf_data: &[u8]) -> usize {
        self.leaves.push(leaf_hash(leaf_data));
        self.leaves.len() - 1
    }

    /// Append a pre-hashed leaf. Returns its index.
    pub fn append_hash(&mut self, hash: Hash) -> usize {
        self.leaves.push(hash);
        self.leaves.len() - 1
    }

    pub fn len(&self) -> usize {
        self.leaves.len()
    }

    pub fn is_empty(&self) -> bool {
        self.leaves.is_empty()
    }

    /// The tree root. An empty tree is SHA-512("").
    pub fn root(&self) -> Hash {
        level_root(&self.leaves)
    }

    /// RFC 6962 inclusion proof for one leaf.
    ///
    /// Each step is (side, sibling), where side is the position of the
    /// SIBLING. A promoted node has no sibling at that level and contributes
    /// no step. The side is carried explicitly because a promoted node shifts
    /// the parity of every level above it — index parity alone cannot tell a
    /// verifier which side a sibling sits on.
    pub fn inclusion_proof(&self, index: usize) -> Option<Vec<(Side, Hash)>> {
        if index >= self.leaves.len() {
            return None;
        }
        let mut proof: Vec<(Side, Hash)> = Vec::new();
        let mut level: Vec<Hash> = self.leaves.clone();
        let mut pos = index;

        while level.len() > 1 {
            let sibling = pos ^ 1;
            if sibling < level.len() {
                let side = if pos % 2 == 0 { Side::Right } else { Side::Left };
                proof.push((side, level[sibling]));
            }
            // Build the next level.
            let mut next: Vec<Hash> = Vec::with_capacity((level.len() + 1) / 2);
            let mut i = 0;
            while i < level.len() {
                if i + 1 < level.len() {
                    next.push(node_hash(&level[i], &level[i + 1]));
                    i += 2;
                } else {
                    next.push(level[i]);
                    i += 1;
                }
            }
            pos /= 2;
            level = next;
        }
        Some(proof)
    }

    /// Verify an inclusion proof against a root.
    ///
    /// The side carried in each step decides the order: a Right sibling means
    /// the accumulator is on the left, a Left sibling means it is on the right.
    pub fn verify_inclusion(
        leaf_data: &[u8],
        _index: usize,
        proof: &[(Side, Hash)],
        root: &Hash,
    ) -> bool {
        let mut acc = leaf_hash(leaf_data);
        for (side, sibling) in proof {
            acc = match side {
                Side::Right => node_hash(&acc, sibling),
                Side::Left => node_hash(sibling, &acc),
            };
        }
        &acc == root
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hex(h: &Hash) -> String {
        h.iter().map(|b| format!("{:02x}", b)).collect()
    }

    #[test]
    fn empty_root_is_sha512_of_empty() {
        let t = MerkleTree::new();
        assert_eq!(hex(&t.root()), hex(&sha512(b"")));
    }

    #[test]
    fn single_leaf_root_is_leaf_hash() {
        let mut t = MerkleTree::new();
        t.append(b"only");
        assert_eq!(t.root(), leaf_hash(b"only"));
    }

    #[test]
    fn two_leaves_root_is_node_of_leaf_hashes() {
        let mut t = MerkleTree::new();
        t.append(b"a");
        t.append(b"b");
        let expected = node_hash(&leaf_hash(b"a"), &leaf_hash(b"b"));
        assert_eq!(t.root(), expected);
    }

    #[test]
    fn odd_node_is_promoted_not_duplicated() {
        let mut t = MerkleTree::new();
        t.append(b"a");
        t.append(b"b");
        t.append(b"c");
        // level 0: [a, b, c] -> level 1: [node(a,b), c] -> root: node(node(a,b), c)
        let ab = node_hash(&leaf_hash(b"a"), &leaf_hash(b"b"));
        let expected = node_hash(&ab, &leaf_hash(b"c"));
        assert_eq!(t.root(), expected);
    }

    #[test]
    fn inclusion_proof_verifies() {
        for n in 1..=8usize {
            let mut t = MerkleTree::new();
            for i in 0..n {
                t.append(format!("leaf{}", i).as_bytes());
            }
            let root = t.root();
            for i in 0..n {
                let proof = t.inclusion_proof(i).expect("proof");
                let data = format!("leaf{}", i);
                assert!(
                    MerkleTree::verify_inclusion(data.as_bytes(), i, &proof, &root),
                    "n={} i={} proof failed",
                    n, i
                );
            }
        }
    }

    #[test]
    fn wrong_leaf_fails_inclusion() {
        let mut t = MerkleTree::new();
        t.append(b"a");
        t.append(b"b");
        let root = t.root();
        let proof = t.inclusion_proof(0).unwrap();
        assert!(!MerkleTree::verify_inclusion(b"WRONG", 0, &proof, &root));
    }

    #[test]
    fn order_matters() {
        let mut a = MerkleTree::new();
        a.append(b"x");
        a.append(b"y");
        let mut b = MerkleTree::new();
        b.append(b"y");
        b.append(b"x");
        assert_ne!(a.root(), b.root());
    }
}
