// harmos-kun-rs/src/batched.rs
//! B3-M2/M3 — L1 multi-trace batched FRI with configurable fold factor.
//! Mirror of harmos.lib.kun.batched — byte-identical serialization (wire v2).
//! R2: rho/alpha are F_{p^11} 11-tuples (tag v3); fold + combine run in the
//! extension and project to coeff 0, so the wire stays base-field.
pub const P: u64 = 2_130_706_433;
pub const BITS_PER_QUERY: usize = 30;
pub const DEFAULT_TARGET_BITS: usize = 240;

pub fn derived_q(target_bits: usize) -> usize {
    assert!(target_bits >= 1, "target_bits must be >= 1");
    (target_bits + BITS_PER_QUERY - 1) / BITS_PER_QUERY
}

const TAG_LEAF0: &[u8] = b"kun/batch/leaf0/v1\x00";
const TAG_LEAFK: &[u8] = b"kun/batch/leafk/v1\x00";
const SIDE_L: u8 = 0;
const SIDE_R: u8 = 1;
const SIDE_P: u8 = 2;

const K512: [u64; 80] = [
    0x428a2f98d728ae22, 0x7137449123ef65cd, 0xb5c0fbcfec4d3b2f, 0xe9b5dba58189dbbc,
    0x3956c25bf348b538, 0x59f111f1b605d019, 0x923f82a4af194f9b, 0xab1c5ed5da6d8118,
    0xd807aa98a3030242, 0x12835b0145706fbe, 0x243185be4ee4b28c, 0x550c7dc3d5ffb4e2,
    0x72be5d74f27b896f, 0x80deb1fe3b1696b1, 0x9bdc06a725c71235, 0xc19bf174cf692694,
    0xe49b69c19ef14ad2, 0xefbe4786384f25e3, 0x0fc19dc68b8cd5b5, 0x240ca1cc77ac9c65,
    0x2de92c6f592b0275, 0x4a7484aa6ea6e483, 0x5cb0a9dcbd41fbd4, 0x76f988da831153b5,
    0x983e5152ee66dfab, 0xa831c66d2db43210, 0xb00327c898fb213f, 0xbf597fc7beef0ee4,
    0xc6e00bf33da88fc2, 0xd5a79147930aa725, 0x06ca6351e003826f, 0x142929670a0e6e70,
    0x27b70a8546d22ffc, 0x2e1b21385c26c926, 0x4d2c6dfc5ac42aed, 0x53380d139d95b3df,
    0x650a73548baf63de, 0x766a0abb3c77b2a8, 0x81c2c92e47edaee6, 0x92722c851482353b,
    0xa2bfe8a14cf10364, 0xa81a664bbc423001, 0xc24b8b70d0f89791, 0xc76c51a30654be30,
    0xd192e819d6ef5218, 0xd69906245565a910, 0xf40e35855771202a, 0x106aa07032bbd1b8,
    0x19a4c116b8d2d0c8, 0x1e376c085141ab53, 0x2748774cdf8eeb99, 0x34b0bcb5e19b48a8,
    0x391c0cb3c5c95a63, 0x4ed8aa4ae3418acb, 0x5b9cca4f7763e373, 0x682e6ff3d6b2b8a3,
    0x748f82ee5defb2fc, 0x78a5636f43172f60, 0x84c87814a1f0ab72, 0x8cc702081a6439ec,
    0x90befffa23631e28, 0xa4506cebde82bde9, 0xbef9a3f7b2c67915, 0xc67178f2e372532b,
    0xca273eceea26619c, 0xd186b8c721c0c207, 0xeada7dd6cde0eb1e, 0xf57d4f7fee6ed178,
    0x06f067aa72176fba, 0x0a637dc5a2c898a6, 0x113f9804bef90dae, 0x1b710b35131c471b,
    0x28db77f523047d84, 0x32caab7b40c72493, 0x3c9ebe0a15c9bebc, 0x431d67c49c100d4c,
    0x4cc5d4becb3e42b6, 0x597f299cfc657e2a, 0x5fcb6fab3ad6faec, 0x6c44198c4a475817,
];

pub fn sha512(msg: &[u8]) -> [u8; 64] {
    const H0: [u64; 8] = [
        0x6a09e667f3bcc908, 0xbb67ae8584caa73b, 0x3c6ef372fe94f82b, 0xa54ff53a5f1d36f1,
        0x510e527fade682d1, 0x9b05688c2b3e6c1f, 0x1f83d9abfb41bd6b, 0x5be0cd19137e2179,
    ];
    let rotr = |x: u64, n: u32| x.rotate_right(n);
    let mut h = H0;
    let bitlen = (msg.len() as u128) * 8;
    let mut data = msg.to_vec();
    data.push(0x80);
    while data.len() % 128 != 112 { data.push(0); }
    data.extend_from_slice(&bitlen.to_be_bytes());
    for block in data.chunks(128) {
        let mut w = [0u64; 80];
        for i in 0..16 { w[i] = u64::from_be_bytes(block[i * 8..i * 8 + 8].try_into().unwrap()); }
        for i in 16..80 {
            let s0 = rotr(w[i - 15], 1) ^ rotr(w[i - 15], 8) ^ (w[i - 15] >> 7);
            let s1 = rotr(w[i - 2], 19) ^ rotr(w[i - 2], 61) ^ (w[i - 2] >> 6);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let mut v = h;
        for i in 0..80 {
            let s1f = rotr(v[4], 14) ^ rotr(v[4], 18) ^ rotr(v[4], 41);
            let ch = (v[4] & v[5]) ^ ((!v[4]) & v[6]);
            let t1 = v[7].wrapping_add(s1f).wrapping_add(ch).wrapping_add(K512[i]).wrapping_add(w[i]);
            let s0f = rotr(v[0], 28) ^ rotr(v[0], 34) ^ rotr(v[0], 39);
            let maj = (v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]);
            let t2 = s0f.wrapping_add(maj);
            v[7] = v[6]; v[6] = v[5]; v[5] = v[4];
            v[4] = v[3].wrapping_add(t1);
            v[3] = v[2]; v[2] = v[1]; v[1] = v[0];
            v[0] = t1.wrapping_add(t2);
        }
        for i in 0..8 { h[i] = h[i].wrapping_add(v[i]); }
    }
    let mut out = [0u8; 64];
    for i in 0..8 { out[i * 8..i * 8 + 8].copy_from_slice(&h[i].to_be_bytes()); }
    out
}

const WIDE_A: &[u8] = b"KUN-FRI-WIDE-A-V1";
const WIDE_B: &[u8] = b"KUN-FRI-WIDE-B-V1";

/// R4: 1024-bit domain-separated digest, two SHA-512 calls.
pub fn wide_sha(b: &[u8]) -> [u8; 128] {
    let mut buf = Vec::with_capacity(WIDE_A.len() + b.len());
    buf.extend_from_slice(WIDE_A);
    buf.extend_from_slice(b);
    let a = sha512(&buf);
    let mut buf2 = Vec::with_capacity(WIDE_B.len() + b.len() + 64);
    buf2.extend_from_slice(WIDE_B);
    buf2.extend_from_slice(b);
    buf2.extend_from_slice(&a);
    let c = sha512(&buf2);
    let mut out = [0u8; 128];
    out[..64].copy_from_slice(&a);
    out[64..].copy_from_slice(&c);
    out
}

pub fn h(parts: &[&[u8]]) -> [u8; 128] {
    let mut buf = Vec::new();
    for p in parts { buf.extend_from_slice(p); }
    wide_sha(&buf)
}

fn enc(x: u64) -> [u8; 4] {
    debug_assert!(x < P, "element exceeds 4-byte wire encoding");
    (x as u32).to_le_bytes()
}

fn leaf0(payload: &[u64]) -> [u8; 128] {
    let mut buf = TAG_LEAF0.to_vec();
    for v in payload { buf.extend_from_slice(&enc(*v)); }
    wide_sha(&buf)
}

fn leafk(v: u64) -> [u8; 128] {
    let mut buf = TAG_LEAFK.to_vec();
    buf.extend_from_slice(&enc(v));
    wide_sha(&buf)
}

fn merkle_levels(leaves: &[[u8; 128]]) -> Vec<Vec<[u8; 128]>> {
    let mut levels = vec![leaves.to_vec()];
    while levels.last().unwrap().len() > 1 {
        let cur = levels.last().unwrap();
        let mut nxt = Vec::with_capacity((cur.len() + 1) / 2);
        let mut i = 0;
        while i + 1 < cur.len() {
            nxt.push(h(&[&cur[i][..], &cur[i + 1][..]]));
            i += 2;
        }
        if cur.len() % 2 == 1 { nxt.push(cur[cur.len() - 1]); }
        levels.push(nxt);
    }
    levels
}

fn range_path(stack: &[Vec<[u8; 128]>], base: usize, span: usize) -> Vec<(u8, [u8; 128])> {
    assert!(span.is_power_of_two() && span >= 1, "span must be power of two");
    assert!(base % span == 0, "base must be aligned to span");
    let level = span.trailing_zeros() as usize;
    let mut pos = base >> level;
    let mut entries = Vec::new();
    for cur in stack.iter().skip(level) {
        if cur.len() == 1 { break; }
        if pos % 2 == 0 {
            if pos + 1 < cur.len() { entries.push((SIDE_R, cur[pos + 1])); }
            else { entries.push((SIDE_P, cur[pos])); }
        } else {
            entries.push((SIDE_L, cur[pos - 1]));
        }
        pos >>= 1;
    }
    entries
}

fn verify_range(subtree: &[[u8; 128]], entries: &[(u8, [u8; 128])], root: &[u8; 128]) -> bool {
    let mut cur: Vec<[u8; 128]> = subtree.to_vec();
    while cur.len() > 1 {
        let mut nxt = Vec::with_capacity((cur.len() + 1) / 2);
        let mut i = 0;
        while i + 1 < cur.len() {
            nxt.push(h(&[&cur[i][..], &cur[i + 1][..]]));
            i += 2;
        }
        if cur.len() % 2 == 1 { nxt.push(cur[cur.len() - 1]); }
        cur = nxt;
    }
    let mut node = cur[0];
    for (side, sib) in entries {
        node = match *side {
            SIDE_L => h(&[&sib[..], &node[..]]),
            SIDE_R => h(&[&node[..], &sib[..]]),
            SIDE_P => node,
            _ => return false,
        };
    }
    node == *root
}

pub(crate) fn ext_mul11(a: [u64; 11], b: [u64; 11]) -> [u64; 11] {
    let p = P as u128;
    let mut d = [0u128; 21];
    for i in 0..11 {
        for j in 0..11 { d[i + j] = (d[i + j] + a[i] as u128 * b[j] as u128) % p; }
    }
    let mut c = [0u64; 21];
    for i in 0..21 { c[i] = (d[i] % p) as u64; }
    let mut deg = 20i64;
    while deg >= 11 {
        let coeff = c[deg as usize];
        if coeff != 0 {
            c[deg as usize] = 0;
            c[(deg - 1) as usize] = (c[(deg - 1) as usize] + P - coeff) % P;
            let sub = (4 * coeff) % P;
            c[(deg - 11) as usize] = (c[(deg - 11) as usize] + P - sub) % P;
        }
        deg -= 1;
    }
    let mut out = [0u64; 11];
    for i in 0..11 { out[i] = c[i]; }
    out
}

fn fold(vals: &[u64], alpha: [u64; 11], f: usize) -> Vec<u64> {
    assert!(vals.len() % f == 0, "fold requires level length divisible by f");
    vals.chunks(f)
        .map(|g| {
            let mut acc = [0u64; 11];
            let mut apow = [1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
            for v in g {
                let m = ext_mul11(apow, [*v, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
                for i in 0..11 { acc[i] = (acc[i] + m[i]) % P; }
                apow = ext_mul11(apow, alpha);
            }
            acc[0]
        })
        .collect()
}

fn combine_ext11(rho: [u64; 11], payload: &[u64]) -> u64 {
    let mut acc = [0u64; 11];
    let mut rpow = [1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    for v in payload {
        let m = ext_mul11(rpow, [*v, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
        for i in 0..11 { acc[i] = (acc[i] + m[i]) % P; }
        rpow = ext_mul11(rpow, rho);
    }
    acc[0]
}

fn query_indices(n0: usize, q: usize, transcript: &[u8]) -> Vec<usize> {
    assert!(q >= 1, "q must be >= 1");
    assert!(q <= n0, "q must not exceed n0: distinct query indices required");
    let mut idxs = Vec::new();
    let mut seen = std::collections::HashSet::new();
    let mut counter: u32 = 0;
    while idxs.len() < q {
        let cb = counter.to_be_bytes();
        let dg = h(&[transcript, &cb[..]]);
        for i in (0..64).step_by(4) {
            let v = (u32::from_be_bytes([dg[i], dg[i + 1], dg[i + 2], dg[i + 3]]) as usize) % n0;
            if seen.insert(v) {
                idxs.push(v);
                if idxs.len() == q { break; }
            }
        }
        counter += 1;
    }
    idxs
}

#[derive(Clone, Debug)]
pub struct LevelQuery { pub values: Vec<u64>, pub path: Vec<(u8, [u8; 128])> }

#[derive(Clone, Debug)]
pub struct QueryProof {
    pub idx0: usize,
    pub group0: Vec<Vec<u64>>,
    pub path0: Vec<(u8, [u8; 128])>,
    pub levels: Vec<LevelQuery>,
    pub chain_roots: Vec<[u8; 128]>,
    pub last_level: Vec<u64>,
    pub terminal_values: Vec<u64>,
}

#[derive(Clone, Debug)]
pub struct BatchedProof {
    pub trace_count: usize,
    pub n0: usize,
    pub final_size: usize,
    pub q: usize,
    pub fold_factor: usize,
    pub root0: [u8; 128],
    pub rho: u64,
    pub round_roots: Vec<[u8; 128]>,
    pub final_values: Vec<u64>,
    pub queries: Vec<QueryProof>,
}

fn decompose(n0: usize, final_size: usize, f: usize) -> usize {
    assert!(f >= 2 && f.is_power_of_two(), "fold must be power of two >= 2");
    assert!(n0.is_power_of_two() && final_size.is_power_of_two() && n0 > final_size, "bad domain");
    let mut x = n0 / final_size;
    let mut r = 0usize;
    while x > 1 {
        assert!(x % f == 0, "n0/final_size must be a power of fold factor");
        x /= f; r += 1;
    }
    assert!(x == 1 && r >= 2, "domain does not decompose (r >= 2 required)");
    r
}

fn checked_rounds(n0: usize, final_size: usize, f: usize) -> Option<usize> {
    if f < 2 || !f.is_power_of_two() { return None; }
    if n0 == 0 || final_size == 0 || !n0.is_power_of_two() || !final_size.is_power_of_two() || n0 <= final_size { return None; }
    if n0 % final_size != 0 { return None; }
    let mut x = n0 / final_size;
    let mut r = 0usize;
    while x > 1 {
        if x % f != 0 { return None; }
        x /= f; r += 1;
    }
    if r == 0 { return None; }
    Some(r)
}

pub fn prove(traces: &[Vec<u64>], n0: usize, final_size: usize, q: usize, fold_factor: usize) -> BatchedProof {
    let t_count = traces.len();
    let f = fold_factor;
    assert!(t_count > 0, "no traces");
    assert!(q >= 1, "q must be >= 1");
    assert!(q <= n0, "q must not exceed n0: K6-B1 requires q pairwise-distinct query indices");
    let r = decompose(n0, final_size, f);
    for tr in traces {
        assert_eq!(tr.len(), n0, "trace length mismatch");
        for v in tr { assert!(*v < P, "element out of field"); }
    }
    let leaves0: Vec<[u8; 128]> = (0..n0)
        .map(|i| leaf0(&traces.iter().map(|tr| tr[i]).collect::<Vec<_>>()))
        .collect();
    let stack0 = merkle_levels(&leaves0);
    let root0 = stack0.last().unwrap()[0];
    let rho = crate::challenge_sites_v3::rho_base_ext11(&root0);
    let mut combined = vec![0u64; n0];
    for i in 0..n0 {
        let col: Vec<u64> = traces.iter().map(|tr| tr[i]).collect();
        combined[i] = combine_ext11(rho, &col);
    }
    let mut val_levels = vec![combined];
    let mut roots = vec![root0];
    let mut stacks = vec![stack0];
    while val_levels.last().unwrap().len() > final_size {
        let k = (roots.len() - 1) as u32;
        let alpha = crate::challenge_sites_v3::alpha_ext11(roots.last().unwrap(), k as usize);
        let nxt = fold(val_levels.last().unwrap(), alpha, f);
        let leaves: Vec<[u8; 128]> = nxt.iter().map(|v| leafk(*v)).collect();
        let stk = merkle_levels(&leaves);
        roots.push(stk.last().unwrap()[0]);
        val_levels.push(nxt);
        stacks.push(stk);
    }
    let final_values = val_levels.last().unwrap().clone();
    let mut transcript = Vec::new();
    for rt in &roots { transcript.extend_from_slice(rt); }
    for v in &final_values { transcript.extend_from_slice(&enc(*v)); }
    let mut queries = Vec::new();
    for &idx0 in &query_indices(n0, q, &transcript) {
        let rho_q = crate::challenge_sites_v3::rho_q_ext11(&root0, idx0);
        let mut combined_q = vec![0u64; n0];
        for i in 0..n0 {
            let col: Vec<u64> = traces.iter().map(|tr| tr[i]).collect();
            combined_q[i] = combine_ext11(rho_q, &col);
        }
        let mut chain_levels_q = vec![combined_q];
        let mut chain_roots_q = vec![root0];
        let mut chain_stacks_q = vec![stacks[0].clone()];
        while chain_levels_q.last().unwrap().len() > final_size {
            let ck = (chain_roots_q.len() - 1) as u32;
            let alpha_q = crate::challenge_sites_v3::alpha_ext11(chain_roots_q.last().unwrap(), ck as usize);
            let nxt_q = fold(chain_levels_q.last().unwrap(), alpha_q, f);
            let leaves_q: Vec<[u8; 128]> = nxt_q.iter().map(|v| leafk(*v)).collect();
            let stk_q = merkle_levels(&leaves_q);
            chain_roots_q.push(stk_q.last().unwrap()[0]);
            chain_levels_q.push(nxt_q);
            chain_stacks_q.push(stk_q);
        }
        let mut i = idx0;
        let base0 = (i / f) * f;
        let group0: Vec<Vec<u64>> = (0..f)
            .map(|j| traces.iter().map(|tr| tr[base0 + j]).collect())
            .collect();
        let path0 = range_path(&stacks[0], base0, f);
        let mut lqs = Vec::new();
        // Phase 1: sampled levels k = 1..r-2, then the FULL last two levels.
        let levels_to_disclose = chain_levels_q.len().saturating_sub(2);
        for k in 1..levels_to_disclose {
            i /= f;
            let base_k = (i / f) * f;
            let vl = &chain_levels_q[k];
            lqs.push(LevelQuery {
                values: vl[base_k..base_k + f].to_vec(),
                path: range_path(&chain_stacks_q[k], base_k, f),
            });
        }
        let last_level = chain_levels_q[chain_levels_q.len() - 2].clone();
        let terminal_values = chain_levels_q.last().unwrap().clone();
        queries.push(QueryProof {
            idx0, group0, path0, levels: lqs,
            chain_roots: chain_roots_q[..r].to_vec(), last_level, terminal_values,
        });
    }
    BatchedProof {
        trace_count: t_count, n0, final_size, q, fold_factor: f, root0,
        rho: rho[0], round_roots: vec![*roots.last().unwrap()], final_values, queries,
    }
}

pub fn verify(pr: &BatchedProof) -> bool {
    let f = pr.fold_factor;
    let t_count = pr.trace_count;
    if f < 2 || !f.is_power_of_two() { return false; }
    if pr.final_values.len() != pr.final_size { return false; }
    if pr.final_values.iter().any(|v| *v >= P) { return false; }
    if pr.queries.len() != pr.q { return false; }
    {
        let mut seen_idx: std::collections::HashSet<usize> = std::collections::HashSet::new();
        for qp in &pr.queries { if !seen_idx.insert(qp.idx0) { return false; } }
    }
    let r = match checked_rounds(pr.n0, pr.final_size, f) { Some(v) => v, None => return false };
    if pr.round_roots.len() != 1 { return false; }
    let final_root = pr.round_roots.last().unwrap();
    let rho_ext = crate::challenge_sites_v3::rho_base_ext11(&pr.root0);
    if pr.rho != rho_ext[0] { return false; }
    let fin_leaves: Vec<[u8; 128]> = pr.final_values.iter().map(|v| leafk(*v)).collect();
    if merkle_levels(&fin_leaves).last().unwrap()[0] != *final_root { return false; }
    for qp in &pr.queries {
        if qp.idx0 >= pr.n0 { return false; }
        if qp.group0.len() != f || qp.group0.iter().any(|g| g.len() != t_count) { return false; }
        if qp.group0.iter().flatten().any(|v| *v >= P) { return false; }
        if qp.levels.len() + 2 != r { return false; }
        if qp.last_level.len() != pr.final_size * f { return false; }
        if qp.terminal_values.len() != pr.final_size { return false; }
        if qp.last_level.iter().any(|v| *v >= P) || qp.terminal_values.iter().any(|v| *v >= P) { return false; }
        if qp.chain_roots.len() != r { return false; }
        if qp.chain_roots[0] != pr.root0 { return false; }
        let rho_q = crate::challenge_sites_v3::rho_q_ext11(&pr.root0, qp.idx0);
        let combined: Vec<u64> = (0..f).map(|j| combine_ext11(rho_q, &qp.group0[j])).collect();
        let leaves0: Vec<[u8; 128]> = (0..f).map(|j| leaf0(&qp.group0[j])).collect();
        if !verify_range(&leaves0, &qp.path0, &pr.root0) { return false; }
        // Phase 1: full opening of the last two levels — root-check the
        // FULL last level, then fold it fully and require equality with
        // the FULL terminal (no terminal root is carried; the fold is
        // the authentication).
        {
            let ll_leaves: Vec<[u8; 128]> = qp.last_level.iter().map(|v| leafk(*v)).collect();
            if merkle_levels(&ll_leaves).last().unwrap()[0] != qp.chain_roots[r - 1] { return false; }
            let alpha_last = crate::challenge_sites_v3::alpha_ext11(&qp.chain_roots[r - 1], r - 1);
            if fold(&qp.last_level, alpha_last, f) != qp.terminal_values { return false; }
        }
        let mut i = qp.idx0;
        for k in 0..r - 1 {
            let vals: Vec<u64> = if k == 0 {
                combined.clone()
            } else {
                let lq = &qp.levels[k - 1];
                if lq.values.len() != f { return false; }
                if lq.values.iter().any(|v| *v >= P) { return false; }
                let leaves: Vec<[u8; 128]> = lq.values.iter().map(|v| leafk(*v)).collect();
                if !verify_range(&leaves, &lq.path, &qp.chain_roots[k]) { return false; }
                lq.values.clone()
            };
            let alpha_qk = crate::challenge_sites_v3::alpha_ext11(&qp.chain_roots[k], k);
            let mut expected = [0u64; 11];
            let mut apow = [1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
            for v in &vals {
                let m = ext_mul11(apow, [*v, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
                for i in 0..11 { expected[i] = (expected[i] + m[i]) % P; }
                apow = ext_mul11(apow, alpha_qk);
            }
            i /= f;
            if k + 1 < r - 1 {
                if expected[0] != qp.levels[k].values[i % f] as u64 { return false; }
            } else if expected[0] != qp.last_level[i] {
                return false;
            }
        }
    }
    true
}

pub fn serialize(pr: &BatchedProof) -> Vec<u8> {
    let mut o = Vec::new();
    o.extend_from_slice(&(pr.trace_count as u32).to_be_bytes());
    o.extend_from_slice(&(pr.n0 as u32).to_be_bytes());
    o.extend_from_slice(&(pr.final_size as u32).to_be_bytes());
    o.extend_from_slice(&(pr.q as u32).to_be_bytes());
    o.extend_from_slice(&(pr.fold_factor as u32).to_be_bytes());
    o.extend_from_slice(&pr.root0);
    o.extend_from_slice(&(pr.rho as u128).to_be_bytes());
    o.extend_from_slice(&(pr.queries.len() as u32).to_be_bytes());
    for qp in &pr.queries {
        o.extend_from_slice(&(qp.chain_roots.len() as u32).to_be_bytes());
        for cr in &qp.chain_roots { o.extend_from_slice(cr); }
        o.extend_from_slice(&(qp.last_level.len() as u32).to_be_bytes());
        for v in &qp.last_level { o.extend_from_slice(&enc(*v)); }
        o.extend_from_slice(&(qp.terminal_values.len() as u32).to_be_bytes());
        for v in &qp.terminal_values { o.extend_from_slice(&enc(*v)); }
    }
    let final_roots: Vec<[u8; 128]> = pr.round_roots.last().copied().into_iter().collect();
    o.extend_from_slice(&(final_roots.len() as u32).to_be_bytes());
    for rt in &final_roots { o.extend_from_slice(rt); }
    o.extend_from_slice(&(pr.final_values.len() as u32).to_be_bytes());
    for v in &pr.final_values { o.extend_from_slice(&enc(*v)); }
    o.extend_from_slice(&(pr.queries.len() as u32).to_be_bytes());
    for qp in &pr.queries {
        o.extend_from_slice(&(qp.idx0 as u32).to_be_bytes());
        o.extend_from_slice(&(qp.group0.len() as u32).to_be_bytes());
        for g in &qp.group0 {
            o.extend_from_slice(&(g.len() as u32).to_be_bytes());
            for v in g { o.extend_from_slice(&enc(*v)); }
        }
        o.extend_from_slice(&(qp.path0.len() as u32).to_be_bytes());
        for (side, sib) in &qp.path0 { o.push(*side); o.extend_from_slice(sib); }
        o.extend_from_slice(&(qp.levels.len() as u32).to_be_bytes());
        for lq in &qp.levels {
            o.extend_from_slice(&(lq.values.len() as u32).to_be_bytes());
            for v in &lq.values { o.extend_from_slice(&enc(*v)); }
            o.extend_from_slice(&(lq.path.len() as u32).to_be_bytes());
            for (side, sib) in &lq.path { o.push(*side); o.extend_from_slice(sib); }
        }
    }
    o
}

#[cfg(test)]
mod tests {
    use super::*;

#[allow(dead_code)]
const WIDE_A: &[u8] = b"KUN-FRI-WIDE-A-V1";
const WIDE_B: &[u8] = b"KUN-FRI-WIDE-B-V1";
#[allow(dead_code)]

pub fn wide_sha(b: &[u8]) -> [u8; 128] {
    let mut buf = Vec::with_capacity(WIDE_A.len() + b.len());
    buf.extend_from_slice(WIDE_A);
    buf.extend_from_slice(b);
    let a = sha512(&buf);
    let mut buf2 = Vec::with_capacity(WIDE_B.len() + b.len() + 64);
    buf2.extend_from_slice(WIDE_B);
    buf2.extend_from_slice(b);
    buf2.extend_from_slice(&a);
    let c = sha512(&buf2);
    let mut out = [0u8; 128];
    out[..64].copy_from_slice(&a);
    out[64..].copy_from_slice(&c);
    out
}
    #[test]
    fn sha512_known_vector() {
        let d = sha512(b"abc");
        let hex: String = d.iter().map(|b| format!("{:02x}", b)).collect();
        assert_eq!(hex, "ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f");
    }
    fn sample_traces() -> Vec<Vec<u64>> {
        (0..4).map(|t| (0..256).map(|i| ((i * 37 + t * 11) % P as usize) as u64).collect()).collect()
    }
    #[test]
    fn derived_q_matches_python_mirror() {
        assert_eq!(derived_q(240), 8);
        assert_eq!(derived_q(1), 1);
        assert_eq!(derived_q(30), 1);
        assert_eq!(derived_q(31), 2);
        assert_eq!(derived_q(300), 10);
    }
    #[test]
    fn roundtrip_fold2() {
        let pr = prove(&sample_traces(), 256, 16, 8, 2);
        assert!(verify(&pr));
    }
    #[test]
    fn roundtrip_fold4() {
        let pr = prove(&sample_traces(), 256, 16, 8, 4);
        assert!(verify(&pr));
    }
    #[test]
    fn tampered_final_rejected() {
        let mut pr = prove(&sample_traces(), 256, 16, 8, 4);
        pr.final_values[0] ^= 1;
        assert!(!verify(&pr));
    }
    #[test]
    fn tampered_group_rejected() {
        let mut pr = prove(&sample_traces(), 256, 16, 8, 4);
        pr.queries[0].group0[0][0] ^= 1;
        assert!(!verify(&pr));
    }
    #[test]
    fn tampered_level_values_rejected() {
        let mut pr = prove(&sample_traces(), 256, 16, 8, 4);
        pr.queries[0].last_level[0] ^= 1;
        assert!(!verify(&pr));
    }
}
