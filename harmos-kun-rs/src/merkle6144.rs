//! KUN-2000 Merkle layer over HARMOS-W6144: 768-byte leaves and nodes.
use crate::wide_digest6144 as W;

pub const OUT: usize = W::OUT_BYTES;
pub const DEEP_DOMAIN: &[u8] = b"kun/fri/deep/v5-2000";
pub const LEAF_PREFIX: &[u8] = b"HARMOS-FRI-LEAF-2000\0";
pub const NODE_PREFIX: &[u8] = b"HARMOS-FRI-NODE-2000\0";

pub fn leaf_of_bytes(payload: &[u8]) -> Vec<u8> {
    let mut m = Vec::with_capacity(LEAF_PREFIX.len() + payload.len());
    m.extend_from_slice(LEAF_PREFIX);
    m.extend_from_slice(payload);
    W::hash6144(&m, DEEP_DOMAIN)
}

pub fn node(l: &[u8], r: &[u8]) -> Vec<u8> {
    assert!(l.len() == OUT && r.len() == OUT, "node requires two OUT-byte children");
    let mut m = Vec::with_capacity(NODE_PREFIX.len() + 2 * OUT);
    m.extend_from_slice(NODE_PREFIX);
    m.extend_from_slice(l);
    m.extend_from_slice(r);
    W::hash6144(&m, DEEP_DOMAIN)
}

pub struct Tree {
    pub levels: Vec<Vec<Vec<u8>>>,
}

impl Tree {
    pub fn build(leaves: Vec<Vec<u8>>) -> Tree {
        assert!(!leaves.is_empty(), "empty tree has no root");
        assert!(leaves.len().is_power_of_two(), "level must be a power of two");
        let mut levels = vec![leaves];
        while levels.last().unwrap().len() > 1 {
            let cur = levels.last().unwrap();
            let mut nxt = Vec::with_capacity(cur.len() / 2);
            for i in (0..cur.len()).step_by(2) {
                nxt.push(node(&cur[i], &cur[i + 1]));
            }
            levels.push(nxt);
        }
        Tree { levels }
    }

    pub fn root(&self) -> Vec<u8> {
        self.levels.last().unwrap()[0].clone()
    }

    pub fn path(&self, index: usize) -> Vec<Vec<u8>> {
        let mut p = Vec::new();
        let mut i = index;
        for lvl in &self.levels[..self.levels.len() - 1] {
            p.push(lvl[i ^ 1].clone());
            i /= 2;
        }
        p
    }
}

pub fn verify_path(root: &[u8], leaf: &[u8], index: usize, path: &[Vec<u8>], count: usize) -> bool {
    if count == 0 || !count.is_power_of_two() || index >= count {
        return false;
    }
    // Total by construction: node() asserts on child length, so a malformed
    // leaf, root or path element is refused here instead of panicking.
    if root.len() != OUT || leaf.len() != OUT {
        return false;
    }
    if path.iter().any(|sib| sib.len() != OUT) {
        return false;
    }
    let mut h = leaf.to_vec();
    let mut i = index;
    for sib in path {
        h = if i & 1 == 1 { node(sib, &h) } else { node(&h, sib) };
        i >>= 1;
    }
    h == root
}

#[cfg(test)]
mod tests {
    use super::*;

    fn leaves(n: usize) -> Vec<Vec<u8>> {
        (0..n).map(|i| leaf_of_bytes(&(i as u32).to_be_bytes())).collect()
    }

    #[test]
    fn leaf_and_root_are_768_bytes() {
        let lv = leaves(8);
        let t = Tree::build(lv.clone());
        assert_eq!(lv[0].len(), OUT);
        assert_eq!(t.root().len(), OUT);
    }

    #[test]
    fn path_verifies() {
        let lv = leaves(8);
        let t = Tree::build(lv.clone());
        let r = t.root();
        let p = t.path(3);
        assert!(verify_path(&r, &lv[3], 3, &p, 8));
    }

    #[test]
    fn tamper_is_rejected() {
        let lv = leaves(8);
        let t = Tree::build(lv.clone());
        let mut bad = lv[3].clone();
        bad[0] ^= 1;
        assert!(!verify_path(&t.root(), &bad, 3, &t.path(3), 8));
    }

    #[test]
    fn wrong_index_and_count_rejected() {
        let lv = leaves(8);
        let t = Tree::build(lv.clone());
        let r = t.root();
        let p = t.path(3);
        assert!(!verify_path(&r, &lv[3], 4, &p, 8));
        assert!(!verify_path(&r, &lv[3], 3, &p, 7));
    }

    #[test]
    fn odd_levels_refused() {
        let lv = leaves(3);
        let r = std::panic::catch_unwind(|| Tree::build(lv));
        assert!(r.is_err(), "a non power-of-two level must be refused");
    }
}
