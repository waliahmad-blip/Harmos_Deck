//! KUN — FRI commitment layer (rec 7).
//!
//! Field: p = 3*2^30 + 1 (2-adicity 30), generator 5. Domains are
//! multiplicative subgroups of size 2^k. Folding:
//!
//! f_{i+1}(x^2) = (f_i(x) + f_i(-x))/2 + alpha_i (f_i(x) - f_i(-x))/(2x)
//!
//! with alpha_i derived by Fiat-Shamir from round i's Merkle root. Query
//! indices are FS-derived from all roots + the final layer, so proofs are
//! fully deterministic. Merkle leaves and nodes are SHA-512 with
//! domain-separated leaf/node prefixes.
//! Protocol notes: harmos-backend/docs/FRI.md.


#[allow(dead_code)]
const WIDE_A: &[u8] = b"KUN-FRI-WIDE-A-V1";
#[allow(dead_code)]
const WIDE_B: &[u8] = b"KUN-FRI-WIDE-B-V1";

/// R4: 1024-bit domain-separated digest. Two SHA-512 calls with distinct
/// internal domains. Collision resistance stays ~2^256 (SHA-512 birthday
/// on the first component binds); roots are 1024 bits.
fn wide_sha(b: &[u8]) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    crate::kun_digest::hash_digest(b, b"kun/fri/deep/v4")
}

pub const FP: u64 = 3_221_225_473;
pub const GEN: u64 = 5;
pub const HARMOS_TWO_ADICITY: usize = 30;
pub const KOALABEAR_P: u64 = 2_130_706_433;
pub const KOALABEAR_EXTENSION_DEGREE: usize = 11;
pub const KOALABEAR_EXTENSION_POLYNOMIAL: &str = "x^11 + x^10 + 4";
const LEAF_PREFIX: &[u8] = b"HARMOS-FRI-LEAF\x00";
const NODE_PREFIX: &[u8] = b"HARMOS-FRI-NODE\x00";
const ALPHA_PREFIX: &[u8] = b"HARMOS-FRI-ALPHA";
const QUERY_PREFIX: &[u8] = b"HARMOS-FRI-QUERY";

// ---------- field ----------
pub fn fp_add(a: u64, b: u64) -> u64 {
    let s = a + b;
    if s >= FP { s - FP } else { s }
}
pub fn fp_sub(a: u64, b: u64) -> u64 {
    if a >= b { a - b } else { a + FP - b }
}
pub fn fp_mul(a: u64, b: u64) -> u64 {
    (((a as u128) * (b as u128)) % (FP as u128)) as u64
}
pub fn fp_pow(mut base: u64, mut exp: u64) -> u64 {
    let mut acc = 1u64;
    while exp > 0 {
        if exp & 1 == 1 {
            acc = fp_mul(acc, base);
        }
        base = fp_mul(base, base);
        exp >>= 1;
    }
    acc
}
pub fn fp_inv(a: u64) -> u64 {
    fp_pow(a, FP - 2)
}
pub fn fp_from_bytes(b: &[u8]) -> u64 {
    let mut v = 0u64;
    for &byte in b {
        v = (v * 256 + byte as u64) % FP;
    }
    v
}

pub fn domain(size: usize) -> Vec<u64> {
    assert!(size.is_power_of_two() && size >= 2, "domain size must be a power of two >= 2");
    let omega = fp_pow(GEN, (FP - 1) / size as u64);
    (0..size).scan(1u64, |st, _| {
        let v = *st;
        *st = fp_mul(*st, omega);
        Some(v)
    }).collect()
}

// ---------- merkle ----------
pub fn leaf_hash(v: u64) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    // Python oracle (fri.py leaf_hash): 4-BE value encoding. The u64's
    // high bytes are zero; truncating to 4 keeps the hashed byte string
    // identical to the Python side (field elements < 2^32).
    let mut buf = Vec::with_capacity(LEAF_PREFIX.len() + 4);
    buf.extend_from_slice(LEAF_PREFIX);
    buf.extend_from_slice(&(v as u32).to_be_bytes());
    wide_sha(&buf)
}
fn node_hash(l: &[u8; crate::kun_digest::DIGEST_BYTES], r: &[u8; crate::kun_digest::DIGEST_BYTES]) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut buf = Vec::with_capacity(NODE_PREFIX.len() + 256);
    buf.extend_from_slice(NODE_PREFIX);
    buf.extend_from_slice(l);
    buf.extend_from_slice(r);
    wide_sha(&buf)
}
pub fn merkle_root(leaves: &[[u8; crate::kun_digest::DIGEST_BYTES]]) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut level: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = leaves.to_vec();
    while level.len() > 1 {
        let mut nxt = Vec::with_capacity(level.len() / 2);
        for pair in level.chunks(2) {
            nxt.push(node_hash(&pair[0], &pair[1]));
        }
        level = nxt;
    }
    level[0]
}
pub fn merkle_path(leaves: &[[u8; crate::kun_digest::DIGEST_BYTES]], index: usize) -> Vec<[u8; crate::kun_digest::DIGEST_BYTES]> {
    let mut path = Vec::new();
    let mut level: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = leaves.to_vec();
    let mut i = index;
    while level.len() > 1 {
        path.push(level[i ^ 1]);
        let mut nxt = Vec::with_capacity(level.len() / 2);
        for pair in level.chunks(2) {
            nxt.push(node_hash(&pair[0], &pair[1]));
        }
        level = nxt;
        i /= 2;
    }
    path
}
pub fn merkle_verify(
    root: &[u8; crate::kun_digest::DIGEST_BYTES],
    leaf: &[u8; crate::kun_digest::DIGEST_BYTES],
    index: usize,
    path: &[[u8; crate::kun_digest::DIGEST_BYTES]],
    count: usize,
) -> bool {
    if count < 2 || !count.is_power_of_two() || index >= count {
        return false;
    }
    if path.len() != count.trailing_zeros() as usize {
        return false;
    }
    let mut h = *leaf;
    let mut i = index;
    for sib in path {
        h = if i % 2 == 0 { node_hash(&h, sib) } else { node_hash(sib, &h) };
        i /= 2;
    }
    h == *root
}

// ---------- proof types ----------
#[derive(Debug, Clone, PartialEq)]
pub struct QueryRound {
    pub idx: usize,
    pub idx2: usize,
    pub v1: u64,
    pub v2: u64,
    pub path1: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
    pub path2: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
}

#[derive(Debug, Clone, PartialEq)]
pub struct FriProof {
    pub n0: usize,
    pub roots: Vec<[u8; crate::kun_digest::DIGEST_BYTES]>,
    pub final_values: [u64; 2],
    pub queries: Vec<Vec<QueryRound>>,
    // R5 DEEP-QIR: zero for plain proofs (byte-parity preserved).
    pub deep_s: usize,
    pub deep_evals: Vec<u64>,
    pub deep_statement: Vec<u8>,
    pub term_values: Vec<u64>,
    pub folded_values: Vec<u64>,
}

// ---------- fiat-shamir ----------
fn be4(v: usize) -> [u8; 4] {
    (v as u32).to_be_bytes()
}
fn fs_alpha(round: usize, root: &[u8; crate::kun_digest::DIGEST_BYTES]) -> u64 {
    let mut buf = ALPHA_PREFIX.to_vec();
    buf.extend_from_slice(&be4(round));
    buf.extend_from_slice(root);
    fp_from_bytes(&wide_sha(&buf))
}
fn query_seed(roots: &[[u8; crate::kun_digest::DIGEST_BYTES]], finals: &[u64; 2], n0: usize, q: usize) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut buf = QUERY_PREFIX.to_vec();
    for r in roots {
        buf.extend_from_slice(r);
    }
    buf.extend_from_slice(&(finals[0] as u32).to_be_bytes());
    buf.extend_from_slice(&(finals[1] as u32).to_be_bytes());
    buf.extend_from_slice(&be4(n0));
    buf.extend_from_slice(&be4(q));
    wide_sha(&buf)
}
fn query_index(seed: &[u8; crate::kun_digest::DIGEST_BYTES], t: usize, n0: usize) -> usize {
    let mut buf = seed.to_vec();
    buf.extend_from_slice(&be4(t));
    (fp_from_bytes(&wide_sha(&buf)) as usize) % n0
}

fn unbiased_query_index(seed: &[u8; crate::kun_digest::DIGEST_BYTES], t: usize, n0: usize) -> usize {
    let mut buf = seed.to_vec();
    buf.extend_from_slice(&be4(t));
    let digest = wide_sha(&buf);
    let mut acc: u128 = 0;
    for &byte in digest.iter() {
        acc = (acc * 256 + byte as u128) % n0 as u128;
    }
    acc as usize
}

fn config_query_seed(
    roots: &[[u8; crate::kun_digest::DIGEST_BYTES]],
    finals: &[u64; 2],
    n0: usize,
    q: usize,
    degree_bound: usize,
    blowup: usize,
) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut buf = QUERY_PREFIX.to_vec();
    for r in roots {
        buf.extend_from_slice(r);
    }
    buf.extend_from_slice(&(finals[0] as u32).to_be_bytes());
    buf.extend_from_slice(&(finals[1] as u32).to_be_bytes());
    buf.extend_from_slice(&be4(n0));
    buf.extend_from_slice(&be4(q));
    buf.extend_from_slice(&be4(degree_bound));
    buf.extend_from_slice(&be4(blowup));
    wide_sha(&buf)
}

// ---------- fold ----------
fn fold(v1: u64, v2: u64, x: u64, alpha: u64) -> u64 {
    let inv2 = fp_inv(2);
    let s = fp_add(v1, v2);
    let d = fp_sub(v1, v2);
    let inv2x = fp_inv(fp_mul(2, x));
    fp_add(fp_mul(s, inv2), fp_mul(alpha, fp_mul(d, inv2x)))
}

// ---------- raw / batching configuration (Python oracle: raw_config.py) ----------
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RawFriConfig {
    pub domain_size: usize,
    pub degree_bound: usize,
    pub blowup: usize,
    pub num_queries: usize,
    pub grinding_bits: usize,
    pub hash_bits: usize,
    pub field_prime: u64,
    pub two_adicity: usize,
    pub generator: u64,
}

impl RawFriConfig {
    pub fn new(
        domain_size: usize,
        degree_bound: usize,
        blowup: usize,
        num_queries: usize,
    ) -> Result<Self, String> {
        let cfg = Self {
            domain_size,
            degree_bound,
            blowup,
            num_queries,
            grinding_bits: 0,
            hash_bits: 256,
            field_prime: FP,
            two_adicity: HARMOS_TWO_ADICITY,
            generator: GEN,
        };
        cfg.validate()?;
        Ok(cfg)
    }

    pub fn validate(&self) -> Result<(), String> {
        if self.field_prime != FP {
            return Err("RawFriConfig is Harmos-field only".into());
        }
        if self.domain_size < 2 || !self.domain_size.is_power_of_two() {
            return Err(format!(
                "domain_size must be a power of two >= 2; got {}",
                self.domain_size
            ));
        }
        let max_domain = if self.two_adicity >= usize::BITS as usize {
            usize::MAX
        } else {
            1usize << self.two_adicity
        };
        if self.domain_size > max_domain {
            return Err("domain_size exceeds the Harmos-field two-adicity".into());
        }
        if self.degree_bound < 1 {
            return Err(format!(
                "degree_bound must be >= 1; got {}",
                self.degree_bound
            ));
        }
        if self.blowup < 1 || !self.blowup.is_power_of_two() {
            return Err(format!(
                "blowup must be a power of two >= 1; got {}",
                self.blowup
            ));
        }
        if self
            .blowup
            .checked_mul(self.degree_bound)
            .map_or(true, |need| self.domain_size < need)
        {
            return Err(format!(
                "domain_size {} < blowup*degree_bound {}*{}",
                self.domain_size, self.blowup, self.degree_bound
            ));
        }
        if self.num_queries < 1 {
            return Err(format!(
                "num_queries must be >= 1; got {}",
                self.num_queries
            ));
        }
        if self.grinding_bits != 0 {
            return Err(
                "raw grinding is not implemented in the raw path; grinding_bits must be 0".into(),
            );
        }
        if self.hash_bits == 0 {
            return Err(format!(
                "hash_bits must be positive; got {}",
                self.hash_bits
            ));
        }
        Ok(())
    }

    pub fn challenge_alphabet_bits(&self) -> f64 {
        (self.field_prime as f64).log2()
    }

    pub fn fs_bits(&self) -> f64 {
        self.challenge_alphabet_bits()
            + self.grinding_bits as f64
            - (self.num_queries as f64).log2()
    }

    pub fn commit_bits(&self) -> f64 {
        self.hash_bits as f64 - 2.0 * (self.num_queries as f64).log2()
    }

    pub fn proximity_bits(&self) -> Option<f64> {
        None
    }

    pub fn total_bits(&self) -> Result<f64, String> {
        Err("raw-layer figure UNESTABLISHED: proximity term not established".into())
    }
}

pub const CURRENT_RAW: RawFriConfig = RawFriConfig {
    domain_size: 256,
    degree_bound: 16,
    blowup: 16,
    num_queries: 51,
    grinding_bits: 0,
    hash_bits: 256,
    field_prime: FP,
    two_adicity: HARMOS_TWO_ADICITY,
    generator: GEN,
};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct BatchingConfig {
    pub field_prime: u64,
    pub extension_degree: usize,
    pub extension_polynomial: &'static str,
}

impl BatchingConfig {
    pub fn validate(&self) -> Result<(), String> {
        if self.field_prime != KOALABEAR_P {
            return Err("BatchingConfig is KoalaBear only".into());
        }
        if self.extension_degree != KOALABEAR_EXTENSION_DEGREE {
            return Err("BatchingConfig extension degree must be 11".into());
        }
        Ok(())
    }

    pub fn challenge_bits_exact(&self) -> f64 {
        self.extension_degree as f64 * (self.field_prime as f64).log2()
    }

    pub fn challenge_bits_floor(&self) -> usize {
        self.challenge_bits_exact().floor() as usize
    }
}

pub const CURRENT_BATCHING: BatchingConfig = BatchingConfig {
    field_prime: KOALABEAR_P,
    extension_degree: KOALABEAR_EXTENSION_DEGREE,
    extension_polynomial: KOALABEAR_EXTENSION_POLYNOMIAL,
};

// ---------- prover ----------
pub fn prove(evals: &[u64], num_queries: usize) -> Result<FriProof, String> {
    prove_impl(evals, num_queries, query_seed, query_index)
}

fn prove_impl(
    evals: &[u64],
    num_queries: usize,
    seed_fn: impl Fn(&[[u8; crate::kun_digest::DIGEST_BYTES]], &[u64; 2], usize, usize) -> [u8; crate::kun_digest::DIGEST_BYTES],
    index_fn: impl Fn(&[u8; crate::kun_digest::DIGEST_BYTES], usize, usize) -> usize,
) -> Result<FriProof, String> {
    let n0 = evals.len();
    if n0 < 2 || !n0.is_power_of_two() {
        return Err(format!("eval count must be a power of two >= 2; got {n0}"));
    }
    if num_queries < 1 {
        return Err(format!("num_queries must be >= 1; got {num_queries}"));
    }
    for v in evals {
        if *v >= FP {
            return Err(format!("evaluation {v} outside field"));
        }
    }

    // fold rounds, keeping every layer and its committed leaves
    let mut roots: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = Vec::new();
    let mut leaves_per_round: Vec<Vec<[u8; crate::kun_digest::DIGEST_BYTES]>> = Vec::new();
    let mut layers: Vec<Vec<u64>> = Vec::new();
    let mut cur: Vec<u64> = evals.to_vec();

    while cur.len() > 2 {
        let leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = cur.iter().map(|v| leaf_hash(*v)).collect();
        let root = merkle_root(&leaves);
        let round = roots.len();
        let alpha = fs_alpha(round, &root);
        let half = cur.len() / 2;
        let dom = domain(cur.len());
        let mut nxt = vec![0u64; half];
        for j in 0..half {
            nxt[j] = fold(cur[j], cur[j + half], dom[j], alpha);
        }
        roots.push(root);
        leaves_per_round.push(leaves);
        layers.push(cur.clone());
        cur = nxt;
    }
    let final_values = [cur[0], cur[1]];

    // fiat-shamir query indices
    let seed = seed_fn(&roots, &final_values, n0, num_queries);
    let mut queries: Vec<Vec<QueryRound>> = Vec::with_capacity(num_queries);
    for t in 0..num_queries {
        let mut j = index_fn(&seed, t, n0);
        let mut chain: Vec<QueryRound> = Vec::with_capacity(roots.len());
        for (i, leaves) in leaves_per_round.iter().enumerate() {
            let ni = n0 >> i;
            let half = ni / 2;
            let idx2 = (j + half) % ni;
            chain.push(QueryRound {
                idx: j,
                idx2,
                v1: layers[i][j],
                v2: layers[i][idx2],
                path1: merkle_path(leaves, j),
                path2: merkle_path(leaves, idx2),
            });
            j %= half;
        }
        queries.push(chain);
    }

    Ok(FriProof { n0, roots, final_values, queries, deep_s: 0, deep_evals: vec![], deep_statement: vec![], term_values: vec![], folded_values: vec![] })
}

// ---------- verifier ----------
pub fn verify(proof: &FriProof) -> Result<bool, String> {
    verify_with_config(proof, None)
}

fn verify_with_config(proof: &FriProof, config: Option<RawFriConfig>) -> Result<bool, String> {
    let n0 = proof.n0;
    if let Some(cfg) = config {
        if cfg.validate().is_err() {
            return Ok(false);
        }
        if cfg.domain_size != n0 || proof.queries.len() != cfg.num_queries {
            return Ok(false);
        }
        if cfg.degree_bound == 0 || cfg.blowup == 0 || cfg.grinding_bits != 0 {
            return Ok(false);
        }
        if cfg
            .blowup
            .checked_mul(cfg.degree_bound)
            .map_or(true, |need| n0 < need)
        {
            return Ok(false);
        }
    }
    if n0 < 2 || !n0.is_power_of_two() {
        return Err(format!("n0 must be a power of two >= 2; got {n0}"));
    }
    let rounds = n0.trailing_zeros() as usize - 1;
    if proof.roots.len() != rounds {
        return Ok(false);
    }
    if proof.queries.is_empty() {
        return Ok(false);
    }
    let q = proof.queries.len();
    for v in proof.final_values {
        if v >= FP {
            return Ok(false);
        }
    }

    if rounds == 0 {
        // n0 = 2: no folding rounds, no queries — field-range only.
        return Ok(proof.final_values.iter().all(|v| *v < FP));
    }

    // query indices must match the FS derivation
    let seed = if let Some(cfg) = config {
        config_query_seed(
            &proof.roots,
            &proof.final_values,
            n0,
            q,
            cfg.degree_bound,
            cfg.blowup,
        )
    } else {
        query_seed(&proof.roots, &proof.final_values, n0, q)
    };
    for (t, chain) in proof.queries.iter().enumerate() {
        if chain.len() != rounds {
            return Ok(false);
        }
        let expected_idx = if config.is_some() {
            unbiased_query_index(&seed, t, n0)
        } else {
            query_index(&seed, t, n0)
        };
        if chain[0].idx != expected_idx {
            return Ok(false);
        }
    }

    for chain in &proof.queries {
        for (i, qr) in chain.iter().enumerate() {
            let ni = n0 >> i;
            let half = ni / 2;
            if qr.idx >= ni || qr.idx2 != (qr.idx + half) % ni {
                return Ok(false);
            }
            if qr.v1 >= FP || qr.v2 >= FP {
                return Ok(false);
            }
            if !merkle_verify(
                &proof.roots[i],
                &leaf_hash(qr.v1),
                qr.idx,
                &qr.path1,
                ni,
            ) {
                return Ok(false);
            }
            if !merkle_verify(
                &proof.roots[i],
                &leaf_hash(qr.v2),
                qr.idx2,
                &qr.path2,
                ni,
            ) {
                return Ok(false);
            }
            let x = domain(ni)[qr.idx % half];
            let alpha = fs_alpha(i, &proof.roots[i]);
            // Orientation: restore (low, high) pair order — see Python twin.
            let (first, second) = if qr.idx < half {
                (qr.v1, qr.v2)
            } else {
                (qr.v2, qr.v1)
            };
            let predicted = fold(first, second, x, alpha);
            if i + 1 < chain.len() {
                let nxt_qr = &chain[i + 1];
                if nxt_qr.idx != qr.idx % half {
                    return Ok(false);
                }
                if nxt_qr.v1 != predicted {
                    return Ok(false);
                }
            } else {
                if proof.final_values[qr.idx % half] != predicted {
                    return Ok(false);
                }
            }
        }
    }
    Ok(true)
}


pub fn prove_configured(evals: &[u64], config: RawFriConfig) -> Result<FriProof, String> {
    config.validate()?;
    if config.grinding_bits != 0 {
        return Err("raw grinding not implemented; grinding_bits must be 0".into());
    }
    if evals.len() != config.domain_size {
        return Err(format!(
            "eval count {} != config domain_size {}",
            evals.len(),
            config.domain_size
        ));
    }
    if config
        .blowup
        .checked_mul(config.degree_bound)
        .map_or(true, |need| config.domain_size < need)
    {
        return Err("domain_size < blowup * degree_bound".into());
    }
    let coeffs = lagrange_coeffs(evals, config.domain_size);
    if coeffs[config.degree_bound..].iter().any(|c| *c != 0) {
        return Err(
            "evaluations are not evaluations of a polynomial of degree < degree_bound".into(),
        );
    }
    prove_impl(
        evals,
        config.num_queries,
        |roots, finals, n0, q| {
            config_query_seed(roots, finals, n0, q, config.degree_bound, config.blowup)
        },
        unbiased_query_index,
    )
}

pub fn verify_configured(proof: &FriProof, config: RawFriConfig) -> Result<bool, String> {
    if config.validate().is_err() {
        return Ok(false);
    }
    verify_with_config(proof, Some(config))
}

// ---------- R5: DEEP-QIR deep path (Python oracle: fri.py prove_deep/verify_deep) ----------
#[allow(dead_code)]
const DEEP_ALPHA_PREFIX: &[u8] = b"HARMOS-FRI-DEEP-ALPHA";
const DEEP_SEED_PREFIX: &[u8] = b"HARMOS-FRI-DEEP-SEED";
const DEEP_STATEMENT_PREFIX: &[u8] = b"HARMOS-FRI-DEEP-STATEMENT";

pub fn deep_statement_commitment(evals: &[u64]) -> [u8; crate::kun_digest::DIGEST_BYTES] {
    let mut buf = DEEP_STATEMENT_PREFIX.to_vec();
    for v in evals {
        buf.extend_from_slice(&leaf_hash(*v));
    }
    wide_sha(&buf)
}

pub fn lagrange_coeffs(evals: &[u64], n: usize) -> Vec<u64> {
    // Direct O(n^2) basis construction, mirrors Python _lagrange_coeffs.
    let dom = domain(n);
    let mut coeffs = vec![0u64; n];
    for j in 0..n {
        // numerator: prod_{k!=j} (x - w_k), ascending coeffs
        let mut num = vec![1u64];
        for k in 0..n {
            if k == j { continue; }
            let mut shifted = vec![0u64];
            shifted.extend_from_slice(&num);
            let wk = dom[k];
            for i in 0..num.len() + 1 {
                let a = shifted[i];
                let b = if i < num.len() { fp_mul(wk, num[i]) } else { 0 };
                shifted[i] = fp_sub(a, b);
            }
            num = shifted;
        }
        let mut denom = 1u64;
        for k in 0..n {
            if k != j {
                denom = fp_mul(denom, fp_sub(dom[j], dom[k]));
            }
        }
        let scale = fp_mul(evals[j], fp_inv(denom));
        for (i, c) in num.iter().enumerate() {
            coeffs[i] = fp_add(coeffs[i], fp_mul(*c, scale));
        }
    }
    coeffs
}

pub fn horner(coeffs: &[u64], x: u64) -> u64 {
    let mut acc = 0u64;
    for c in coeffs.iter().rev() {
        acc = fp_add(fp_mul(acc, x), *c);
    }
    acc
}

pub fn prove_deep(evals: &[u64], num_queries: usize, s: usize, statement_root: Option<&[u8]>) -> Result<FriProof, String> {
    let n0 = evals.len();
    if n0 < 2 || !n0.is_power_of_two() {
        return Err(format!("eval count must be a power of two >= 2; got {n0}"));
    }
    if s < 2 || !s.is_power_of_two() {
        return Err(format!("deep blowup s must be a power of two >= 2; got {s}"));
    }
    if num_queries < 1 {
        return Err("num_queries must be >= 1".into());
    }
    for v in evals {
        if *v >= FP {
            return Err(format!("evaluation {v} outside field"));
        }
    }
    if let Some(root) = statement_root {
        if root.len() != crate::kun_digest::DIGEST_BYTES {
            return Err(format!("statement_root must be 128 bytes; got {}", root.len()));
        }
        if deep_statement_commitment(evals).as_slice() != root {
            return Err("statement_root does not match deep_statement_commitment(evals)".into());
        }
    }
    let m = s * n0;
    let coeffs = lagrange_coeffs(evals, n0);
    let dom_e = domain(m);
    let lde: Vec<u64> = dom_e.iter().map(|w| horner(&coeffs, *w)).collect();
    let leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = lde.iter().map(|v| leaf_hash(*v)).collect();
    let root0 = merkle_root(&leaves);
    let mut roots = vec![root0];
    let mut leaves_per_round = vec![leaves];
    let mut layers = vec![lde.clone()];
    let mut cur: Vec<u64> = lde;
    while cur.len() > s {
        let i = roots.len();
        // Python oracle (prove_deep): roots pre-seeded with root0 (the LDE
        // column), i starts at 1, DEEP_ALPHA branch is dead. Fold round uses
        // fs_alpha(i, roots[i-1]). Each round's root commits the FOLD RESULT
        // (nxt), not the pre-fold column -- hashing cur would re-commit the
        // LDE as root1 and duplicate root0.
        let alpha = fs_alpha(i, &roots[i - 1]);
        let half = cur.len() / 2;
        let dom = domain(cur.len());
        let mut nxt = vec![0u64; half];
        for j in 0..half {
            nxt[j] = fold(cur[j], cur[j + half], dom[j], alpha);
        }
        let leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = nxt.iter().map(|v| leaf_hash(*v)).collect();
        let root = merkle_root(&leaves);
        roots.push(root);
        leaves_per_round.push(leaves);
        layers.push(nxt.clone());
        cur = nxt;
    }
    // DEEP terminal: f restricted to D_s, committed as its own root.
    let dom_s = domain(s);
    let term_values: Vec<u64> = dom_s.iter().map(|w| horner(&coeffs, *w)).collect();
    let term_leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = term_values.iter().map(|v| leaf_hash(*v)).collect();
    let term_root = merkle_root(&term_leaves);
    roots.push(term_root);
    let final_values = [term_values[0], term_values[1]];
    let folded_values = cur.clone();
    let mut seed_buf = DEEP_SEED_PREFIX.to_vec();
    if let Some(root) = statement_root { seed_buf.extend_from_slice(root); }
    for r in &roots { seed_buf.extend_from_slice(r); }
    for v in &term_values { seed_buf.extend_from_slice(&be4(*v as usize)); }
    seed_buf.extend_from_slice(&be4(n0));
    seed_buf.extend_from_slice(&be4(m));
    seed_buf.extend_from_slice(&be4(num_queries));
    let seed = wide_sha(&seed_buf);
    let mut queries: Vec<Vec<QueryRound>> = Vec::with_capacity(num_queries);
    for t in 0..num_queries {
        let mut j = unbiased_query_index(&seed, t, m);
        let mut chain: Vec<QueryRound> = Vec::with_capacity(roots.len() - 1);
        for (i, leaves) in leaves_per_round.iter().enumerate() {
            let ni = m >> i;
            let half = ni / 2;
            let idx2 = (j + half) % ni;
            chain.push(QueryRound {
                idx: j,
                idx2,
                v1: layers[i][j],
                v2: layers[i][idx2],
                path1: merkle_path(leaves, j),
                path2: merkle_path(leaves, idx2),
            });
            j %= half;
        }
        queries.push(chain);
    }
    Ok(FriProof {
        n0, roots, final_values, queries,
        deep_s: s,
        deep_evals: evals.to_vec(),
        deep_statement: statement_root.map(|r| r.to_vec()).unwrap_or_default(),
        term_values,
        folded_values,
    })
}

pub fn verify_deep(proof: &FriProof, min_queries: Option<usize>, statement_root: Option<&[u8]>) -> Result<bool, String> {
    if proof.deep_s < 2 || !proof.deep_s.is_power_of_two() {
        return Ok(false);
    }
    let s = proof.deep_s;
    let n0 = proof.n0;
    let m = s * n0;
    if n0 < 2 || !n0.is_power_of_two() {
        return Ok(false);
    }
    if proof.deep_evals.len() != n0 {
        return Ok(false);
    }
    if proof.term_values.len() != s {
        return Ok(false);
    }
    if proof.folded_values.len() != s {
        return Ok(false);
    }
    for v in &proof.deep_evals { if *v >= FP { return Ok(false); } }
    for v in &proof.term_values { if *v >= FP { return Ok(false); } }
    if let Some(root) = statement_root {
        if root.len() != crate::kun_digest::DIGEST_BYTES || proof.deep_statement != root {
            return Ok(false);
        }
        if deep_statement_commitment(&proof.deep_evals).as_slice() != root {
            return Ok(false);
        }
    } else if !proof.deep_statement.is_empty() {
        return Ok(false);
    }
    let fold_rounds = m.trailing_zeros() as usize - s.trailing_zeros() as usize + 1;
    if proof.roots.len() != fold_rounds + 1 {
        return Ok(false);
    }
    let q = proof.queries.len();
    if q < 1 { return Ok(false); }
    if let Some(mq) = min_queries { if q < mq { return Ok(false); } }
    // HARMOS A1: verifier-enforced query ceiling (mirror of fri_config.QUERY_CAP)
    { const QUERY_CAP_RS: usize = 4096; if q > QUERY_CAP_RS { return Ok(false); } }
    let coeffs = lagrange_coeffs(&proof.deep_evals, n0);
    let dom_e = domain(m);
    let dom_s = domain(s);
    for k in 0..s {
        if horner(&coeffs, dom_s[k]) != proof.term_values[k] {
            return Ok(false);
        }
    }
    let term_leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = proof.term_values.iter().map(|v| leaf_hash(*v)).collect();
    if merkle_root(&term_leaves) != *proof.roots.last().unwrap() {
        return Ok(false);
    }
    // §14: full opening of the folded size-s column (roots[-2]). All s
    // values must be equal — a paired check alone misses even
    // nonconstant terminals (e.g. x^(2*n0) folds to z^2).
    if proof.folded_values.iter().any(|v| *v != proof.folded_values[0]) {
        return Ok(false);
    }
    let folded_leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = proof.folded_values.iter().map(|v| leaf_hash(*v)).collect();
    if merkle_root(&folded_leaves) != proof.roots[proof.roots.len() - 2] {
        return Ok(false);
    }
    let mut seed_buf = DEEP_SEED_PREFIX.to_vec();
    if let Some(root) = statement_root { seed_buf.extend_from_slice(root); }
    for r in &proof.roots { seed_buf.extend_from_slice(r); }
    for v in &proof.term_values { seed_buf.extend_from_slice(&be4(*v as usize)); }
    seed_buf.extend_from_slice(&be4(n0));
    seed_buf.extend_from_slice(&be4(m));
    seed_buf.extend_from_slice(&be4(q));
    let seed = wide_sha(&seed_buf);
    for (t, chain) in proof.queries.iter().enumerate() {
        if chain.len() != fold_rounds { return Ok(false); }
        let z = unbiased_query_index(&seed, t, m);
        let qr0 = &chain[0];
        let half0 = m / 2;
        if qr0.idx != z || qr0.idx2 != (z + half0) % m { return Ok(false); }
        if !merkle_verify(&proof.roots[0], &leaf_hash(qr0.v1), z, &qr0.path1, m) {
            return Ok(false);
        }
        if qr0.v1 != horner(&coeffs, dom_e[z]) { return Ok(false); }
        if !merkle_verify(&proof.roots[0], &leaf_hash(qr0.v2), qr0.idx2, &qr0.path2, m) {
            return Ok(false);
        }
        if qr0.v2 != horner(&coeffs, dom_e[qr0.idx2]) { return Ok(false); }
    }
    for chain in &proof.queries {
        if chain.len() != fold_rounds { return Ok(false); }
        for (i, qr) in chain.iter().enumerate() {
            let ni = m >> i;
            let half = ni / 2;
            if qr.idx >= ni || qr.idx2 != (qr.idx + half) % ni { return Ok(false); }
            if qr.v1 >= FP || qr.v2 >= FP { return Ok(false); }
            if i > 0 {
                if !merkle_verify(&proof.roots[i], &leaf_hash(qr.v1), qr.idx, &qr.path1, ni) {
                    return Ok(false);
                }
                if !merkle_verify(&proof.roots[i], &leaf_hash(qr.v2), qr.idx2, &qr.path2, ni) {
                    return Ok(false);
                }
            }
            let x = domain(ni)[qr.idx % half];
            // Prover sequencing: fold round j uses fs_alpha(j+1, roots[j]).
            let alpha = fs_alpha(i + 1, &proof.roots[i]);
            let (first, second) = if qr.idx < half { (qr.v1, qr.v2) } else { (qr.v2, qr.v1) };
            let predicted = fold(first, second, x, alpha);
            if i + 1 < chain.len() {
                let nxt_qr = &chain[i + 1];
                if nxt_qr.idx != qr.idx % half { return Ok(false); }
                if nxt_qr.v1 != predicted { return Ok(false); }
            } else if qr.v1 != qr.v2 {
                // Terminal round: after log2(n0) folds the degree bound is
                // < 1, so the size-s folded column is constant. The two
                // openings must agree (Python twin: verify_deep).
                return Ok(false);
            }
        }
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use crate::sha512::sha512;
    use super::*;

    fn poly_evals(coeffs: &[u64], n: usize) -> Vec<u64> {
        let dom = domain(n);
        dom.iter()
            .map(|x| {
                let mut acc = 0u64;
                for c in coeffs.iter().rev() {
                    acc = fp_add(fp_mul(acc, *x), *c);
                }
                acc
            })
            .collect()
    }

    #[test]
    fn sha512_via_fri_dep() {
        assert!(!sha512(b"abc").is_empty());
    }

    #[test]
    fn domain_generator_order() {
        let n = 16;
        let dom = domain(n);
        assert_eq!(dom[0], 1);
        assert_eq!(dom[n / 2], FP - 1); // omega^{N/2} = -1
        let omega = dom[1];
        assert_eq!(fp_pow(omega, n as u64), 1);
    }

    #[test]
    fn merkle_tamper_detected() {
        let leaves: Vec<[u8; crate::kun_digest::DIGEST_BYTES]> = (0u64..8).map(leaf_hash).collect();
        let root = merkle_root(&leaves);
        let path = merkle_path(&leaves, 3);
        assert!(merkle_verify(&root, &leaves[3], 3, &path, 8));
        let forged = leaf_hash(999);
        assert!(!merkle_verify(&root, &forged, 3, &path, 8));
    }

    #[test]
    fn fri_accepts_valid_proof() {
        let evals = poly_evals(&[1, 2, 3, 4, 5, 6, 7, 8], 16);
        let proof = prove(&evals, 8).unwrap();
        assert!(verify(&proof).unwrap());
    }

    #[test]
    fn fri_deterministic() {
        let evals = poly_evals(&[3, 1, 4, 1, 5, 9, 2, 6], 16);
        let p1 = prove(&evals, 8).unwrap();
        let p2 = prove(&evals, 8).unwrap();
        assert_eq!(p1, p2);
    }

    #[test]
    fn fri_tampered_query_value_rejected() {
        let evals = poly_evals(&[1, 2, 3, 4, 5, 6, 7, 8], 16);
        let mut proof = prove(&evals, 8).unwrap();
        proof.queries[0][0].v1 = (proof.queries[0][0].v1 + 1) % FP;
        assert!(!verify(&proof).unwrap());
    }

    #[test]
    fn fri_tampered_final_rejected() {
        let evals = poly_evals(&[1, 2, 3, 4, 5, 6, 7, 8], 16);
        let mut proof = prove(&evals, 8).unwrap();
        proof.final_values[0] = (proof.final_values[0] + 1) % FP;
        assert!(!verify(&proof).unwrap());
    }

    #[test]
    fn fri_tampered_root_rejected() {
        let evals = poly_evals(&[1, 2, 3, 4, 5, 6, 7, 8], 16);
        let mut proof = prove(&evals, 8).unwrap();
        proof.roots[0][0] ^= 0xff;
        assert!(!verify(&proof).unwrap());
    }

    #[test]
    fn fri_n2_trivial() {
        let proof = prove(&[7u64, 42], 4).unwrap();
        assert!(proof.roots.is_empty());
        assert_eq!(proof.final_values, [7, 42]);
        assert!(verify(&proof).unwrap());
    }

    #[test]
    fn fri_bad_params_rejected() {
        assert!(prove(&[1, 2, 3], 4).is_err()); // not a power of two
        assert!(prove(&[1, 2], 0).is_err()); // no queries
        assert!(prove(&[FP, 2], 4).is_err()); // value outside field
    }

    #[test]
    fn fri_larger_domain() {
        let coeffs: Vec<u64> = (1u64..=64).collect();
        let evals = poly_evals(&coeffs, 256);
        let proof = prove(&evals, 16).unwrap();
        assert!(verify(&proof).unwrap());
    }

    #[test]
    fn raw_config_rejects_grinding_credit() {
        let cfg = RawFriConfig {
            domain_size: 256,
            degree_bound: 16,
            blowup: 16,
            num_queries: 51,
            grinding_bits: 24,
            hash_bits: 256,
            field_prime: FP,
            two_adicity: HARMOS_TWO_ADICITY,
            generator: GEN,
        };
        assert!(cfg.validate().is_err());
    }

    #[test]
    fn raw_config_rejects_domain_smaller_than_blowup_times_degree() {
        assert!(RawFriConfig::new(128, 16, 16, 51).is_err());
    }

    #[test]
    fn raw_config_challenge_alphabet_and_fs_arithmetic() {
        assert!((CURRENT_RAW.challenge_alphabet_bits() - 31.584962501169027).abs() < 1e-12);
        let expected_fs = 31.584962501169027 - (51f64).log2();
        assert!((CURRENT_RAW.fs_bits() - expected_fs).abs() < 1e-12);
        assert!(CURRENT_RAW.proximity_bits().is_none());
        assert!(CURRENT_RAW.total_bits().is_err());
    }

    #[test]
    fn batching_challenge_space_is_separate() {
        assert!((CURRENT_BATCHING.challenge_bits_exact() - 340.875531561941898).abs() < 1e-9);
        assert_eq!(CURRENT_BATCHING.challenge_bits_floor(), 340);
        assert!(CURRENT_BATCHING.validate().is_ok());
    }

    #[test]
    fn prove_configured_accepts_low_degree_and_verifies() {
        let evals = poly_evals(&[1, 2, 3, 5], 256);
        let proof = prove_configured(&evals, CURRENT_RAW).unwrap();
        assert!(verify_configured(&proof, CURRENT_RAW).unwrap());
    }

    #[test]
    fn prove_configured_rejects_high_degree_vector() {
        let coeffs: Vec<u64> = (1..=64).collect();
        let evals = poly_evals(&coeffs, 256);
        assert!(prove_configured(&evals, CURRENT_RAW).is_err());
    }

    #[test]
    fn verify_configured_rejects_query_count_mismatch() {
        let evals = poly_evals(&[1, 2, 3, 5], 256);
        let mut proof = prove_configured(&evals, CURRENT_RAW).unwrap();
        proof.queries.pop();
        assert!(!verify_configured(&proof, CURRENT_RAW).unwrap());
    }

    #[test]
    fn verify_configured_rejects_wrong_domain_config() {
        let evals = poly_evals(&[1, 2, 3, 5], 256);
        let proof = prove_configured(&evals, CURRENT_RAW).unwrap();
        let other = RawFriConfig::new(128, 8, 16, 51).unwrap();
        assert!(!verify_configured(&proof, other).unwrap());
    }

    #[test]
    fn unbiased_query_index_is_deterministic_and_in_range() {
        let seed = wide_sha(b"test");
        let first = unbiased_query_index(&seed, 0, 256);
        assert_eq!(first, unbiased_query_index(&seed, 0, 256));
        assert!(first < 256);
    }

    #[test]
    fn deep_roundtrip() {
        let evals = poly_evals(&[1, 2, 3, 5], 16);
        let proof = prove_deep(&evals, 8, 2, None).unwrap();
        assert!(verify_deep(&proof, None, None).unwrap());
    }

    #[test]
    fn deep_terminal_constancy_enforced() {
        let evals = poly_evals(&[1, 2, 3, 5], 16);
        let mut proof = prove_deep(&evals, 1, 2, None).unwrap();
        let last = proof.queries[0].len() - 1;
        proof.queries[0][last].v2 = (proof.queries[0][last].v2 + 1) % FP;
        assert!(!verify_deep(&proof, None, None).unwrap());
    }

    #[test]
    fn deep_statement_binding_roundtrip() {
        let evals = poly_evals(&[1, 2, 3, 5], 16);
        let root = deep_statement_commitment(&evals);
        let proof = prove_deep(&evals, 8, 2, Some(&root)).unwrap();
        assert!(verify_deep(&proof, None, Some(&root)).unwrap());
        assert!(!verify_deep(&proof, None, None).unwrap());
        let mut wrong = root;
        wrong[0] ^= 1;
        assert!(!verify_deep(&proof, None, Some(&wrong)).unwrap());
        assert!(prove_deep(&evals, 8, 2, Some(&wrong)).is_err());
    }
    #[test]
    fn deep_folded_opening_carried_and_constant() {
        let evals = poly_evals(&[3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9, 3], 16);
        let proof = prove_deep(&evals, 2, 16, None).unwrap();
        assert_eq!(proof.folded_values.len(), 16);
        assert!(proof.folded_values.iter().all(|v| *v == proof.folded_values[0]));
        assert!(verify_deep(&proof, None, None).unwrap());
    }

    #[test]
    fn deep_folded_opening_rejects_nonconstant() {
        let evals = poly_evals(&[3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9, 3], 16);
        let mut proof = prove_deep(&evals, 2, 16, None).unwrap();
        proof.folded_values[1] = (proof.folded_values[1] + 1) % FP;
        assert!(!verify_deep(&proof, None, None).unwrap());
    }

    #[test]
    fn deep_folded_opening_rejects_wrong_root() {
        let evals = poly_evals(&[3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9, 3], 16);
        let mut proof = prove_deep(&evals, 2, 16, None).unwrap();
        for v in proof.folded_values.iter_mut() {
            *v = (*v + 1) % FP;
        }
        assert!(!verify_deep(&proof, None, None).unwrap());
    }

}
