// harmos-kun-rs/src/challenge_sites_v3.rs
//! KUN R2 — F_{p^11} challenge draws (tag v3). Mirrors challenge_sites.py v3.
use sha2::{Sha512, Digest};

pub const TAG_RHO_EXT11: &[u8] = b"kun/batch/rho/v3";
pub const TAG_ALPHA_EXT11: &[u8] = b"kun/batch/alpha/v3";
pub const P: u64 = 2130706433;
const EXT11_DEG: usize = 11;

fn ext11_draw(tag: &[u8], parts: &[&[u8]]) -> [u64; EXT11_DEG] {
    let mut coeffs = [0u64; EXT11_DEG];
    for c in 0..EXT11_DEG {
        let mut h = Sha512::new();
        h.update(tag);
        for p in parts { h.update(p); }
        h.update(&[c as u8]);
        let d = h.finalize();
        let mut b = [0u8; 16];
        b.copy_from_slice(&d[..16]);
        coeffs[c] = u128::from_be_bytes({
            let mut arr = [0u8; 16];
            arr.copy_from_slice(&b);
            arr
        } as [u8; 16]).try_into().unwrap_or_else(|_| {
            // 128-bit -> u64 mod P: take low 64 bits then mod
            (u128::from_be_bytes(b) % u128::from(P)) as u64
        });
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
