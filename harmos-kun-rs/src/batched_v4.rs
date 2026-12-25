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

    const KAT_ROOT0_HEX: &str = "de7a58adf37a5451d187f1df1bb9e46742e076086a905ebe53dde8e395a88b3bd935c0833f084cf5e26d5ec8f54f6339cf0fb4de7b06dd549d2ebcf6cee92f97a3a75452aa6d78448e896b84b77de6c398fd1114c76e486942549d6c3d2e022b50c85f941b5bf670ed04bb9214dd8a398a18c6c5a78cfb3ef835ec38cf201f3882f50473a939b1ad29d0e332d3daf103bc7f38891188299a418f9c3f0c5031271ab329045fe8558987bb2bee617fcc9ab3f6736fae8833f0a973e4af827a38be7b07cc6fa8024185fbb7913eec31497e05d4b73568a71d857b648a7cef387aea1874f2c592cd3748cd0aeff48750e74220d997a743dd663e89bfb130f17a3577";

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

    const KAT_HEX: &str = "4b554e2d42415443482d5634000000000200000040000000080000000200000002de7a58adf37a5451d187f1df1bb9e46742e076086a905ebe53dde8e395a88b3bd935c0833f084cf5e26d5ec8f54f6339cf0fb4de7b06dd549d2ebcf6cee92f97a3a75452aa6d78448e896b84b77de6c398fd1114c76e486942549d6c3d2e022b50c85f941b5bf670ed04bb9214dd8a398a18c6c5a78cfb3ef835ec38cf201f3882f50473a939b1ad29d0e332d3daf103bc7f38891188299a418f9c3f0c5031271ab329045fe8558987bb2bee617fcc9ab3f6736fae8833f0a973e4af827a38be7b07cc6fa8024185fbb7913eec31497e05d4b73568a71d857b648a7cef387aea1874f2c592cd3748cd0aeff48750e74220d997a743dd663e89bfb130f17a3577b76a4c3400000001ebc7aaf47d2fb9a0945bd6c6f4308ccb76c100547e46a6ca861f4609551c71a40355cf065f3905c48da760917aa5318a84a761c4a93992690650a061f608d88b545dae3a14393f161f1e31ac8abe1308a1ca8a3b3aab265852adce87329916f7eb015448023792af1a89dd0e2325e85330592d5d2a5ee4c4eec1a219d3d4128860f3b9e198efaf6f4ce68df482838600ccd9f63731e17ceddfbb4afb75dc04605c7522a75aa53cb107e1e0c65ef478326f2c2653d795798e58b50f58051a5dac00621b92e2f8e2421f398626232b7ebb7878a66189662b4d49770e4e71f5fbc62dc109b5b24c7100063572fd7028cf41fe36c510ab065835e9109478b2537c7500000008957cb0f3a24cecef15c5b103973042a7a782ebf1b6461be0aa57da6d8dabd150000000020000002e00000002000000020000004f0000009e000000020000004b000000960000000500adff7d35abae03dad10ea498f7a1cca0bb5aa2f35ba052b5744863d6719831cbb35da8f4e86be13ecb5899ac649b5c1184b536d2dd0810f488256eff08d211ebe86065fea52f4122c3449937b1858d0d5a85f96949f7dcb0a01235c41085628f7c3abfe131b7056e9cb6e33593b42b451f46eb162c2bd2a561af02847014073f75f4d5d40cf6df4f9ce886112ad2cf03dce5fc427e8d30328c716bb25237318c6fe083e6bce8c89f662283e00dfa4baf88605cc06298b25ca5cdb2742ce6d4c2eeee49261cc43087af10f65d129218dd49414f49eff716608a58b7530ae636a9da6becdb380ec886ed614a81f24cb0e2937a6c02675e7a64a0c36e13b68e0c100087e83425cbfb0c833386c237adc20771806ef3354481ff40581bade9c832dfd2f19b516c600005ce5a562bc7070986e8e77715b2329ccb5cb3b261f3b45a87d39be502090e268fff5268944bc4905432369323fe05a57b0d814eff90085dd994f24bd4ff401c2a6f98738f097e7811836c1be2ba415301c74b4c075eff97f328c83c50eb48eafad3ac8179bf4743ef3bcfc3c64c4da5067064ed1d9aaf23bc937973df8d0bf6f8f6660817ad77a6c22d5b1cd7963b3b2ea8e5a17c52e5e3f511bdad754327d3e02abb5ecca978d5f843ba9a64e973a0bca4a66a00f80f5aa61e7975a213d7f1b2eb199f685b5918a854703e6999bfae9505000cba363acf3e82005c578b294f55d5875991dc5a40ea824b22fc23448cf8fc8c743f99d6e35ddc047fb88ab2bd9d6e9b45aad38d75bc22639483467769070465f37d0c5754fc0c9db7291c635c6b34b864dcadec202b630be7eec83e66ccb687561b89d474e6055df30873fc26dda48ac96ce5e8bafe92eb49c39aefb9c4c68f0a275b5de225fac589574b1917c444924ea9b76f5c319d36036ea1705ae85b76f4247d6ce28d83ee65aa75b6e88194168a0b9624bf2ddbb6ce5d38f3f98a30c1e54f1a641d3b70e2f0111b6fa43629348259bfc2234a9de969329e037570309a1b99821b8ff24c7d3c29134cc39e3bf849f059c5cfb9f3de0c2708b5296a67d223e243e45d26edef01da10f85483c7c9b4b3fb0e97c2ae5d2dd562b7fa6d83f19674a9762364a100067280365b7564d8afa3b1f8ba86bdbaf24eb971aab2fcaebece338b73dd67716abb149f67426779fba5b135e890f60d5d8cf3ad330420ed048ab4f64bde5ebd17f1bdc230bfd33222e9e070435011980b2adbaf1f0469515b71def696ad162a2a1350b65a5f18716a5bd18c943e0729ba4cdc8671effca1d19751108be5bf15769b131ae4ee5ea67fa26c27f325d3d5e16cf5e97b5e09c6da2b365ee652a7a9a67e35b58590560870de31cd6cd977cb6a081b0364ce0fdc67d6517857bcc6dc655c015cf4ac3fd4db22e27348b5ba899552d77183ce41801b65d1783379c2f69900668dba28bf21e673b8bb2add4d45c0d04efb834088cd84d3f90c648e38fd19e354e2feef5ca3f06a6ccd71daa29709539df6e5e8a2a067fc3e4313d8ab8bd633f2b7093de50e3fe7a80dd5ea0f05ed99084a42b71988417776a9bada4af778ae77bb559142668d5317c9e968f6b2bb845090fbb0caac5cee6a655b7a71792d19a8ad15a09a83f7ab6c4093cf230a18a334f9a4efab885311f67f94bdb2807732e16d48f2d57e58a361af60e0920f57ceafc329199650c49706e0a1f6dcd74bed88427a87eeb33f25661400eade7e9f729eebd0a815d35285ec746c025bab3acb613d664f0d78495c1127b968dbf675bad88af9db181725f418723f29ed5d8b1e000000010000000204f7102317e26b860000000400798b5b1303f0aab53431bf8d242d5446e4e09b60ce23f8f73c3b8fc1e20315bb2b4506450ae75b1f714e4ee9909058a8e934de5f073002232fc6634fe897bb5a6296e2b94eb05595681d0f45b2b45cca2a26db2d750b9b6ef5989d565a26bb6f68ad694886099e36080e01b4a2bf8be89a7906a96b358b339a3ccb1b19aad3bce08af6de2ea2ab87b049cf7bf5fe70c9000ffc52636e4b197249da8e596cd5b3c3d7ffa1adabc1784e56672dcbde6f172b0b5f2d1d5a860d445f9009d32f6ccf4d7e8ceba8ac044c6d4527384e0c6a4ed5265deb32d5d089496693cb2a16be00266b2f72908c26d64565e7fd438fe4d87b568234ad145f90b805546c222ee0f20044029043e5afe642685c97e0008e84f8b5535205fcc8fdfadbbae589ea4b6daa4f460c1b4e569b30372798247a71b39924d5a5b5e01379ada9639db196baa834ab4cef0856da1d6c6995899225afa0ee83d52232fc0b7e3f7c02461b0bb6800a3ae8cecf8916ad8a2c537ef7d7151933172541ea59ec58f47983037539dcd9f7145c34811e44c8b9cf622eeea1be2ab9ac746df1c0d6be14be032ecd45b3f883eb50b6e466b3551af3e285cc29b5b77b899c894928137f39b818c6dbe31826e87a7fff64286d20556513e313add6f4c4c6dfe25a2caac24445157534a832accc5a502c17bcb6c006183f5befe89543bcd3ac164a58316c1c90122b99aa697d580166f2cb64080182dbb9b1815f5c598973ac4b8231a70f2a53af02794bb34857ef0e95a0c4e74bf95931c97ef5a39f6063c9f22ec3438567507a055cd0952a452a5599a9b188b2c40eca7a82b375b1e18ceffa5a7fff578d29480d91aae20999c13e007b0797eb7a6dd1081f01cb258113bda0a85f8f9dd84b7db9adc4b40ab1a8f61d7022025b71efb314588cb8ae715cb7155939eb80aeb24f1fd13ae72583e68cea4c53df58dde709d548f5e6b726bac2d2a9a4c7fcb2ac81eba7420ba8be60ee1bc4ebd20ba961fadb30a7fadc762191139f161aae8744e3fa8e0204f760aa4d852620f3526ee1d74107ee79ce4949c444ac6ab2cd3c01be46985cd1afab790088659ab5021702cd07efb74609f8bec96941384379659ea261299d1046e5d8cdd481d3186a3eea74857a97d73edfa151a2f21d47d58d68ba626806c30b5c0389afbc5a802ed392eb664f79ca51458f6541458a545486728fec8e5509564368e4c245ff7f32aa1b753c6dd702b78286e7db9024f2c34bad9eba4b2b1d35c54fc511d06acaa5e9e3776878852fa6df8c000f3ea897fb73e1b60d4fe1c456b6e01d3fe7e35bab3ab582e04c31ba241110f8e5dced57185673fdc2913af2bd83f58c7b155108e8ca3d351e34b7c5ce0bad9493a64af20ca6fcdbadac7ddbf0aa0a027a20ec5b86d175d71ab859c892cc49d17559958d8d6de6cf0c004ace7d6e7d8000000003de7a58adf37a5451d187f1df1bb9e46742e076086a905ebe53dde8e395a88b3bd935c0833f084cf5e26d5ec8f54f6339cf0fb4de7b06dd549d2ebcf6cee92f97a3a75452aa6d78448e896b84b77de6c398fd1114c76e486942549d6c3d2e022b50c85f941b5bf670ed04bb9214dd8a398a18c6c5a78cfb3ef835ec38cf201f3882f50473a939b1ad29d0e332d3daf103bc7f38891188299a418f9c3f0c5031271ab329045fe8558987bb2bee617fcc9ab3f6736fae8833f0a973e4af827a38be7b07cc6fa8024185fbb7913eec31497e05d4b73568a71d857b648a7cef387aea1874f2c592cd3748cd0aeff48750e74220d997a743dd663e89bfb130f17a3577b122997ea26f45d69ea6eaafc507eb2b3fae5c08d97b7b53f6eeeed9458c95a615968f46a850d83d5790dd94813fb1b3a94b3581e0aec5ebe352311c1e9b2d1b2557c994028860e550e1ab806bd76b52cd72ffa72fe22f0d1d9f464d7fbd14feb0bda7d1c81cf9315b6562635e1661617a097af04e28fabd9bdafadcea218950634a452b9cc00babb138731f7acd1631db6c5d06c99c808cc7675ebee18d94ad4c28052dbb5b9639c07bd7190a22360ee63bae6494722d6cb837d8b5cfad441681737084e680e06971eb8c9ba887b87f05174457009cd32e107f4ff135b7e0217ae51f63fa9bd0343897bb6c276afe55110a2b6b15055df38548b6259dd305857e293d055cc7a02064106c180d0956f8dcd21cf3e8710daab18fea67ae3bc4fc075ab512479cdbb077418853f78e6e37092bcf24bcfd3c21cfa7e54fc678302526f0eb323ea7384158b71f31e0cbca7aacf8ade38d51964b156fd7023de9fb699875743b122494d9c2ffaafa0fce4b6dc2db435740d7cdb834bb5a74f2343a0e1ddd3c8343a17ee47215ad89360c4a0e5cf6ee5716070e96c6e09d590c1dadde2bb33a61d830b1004a98efc30f3f17feb4a750dddd4e80960fe8af8f545f88c62e460f7038c45daff21b46e405632e1266d6720881d791b3e4367d3c15fa808c291e5f630cf59c073bf09441be35821184246f3b990388f72aa410a7e607aad4000000101de2a2a084c8d64632982039b18f4b12193030df4569ef734f8bc32c1845c7e18faa2f569016be7f976c63f6a92c690a6a53aa5b326401fa6d5cdf26af3ed2a0000000083eacbab4afc2ffcb99c6bfb61e2c27ae864bb81e026b4667962a0f60626e70b40000002b0000000200000002000000120000002400000002000000060000000c0000000500199d858e528dc98e2fbc6b709b44d02566c554a10dc46032f7503017322771db18357156bbd1e40b13619b0769136a088b7025170826b3993182a55486c80f7f7535e1e733c6f4715def0a2450e9e60dcd1d93c7c626b7d391e3ff972c239d1dda26f6b5f7fe6cd528b4aca7598a75b3567d3effec1da36e3812c498f51e76fac525cb5ba681e46b29aa1a02398842397e45168727dcbae79806244589be22ae7079928e25793b8c7bebecc39fea03449a12b1492d88b4bb627187dacb65087b1a19ae2e9dbee7fd3e935257eccd6dadd5d468657bd9dc00ad136058d2e13a4175a0c6ad13b67f7812bcb8fa1e33b664a00bcb68b6d31baebdd9043b4ff5a5e801cec36067718f806ec80aa88d7049a8a6d3067ea94972b44751e4904e3b7facc748b470a2a4966bae3fb9b0fe56162a8ad0da34e5cdb45dd80861226ccafbcd7b4b6f888a073888ea89ff8f82340972e59c99d4a72d690aee37c6ce015dee556f4fcd65b614579ff9115feb9328ae3c5709b651c4fdd8924022e035f731bc26bb4d3c4e010de3ab63202dcf10b860e9fb7cba09f6360533d08784d4b3c45d840617e90bf44baf9d16178801db22eca47b00dd691b47b218602bb3ebb2c80115a57fc971ba1df53d4deaa204836e838ab4f858e1176cabeabafe5f0323a9ed223498d17bfee74d0a8c729e7b2f328b0e5a2574f7de3dcccc8882f54b3bc380aa80005c578b294f55d5875991dc5a40ea824b22fc23448cf8fc8c743f99d6e35ddc047fb88ab2bd9d6e9b45aad38d75bc22639483467769070465f37d0c5754fc0c9db7291c635c6b34b864dcadec202b630be7eec83e66ccb687561b89d474e6055df30873fc26dda48ac96ce5e8bafe92eb49c39aefb9c4c68f0a275b5de225fac589574b1917c444924ea9b76f5c319d36036ea1705ae85b76f4247d6ce28d83ee65aa75b6e88194168a0b9624bf2ddbb6ce5d38f3f98a30c1e54f1a641d3b70e2f0111b6fa43629348259bfc2234a9de969329e037570309a1b99821b8ff24c7d3c29134cc39e3bf849f059c5cfb9f3de0c2708b5296a67d223e243e45d26edef01da10f85483c7c9b4b3fb0e97c2ae5d2dd562b7fa6d83f19674a9762364a100067280365b7564d8afa3b1f8ba86bdbaf24eb971aab2fcaebece338b73dd67716abb149f67426779fba5b135e890f60d5d8cf3ad330420ed048ab4f64bde5ebd17f1bdc230bfd33222e9e070435011980b2adbaf1f0469515b71def696ad162a2a1350b65a5f18716a5bd18c943e0729ba4cdc8671effca1d19751108be5bf15769b131ae4ee5ea67fa26c27f325d3d5e16cf5e97b5e09c6da2b365ee652a7a9a67e35b58590560870de31cd6cd977cb6a081b0364ce0fdc67d6517857bcc6dc655c015cf4ac3fd4db22e27348b5ba899552d77183ce41801b65d1783379c2f69900668dba28bf21e673b8bb2add4d45c0d04efb834088cd84d3f90c648e38fd19e354e2feef5ca3f06a6ccd71daa29709539df6e5e8a2a067fc3e4313d8ab8bd633f2b7093de50e3fe7a80dd5ea0f05ed99084a42b71988417776a9bada4af778ae77bb559142668d5317c9e968f6b2bb845090fbb0caac5cee6a655b7a71792d19a8ad15a09a83f7ab6c4093cf230a18a334f9a4efab885311f67f94bdb2807732e16d48f2d57e58a361af60e0920f57ceafc329199650c49706e0a1f6dcd74bed88427a87eeb33f25661400eade7e9f729eebd0a815d35285ec746c025bab3acb613d664f0d78495c1127b968dbf675bad88af9db181725f418723f29ed5d8b1e0000000100000002a1ec59e737792c2d00000004018bed67ec8ce28010e2ce58456c906fc482bf6fb0e7675cc7ec9677a3af00555fdb4227d90ddcae21cef487806675ea2d3248a7b98632b239a68260975e83e1f57053653f2ec7f23f288f02d3b69f42a435915d11ab84818fde3f98e0cb7f8e57eef0efe2146cb9e9c6f17e48e498b5ab422285aa16c690fd9cf55fb916c99c8abc1cfa3a3cfcce67e990d66447aee7985c6da2511171fc370bbbf79580a13118d1bd66085a707425134cd196d17c74f57ee5c79e60c1f9f3c75488fd727481db182a647ec1b7bf308eb399465dd84cbb04d0ab53885415eb24bf9e22d42fb6bbd7d812d2bb34b5ef6a7ba6fc329fcf5b3f3d6fb505916eedcc9189b3ec278cca008f9f448308f7a15e7c30e81aaa0985cb12958e31b38a6606471c7b07e84faeb031eb0b76cc28bd887c6752ee8e0027120451f5092afd40496e6b174dd5b4c6a136b1fa915804862090ca4a48710326f24699fbed427e39caeaae33d14d6dd015a809a21d7fcfa7ccd8313b76e2112387cef7f20efded49fef61e2e2f71d7c650f49d75d28faa27781a69ae968e4ad4a88c5b59cbc0e292e26881f6c4dc0bc12af4ca6b84de45799406e5642c80443fb2b4920fe4cbf034012623f1ad7fe3c1449eba6e0166932f644da7737da071ea5081d8cb107a2fbd1fb278dc688848957e0aeaac2d1959f8c36a17bdade25adc7e8ea5b2e81e5626ed4a3cb133aeeb055a010e51db974e154a16ec8b8e837a75ed52b15e7e46ccd2ae66e493b910cd6e9d05c86322b0a45ca48dab808bfb739ec1dae5b08834709da1087a69d55c38b2f2e1f94804329f4e66fa84d6afe19ee7237d2f4fe708f4d0f9839c37dea422f47822e948dacb2204d033fc4879539bee99f4c19cf38123111e0cacf1f92b45ef7739adf22809e03eb39b9d893fef7be8b3dfe27cfee69fd73f664a988641a47463476f6beec6ad447f60fe699a121988f219d0454bd9d9814e0ecf905e09b96a71a56a6fc5ca208aaaf931985941db38787d2245262786a33dd3261b8e3df716053fef418a64fdf9a6f0aac4e2b8910ff82e8fb547bc51083ec58feb1325a528962700a4e556af8c22d616c02b4b0aeb38204a4ac92e13053c2129a554f6bffb39acac37db21fd661b72a648f543c092dca3035eb9d44b1a702de25da7f12ae97ca2e40f861045626b01fe6e6f489a2e2d5398365dc274e376a196716fe2038756e01dd77cd3827527b29cde8f51b390a51cb58215890da532706944bd559e7e344e995aa9596a7cc2777eb6f91805844c8784181ae7a4cc259321c7f8941aca7fff57a8f64ec1c2b7c327b7dee055040e84ef76466577d0920d0fa93bc836290599e226eff70277398eee15bd734f8f9a323cd11d9a27f1f7dfdb6f5219f94d470f56bb3e4727e678bd197a56b109fa39365b211d2300be5d7ea3169115356505de8d00000003de7a58adf37a5451d187f1df1bb9e46742e076086a905ebe53dde8e395a88b3bd935c0833f084cf5e26d5ec8f54f6339cf0fb4de7b06dd549d2ebcf6cee92f97a3a75452aa6d78448e896b84b77de6c398fd1114c76e486942549d6c3d2e022b50c85f941b5bf670ed04bb9214dd8a398a18c6c5a78cfb3ef835ec38cf201f3882f50473a939b1ad29d0e332d3daf103bc7f38891188299a418f9c3f0c5031271ab329045fe8558987bb2bee617fcc9ab3f6736fae8833f0a973e4af827a38be7b07cc6fa8024185fbb7913eec31497e05d4b73568a71d857b648a7cef387aea1874f2c592cd3748cd0aeff48750e74220d997a743dd663e89bfb130f17a3577a23db5e5cdc95cc1f6730edc2b6ccfffe86ec0921eeac7b2c6fe7b6f94f49db6878a52bf977abf9d5fbff56821fc2ffafaddda071c86ffc18c5c72f5bacc3210bd0f2a14bf882d334949384ecdb2d3e1a587ab7b0d40ab38b911a88c0614af0ddbd56816fccd48a63c42cd022bb4fa401f62be190c9d1cd17deeb07924ae5730a2f5057206c943acab5ddaa438a359ecc54311a228094fc6ff64b3bfc79e84554d005cbd453836d976755b3cd921aa5ef2d83fb66f97742d0b25f77d3684efbe0ec8f4d2518ab54a42c9ff047092f75b6aa8eb9320290f46ee00a0b34ce3920d732072d120974bb763247dd2baf6c959c45615e2071cadd58b8109eeeeab20d2aa09d721c0485750985a0dfddf3ee82b1b5b0ca3601b4f6b867c991bbabc4f63bd01ae26b777a8a84abe769cd4d3c97237270631ce859b79b65b519299f99b6d07cec72985e89a4146daa1298719b69e6b233e01e3148cde6bba6509311324247d84f8c79306c128128751e15ece5ab52340dc79199d989b6bcc28a0499cafe6237307b5584d7cd983649db881da1faf3ac3058655214e152bc111c73925f6d1b1d64d513a84bd1e744f280d5db53119c72dae8c3584469b6f0bd0858638ca28644ce95f67fa8770d086e09850cb0dcad120edb82a0e88cbea0974b7ba0ca8a1811e2d099887c6ca0ffad0c5656bc800fabfb7fc3f1773151cff9597909e68530000001042f6f7a53db3d3e093646c01bb63e4bd2bdcf441b9b70f856cc63032850ff8529df9bb8771719ad69fdd360b844842ec8d7c558531a4240315a0ae005490f3e300000008907f459594281f428098e1437e3682678542b9d565e1d0e847e6b09311b51e10";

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
