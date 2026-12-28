//! KUN-20000 Merkle layer over HARMOS-W60160: 7552-byte leaves and nodes.
//!
//! leaf(v)    = hash60160(LEAF_PREFIX || be4(v), DEEP_DOMAIN)
//! node(l, r) = hash60160(NODE_PREFIX || l || r, DEEP_DOMAIN)
//! Prefixes are DISJOINT from the legacy ones and from every other rung.
use crate::wide_digest60160 as W;

pub const OUT: usize = W::OUT_BYTES;
pub const LEAF_PREFIX: &[u8] = b"HARMOS-FRI-LEAF-20000\x00";
pub const NODE_PREFIX: &[u8] = b"HARMOS-FRI-NODE-20000\x00";
pub const DEEP_DOMAIN: &[u8] = b"kun/fri/deep/v9-20000";

pub fn leaf(v: u32) -> Vec<u8> {
    let mut msg = Vec::with_capacity(LEAF_PREFIX.len() + 4);
    msg.extend_from_slice(LEAF_PREFIX);
    msg.extend_from_slice(&v.to_be_bytes());
    W::hash60160(&msg, DEEP_DOMAIN)
}

pub fn node(l: &[u8], r: &[u8]) -> Result<Vec<u8>, String> {
    if l.len() != OUT || r.len() != OUT {
        return Err(format!("node requires two {}-byte children", OUT));
    }
    let mut msg = Vec::with_capacity(NODE_PREFIX.len() + 2 * OUT);
    msg.extend_from_slice(NODE_PREFIX);
    msg.extend_from_slice(l);
    msg.extend_from_slice(r);
    Ok(W::hash60160(&msg, DEEP_DOMAIN))
}

pub fn root(leaves: &[Vec<u8>]) -> Result<Vec<u8>, String> {
    if leaves.is_empty() {
        return Err("empty tree has no root in this profile".to_string());
    }
    let mut level: Vec<Vec<u8>> = leaves.to_vec();
    while level.len() > 1 {
        if level.len() % 2 != 0 {
            return Err("odd level: this profile promotes nothing silently".to_string());
        }
        let mut next = Vec::with_capacity(level.len() / 2);
        let mut i = 0;
        while i < level.len() {
            next.push(node(&level[i], &level[i + 1])?);
            i += 2;
        }
        level = next;
    }
    Ok(level.remove(0))
}

pub fn verify(root_hex: &[u8], leaf: &[u8], index: usize, path: &[Vec<u8>], count: usize) -> bool {
    if count < 1 || (count & (count - 1)) != 0 {
        return false;
    }
    if index >= count {
        return false;
    }
    let mut h = leaf.to_vec();
    let mut i = index;
    for sib in path {
        if sib.len() != OUT || h.len() != OUT {
            return false;
        }
        let mut msg = Vec::with_capacity(NODE_PREFIX.len() + 2 * OUT);
        msg.extend_from_slice(NODE_PREFIX);
        if i & 1 == 1 {
            msg.extend_from_slice(sib);
            msg.extend_from_slice(&h);
        } else {
            msg.extend_from_slice(&h);
            msg.extend_from_slice(sib);
        }
        h = W::hash60160(&msg, DEEP_DOMAIN);
        i >>= 1;
    }
    h == root_hex
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hex(b: &[u8]) -> String {
        let mut s = String::with_capacity(b.len() * 2);
        for x in b {
            s.push_str(&format!("{:02x}", x));
        }
        s
    }

    #[test]
    fn leaf_and_node_have_the_right_width() {
        assert_eq!(leaf(0).len(), OUT);
        let a = leaf(0);
        let b = leaf(1);
        assert_eq!(node(&a, &b).expect("node").len(), OUT);
    }

    #[test]
    fn node_refuses_a_wrong_width_child() {
        let a = leaf(0);
        assert!(node(&a, &a[..OUT - 1]).is_err());
    }

    #[test]
    fn root_refuses_an_odd_level() {
        let l = vec![leaf(0), leaf(1), leaf(2)];
        assert!(root(&l).is_err());
    }

    #[test]
    fn prefixes_match_the_python_oracle() {
        let path = concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../harmos-backend/dev/kun/wide_digest60160_kat.json"
        );
        let text = std::fs::read_to_string(path).expect("kat file");
        let v: serde_json::Value = serde_json::from_str(&text).expect("kat json");
        assert_eq!(hex(LEAF_PREFIX), v["leaf_prefix_hex"].as_str().expect("leaf"));
        assert_eq!(hex(NODE_PREFIX), v["node_prefix_hex"].as_str().expect("node"));
        assert_eq!(hex(DEEP_DOMAIN), v["deep_domain_hex"].as_str().expect("deep"));
    }
}
