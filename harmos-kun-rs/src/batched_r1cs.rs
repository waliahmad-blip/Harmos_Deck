//! B3-M4 — R1CS arithmetization of the batched FRI fold-chain verifier.
//! Mirror of harmos.lib.kun.batched_r1cs — byte-identical canonical serialization.
//! B2: folding challenges are F_{p^4} elements; apow chain via schoolbook
//! ext-mul (16 aux vars/step, x^4 = x + 5); fold partials linear in va
//! (embedded (v,0,0,0)); committed output fd[k][0] = nv[k].

use crate::batched::{h, P};

pub(crate) type Row = Vec<(usize, u64)>;
pub(crate) type Constraint = (Row, Row, Row);

pub const EXT_C: u64 = 5;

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
    pub base_aux: usize,
    pub base_raux: usize,
    pub n_vars: usize,
}

pub fn make_layout(t: usize, f: usize, r: usize) -> Layout {
    assert!(t >= 1 && f >= 2 && f.is_power_of_two() && r >= 1, "bad shape");
    let idx_one = 0;
    let idx_rho = 1;
    let base_alpha = 5;
    let base_rp = base_alpha + 4 * r;
    let base_ap = base_rp + 4 * t;
    let base_ap = base_rp + 4 * t;
    let base_pl = base_ap + r * f * 4;
    let base_pt = base_pl + t * f * 4;
    let base_cb = base_pt + t * f * 4;
    let base_va = base_cb + f * 4;
    let base_pf = base_va + r * f;
    let base_fd = base_pf + r * f * 4;
    let base_nv = base_fd + r * 4;
    let base_aux = base_nv + r;
    let base_raux = base_aux + 16 * r * (f - 1);
    Layout {
        t, f, r, idx_one, idx_rho, base_alpha, base_rp, base_ap,
        base_pl, base_pt, base_cb, base_va, base_pf, base_fd, base_nv, base_aux,
        base_raux,
        n_vars: base_raux + 16 * t * (f - 1),
    }
}

fn red(x: u64) -> u64 { x % P }

pub fn build_cs(t: usize, f: usize, r: usize) -> (Layout, Vec<Constraint>) {
    let l = make_layout(t, f, r);
    let mut cs: Vec<Constraint> = Vec::new();
    let one: Row = vec![(l.idx_one, 1)];

    // R1: rhopow chain is F_{p^4}; rhopow[0] = (1,0,0,0)
    cs.push((one.clone(), one.clone(), vec![(l.base_rp, 1)]));
    for cc in 1..4 {
        cs.push((vec![], one.clone(), vec![(l.base_rp + cc, 1)]));
    }
    // rhopow[tt+1] = rhopow[tt] * rho (schoolbook ext-mul, 16 aux in raux)
    for tt in 1..t {
        let roff = l.base_raux + 16 * (tt - 1);
        for i in 0..4 {
            for jj in 0..4 {
                cs.push((
                    vec![(l.base_rp + (tt - 1) * 4 + i, 1)],
                    vec![(l.idx_rho + jj, 1)],
                    vec![(roff + i * 4 + jj, 1)],
                ));
            }
        }
        cs.push((
            vec![(roff + 0, 1), (roff + 7, EXT_C), (roff + 10, EXT_C), (roff + 13, EXT_C)],
            one.clone(),
            vec![(l.base_rp + tt * 4 + 0, 1)],
        ));
        cs.push((
            vec![(roff + 1, 1), (roff + 4, 1), (roff + 7, 1), (roff + 10, 1), (roff + 13, 1), (roff + 11, EXT_C), (roff + 14, EXT_C)],
            one.clone(),
            vec![(l.base_rp + tt * 4 + 1, 1)],
        ));
        cs.push((
            vec![(roff + 2, 1), (roff + 5, 1), (roff + 8, 1), (roff + 11, 1), (roff + 14, 1), (roff + 15, EXT_C)],
            one.clone(),
            vec![(l.base_rp + tt * 4 + 2, 1)],
        ));
        cs.push((
            vec![(roff + 3, 1), (roff + 6, 1), (roff + 9, 1), (roff + 12, 1), (roff + 15, 1)],
            one.clone(),
            vec![(l.base_rp + tt * 4 + 3, 1)],
        ));
    }
    for k in 0..r {
        let ak0 = l.base_alpha + 4 * k;
        // apow[k][0] = (1,0,0,0)
        cs.push((one.clone(), one.clone(), vec![(l.base_ap + (k * f + 0) * 4, 1)]));
        for cc in 1..4 {
            cs.push((vec![], one.clone(), vec![(l.base_ap + (k * f + 0) * 4 + cc, 1)]));
        }
        // apow[k][j] = apow[k][j-1] * alpha_k (schoolbook ext-mul, 16 aux)
        for j in 1..f {
            let aoff = l.base_aux + 16 * (k * (f - 1) + (j - 1));
            for i in 0..4 {
                for jj in 0..4 {
                    cs.push((
                        vec![(l.base_ap + (k * f + (j - 1)) * 4 + i, 1)],
                        vec![(ak0 + jj, 1)],
                        vec![(aoff + i * 4 + jj, 1)],
                    ));
                }
            }
            // degree sums s[i][jj] = apow[i]*alpha[jj], deg i+jj; reduce x^4=x+5
            // c0 = s0 + 5*(s7+s10+s13)
            cs.push((
                vec![(aoff + 0, 1), (aoff + 7, EXT_C), (aoff + 10, EXT_C), (aoff + 13, EXT_C)],
                one.clone(),
                vec![(l.base_ap + (k * f + j) * 4 + 0, 1)],
            ));
            // c1 = (s1+s4) + (s7+s10+s13) + 5*(s11+s14)
            cs.push((
                vec![(aoff + 1, 1), (aoff + 4, 1), (aoff + 7, 1), (aoff + 10, 1), (aoff + 13, 1), (aoff + 11, EXT_C), (aoff + 14, EXT_C)],
                one.clone(),
                vec![(l.base_ap + (k * f + j) * 4 + 1, 1)],
            ));
            // c2 = (s2+s5+s8) + (s11+s14) + 5*s15
            cs.push((
                vec![(aoff + 2, 1), (aoff + 5, 1), (aoff + 8, 1), (aoff + 11, 1), (aoff + 14, 1), (aoff + 15, EXT_C)],
                one.clone(),
                vec![(l.base_ap + (k * f + j) * 4 + 2, 1)],
            ));
            // c3 = (s3+s6+s9+s12) + s15
            cs.push((
                vec![(aoff + 3, 1), (aoff + 6, 1), (aoff + 9, 1), (aoff + 12, 1), (aoff + 15, 1)],
                one.clone(),
                vec![(l.base_ap + (k * f + j) * 4 + 3, 1)],
            ));
        }
    }
    // R1: combined partials in F_{p^4}: pt[(t*f+j)*4+cc] = rp[t][cc] * pl[t][j]
    for j in 0..f {
        for tt in 0..t {
            for cc in 0..4 {
                cs.push((
                    vec![(l.base_rp + tt * 4 + cc, 1)],
                    vec![(l.base_pl + tt * f + j, 1)],
                    vec![(l.base_pt + (tt * f + j) * 4 + cc, 1)],
                ));
            }
        }
        for cc in 0..4 {
            let a: Row = (0..t).map(|tt| (l.base_pt + (tt * f + j) * 4 + cc, 1)).collect();
            cs.push((a, one.clone(), vec![(l.base_cb + j * 4 + cc, 1)]));
        }
    }
    // fold partials + linear sums + equalities
    for k in 0..r {
        for j in 0..f {
            for cc in 0..4 {
                cs.push((
                    vec![(l.base_ap + (k * f + j) * 4 + cc, 1)],
                    vec![(l.base_va + k * f + j, 1)],
                    vec![(l.base_pf + (k * f + j) * 4 + cc, 1)],
                ));
            }
        }
        for cc in 0..4 {
            let a: Row = (0..f).map(|j| (l.base_pf + (k * f + j) * 4 + cc, 1)).collect();
            cs.push((a, one.clone(), vec![(l.base_fd + k * 4 + cc, 1)]));
        }
        cs.push((vec![(l.base_fd + k * 4, 1), (l.base_nv + k, red(P - 1))], one.clone(), vec![]));
    }
    (l, cs)
}

pub fn counts(cs: &[Constraint]) -> (usize, usize, usize) {
    let quad = cs.iter().filter(|(_a, b, _c)| b.as_slice() != [(0usize, 1u64)]).count();
    let lin = cs.len() - quad;
    (quad, lin, cs.len())
}

fn ser_row(row: &Row) -> String {
    let mut items: Vec<String> = row.iter().map(|(i, v)| format!("{}:{}", i, red(*v))).collect();
    items.sort_by(|x, y| {
        let xi: usize = x.split(':').next().unwrap().parse().unwrap();
        let yi: usize = y.split(':').next().unwrap().parse().unwrap();
        xi.cmp(&yi).then(x.cmp(&y))
    });
    items.join(",")
}

pub fn canonical_bytes(cs: &[Constraint]) -> Vec<u8> {
    let parts: Vec<String> = cs.iter().map(|(a, b, c)| format!("{}|{}|{}", ser_row(a), ser_row(b), ser_row(c))).collect();
    parts.join(";").into_bytes()
}

pub fn structural_fingerprint(t: usize, f: usize, r: usize) -> [u8; 64] {
    let (_l, cs) = build_cs(t, f, r);
    h(&[&canonical_bytes(&cs)])
}

fn ext_mul(a: [u64; 4], b: [u64; 4]) -> [u64; 4] {
    let p = P as u128;
    let mut d = [0u128; 7];
    for i in 0..4 {
        for j in 0..4 {
            d[i + j] = (d[i + j] + a[i] as u128 * b[j] as u128) % p;
        }
    }
    [
        ((d[0] + 5 * d[4]) % p) as u64,
        ((d[1] + d[4] + 5 * d[5]) % p) as u64,
        ((d[2] + d[5] + 5 * d[6]) % p) as u64,
        ((d[3] + d[6]) % p) as u64,
    ]
}

fn fill_extmul_step(w: &mut Vec<u64>, l: &Layout, k: usize, j: usize, apow: [u64; 4], alpha: [u64; 4]) -> [u64; 4] {
    let off = l.base_aux + 16 * (k * (l.f - 1) + (j - 1));
    let mut s = [0u64; 16];
    for i in 0..4 {
        for jj in 0..4 {
            s[i * 4 + jj] = (apow[i] as u128 * alpha[jj] as u128 % P as u128) as u64;
            w[off + i * 4 + jj] = s[i * 4 + jj];
        }
    }
    let mut d = [0u128; 7];
    for i in 0..4 {
        for jj in 0..4 {
            d[i + jj] = (d[i + jj] + s[i * 4 + jj] as u128) % P as u128;
        }
    }
    let p = P as u128;
    let c = [
        ((d[0] + 5 * d[4]) % p) as u64,
        ((d[1] + d[4] + 5 * d[5]) % p) as u64,
        ((d[2] + d[5] + 5 * d[6]) % p) as u64,
        ((d[3] + d[6]) % p) as u64,
    ];
    let base = l.base_ap + (k * l.f + j) * 4;
    for cc in 0..4 {
        w[base + cc] = c[cc];
    }
    c
}

/// R1: rho-chain ext-mul step. Writes 16 aux at base_raux + 16*(tt-1),
/// computes rp * rho in F_{p^4} (x^4 = x + 5), writes rp_chain[tt], returns it.
fn fill_rho_extmul_step(w: &mut Vec<u64>, l: &Layout, tt: usize, rp: [u64; 4], rho: [u64; 4]) -> [u64; 4] {
    let off = l.base_raux + 16 * (tt - 1);
    let mut s = [0u64; 16];
    for i in 0..4 {
        for jj in 0..4 {
            s[i * 4 + jj] = (rp[i] as u128 * rho[jj] as u128 % P as u128) as u64;
            w[off + i * 4 + jj] = s[i * 4 + jj];
        }
    }
    let mut d = [0u128; 7];
    for i in 0..4 {
        for jj in 0..4 {
            d[i + jj] = (d[i + jj] + s[i * 4 + jj] as u128) % P as u128;
        }
    }
    let p = P as u128;
    let c = [
        ((d[0] + 5 * d[4]) % p) as u64,
        ((d[1] + d[4] + 5 * d[5]) % p) as u64,
        ((d[2] + d[5] + 5 * d[6]) % p) as u64,
        ((d[3] + d[6]) % p) as u64,
    ];
    let base = l.base_rp + tt * 4;
    for cc in 0..4 {
        w[base + cc] = c[cc];
    }
    c
}

/// Deterministic satisfying witness (mirrors Python synth_witness).
pub fn synth_witness(t: usize, f: usize, r: usize) -> (Layout, Vec<u64>) {
    let mut alphas: Vec<u64> = Vec::with_capacity(4 * r);
    for k in 0..r {
        alphas.push(((k * 101 + 5) % (P as usize)) as u64);
        alphas.push(((k * 101 + 105) % (P as usize)) as u64);
        alphas.push(((k * 101 + 205) % (P as usize)) as u64);
        alphas.push(((k * 101 + 305) % (P as usize)) as u64);
    }
    synth_witness_with_alphas(t, f, r, &alphas)
}

/// alphas: flat 4r coefficients (ext) OR r base-field values (embedded (v,0,0,0)).
pub fn synth_witness_with_alphas(t: usize, f: usize, r: usize, alphas: &[u64]) -> (Layout, Vec<u64>) {
    let l = make_layout(t, f, r);
    let mut w = vec![0u64; l.n_vars];
    w[l.idx_one] = 1;
    let rho = [((t * 31 + 7) % (P as usize)) as u64, ((t * 13 + 11) % (P as usize)) as u64, ((t * 5 + 3) % (P as usize)) as u64, ((t * 17 + 1) % (P as usize)) as u64];
    for cc in 0..4 {
        w[l.idx_rho + cc] = rho[cc];
    }
    let af: Vec<[u64; 4]> = if alphas.len() == 4 * r {
        (0..r).map(|k| [alphas[4 * k], alphas[4 * k + 1], alphas[4 * k + 2], alphas[4 * k + 3]]).collect()
    } else {
        assert_eq!(alphas.len(), r, "alphas length must be r or 4r");
        (0..r).map(|k| [alphas[k], 0, 0, 0]).collect()
    };
    for k in 0..r {
        for cc in 0..4 {
            w[l.base_alpha + 4 * k + cc] = af[k][cc];
        }
    }
    let mut rp_chain: Vec<[u64; 4]> = Vec::with_capacity(t);
    rp_chain.push([1u64, 0, 0, 0]);
    w[l.base_rp] = 1;
    for cc in 1..4 {
        w[l.base_rp + cc] = 0;
    }
    for tt in 1..t {
        rp_chain.push(fill_rho_extmul_step(&mut w, &l, tt, rp_chain[tt - 1], rho));
    }
    for tt in 0..t {
        for j in 0..f {
            let pv = ((tt * 7 + j * 13 + 1) % (P as usize)) as u64;
            w[l.base_pl + tt * f + j] = pv;
            for cc in 0..4 {
                w[l.base_pt + (tt * f + j) * 4 + cc] = rp_chain[tt][cc] * pv % P;
            }
        }
    }
    for j in 0..f {
        for cc in 0..4 {
            let acc: u128 = (0..t).map(|tt| w[l.base_pt + (tt * f + j) * 4 + cc] as u128).sum::<u128>() % P as u128;
            w[l.base_cb + j * 4 + cc] = acc as u64;
        }
    }
    for k in 0..r {
        let mut apow_chain: Vec<[u64; 4]> = Vec::with_capacity(f);
        apow_chain.push([1u64, 0, 0, 0]);
        w[l.base_ap + (k * f + 0) * 4] = 1;
        for j in 1..f {
            let c = fill_extmul_step(&mut w, &l, k, j, apow_chain[j - 1], af[k]);
            apow_chain.push(c);
        }
        for j in 0..f {
            let va_val = ((k * 17 + j * 5 + 3) % (P as usize)) as u64;
            w[l.base_va + k * f + j] = va_val;
            let aj = apow_chain[j];
            for cc in 0..4 {
                w[l.base_pf + (k * f + j) * 4 + cc] = aj[cc] * va_val % P;
            }
        }
        let mut fd = [0u128; 4];
        for j in 0..f {
            for cc in 0..4 {
                fd[cc] += w[l.base_pf + (k * f + j) * 4 + cc] as u128;
            }
        }
        for cc in 0..4 {
            w[l.base_fd + k * 4 + cc] = (fd[cc] % P as u128) as u64;
        }
        w[l.base_nv + k] = w[l.base_fd + k * 4];
    }
    (l, w)
}

fn eval_row(row: &Row, w: &[u64]) -> u128 {
    row.iter().map(|(i, v)| (*v as u128) * (w[*i] as u128) % P as u128).sum::<u128>() % P as u128
}

pub fn satisfy(l: &Layout, cs: &[Constraint], w: &[u64]) -> bool {
    if w.len() != l.n_vars { return false; }
    for (ci, (a, b, c)) in cs.iter().enumerate() {
        let lhs = eval_row(a, w) * eval_row(b, w) % P as u128;
        let rhs = eval_row(c, w);
        if lhs != rhs {
            eprintln!("SATISFY FAIL constraint {}: lhs={} rhs={} diff={}", ci, lhs, rhs, (lhs + P as u128 - rhs) % P as u128);
            eprintln!("  a={:?}", a);
            eprintln!("  b={:?}", b);
            eprintln!("  c={:?}", c);
            return false;
        }
    }
    true
}

pub fn rebuild_witness_with_rho(l: &Layout, mut w: Vec<u64>, t: usize, f: usize, r: usize, rho: [u64; 4]) -> Vec<u64> {
    let p = P as u128;
    for cc in 0..4 {
        w[l.idx_rho + cc] = rho[cc];
    }
    let mut rp_chain: Vec<[u64; 4]> = Vec::with_capacity(t);
    rp_chain.push([1u64, 0, 0, 0]);
    w[l.base_rp] = 1;
    for cc in 1..4 {
        w[l.base_rp + cc] = 0;
    }
    for tt in 1..t {
        rp_chain.push(fill_rho_extmul_step(&mut w, &l, tt, rp_chain[tt - 1], rho));
    }
    for tt in 0..t {
        for j in 0..f {
            for cc in 0..4 {
                w[l.base_pt + (tt * f + j) * 4 + cc] = (rp_chain[tt][cc] as u128 * w[l.base_pl + tt * f + j] as u128 % p) as u64;
            }
        }
    }
    for j in 0..f {
        for cc in 0..4 {
            let mut acc = 0u128;
            for tt in 0..t { acc += w[l.base_pt + (tt * f + j) * 4 + cc] as u128; }
            w[l.base_cb + j * 4 + cc] = (acc % p) as u64;
        }
        w[l.base_va + j] = w[l.base_cb + j * 4];
    }
    for k in 0..r {
        let alpha = [w[l.base_alpha + 4 * k], w[l.base_alpha + 4 * k + 1], w[l.base_alpha + 4 * k + 2], w[l.base_alpha + 4 * k + 3]];
        let mut apow_chain: Vec<[u64; 4]> = Vec::with_capacity(f);
        apow_chain.push([1u64, 0, 0, 0]);
        w[l.base_ap + (k * f + 0) * 4] = 1;
        for j in 1..f {
            let c = fill_extmul_step(&mut w, l, k, j, apow_chain[j - 1], alpha);
            apow_chain.push(c);
        }
        for j in 0..f {
            let va_val = w[l.base_va + k * f + j];
            let aj = apow_chain[j];
            for cc in 0..4 {
                w[l.base_pf + (k * f + j) * 4 + cc] = (aj[cc] as u128 * va_val as u128 % p) as u64;
            }
        }
        let mut fd = [0u128; 4];
        for j in 0..f { for cc in 0..4 { fd[cc] += w[l.base_pf + (k * f + j) * 4 + cc] as u128; } }
        for cc in 0..4 { w[l.base_fd + k * 4 + cc] = (fd[cc] % p) as u64; }
        w[l.base_nv + k] = w[l.base_fd + k * 4];
    }
    w
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn counts_pinned_4_4_2() {
        let (_l, cs) = build_cs(4, 4, 2);
        let (quad, lin, total) = counts(&cs);
        assert_eq!((quad, lin, total), (240, 74, 314));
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
