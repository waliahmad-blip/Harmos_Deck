// harmos-kun-rs/src/batched_r1cs.rs
//! B3-M4 — R1CS arithmetization of the batched FRI fold-chain verifier.
//! Mirror of harmos.lib.kun.batched_r1cs — byte-identical canonical serialization.
//! R2: rho and alphas are F_{p^11} 11-tuples over KoalaBear (x^11 + x^10 + 4).
//! Layout: idx_one=0, idx_rho=1 (11 coeffs at slots 1..11), base_alpha=12,
//! stride 11 everywhere, ext-mul aux 121 vars/step, RED-table reduction
//! x^deg = -x^(deg-1) - 4*x^(deg-11) (UNSHIFTED). Committed output fd[k][0]=nv[k].
use crate::batched::{h, P, BatchedProof, QueryProof, sha512};

pub(crate) type Row = Vec<(usize, u64)>;
pub(crate) type Constraint = (Row, Row, Row);
pub const EXT_C: u64 = 4; // x^11 = -x^10 - 4

#[derive(Clone, Copy, Debug)]
pub struct Layout {
    pub t: usize, pub f: usize, pub r: usize,
    pub idx_one: usize, pub idx_rho: usize,
    pub base_alpha: usize, pub base_rp: usize, pub base_ap: usize,
    pub base_pl: usize, pub base_pt: usize, pub base_cb: usize,
    pub base_va: usize, pub base_pf: usize, pub base_fd: usize,
    pub base_nv: usize, pub base_aux: usize, pub base_raux: usize,
    pub n_vars: usize,
}

pub fn make_layout(t: usize, f: usize, r: usize) -> Layout {
    assert!(t >= 1 && f >= 2 && f.is_power_of_two() && r >= 1, "bad shape");
    let idx_one = 0;
    let idx_rho = 1;
    let base_alpha = idx_rho + 11;
    let base_rp = base_alpha + 11 * r;
    let base_ap = base_rp + 11 * t;
    let base_pl = base_ap + r * f * 11;
    let base_pt = base_pl + t * f * 11;
    let base_cb = base_pt + t * f * 11;
    let base_va = base_cb + f * 11;
    let base_pf = base_va + r * f;
    let base_fd = base_pf + r * f * 11;
    let base_nv = base_fd + r * 11;
    let base_aux = base_nv + r;
    let base_raux = base_aux + 121 * r * (f - 1);
    Layout {
        t, f, r, idx_one, idx_rho, base_alpha, base_rp, base_ap,
        base_pl, base_pt, base_cb, base_va, base_pf, base_fd, base_nv, base_aux,
        base_raux, n_vars: base_raux + 121 * t * (f - 1),
    }
}

fn red(x: u64) -> u64 { x % P }

fn ext_reduce(d: &[u64; 21]) -> [u64; 11] {
    let mut work = *d;
    let mut deg = 20i64;
    while deg >= 11 {
        let coeff = work[deg as usize];
        if coeff != 0 {
            work[deg as usize] = 0;
            work[(deg - 1) as usize] = (work[(deg - 1) as usize] + P - coeff) % P;
            let sub = (4 * coeff) % P;
            work[(deg - 11) as usize] = (work[(deg - 11) as usize] + P - sub) % P;
        }
        deg -= 1;
    }
    let mut out = [0u64; 11];
    for i in 0..11 { out[i] = work[i]; }
    out
}

fn red_table() -> Vec<[u64; 11]> {
    let mut red = Vec::with_capacity(21);
    for deg in 0..21 {
        if deg < 11 {
            let mut v = [0u64; 11];
            v[deg] = 1;
            red.push(v);
        } else {
            let prev = red[deg - 1];
            let low = red[deg - 11];
            let mut v = [0u64; 11];
            for cc in 0..11 {
                v[cc] = (2 * P - prev[cc] - (4 * low[cc]) % P) % P;
            }
            red.push(v);
        }
    }
    red
}

pub fn build_cs(t: usize, f: usize, r: usize) -> (Layout, Vec<Constraint>) {
    let l = make_layout(t, f, r);
    let red = red_table();
    let mut cs: Vec<Constraint> = Vec::new();
    let one: Row = vec![(l.idx_one, 1)];
    cs.push((one.clone(), one.clone(), vec![(l.base_rp, 1)]));
    for cc in 1..11 {
        cs.push((vec![], one.clone(), vec![(l.base_rp + cc, 1)]));
    }
    for tt in 1..t {
        let roff = l.base_raux + 121 * (tt - 1);
        for i in 0..11 {
            for jj in 0..11 {
                cs.push((
                    vec![(l.base_rp + (tt - 1) * 11 + i, 1)],
                    vec![(l.idx_rho + jj, 1)],
                    vec![(roff + i * 11 + jj, 1)],
                ));
            }
        }
        for k in 0..11 {
            let mut row: Vec<(usize, u64)> = Vec::new();
            for deg in 0..21 {
                let coef = red[deg][k];
                if coef == 0 { continue; }
                for i in 0..11 {
                    for jj in 0..11 {
                        if i + jj == deg { row.push((roff + i * 11 + jj, coef)); }
                    }
                }
            }
            let mut merged: Vec<(usize, u64)> = Vec::new();
            for (idx, coef) in row {
                let c = coef % P;
                if c == 0 { continue; }
                let mut found = false;
                for m in merged.iter_mut() {
                    if m.0 == idx { m.1 = (m.1 + c) % P; found = true; break; }
                }
                if !found { merged.push((idx, c)); }
            }
            cs.push((merged, one.clone(), vec![(l.base_rp + tt * 11 + k, 1)]));
        }
    }
    for k in 0..r {
        let ak0 = l.base_alpha + 11 * k;
        cs.push((one.clone(), one.clone(), vec![(l.base_ap + (k * f + 0) * 11, 1)]));
        for cc in 1..11 {
            cs.push((vec![], one.clone(), vec![(l.base_ap + (k * f + 0) * 11 + cc, 1)]));
        }
        for j in 1..f {
            let aoff = l.base_aux + 121 * (k * (f - 1) + (j - 1));
            for i in 0..11 {
                for jj in 0..11 {
                    cs.push((
                        vec![(l.base_ap + (k * f + (j - 1)) * 11 + i, 1)],
                        vec![(ak0 + jj, 1)],
                        vec![(aoff + i * 11 + jj, 1)],
                    ));
                }
            }
            for kk in 0..11 {
                let mut row: Vec<(usize, u64)> = Vec::new();
                for deg in 0..21 {
                    let coef = red[deg][kk];
                    if coef == 0 { continue; }
                    for i in 0..11 {
                        for jj in 0..11 {
                            if i + jj == deg { row.push((aoff + i * 11 + jj, coef)); }
                        }
                    }
                }
                let mut merged: Vec<(usize, u64)> = Vec::new();
                for (idx, coef) in row {
                    let c = coef % P;
                    if c == 0 { continue; }
                    let mut found = false;
                    for m in merged.iter_mut() {
                        if m.0 == idx { m.1 = (m.1 + c) % P; found = true; break; }
                    }
                    if !found { merged.push((idx, c)); }
                }
                cs.push((merged, one.clone(), vec![(l.base_ap + (k * f + j) * 11 + kk, 1)]));
            }
        }
    }
    for j in 0..f {
        for tt in 0..t {
            for cc in 0..11 {
                cs.push((
                    vec![(l.base_rp + tt * 11 + cc, 1)],
                    vec![(l.base_pl + tt * f + j, 1)],
                    vec![(l.base_pt + (tt * f + j) * 11 + cc, 1)],
                ));
            }
        }
        for cc in 0..11 {
            let a: Row = (0..t).map(|tt| (l.base_pt + (tt * f + j) * 11 + cc, 1)).collect();
            cs.push((a, one.clone(), vec![(l.base_cb + j * 11 + cc, 1)]));
        }
    }
    for k in 0..r {
        for j in 0..f {
            for cc in 0..11 {
                cs.push((
                    vec![(l.base_ap + (k * f + j) * 11 + cc, 1)],
                    vec![(l.base_va + k * f + j, 1)],
                    vec![(l.base_pf + (k * f + j) * 11 + cc, 1)],
                ));
            }
        }
        for cc in 0..11 {
            let a: Row = (0..f).map(|j| (l.base_pf + (k * f + j) * 11 + cc, 1)).collect();
            cs.push((a, one.clone(), vec![(l.base_fd + k * 11 + cc, 1)]));
        }
        cs.push((vec![(l.base_fd + k * 11, 1), (l.base_nv + k, P - 1)], one.clone(), vec![]));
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
    // Python's fingerprint: sha512 of the canonical constraint bytes.
    // Must use plain sha512, NOT wide_sha (R4 changed h() to wide_sha).
    let canonical = canonical_bytes(&cs);
    sha512(&canonical)
}

fn fill_extmul_step(w: &mut Vec<u64>, l: &Layout, k: usize, j: usize, apow: [u64; 11], alpha: [u64; 11]) -> [u64; 11] {
    let off = l.base_aux + 121 * (k * (l.f - 1) + (j - 1));
    let mut s = [0u64; 121];
    for i in 0..11 {
        for jj in 0..11 {
            s[i * 11 + jj] = (apow[i] as u128 * alpha[jj] as u128 % P as u128) as u64;
            w[off + i * 11 + jj] = s[i * 11 + jj];
        }
    }
    let mut d = [0u64; 21];
    for i in 0..11 {
        for jj in 0..11 {
            d[i + jj] = (d[i + jj] + s[i * 11 + jj]) % P;
        }
    }
    let c = ext_reduce(&d);
    let base = l.base_ap + (k * l.f + j) * 11;
    for cc in 0..11 { w[base + cc] = c[cc]; }
    c
}

fn fill_rho_extmul_step(w: &mut Vec<u64>, l: &Layout, t: usize, rp: [u64; 11], rho: [u64; 11]) -> [u64; 11] {
    let off = l.base_raux + 121 * (t - 1);
    let mut s = [0u64; 121];
    for i in 0..11 {
        for jj in 0..11 {
            s[i * 11 + jj] = (rp[i] as u128 * rho[jj] as u128 % P as u128) as u64;
            w[off + i * 11 + jj] = s[i * 11 + jj];
        }
    }
    let mut d = [0u64; 21];
    for i in 0..11 {
        for jj in 0..11 {
            d[i + jj] = (d[i + jj] + s[i * 11 + jj]) % P;
        }
    }
    let c = ext_reduce(&d);
    let base = l.base_rp + t * 11;
    for cc in 0..11 { w[base + cc] = c[cc]; }
    c
}

pub fn synth_witness(t: usize, f: usize, r: usize) -> (Layout, Vec<u64>) {
    let mut alphas: Vec<u64> = Vec::with_capacity(11 * r);
    for k in 0..r {
        for cc in 0..11 {
            alphas.push(((k * 101 + 5 + cc * 100) % (P as usize)) as u64);
        }
    }
    synth_witness_with_alphas(t, f, r, &alphas)
}

pub fn synth_witness_with_alphas(t: usize, f: usize, r: usize, alphas: &[u64]) -> (Layout, Vec<u64>) {
    let l = make_layout(t, f, r);
    let mut w = vec![0u64; l.n_vars];
    w[l.idx_one] = 1;
    let rho: [u64; 11] = std::array::from_fn(|cc| ((t * 31 + 7 + cc * (t * 13 + 11)) % (P as usize)) as u64);
    for cc in 0..11 { w[l.idx_rho + cc] = rho[cc]; }
    let af: Vec<[u64; 11]> = if alphas.len() == 11 * r {
        (0..r).map(|k| std::array::from_fn(|cc| alphas[11 * k + cc])).collect()
    } else {
        assert_eq!(alphas.len(), r, "alphas length must be r or 11r");
        (0..r).map(|k| { let mut a = [0u64; 11]; a[0] = alphas[k]; a }).collect()
    };
    for k in 0..r {
        for cc in 0..11 { w[l.base_alpha + 11 * k + cc] = af[k][cc]; }
    }
    let mut rp_chain: Vec<[u64; 11]> = Vec::with_capacity(t);
    rp_chain.push([1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    w[l.base_rp] = 1;
    for cc in 1..11 { w[l.base_rp + cc] = 0; }
    for tt in 1..t {
        rp_chain.push(fill_rho_extmul_step(&mut w, &l, tt, rp_chain[tt - 1], rho));
    }
    for tt in 0..t {
        for j in 0..f {
            let pv = ((tt * 7 + j * 13 + 1) % (P as usize)) as u64;
            w[l.base_pl + tt * f + j] = pv;
            for cc in 0..11 {
                w[l.base_pt + (tt * f + j) * 11 + cc] = rp_chain[tt][cc] * pv % P;
            }
        }
    }
    for j in 0..f {
        for cc in 0..11 {
            let acc: u128 = (0..t).map(|tt| w[l.base_pt + (tt * f + j) * 11 + cc] as u128).sum::<u128>() % P as u128;
            w[l.base_cb + j * 11 + cc] = acc as u64;
        }
    }
    for k in 0..r {
        let mut apow_chain: Vec<[u64; 11]> = Vec::with_capacity(f);
        apow_chain.push([1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
        w[l.base_ap + (k * f + 0) * 11] = 1;
        for j in 1..f {
            let c = fill_extmul_step(&mut w, &l, k, j, apow_chain[j - 1], af[k]);
            apow_chain.push(c);
        }
        for j in 0..f {
            let va_val = ((k * 17 + j * 5 + 3) % (P as usize)) as u64;
            w[l.base_va + k * f + j] = va_val;
            let aj = apow_chain[j];
            for cc in 0..11 {
                w[l.base_pf + (k * f + j) * 11 + cc] = aj[cc] * va_val % P;
            }
        }
        let mut fd = [0u128; 11];
        for j in 0..f {
            for cc in 0..11 { fd[cc] += w[l.base_pf + (k * f + j) * 11 + cc] as u128; }
        }
        for cc in 0..11 { w[l.base_fd + k * 11 + cc] = (fd[cc] % P as u128) as u64; }
        w[l.base_nv + k] = w[l.base_fd + k * 11];
    }
    (l, w)
}

pub fn witness_from_query(pr: &BatchedProof, qp: &QueryProof, alphas: Option<&[u64]>) -> (Layout, Vec<u64>) {
    let t = pr.trace_count;
    let f = pr.fold_factor;
    let chain_roots_pre: Vec<[u8; 128]> = qp.chain_roots.clone();
    let r = if !chain_roots_pre.is_empty() { chain_roots_pre.len() } else { pr.round_roots.len() };
    let l = make_layout(t, f, r);
    let mut w = vec![0u64; l.n_vars];
    w[l.idx_one] = 1;
    let rho_q = crate::challenge_sites_v3::rho_q_ext11(&pr.root0, qp.idx0);
    for cc in 0..11 { w[l.idx_rho + cc] = rho_q[cc] % P; }
    let alphas_q: Vec<[u64; 11]> = if chain_roots_pre.len() >= r {
        (0..r).map(|k| crate::challenge_sites_v3::alpha_ext11(&chain_roots_pre[k], k)).collect()
    } else if let Some(al) = alphas {
        if al.len() >= r {
            (0..r).map(|k| { let mut a = [0u64; 11]; a[0] = al[k]; a }).collect()
        } else {
            let roots: Vec<[u8; 128]> = std::iter::once(pr.root0).chain(pr.round_roots.iter().copied()).collect();
            (0..r).map(|k| crate::challenge_sites_v3::alpha_ext11(&roots[k], k)).collect()
        }
    } else {
        let roots: Vec<[u8; 128]> = std::iter::once(pr.root0).chain(pr.round_roots.iter().copied()).collect();
        (0..r).map(|k| crate::challenge_sites_v3::alpha_ext11(&roots[k], k)).collect()
    };
    for k in 0..r {
        for cc in 0..11 { w[l.base_alpha + 11 * k + cc] = alphas_q[k][cc] % P; }
    }
    let mut rp_chain: Vec<[u64; 11]> = Vec::with_capacity(t);
    rp_chain.push([1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    w[l.base_rp] = 1;
    for cc in 1..11 { w[l.base_rp + cc] = 0; }
    for tt in 1..t {
        rp_chain.push(fill_rho_extmul_step(&mut w, &l, tt, rp_chain[tt - 1], rho_q));
    }
    for k in 0..r {
        let mut apow_chain: Vec<[u64; 11]> = Vec::with_capacity(f);
        apow_chain.push([1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
        w[l.base_ap + (k * f + 0) * 11] = 1;
        for j in 1..f {
            let c = fill_extmul_step(&mut w, &l, k, j, apow_chain[j - 1], alphas_q[k]);
            apow_chain.push(c);
        }
    }
    for j in 0..f {
        assert_eq!(qp.group0[j].len(), t, "group0 row length mismatch");
        for tt in 0..t {
            let pv = qp.group0[j][tt] % P;
            w[l.base_pl + tt * f + j] = pv;
            for cc in 0..11 {
                w[l.base_pt + (tt * f + j) * 11 + cc] = rp_chain[tt][cc] * pv % P;
            }
        }
    }
    for j in 0..f {
        for cc in 0..11 {
            let acc: u128 = (0..t).map(|tt| w[l.base_pt + (tt * f + j) * 11 + cc] as u128).sum::<u128>() % P as u128;
            w[l.base_cb + j * 11 + cc] = acc as u64;
        }
    }
    for j in 0..f { w[l.base_va + j] = w[l.base_cb + j * 11]; }
    for k in 1..r - 1 {
        assert!(k - 1 < qp.levels.len(), "missing K6-B1 intermediate level");
        let vals = &qp.levels[k - 1].values;
        assert_eq!(vals.len(), f, "level values length mismatch");
        for j in 0..f { w[l.base_va + k * f + j] = vals[j] % P; }
    }
    // Phase 1: level r-1 is opened in full (last_level), not sampled.
    for j in 0..f { w[l.base_va + (r - 1) * f + j] = qp.last_level[(qp.idx0 / f.pow(r as u32)) * f + j] % P; }
    for k in 0..r {
        let mut apow_chain: Vec<[u64; 11]> = Vec::with_capacity(f);
        apow_chain.push([1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
        w[l.base_ap + (k * f + 0) * 11] = 1;
        for j in 1..f {
            let c = fill_extmul_step(&mut w, &l, k, j, apow_chain[j - 1], alphas_q[k]);
            apow_chain.push(c);
        }
        for j in 0..f {
            let va_val = w[l.base_va + k * f + j];
            let aj = apow_chain[j];
            for cc in 0..11 {
                w[l.base_pf + (k * f + j) * 11 + cc] = aj[cc] * va_val % P;
            }
        }
        let mut fd = [0u128; 11];
        for j in 0..f {
            for cc in 0..11 { fd[cc] += w[l.base_pf + (k * f + j) * 11 + cc] as u128; }
        }
        for cc in 0..11 { w[l.base_fd + k * 11 + cc] = (fd[cc] % P as u128) as u64; }
        w[l.base_nv + k] = w[l.base_fd + k * 11];
    }
    let mut i = qp.idx0;
    for k in 0..r {
        i /= f;
        if k + 1 < r - 1 {
            assert!(k < qp.levels.len(), "missing K6-B1 target level");
            w[l.base_nv + k] = qp.levels[k].values[i % f] % P;
        } else if k + 1 == r - 1 {
            w[l.base_nv + k] = qp.last_level[i] % P;
        } else {
            w[l.base_nv + k] = qp.terminal_values[i] % P;
        }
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
            return false;
        }
    }
    true
}

pub fn rebuild_witness_with_rho(l: &Layout, mut w: Vec<u64>, t: usize, f: usize, r: usize, rho: [u64; 11]) -> Vec<u64> {
    let p = P as u128;
    for cc in 0..11 { w[l.idx_rho + cc] = rho[cc]; }
    let mut rp_chain: Vec<[u64; 11]> = Vec::with_capacity(t);
    rp_chain.push([1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    w[l.base_rp] = 1;
    for cc in 1..11 { w[l.base_rp + cc] = 0; }
    for tt in 1..t {
        rp_chain.push(fill_rho_extmul_step(&mut w, &l, tt, rp_chain[tt - 1], rho));
    }
    for tt in 0..t {
        for j in 0..f {
            for cc in 0..11 {
                w[l.base_pt + (tt * f + j) * 11 + cc] = (rp_chain[tt][cc] as u128 * w[l.base_pl + tt * f + j] as u128 % p) as u64;
            }
        }
    }
    for j in 0..f {
        for cc in 0..11 {
            let mut acc = 0u128;
            for tt in 0..t { acc += w[l.base_pt + (tt * f + j) * 11 + cc] as u128; }
            w[l.base_cb + j * 11 + cc] = (acc % p) as u64;
        }
        w[l.base_va + j] = w[l.base_cb + j * 11];
    }
    for k in 0..r {
        let alpha = std::array::from_fn(|cc| w[l.base_alpha + 11 * k + cc]);
        let mut apow_chain: Vec<[u64; 11]> = Vec::with_capacity(f);
        apow_chain.push([1u64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
        w[l.base_ap + (k * f + 0) * 11] = 1;
        for j in 1..f {
            let c = fill_extmul_step(&mut w, l, k, j, apow_chain[j - 1], alpha);
            apow_chain.push(c);
        }
        for j in 0..f {
            let va_val = w[l.base_va + k * f + j];
            let aj = apow_chain[j];
            for cc in 0..11 {
                w[l.base_pf + (k * f + j) * 11 + cc] = (aj[cc] as u128 * va_val as u128 % p) as u64;
            }
        }
        let mut fd = [0u128; 11];
        for j in 0..f { for cc in 0..11 { fd[cc] += w[l.base_pf + (k * f + j) * 11 + cc] as u128; } }
        for cc in 0..11 { w[l.base_fd + k * 11 + cc] = (fd[cc] % p) as u64; }
        w[l.base_nv + k] = w[l.base_fd + k * 11];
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
        assert_eq!((quad, lin, total), (1353, 200, 1553));
    }
    #[test]
    fn layout_pinned_4_4_2() {
        let l = make_layout(4, 4, 2);
        assert_eq!(l.base_alpha, 12);
        assert_eq!(l.base_rp, 34);
        assert_eq!(l.n_vars, 2860);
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
