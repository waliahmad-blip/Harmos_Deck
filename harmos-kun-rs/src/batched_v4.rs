//! batched_v4 -- the 512-bit QUANTUM batched FRI path in Rust.
//! Mirror of harmos-backend/src/harmos/lib/kun/batched_v4.py.
//! Field: ext_field34 over FP. Draws: challenge_sites_ext34. Digest: HARMOS-W1536.

use crate::challenge_sites_ext34 as cs;
use crate::ext_field34 as ef;
use crate::wide_digest1536::hash1536;
use std::collections::HashSet;

pub const P: u64 = 3221225473;
const HASH_DOMAIN: &[u8] = b"kun/batch/v4";
const TAG_LEAF0: &[u8] = b"kun/batch/v4/leaf0";
const TAG_LEAFK: &[u8] = b"kun/batch/v4/leafk";
const SIDE_L: u8 = 0;
const SIDE_R: u8 = 1;
const SIDE_P: u8 = 2;

fn h(parts: &[&[u8]]) -> Vec<u8> {
    let mut data: Vec<u8> = Vec::new();
    for p in parts {
        data.extend_from_slice(p);
    }
    hash1536(&data, HASH_DOMAIN).to_vec()
}

fn leaf0(payload: &[u64]) -> Vec<u8> {
    let mut buf: Vec<u8> = Vec::with_capacity(payload.len() * 4);
    for v in payload {
        buf.extend_from_slice(&((*v as u32).to_le_bytes()));
    }
    h(&[TAG_LEAF0, &buf])
}

fn leafk(v: u64) -> Vec<u8> {
    h(&[TAG_LEAFK, &((v as u32).to_le_bytes())])
}

pub fn merkle_levels(leaves: &[Vec<u8>]) -> Vec<Vec<Vec<u8>>> {
    let mut levels = vec![leaves.to_vec()];
    while levels.last().unwrap().len() > 1 {
        let cur = levels.last().unwrap().clone();
        let mut nxt: Vec<Vec<u8>> = Vec::new();
        let mut i = 0usize;
        while i + 1 < cur.len() {
            nxt.push(h(&[&cur[i], &cur[i + 1]]));
            i += 2;
        }
        if cur.len() % 2 == 1 {
            nxt.push(cur[cur.len() - 1].clone());
        }
        levels.push(nxt);
    }
    levels
}

fn range_path(stack: &[Vec<Vec<u8>>], base: usize, span: usize) -> Vec<(u8, Vec<u8>)> {
    let level = (usize::BITS - span.leading_zeros() - 1) as usize;
    let mut pos = base >> level;
    let mut entries: Vec<(u8, Vec<u8>)> = Vec::new();
    for cur in stack[level..].iter() {
        if cur.len() == 1 {
            break;
        }
        if pos % 2 == 0 {
            if pos + 1 < cur.len() {
                entries.push((SIDE_R, cur[pos + 1].clone()));
            } else {
                entries.push((SIDE_P, cur[pos].clone()));
            }
        } else {
            entries.push((SIDE_L, cur[pos - 1].clone()));
        }
        pos >>= 1;
    }
    entries
}

fn verify_range(subtree: &[Vec<u8>], entries: &[(u8, Vec<u8>)], root: &[u8]) -> bool {
    let mut cur: Vec<Vec<u8>> = subtree.to_vec();
    while cur.len() > 1 {
        let mut nxt: Vec<Vec<u8>> = Vec::new();
        let mut i = 0usize;
        while i + 1 < cur.len() {
            nxt.push(h(&[&cur[i], &cur[i + 1]]));
            i += 2;
        }
        if cur.len() % 2 == 1 {
            nxt.push(cur[cur.len() - 1].clone());
        }
        cur = nxt;
    }
    let mut node = cur[0].clone();
    for (side, sib) in entries {
        match *side {
            SIDE_L => node = h(&[sib, &node]),
            SIDE_R => node = h(&[&node, sib]),
            SIDE_P => {}
            _ => return false,
        }
    }
    node == root
}

fn embed(v: u64) -> ef::Elem {
    let mut e = ef::ZERO;
    e[0] = v % P;
    e
}

fn fold(vals: &[u64], alpha: &ef::Elem, f: usize) -> Vec<u64> {
    let mut out: Vec<u64> = Vec::new();
    let mut i = 0usize;
    while i < vals.len() {
        let mut acc = ef::ZERO;
        let mut apow = ef::ONE;
        for j in 0..f {
            acc = ef::add(&acc, &ef::mul(&apow, &embed(vals[i + j])));
            apow = ef::mul(&apow, alpha);
        }
        out.push(acc[0]);
        i += f;
    }
    out
}

fn combine_ext(rho: &ef::Elem, payload: &[u64]) -> u64 {
    let mut acc = ef::ZERO;
    let mut rpow = ef::ONE;
    for v in payload {
        acc = ef::add(&acc, &ef::mul(&rpow, &embed(*v)));
        rpow = ef::mul(&rpow, rho);
    }
    acc[0]
}

fn query_indices(n0: usize, q: usize, transcript: &[u8]) -> Vec<usize> {
    let mut idxs: Vec<usize> = Vec::new();
    let mut seen: HashSet<usize> = HashSet::new();
    let mut counter: u32 = 0;
    while idxs.len() < q {
        let cb = counter.to_le_bytes();
        let dg = h(&[transcript, &cb]);
        let mut i = 0usize;
        while i < 64 {
            let v = u32::from_be_bytes([dg[i], dg[i + 1], dg[i + 2], dg[i + 3]]) as usize % n0;
            if seen.insert(v) {
                idxs.push(v);
                if idxs.len() == q {
                    break;
                }
            }
            i += 4;
        }
        counter += 1;
    }
    idxs
}

pub fn decompose(n0: usize, final_size: usize, f: usize) -> usize {
    let mut x = n0 / final_size;
    let mut r = 0usize;
    while x > 1 {
        x /= f;
        r += 1;
    }
    r
}

#[derive(Clone)]
pub struct LevelQuery {
    pub values: Vec<u64>,
    pub path: Vec<(u8, Vec<u8>)>,
}

#[derive(Clone)]
pub struct QueryProof {
    pub idx0: usize,
    pub group0: Vec<Vec<u64>>,
    pub path0: Vec<(u8, Vec<u8>)>,
    pub levels: Vec<LevelQuery>,
    pub chain_roots: Vec<Vec<u8>>,
    pub last_level: Vec<u64>,
    pub terminal_values: Vec<u64>,
}

#[derive(Clone)]
pub struct BatchedProofV4 {
    pub trace_count: usize,
    pub n0: usize,
    pub final_size: usize,
    pub q: usize,
    pub fold_factor: usize,
    pub root0: Vec<u8>,
    pub rho: u64,
    pub round_roots: Vec<Vec<u8>>,
    pub final_values: Vec<u64>,
    pub queries: Vec<QueryProof>,
}

pub fn batched_prove_v4(traces: &[Vec<u64>], n0: usize, final_size: usize,
                        q: usize, fold_factor: usize) -> BatchedProofV4 {
    let t_count = traces.len();
    let f = fold_factor;
    let r = decompose(n0, final_size, f);
    let leaves0: Vec<Vec<u8>> = (0..n0).map(|i| {
        let payload: Vec<u64> = (0..t_count).map(|t| traces[t][i]).collect();
        leaf0(&payload)
    }).collect();
    let stack0 = merkle_levels(&leaves0);
    let root0 = stack0.last().unwrap()[0].clone();
    let rho = cs::rho_base_ext34(&root0);
    let combined: Vec<u64> = (0..n0).map(|i| {
        let payload: Vec<u64> = (0..t_count).map(|t| traces[t][i]).collect();
        combine_ext(&rho, &payload)
    }).collect();
    let mut val_levels: Vec<Vec<u64>> = vec![combined];
    let mut roots: Vec<Vec<u8>> = vec![root0.clone()];
    let mut stacks: Vec<Vec<Vec<Vec<u8>>>> = vec![stack0.clone()];
    while val_levels.last().unwrap().len() > final_size {
        let k = (roots.len() - 1) as u32;
        let alpha = cs::alpha_ext34(&roots[roots.len() - 1], k);
        let nxt = fold(val_levels.last().unwrap(), &alpha, f);
        let stk = merkle_levels(&nxt.iter().map(|v| leafk(*v)).collect::<Vec<_>>());
        roots.push(stk.last().unwrap()[0].clone());
        val_levels.push(nxt);
        stacks.push(stk);
    }
    let final_values = val_levels.last().unwrap().clone();
    let mut transcript: Vec<u8> = Vec::new();
    for rt in roots.iter() {
        transcript.extend_from_slice(rt);
    }
    for v in final_values.iter() {
        transcript.extend_from_slice(&(*v as u32).to_le_bytes());
    }
    let mut queries: Vec<QueryProof> = Vec::new();
    for idx0 in query_indices(n0, q, &transcript) {
        let rho_q = cs::rho_q_ext34(&root0, idx0 as u32);
        let combined_q: Vec<u64> = (0..n0).map(|i| {
            let payload: Vec<u64> = (0..t_count).map(|t| traces[t][i]).collect();
            combine_ext(&rho_q, &payload)
        }).collect();
        let mut chain_levels: Vec<Vec<u64>> = vec![combined_q];
        let mut chain_roots: Vec<Vec<u8>> = vec![root0.clone()];
        let mut chain_stacks: Vec<Vec<Vec<Vec<u8>>>> = vec![stack0.clone()];
        while chain_levels.last().unwrap().len() > final_size {
            let ck = (chain_roots.len() - 1) as u32;
            let alpha_q = cs::alpha_ext34(&chain_roots[chain_roots.len() - 1], ck);
            let nxt_q = fold(chain_levels.last().unwrap(), &alpha_q, f);
            let stk_q = merkle_levels(&nxt_q.iter().map(|v| leafk(*v)).collect::<Vec<_>>());
            chain_roots.push(stk_q.last().unwrap()[0].clone());
            chain_levels.push(nxt_q);
            chain_stacks.push(stk_q);
        }
        let mut i = idx0;
        let base0 = (i / f) * f;
        let group0: Vec<Vec<u64>> = (0..f).map(|j| {
            (0..t_count).map(|t| traces[t][base0 + j]).collect()
        }).collect();
        let path0 = range_path(&stacks[0], base0, f);
        let mut lqs: Vec<LevelQuery> = Vec::new();
        for k in 1..(chain_levels.len() - 2) {
            i /= f;
            let base_k = (i / f) * f;
            lqs.push(LevelQuery {
                values: chain_levels[k][base_k..base_k + f].to_vec(),
                path: range_path(&chain_stacks[k], base_k, f),
            });
        }
        queries.push(QueryProof {
            idx0,
            group0,
            path0,
            levels: lqs,
            chain_roots: chain_roots[..r].to_vec(),
            last_level: chain_levels[chain_levels.len() - 2].clone(),
            terminal_values: chain_levels[chain_levels.len() - 1].clone(),
        });
    }
    BatchedProofV4 {
        trace_count: t_count,
        n0,
        final_size,
        q,
        fold_factor: f,
        root0,
        rho: rho[0],
        round_roots: vec![roots.last().unwrap().clone()],
        final_values,
        queries,
    }
}

pub fn batched_verify_v4(pr: &BatchedProofV4) -> (bool, String) {
    let t_count = pr.trace_count;
    let f = pr.fold_factor;
    if pr.final_values.len() != pr.final_size {
        return (false, "final_size".to_string());
    }
    if pr.queries.len() != pr.q {
        return (false, "query_count".to_string());
    }
    let mut seen: HashSet<usize> = HashSet::new();
    for qp in pr.queries.iter() {
        if !seen.insert(qp.idx0) {
            return (false, "idx_duplicate".to_string());
        }
    }
    let r = decompose(pr.n0, pr.final_size, f);
    let rho_ext = cs::rho_base_ext34(&pr.root0);
    if rho_ext[0] != pr.rho {
        return (false, "rho".to_string());
    }
    let final_root = &pr.round_roots[pr.round_roots.len() - 1];
    let fin_stack = merkle_levels(&pr.final_values.iter().map(|v| leafk(*v)).collect::<Vec<_>>());
    if &fin_stack.last().unwrap()[0] != final_root {
        return (false, "final_root".to_string());
    }
    for qp in pr.queries.iter() {
        if qp.levels.len() + 2 != r {
            return (false, "levels_len".to_string());
        }
        if qp.last_level.len() != pr.final_size * f {
            return (false, "last_level_len".to_string());
        }
        if qp.terminal_values.len() != pr.final_size {
            return (false, "terminal_len".to_string());
        }
        let rho_q = cs::rho_q_ext34(&pr.root0, qp.idx0 as u32);
        if qp.chain_roots.len() != r {
            return (false, "chain_roots_len".to_string());
        }
        if qp.chain_roots[0] != pr.root0 {
            return (false, "chain_roots_base".to_string());
        }
        let combined: Vec<u64> = (0..f).map(|j| combine_ext(&rho_q, &qp.group0[j])).collect();
        let leaves0: Vec<Vec<u8>> = (0..f).map(|j| leaf0(&qp.group0[j])).collect();
        if !verify_range(&leaves0, &qp.path0, &pr.root0) {
            return (false, "path0".to_string());
        }
        let ll_stack = merkle_levels(&qp.last_level.iter().map(|v| leafk(*v)).collect::<Vec<_>>());
        if ll_stack.last().unwrap()[0] != qp.chain_roots[r - 1] {
            return (false, "last_level_root".to_string());
        }
        let alpha_last = cs::alpha_ext34(&qp.chain_roots[r - 1], (r - 1) as u32);
        if fold(&qp.last_level, &alpha_last, f) != qp.terminal_values {
            return (false, "fold_full_tail".to_string());
        }
        let mut i = qp.idx0;
        for k in 0..(r - 1) {
            let vals: Vec<u64> = if k == 0 {
                combined.clone()
            } else {
                let lq = &qp.levels[k - 1];
                let lk: Vec<Vec<u8>> = lq.values.iter().map(|v| leafk(*v)).collect();
                if !verify_range(&lk, &lq.path, &qp.chain_roots[k]) {
                    return (false, format!("path{}", k));
                }
                lq.values.clone()
            };
            let alpha_qk = cs::alpha_ext34(&qp.chain_roots[k], k as u32);
            let mut expected = ef::ZERO;
            let mut apow = ef::ONE;
            for v in vals.iter() {
                expected = ef::add(&expected, &ef::mul(&apow, &embed(*v)));
                apow = ef::mul(&apow, &alpha_qk);
            }
            let e0 = expected[0];
            i /= f;
            if k + 1 < r - 1 {
                if e0 != qp.levels[k].values[i % f] {
                    return (false, format!("fold{}", k));
                }
            } else if e0 != qp.last_level[i] {
                return (false, "fold_last".to_string());
            }
        }
    }
    let _ = t_count;
    (true, "ok".to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    const KAT_ROOT0_HEX: &str = "650a3f6843c439bc88a6469704c31a01d161dd650ca6a89f0410bfbb63952ea1a7f1a9e1b3e81a5a282025e542d61c97f72e2d4859bf995e1c0cd9bb641b3b5e72065b81b72dc3cb7df2a60707dd69f02bd6b97291d6582c67ff4dea457677bd1793f8b6f37347952fc71b17be0e34fb9ef3dcf7fee3d4c6b2cf6a53def14549954f3bbbe2888bad4ac02fa7af2acb439d10040be49c5c346b97e9c68b61cf1f2e18d9ac6ea8b783bd5c67852e7880edfb01ec5e80ebc4ab10d02b224002b6de";

    fn hex_to_bytes(s: &str) -> Vec<u8> {
        let mut out = Vec::with_capacity(s.len() / 2);
        let b = s.as_bytes();
        let mut i = 0usize;
        while i + 1 < b.len() {
            let hi = (b[i] as char).to_digit(16).unwrap() as u8;
            let lo = (b[i + 1] as char).to_digit(16).unwrap() as u8;
            out.push((hi << 4) | lo);
            i += 2;
        }
        out
    }

    fn traces() -> Vec<Vec<u64>> {
        (0..2u64).map(|t| (0..64u64).map(|i| {
            ((t + 1) * ((i * i) % 97)) % P
        }).collect()).collect()
    }

    #[test]
    fn root0_matches_the_python_record() {
        let pr = batched_prove_v4(&traces(), 64, 8, 2, 2);
        assert_eq!(hex_to_bytes(KAT_ROOT0_HEX), pr.root0);
    }

    #[test]
    fn roundtrip_verifies() {
        let pr = batched_prove_v4(&traces(), 64, 8, 2, 2);
        let (ok, why) = batched_verify_v4(&pr);
        assert!(ok, "{}", why);
        assert_eq!(why, "ok");
        assert_eq!(pr.root0.len(), 192);
    }

    #[test]
    fn tail_tamper_is_rejected() {
        let pr = batched_prove_v4(&traces(), 64, 8, 2, 2);
        let mut bad = pr.clone();
        let v = bad.queries[0].terminal_values[0];
        bad.queries[0].terminal_values[0] = (v + 1) % P;
        let (ok, why) = batched_verify_v4(&bad);
        assert!(!ok);
        assert_eq!(why, "fold_full_tail");
        let mut bad2 = pr.clone();
        let v2 = bad2.queries[0].last_level[0];
        bad2.queries[0].last_level[0] = (v2 + 1) % P;
        let (ok2, why2) = batched_verify_v4(&bad2);
        assert!(!ok2);
        assert_eq!(why2, "last_level_root");
    }
}
