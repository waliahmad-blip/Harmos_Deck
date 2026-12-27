//! KUN-10000 fold over F(FP^128): the FULL element is carried, never a projection.
use crate::ext_field768::{Elem, DEG, ZERO, add, mul, one};

pub fn fold(vals: &[Elem], alpha: &Elem, f: usize) -> Vec<Elem> {
    assert!(vals.len() % f == 0, "fold requires level length divisible by fold factor");
    let mut out = Vec::with_capacity(vals.len() / f);
    let mut i = 0;
    while i < vals.len() {
        let mut acc = ZERO;
        let mut apow = one();
        for j in 0..f {
            acc = add(&acc, &mul(&apow, &vals[i + j]));
            apow = mul(&apow, alpha);
        }
        out.push(acc);
        i += f;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn fold_head8_matches_python() {
        let mut alpha = [0u64; DEG]; alpha[0] = 7; for j in 1..DEG { alpha[j] = 3; }
        let v: Vec<Elem> = (0..4).map(|i| { let mut e = [0u64; DEG]; e[0] = i + 1; for j in 1..DEG { e[j] = i; } e }).collect();
        let out = fold(&v, &alpha, 2);
        assert_eq!(&out[0][..8], &[320182460, 486075908, 2670960791, 2656152922, 2168311927, 2680008122, 1404129711, 30138897]);
    }

    #[test]
    fn fold_output_is_a_full_element() {
        let mut alpha = [0u64; DEG]; alpha[0] = 7; for j in 1..DEG { alpha[j] = 3; }
        let v: Vec<Elem> = (0..4).map(|i| { let mut e = [0u64; DEG]; e[0] = i + 1; e }).collect();
        let out = fold(&v, &alpha, 2);
        assert_eq!(out.len(), 2);
        assert_eq!(out[0].len(), DEG);
    }
}

#[cfg(test)]
mod dbg {
    use super::*;
    use crate::ext_field768::{Elem, DEG, mul, one};
    #[test]
    fn print_fold() {
        let mut alpha = [0u64; DEG]; alpha[0] = 7; for j in 1..DEG { alpha[j] = 3; }
        for j in 2..DEG { alpha[j] = 0; }
        let v: Vec<Elem> = (0..4).map(|i| { let mut e = [0u64; DEG]; e[0] = i + 1; for j in 1..DEG { e[j] = i; } e }).collect();
        let out = fold(&v, &alpha, 2);
        println!("rs fold head8 {:?}", &out[0][..8]);
        println!("rs mul(v0, ONE)[:4] {:?}", &mul(&v[0], &one())[..4]);
        println!("rs alpha^2 [:4] {:?}", &mul(&alpha, &alpha)[..4]);
    }
}

#[cfg(test)]
mod kat_10000 {
    use super::*;
    use crate::ext_field768 as E;
    use crate::challenge_sites768 as CS;
    #[test]
    fn fold_head8_matches_python() {
        let vals: Vec<Elem> = (0..2).map(|i| {
            let mut e = [0u64; E::DEG];
            for j in 0..E::DEG { e[j] = ((i + j) as u64 % E::FP); }
            e
        }).collect();
        let a = CS::alpha_elem(b"kat-root0-10000", 0);
        assert_eq!(&fold(&vals, &a, 2)[0][..8], &[320182460, 486075908, 2670960791, 2656152922, 2168311927, 2680008122, 1404129711, 30138897]);
    }
}
