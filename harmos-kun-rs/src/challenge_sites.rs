//! KUN M1 — canonical FS challenge derivation sites.
//!
//! Rust mirror of `challenge_sites.py`. Production KUN FS challenge draws
//! must delegate here. The SHA-512 primitive is the batched module's public
//! h() function, preserving byte-identical wire behaviour.

use crate::batched::{h, P};

pub const TAG_RHO: &[u8] = b"kun/batch/rho";
pub const TAG_ALPHA: &[u8] = b"kun/batch/alpha";
pub const TAG_STMT: &[u8] = b"kun/recur/stmt/v1\x00";

pub fn challenge(parts: &[&[u8]]) -> u64 {
    let d = h(parts);
    let mut b = [0u8; 16];
    b.copy_from_slice(&d[..16]);
    (u128::from_be_bytes(b) % (P as u128)) as u64
}

pub fn rho_base(root0: &[u8; 64]) -> u64 {
    challenge(&[TAG_RHO, &root0[..]])
}

pub fn rho_q(root0: &[u8; 64], idx0: usize) -> u64 {
    let idx0_be = (idx0 as u32).to_be_bytes();
    challenge(&[TAG_RHO, &root0[..], &idx0_be[..]])
}

pub fn alpha(chain_root: &[u8; 64], k: usize) -> u64 {
    let k_be = (k as u32).to_be_bytes();
    challenge(&[TAG_ALPHA, &chain_root[..], &k_be[..]])
}

pub fn alphas(chain_roots: &[[u8; 64]]) -> Vec<u64> {
    (0..chain_roots.len()).map(|k| alpha(&chain_roots[k], k)).collect()
}
