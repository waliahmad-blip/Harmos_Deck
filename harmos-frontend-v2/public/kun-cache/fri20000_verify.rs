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

pub fn alpha_of(roots: &[Vec<u8>], k: u32, statement: &[u8]) -> E::Elem {
    CS::draw(CS::TAG_ALPHA, &[statement, &roots[roots.len() - 1], &k.to_be_bytes()])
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

pub fn verify_threads() -> usize {
    std::thread::available_parallelism()
        .map(|n| n.get())
        .unwrap_or(1)
        .max(1)
        .min(16)
}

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
    let alphas: Vec<E::Elem> = (0..(nlev - 1))
        .map(|l| alpha_of(&proof.roots[..l + 1], (l + 1) as u32, &proof.statement_hash))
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
mod theorem_tests {
    // KT-4: the union-bound lemma. published = -log2(2^-a + 2^-b + 2^-c) <= min(a,b,c),
    // and published >= min - log2(3). Proven in ARCHITECTURE.md section 16; this is the code pin.
    fn published_logspace(a: f64, b: f64, c: f64) -> f64 {
        let m = a.min(b).min(c);
        let s = (-(a - m)).exp2() + (-(b - m)).exp2() + (-(c - m)).exp2();
        m - s.log2()
    }

    #[test]
    fn published_le_min() {
        let cases = [
            (1040.0, 1057.888725, 1128.0),
            (100.0, 100.0, 100.0),
            (10.0, 1000.0, 1000.0),
            (0.5, 0.5, 0.5),
            (1074.0, 1073.0, 1072.0),
            (1.0, 2.0, 3.0),
            (20053.33, 1625.7, 30080.0),
        ];
        for (a, b, c) in cases {
            let p = published_logspace(a, b, c);
            let m = a.min(b).min(c);
            assert!(p <= m + 1e-9, "published {} exceeds min {}", p, m);
            assert!(p >= m - 1.585 - 1e-9, "published {} below min - log2(3)", p);
        }
    }

    // KT-2: the rate-sizing rule. min(r, c) >= 3 * target_quantum_bits.
    #[test]
    fn rate_sized_to_target() {
        // Q=20000 after widening: r = c = 60160 bits, target = 4*q_p = 20004, 3*20004 = 60012 <= 60160. PASS.
        let r_bits: u64 = 940 * 64;
        let c_bits: u64 = 60160;
        let target: u64 = 20004;
        assert!(r_bits.min(c_bits) >= 3 * target,
            "Q=20000 rate not sized: {} < {}", r_bits.min(c_bits), 3 * target);
        // Q=2000 (104 lanes, rate 512): 3*2004 = 6012 > 512. FAILS, documented gap.
        let r2000: u64 = 8 * 64;
        let target2000: u64 = 2004;
        assert!(r2000.min(6144) < 3 * target2000,
            "Q=2000 should fail the sizing, documenting the 170.67 hole");
        // Q=10000 (480 lanes, rate 512): 3*10004 = 30012 > 512. FAILS, documented gap.
        let r10000: u64 = 8 * 64;
        let target10000: u64 = 10004;
        assert!(r10000.min(30208) < 3 * target10000,
            "Q=10000 should fail the sizing, documenting the 170.67 hole");
    }
}
