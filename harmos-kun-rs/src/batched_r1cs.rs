//! B3-M4 — R1CS arithmetization of the batched FRI fold-chain verifier.
//! Mirror of harmos.lib.kun.batched_r1cs — byte-identical canonical serialization.

use crate::batched::{h, P};

pub(crate) type Row = Vec<(usize, u64)>;
pub(crate) type Constraint = (Row, Row, Row);

#[derive(Clone, Copy, Debug)]
pub struct Layout {
    pub t: usize,
    pub f: usize,
    pub r: usize,
    pub idx_one: usize,
    pub idx_rho: usize,
    pub base_alpha: usize,
    pub base_rp: usize,
    pub base_ap: usize,
    pub base_pl: usize,
    pub base_pt: usize,
    pub base_cb: usize,
    pub base_va: usize,
    pub base_pf: usize,
    pub base_fd: usize,
    pub base_nv: usize,
    pub n_vars: usize,
}

pub fn make_layout(t: usize, f: usize, r: usize) -> Layout {
    assert!(t >= 1 && f >= 2 && f.is_power_of_two() && r >= 1, "bad shape");
    let idx_one = 0;
    let idx_rho = 1;
    let base_alpha = 2;
    let base_rp = base_alpha + r;
    let base_ap = base_rp + t;
    let base_pl = base_ap + r * f;
    let base_pt = base_pl + t * f;
    let base_cb = base_pt + t * f;
    let base_va = base_cb + f;
    let base_pf = base_va + r * f;
    let base_fd = base_pf + r * f;
    let base_nv = base_fd + r;
    Layout {
        t,
        f,
        r,
        idx_one,
        idx_rho,
        base_alpha,
        base_rp,
        base_ap,
        base_pl,
        base_pt,
        base_cb,
        base_va,
        base_pf,
        base_fd,
        base_nv,
        n_vars: base_nv + r,
    }
}

fn red(x: u64) -> u64 {
    x % P
}

pub fn build_cs(t: usize, f: usize, r: usize) -> (Layout, Vec<Constraint>) {
    let l = make_layout(t, f, r);
    let mut cs: Vec<Constraint> = Vec::new();
    let one: Row = vec![(l.idx_one, 1)];

    // rhopow[0] = 1
    cs.push((one.clone(), one.clone(), vec![(l.base_rp, 1)]));
    // rhopow[t+1] = rhopow[t] * rho
    for tt in 1..t {
        cs.push((
            vec![(l.base_rp + tt - 1, 1)],
            vec![(l.idx_rho, 1)],
            vec![(l.base_rp + tt, 1)],
        ));
    }
    for k in 0..r {
        let ak = l.base_alpha + k;
        cs.push((one.clone(), one.clone(), vec![(l.base_ap + k * f, 1)]));
        for j in 1..f {
            cs.push((
                vec![(l.base_ap + k * f + j - 1, 1)],
                vec![(ak, 1)],
                vec![(l.base_ap + k * f + j, 1)],
            ));
        }
    }
    // combined partials + linear sums
    for j in 0..f {
        for tt in 0..t {
            cs.push((
                vec![(l.base_rp + tt, 1)],
                vec![(l.base_pl + tt * f + j, 1)],
                vec![(l.base_pt + tt * f + j, 1)],
            ));
        }
        let a: Row = (0..t).map(|tt| (l.base_pt + tt * f + j, 1)).collect();
        cs.push((a, one.clone(), vec![(l.base_cb + j, 1)]));
    }
    // fold partials + linear sums + equalities
    for k in 0..r {
        for j in 0..f {
            cs.push((
                vec![(l.base_ap + k * f + j, 1)],
                vec![(l.base_va + k * f + j, 1)],
                vec![(l.base_pf + k * f + j, 1)],
            ));
        }
        let a: Row = (0..f).map(|j| (l.base_pf + k * f + j, 1)).collect();
        cs.push((a, one.clone(), vec![(l.base_fd + k, 1)]));
        cs.push((
            vec![(l.base_fd + k, 1), (l.base_nv + k, red(P - 1))],
            one.clone(),
            vec![],
        ));
    }
    (l, cs)
}

pub fn counts(cs: &[Constraint]) -> (usize, usize, usize) {
    let quad = cs
        .iter()
        .filter(|(_a, b, _c)| b.as_slice() != [(0usize, 1u64)])
        .count();
    let lin = cs.len() - quad;
    (quad, lin, cs.len())
}

fn ser_row(row: &Row) -> String {
    let mut items: Vec<String> = row
        .iter()
        .map(|(i, v)| format!("{}:{}", i, red(*v)))
        .collect();
    items.sort_by(|x, y| {
        let xi: usize = x.split(':').next().unwrap().parse().unwrap();
        let yi: usize = y.split(':').next().unwrap().parse().unwrap();
        xi.cmp(&yi).then(x.cmp(&y))
    });
    items.join(",")
}

pub fn canonical_bytes(cs: &[Constraint]) -> Vec<u8> {
    let parts: Vec<String> = cs
        .iter()
        .map(|(a, b, c)| format!("{}|{}|{}", ser_row(a), ser_row(b), ser_row(c)))
        .collect();
    parts.join(";").into_bytes()
}

pub fn structural_fingerprint(t: usize, f: usize, r: usize) -> [u8; 64] {
    let (_l, cs) = build_cs(t, f, r);
    h(&[&canonical_bytes(&cs)])
}

/// Deterministic satisfying witness (mirrors Python synth_witness).
pub fn synth_witness(t: usize, f: usize, r: usize) -> (Layout, Vec<u64>) {
    let alphas: Vec<u64> = (0..r).map(|k| ((k * 101 + 5) % (P as usize)) as u64).collect();
    synth_witness_with_alphas(t, f, r, &alphas)
}

pub fn synth_witness_with_alphas(t: usize, f: usize, r: usize, alphas: &[u64]) -> (Layout, Vec<u64>) {
    let l = make_layout(t, f, r);
    let mut w = vec![0u64; l.n_vars];
    w[l.idx_one] = 1;
    let rho = ((t * 31 + 7) % (P as usize)) as u64;
    w[l.idx_rho] = rho;
    for k in 0..r {
        w[l.base_alpha + k] = alphas[k];
    }
    w[l.base_rp] = 1;
    for tt in 1..t {
        w[l.base_rp + tt] = w[l.base_rp + tt - 1] * rho % P;
    }
    for tt in 0..t {
        for j in 0..f {
            let pv = ((tt * 7 + j * 13 + 1) % (P as usize)) as u64;
            w[l.base_pl + tt * f + j] = pv;
            w[l.base_pt + tt * f + j] = w[l.base_rp + tt] * pv % P;
        }
    }
    for j in 0..f {
        let acc: u128 = (0..t)
            .map(|tt| w[l.base_pt + tt * f + j] as u128)
            .sum::<u128>()
            % P as u128;
        w[l.base_cb + j] = acc as u64;
    }
    for k in 0..r {
        w[l.base_ap + k * f] = 1;
        for j in 1..f {
            w[l.base_ap + k * f + j] = w[l.base_ap + k * f + j - 1] * alphas[k] % P;
        }
        for j in 0..f {
            w[l.base_va + k * f + j] = ((k * 17 + j * 5 + 3) % (P as usize)) as u64;
            w[l.base_pf + k * f + j] = w[l.base_ap + k * f + j] * w[l.base_va + k * f + j] % P;
        }
        let acc: u128 = (0..f)
            .map(|j| w[l.base_pf + k * f + j] as u128)
            .sum::<u128>()
            % P as u128;
        w[l.base_fd + k] = acc as u64;
        w[l.base_nv + k] = w[l.base_fd + k];
    }
    (l, w)
}

fn eval_row(row: &Row, w: &[u64]) -> u128 {
    row.iter()
        .map(|(i, v)| (*v as u128) * (w[*i] as u128) % P as u128)
        .sum::<u128>()
        % P as u128
}

pub fn satisfy(l: &Layout, cs: &[Constraint], w: &[u64]) -> bool {
    if w.len() != l.n_vars {
        return false;
    }
    cs.iter().all(|(a, b, c)| eval_row(a, w) * eval_row(b, w) % P as u128 == eval_row(c, w))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn counts_pinned_4_4_2() {
        let (_l, cs) = build_cs(4, 4, 2);
        let (quad, lin, total) = counts(&cs);
        assert_eq!((quad, lin, total), (33, 11, 44));
    }

    #[test]
    fn synth_witness_satisfies() {
        let (l, cs) = build_cs(4, 4, 2);
        let (_lay, w) = synth_witness(4, 4, 2);
        assert!(satisfy(&l, &cs, &w));
    }

    #[test]
    fn tampered_witness_rejected() {
        let (l, cs) = build_cs(4, 4, 2);
        let (_lay, mut w) = synth_witness(4, 4, 2);
        w[l.base_nv] ^= 1;
        assert!(!satisfy(&l, &cs, &w));
    }
}

pub fn rebuild_witness_with_rho(
    l: &Layout,
    mut w: Vec<u64>,
    t: usize,
    f: usize,
    r: usize,
    rho: u64,
) -> Vec<u64> {
    let p = crate::batched::P as u128;
    w[l.idx_rho] = rho;
    w[l.base_rp] = 1;
    for tt in 1..t {
        let prod = (w[l.base_rp + tt - 1] as u128 * rho as u128) % p;
        w[l.base_rp + tt] = prod as u64;
    }
    for tt in 0..t {
        for j in 0..f {
            let prod = (w[l.base_rp + tt] as u128
                * w[l.base_pl + tt * f + j] as u128) % p;
            w[l.base_pt + tt * f + j] = prod as u64;
        }
    }
    for j in 0..f {
        let mut acc = 0u128;
        for tt in 0..t {
            acc += w[l.base_pt + tt * f + j] as u128;
        }
        w[l.base_cb + j] = (acc % p) as u64;
        w[l.base_va + j] = w[l.base_cb + j];
    }
    for k in 0..r {
        let mut acc = 0u128;
        for j in 0..f {
            let prod = (w[l.base_ap + k * f + j] as u128
                * w[l.base_va + k * f + j] as u128) % p;
            w[l.base_pf + k * f + j] = prod as u64;
            acc += prod;
        }
        w[l.base_fd + k] = (acc % p) as u64;
        w[l.base_nv + k] = w[l.base_fd + k];
    }
    w
}
