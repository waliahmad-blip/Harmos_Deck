//! Fiat-Shamir transcript — mirror of harmos.lib.kun.transcript.
//! Wire spec: S = blake3(DOMAIN_TAG || domain);
//! absorb: S = blake3("T.A" || len(label)_u32be || label || len(msg)_u64be || msg || S);
//! challenge: S' = blake3("T.C" || S || n_u32be); S = blake3("T.S" || S || S'); return S'[..n].

use crate::blake3::blake3;
use crate::field::P;

pub struct Transcript {
    s: [u8; 32],
    domain: Vec<u8>,
}

impl Transcript {
    pub fn new(domain: &[u8]) -> Self {
        let mut input = b"HARMOS-TRANSCRIPT-V1\x00".to_vec();
        input.extend_from_slice(domain);
        Self { s: blake3(&input), domain: domain.to_vec() }
    }

    pub fn absorb(&mut self, label: &[u8], msg: &[u8]) {
        let mut input = b"T.A".to_vec();
        input.extend_from_slice(&(label.len() as u32).to_be_bytes());
        input.extend_from_slice(label);
        input.extend_from_slice(&(msg.len() as u64).to_be_bytes());
        input.extend_from_slice(msg);
        input.extend_from_slice(&self.s);
        self.s = blake3(&input);
    }

    pub fn challenge(&mut self, n: usize) -> Vec<u8> {
        let mut input = b"T.C".to_vec();
        input.extend_from_slice(&self.s);
        input.extend_from_slice(&(n as u32).to_be_bytes());
        let nxt = blake3(&input);
        let mut s_input = b"T.S".to_vec();
        s_input.extend_from_slice(&self.s);
        s_input.extend_from_slice(&nxt);
        self.s = blake3(&s_input);
        nxt[..n].to_vec()
    }

    pub fn challenge_field(&mut self) -> u32 {
        let p = P;
        let lim = (1u64 << 32) - ((1u64 << 32) % p);
        loop {
            let c = self.challenge(4);
            let v = u32::from_be_bytes([c[0], c[1], c[2], c[3]]) as u64;
            if v < lim { return (v % p) as u32; }
        }
    }

    pub fn fork(&self, label: &[u8]) -> Transcript {
        let mut input = b"T.F".to_vec();
        input.extend_from_slice(label);
        input.extend_from_slice(&self.s);
        let mut d = self.domain.clone();
        d.push(b'/');
        d.extend_from_slice(label);
        Transcript { s: blake3(&input), domain: d }
    }
}
