//! B3-M5 — one-level recursion scaffold. Mirror of harmos.lib.kun.recursion.
//! Byte-identical statement/certificate serialization; verify rebuilds the
//! fold-chain R1CS and checks bindings + satisfaction.

use crate::batched::{h, P};
use crate::batched_r1cs::{build_cs, satisfy};

pub const TAG_STMT: &[u8] = b"kun/recur/stmt/v1\x00";

fn fs_challenge(parts: &[&[u8]]) -> u64 {
    let d = crate::batched::h(parts);
    let mut b = [0u8; 16];
    b.copy_from_slice(&d[..16]);
    (u128::from_be_bytes(b) % (crate::batched::P as u128)) as u64
}

#[derive(Clone, Debug)]
pub struct Statement {
    pub final_size: usize,
    pub t: usize,
    pub f: usize,
    pub r: usize,
    pub rho: u64,
    pub alphas: Vec<u64>,
    pub cb: Vec<u64>,
    pub nv: Vec<u64>,
    pub outer_roots: Vec<[u8; 64]>,
    pub final_values: Vec<u64>,
    pub chain_roots: Vec<[u8; 64]>,
    pub idx0: usize,
}

impl Statement {
    pub fn canonical(&self) -> Vec<u8> {
        let mut o = TAG_STMT.to_vec();
        for v in [self.final_size, self.t, self.f, self.r] {
            o.extend_from_slice(&(v as u32).to_be_bytes());
        }
        o.extend_from_slice(&(self.rho as u128).to_be_bytes());
        for a in &self.alphas {
            o.extend_from_slice(&(*a as u32).to_le_bytes());
        }
        for v in &self.cb {
            o.extend_from_slice(&(*v as u32).to_le_bytes());
        }
        for v in &self.nv {
            o.extend_from_slice(&(*v as u32).to_le_bytes());
        }
        for rt in &self.outer_roots {
            o.extend_from_slice(rt);
        }
        for v in &self.final_values {
            o.extend_from_slice(&(*v as u32).to_le_bytes());
        }
        for rt in &self.chain_roots {
            o.extend_from_slice(rt);
        }
        o.extend_from_slice(&(self.idx0 as u32).to_be_bytes());
        o
    }

    pub fn hash(&self) -> [u8; 64] {
        h(&[&self.canonical()])
    }
}

#[derive(Clone, Debug)]
pub struct Certificate {
    pub stmt: Statement,
    pub witness: Vec<u64>,
}

impl Certificate {
    pub fn serialize(&self) -> Vec<u8> {
        let mut o = self.stmt.canonical();
        o.extend_from_slice(&(self.witness.len() as u32).to_be_bytes());
        for v in &self.witness {
            o.extend_from_slice(&(*v as u32).to_le_bytes());
        }
        o
    }
}

fn enc4(x: u64) -> u64 {
    x % P
}

fn read_u32(o: &[u8], pos: &mut usize) -> Option<u64> {
    if *pos + 4 > o.len() {
        return None;
    }
    let v = u32::from_be_bytes(o[*pos..*pos + 4].try_into().unwrap()) as u64;
    *pos += 4;
    Some(v)
}

fn read_u32le(o: &[u8], pos: &mut usize) -> Option<u64> {
    if *pos + 4 > o.len() {
        return None;
    }
    let v = u32::from_le_bytes(o[*pos..*pos + 4].try_into().unwrap()) as u64;
    *pos += 4;
    Some(v)
}

fn read_root(o: &[u8], pos: &mut usize) -> Option<[u8; 64]> {
    if *pos + 64 > o.len() {
        return None;
    }
    let mut a = [0u8; 64];
    a.copy_from_slice(&o[*pos..*pos + 64]);
    *pos += 64;
    Some(a)
}

/// Deserialize a certificate from canonical wire bytes.
pub fn deserialize(o: &[u8]) -> Option<Certificate> {
    let mut p = 0usize;
    if o.len() < TAG_STMT.len() || o[..TAG_STMT.len()] != *TAG_STMT {
        return None;
    }
    p += TAG_STMT.len();
    let final_size = read_u32(o, &mut p)? as usize;
    let t = read_u32(o, &mut p)? as usize;
    let f = read_u32(o, &mut p)? as usize;
    let r = read_u32(o, &mut p)? as usize;
    if p + 16 > o.len() {
        return None;
    }
    let mut rb = [0u8; 16];
    rb.copy_from_slice(&o[p..p + 16]);
    p += 16;
    let rho = (u128::from_be_bytes(rb) % (P as u128)) as u64;
    let mut alphas = Vec::new();
    for _ in 0..r {
        alphas.push(enc4(read_u32le(o, &mut p)?));
    }
    let mut cb = Vec::new();
    for _ in 0..f {
        cb.push(enc4(read_u32le(o, &mut p)?));
    }
    let mut nv = Vec::new();
    for _ in 0..r {
        nv.push(enc4(read_u32le(o, &mut p)?));
    }
    let mut outer_roots = Vec::new();
    for _ in 0..=r {
        outer_roots.push(read_root(o, &mut p)?);
    }
    // final_values length is not on the wire pre-witness; recover from
    // remaining layout: witness count is the LAST 4B BE length before
    // witness data, so scan from the end is fragile — instead the wire
    // stores final_size implicitly: n_vars = witness len gives it.
    // For the differential we require the exact layout the Python side
    // emits: final_values occupy (remaining - 4 - 4*witness_len)/4 slots.
    let (l_expect, _cs_expect) = build_cs(t, f, r);
    let wlen = l_expect.n_vars;
    let rem = o.len() - p;
    if rem < 4 + wlen * 4 + r * 64 + 4 {
        return None;
    }
    let fin_words = (rem - 4 - wlen * 4 - r * 64 - 4) / 4;
    let mut final_values = Vec::new();
    for _ in 0..fin_words {
        final_values.push(enc4(read_u32le(o, &mut p)?));
    }
    let mut chain_roots = Vec::new();
    for _ in 0..r {
        chain_roots.push(read_root(o, &mut p)?);
    }
    let idx0 = read_u32(o, &mut p)? as usize;
    let wlen_wire = read_u32(o, &mut p)? as usize;
    if wlen_wire != wlen {
        return None;
    }
    let mut witness = Vec::new();
    for _ in 0..wlen {
        witness.push(enc4(read_u32le(o, &mut p)?));
    }
    Some(Certificate {
        stmt: Statement {
            final_size,
            t,
            f,
            r,
            rho,
            alphas,
            cb,
            nv,
            outer_roots,
            final_values,
            chain_roots,
            idx0,
        },
        witness,
    })
}

/// Verify bindings + constraint satisfaction (mirror of Python verify_inner).
pub fn verify_inner(cert: &Certificate) -> bool {
    let s = &cert.stmt;
    if s.t < 1 || s.f < 2 || !s.f.is_power_of_two() || s.r < 1 {
        return false;
    }
    if s.alphas.len() != s.r || s.cb.len() != s.f || s.nv.len() != s.r {
        return false;
    }
    if s.outer_roots.len() != s.r + 1 {
        return false;
    }
    if s.chain_roots.len() != s.r {
        return false;
    }
    if s.chain_roots[0] != s.outer_roots[0] {
        return false;
    }
    if s.idx0 > u32::MAX as usize {
        return false;
    }
    let mut expect_n0 = s.final_size;
    for _ in 0..s.r {
        expect_n0 = match expect_n0.checked_mul(s.f) {
            Some(v) => v,
            None => return false,
        };
    }
    if s.idx0 >= expect_n0 {
        return false;
    }
    let rho_outer = fs_challenge(&[
        b"kun/batch/rho".as_slice(),
        &s.outer_roots[0][..],
    ]);
    if s.rho != rho_outer {
        return false;
    }
    let idx0_be = (s.idx0 as u32).to_be_bytes();
    let rho_q = fs_challenge(&[
        b"kun/batch/rho".as_slice(),
        &s.chain_roots[0][..],
        &idx0_be[..],
    ]);
    if cert.witness.iter().any(|v| *v >= P) {
        return false;
    }
    let expect_alphas: Vec<u64> = (0..s.r)
        .map(|k| {
            let d = h(&[
                b"kun/batch/alpha".as_slice(),
                &s.chain_roots[k][..],
                &(k as u32).to_be_bytes()[..],
            ]);
            let mut b = [0u8; 16];
            b.copy_from_slice(&d[..16]);
            (u128::from_be_bytes(b) % (P as u128)) as u64
        })
        .collect();
    if expect_alphas != s.alphas {
        return false;
    }
    let (l, cs) = build_cs(s.t, s.f, s.r);
    if cert.witness.len() != l.n_vars {
        return false;
    }
    let t_len = l.base_ap - l.base_rp;
    if cert.witness[l.idx_rho] != rho_q {
        return false;
    }
    if cert.witness[l.base_rp] != 1 {
        return false;
    }
    if t_len >= 2 && cert.witness[l.base_rp + 1] != rho_q {
        return false;
    }
    for k in 0..s.r {
        if cert.witness[l.base_alpha + k] != s.alphas[k] {
            return false;
        }
    }
    for j in 0..s.f {
        let acc: u128 = (0..s.t)
            .map(|tt| cert.witness[l.base_pt + tt * s.f + j] as u128)
            .sum::<u128>()
            % P as u128;
        if acc != s.cb[j] as u128 {
            return false;
        }
    }
    for k in 0..s.r {
        if cert.witness[l.base_nv + k] != s.nv[k] {
            return false;
        }
    }
    satisfy(&l, &cs, &cert.witness)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fixture() -> Certificate {
        let (t, f, r) = (4usize, 4usize, 2usize);
        let roots: Vec<[u8; 64]> = (0..=r)
            .map(|k| {
                let seed = [0u8, k as u8];
                crate::batched::h(&[b"fixture-root".as_slice(), &seed[..]])
            })
            .collect();
        let chain_roots: Vec<[u8; 64]> = roots[..r].to_vec();
        let idx0: usize = 0;
        let alphas: Vec<u64> = (0..r)
            .map(|k| {
                let k_be = (k as u32).to_be_bytes();
                super::fs_challenge(&[
                    b"kun/batch/alpha".as_slice(),
                    &chain_roots[k][..],
                    &k_be[..],
                ])
            })
            .collect();
        let rho_outer = super::fs_challenge(&[
            b"kun/batch/rho".as_slice(),
            &roots[0][..],
        ]);
        let idx0_be = (idx0 as u32).to_be_bytes();
        let rho_q = super::fs_challenge(&[
            b"kun/batch/rho".as_slice(),
            &chain_roots[0][..],
            &idx0_be[..],
        ]);
        let (l, w0) = crate::batched_r1cs::synth_witness_with_alphas(t, f, r, &alphas);
        let w = crate::batched_r1cs::rebuild_witness_with_rho(&l, w0, t, f, r, rho_q);
        let cb: Vec<u64> = (0..f).map(|j| w[l.base_cb + j]).collect();
        let nv: Vec<u64> = (0..r).map(|k| w[l.base_nv + k]).collect();
        let fin: Vec<u64> = (0..4).map(|i| (i * 3 + 1) as u64).collect();
        Certificate {
            stmt: Statement {
                final_size: 4,
                t,
                f,
                r,
                rho: rho_outer,
                alphas,
                cb,
                nv,
                outer_roots: roots,
                final_values: fin,
                chain_roots,
                idx0,
            },
            witness: w,
        }
    }

    #[test]
    fn fixture_verifies() {
        assert!(verify_inner(&fixture()));
    }

    #[test]
    fn tampered_witness_rejected() {
        let mut c = fixture();
        let idx = c.stmt.t * 2 + 3; // some payload slot
        c.witness[idx] = (c.witness[idx] + 1) % P;
        assert!(!verify_inner(&c));
    }

    #[test]
    fn tampered_statement_rejected() {
        let mut c = fixture();
        c.stmt.cb[0] = (c.stmt.cb[0] + 1) % P;
        assert!(!verify_inner(&c));
    }

    #[test]
    fn serialize_roundtrip() {
        let c = fixture();
        let bytes = c.serialize();
        let back = deserialize(&bytes).expect("deserialize");
        assert!(verify_inner(&back));
        assert_eq!(back.serialize(), bytes);
    }
}
