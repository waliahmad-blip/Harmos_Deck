//! B3-M6 — chained certificate accumulation.
//! Mirror of harmos.lib.kun.accumulate — byte-identical wire format.
//!
//! link_0 = H(DOMAIN || 0^64 || stmt_0); link_i = H(DOMAIN || link_{i-1} || stmt_i).
//! The tip commits to the entire chain in order; statement tampers cascade.

use crate::batched::h;
use crate::recursion::{verify_inner, Certificate};

pub const CHAIN_DOMAIN: &[u8] = b"kun/accum/link/v1\x00";

#[derive(Clone, Debug, PartialEq)]
pub struct Accumulator {
    pub tip: [u8; 64],
    pub links: Vec<[u8; 64]>,
    pub count: usize,
}

impl Accumulator {
    pub fn serialize(&self) -> Vec<u8> {
        let mut o = Vec::new();
        o.extend_from_slice(&self.tip);
        o.extend_from_slice(&(self.links.len() as u32).to_be_bytes());
        for lk in &self.links {
            o.extend_from_slice(lk);
        }
        o.extend_from_slice(&(self.count as u32).to_be_bytes());
        o
    }
}

/// Strict wire parser: exact lengths, count == len(links), count >= 1.
pub fn parse(o: &[u8]) -> Option<Accumulator> {
    if o.len() < 68 {
        return None;
    }
    let mut tip = [0u8; 64];
    tip.copy_from_slice(&o[..64]);
    let mut p = 64usize;
    let n = u32::from_be_bytes(o[p..p + 4].try_into().ok()?) as usize;
    p += 4;
    if n < 1 || o.len() < p + n * 64 + 4 {
        return None;
    }
    let mut links = Vec::with_capacity(n);
    for i in 0..n {
        let mut lk = [0u8; 64];
        lk.copy_from_slice(&o[p + i * 64..p + (i + 1) * 64]);
        links.push(lk);
    }
    p += n * 64;
    let count = u32::from_be_bytes(o[p..p + 4].try_into().ok()?) as usize;
    if count != n {
        return None;
    }
    Some(Accumulator { tip, links, count })
}

pub fn chain_links(certs: &[Certificate]) -> Vec<[u8; 64]> {
    let mut links: Vec<[u8; 64]> = Vec::with_capacity(certs.len());
    let mut prev = [0u8; 64];
    for cert in certs {
        let sh = cert.stmt.hash();
        let lk = h(&[CHAIN_DOMAIN, &prev[..], &sh[..]]);
        links.push(lk);
        prev = lk;
    }
    links
}

pub fn accumulate(certs: &[Certificate]) -> Accumulator {
    assert!(!certs.is_empty(), "no certificates");
    let links = chain_links(certs);
    let tip = links[links.len() - 1];
    Accumulator {
        tip,
        links,
        count: certs.len(),
    }
}

pub fn verify_accumulated(acc: &Accumulator, certs: &[Certificate]) -> bool {
    if acc.count != certs.len() || acc.links.len() != certs.len() || certs.is_empty() {
        return false;
    }
    let expect = chain_links(certs);
    for (_i, (got, want)) in acc.links.iter().zip(expect.iter()).enumerate() {
        if got != want {
            return false;
        }
    }
    for cert in certs {
        if !verify_inner(cert) {
            return false;
        }
    }
    acc.tip == acc.links[acc.links.len() - 1]
}

#[cfg(test)]
mod tests {
    use super::{accumulate, chain_links, verify_accumulated, Accumulator};
    use crate::batched::{h, P};
    use crate::batched_r1cs::{make_layout, synth_witness_with_alphas};
    use crate::recursion::{Certificate, Statement};

    fn fs_alphas(roots: &[[u8; 64]], r: usize) -> Vec<u64> {
        (0..r)
            .map(|k| {
                let d = h(&[
                    b"kun/batch/alpha".as_slice(),
                    &roots[k][..],
                    &(k as u32).to_be_bytes()[..],
                ]);
                let mut b = [0u8; 16];
                b.copy_from_slice(&d[..16]);
                (u128::from_be_bytes(b) % (P as u128)) as u64
            })
            .collect()
    }

    fn fixture_cert(seed: u8) -> Certificate {
        fn challenge(parts: &[&[u8]]) -> u64 {
            let d = crate::batched::h(parts);
            let mut b = [0u8; 16];
            b.copy_from_slice(&d[..16]);
            (u128::from_be_bytes(b) % (crate::batched::P as u128)) as u64
        }
        let (t, f, r) = (4usize, 4usize, 2usize);
        let seed_bytes: &[u8] = &[seed, 0u8];
        let roots: Vec<[u8; 64]> = (0..=r)
            .map(|k| {
                let mut kb = seed_bytes.to_vec();
                kb.push(k as u8);
                crate::batched::h(&[b"acc-root".as_slice(), &kb])
            })
            .collect();
        let chain_roots: Vec<[u8; 64]> = roots[..r].to_vec();
        let idx0: usize = 0;
        let alphas: Vec<u64> = (0..r)
            .map(|k| {
                let k_be = (k as u32).to_be_bytes();
                challenge(&[
                    b"kun/batch/alpha".as_slice(),
                    &chain_roots[k][..],
                    &k_be[..],
                ])
            })
            .collect();
        let rho_outer = challenge(&[
            b"kun/batch/rho".as_slice(),
            &roots[0][..],
        ]);
        let idx0_be = (idx0 as u32).to_be_bytes();
        let rho_q = challenge(&[
            b"kun/batch/rho".as_slice(),
            &chain_roots[0][..],
            &idx0_be[..],
        ]);
        let (l, w0) = crate::batched_r1cs::synth_witness_with_alphas(t, f, r, &alphas);
        let w = crate::batched_r1cs::rebuild_witness_with_rho(&l, w0, t, f, r, rho_q);
        let cb: Vec<u64> = (0..f).map(|j| w[l.base_cb + j]).collect();
        let nv: Vec<u64> = (0..r).map(|k| w[l.base_nv + k]).collect();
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
                final_values: (0..4)
                    .map(|i| ((i * 5 + seed as usize + 1) % (crate::batched::P as usize)) as u64)
                    .collect(),
                chain_roots,
                idx0,
            },
            witness: w,
        }
    }

    #[test]
    fn chain_roundtrip_verifies() {
        let certs: Vec<Certificate> = (0u8..4).map(fixture_cert).collect();
        let acc = accumulate(&certs);
        assert!(verify_accumulated(&acc, &certs));
    }

    #[test]
    fn statement_tamper_cascades_forward() {
        let certs: Vec<Certificate> = (0u8..4).map(fixture_cert).collect();
        let acc = accumulate(&certs);
        let mut broken = certs.clone();
        broken[1].stmt.cb[0] = (broken[1].stmt.cb[0] + 1) % P;
        let expect_good = chain_links(&certs);
        let expect_bad = chain_links(&broken);
        assert_ne!(expect_bad[1], expect_good[1]);
        assert_ne!(expect_bad[3], expect_good[3]);
        assert!(!verify_accumulated(&acc, &broken));
    }

    #[test]
    fn witness_tamper_fails_cert_check() {
        let certs: Vec<Certificate> = (0u8..3).map(fixture_cert).collect();
        let acc = accumulate(&certs);
        let mut broken = certs.clone();
        let l = make_layout(4, 4, 2);
        broken[0].witness[l.base_nv] = (broken[0].witness[l.base_nv] + 1) % P;
        assert!(!verify_accumulated(&acc, &broken));
    }

    #[test]
    fn order_swap_rejected() {
        let certs: Vec<Certificate> = (0u8..3).map(fixture_cert).collect();
        let acc = accumulate(&certs);
        let swapped: Vec<Certificate> = certs.iter().rev().cloned().collect();
        assert!(!verify_accumulated(&acc, &swapped));
    }

    #[test]
    fn tampered_tip_rejected() {
        let certs: Vec<Certificate> = (0u8..3).map(fixture_cert).collect();
        let mut acc = accumulate(&certs);
        acc.tip = [1u8; 64];
        assert!(!verify_accumulated(&acc, &certs));
    }

    #[test]
    fn wire_parse_roundtrip() {
        let certs: Vec<Certificate> = (0u8..3).map(fixture_cert).collect();
        let acc = accumulate(&certs);
        let bytes = acc.serialize();
        let back = super::parse(&bytes).expect("parse");
        assert_eq!(back, acc);
        assert_eq!(back.serialize(), bytes);
    }

    #[test]
    fn parse_refuses_count_mismatch() {
        let certs: Vec<Certificate> = (0u8..2).map(fixture_cert).collect();
        let mut acc = accumulate(&certs);
        acc.count = 5;
        let bad = acc.serialize();
        assert!(super::parse(&bad).is_none());
    }
}
