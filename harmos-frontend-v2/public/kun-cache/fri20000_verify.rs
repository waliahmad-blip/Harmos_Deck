//! KUN-20000 verifier, structurally independent of the prover.
//!
//! This module must not import crate::fri20000. The independence test in
//! fri20000.rs reads this file and asserts the non-test code contains no
//! reference to the prover.
use crate::challenge_sites1536 as CS;
use crate::ext_field1536 as E;
use crate::fold1536 as F;
use crate::merkle60160 as M;
use crate::profile_kun20000 as P;
use crate::wide_digest60160 as W;

pub const N0: usize = P::N0;
pub const Q: usize = P::Q_PROOF;
pub const DEEP: &[u8] = P::DEEP_DOMAIN;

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

pub fn alpha_of(roots: &[Vec<u8>], k: u32) -> E::Elem {
    CS::alpha(&roots[roots.len() - 1], k)
}

pub fn indices(roots: &[Vec<u8>], n0: usize, q: usize) -> Vec<usize> {
    indices_with_statement(roots, n0, q, b"")
}

pub fn indices_with_statement(
    roots: &[Vec<u8>],
    n0: usize,
    q: usize,
    statement_hash: &[u8],
) -> Vec<usize> {
    let mut seed_in = Vec::new();
    seed_in.extend_from_slice(statement_hash);
    for r in roots {
        seed_in.extend_from_slice(r);
    }
    let seed = W::hash60160(&seed_in, DEEP);
    let mut out: Vec<usize> = Vec::with_capacity(q);
    let mut ctr: u32 = 0;
    while out.len() < q {
        let mut m = seed.clone();
        m.extend_from_slice(&ctr.to_be_bytes());
        let h = W::hash60160_prefix(&m, DEEP, 8);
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

#[derive(Clone)]
pub struct Proof {
    pub roots: Vec<Vec<u8>>,
    pub final_val: E::Elem,
    pub queries: Vec<(usize, Vec<ChainStep>)>,
    pub statement_hash: Vec<u8>,
}

pub fn verify(proof: &Proof) -> bool {
    verify_with_statement(proof, None)
}

pub fn verify_with_statement(proof: &Proof, expected: Option<&[u8]>) -> bool {
    if let Some(e) = expected {
        if proof.statement_hash != e {
            return false;
        }
    }
    if proof.queries.len() != Q {
        return false;
    }
    let mut seen: Vec<usize> = proof.queries.iter().map(|(i, _)| *i).collect();
    seen.sort_unstable();
    seen.dedup();
    if seen.len() != Q {
        return false;
    }
    let want = indices_with_statement(&proof.roots, N0, Q, &proof.statement_hash);
    let got: Vec<usize> = proof.queries.iter().map(|(i, _)| *i).collect();
    if got != want {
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
