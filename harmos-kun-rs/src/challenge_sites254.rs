//! Challenge draws in F(FP^128) for profile KUN-4000.
//! Exact-uniform: 512-bit chunks of HARMOS-W12032, rejected above floor(2^512/FP)*FP.
use crate::wide_digest6144 as W;

pub const FP: u64 = 3221225473;
pub const DEG: usize = 254;
pub const TAG_DRAW: &[u8] = b"kun4000/draw";
pub const TAG_RHO: &[u8] = b"kun4000/rho";
pub const TAG_ALPHA: &[u8] = b"kun4000/alpha";
/// LIMIT_512_FP = floor(2^512 / FP) * FP, as 64 big-endian bytes (from the Python side).
const LIMIT_512_FP_BE: [u8; 64] = [0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0x63, 0xdd, 0x69, 0x89];
fn chunk_lt_limit(chunk: &[u8]) -> bool {
    for i in 0..64 {
        if chunk[i] < LIMIT_512_FP_BE[i] { return true; }
        if chunk[i] > LIMIT_512_FP_BE[i] { return false; }
    }
    false
}

fn chunk_mod_fp(chunk: &[u8]) -> u64 {
    let mut r: u64 = 0;
    for b in chunk.iter().take(64) {
        r = (r * 256 + (*b as u64)) % FP;
    }
    r
}

pub fn draw(tag: &[u8], parts: &[&[u8]]) -> Vec<u64> {
    let mut out: Vec<u64> = Vec::with_capacity(DEG);
    let mut ctr: u32 = 0;
    while out.len() < DEG {
        let mut seed: Vec<u8> = Vec::new();
        seed.extend_from_slice(tag);
        for p in parts { seed.extend_from_slice(p); }
        seed.extend_from_slice(&ctr.to_be_bytes());
        let h = W::hash12032(&seed, TAG_DRAW);
        for c in h.chunks(64) {
            if !chunk_lt_limit(c) { continue; }
            out.push(chunk_mod_fp(c));
            if out.len() == DEG { break; }
        }
        ctr += 1;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rho_base_head8_matches_python() {
        let r0: Vec<u8> = (0u8..64).collect();
        let v = draw(TAG_RHO, &[&r0]);
        assert_eq!(&v[..8], &[134397699, 1043770482, 297844692, 295822411, 1977660624, 480800626, 360923082, 1982756844][..]);
    }
}

/// alpha as an element (128 coefficients), domain kun4000/alpha
pub fn alpha_elem(chain_root: &[u8], k: u32) -> [u64; 254] {
    let kb = k.to_be_bytes();
    let v = draw(TAG_ALPHA, &[chain_root, &kb]);
    let mut e = [0u64; 128];
    e.copy_from_slice(&v[..128]);
    e
}

/// rho_base as an element
pub fn rho_base_elem(root0: &[u8]) -> [u64; 254] {
    let v = draw(TAG_RHO, &[root0]);
    let mut e = [0u64; 128];
    e.copy_from_slice(&v[..128]);
    e
}
