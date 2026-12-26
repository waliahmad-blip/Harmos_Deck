//! KUN-2000 FRI in Rust: prove and verify over F(FP^128) with HARMOS-W6144.
//! n0 = 512 evaluations, fold factor 2, 9 rounds, q = 501 distinct queries.
use crate::challenge_sites128 as CS;
use crate::ext_field128 as E;
use crate::fold128 as F;
use crate::merkle6144 as M;
use crate::profile_kun2000 as P;
use crate::wide_digest6144 as W;

pub const N0: usize = P::N0;
pub const Q: usize = P::Q_PROOF;
const DEEP: &[u8] = b"kun/fri/deep/v5-2000";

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

fn indices(roots: &[Vec<u8>], n0: usize, q: usize) -> Vec<usize> {
    let mut seed_in = Vec::new();
    for r in roots {
        seed_in.extend_from_slice(r);
    }
    let seed = W::hash6144(&seed_in, DEEP);
    let mut out: Vec<usize> = Vec::with_capacity(q);
    let mut ctr: u32 = 0;
    while out.len() < q {
        let mut m = seed.clone();
        m.extend_from_slice(&ctr.to_be_bytes());
        let h = W::hash6144(&m, DEEP);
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

pub fn verify(proof: &Proof) -> bool {
    if proof.queries.len() != Q {
        return false;
    }
    let mut seen: Vec<usize> = proof.queries.iter().map(|(i, _)| *i).collect();
    seen.sort_unstable();
    seen.dedup();
    if seen.len() != Q {
        return false;
    }
    let nlev = proof.roots.len();
    for (i, chain) in proof.queries.iter() {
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
            let a = alpha_of(&proof.roots[..l + 1], (l + 1) as u32);
            let folded = F::fold(&[st.v0, st.v1], &a, 2);
            expected = Some(folded[0]);
            j /= 2;
        }
        if expected != Some(proof.final_val) {
            return false;
        }
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;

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

    #[test]
    fn roundtrip_verifies() {
        let pr = prove(vals());
        assert!(verify(&pr));
    }

    #[test]
    fn tampered_final_is_rejected() {
        let mut pr = prove(vals());
        let mut bad = [0u64; E::DEG];
        bad[0] = 1;
        pr.final_val = bad;
        assert!(!verify(&pr));
    }

    #[test]
    fn truncated_chain_is_rejected() {
        let mut pr = prove(vals());
        if let Some((_, chain)) = pr.queries.first_mut() {
            chain.pop();
        }
        assert!(!verify(&pr));
    }
}

#[cfg(test)]
mod bench {
    use super::*;
    #[test]
    fn bench_q501() {
        let vals: Vec<E::Elem> = (0..N0)
            .map(|i| {
                let mut e = [0u64; E::DEG];
                e[0] = (i + 1) as u64;
                for j in 1..E::DEG { e[j] = (i % 7) as u64; }
                e
            })
            .collect();
        let t0 = std::time::Instant::now();
        let pr = prove(vals);
        let tp = t0.elapsed();
        let t1 = std::time::Instant::now();
        let ok = verify(&pr);
        let tv = t1.elapsed();
        let mut elem_bytes: usize = 0;
        let mut path_bytes: usize = 0;
        for (_, chain) in &pr.queries {
            for st in chain {
                elem_bytes += 2 * E::DEG * 4;
                path_bytes += st.path.iter().map(|p| p.len()).sum::<usize>();
            }
        }
        println!("RUST bench q={} prove={:?} verify={:?} ok={}", Q, tp, tv, ok);
        println!("RUST proof elements={:.2} MB paths={:.2} MB total={:.2} MB",
                 elem_bytes as f64 / 1e6, path_bytes as f64 / 1e6,
                 (elem_bytes + path_bytes) as f64 / 1e6);
    }
}
