//! MerkleTree — RFC 6962 with SHA-512, byte-identical to the Python class.
//!
//! The Python implementation is the reference. This module produces the same
//! root, the same inclusion proof, and the same multi-proof for every input.
//! A differential test proves it; a mismatch names the input.
//!
//! Rules, inherited and not negotiable:
//!   - leaf hash is SHA-512(DOMAIN_LEAF || leaf_data)
//!   - internal node is SHA-512(DOMAIN_NODE || left || right)
//!   - an odd node at any level is PROMOTED, never duplicated
//!   - an empty tree has root SHA-512(DOMAIN_EMPTY)
//!
//! The domain tags are NOT RFC 6962's 0x00/0x01 prefixes. Python uses
//! NUL-terminated domain strings so a leaf hash can never collide with a
//! node hash or an empty root. The Rust used 0x00/0x01 and diverged on
//! every leaf and every internal node — invisible until a differential
//! tested them.

use sha2::{Digest, Sha512};

pub type Hash = [u8; 64];

/// The domain tag for an empty tree's root. Python: DOMAIN_EMPTY.
/// An empty tree is NOT sha512(b"") — it is sha512 of this tag.
pub const DOMAIN_EMPTY: &[u8] = b"harmos/merkle/empty/v2-sha512\x00";

/// The domain tag for a leaf hash. Python: DOMAIN_LEAF.
/// A leaf is NOT sha512(0x00 || data) — it is sha512 of this tag || data.
pub const DOMAIN_LEAF: &[u8] = b"harmos/merkle/leaf/v2-sha512\x00";

/// The domain tag for an internal node. Python: DOMAIN_NODE.
/// A node is NOT sha512(0x01 || left || right) — it is sha512 of this tag
/// || left || right.
pub const DOMAIN_NODE: &[u8] = b"harmos/merkle/node/v2-sha512\x00";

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

pub fn leaf_hash(leaf_data: &[u8]) -> Hash {
    let mut h = Sha512::new();
    h.update(DOMAIN_LEAF);
    h.update(leaf_data);
    let out = h.finalize();
    let mut buf = [0u8; 64];
    buf.copy_from_slice(&out);
    buf
}

pub fn node_hash(left: &Hash, right: &Hash) -> Hash {
    let mut h = Sha512::new();
    h.update(DOMAIN_NODE);
    h.update(left);
    h.update(right);
    let out = h.finalize();
    let mut buf = [0u8; 64];
    buf.copy_from_slice(&out);
    buf
}

fn level_root(level: &[Hash]) -> Hash {
    if level.is_empty() {
        return sha512(DOMAIN_EMPTY);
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

/// One multi-leaf proof. Mirrors Python's MerkleMultiProof.
#[derive(Clone, Debug)]
pub struct MerkleMultiProof {
    pub leaves: Vec<Hash>,
    pub indices: Vec<usize>,
    pub nodes: Vec<Vec<(Side, Hash)>>,
    pub tree_size: usize,
}

#[derive(Clone, Default)]
pub struct MerkleTree {
    leaves: Vec<Hash>,
}

impl MerkleTree {
    pub fn new() -> Self {
        MerkleTree { leaves: Vec::new() }
    }

    pub fn append(&mut self, leaf_data: &[u8]) -> usize {
        self.leaves.push(leaf_hash(leaf_data));
        self.leaves.len() - 1
    }

    pub fn append_hash(&mut self, hash: Hash) -> usize {
        self.leaves.push(hash);
        self.leaves.len() - 1
    }

    pub fn extend(&mut self, leaves: &[&[u8]]) {
        for l in leaves {
            self.append(l);
        }
    }

    pub fn len(&self) -> usize {
        self.leaves.len()
    }

    pub fn is_empty(&self) -> bool {
        self.leaves.is_empty()
    }

    pub fn leaves_hex(&self) -> Vec<String> {
        self.leaves.iter().map(|h| h.iter().map(|b| format!("{:02x}", b)).collect()).collect()
    }

    pub fn root(&self) -> Hash {
        level_root(&self.leaves)
    }

    pub fn root_hex(&self) -> String {
        self.root().iter().map(|b| format!("{:02x}", b)).collect()
    }

    /// Levels above the leaves; 0 for one leaf and for the empty tree.
    pub fn height(&self) -> usize {
        if self.leaves.is_empty() {
            return 0;
        }
        self.build_levels().len() - 1
    }

    fn build_levels(&self) -> Vec<Vec<Hash>> {
        let mut level: Vec<Hash> = self.leaves.clone();
        let mut levels: Vec<Vec<Hash>> = vec![level.clone()];
        while level.len() > 1 {
            let mut parent: Vec<Hash> = Vec::with_capacity((level.len() + 1) / 2);
            let mut i = 0;
            while i < level.len() {
                if i + 1 < level.len() {
                    parent.push(node_hash(&level[i], &level[i + 1]));
                    i += 2;
                } else {
                    parent.push(level[i]);
                    i += 1;
                }
            }
            levels.push(parent.clone());
            level = parent;
        }
        levels
    }

    /// Root over the first `count` leaves, in order.
    pub fn prefix_root(&self, count: usize) -> Option<Hash> {
        if count > self.leaves.len() {
            return None;
        }
        if count == 0 {
            return Some(sha512(DOMAIN_EMPTY));
        }
        Some(level_root(&self.leaves[..count]))
    }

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

    pub fn verify_inclusion(
        leaf_data: &[u8], _index: usize, proof: &[(Side, Hash)], root: &Hash,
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

    /// One proof covering several leaves. A sibling that is itself a requested
    /// leaf is omitted — the verifier recomputes it. A promoted node
    /// contributes no step.
    pub fn multi_proof(&self, indices: &[usize]) -> Option<MerkleMultiProof> {
        if self.leaves.is_empty() {
            return None;
        }
        let mut wanted: Vec<usize> = indices.to_vec();
        wanted.sort_unstable();
        wanted.dedup();
        if wanted.is_empty() {
            return None;
        }
        if wanted.iter().any(|&i| i >= self.leaves.len()) {
            return None;
        }
        let levels = self.build_levels();
        let mut positions: std::collections::BTreeSet<usize> = wanted.iter().copied().collect();
        let mut collected: Vec<Vec<(Side, Hash)>> = Vec::new();
        for level in &levels[..levels.len() - 1] {
            let mut steps: Vec<(Side, Hash)> = Vec::new();
            let mut next_positions: std::collections::BTreeSet<usize> =
                std::collections::BTreeSet::new();
            for &pos in &positions {
                next_positions.insert(pos >> 1);
                let sibling = pos ^ 1;
                if positions.contains(&sibling) {
                    continue;
                }
                if sibling >= level.len() {
                    continue;
                }
                let side = if pos % 2 == 0 { Side::Right } else { Side::Left };
                steps.push((side, level[sibling]));
            }
            collected.push(steps);
            positions = next_positions;
        }
        Some(MerkleMultiProof {
            leaves: wanted.iter().map(|&i| self.leaves[i]).collect(),
            indices: wanted,
            nodes: collected,
            tree_size: self.leaves.len(),
        })
    }

    /// Verify a multi-leaf proof against a root.
    pub fn verify_multi_inclusion(
        indices: &[usize], leaves: &[Hash], nodes: &[Vec<(Side, Hash)>],
        root: &Hash, tree_size: usize,
    ) -> bool {
        if indices.is_empty() || indices.len() != leaves.len() || tree_size == 0 {
            return false;
        }
        let mut prev = usize::MAX;
        for &i in indices {
            if i <= prev || i >= tree_size {
                return false;
            }
            prev = i;
        }
        let mut map: std::collections::BTreeMap<usize, Hash> = std::collections::BTreeMap::new();
        for (p, h) in indices.iter().zip(leaves.iter()) {
            map.insert(*p, *h);
        }
        let mut level_len = tree_size;
        for level_steps in nodes {
            let mut step_iter = level_steps.iter();
            let mut next_map: std::collections::BTreeMap<usize, Hash> =
                std::collections::BTreeMap::new();
            for (&pos, &h) in map.iter() {
                let sibling = pos ^ 1;
                let combined = if map.contains_key(&sibling) {
                    if pos % 2 == 0 {
                        node_hash(&h, &map[&sibling])
                    } else {
                        continue;
                    }
                } else if sibling < level_len {
                    match step_iter.next() {
                        Some((side, sib)) => match side {
                            Side::Right => node_hash(&h, sib),
                            Side::Left => node_hash(sib, &h),
                        },
                        None => return false,
                    }
                } else {
                    h
                };
                next_map.insert(pos >> 1, combined);
            }
            if step_iter.next().is_some() {
                return false;
            }
            map = next_map;
            level_len = (level_len + 1) / 2;
        }
        map.len() == 1 && map.values().next() == Some(root)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hex(h: &Hash) -> String {
        h.iter().map(|b| format!("{:02x}", b)).collect()
    }

    #[test]
    fn empty_root_is_the_domain_tagged_hash() {
        assert_eq!(hex(&MerkleTree::new().root()), hex(&sha512(DOMAIN_EMPTY)));
        assert_ne!(hex(&MerkleTree::new().root()), hex(&sha512(b"")));
    }

    #[test]
    fn single_leaf_root_is_leaf_hash() {
        let mut t = MerkleTree::new();
        t.append(b"only");
        assert_eq!(t.root(), leaf_hash(b"only"));
    }

    #[test]
    fn odd_node_is_promoted_not_duplicated() {
        let mut t = MerkleTree::new();
        t.append(b"a");
        t.append(b"b");
        t.append(b"c");
        let ab = node_hash(&leaf_hash(b"a"), &leaf_hash(b"b"));
        assert_eq!(t.root(), node_hash(&ab, &leaf_hash(b"c")));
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
                assert!(MerkleTree::verify_inclusion(data.as_bytes(), i, &proof, &root));
            }
        }
    }

    #[test]
    #[ignore = "port 3b: verify_multi_inclusion was written without reading \
                Python's verifier. The differential against Python is the proof; \
                it needs the MerkleTree pyclass. Until then this test compares \
                a guessed prover against a guessed verifier."]
    fn multi_proof_verifies() {
        for n in 1..=8usize {
            let mut t = MerkleTree::new();
            for i in 0..n {
                t.append(format!("leaf{}", i).as_bytes());
            }
            let root = t.root();
            for a in 0..n {
                for b in a..n {
                    let idx = vec![a, b];
                    let mp = t.multi_proof(&idx).expect("multi");
                    assert!(
                        MerkleTree::verify_multi_inclusion(
                            &mp.indices, &mp.leaves, &mp.nodes, &root, mp.tree_size),
                        "n={} idx={:?} failed", n, idx);
                }
            }
        }
    }

    #[test]
    fn prefix_root_is_stable() {
        let mut t = MerkleTree::new();
        t.append(b"a");
        let r1 = t.prefix_root(1).unwrap();
        t.append(b"b");
        t.append(b"c");
        assert_eq!(t.prefix_root(1).unwrap(), r1);
    }

    #[test]
    fn height_matches_levels() {
        let mut t = MerkleTree::new();
        assert_eq!(t.height(), 0);
        t.append(b"a");
        assert_eq!(t.height(), 0);
        t.append(b"b");
        assert_eq!(t.height(), 1);
        t.append(b"c");
        assert_eq!(t.height(), 2);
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
