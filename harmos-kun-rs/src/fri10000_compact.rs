//! KUN-10000 compact proof: opened Merkle nodes are stored once and referenced by
//! (FRI level, tree level, node index). At q=2501 of 4096 the per-query paths overlap.
//!
//! Cost note, measured: verify_compact is dominated by hashing. With q=2501 queries over
//! 12 levels and a 12-deep Merkle path, one verification is minutes on one core.
//! The canonical-order guard is factored into canonical_indices_ok() so that the H2a
//! negatives exercise the same function the verifier calls first, at the cost of one
//! indices() call rather than a full verification.
use std::collections::BTreeMap;

use crate::ext_field768 as E;
use crate::fri10000::{leaf, Proof, N0, Q};
use crate::merkle30208 as M;
use crate::wide_digest30208 as W;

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
    (j0 >> t) ^ 1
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

/// H2a canonical order guard: the query indices must be exactly what the committed
/// roots derive, distinct, and complete. Executed, never asserted from a string.
pub fn canonical_indices_ok(cp: &CompactProof) -> bool {
    if cp.queries.len() != Q {
        return false;
    }
    let mut seen = cp.queries.clone();
    seen.sort_unstable();
    seen.dedup();
    if seen.len() != Q {
        return false;
    }
    let want = crate::fri10000::indices(&cp.roots, N0, Q);
    cp.queries == want
}

fn path_from_opened(opened: &Opened, l: usize, j0: usize, depth: usize) -> Option<Vec<Vec<u8>>> {
    let mut out = Vec::with_capacity(depth);
    for t in 0..depth {
        let key = (l, t, sibling_index(j0, t));
        out.push(opened.get(&key)?.clone());
    }
    Some(out)
}

/// Verify one slice of queries against the shared opened nodes. alphas is per level.
fn verify_compact_slice(
    cp: &CompactProof,
    part: &[usize],
    nlev: usize,
    alphas: &[E::Elem],
) -> bool {
    for i in part.iter() {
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
            let v0 = opened_value(cp, l, j0);
            let v1 = opened_value(cp, l, j0 + 1);
            let (v0, v1) = match (v0, v1) {
                (Some(a), Some(b)) => (a, b),
                _ => return false,
            };
            if let Some(e) = expected {
                let want_v = if j % 2 == 0 { v0 } else { v1 };
                if e != want_v {
                    return false;
                }
            }
            if !M::verify_path(&cp.roots[l], &leaf(&v0), j0, &path, count) {
                return false;
            }
            if leaf(&v1) != path[0] {
                return false;
            }
            let folded = crate::fold768::fold(&[v0, v1], &alphas[l], 2);
            expected = Some(folded[0]);
            j /= 2;
        }
        if expected != Some(cp.final_val) {
            return false;
        }
    }
    true
}

/// Same verdict as the sequential compact verifier, alpha cached per level, queries split and ANDed.
pub fn verify_compact(cp: &CompactProof) -> bool {
    if !canonical_indices_ok(cp) {
        return false;
    }
    let nlev = cp.roots.len();
    let alphas: Vec<E::Elem> = (0..(nlev - 1))
        .map(|l| crate::challenge_sites768::alpha_elem(&cp.roots[l], (l + 1) as u32))
        .collect();
    let threads = crate::fri10000::verify_threads();
    let n = cp.queries.len();
    let chunk = ((n + threads - 1) / threads).max(1);
    let mut ok = true;
    std::thread::scope(|s| {
        let mut handles = Vec::new();
        for part in cp.queries.chunks(chunk) {
            let alphas_ref = &alphas;
            handles.push(s.spawn(move || verify_compact_slice(cp, part, nlev, alphas_ref)));
        }
        for h in handles {
            ok &= h.join().unwrap_or(false);
        }
    });
    ok
}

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
mod h2a_compact_order {
    use super::*;

    /// A proof-shaped carrier with the indices derived from its own roots and nothing opened.
    /// One indices() call, no prove: the canonical-order guard is what is under test here.
    fn synthetic() -> CompactProof {
        let roots: Vec<Vec<u8>> = (0..13).map(|i| vec![i as u8; W::OUT_BYTES]).collect();
        let queries = crate::fri10000::indices(&roots, N0, Q);
        CompactProof {
            roots,
            final_val: [0u64; E::DEG],
            queries,
            opened: BTreeMap::new(),
            value_map: BTreeMap::new(),
        }
    }

    #[test]
    fn canonical_indices_ok_accepts_derived_indices() {
        assert!(canonical_indices_ok(&synthetic()));
    }

    #[test]
    fn compact_swapped_indices_are_rejected() {
        let mut cp = synthetic();
        assert!(canonical_indices_ok(&cp));
        cp.queries.swap(0, 1);
        assert!(!canonical_indices_ok(&cp));
    }

    #[test]
    fn compact_tampered_root_changes_indices_and_is_rejected() {
        let mut cp = synthetic();
        assert!(canonical_indices_ok(&cp));
        cp.roots[0][0] ^= 1;
        assert!(!canonical_indices_ok(&cp));
    }

    #[test]
    fn compact_duplicate_query_is_rejected() {
        let mut cp = synthetic();
        let first = cp.queries[0];
        cp.queries[1] = first;
        assert!(!canonical_indices_ok(&cp));
    }

    #[test]
    fn compact_missing_opened_nodes_are_rejected() {
        let cp = synthetic();
        assert!(!verify_compact(&cp));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::fri10000::prove;

    fn vals() -> Vec<E::Elem> {
        (0..N0)
            .map(|i| {
                let mut e = [0u64; E::DEG];
                e[0] = (i + 1) as u64;
                for j in 1..E::DEG {
                    e[j] = (i % 7) as u64;
                }
                e
            })
            .collect()
    }

    /// The one end-to-end KUN-10000 compact test. Heavy by construction: a full prove at
    /// n0=4096 plus one verification over q=2501 queries.
    #[test]
    fn compact_verifies_and_is_smaller() {
        let p = prove(vals());
        let c = compact(&p);
        assert!(verify_compact(&c));
        let (vb, ob) = c.size_bytes();
        let raw_path: usize = p
            .queries
            .iter()
            .map(|(_, ch)| ch.iter().map(|s| s.path.iter().map(|x| x.len()).sum::<usize>()).sum::<usize>())
            .sum();
        println!(
            "compact: values {:.2} MB opened {:.2} MB (raw paths were {:.2} MB)",
            vb as f64 / 1e6,
            ob as f64 / 1e6,
            raw_path as f64 / 1e6
        );
        assert!(ob < raw_path, "sharing must shrink the opened nodes");
    }
}
