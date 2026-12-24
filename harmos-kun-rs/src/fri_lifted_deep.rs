//! KUN-FL Stage A2: rust mirror of the lifted DEEP-QIR path (Stage 1c-C).
//! Byte-exact mirror of harmos-backend/src/harmos/lib/kun/fri_lifted_deep.py.
//!
//! Preserves every load-bearing deep check: statement re-derivation
//! (round-0 opening must equal the committed LDE leaf AND f(z)), the D_s
//! terminal binding, folded-column constancy, the per-query terminal equality
//! qr.v1 == qr.v2, statement binding in both directions, and min_queries.

use crate::ext_field34 as ef;
use crate::fri_ext as X;
use crate::fri_lifted as L;
use crate::kun_digest::hash_digest;

pub const DEG: usize = ef::DEG;
pub const P: u64 = ef::FP;
pub const DIGEST_DOMAIN: &[u8] = X::DIGEST_DOMAIN;
pub const DEEP_SEED_PREFIX: &[u8] = b"kun/fri/deep/seed/v5";
pub const DEEP_STATEMENT_PREFIX: &[u8] = b"kun/fri/deep/statement/v5";

fn be4(v: usize) -> [u8; 4] {
    (v as u32).to_be_bytes()
}

fn bit_length(x: u64) -> u32 {
    64 - x.leading_zeros()
}

fn leaf(v: &ef::Elem) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    X::leaf_hash(v)
}

fn merkle_ok(root: &[u8; crate::kun_digest::DIGEST_BYTES], leaf: &[u8; crate::kun_digest::DIGEST_BYTES], index: usize, path: &[[u8; crate::kun_digest::DIGEST_BYTES]],
             count: usize) -> bool {
    if count < 2 || count & (count - 1) != 0 || index >= count {
        return false;
    }
    if path.len() != (bit_length(count as u64) as usize) - 1 {
        return false;
    }
    L::merkle_verify(leaf, path, index, root)
}

pub fn deep_statement_commitment_ext(evals: &[u64]) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut d: Vec<u8> = Vec::with_capacity(DEEP_STATEMENT_PREFIX.len() + crate::kun_digest::DIGEST_BYTES * evals.len());
    d.extend_from_slice(DEEP_STATEMENT_PREFIX);
    for v in evals {
        d.extend_from_slice(&leaf(&X::embed(*v)));
    }
    hash_digest(&d, DIGEST_DOMAIN)
}

fn deep_seed(statement_root: &[u8], roots: &[[u8; crate::kun_digest::DIGEST_BYTES]], finals: &[u64], n0: usize, m: usize,
             q: usize) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut d: Vec<u8> = Vec::new();
    d.extend_from_slice(DEEP_SEED_PREFIX);
    d.extend_from_slice(statement_root);
    for r in roots {
        d.extend_from_slice(r);
    }
    for v in finals {
        d.extend_from_slice(&be4(*v as usize));
    }
    d.extend_from_slice(&be4(n0));
    d.extend_from_slice(&be4(m));
    d.extend_from_slice(&be4(q));
    hash_digest(&d, DIGEST_DOMAIN)
}

fn deep_index(seed: &[u8; crate::kun_digest::DIGEST_BYTES], t: usize, m: usize) -> usize {
    let mut inp: Vec<u8> = seed.to_vec();
    inp.extend_from_slice(&be4(t));
    let dig = hash_digest(&inp, DIGEST_DOMAIN);
    let mm = m as u64;
    let mut r: u64 = 0;
    for b in dig.iter() {
        r = (r * 256 + (*b as u64)) % mm;
    }
    r as usize
}

fn deep_index_attempt(seed: &[u8; crate::kun_digest::DIGEST_BYTES], t: usize, m: usize, attempt: usize) -> usize {
    if attempt == 0 { return deep_index(seed, t, m); }
    let mut inp: Vec<u8> = seed.to_vec();
    inp.extend_from_slice(&be4(t));
    inp.extend_from_slice(&be4(attempt));
    let dig = hash_digest(&inp, DIGEST_DOMAIN);
    let mm = m as u64;
    let mut r: u64 = 0;
    for b in dig.iter() { r = (r * 256 + (*b as u64)) % mm; }
    r as usize
}

/// Deterministic DISTINCT sampling over the deep domain of size m.
fn deep_indices(seed: &[u8; crate::kun_digest::DIGEST_BYTES], q: usize, m: usize) -> Vec<usize> {
    assert!(q <= m, "q exceeds the deep domain size");
    let mut taken: Vec<usize> = Vec::with_capacity(q);
    let mut out: Vec<usize> = Vec::with_capacity(q);
    for t in 0..q {
        let mut a = 0usize;
        loop {
            let j = deep_index_attempt(seed, t, m, a);
            if !taken.contains(&j) { taken.push(j); out.push(j); break; }
            a += 1;
        }
    }
    out
}

pub struct DeepQueryRound {
    pub idx: usize,
    pub idx2: usize,
    pub v1: ef::Elem,
    pub v2: ef::Elem,
    pub path1: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
    pub path2: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
}

pub struct DeepProofExt {
    pub n0: usize,
    pub deep_s: usize,
    pub roots: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
    pub final_values: Vec<u64>,
    pub queries: Vec<Vec<DeepQueryRound>>,
    pub deep_evals: Vec<u64>,
    pub deep_statement: Vec<u8>,
    pub folded_values: Vec<ef::Elem>,
}

pub fn prove_deep_ext(evals: &[u64], num_queries: usize, s: usize,
                      statement_root: Option<&[u8; crate::kun_digest::DIGEST_BYTES]>) -> Result<DeepProofExt, String> {
    let n0 = evals.len();
    if n0 < 2 || n0 & (n0 - 1) != 0 {
        return Err("eval count must be a power of two >= 2".into());
    }
    if s < 2 || s & (s - 1) != 0 {
        return Err("deep blowup s must be a power of two >= 2".into());
    }
    if num_queries < 1 {
        return Err("num_queries must be >= 1".into());
    }
    if evals.iter().any(|v| *v >= P) {
        return Err("evaluation outside field".into());
    }
    let mut stmt: Vec<u8> = Vec::new();
    if let Some(sr) = statement_root {
        if sr.len() != crate::kun_digest::DIGEST_BYTES {
            return Err(format!("statement_root must be {} bytes", crate::kun_digest::DIGEST_BYTES).into());
        }
        if deep_statement_commitment_ext(evals) != *sr {
            return Err("statement_root does not match the statement commitment".into());
        }
        stmt = sr.to_vec();
    }

    let m = s * n0;
    let coeffs = crate::fri::lagrange_coeffs(evals, n0);
    let dom_e = crate::fri::domain(m);
    let mut cur: Vec<ef::Elem> = dom_e
        .iter()
        .map(|w| X::embed(crate::fri::horner(&coeffs, *w)))
        .collect();
    let leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = cur.iter().map(leaf).collect();
    let mut roots: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = vec![X::merkle_root(&leaves)];
    let mut leaves_per_round: Vec<Vec<[u8; crate::kun_digest::DIGEST_BYTES]>> = vec![leaves];
    let mut layers: Vec<Vec<ef::Elem>> = vec![cur.clone()];

    while cur.len() > s {
        let i = roots.len();
        let alpha = L::fs_alpha(i, &roots[i - 1]);
        let half = cur.len() / 2;
        let dom = crate::fri::domain(cur.len());
        let nxt: Vec<ef::Elem> = (0..half)
            .map(|j| X::fold_ext(&cur[j], &cur[j + half], dom[j], &alpha))
            .collect();
        let lvs: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = nxt.iter().map(leaf).collect();
        roots.push(X::merkle_root(&lvs));
        leaves_per_round.push(lvs);
        layers.push(nxt.clone());
        cur = nxt;
    }

    let dom_s = crate::fri::domain(s);
    let final_values: Vec<u64> = dom_s.iter().map(|w| crate::fri::horner(&coeffs, *w)).collect();
    let term_leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = final_values.iter().map(|v| leaf(&X::embed(*v))).collect();
    roots.push(X::merkle_root(&term_leaves));
    let folded_values = cur;

    let seed = deep_seed(&stmt, &roots, &final_values, n0, m, num_queries);

    let mut queries: Vec<Vec<DeepQueryRound>> = Vec::new();
    let idxs = deep_indices(&seed, num_queries, m);
    for t in 0..num_queries {
        let mut j = idxs[t];
        let mut chain: Vec<DeepQueryRound> = Vec::new();
        for (i, lv) in leaves_per_round.iter().enumerate() {
            let ni = m >> i;
            let half = ni / 2;
            let idx2 = (j + half) % ni;
            chain.push(DeepQueryRound {
                idx: j,
                idx2,
                v1: layers[i][j],
                v2: layers[i][idx2],
                path1: L::merkle_path(lv, j),
                path2: L::merkle_path(lv, idx2),
            });
            j %= half;
        }
        queries.push(chain);
    }

    Ok(DeepProofExt {
        n0,
        deep_s: s,
        roots,
        final_values,
        queries,
        deep_evals: evals.to_vec(),
        deep_statement: stmt,
        folded_values,
    })
}

pub fn verify_deep_ext(pr: &DeepProofExt, min_queries: Option<usize>,
                       statement_root: Option<&[u8; crate::kun_digest::DIGEST_BYTES]>) -> bool {
    let s = pr.deep_s;
    if s < 2 || s & (s - 1) != 0 {
        return false;
    }
    let n0 = pr.n0;
    if n0 < 2 || n0 & (n0 - 1) != 0 {
        return false;
    }
    let m = s * n0;
    if pr.deep_evals.len() != n0 || pr.final_values.len() != s {
        return false;
    }
    if pr.deep_evals.iter().any(|v| *v >= P) || pr.final_values.iter().any(|v| *v >= P) {
        return false;
    }
    if pr.folded_values.len() != s || !pr.folded_values.iter().all(L::is_elem) {
        return false;
    }
    match statement_root {
        Some(sr) => {
            if sr.len() != crate::kun_digest::DIGEST_BYTES || pr.deep_statement != sr.to_vec() {
                return false;
            }
            if deep_statement_commitment_ext(&pr.deep_evals) != *sr {
                return false;
            }
        }
        None => {
            if !pr.deep_statement.is_empty() {
                return false;
            }
        }
    }

    let fold_rounds = (bit_length(m as u64) - bit_length(s as u64) + 1) as usize;
    if pr.roots.len() != fold_rounds + 1 {
        return false;
    }
    let q = pr.queries.len();
    // HARMOS A1: verifier-enforced query ceiling (mirror of fri_config.QUERY_CAP)
    const QUERY_CAP_RS: usize = 4096;
    if q > QUERY_CAP_RS {
        return false;
    }
    if q < 1 {
        return false;
    }
    if let Some(mq) = min_queries {
        if q < mq {
            return false;
        }
    }

    let coeffs = crate::fri::lagrange_coeffs(&pr.deep_evals, n0);
    let dom_e = crate::fri::domain(m);
    let dom_s = crate::fri::domain(s);

    for k in 0..s {
        if crate::fri::horner(&coeffs, dom_s[k]) != pr.final_values[k] {
            return false;
        }
    }
    let term_leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = pr.final_values.iter().map(|v| leaf(&X::embed(*v))).collect();
    if X::merkle_root(&term_leaves) != pr.roots[pr.roots.len() - 1] {
        return false;
    }
    if pr.folded_values.iter().any(|v| *v != pr.folded_values[0]) {
        return false;
    }
    let folded_leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = pr.folded_values.iter().map(leaf).collect();
    if X::merkle_root(&folded_leaves) != pr.roots[pr.roots.len() - 2] {
        return false;
    }

    let seed = deep_seed(&pr.deep_statement, &pr.roots, &pr.final_values, n0, m, q);

    let idxs = deep_indices(&seed, pr.queries.len(), m);
    for (t, chain) in pr.queries.iter().enumerate() {
        if chain.len() != fold_rounds {
            return false;
        }
        let z = idxs[t];
        let qr0 = &chain[0];
        if qr0.idx != z || qr0.idx2 != (z + m / 2) % m {
            return false;
        }
        if !L::is_elem(&qr0.v1) || !L::is_elem(&qr0.v2) {
            return false;
        }
        if !merkle_ok(&pr.roots[0], &leaf(&qr0.v1), z, &qr0.path1, m) {
            return false;
        }
        if qr0.v1 != X::embed(crate::fri::horner(&coeffs, dom_e[z])) {
            return false;
        }
        if !merkle_ok(&pr.roots[0], &leaf(&qr0.v2), qr0.idx2, &qr0.path2, m) {
            return false;
        }
        if qr0.v2 != X::embed(crate::fri::horner(&coeffs, dom_e[qr0.idx2])) {
            return false;
        }
    }

    for chain in pr.queries.iter() {
        if chain.len() != fold_rounds {
            return false;
        }
        for (i, qr) in chain.iter().enumerate() {
            let ni = m >> i;
            let half = ni / 2;
            if qr.idx >= ni || qr.idx2 != (qr.idx + half) % ni {
                return false;
            }
            if !L::is_elem(&qr.v1) || !L::is_elem(&qr.v2) {
                return false;
            }
            if i > 0 {
                if !merkle_ok(&pr.roots[i], &leaf(&qr.v1), qr.idx, &qr.path1, ni) {
                    return false;
                }
                if !merkle_ok(&pr.roots[i], &leaf(&qr.v2), qr.idx2, &qr.path2, ni) {
                    return false;
                }
            }
            let dom = crate::fri::domain(ni);
            let x = dom[qr.idx % half];
            let alpha = L::fs_alpha(i + 1, &pr.roots[i]);
            let (first, second) = if qr.idx < half { (&qr.v1, &qr.v2) } else { (&qr.v2, &qr.v1) };
            let predicted = X::fold_ext(first, second, x, &alpha);
            if i + 1 < chain.len() {
                if chain[i + 1].idx != qr.idx % half {
                    return false;
                }
                if chain[i + 1].v1 != predicted {
                    return false;
                }
            } else if qr.v1 != qr.v2 {
                return false;
            }
        }
    }
    true
}

pub fn fingerprint(pr: &DeepProofExt) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut d: Vec<u8> = Vec::new();
    d.extend_from_slice(&be4(pr.n0));
    d.extend_from_slice(&be4(pr.deep_s));
    for r in &pr.roots {
        d.extend_from_slice(r);
    }
    for v in &pr.deep_evals {
        d.extend_from_slice(&be4(*v as usize));
    }
    for v in &pr.final_values {
        d.extend_from_slice(&be4(*v as usize));
    }
    for e in &pr.folded_values {
        d.extend_from_slice(&L::encode_elem(e));
    }
    for chain in &pr.queries {
        for qr in chain {
            d.extend_from_slice(&be4(qr.idx));
            d.extend_from_slice(&be4(qr.idx2));
            d.extend_from_slice(&L::encode_elem(&qr.v1));
            d.extend_from_slice(&L::encode_elem(&qr.v2));
        }
    }
    hash_digest(&d, DIGEST_DOMAIN)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn evals(n0: usize) -> Vec<u64> {
        (0..n0)
            .map(|i| (((i as u64) + 1) * (((i as u64) * (i as u64)) % 97)) % P)
            .collect()
    }

    fn build() -> DeepProofExt {
        prove_deep_ext(&evals(8), 3, 4, None).expect("prove_deep")
    }

    #[test]
    fn prove_deep_then_verify_roundtrip() {
        assert!(verify_deep_ext(&build(), None, None));
    }

    #[test]
    fn wrong_statement_root_is_rejected() {
        let ev = evals(8);
        let sr = deep_statement_commitment_ext(&ev);
        let p = prove_deep_ext(&ev, 3, 4, Some(&sr)).expect("prove_deep");
        assert!(verify_deep_ext(&p, None, Some(&sr)));
        let mut bad = sr;
        bad[0] ^= 0xFF;
        assert!(!verify_deep_ext(&p, None, Some(&bad)));
    }

    #[test]
    fn projected_terminal_value_is_rejected() {
        let mut p = build();
        let last = p.queries[0].len() - 1;
        let v = p.queries[0][last].v1;
        p.queries[0][last].v2 = X::embed(v[0]);
        assert!(!verify_deep_ext(&p, None, None));
    }

    #[test]
    fn nonconstant_folded_column_is_rejected() {
        let mut p = build();
        let mut v = p.folded_values[1];
        v[0] = (v[0] + 1) % P;
        p.folded_values[1] = v;
        assert!(!verify_deep_ext(&p, None, None));
    }
}
