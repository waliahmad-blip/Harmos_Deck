//! Poseidon2 over KoalaBear — mirror of harmos.lib.kun.poseidon2_hb.
//! Width 8, 4+4 external + 22 partial, x^7 sbox (gcd(7,p-1)=1),
//! external circulant [2,1..], internal diagonal-plus-total.
//! Round constants derived deterministically from blake3 (same as Python).

use crate::blake3::blake3;
use crate::field::P;

pub const T: usize = 8;
pub const RF_EXT: usize = 8;
pub const RP_INT: usize = 22;
pub const SBOX_EXP: u32 = 7;
pub const DIAG: [u32; 8] = [2, 3, 5, 7, 11, 13, 17, 19];
pub const DOMAIN_LO: u32 = 0x4B3A1;
pub const DOMAIN_HI: u32 = 0x5C2B9;

fn variant() -> Vec<u8> {
    format!("t{}-rf{}-rp{}-x{}", T, RF_EXT, RP_INT, SBOX_EXP).into_bytes()
}

fn rc(r: u32, i: u32) -> u32 {
    let mut input = b"HARMOS-P2HB-".to_vec();
    input.extend_from_slice(&variant());
    input.extend_from_slice(&r.to_be_bytes());
    input.extend_from_slice(&i.to_be_bytes());
    let h = blake3(&input);
    u32::from_le_bytes([h[0], h[1], h[2], h[3]]) % P as u32
}

fn sbox(a: u32) -> u32 {
    let mut acc = a as u64;
    let mut base = a as u64;
    let mut e = SBOX_EXP - 1;
    while e > 0 {
        if e & 1 == 1 { acc = (acc * base) % P; }
        base = (base * base) % P;
        e >>= 1;
    }
    acc as u32
}

fn ext(v: &[u32; 8]) -> [u32; 8] {
    let s: u64 = v.iter().map(|&x| x as u64).sum::<u64>() % P;
    let mut out = [0u32; 8];
    for i in 0..8 { out[i] = ((s + v[i] as u64) % P) as u32; }
    out
}

fn int_layer(v: &[u32; 8]) -> [u32; 8] {
    let s: u64 = v.iter().map(|&x| x as u64).sum::<u64>() % P;
    let mut out = [0u32; 8];
    for i in 0..8 {
        out[i] = ((DIAG[i] as u64 * v[i] as u64 + s - v[i] as u64) % P) as u32;
    }
    out
}

pub fn permute(state: &[u32; 8]) -> [u32; 8] {
    let mut v = *state;
    for r in 0..(RF_EXT / 2) {
        for i in 0..8 { v[i] = sbox(((v[i] as u64 + rc(r as u32, i as u32) as u64) % P) as u32); }
        v = ext(&v);
    }
    for r in 0..RP_INT {
        let lane = r % 8;
        v[lane] = sbox(((v[lane] as u64 + rc((RF_EXT / 2 + r) as u32, lane as u32) as u64) % P) as u32);
        v = int_layer(&v);
    }
    for r in 0..(RF_EXT / 2) {
        let rr = (RF_EXT / 2 + RP_INT + r) as u32;
        for i in 0..8 { v[i] = sbox(((v[i] as u64 + rc(rr, i as u32) as u64) % P) as u32); }
        v = ext(&v);
    }
    v
}

pub fn hash_pair(a: u32, b: u32) -> u32 {
    permute(&[a, b, 0, 0, DOMAIN_LO, DOMAIN_HI, 0, T as u32])[0]
}

pub fn hash_elems(elems: &[u32]) -> u32 {
    assert!(!elems.is_empty());
    let rate = T - 2;
    let mut state = [DOMAIN_LO, DOMAIN_HI, 0, 0, 0, 0, 0, 0];
    let mut stream: Vec<u32> = elems.iter().map(|&e| e % P as u32).collect();
    stream.push(1);
    while stream.len() % rate != 0 { stream.push(0); }
    for block in stream.chunks(rate) {
        state[2..8].copy_from_slice(block);
        state = permute(&state);
    }
    state[0]
}
