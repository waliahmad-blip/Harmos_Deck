// harmos-kun-rs/src/challenge_sites_v3.rs
//! KUN R2 — F_{p^11} challenge draws (tag v3). Mirrors challenge_sites.py v3.
use crate::batched::{sha512, P};

pub const TAG_RHO_EXT11: &[u8] = b"kun/batch/rho/v3";
pub const TAG_ALPHA_EXT11: &[u8] = b"kun/batch/alpha/v3";
pub const EXT11_DEG: usize = 11;

const LIMIT_BE: [u8; 64] = [255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 170, 88, 205, 244];

fn lt_be(a: &[u8; 64], b: &[u8; 64]) -> bool {
    for i in 0..64 {
        if a[i] != b[i] { return a[i] < b[i]; }
    }
    false
}

fn bytes_mod_p(d: &[u8; 64]) -> u64 {
    let mut r: u128 = 0;
    for &x in d.iter() {
        r = (r * 256u128 + x as u128) % (P as u128);
    }
    r as u64
}

fn ext11_draw(tag: &[u8], parts: &[&[u8]]) -> [u64; EXT11_DEG] {
    let mut coeffs = [0u64; EXT11_DEG];
    for c in 0..EXT11_DEG {
        let mut attempt: u8 = 0;
        loop {
            let mut flat: Vec<u8> = Vec::with_capacity(tag.len() + 2);
            flat.extend_from_slice(tag);
            for p in parts { flat.extend_from_slice(p); }
            flat.push(c as u8);
            if attempt > 0 { flat.push(attempt); }
            let dv = sha512(&flat);
            let mut d = [0u8; 64];
            d.copy_from_slice(&dv[..64]);
            if lt_be(&d, &LIMIT_BE) {
                coeffs[c] = bytes_mod_p(&d);
                break;
            }
            attempt = attempt.wrapping_add(1);
        }
    }
    coeffs
}

pub fn rho_base_ext11(root0: &[u8; 128]) -> [u64; EXT11_DEG] {
    ext11_draw(TAG_RHO_EXT11, &[root0])
}

pub fn rho_q_ext11(root0: &[u8; 128], idx0: usize) -> [u64; EXT11_DEG] {
    let idx = (idx0 as u32).to_be_bytes();
    ext11_draw(TAG_RHO_EXT11, &[root0, &idx])
}

pub fn alpha_ext11(chain_root: &[u8; 128], k: usize) -> [u64; EXT11_DEG] {
    let kk = (k as u32).to_be_bytes();
    ext11_draw(TAG_ALPHA_EXT11, &[chain_root, &kk])
}

pub fn alphas_ext11(chain_roots: &[[u8; 128]]) -> Vec<u64> {
    let mut out = Vec::with_capacity(11 * chain_roots.len());
    for (k, cr) in chain_roots.iter().enumerate() {
        out.extend_from_slice(&alpha_ext11(cr, k));
    }
    out
}
