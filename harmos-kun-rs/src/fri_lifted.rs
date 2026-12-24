//! KUN-FL Stage A1: rust mirror of the lifted PLAIN FRI (Stage 1c-A).
//! Byte-exact mirror of harmos-backend/src/harmos/lib/kun/fri_lifted.py.
//!
//! Values are 34-coefficient elements from layer 0 onward; the FS seed binds the
//! roots plus BOTH final elements plus n0 plus q; the verifier compares every
//! folded value AS AN ELEMENT.

use crate::ext_field34 as ef;
use crate::fri_ext as X;
use crate::kun_digest::hash_digest;

pub const DEG: usize = ef::DEG;
pub const QUERY_PREFIX: &[u8] = b"kun/fri/deep/query/v5";
pub const DIGEST_DOMAIN: &[u8] = X::DIGEST_DOMAIN;

fn be4(v: usize) -> [u8; 4] {
    (v as u32).to_be_bytes()
}

pub fn is_elem(e: &ef::Elem) -> bool {
    e.iter().all(|c| *c < ef::FP)
}

pub fn encode_elem(v: &ef::Elem) -> Vec<u8> {
    let mut out = Vec::with_capacity(4 * DEG);
    for c in v.iter() {
        out.extend_from_slice(&((*c % ef::FP) as u32).to_be_bytes());
    }
    out
}

pub fn fs_alpha(round_index: usize, root: &[u8]) -> ef::Elem {
    X::fs_alpha_ext34(round_index as u32, root)
}

pub fn query_seed(roots: &[[u8; crate::kun_digest::DIGEST_BYTES]], finals: &[ef::Elem], n0: usize, q: usize) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut d: Vec<u8> = Vec::new();
    d.extend_from_slice(QUERY_PREFIX);
    for r in roots {
        d.extend_from_slice(r);
    }
    d.extend_from_slice(&encode_elem(&finals[0]));
    d.extend_from_slice(&encode_elem(&finals[1]));
    d.extend_from_slice(&be4(n0));
    d.extend_from_slice(&be4(q));
    hash_digest(&d, DIGEST_DOMAIN)
}

pub fn query_index(seed: &[u8; crate::kun_digest::DIGEST_BYTES], t: usize, n0: usize) -> usize {
    let mut inp: Vec<u8> = seed.to_vec();
    inp.extend_from_slice(&be4(t));
    let dig = hash_digest(&inp, DIGEST_DOMAIN);
    let m = n0 as u64;
    let mut r: u64 = 0;
    for b in dig.iter() {
        r = (r * 256 + (*b as u64)) % m;
    }
    r as usize
}

pub fn query_index_attempt(seed: &[u8; crate::kun_digest::DIGEST_BYTES], t: usize, n0: usize, attempt: usize) -> usize {
    if attempt == 0 { return query_index(seed, t, n0); }
    let mut inp: Vec<u8> = seed.to_vec();
    inp.extend_from_slice(&be4(t));
    inp.extend_from_slice(&be4(attempt));
    let dig = hash_digest(&inp, DIGEST_DOMAIN);
    let m = n0 as u64;
    let mut r: u64 = 0;
    for b in dig.iter() { r = (r * 256 + (*b as u64)) % m; }
    r as usize
}

/// Deterministic DISTINCT sampling: q pairwise-distinct indices from the seed.
/// Two queries on the same position are the same test, so a collision silently
/// reduces the number of independent openings. Both sides compute the same list.
pub fn query_indices(seed: &[u8; crate::kun_digest::DIGEST_BYTES], q: usize, n0: usize) -> Vec<usize> {
    assert!(q <= n0, "q exceeds the domain size");
    let mut taken: Vec<usize> = Vec::with_capacity(q);
    let mut out: Vec<usize> = Vec::with_capacity(q);
    for t in 0..q {
        let mut a = 0usize;
        loop {
            let j = query_index_attempt(seed, t, n0, a);
            if !taken.contains(&j) { taken.push(j); out.push(j); break; }
            a += 1;
        }
    }
    out
}

pub fn merkle_path(leaves: &[[u8; crate::kun_digest::DIGEST_BYTES]], index: usize) -> Vec<[u8; crate::kun_digest::DIGEST_BYTES]> {
    let mut level: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = leaves.to_vec();
    let mut path: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = Vec::new();
    let mut i = index;
    while level.len() > 1 {
        path.push(level[i ^ 1]);
        let mut nxt: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = Vec::with_capacity(level.len() / 2);
        let mut k = 0usize;
        while k + 1 < level.len() {
            nxt.push(X::node_hash(&level[k], &level[k + 1]));
            k += 2;
        }
        level = nxt;
        i /= 2;
    }
    path
}

pub fn merkle_verify(leaf: &[u8; crate::kun_digest::DIGEST_BYTES], path: &[[u8; crate::kun_digest::DIGEST_BYTES]], index: usize, root: &[u8; crate::kun_digest::DIGEST_BYTES]) -> bool {
    let mut h = *leaf;
    let mut i = index;
    for sib in path {
        h = if i % 2 == 0 { X::node_hash(&h, sib) } else { X::node_hash(sib, &h) };
        i /= 2;
    }
    h == *root
}

pub struct QueryRoundExt {
    pub idx: usize,
    pub idx2: usize,
    pub v1: ef::Elem,
    pub v2: ef::Elem,
    pub path1: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
    pub path2: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
}

pub struct FriProofExt {
    pub n0: usize,
    pub roots: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
    pub final_values: Vec<ef::Elem>,
    pub queries: Vec<Vec<QueryRoundExt>>,
}

pub fn prove_ext(evals: &[u64], num_queries: usize) -> Result<FriProofExt, String> {
    let n0 = evals.len();
    if n0 < 2 || n0 & (n0 - 1) != 0 {
        return Err("eval count must be a power of two >= 2".into());
    }
    if num_queries < 1 {
        return Err("num_queries must be >= 1".into());
    }
    if evals.iter().any(|v| *v >= ef::FP) {
        return Err("evaluation outside field".into());
    }

    let mut cur: Vec<ef::Elem> = evals.iter().map(|v| X::embed(*v)).collect();
    let mut roots: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = Vec::new();
    let mut leaves_per_round: Vec<Vec<[u8; crate::kun_digest::DIGEST_BYTES]>> = Vec::new();
    let mut layers: Vec<Vec<ef::Elem>> = Vec::new();

    while cur.len() > 2 {
        let leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = cur.iter().map(X::leaf_hash).collect();
        let root = X::merkle_root(&leaves);
        let alpha = fs_alpha(roots.len(), &root);
        let half = cur.len() / 2;
        let dom = crate::fri::domain(cur.len());
        let nxt: Vec<ef::Elem> = (0..half)
            .map(|j| X::fold_ext(&cur[j], &cur[j + half], dom[j], &alpha))
            .collect();
        roots.push(root);
        leaves_per_round.push(leaves);
        layers.push(cur.clone());
        cur = nxt;
    }
    let final_values = cur;
    let seed = query_seed(&roots, &final_values, n0, num_queries);

    let mut queries: Vec<Vec<QueryRoundExt>> = Vec::new();
    let idxs = query_indices(&seed, num_queries, n0);
    for t in 0..num_queries {
        let mut j = idxs[t];
        let mut chain: Vec<QueryRoundExt> = Vec::new();
        for (i, lv) in leaves_per_round.iter().enumerate() {
            let ni = n0 >> i;
            let half = ni / 2;
            let idx2 = (j + half) % ni;
            chain.push(QueryRoundExt {
                idx: j,
                idx2,
                v1: layers[i][j],
                v2: layers[i][idx2],
                path1: merkle_path(lv, j),
                path2: merkle_path(lv, idx2),
            });
            j %= half;
        }
        queries.push(chain);
    }

    Ok(FriProofExt { n0, roots, final_values, queries })
}

pub fn verify_ext(pr: &FriProofExt) -> bool {
    // HARMOS A1: verifier-enforced query ceiling (mirror of fri_config.QUERY_CAP)
    const QUERY_CAP_RS: usize = 4096;
    if pr.queries.len() > QUERY_CAP_RS {
        return false;
    }
    let n0 = pr.n0;
    if n0 < 2 || n0 & (n0 - 1) != 0 {
        return false;
    }
    if pr.final_values.len() != 2 || !pr.final_values.iter().all(is_elem) {
        return false;
    }
    let r = pr.roots.len();
    let seed = query_seed(&pr.roots, &pr.final_values, n0, pr.queries.len());

    let idxs = query_indices(&seed, pr.queries.len(), n0);
    for (t, chain) in pr.queries.iter().enumerate() {
        if chain.len() != r {
            return false;
        }
        let mut expected = idxs[t];
        for (i, qr) in chain.iter().enumerate() {
            let ni = n0 >> i;
            let half = ni / 2;
            if expected >= ni || qr.idx != expected {
                return false;
            }
            if qr.idx2 != (expected + half) % ni {
                return false;
            }
            if !is_elem(&qr.v1) || !is_elem(&qr.v2) {
                return false;
            }
            if !merkle_verify(&X::leaf_hash(&qr.v1), &qr.path1, qr.idx, &pr.roots[i]) {
                return false;
            }
            if !merkle_verify(&X::leaf_hash(&qr.v2), &qr.path2, qr.idx2, &pr.roots[i]) {
                return false;
            }
            let alpha = fs_alpha(i, &pr.roots[i]);
            let dom = crate::fri::domain(ni);
            let x = dom[qr.idx % half];
            let (first, second) = if qr.idx < half { (&qr.v1, &qr.v2) } else { (&qr.v2, &qr.v1) };
            let predicted = X::fold_ext(first, second, x, &alpha);
            if i + 1 < r {
                if chain[i + 1].idx != qr.idx % half {
                    return false;
                }
                if chain[i + 1].v1 != predicted {
                    return false;
                }
            } else if pr.final_values[qr.idx % half] != predicted {
                return false;
            }
            expected = qr.idx % half;
        }
    }
    true
}

pub fn fingerprint(pr: &FriProofExt) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut d: Vec<u8> = Vec::new();
    d.extend_from_slice(&be4(pr.n0));
    for rt in &pr.roots {
        d.extend_from_slice(rt);
    }
    for v in &pr.final_values {
        d.extend_from_slice(&encode_elem(v));
    }
    for chain in &pr.queries {
        for qr in chain {
            d.extend_from_slice(&be4(qr.idx));
            d.extend_from_slice(&be4(qr.idx2));
            d.extend_from_slice(&encode_elem(&qr.v1));
            d.extend_from_slice(&encode_elem(&qr.v2));
        }
    }
    hash_digest(&d, DIGEST_DOMAIN)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn evals(n0: usize) -> Vec<u64> {
        (0..n0)
            .map(|i| (((i as u64) + 1) * (((i as u64) * (i as u64)) % 97)) % ef::FP)
            .collect()
    }

    fn build() -> FriProofExt {
        prove_ext(&evals(16), 4).expect("prove")
    }

    #[test]
    fn prove_then_verify_roundtrip() {
        assert!(verify_ext(&build()));
    }

    #[test]
    fn projected_final_value_is_rejected() {
        let mut p = build();
        let v = p.final_values[0];
        p.final_values[0] = X::embed(v[0]);
        assert!(!verify_ext(&p));
    }

    #[test]
    fn tampered_opening_is_rejected() {
        let mut p = build();
        let mut bad = p.queries[0][0].v1;
        bad[3] = (bad[3] + 1) % ef::FP;
        p.queries[0][0].v1 = bad;
        assert!(!verify_ext(&p));
    }

    #[test]
    fn query_seed_binds_the_query_count() {
        let p = build();
        let a = query_seed(&p.roots, &p.final_values, p.n0, 4);
        let b = query_seed(&p.roots, &p.final_values, p.n0, 5);
        assert_ne!(a, b);
        assert_eq!(a.len(), crate::kun_digest::DIGEST_BYTES);
    }
}
