//! Challenge draws in F(FP^128) for profile KUN-10000.
//! Exact-uniform: 512-bit chunks of HARMOS-W30208, rejected above floor(2^512/FP)*FP.
use crate::wide_digest30208 as W;

pub const FP: u64 = 3221225473;
pub const DEG: usize = 768;
pub const TAG_DRAW: &[u8] = b"kun10000/draw";
pub const TAG_RHO: &[u8] = b"kun10000/rho";
pub const TAG_ALPHA: &[u8] = b"kun10000/alpha";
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
        let h = W::hash30208(&seed, TAG_DRAW);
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
        assert_eq!(&v[..8], &[2351693194, 2351693194, 1123689227, 1757085588, 776327611, 2596163747, 2207830607, 935515103][..]);
    }
}

/// alpha as an element (128 coefficients), domain kun10000/alpha
pub fn alpha_elem(chain_root: &[u8], k: u32) -> [u64; 768] {
    let kb = k.to_be_bytes();
    let v = draw(TAG_ALPHA, &[chain_root, &kb]);
    let mut e = [0u64; DEG];
    e.copy_from_slice(&v[..DEG]);
    e
}

/// rho_base as an element
pub fn rho_base_elem(root0: &[u8]) -> [u64; 768] {
    let v = draw(TAG_RHO, &[root0]);
    let mut e = [0u64; DEG];
    e.copy_from_slice(&v[..DEG]);
    e
}

#[cfg(test)]
mod kat_10000 {
    use super::*;
    #[test]
    fn rho_base_head8_matches_python() {
        assert_eq!(&rho_base_elem(b"kat-root0-10000")[..8], &[2351693194, 2351693194, 2351693194, 2935132602, 1155963722, 2013775519, 2688678566, 1725769137]);
    }
    #[test]
    fn alpha_head8_matches_python() {
        assert_eq!(&alpha_elem(b"kat-root0-10000", 0)[..8], &[2351693194, 2351693194, 1660732768, 1116560722, 2025576761, 727679668, 621801012, 2656652100]);
    }
}
