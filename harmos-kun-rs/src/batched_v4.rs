//! batched_v4 -- the 512-bit QUANTUM batched FRI path in Rust.
//! Mirror of harmos-backend/src/harmos/lib/kun/batched_v4.py.
//! Field: ext_field34 over FP. Draws: challenge_sites_ext34. Digest: HARMOS-W1536.

use crate::challenge_sites_ext34 as cs;
use crate::ext_field34 as ef;
use crate::kun_digest::hash_digest;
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
    hash_digest(&data, HASH_DOMAIN).to_vec()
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

    const KAT_ROOT0_HEX: &str = "9e1f3abcd9b0d19c3fb58246dce3c4881d9648697d5aadbc750768fb1693f3f5c53bbfbaa5e0edf8cb1216c2002ba7877539167525773724dd5d567428799ccf0767e41d5bd8efeed46bc97677c6299b6772b75a3ee1b8365815c4a50f83f37da6ba144b1ccf6a3d8813df90e4245ce0b6621a68ec7662502735d4662441b9df98063572858a2804f75a58263935ef3e475ad5625a6b171212ce29951b6fecec36c4fa38600eefec6373e289492776a3d2e854d73c41bfe278285b36740b5885d678300a89dd622898664128ecd8d0d94e1752ae8fe189d089d816a812ba068b5db62c6bfa9ce1102b3d7ea09e35d8163dd8612247befc337902ea7454ce3fe7";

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
        assert_eq!(pr.root0.len(), crate::kun_digest::DIGEST_BYTES);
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


// --- wire format v4 (S51) -------------------------------------------------
pub const MAGIC_V4: &[u8] = b"KUN-BATCH-V4\0";

pub fn w_u32(out: &mut Vec<u8>, v: u32) {
    out.extend_from_slice(&v.to_be_bytes());
}

pub fn w_vals(out: &mut Vec<u8>, vs: &[u64]) {
    w_u32(out, vs.len() as u32);
    for v in vs {
        w_u32(out, *v as u32);
    }
}

pub fn w_path(out: &mut Vec<u8>, entries: &[(u8, Vec<u8>)]) {
    w_u32(out, entries.len() as u32);
    for (side, sib) in entries {
        out.push(*side);
        out.extend_from_slice(sib);
    }
}

pub fn serialize_v4(pr: &BatchedProofV4) -> Vec<u8> {
    let mut out: Vec<u8> = Vec::new();
    out.extend_from_slice(MAGIC_V4);
    w_u32(&mut out, pr.trace_count as u32);
    w_u32(&mut out, pr.n0 as u32);
    w_u32(&mut out, pr.final_size as u32);
    w_u32(&mut out, pr.q as u32);
    w_u32(&mut out, pr.fold_factor as u32);
    out.extend_from_slice(&pr.root0);
    w_u32(&mut out, pr.rho as u32);
    w_u32(&mut out, pr.round_roots.len() as u32);
    for r in pr.round_roots.iter() {
        out.extend_from_slice(r);
    }
    w_vals(&mut out, &pr.final_values);
    w_u32(&mut out, pr.queries.len() as u32);
    for qp in pr.queries.iter() {
        w_u32(&mut out, qp.idx0 as u32);
        w_u32(&mut out, qp.group0.len() as u32);
        for g in qp.group0.iter() {
            w_vals(&mut out, g);
        }
        w_path(&mut out, &qp.path0);
        w_u32(&mut out, qp.levels.len() as u32);
        for lq in qp.levels.iter() {
            w_vals(&mut out, &lq.values);
            w_path(&mut out, &lq.path);
        }
        w_u32(&mut out, qp.chain_roots.len() as u32);
        for cr in qp.chain_roots.iter() {
            out.extend_from_slice(cr);
        }
        w_vals(&mut out, &qp.last_level);
        w_vals(&mut out, &qp.terminal_values);
    }
    out
}

#[cfg(test)]
mod wire_tests {
    use super::*;

    const KAT_HEX: &str = "4b554e2d42415443482d56340000000002000000400000000800000002000000029e1f3abcd9b0d19c3fb58246dce3c4881d9648697d5aadbc750768fb1693f3f5c53bbfbaa5e0edf8cb1216c2002ba7877539167525773724dd5d567428799ccf0767e41d5bd8efeed46bc97677c6299b6772b75a3ee1b8365815c4a50f83f37da6ba144b1ccf6a3d8813df90e4245ce0b6621a68ec7662502735d4662441b9df98063572858a2804f75a58263935ef3e475ad5625a6b171212ce29951b6fecec36c4fa38600eefec6373e289492776a3d2e854d73c41bfe278285b36740b5885d678300a89dd622898664128ecd8d0d94e1752ae8fe189d089d816a812ba068b5db62c6bfa9ce1102b3d7ea09e35d8163dd8612247befc337902ea7454ce3fe75cbfcb9b00000001b2d887940ca4cc89d8546c4f5b3600ac9f09914b96c6ab0489dcea4dea2c47e396b04a49b8388465267d19577dd897a9107030032cffe9fa4eb79b7c9d73be7bbde6cfaaa941bef67cca512c3c3404aab99d4825e05d60d58d342c7aa89a7b2a5e5c823df6c57c71b0ebe4aa03c2aa08b73f98c546aa601b20a4bc14262bacf7d032c7dc9d3ab2214faeadfd5373cce7c4f7d9f3ebb3fd75f729dbd28550c4bc9a151a67f804d4da076a2ba696662946fe499e8eebb8c2ae6204d1e9f33990de1fafb6f5f54a21f2a27a20561545187facf81e53ad43d35602ff4670bda132feee6cb27f8474a5400fdde7853e2640dba86e2b182d6e11c5fc5da11ea583e6890000000879b35c521441b10b2ddb245fab0925f6933a590197e020721661e090adf636800000000200000022000000020000000200000059000000b2000000020000003d0000007a0000000500fa13903a7e649edd41a764d7dcef87665cd65cebac01dfeb1c2519099f39c059c0d6166923841629a5d0d5ae13d520d3b86b1c8c5288d3dd199f56388dd017b552c1045bb1577fa90d9b5dade62b77c20becff155ba19c72f6c9744706859c7a0d64ec08092bc8d21d27428e5ebacd84ae7e1aa006f802b7e1dbc19876cfeeb7d18208937ec88a767a86c423b4ac815a9c9bbf1032b909d60fe3d774c6136fc9a10bdc72bb429a2a5b24c776847167a6ea118114a4ba7cd61aaccd4089a4d64598a3d856b3adb3139af0fc8b8965c7bae7b07ab222756419a2e0e531739742e54f97ca6750eafbbca45c07bcf38fba6a24428dd3b48fed22762c2ee5203f69fb011dc053b751ed94fde6dfc47203721c76936faf51654b5fc75b243e4ae0da3e0a8cf997330c5724bee55742bbd296ae297a73ebc79374af520da772afa8393cda3c5728215539ccab0a3972b62f32d232394230aaf24ad24ae3cfe9ec9cb891b83f9e6abf68b8f01d69720d6713985deabfa69d1a6b37bfe8a0b9684e246dbe0f2c48c9b0b2170813319c014e423011ab17060d77e4ecd2c5ec1b6bdf26e7791ccb8ef0e421e7f0e1dd3766028d61070965c53823551c167eb45f46b2d33b9ec7102ec52f92aef3cf5c65d90e8742fea12e0f08197112144119c9cfe12b59c1b7ecacc450c473b0f0f362ef30469890e3d37f297096e22e0c527b6b0dd05e857401db7acf371febc3ed1e54a673125a76f341ebb61ab4efa4ebefbaf464b2d903937c8bd2da2aeca65e07bf4f3bdd79f3fc808ecc073fda6ac0d09ad3e03c5a06d318774b5c97f0e2efc13f8868e75dfa4b80d1ff6e77c85d275dc14a32df0b688213bad5cab0efd16fd9865a5947299a51551e622d3f3983ed238a0a936d643f3a3b10fce085e626573fee3577abdb2d17d840bd4ee292cb3f21399d94f88637582753f142974360953c0c8185d7192475f0d268e852e7d1708b1df1f94681ac76d67e34e018736afbc99b9d948bacedee8d970d2c8ca25f0f2cf684fffcbda7fe8001bff9ff61b292997cc5f2e028ad2ef2052848dfb295572b639a1c2d121b78013ff7319c46cd7c568a0d6e7f7b57197101a89d52dd6a2b9937a066f784c5ba76ff15c5d6f8b36f7e0c81ec6a30472e1a6cb8f806a6acbfd0bb2cd72bc381e613363766586380fc41a3018e044602de83a5d958307fc32bf7807d78ac385e74c662aff64c502e717e0226cf2bb82bdfc9229ab8c4c7f9ec4e0d7d124e4a22618919fe667a76a9aea68162db85045c02a8a1c015f234cbf8b5b3bd4cbcfba1cdf5dde2f021978bfd01431adab43cbb8a1770ca19969799bb0c9ebe8ef7723bd31b650d4a9f3388b453a1df3bc90a9ca9fe51a7d889c54c7146984cd86fb0772ed856c906e305be8c2b509846584070b690dd600c73067adb562ef158c7daeb81fc0006b66b99031c1d5edc8f096c4605a3923394029dd2ef074a0f9963746a9966265cc39084bceac552b42618c14c136330f888d5c0d8e55e08644fbf7d8eaf9624bed55653dedf97a3046013ddf9c59d15242d1e7665bb37e9b4b4838cdbeda97ad160dee82c8235a6057c1c7cfca228be8d6da5514b73ecab320bcad01b8985ab4248bab115121e505028226396dcabd0a1e29c79462a714349b1ead6c97bf9a73431a9b7a9fbf02403e544a5b951b0a2d10259e28985627bf7fc68f12564bf152f0c30f6f6e0a0686c4deffea3f40393cb024a0c4a1b6ba24db8b3cf7891ab57256adba3bfa561b3ef96c403f661f56f755f09c2bb3f320f96f208eb91d50ec500000001000000020e488477bde8431f000000040187484c22b7c908d2c617700b12bf42eabd08e03c5e8166d8c4108144d2c8547a42c1b4d92aef7d55ac1e7d2532e140332714970bd4f58973b78bf6910cf71b3d61788afa289ddcf08c926fa6a656b45d29723182023b7288c2a95e9b7ebf962ccafeb71d1ac1c3de0767ca5124a0e2af1c85693956c58e23fc9cd4f2c0e99cee45673391f0d431d7602ef7bca6872a21eb61859e4e839b8af469f87fd2ce7eac0e840bc7bdfbb8f13701bdfa1f54d25a227f1a710adc5dd017c1138ebcfea0804ac334acbdca5d87839666a33e4a368a0db8ebf4d30a1f4db76c8b62d7d0d524744ae6fb64fd1774c44460d12ab7bc217ab3c4b614ffdd6feba1668bde8773f9018efb08d0167f7d866ccb78cfa1e0bce76191870e5fd539fba60b3b1b8cff263456e28e956b326dcc57cea14bd9901ae1622523ea5ce6eab081d1516915f256ff3647b6788893c8ec31a6e05c7c0200e0fc39d77f17d5bd7c076fea999916aebde282e2e6a58706475eb2dec6f0ede3d603e267f12550bf2a2c0b283a653535a46a096e0cb606d663db9057621fca28c94f66760564b8fb7be36f39bcc35b307375fd4203a3f63920de863ad67d3837554f5e699bf5ad1a8aa6de94e14bd781ed13e64fa5e73b392dfbbc360d8a3519749ac16872919e7601a823a978286407935e2a96c98458b17a77e0d66b7bd94037721b829ae807fbdc91577583aca9daf101537dfb55323fa4ad068ad399ef24626b5aae03e4ab1ac216975571b3539828cd7c096ff7d8eb2572ee0d83cc711e815fe66fe8fc1b5d96fd773e54305f6b736075c2600cebc7f6c02886b3cdfbc5a2c43fb8981cecf7c38a854f934335342d40cd6b029a3dabfd588c03854210662d33d25c99b339efb4f9f02389be02dc203a327268796dcfd39e7367d7d7bf4e380c70b3e79b793997e61f0853a62b28ec471d8c91b5dc6517c3076670a600bfebb82e0db54606088bea5f608907d465cc90087183cdf405ab4bf5899abd7ad59c6ea89d59236b5c4ecf2c10d17aea3b799674785258cccc49ccc3a35f102b0086e73195538fe9ea7a3ecdd7fc625d372575004438019e9e7d1b7d2d24ade3d43e69f9d36e44a13054c94b7cb885371a06bd0a292afca3948d085eae9294579aab958512c9ae3c928a8925122c07e154c2b194b9c2aa134676e5bd9d04263f5eaf96491c069ad43fce641450e1aa19dbd3a632e6bceeabba78381bae3659defec3747701b8f5993658489896fac7097cda0e8780d27b347bb6106e5ccc1fbe17a6ddf576077a569252c37d1feb24a6ff9d6910aa63943ab55bfb37b2a8b1fffe4e405c2dd2721f3925d37577d8ff6191adc0bd5b3b0d3a753b9f3bea7afc029a51117fe299a3d04e620bfdd26f90a1d1e06e1a5ef26be1fbd3610a652ff8675ac8be1a80039414764e70f53e780ed35e287bdc000000039e1f3abcd9b0d19c3fb58246dce3c4881d9648697d5aadbc750768fb1693f3f5c53bbfbaa5e0edf8cb1216c2002ba7877539167525773724dd5d567428799ccf0767e41d5bd8efeed46bc97677c6299b6772b75a3ee1b8365815c4a50f83f37da6ba144b1ccf6a3d8813df90e4245ce0b6621a68ec7662502735d4662441b9df98063572858a2804f75a58263935ef3e475ad5625a6b171212ce29951b6fecec36c4fa38600eefec6373e289492776a3d2e854d73c41bfe278285b36740b5885d678300a89dd622898664128ecd8d0d94e1752ae8fe189d089d816a812ba068b5db62c6bfa9ce1102b3d7ea09e35d8163dd8612247befc337902ea7454ce3fe7c93387d35ff3b4a8ed7534224256191b8022de25f2280f0e656b5d6f789842d6a79715d5e0dfe1b2ad732b5b5319c4203126bcc14e698536aecd885a2f5c90c014d60db11cac92e2dad98132a666118190a392638deb124d97ab7a14f7479b736988e3a150c04f53211965db6d601330ca0b0feb68a4d4f10017e2f8fb082e63e5fe1eec84362d6754c1fed126687a8908d4766dfdba31550971c3d9af661c542ce64bfe1293380faa66038d4944ef9a5ca4c9a1ba581dc58c606a90249cd28971f39871b3962ca6ea9fc5ed06f8c5f8d4e1d8529c41988c0137b177a433745e36955ecfc5938124fe7735ad5a6390a43a04361fbd5d3df48169019b17487f8438ee1ce8d50394b4e16123af0e0ed53d9c3b3e398582352ea460c697d96ccb321c232dac82287ea7fff6f029b1c365b0ab988d2b92cb1945487eadf91bdf6893157870ea15f911935166a88baa15ee4000498e907b497269f99e04c03700eb0848d62aed58bc86a95bd334a731e84b9c998d0a2677bef31c5f3721cedc819e790a31fc94900cc43a9ddfb4cc64884b38ea203da8f3c3c8f164047c7817dc6aaa21669f53edf5242637560bf0e8404f298caa61ec52e9c57cdaaf0c051866c40540dca87718ebff255e4b88ef07dae190ef4afebd56906864d1fb1e58467eb7e3ab05890b475058402affc63c084d1a178793ac6422dc216df2e3d1888b7e40a200000010b91dbc392610baf980465b6682b2338f39fe3124bc5aef88a1b6c4a5604cb61d059971749cb74747a117bec5a1f5df70036cb41652262a6990b35c393c832fb40000000864d240ec0959ea8e0f0d47d078e2a65c77d6e0075ac43052730bc91f87423f340000003a000000020000000200000042000000840000000200000056000000ac00000005007155cfe5950eeb2c64a4847afbc6175d2e03bc4681d53654c5ef48bec2d4c8f5ddf70d1ecf22ff95eeac5205096db6643bb880874dcb6be09a7393697f8a7c1c78eb17ce2c11bd221e64d77ab21f25eeccf69ec9ef92639a3e8bc5ea9e1f26f91aa14e6a8c9044bcafc3ea9da14592930597d9298253e7038f0030a163eefab32aaeb3ab31a3caa34836f90da472efaa700cc1e2d6d891d68987b596ea5664029247248bcde50f09f247ac401568d2dda45b0700a5073dba2ec6095147b85c2fc25fa6b7de60fc8b9ee5d222bc6e27d8ae7be827af2d3c5aa842b8d06cf26e676577817593020e09da893e6554d235a22c40389b6154cc9740d0f41149cecdfd0103ca606b62f8177ef2d96a430461f6fe20a202e6f47a7f0b119e3ddf4a1f88f091ac0812da9855889ef05d63fd1faf2fee1fcfc6c67fc93e65bd29825451100428beeab9e7ef3e8d1fc1c86bac410f699f0ce5122ff37d043a208802edaa1b0eb30e3ed1e58d08903e98341caeacb1a8cd90be9829a7397eb033694f618bb777c27bb78fd15c2f885fe644515dfbef1f4328ddcdb0b26769cf23d889a29641639cbb0f468ed980095bab92059a2c02c1f43681561d98c7c57038bc740dfe35eea9ebe6877ad724c097c02f878b3e96419c0500dd98f0d42c25d55e6bfd4aa0c90ade8f34066cfcd3efee68b0b1ea242a8ff7739d35776edab163cdbbcc1e758e00f36ade4677fb8eea914159e9677cf3b8d97c1dc193d9a89fa5a8ec8dee1f25adf1ee1da728ef69b126c44ff21a65fa0c1b6291c30277de700fa84101b03f0860a8f59da5d41bd435c5dfb5076c66937dc20a6199b2792ada79f8780fb86e3f21acdbbf1d52dff3f237a5389dd87765540ad192ea2d9b6a98f2239e4bb261c9a7725b4a86d972c18bb3f8b5624ab5a9021721fb3e235af2f6507900d60e21c990e4af97d7f21429b483ee3ddfa7d9a2aca5506ed359dae7235eeee1b61cdbf9338c7fed0b78e8b384ce6a4fda37f9993bf5d6c1177a9321c83d2be945af1ade8faf8655418e21859f38e5d7a1a03ed21ab9ff7a990acc7cadaf3a7f785918a22800c321b442577890aa1141413727763ef51566b95a53ad64b5a49c8da4fffcd61632d90c2796831c8cda136ae3f80b80e700d4fa5e71d31b20e178791961d3dad0d473b095f11d74de97f2a87a620e154b7a93efe3ce4ba43d4064ff1fe0fe67e353d60a561d232b9ad6a10643b1acbdf53abb7019252947a5c83e78f63885bef3ea15cddf30a11fe0951b6ea62ce2191244ab45d98a7acd813974aef91625396e4c58954026eafbae17825816d2cc7a9124951d99d50a9cade8ae3ead5d6c82330cf91d710fa93e00c1b831b3e4839535bf58b745b5ed5b3f09ce765ea9d66b053ca18b3afa5e3880f60906a82b5ca79607ea1ebde21be88533e916cd6ca5b7970006b66b99031c1d5edc8f096c4605a3923394029dd2ef074a0f9963746a9966265cc39084bceac552b42618c14c136330f888d5c0d8e55e08644fbf7d8eaf9624bed55653dedf97a3046013ddf9c59d15242d1e7665bb37e9b4b4838cdbeda97ad160dee82c8235a6057c1c7cfca228be8d6da5514b73ecab320bcad01b8985ab4248bab115121e505028226396dcabd0a1e29c79462a714349b1ead6c97bf9a73431a9b7a9fbf02403e544a5b951b0a2d10259e28985627bf7fc68f12564bf152f0c30f6f6e0a0686c4deffea3f40393cb024a0c4a1b6ba24db8b3cf7891ab57256adba3bfa561b3ef96c403f661f56f755f09c2bb3f320f96f208eb91d50ec5000000010000000229dc9be35d15d4f90000000401eadbc514ec5f0c3295ec5bf09a4617e980f2609a06db827d0eff3aab7ca471c0ddcf1db3bf837641f7397d8eddea45657125296821b585d8042291de526c842a9a0e531512d3b710fc33ea669a528452d4d2fd7d270fb90762a8b67ca383c1a29e948d9dd95bcc7f697d0e11d51262da412236d0f67e1d092962e4d179d61bbedf57008563f984e8fc4abf5e92a86451a612b60c47d70a350eaa419d4df3dc308556cd162f0c6e8940cdacf9ee67e2af35ac4c7362e790dc4e8b4376c0b35f4eb7aee122aabbce14b4ecc1df8763cc4c5a380837ad88a415f28685d958c74ac9d240d223ad756247f1bda86ded0bc7f66a27c9654a71f47f1488482cc8fa03960086bf6329f468f7dae9642064262356c74d0ba5b3e1114f2a2ff11c65474df103214b38abe93398ba14137d94b8cc6d224052082d7ba6603e41c003075c62f593dfb4a3edc5569b5f1071ed3700e50d43a9343cf63c073452fe3bdee5d7bce10a6aef8a6010eb1296e59fca251b3dde560e67d44746a1802f53d19292b7362b8ae09e1406147a140a8829781f565ee8715da7c40635324db72a33a8bc7f7c308b71bb2fde2f9d806540982201e626c70346b7bbb40c212193e7e4bc04b68b26a368249f7a3bd86a6de48b8ef8a01a5bd28c96a003602a7a32cbb8a320af5c7266ad0f1876db91bbbaffbba2eac293b1e0617031029b8ffddd337e6e4128a56892008f99464113c935661a8a9f7f4fb6e8c7ed4c1f2158b01de602ba57b6eb8ddfd2e0fee3b458c112db8bc15966b9f7a136795f0a35cddc0a03dd807bbd3c2db50c2863e9afe6b3efb2c174c1d281fe40a7d00959363210fcc8498c950af502253d0404fb85b4104dc42f4fb44cb93fd911804cc779ea6807a5a949faf73171cf32cc4d33b850fd7d71f005d3efd3726d40943410b07e52599725088bc9a5efff7e6f6ce3a4493f7151c27a042d00aa063c731d095a323635d473cd2bdbe2d00d7da34423ac070cf06066a9ef16c8ecc0d7f5f1d308b9c1ca086ff02f6a85d2ff7ab768ddf883588c429785cf2d0ce117e201bff68191194f5c9e49a41b7423e70000da91c0fead7ee92f036e7de524f1e207e570f0fb14e0fbeb663bc97f97b4a2594371628536be15d9fea678068afaffd978e56067b219c7a2c4f552b19856ff19b5533e80422c75f800e96a0d109d89856f273420bb7b7b43d69e779ac8a8d2518deae89af5079f3a4a712bc30aa3dec6dd23c3bd3cab1d3df7fa35042b3676927c0b158fa8a5a9dd4eddea735c067655f3a9ce7651b21ca912c02e71533fa6ca04ef1448a9f0f9b9a557c77c53ce5fc27031235f732d9a5cb216dc868bb0cfded92cbdcf2c7c6c9b7c9537fd7f944d71ec71c1cd0f1baab7a74796c4a5208bf9e489dda0a4f15d65a34a297764f2b851d3726a2ee6d377092fb9c780a9a358c0000000039e1f3abcd9b0d19c3fb58246dce3c4881d9648697d5aadbc750768fb1693f3f5c53bbfbaa5e0edf8cb1216c2002ba7877539167525773724dd5d567428799ccf0767e41d5bd8efeed46bc97677c6299b6772b75a3ee1b8365815c4a50f83f37da6ba144b1ccf6a3d8813df90e4245ce0b6621a68ec7662502735d4662441b9df98063572858a2804f75a58263935ef3e475ad5625a6b171212ce29951b6fecec36c4fa38600eefec6373e289492776a3d2e854d73c41bfe278285b36740b5885d678300a89dd622898664128ecd8d0d94e1752ae8fe189d089d816a812ba068b5db62c6bfa9ce1102b3d7ea09e35d8163dd8612247befc337902ea7454ce3fe7aca45d896d55e127403c53e0d0416bf5dd3a6cb243d4741cda7f5cf4cd7e4ce5b4fdce5ac874ff401523041a774a3150301b87216c7944332b681ba1a2f0e5c923dfcd4c38c3c9dc78b3a81ea6339b52127d7dd0ff8b7d899fb9e272233f3c307178352bd11a114f25e1ce86eb039e6a99af620abda44915ab909442cc2c745570ac666c8f12ee7ca08eef1dc1d2b72cb00b41a68de4d8afa106af6b92e2168ef6d6db2b6802c342671f65361d7060cf79f18f41c6c7fdc2e78e6f40a933d4ad40e88decd1d430ea2ce0a4206d47535958355d0f5e1e901e576d327c1ec12a3101df113b5022ae582ed4c27c8845244d21bb53c6f5c6cda3e33e82d0eb7a9704dd40388346a4c7e545b5012fd5a24d91fd6fb8ea9924094221aaff7512b76ae07335a893510a8d002cd17f179754c8559690b65e1e45485f29c0ec010a59d6a31adf9c7aa748704fb088ed8c2c919d7b2ca3db89df337a1823f73ec6b44f3cce938de3a1e51e7bac81a2793043bca4ec6a9f51bee1a3d9c9bb6c1904e4d8abfc4073c5cc00db8f33d0a7a259421b68b09eaf3748f55f2a5d7aaf70ac3be8e4f5514b427223325e6dd63c10140a2a273d8c8f78a775d4afc1a81f04baf731e0be6abd2e77de2fee3c8bd996ed029afde93ac604e7478c3123e0a0f8083ce41b5f883636829d5cb2027f8925c2f55035cd500f65e4a7afecada292117f4742900c00000010a7510de5ab074827be1247a902f289e21254b4de1d089f495dd1534c43f94dba8a95a9eea6cdcd9c125ab6894396abbb6b7ac023a2b399cb06eed9ac3a7edece00000008618e66825ac2052a03486d3d55c45684b759411ba818f7e70c03024b053d47b8";

    fn hex(b: &[u8]) -> String {
        b.iter().map(|x| format!("{:02x}", x)).collect()
    }

    fn traces() -> Vec<Vec<u64>> {
        (0..2u64).map(|t| (0..64u64).map(|i| {
            ((t + 1) * ((i * i) % 97)) % P
        }).collect()).collect()
    }

    #[test]
    fn serialize_v4_matches_the_python_kat() {
        let pr = batched_prove_v4(&traces(), 64, 8, 2, 2);
        let blob = serialize_v4(&pr);
        assert_eq!(hex(&blob), KAT_HEX);
    }
}
