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

    const KAT_HEX: &str = "4b554e2d42415443482d5634000000000200000040000000080000000200000002650a3f6843c439bc88a6469704c31a01d161dd650ca6a89f0410bfbb63952ea1a7f1a9e1b3e81a5a282025e542d61c97f72e2d4859bf995e1c0cd9bb641b3b5e72065b81b72dc3cb7df2a60707dd69f02bd6b97291d6582c67ff4dea457677bd1793f8b6f37347952fc71b17be0e34fb9ef3dcf7fee3d4c6b2cf6a53def14549954f3bbbe2888bad4ac02fa7af2acb439d10040be49c5c346b97e9c68b61cf1f2e18d9ac6ea8b783bd5c67852e7880edfb01ec5e80ebc4ab10d02b224002b6de274bb0520000000130c37d613863029bcb0354b7c7f127055223a5f891dbaf9021a612eb02b4c54d0141841c432a4cc527989fef1bc6a8c480178f3393e89cb1a87c00fde848275402e73c9bf08311ceeb0beb57e80501509d76e2c26ef533d553190fcbfe9a0548beef845856016e7fd239f574db238a419f8f37133bc98bf53834a19a89455e512a9bfff1c674b920539efb6ea68add1101c837af3f8360dd9916dd7cb3f617d103f50e368ed354bc0fa97d8634d90cdde44f19015a1ad14f72206a28d4b8f881000000088725a5ea068353642fa0bc35a58631995f9c31596297fbbf92622f0e6b8987e5000000020000001800000002000000020000005b000000b6000000020000002b000000560000000501a0c61588ab2f83e02d6293ba5a83bf171da899cf38cc0e2b15166cf00900dd54b844de4a893de06ebda6a8f56fbc2f2e9b373b392c48ec66865a26c2b1d6278efb67d82e3922c893658cf0cb7b4f546d86b888a1d7164dba15ceb80446a1eb7b0e460b2cfef38d23bdc29c362b68297a2986cdd0c186a04e618955b640022e5fa8027a0e88408fd0fa257dd883a4fe236fbb5153ce42109a97b26791a05645365958c3309da9e10c8e6c50c9c9ef2180f326a0831351ec0219cc43f264b4f0ef015d52472dfc8a5b619d0f7ccb17a203c4fbfe1bca75b7942f918b7d25ab7e0784403ea525a7900fcaae30b235abce126ea75d561babf5bf4d8b55437823d67d8b72dc5d68c2366535bc22c1dcda9041ba456fccfc6c6d48c3dc597127924e291e7290ecd33210a0eb64bee13318efc46a7e135862a48839d95e5ffc43155632c359c0142c0905b3a42b876c35dc4d5ffae2d402ba811516b5344bec85815082c0754570457951a971efbcecedfa713b49445a1936b18c6bc418e1e955623f794a00151ff5df2c4475b971b06f8114b592391e31a482e7bd46be81b5e1de9cd292d6fadc445673566422a026f83cd56ab5d0eed0b1ee8d2c28dd3368b3f34592ae268c104ab88e8133b973ebb967551687e9ede9752095fb06e08741a0a52654d0d5434cd628f4c51b5a48f2f8ed8bb7da1b5ba354acf60659857bd232e9e86c355bb73d9ee7325eb04941f6c3e4c585a6598a0c11aac824fe8020544ece5d6651f4d31f706f2a5a5a4057b4e203af8417c639bf5f510355674f379515348c75e98e000488f8964348407fe3625c81b01b9f2bddbd6f7e0e92215e61f5dd1aef5c6eda91dc7bd4bababdbff3ddcd027922aded52a9338a18c66bbe3029e6936ca7836de9a52bb3b1b2399c29e51e70bd565aa85675c8d8b1c985c01b283cae10a3b4674632f070c60c8fb117f92644f7506ba10bfe454c8d7fc690602e8487ecf211ee4da81f3261e4d2ebe68ca3c7b332b33675e0e0bc0b1139e834c3040012f32823e59bb50fc332795cdcac46d51f2dd5d4b185444f5b4a3d0b57e2de9ca21bb6e701dcaa52d08099cb27f55655db4bc209b6a8a24bec03eacfeaa5882752de50f911456354b04025d6743e7d2cf7f36399995be5280852dca6f1f338f186d4bd2974102122ca2a9eaca63d1ad9bafb714688014aba8429751f5f879aae7c070bed05099b03e3d984346ec7adfe4cf9e9366979786a11f18674f8be121990c41c700c6c4428fe6bc19f9816c1d0049a073e0a3a11b1bd3b9b1d7ccf4f8e6be21f05c07b8f48885dd8b91123b16d02ddc8e62bd77b82e93cddf77fef700e196fc76f6e000000010000000298546d4206a7381d00000004016572d22cd05fd30a0472eb944484c6538c180b9fd6292eae83183adf6f739b8f9c5215d260996c5436d532883697d28c1548cea7446fb528d7150605a34fa60c3c88a062cacc7dab5536c61b6f9263b6d652dfd4cb116c671ea0b6e9672bd5701daf0c47d9aa8480a8ed22833fcd7208392501306f8132dbe13cd1c1ea2972a99bd4e5a433770cece436e07c1670f68a6aa5a4e45fecb7130c86a0359d21d3d9e1686bf866d4e80e4e72657adc50c4f08b4db4c98575c4bc8cc2efd583bb88420097b022930d402e13a805d3ce106f76219056bf4273367e98975a078943af5be3f0de8f6944c4c9ead7a9e6fb25fd9b862ca79c9e78e29015b3bf2913a242e327f1f3e50a24a44f36e82360deadc8193d364313a9ca5c5c94c2c5b42f84bc185d08d583c0712d5383191a07e0d1c9bc0f2e447ae765b4e9c4f57a88d688f882cc1c724f0ccc4a9f60419fe1fc35ec68c67a9e6c0bec608892c4fe2692c18b4fe8c58a4917431bdc8ed75738b476c71619e4e8a48053281162fff034cd130b0b9700a716ead05b3b5e4455b367a2df49a6967675315eeab27ea0f052b55faf9ba235d27965752bfdad7cbaf8938a1577cc697ae078898f4fb012027d3262cd78faad2fea86b4b861637c0bec3e79d0f94aad2a3630552d6fc8924a33346f40856b33ff89a9f3c2cd9d34c9883a341be8a05a2ea3838b71391b35ff4ac6334cb94440879f335793f4222139a547003cfc9b8b2b4cfa5aa2c59fd29591d74c711363970654c7eee738836d0bc55146f4ae9d352d5ec51ed721ddf37bcedf0f0cd1349501fcc6c13dd294d9d082974d3aa3b3a06e421e7db3ddc996b9d9902acf216d5ee4daf50e165131597d56826973c22b0a20cf82f6b21a3b87f376afe4f8c5006dba77b0fc77d33b8db36004d3667f372a93afdbc00a2fe789a41786269fcfc1c648faf35d31bcbf268204828e135089f03748dd40f02fe58464411d5a771c290273186bb3e6894c79234c92841bdfd331042a1c4116b5b65a33cd13fcec9db22821a879368a2d60feaa42ea5802f9ea2675349aa77e0b8d3125b7416e5ed7048f5200000003650a3f6843c439bc88a6469704c31a01d161dd650ca6a89f0410bfbb63952ea1a7f1a9e1b3e81a5a282025e542d61c97f72e2d4859bf995e1c0cd9bb641b3b5e72065b81b72dc3cb7df2a60707dd69f02bd6b97291d6582c67ff4dea457677bd1793f8b6f37347952fc71b17be0e34fb9ef3dcf7fee3d4c6b2cf6a53def14549954f3bbbe2888bad4ac02fa7af2acb439d10040be49c5c346b97e9c68b61cf1f2e18d9ac6ea8b783bd5c67852e7880edfb01ec5e80ebc4ab10d02b224002b6dedbd852aabf437b568b8167fdbde26b2308feb258c6bde03cf92ec741a4ba566af8b4c049ecff88c56b00df17930f774f5ff50c0599e4b658292eeacebac30c9aa28ce4fffce5fafbcc36e26c9cfbd9790a43ced16097d6d8f0aee95cc33892d66d4daf15829e90eeea71e2f8c1230a02de564a990c15c778a37de35a91cca54b9adc4b494f9142f3031b55f2c8a5f4b9bcbcb7f9183cf76efd3abbfa7f3af26553e366c8c800ee91c614e07289adb56845ba93210e60c3ee614a0654d8c6f2e71e242a41dc747139a9339d338c531caf5644fadf7b7d6f30d56b97ed913be808205786c8e0622af05d9bd2cb6bde5190f10affad91a93ca57baed47f0d5a9c7dab47dc6bee4c32f86a3baa3d1bfcec57eddbdf2805a896152d5189f9c2790077f2ce4fec62132c972069e1d185b724482a5fb04d4d8922900c123637c32987751ff072fbe56f0c2ba1f97cdb4470dc7c3ea64c5ed2d6e457ae1acbe5ed287bfd68f67e4c8bb944cb158bc22d27a0a711e780189e87e5b734ed4c4d4f088bc483000000105109241145a2cf379190b9cebc859009b8965b85b6f7b2105db0c2228fda3f3709ffcf9943e2e680151a3cd7b1353e41328f757d0b3dec2abcbb044d458c5bdf000000088477e40c0d30bd1b8f8f5a7a83a6c253663d0128b341fb7bb032295ca22e1af40000003800000002000000020000002000000040000000020000003000000060000000050104f037985691afaadaff0ec52e49513edb97f98c7002898bfe1dd840b8b25cbe0d469c6a4c84c56c86931aeb48706ba246c2ab595967ea4e1497c29e1c63e27e08264bdf33ce3fa000a51bb3cc4b967d1f0ca508ab8bf19e87f89553194935ae2ca4a18e7f943aed0cd056149a34c44a7e031fbc47dd0afdb0dea263b7ea7ce3c76b25eed0b1ade60b33a4d39043c4d1f21f6db5afcaa461e4ccba45d8d692ed8f4751b0433768843b06c860f756d94cfa965adc0336c206476a58a81fd36b36012c557882eccb0309a0aea8331b646717726cba3115d987088eae3abcb5f32511dc63a8022d62185df14117fc5214bb00a77f73a7fbe2ae5325c942e7581c8508b1d79c965694e51086079210aa4ea66dfa5fee7302320c18cbbaa90df8298519b4d8dfeee7de118ae89f31f220dd79316a1159a87697f19a9a91e80ad6397af5a529b7cc60912fb0eb181ff32d56980b288ac38ba71d8d56eca1701cf964a02688782e7fddae0042ee1006c2a93f881df12e8609dd30f14e1b1b5ba15533c5ab00d4ff31a4035d09de31de92ae862c9d14e686a3bb42cb8d8b10574c39ff7cf9dc5b3e8d83da95f680936e2c6e6125da3e18dddef0254571b80f38a67c2cf1d0e52b9f2491c5a22ab519e8739077d3567bf9b3c1c9cf9fa74fa152c178d5623fb58f565eb891f726508c223c1a8ab001729fc51fc70e6edcc4f3f178142179453c7d7e7c5d41038e6a26679b151819d2eb9e6e0b9344a03f2de21022902e984f5679fa214b49c1be188793080f699a162edecfa644c2d6f1a9884b69c3ef6bc79500f336133e1cdeeb81c5a2a02fc7ea9efd36f49dbda62f108dabc7cea170efcd95251cdc1b9de25fb43bf76b250afc9ca51e4f040b79f57516be2e5603bc5df37ccf11eb27552fc47987e29685acad7097b1c713faf30c140e7a38d00cdc2a7fedcb78da6387c2b999115ef5ea7ef06ff5b04dd0362cbf304bf9248fd479ff6a23d59bf4025fd968f6557c297f869439ed1a997c0b62172a23ef0cfcdab04ee2588bb6f524b3305696b7b6106f774d8699323b17f894e136384f5ac8d636d0a393007fd4ab7f419b1366eb5d1810fe49b08265edd7c1ff06e6cc16e0ae81e07b8172f1fd619e84ddb20d36ec4e6cc253279d6066300bf4fb9c93d5a58bf06ab5646a886941410f79b09078a21987fbc11a90b75d78b40f6a72c27a0f61a317c3bae33a11c2985decf36855a91ad0af51015cdd2746e665de4ff751e323a7220df03b6fbad0a6381cdcd78e74d0187d8511cdd6bd15a400805865502faea0574e2d1f5634c6217d4b43a499dbe3bdd396872d3831519d30873e16b5c56370f9958bc600000001000000023ad756e99597d2240000000401e731c4a3dd4b75e4097419206128e164a9078a9535ae417b154cc28cbb7b5cfea41d69a33094dfba26bf1fe08ebf9e322f90953d3134dfd2afb4718f95fae9581bb6cc388e296f3027f8294fcf45eb3bff0cb530968b204eb975dd92ca356821c75d449de7a770e08b3d6e40c4b69142259c74289e64e2d28bd170ad22a4ce32eadb13a9860c596b2dfa42b5fa76ef00107e1f868ba1414f1701b7b90f0c3303696342dfb07a38207a057455101a67f8ba8c262ac7540508f0c41ef13d2deeeb0000d5fd6dd1025a756fcb498ec451d5f518a2e738553519c5cdb089267bc6a192c120349fa55b27c0ca336b376e28f96d1edeac5b5ea3b1453d783714f708a807432a6bbef6c46bef1b7b504bb34b40568870068fc7a6bf033c759d416399e87f1d57752b52df58c2a7f1f625930d675a50590b3c812f1c693134ba50d2c68880aba6938f4ac903d7873070cd3f26e2f58cd6606b9487be1faa82b2a577921de9a72362172ab45a6b2fb7855249b153c1aa3f85ab7fe5ec7480b22ca3bceaa2e600bd9520ed0687058b61f32a5637d3404146139ecdb3262e723762a2d0c703512b6c234775f5c32bcea66c0228c5d0f50f3e7931345480da59ce35ef8d91e8585c7a08f2058aa7f08c7dc6a68c740a9b4beb6e563cb826570d29d84b9ffc9beccf0fbc7c3672240ed416cef6bf798f60e1622e1be6680b62b28fcc1e1f8a75c16372cc48b138db4debc065e67978da9859580b33341a91098ac3d614eb119c923cad84ac9f22d431d31f35fe2132ba48ecdac363633762ef8e3c463a09e3fae2c500d96a4acbc60bce03f834350d32d715b19eff0887db5b45ba3a5661c01529852f6d513f51facf67795d9e6be0f24658b3c41b4b99eae196ca910e79e2dea0fdc85cfb14b606fe787ed5b814d4ca8b5d238c708b7da8a9aea35100fb41c85b63f6baf0da6f07fe2bfccbeaab58824e5f1ddc5fd7d6eb84813470e5eabae3390b781bb853fb1c721efbc694d9a379fa3b0329f8b35f19db00e22450ecc106e865468ec634fc3e5a5bc6a68fd1d8e3695b463c643d5e5e024f6cfb987a29ce5dd5d200000003650a3f6843c439bc88a6469704c31a01d161dd650ca6a89f0410bfbb63952ea1a7f1a9e1b3e81a5a282025e542d61c97f72e2d4859bf995e1c0cd9bb641b3b5e72065b81b72dc3cb7df2a60707dd69f02bd6b97291d6582c67ff4dea457677bd1793f8b6f37347952fc71b17be0e34fb9ef3dcf7fee3d4c6b2cf6a53def14549954f3bbbe2888bad4ac02fa7af2acb439d10040be49c5c346b97e9c68b61cf1f2e18d9ac6ea8b783bd5c67852e7880edfb01ec5e80ebc4ab10d02b224002b6de2fe811ae1044fe9e0a607581531594fa5901c46379ae95a72f6d2b9357fc991ba69f36d4971ed931a133db25034e6dbd68fda45321a957b5b951b7e4659debe41da76b2952b3a87c33253c932fc6b46b6a1895e70108ae4512fdc56882295e34043f43436416ccd0a092abed68a8322d90e63bd75e3a0850d8820669eeed1f2ad6de87b9cca5717e5e3790c4394a8ef5834730680fbec470c82b413dabc81a746292c08cfebe87380a9ffd2f3941f68d816ef472cf1bc41835d7532a12b4f43a5b2111f768b8f4d0beddbfd560df684ce5dc92c19def3ecdc6269838457b266c65df351fbe26c9b1363636078821190018daf13d8899f0bc48541fd22976291a017f692cd83ffbcf1ec15735e9d415b13b2ba2780e2dc6e84a748b53bee8a4562cf8a3ab27e20973cf35a779583cdb6238674e04607c846657db501b530f73c0f317a346f354cf4466e5dfb3c08423293b1b749acfaf9e15c32833bf6975e45d0b79f1d1ed76f276b61a509a2512d63fc1d85c755eb5fac8fe045a3fb3142dc7000000100d5f0c1f9305da166855eea2535ccea542dfbc2fa7978e8d5010d5718188baf4a3b2f4332272135d70da791eb891b357612cf215197177699c3f8f266eb6ed780000000830112745508d49983b5c3891377786142a8b39ef28179751438fe5613dcca79e";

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
