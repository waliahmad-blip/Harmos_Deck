//! KUN-10000 FRI in Rust: prove and verify over F(FP^768) with HARMOS-W30208.
//! n0 = 4096 evaluations, fold factor 2, 12 rounds, q = 2501 distinct queries.
use crate::challenge_sites768 as CS;
use crate::ext_field768 as E;
use crate::fold768 as F;
use crate::merkle30208 as M;
use crate::profile_kun10000 as P;
use crate::wide_digest30208 as W;

pub const N0: usize = P::N0;
pub const Q: usize = P::Q_PROOF;
const DEEP: &[u8] = b"kun/fri/deep/v8-10000";

pub fn enc(e: &E::Elem) -> Vec<u8> {
    let mut v = Vec::with_capacity(E::DEG * 4);
    for c in e.iter() {
        v.extend_from_slice(&(*c as u32).to_be_bytes());
    }
    v
}

pub fn leaf(e: &E::Elem) -> Vec<u8> {
    M::leaf_of_bytes(&enc(e))
}

fn alpha_of(roots: &[Vec<u8>], k: u32) -> E::Elem {
    CS::alpha_elem(&roots[roots.len() - 1], k)
}

pub fn indices(roots: &[Vec<u8>], n0: usize, q: usize) -> Vec<usize> {
    let mut seed_in = Vec::new();
    for r in roots {
        seed_in.extend_from_slice(r);
    }
    let seed = W::hash30208(&seed_in, DEEP);
    let mut out: Vec<usize> = Vec::with_capacity(q);
    let mut ctr: u32 = 0;
    while out.len() < q {
        let mut m = seed.clone();
        m.extend_from_slice(&ctr.to_be_bytes());
        let h = W::hash30208_prefix(&m, DEEP, 8);
        let mut v: u64 = 0;
        for b in h.iter().take(8) {
            v = (v << 8) | *b as u64;
        }
        let idx = (v % n0 as u64) as usize;
        if !out.contains(&idx) {
            out.push(idx);
        }
        ctr += 1;
    }
    out
}

#[derive(Clone)]
pub struct ChainStep {
    pub idx: usize,
    pub v0: E::Elem,
    pub v1: E::Elem,
    pub path: Vec<Vec<u8>>,
}

pub struct Proof {
    pub roots: Vec<Vec<u8>>,
    pub final_val: E::Elem,
    pub queries: Vec<(usize, Vec<ChainStep>)>,
}

pub fn prove(vals: Vec<E::Elem>) -> Proof {
    assert_eq!(vals.len(), N0);
    let mut cur = vals;
    let mut roots: Vec<Vec<u8>> = Vec::new();
    let mut levels: Vec<Vec<E::Elem>> = Vec::new();
    let mut trees: Vec<M::Tree> = Vec::new();
    loop {
        let leaves: Vec<Vec<u8>> = cur.iter().map(leaf).collect();
        let tree = M::Tree::build(leaves);
        roots.push(tree.root());
        levels.push(cur.clone());
        trees.push(tree);
        if cur.len() == 1 {
            break;
        }
        let a = alpha_of(&roots, roots.len() as u32);
        cur = F::fold(&cur, &a, 2);
    }
    let idxs = indices(&roots, N0, Q);
    let mut queries = Vec::with_capacity(Q);
    for i in idxs {
        let mut chain = Vec::new();
        let mut j = i;
        for l in 0..(levels.len() - 1) {
            let j0 = j & !1usize;
            let pair = (levels[l][j0], levels[l][j0 + 1]);
            let path = trees[l].path(j0);
            chain.push(ChainStep { idx: j, v0: pair.0, v1: pair.1, path });
            j /= 2;
        }
        queries.push((i, chain));
    }
    Proof { roots, final_val: levels.last().unwrap()[0], queries }
}

/// H2a canonical order guard for the plain verifier: the query indices must be exactly
/// what the committed roots derive, distinct and complete. Executed, never asserted.
pub fn canonical_indices_ok(proof: &Proof) -> bool {
    if proof.queries.len() != Q {
        return false;
    }
    let mut seen: Vec<usize> = proof.queries.iter().map(|(i, _)| *i).collect();
    seen.sort_unstable();
    seen.dedup();
    if seen.len() != Q {
        return false;
    }
    let want = indices(&proof.roots, N0, Q);
    let got: Vec<usize> = proof.queries.iter().map(|(i, _)| *i).collect();
    got == want
}

/// Verify one slice of queries. alphas is precomputed per level: alpha is a pure function of
/// (roots[..l+1], l+1), so it is 12 values, not one per query per level.
fn verify_slice(
    proof: &Proof,
    part: &[(usize, Vec<ChainStep>)],
    nlev: usize,
    alphas: &[E::Elem],
) -> bool {
    for (i, chain) in part.iter() {
        if chain.len() != nlev - 1 {
            return false;
        }
        let mut j = *i;
        let mut expected: Option<E::Elem> = None;
        for l in 0..(nlev - 1) {
            let st = &chain[l];
            if st.idx != j {
                return false;
            }
            let count = N0 >> l;
            let j0 = j & !1usize;
            if let Some(e) = expected {
                let want = if j % 2 == 0 { st.v0 } else { st.v1 };
                if e != want {
                    return false;
                }
            }
            if !M::verify_path(&proof.roots[l], &leaf(&st.v0), j0, &st.path, count) {
                return false;
            }
            if leaf(&st.v1) != st.path[0] {
                return false;
            }
            let folded = F::fold(&[st.v0, st.v1], &alphas[l], 2);
            expected = Some(folded[0]);
            j /= 2;
        }
        if expected != Some(proof.final_val) {
            return false;
        }
    }
    true
}

/// Threads used by the parallel verifiers: available_parallelism capped at 16, floor 1.
pub fn verify_threads() -> usize {
    std::thread::available_parallelism()
        .map(|n| n.get())
        .unwrap_or(1)
        .max(1)
        .min(16)
}

/// Same verdict as the sequential verifier. Every thread is joined and the results ANDed.
pub fn verify(proof: &Proof) -> bool {
    if !canonical_indices_ok(proof) {
        return false;
    }
    let nlev = proof.roots.len();
    let alphas: Vec<E::Elem> = (0..(nlev - 1))
        .map(|l| alpha_of(&proof.roots[..l + 1], (l + 1) as u32))
        .collect();
    let threads = verify_threads();
    let n = proof.queries.len();
    let chunk = ((n + threads - 1) / threads).max(1);
    let mut ok = true;
    std::thread::scope(|s| {
        let mut handles = Vec::new();
        for part in proof.queries.chunks(chunk) {
            let alphas_ref = &alphas;
            handles.push(s.spawn(move || verify_slice(proof, part, nlev, alphas_ref)));
        }
        for h in handles {
            ok &= h.join().unwrap_or(false);
        }
    });
    ok
}


#[cfg(test)]
mod h2a_order_fast {
    use super::*;
    const PY_ROOT_LEN: usize = 13;
    const PY_INDEX0: usize = 3789;

    fn roots() -> Vec<Vec<u8>> {
        (0..PY_ROOT_LEN).map(|i| vec![i as u8; W::OUT_BYTES]).collect()
    }

    fn dummy_proof(q: usize) -> Proof {
        let r = roots();
        let want = indices(&r, N0, q);
        let pair = ([0u64; E::DEG], [0u64; E::DEG]);
        let queries = want.into_iter().map(|i| {
            let chain = (0..(PY_ROOT_LEN - 1)).map(|l| ChainStep {
                idx: i >> l, v0: pair.0, v1: pair.1, path: vec![vec![0u8; W::OUT_BYTES]; PY_ROOT_LEN - 1],
            }).collect();
            (i, chain)
        }).collect();
        Proof { roots: r, final_val: [0u64; E::DEG], queries }
    }

    #[test]
    fn indices_match_python_reference_kat() {
        assert_eq!(indices(&roots(), N0, 1)[0], PY_INDEX0);
    }

    #[test]
    fn swapped_query_indices_are_rejected() {
        let mut pr = dummy_proof(Q);
        pr.queries.swap(0, 1);
        assert!(!verify(&pr));
    }

    #[test]
    fn tampered_root_changes_indices_and_is_rejected() {
        let mut pr = dummy_proof(Q);
        pr.roots[0][0] ^= 1;
        assert!(!verify(&pr));
    }

    #[test]
    fn truncated_query_list_is_rejected() {
        let mut pr = dummy_proof(Q);
        pr.queries.pop();
        assert!(!verify(&pr));
    }

    #[test]
    fn leaf_output_is_w30208_width() {
        assert_eq!(leaf(&[0u64; E::DEG]).len(), W::OUT_BYTES);
    }
}
