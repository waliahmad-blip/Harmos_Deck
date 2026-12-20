// harmos-kun-rs/src/challenge_sites_v3.rs
//! KUN R2 — F_{p^11} challenge draws (tag v3). Mirrors challenge_sites.py v3.
use crate::batched::{h, P};

pub const TAG_RHO_EXT11: &[u8] = b"kun/batch/rho/v3";
pub const TAG_ALPHA_EXT11: &[u8] = b"kun/batch/alpha/v3";
pub const EXT11_DEG: usize = 11;

fn ext11_draw(tag: &[u8], parts: &[&[u8]]) -> [u64; EXT11_DEG] {
    let mut coeffs = [0u64; EXT11_DEG];
    for c in 0..EXT11_DEG {
        let mut buf: Vec<&[u8]> = Vec::with_capacity(parts.len() + 2);
        buf.push(tag);
        for p in parts { buf.push(p); }
        let cbyte = [c as u8];
        buf.push(&cbyte);
        let d = h(&buf);
        let mut b = [0u8; 16];
        b.copy_from_slice(&d[..16]);
        coeffs[c] = (u128::from_be_bytes(b) % (P as u128)) as u64;
    }
    coeffs
}

pub fn rho_base_ext11(root0: &[u8; 64]) -> [u64; EXT11_DEG] {
    ext11_draw(TAG_RHO_EXT11, &[root0])
}

pub fn rho_q_ext11(root0: &[u8; 64], idx0: usize) -> [u64; EXT11_DEG] {
    let idx = (idx0 as u32).to_be_bytes();
    ext11_draw(TAG_RHO_EXT11, &[root0, &idx])
}

pub fn alpha_ext11(chain_root: &[u8; 64], k: usize) -> [u64; EXT11_DEG] {
    let kk = (k as u32).to_be_bytes();
    ext11_draw(TAG_ALPHA_EXT11, &[chain_root, &kk])
}

pub fn alphas_ext11(chain_roots: &[[u8; 64]]) -> Vec<u64> {
    let mut out = Vec::with_capacity(11 * chain_roots.len());
    for (k, cr) in chain_roots.iter().enumerate() {
        out.extend_from_slice(&alpha_ext11(cr, k));
    }
    out
}
