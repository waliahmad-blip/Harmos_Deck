//! KUN-2000 compact proof: the opened Merkle nodes are stored ONCE and referenced
//! by (FRI level, tree level, node index). At q=501 of 512 almost the whole tree is
//! opened, so the per-query paths overlap heavily.
use std::collections::BTreeMap;

use crate::ext_field128 as E;
use crate::fri2000::{leaf, ChainStep, Proof, N0, Q};
use crate::merkle6144 as M;

/// (FRI level, tree level, node index) -> node hash
pub type Opened = BTreeMap<(usize, usize, usize), Vec<u8>>;

pub struct CompactProof {
    pub roots: Vec<Vec<u8>>,
    pub final_val: E::Elem,
    pub queries: Vec<usize>,
    pub opened: Opened,
    /// (FRI level, value index) -> opened element (stored once, referenced by index)
    pub value_map: BTreeMap<(usize, usize), E::Elem>,
}

fn sibling_index(j0: usize, t: usize) -> usize {
    ((j0 >> t) ^ 1)
}

pub fn compact(p: &Proof) -> CompactProof {
    let mut opened: Opened = BTreeMap::new();
    let mut value_map: BTreeMap<(usize, usize), E::Elem> = BTreeMap::new();
    let mut queries = Vec::with_capacity(p.queries.len());
    for (i, chain) in &p.queries {
        queries.push(*i);
        let mut j = *i;
        for (l, st) in chain.iter().enumerate() {
            let j0 = j & !1usize;
            value_map.entry((l, j0)).or_insert(st.v0);
            value_map.entry((l, j0 + 1)).or_insert(st.v1);
            for (t, h) in st.path.iter().enumerate() {
                opened.entry((l, t, sibling_index(j0, t))).or_insert_with(|| h.clone());
            }
            j /= 2;
        }
    }
    CompactProof { roots: p.roots.clone(), final_val: p.final_val, queries, opened, value_map }
}

fn path_from_opened(opened: &Opened, l: usize, j0: usize, depth: usize) -> Option<Vec<Vec<u8>>> {
    let mut out = Vec::with_capacity(depth);
    for t in 0..depth {
        let key = (l, t, sibling_index(j0, t));
        out.push(opened.get(&key)?.clone());
    }
    Some(out)
}

pub fn verify_compact(cp: &CompactProof) -> bool {
    if cp.queries.len() != Q {
        return false;
    }
    let mut seen = cp.queries.clone();
    seen.sort_unstable();
    seen.dedup();
    if seen.len() != Q {
        return false;
    }
    let want = crate::fri2000::indices(&cp.roots, N0, Q);
    if cp.queries != want {
        return false;
    }
    let nlev = cp.roots.len();
    for i in &cp.queries {
        let mut j = *i;
        let mut expected: Option<E::Elem> = None;
        for l in 0..(nlev - 1) {
            let j0 = j & !1usize;
            let count = N0 >> l;
            let depth = (count as f64).log2() as usize;
            let path = match path_from_opened(&cp.opened, l, j0, depth) {
                Some(p) => p,
                None => return false,
            };
            // the two opened values at this FRI level come from the level's leaves:
            // they are committed by the tree, so we check the path for the pair's leaves.
            let v0 = opened_value(cp, l, j0);
            let v1 = opened_value(cp, l, j0 + 1);
            let (v0, v1) = match (v0, v1) {
                (Some(a), Some(b)) => (a, b),
                _ => return false,
            };
            if let Some(e) = expected {
                let want = if j % 2 == 0 { v0 } else { v1 };
                if e != want {
                    return false;
                }
            }
            if !M::verify_path(&cp.roots[l], &leaf(&v0), j0, &path, count) {
                return false;
            }
            if leaf(&v1) != path[0] {
                return false;
            }
            let a = crate::challenge_sites128::alpha_elem(&cp.roots[l], (l + 1) as u32);
            let folded = crate::fold128::fold(&[v0, v1], &a, 2);
            expected = Some(folded[0]);
            j /= 2;
        }
        if expected != Some(cp.final_val) {
            return false;
        }
    }
    true
}

/// The opened VALUES per FRI level are part of the proof; they are indexed the same way.
/// (Values are kept in a parallel map: (FRI level, value index) -> element.)
fn opened_value(cp: &CompactProof, l: usize, idx: usize) -> Option<E::Elem> {
    cp.value_map.get(&(l, idx)).copied()
}

impl CompactProof {
    pub fn size_bytes(&self) -> (usize, usize) {
        let opened_bytes: usize = self.opened.values().map(|v| v.len()).sum();
        let value_bytes: usize = self.value_map.len() * E::DEG * 4;
        (value_bytes, opened_bytes)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::fri2000::prove;

    fn vals() -> Vec<E::Elem> {
        (0..N0)
            .map(|i| {
                let mut e = [0u64; E::DEG];
                e[0] = (i + 1) as u64;
                for j in 1..E::DEG { e[j] = (i % 7) as u64; }
                e
            })
            .collect()
    }

    #[test]
    fn compact_verifies_and_is_smaller() {
        let p = prove(vals());
        let c = compact(&p);
        assert!(verify_compact(&c));
        let (vb, ob) = c.size_bytes();
        let raw_path: usize = p.queries.iter().map(|(_, ch)| ch.iter().map(|s| s.path.iter().map(|x| x.len()).sum::<usize>()).sum::<usize>()).sum();
        println!("compact: values {:.2} MB opened {:.2} MB (raw paths were {:.2} MB)",
                 vb as f64 / 1e6, ob as f64 / 1e6, raw_path as f64 / 1e6);
        assert!(ob < raw_path, "sharing must shrink the opened nodes");
    }
}

#[cfg(test)]
mod h2a_compact_order {
    use super::*;
    use crate::fri2000::prove;

    fn vals() -> Vec<E::Elem> {
        (0..N0).map(|i| {
            let mut e = [0u64; E::DEG];
            e[0] = (i + 1) as u64;
            for j in 1..E::DEG { e[j] = (i % 7) as u64; }
            e
        }).collect()
    }

    #[test]
    fn compact_swapped_indices_are_rejected() {
        let mut cp = compact(&prove(vals()));
        assert!(verify_compact(&cp));
        cp.queries.swap(0, 1);
        assert!(!verify_compact(&cp));
    }

    #[test]
    fn compact_tampered_root_changes_indices_and_is_rejected() {
        let mut cp = compact(&prove(vals()));
        cp.roots[0][0] ^= 1;
        assert!(!verify_compact(&cp));
    }
}
