//! KUN-FL Stage 2-B1: rust mirror of the lifted batched v4 (Stage 2-A).
//! Byte-exact mirror of harmos-backend/src/harmos/lib/kun/batched_v4_lifted.py.
//!
//! LIFTED ALGEBRA: combine and fold return the FULL element; rho is carried as
//! a FULL element; leafk commits all 34 coefficients; every verify comparison is
//! element equality. v5 tags keep the draws disjoint from the shipped v4.

use std::collections::HashSet;

use crate::challenge_sites_ext34 as cs;
use crate::ext_field34 as ef;
use crate::kun_digest::hash_digest;

pub const P: u64 = ef::FP;
pub const DEG: usize = ef::DEG;

pub const TAG_ALPHA: &[u8] = b"kun/batch/alpha/v5";
pub const TAG_RHO: &[u8] = b"kun/batch/rho/v5";
pub const TAG_LEAF0: &[u8] = b"kun/batch/v5/leaf0";
pub const TAG_LEAFK: &[u8] = b"kun/batch/v5/leafk";
pub const HASH_DOMAIN: &[u8] = b"kun/batch/v5";
pub const SIDE_L: u8 = 0;
pub const SIDE_R: u8 = 1;
pub const SIDE_P: u8 = 2;

pub fn h(parts: &[&[u8]]) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut d: Vec<u8> = Vec::new();
    for p in parts {
        d.extend_from_slice(p);
    }
    hash_digest(&d, HASH_DOMAIN)
}

pub fn embed(v: u64) -> ef::Elem {
    let mut e = ef::ZERO;
    e[0] = v % P;
    e
}

pub fn is_elem(e: &ef::Elem) -> bool {
    e.iter().all(|c| *c < P)
}

pub fn encode_elem(v: &ef::Elem) -> Vec<u8> {
    let mut out = Vec::with_capacity(4 * DEG);
    for c in v.iter() {
        out.extend_from_slice(&((*c % P) as u32).to_be_bytes());
    }
    out
}

pub fn draw_alpha(root: &[u8], k: u32) -> ef::Elem {
    cs::ext34_draw(TAG_ALPHA, &[root, &k.to_be_bytes()])
}

pub fn draw_rho(root0: &[u8], idx0: Option<u32>) -> ef::Elem {
    match idx0 {
        None => cs::ext34_draw(TAG_RHO, &[root0]),
        Some(i) => cs::ext34_draw(TAG_RHO, &[root0, &i.to_be_bytes()]),
    }
}

pub fn leaf0(payload: &[u64]) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut d: Vec<u8> = Vec::with_capacity(TAG_LEAF0.len() + 4 * payload.len());
    d.extend_from_slice(TAG_LEAF0);
    for v in payload {
        d.extend_from_slice(&((*v % P) as u32).to_be_bytes());
    }
    hash_digest(&d, HASH_DOMAIN)
}

pub fn leafk(v: &ef::Elem) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut d: Vec<u8> = Vec::with_capacity(TAG_LEAFK.len() + 4 * DEG);
    d.extend_from_slice(TAG_LEAFK);
    d.extend_from_slice(&encode_elem(v));
    hash_digest(&d, HASH_DOMAIN)
}

pub fn merkle_levels(leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>) -> Vec<Vec<[u8; crate::kun_digest::DIGEST_BYTES]>> {
    let mut levels: Vec<Vec<[u8; crate::kun_digest::DIGEST_BYTES]>> = vec![leaves];
    while levels.last().map(|l| l.len()).unwrap_or(0) > 1 {
        let cur = levels.last().unwrap().clone();
        let mut nxt: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = Vec::with_capacity((cur.len() + 1) / 2);
        let mut i = 0usize;
        while i + 1 < cur.len() {
            nxt.push(h(&[&cur[i], &cur[i + 1]]));
            i += 2;
        }
        if cur.len() % 2 == 1 {
            nxt.push(cur[cur.len() - 1]);
        }
        levels.push(nxt);
    }
    levels
}

pub fn range_path(stack: &[Vec<[u8; crate::kun_digest::DIGEST_BYTES]>], base: usize, span: usize) -> Vec<(u8, [u8; crate::kun_digest::DIGEST_BYTES])> {
    assert!(span >= 1 && span & (span - 1) == 0, "span must be a power of two");
    assert!(base % span == 0, "base must be aligned to span");
    let level = (span as u64).trailing_zeros() as usize;
    let mut pos = base >> level;
    let mut entries: Vec<(u8, [u8; crate::kun_digest::DIGEST_BYTES])> = Vec::new();
    for cur in stack.iter().skip(level) {
        if cur.len() == 1 {
            break;
        }
        if pos % 2 == 0 {
            if pos + 1 < cur.len() {
                entries.push((SIDE_R, cur[pos + 1]));
            } else {
                entries.push((SIDE_P, cur[pos]));
            }
        } else {
            entries.push((SIDE_L, cur[pos - 1]));
        }
        pos >>= 1;
    }
    entries
}

pub fn verify_range(subtree: &[[u8; crate::kun_digest::DIGEST_BYTES]], entries: &[(u8, [u8; crate::kun_digest::DIGEST_BYTES])], root: &[u8; crate::kun_digest::DIGEST_BYTES]) -> bool {
    let mut cur: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = subtree.to_vec();
    while cur.len() > 1 {
        let mut nxt: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = Vec::with_capacity((cur.len() + 1) / 2);
        let mut i = 0usize;
        while i + 1 < cur.len() {
            nxt.push(h(&[&cur[i], &cur[i + 1]]));
            i += 2;
        }
        if cur.len() % 2 == 1 {
            nxt.push(cur[cur.len() - 1]);
        }
        cur = nxt;
    }
    let mut node = cur[0];
    for (side, sib) in entries {
        if *side == SIDE_L {
            node = h(&[sib, &node]);
        } else if *side == SIDE_R {
            node = h(&[&node, sib]);
        } else if *side == SIDE_P {
            continue;
        } else {
            return false;
        }
    }
    node == *root
}

pub fn combine(rho: &ef::Elem, payload: &[u64]) -> ef::Elem {
    let mut acc = ef::ZERO;
    let mut rpow = ef::ONE;
    for v in payload {
        acc = ef::add(&acc, &ef::mul(&rpow, &embed(*v)));
        rpow = ef::mul(&rpow, rho);
    }
    acc
}

pub fn fold(vals: &[ef::Elem], alpha: &ef::Elem, f: usize) -> Vec<ef::Elem> {
    assert!(f >= 1 && vals.len() % f == 0, "fold requires length divisible by factor");
    let mut out: Vec<ef::Elem> = Vec::with_capacity(vals.len() / f);
    let mut i = 0usize;
    while i < vals.len() {
        let mut acc = ef::ZERO;
        let mut apow = ef::ONE;
        for j in 0..f {
            acc = ef::add(&acc, &ef::mul(&apow, &vals[i + j]));
            apow = ef::mul(&apow, alpha);
        }
        out.push(acc);
        i += f;
    }
    out
}

pub fn query_indices(n0: usize, q: usize, transcript: &[u8]) -> Vec<usize> {
    let mut idxs: Vec<usize> = Vec::new();
    let mut seen: HashSet<usize> = HashSet::new();
    let mut counter: u32 = 0;
    while idxs.len() < q {
        let mut inp: Vec<u8> = transcript.to_vec();
        inp.extend_from_slice(&counter.to_be_bytes());
        let dg = h(&[&inp]);
        let mut i = 0usize;
        while i + 4 <= 64 && idxs.len() < q {
            let v = u32::from_be_bytes([dg[i], dg[i + 1], dg[i + 2], dg[i + 3]]) as usize % n0;
            if seen.insert(v) {
                idxs.push(v);
            }
            i += 4;
        }
        counter += 1;
    }
    idxs
}

pub fn decompose(n0: usize, final_size: usize, f: usize) -> Result<usize, String> {
    if f < 2 || f & (f - 1) != 0 {
        return Err("fold_factor must be a power of two >= 2".into());
    }
    if n0 & (n0 - 1) != 0 || final_size & (final_size - 1) != 0 || n0 <= final_size {
        return Err("domain sizes must be powers of two with n0 > final_size".into());
    }
    let mut x = n0 / final_size;
    let mut r = 0usize;
    while x > 1 {
        if x % f != 0 {
            return Err("n0/final_size must be a power of fold_factor".into());
        }
        x /= f;
        r += 1;
    }
    if x != 1 || r < 2 {
        return Err("domain does not decompose under fold_factor (r >= 2 required)".into());
    }
    Ok(r)
}

pub struct LevelQuery {
    pub values: Vec<ef::Elem>,
    pub path: Vec<(u8, [u8; crate::kun_digest::DIGEST_BYTES])>,
}

pub struct QueryProof {
    pub idx0: usize,
    pub group0: Vec<Vec<u64>>,
    pub path0: Vec<(u8, [u8; crate::kun_digest::DIGEST_BYTES])>,
    pub levels: Vec<LevelQuery>,
    pub chain_roots: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
    pub last_level: Vec<ef::Elem>,
    pub terminal_values: Vec<ef::Elem>,
}

pub struct BatchedProofLifted {
    pub trace_count: usize,
    pub n0: usize,
    pub final_size: usize,
    pub q: usize,
    pub fold_factor: usize,
    pub root0: [u8; crate::kun_digest::DIGEST_BYTES],
    pub rho: ef::Elem,
    pub round_roots: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
    pub final_values: Vec<ef::Elem>,
    pub queries: Vec<QueryProof>,
}

pub fn prove(traces: &[Vec<u64>], n0: usize, final_size: usize, q: usize,
             fold_factor: usize) -> Result<BatchedProofLifted, String> {
    if q < 1 {
        return Err("q must be >= 1".into());
    }
    if q > n0 {
        return Err("q must not exceed n0".into());
    }
    let t = traces.len();
    let f = fold_factor;
    if t == 0 {
        return Err("no traces".into());
    }
    let r = decompose(n0, final_size, f)?;
    for tr in traces {
        if tr.len() != n0 {
            return Err("trace length mismatch".into());
        }
        if tr.iter().any(|v| *v >= P) {
            return Err("element out of field".into());
        }
    }

    let leaves0: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = (0..n0)
        .map(|i| {
            let payload: Vec<u64> = (0..t).map(|ti| traces[ti][i]).collect();
            leaf0(&payload)
        })
        .collect();
    let stack0 = merkle_levels(leaves0);
    let root0 = stack0[stack0.len() - 1][0];
    let rho = draw_rho(&root0, None);

    let combined: Vec<ef::Elem> = (0..n0)
        .map(|i| {
            let payload: Vec<u64> = (0..t).map(|ti| traces[ti][i]).collect();
            combine(&rho, &payload)
        })
        .collect();
    let mut val_levels: Vec<Vec<ef::Elem>> = vec![combined];
    let mut roots: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = vec![root0];
    let mut stacks: Vec<Vec<Vec<[u8; crate::kun_digest::DIGEST_BYTES]>>> = vec![stack0.clone()];

    while val_levels.last().unwrap().len() > final_size {
        let k = roots.len() - 1;
        let alpha = draw_alpha(&roots[k], k as u32);
        let nxt = fold(val_levels.last().unwrap(), &alpha, f);
        let stk = merkle_levels(nxt.iter().map(leafk).collect());
        roots.push(stk[stk.len() - 1][0]);
        val_levels.push(nxt);
        stacks.push(stk);
    }
    let final_values = val_levels.last().unwrap().clone();

    let mut transcript: Vec<u8> = Vec::new();
    for rt in &roots {
        transcript.extend_from_slice(rt);
    }
    for v in &final_values {
        transcript.extend_from_slice(&encode_elem(v));
    }

    let mut queries: Vec<QueryProof> = Vec::new();
    for idx0 in query_indices(n0, q, &transcript) {
        let rho_q = draw_rho(&root0, Some(idx0 as u32));
        let combined_q: Vec<ef::Elem> = (0..n0)
            .map(|i| {
                let payload: Vec<u64> = (0..t).map(|ti| traces[ti][i]).collect();
                combine(&rho_q, &payload)
            })
            .collect();
        let mut chain_levels_q: Vec<Vec<ef::Elem>> = vec![combined_q];
        let mut chain_roots_q: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = vec![root0];
        let mut chain_stacks_q: Vec<Vec<Vec<[u8; crate::kun_digest::DIGEST_BYTES]>>> = vec![stack0.clone()];

        while chain_levels_q.last().unwrap().len() > final_size {
            let ck = chain_roots_q.len() - 1;
            let alpha_q = draw_alpha(&chain_roots_q[ck], ck as u32);
            let nxt_q = fold(chain_levels_q.last().unwrap(), &alpha_q, f);
            let stk_q = merkle_levels(nxt_q.iter().map(leafk).collect());
            chain_roots_q.push(stk_q[stk_q.len() - 1][0]);
            chain_levels_q.push(nxt_q);
            chain_stacks_q.push(stk_q);
        }

        let mut i = idx0;
        let base0 = (i / f) * f;
        let group0: Vec<Vec<u64>> = (0..f)
            .map(|j| (0..t).map(|ti| traces[ti][base0 + j]).collect())
            .collect();
        let path0 = range_path(&stacks[0], base0, f);

        let nlev = chain_levels_q.len();
        let mut lqs: Vec<LevelQuery> = Vec::new();
        if nlev >= 3 {
            for k in 1..(nlev - 2) {
                i /= f;
                let base_k = (i / f) * f;
                lqs.push(LevelQuery {
                    values: chain_levels_q[k][base_k..base_k + f].to_vec(),
                    path: range_path(&chain_stacks_q[k], base_k, f),
                });
            }
        }

        queries.push(QueryProof {
            idx0,
            group0,
            path0,
            levels: lqs,
            chain_roots: chain_roots_q[..r].to_vec(),
            last_level: chain_levels_q[nlev - 2].clone(),
            terminal_values: chain_levels_q[nlev - 1].clone(),
        });
    }

    Ok(BatchedProofLifted {
        trace_count: t,
        n0,
        final_size,
        q,
        fold_factor: f,
        root0,
        rho,
        round_roots: vec![roots[roots.len() - 1]],
        final_values,
        queries,
    })
}

pub fn verify(pr: &BatchedProofLifted) -> (bool, String) {
    let t = pr.trace_count;
    let f = pr.fold_factor;
    if f < 2 || f & (f - 1) != 0 {
        return (false, "fold_factor".into());
    }
    if pr.final_values.len() != pr.final_size {
        return (false, "final_size".into());
    }
    if !pr.final_values.iter().all(is_elem) {
        return (false, "final_range".into());
    }
    if pr.queries.len() != pr.q {
        return (false, "query_count".into());
    }
    let mut seen: HashSet<usize> = HashSet::new();
    for qp in &pr.queries {
        if !seen.insert(qp.idx0) {
            return (false, "idx_duplicate".into());
        }
    }
    let r = match decompose(pr.n0, pr.final_size, f) {
        Ok(v) => v,
        Err(_) => return (false, "domain_shape".into()),
    };
    if pr.round_roots.len() != 1 {
        return (false, "round_roots_len".into());
    }
    let final_root = pr.round_roots[pr.round_roots.len() - 1];
    if !is_elem(&pr.rho) {
        return (false, "rho".into());
    }
    if draw_rho(&pr.root0, None) != pr.rho {
        return (false, "rho".into());
    }
    let fin_leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = pr.final_values.iter().map(leafk).collect();
    if merkle_levels(fin_leaves).last().unwrap()[0] != final_root {
        return (false, "final_root".into());
    }
    for qp in &pr.queries {
        if qp.idx0 >= pr.n0 {
            return (false, "idx_range".into());
        }
        if qp.group0.len() != f || qp.group0.iter().any(|g| g.len() != t) {
            return (false, "group0_shape".into());
        }
        if qp.group0.iter().any(|g| g.iter().any(|v| *v >= P)) {
            return (false, "group0_range".into());
        }
        if qp.levels.len() + 2 != r {
            return (false, "levels_len".into());
        }
        if qp.last_level.len() != pr.final_size * f {
            return (false, "last_level_len".into());
        }
        if qp.terminal_values.len() != pr.final_size {
            return (false, "terminal_len".into());
        }
        if !qp.last_level.iter().all(is_elem) || !qp.terminal_values.iter().all(is_elem) {
            return (false, "tail_range".into());
        }
        let rho_q = draw_rho(&pr.root0, Some(qp.idx0 as u32));
        if qp.chain_roots.len() != r {
            return (false, "chain_roots_len".into());
        }
        if qp.chain_roots[0] != pr.root0 {
            return (false, "chain_roots_base".into());
        }
        let combined: Vec<ef::Elem> = (0..f).map(|j| combine(&rho_q, &qp.group0[j])).collect();
        let leaves0: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = (0..f).map(|j| leaf0(&qp.group0[j])).collect();
        if !verify_range(&leaves0, &qp.path0, &pr.root0) {
            return (false, "path0".into());
        }
        let ll: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = qp.last_level.iter().map(leafk).collect();
        if merkle_levels(ll).last().unwrap()[0] != qp.chain_roots[r - 1] {
            return (false, "last_level_root".into());
        }
        let alpha_last = draw_alpha(&qp.chain_roots[r - 1], (r - 1) as u32);
        if fold(&qp.last_level, &alpha_last, f) != qp.terminal_values {
            return (false, "fold_full_tail".into());
        }
        let mut i = qp.idx0;
        for k in 0..(r - 1) {
            let vals: Vec<ef::Elem> = if k == 0 {
                combined.clone()
            } else {
                let lq = &qp.levels[k - 1];
                if lq.values.len() != f {
                    return (false, format!("level_len{}", k));
                }
                if !lq.values.iter().all(is_elem) {
                    return (false, format!("level_range{}", k));
                }
                let lv: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = lq.values.iter().map(leafk).collect();
                if !verify_range(&lv, &lq.path, &qp.chain_roots[k]) {
                    return (false, format!("path{}", k));
                }
                lq.values.clone()
            };
            let alpha_qk = draw_alpha(&qp.chain_roots[k], k as u32);
            let mut expected = ef::ZERO;
            let mut apow = ef::ONE;
            for v in &vals {
                expected = ef::add(&expected, &ef::mul(&apow, v));
                apow = ef::mul(&apow, &alpha_qk);
            }
            i /= f;
            if k + 1 < r - 1 {
                if expected != qp.levels[k].values[i % f] {
                    return (false, format!("fold{}", k));
                }
            } else if expected != qp.last_level[i] {
                return (false, "fold_last".into());
            }
        }
    }
    (true, "ok".into())
}

pub fn fingerprint(pr: &BatchedProofLifted) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut d: Vec<u8> = Vec::new();
    d.extend_from_slice(&pr.root0);
    d.extend_from_slice(&encode_elem(&pr.rho));
    for rt in &pr.round_roots {
        d.extend_from_slice(rt);
    }
    for v in &pr.final_values {
        d.extend_from_slice(&encode_elem(v));
    }
    for qp in &pr.queries {
        d.extend_from_slice(&(qp.idx0 as u32).to_be_bytes());
        for g in &qp.group0 {
            for v in g {
                d.extend_from_slice(&(*v as u32).to_be_bytes());
            }
        }
        for lq in &qp.levels {
            for e in &lq.values {
                d.extend_from_slice(&encode_elem(e));
            }
        }
        for e in &qp.last_level {
            d.extend_from_slice(&encode_elem(e));
        }
        for e in &qp.terminal_values {
            d.extend_from_slice(&encode_elem(e));
        }
    }
    hash_digest(&d, HASH_DOMAIN)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn traces(n0: usize, t: usize) -> Vec<Vec<u64>> {
        (0..t)
            .map(|ti| {
                (0..n0)
                    .map(|i| (((ti as u64) + 1) * ((i as u64) * (i as u64) % 97)) % P)
                    .collect()
            })
            .collect()
    }

    fn build() -> BatchedProofLifted {
        prove(&traces(64, 2), 64, 8, 2, 2).expect("prove")
    }

    #[test]
    fn prove_then_verify_roundtrip() {
        let ok = verify(&build());
        assert_eq!(ok, (true, "ok".to_string()));
    }

    #[test]
    fn projected_terminal_value_is_rejected() {
        let mut p = build();
        let v = p.queries[0].terminal_values[0];
        p.queries[0].terminal_values[0] = embed(v[0]);
        let ok = verify(&p);
        assert_eq!(ok, (false, "fold_full_tail".to_string()));
    }

    #[test]
    fn projected_rho_is_rejected() {
        let mut p = build();
        let v = p.rho;
        p.rho = embed(v[0]);
        let ok = verify(&p);
        assert_eq!(ok, (false, "rho".to_string()));
    }

    #[test]
    fn tampered_group0_value_is_rejected() {
        let mut p = build();
        p.queries[0].group0[0][0] = (p.queries[0].group0[0][0] + 1) % P;
        let ok = verify(&p);
        assert!(!ok.0, "tampered group0 must not verify");
    }

    #[test]
    fn decompose_rejects_bad_shapes() {
        assert!(decompose(64, 8, 3).is_err());
        assert!(decompose(8, 8, 2).is_err());
        assert!(decompose(64, 32, 2).is_err());
        assert!(
            decompose(64, 2, 2).is_ok(),
            "64/2 = 32 = 2^5 -> r = 5 is VALID"
        );
    }
}


// --- KUN-FL L4: wire v5 for the LIFTED v4 proof (element-valued) ---
// Mirror of Python batched_v4_lifted.serialize_v5. The u32 / vals / path
// encodings are the SAME functions the base-field v4 wire uses
// (crate::batched_v4::{w_u32, w_vals, w_path}); only rho and every
// folded/terminal value change from a u32 to a full 136-byte F_{FP^34} element.
pub const MAGIC_V5: &[u8] = b"KUN-BATCH-V5\0";

fn w_elems(out: &mut Vec<u8>, vs: &[ef::Elem]) {
    crate::batched_v4::w_u32(out, vs.len() as u32);
    for v in vs.iter() {
        out.extend_from_slice(&encode_elem(v));
    }
}

pub fn serialize_v5(pr: &BatchedProofLifted) -> Vec<u8> {
    use crate::batched_v4::{w_path, w_u32, w_vals};
    let mut out: Vec<u8> = Vec::new();
    out.extend_from_slice(MAGIC_V5);
    w_u32(&mut out, pr.trace_count as u32);
    w_u32(&mut out, pr.n0 as u32);
    w_u32(&mut out, pr.final_size as u32);
    w_u32(&mut out, pr.q as u32);
    w_u32(&mut out, pr.fold_factor as u32);
    out.extend_from_slice(&pr.root0);
    out.extend_from_slice(&encode_elem(&pr.rho));
    w_u32(&mut out, pr.round_roots.len() as u32);
    for r in pr.round_roots.iter() {
        out.extend_from_slice(r);
    }
    w_elems(&mut out, &pr.final_values);
    w_u32(&mut out, pr.queries.len() as u32);
    for qp in pr.queries.iter() {
        w_u32(&mut out, qp.idx0 as u32);
        w_u32(&mut out, qp.group0.len() as u32);
        for g in qp.group0.iter() {
            w_vals(&mut out, g);
        }
        let p0: Vec<(u8, Vec<u8>)> = qp.path0.iter().map(|(s, h)| (*s, h.to_vec())).collect();
        w_path(&mut out, &p0);
        w_u32(&mut out, qp.levels.len() as u32);
        for lq in qp.levels.iter() {
            w_elems(&mut out, &lq.values);
            let lp: Vec<(u8, Vec<u8>)> = lq.path.iter().map(|(s, h)| (*s, h.to_vec())).collect();
            w_path(&mut out, &lp);
        }
        w_u32(&mut out, qp.chain_roots.len() as u32);
        for cr in qp.chain_roots.iter() {
            out.extend_from_slice(cr);
        }
        w_elems(&mut out, &qp.last_level);
        w_elems(&mut out, &qp.terminal_values);
    }
    out
}

#[cfg(test)]
mod wire_v5_tests {
    use super::*;

    fn _t() -> Vec<Vec<u64>> {
        (0..2u64)
            .map(|t| (0..16u64).map(|i| ((t + 1) * (i * i % 97)) % P).collect())
            .collect()
    }

    #[test]
    fn wire_v5_magic_determinism_and_rho_element() {
        let prf = prove(&_t(), 16, 4, 2, 2).expect("prove");
        let a = serialize_v5(&prf);
        let b = serialize_v5(&prf);
        assert_eq!(a, b, "serialize_v5 must be deterministic");
        assert_eq!(&a[..12], b"KUN-BATCH-V5");
        assert_eq!(a[12], 0u8, "MAGIC_V5 is NUL terminated");
        let base = 13 + 20 + crate::kun_digest::DIGEST_BYTES;
        assert_eq!(&a[base..base + 136], &encode_elem(&prf.rho)[..],
                   "rho must travel as a full 136-byte element");
        assert!(a.len() > base + 136);
    }

    #[test]
    fn wire_v5_is_dominated_by_element_payload() {
        let prf = prove(&_t(), 16, 4, 2, 2).expect("prove");
        let wire = serialize_v5(&prf);
        let (ok, why) = verify(&prf);
        assert!(ok, "{}", why);
        assert!(wire.len() > 136 * prf.final_values.len(),
                "element payload must dominate the wire");
    }
}
