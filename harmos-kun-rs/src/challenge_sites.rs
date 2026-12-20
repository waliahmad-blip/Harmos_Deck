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

pub const TAG_RHO_EXT: &[u8] = b"kun/batch/rho/v2";

pub fn rho_base(root0: &[u8; 64]) -> u64 {
    rho_base_ext(root0)[0]
}

pub fn rho_q(root0: &[u8; 64], idx0: usize) -> u64 {
    rho_q_ext(root0, idx0)[0]
}

/// R1: global batching challenge as an F_{p^4} element (~124-bit space).
/// One SHA-512 digest split into four 16-byte draws, each reduced mod P.
/// Domain tag v2 separates from the legacy base-field rho draws.
pub fn rho_base_ext(root0: &[u8; 64]) -> [u64; 4] {
    let d = h(&[TAG_RHO_EXT, &root0[..]]);
    let mut out = [0u64; 4];
    for c in 0..4 {
        let mut b = [0u8; 16];
        b.copy_from_slice(&d[c * 16..c * 16 + 16]);
        out[c] = (u128::from_be_bytes(b) % (P as u128)) as u64;
    }
    out
}

/// R1: per-query batching challenge rho_q as an F_{p^4} element.
pub fn rho_q_ext(root0: &[u8; 64], idx0: usize) -> [u64; 4] {
    let d = h(&[TAG_RHO_EXT, &root0[..], &(idx0 as u32).to_be_bytes()]);
    let mut out = [0u64; 4];
    for c in 0..4 {
        let mut b = [0u8; 16];
        b.copy_from_slice(&d[c * 16..c * 16 + 16]);
        out[c] = (u128::from_be_bytes(b) % (P as u128)) as u64;
    }
    out
}

pub fn alpha(chain_root: &[u8; 64], k: usize) -> u64 {
    let k_be = (k as u32).to_be_bytes();
    challenge(&[TAG_ALPHA, &chain_root[..], &k_be[..]])
}

pub const TAG_ALPHA_EXT: &[u8] = b"kun/batch/alpha/v2";

/// B2: folding challenge as an F_{p^4} element (~124-bit challenge space).
/// One SHA-512 digest split into four 16-byte draws, each reduced mod P.
/// Domain tag v2 separates from the legacy base-field alpha draws.
pub fn alpha_ext(chain_root: &[u8; 64], k: usize) -> [u64; 4] {
    let d = h(&[TAG_ALPHA_EXT, &chain_root[..], &(k as u32).to_be_bytes()]);
    let mut out = [0u64; 4];
    for c in 0..4 {
        let mut b = [0u8; 16];
        b.copy_from_slice(&d[c * 16..c * 16 + 16]);
        out[c] = (u128::from_be_bytes(b) % (P as u128)) as u64;
    }
    out
}

/// Flat 4r coefficients: alpha_ext(root_k, k) for each round, concatenated.
pub fn alphas(chain_roots: &[[u8; 64]]) -> Vec<u64> {
    let mut out = Vec::with_capacity(4 * chain_roots.len());
    for (k, cr) in chain_roots.iter().enumerate() {
        out.extend_from_slice(&alpha_ext(cr, k));
    }
    out
}
