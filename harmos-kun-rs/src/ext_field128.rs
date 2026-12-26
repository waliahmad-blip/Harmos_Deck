//! Degree-128 extension field over FP = 3*2^30 + 1 (profile KUN-2000).
//! f(x) = x^128 + 1630978588*x + 241093507 (irreducible, SymPy-certified 2026-12-27).
pub const FP: u64 = 3221225473;
pub const DEG: usize = 128;
pub const MOD_C0: i128 = 241093507;
pub const MOD_C1: i128 = 1630978588;
pub type Elem = [u64; DEG];

pub const ZERO: Elem = [0u64; DEG];

pub fn one() -> Elem {
    let mut o = [0u64; DEG];
    o[0] = 1;
    o
}

pub fn is_zero(a: &Elem) -> bool {
    a.iter().all(|v| *v == 0)
}

pub fn add(a: &Elem, b: &Elem) -> Elem {
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        o[i] = (a[i] + b[i]) % FP;
    }
    o
}

pub fn neg(a: &Elem) -> Elem {
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        o[i] = if a[i] == 0 { 0 } else { FP - a[i] };
    }
    o
}

pub fn sub(a: &Elem, b: &Elem) -> Elem {
    add(a, &neg(b))
}

pub fn scalar(c: u64, a: &Elem) -> Elem {
    let c = c % FP;
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        o[i] = (((c as u128 * a[i] as u128) % FP as u128) as u64);
    }
    o
}

pub fn mul(a: &Elem, b: &Elem) -> Elem {
    let mut r = [0i128; 2 * DEG - 1];
    for i in 0..DEG {
        if a[i] == 0 {
            continue;
        }
        for j in 0..DEG {
            r[i + j] += (a[i] as i128) * (b[j] as i128);
        }
    }
    for k in (DEG..(2 * DEG - 1)).rev() {
        let c = r[k].rem_euclid(FP as i128);
        if c != 0 {
            r[k - DEG] -= MOD_C0 * c;
            r[k - DEG + 1] -= MOD_C1 * c;
        }
    }
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        o[i] = r[i].rem_euclid(FP as i128) as u64;
    }
    o
}

fn pow_mod(mut b: u64, mut e: u64, m: u64) -> u64 {
    let mut r: u64 = 1;
    b %= m;
    while e > 0 {
        if e & 1 == 1 {
            r = ((r as u128 * b as u128) % m as u128) as u64;
        }
        b = ((b as u128 * b as u128) % m as u128) as u64;
        e >>= 1;
    }
    r
}

fn trim(v: &mut Vec<u64>) {
    while v.last() == Some(&0) {
        v.pop();
    }
}

fn pmul(a: &[u64], b: &[u64]) -> Vec<u64> {
    let mut r = vec![0u64; a.len() + b.len()];
    for (i, ai) in a.iter().enumerate() {
        if *ai == 0 {
            continue;
        }
        for (j, bj) in b.iter().enumerate() {
            r[i + j] = (r[i + j] + ((*ai as u128 * *bj as u128) % FP as u128) as u64) % FP;
        }
    }
    trim(&mut r);
    r
}

fn psub(a: &[u64], b: &[u64]) -> Vec<u64> {
    let n = a.len().max(b.len());
    let mut r = vec![0u64; n];
    for i in 0..n {
        let x = if i < a.len() { a[i] } else { 0 };
        let y = if i < b.len() { b[i] } else { 0 };
        r[i] = (x + FP - y % FP) % FP;
    }
    trim(&mut r);
    r
}

fn pdivmod(a: &[u64], b: &[u64]) -> (Vec<u64>, Vec<u64>) {
    let mut r = a.to_vec();
    trim(&mut r);
    let db = b.len() - 1;
    let invb = pow_mod(b[db], FP - 2, FP);
    let mut q = vec![0u64; if r.len() >= b.len() { r.len() - b.len() + 1 } else { 0 }];
    while r.len() >= b.len() && !r.is_empty() {
        let sh = r.len() - b.len();
        let c = ((r[r.len() - 1] as u128 * invb as u128) % FP as u128) as u64;
        q[sh] = c;
        for i in 0..b.len() {
            let sub = ((c as u128 * b[i] as u128) % FP as u128) as u64;
            r[sh + i] = (r[sh + i] + FP - sub) % FP;
        }
        trim(&mut r);
    }
    trim(&mut q);
    (q, r)
}

/// The modulus as a polynomial: DEG + 1 coefficients (a degree-DEG polynomial needs
/// DEG + 1 of them - a [u64; DEG] array is one degree short and silently becomes x^127).
pub const MOD: [u64; DEG + 1] = {
    let mut m = [0u64; DEG + 1];
    m[0] = 241093507;
    m[1] = 1630978588;
    m[DEG] = 1;
    m
};

pub fn inv(a: &Elem) -> Elem {
    let mut old_r: Vec<u64> = a.to_vec();
    trim(&mut old_r);
    let mut r: Vec<u64> = MOD.to_vec();
    let mut old_s: Vec<u64> = vec![1];
    let mut s: Vec<u64> = vec![0];
    while !r.is_empty() {
        let (q, rem) = pdivmod(&old_r, &r);
        old_r = r.clone();
        r = rem;
        let ns = psub(&old_s, &pmul(&q, &s));
        old_s = s;
        s = ns;
    }
    assert_eq!(old_r.len(), 1, "element is not invertible");
    let k = pow_mod(old_r[0], FP - 2, FP);
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        let v = if i < old_s.len() { old_s[i] } else { 0 };
        o[i] = ((v as u128 * k as u128) % FP as u128) as u64;
    }
    o
}

#[cfg(test)]
mod tests {
    use super::*;

    fn dense(v: u64) -> Elem {
        let mut a = [0u64; DEG];
        for i in 0..DEG {
            a[i] = (v + i as u64) % FP;
        }
        a
    }

    #[test]
    fn one_times_one_is_one() {
        assert_eq!(mul(&one(), &one()), one());
    }

    #[test]
    fn add_neg_roundtrip() {
        let a = dense(3);
        assert_eq!(add(&a, &neg(&a)), ZERO);
    }

    #[test]
    fn inv_roundtrip() {
        let a = dense(3);
        assert_eq!(mul(&a, &inv(&a)), one());
    }

    #[test]
    fn inv_of_x_is_at_index_127() {
        let mut x = [0u64; DEG];
        x[1] = 1;
        let xi = inv(&x);
        let nz: Vec<usize> = xi.iter().enumerate().filter(|(_, v)| **v != 0).map(|(i, _)| i).collect();
        assert_eq!(nz, vec![0, 127]);
    }

    #[test]
    fn distributive_law() {
        let (a, b, c) = (dense(3), dense(11), dense(29));
        assert_eq!(mul(&a, &add(&b, &c)), add(&mul(&a, &b), &mul(&a, &c)));
    }

    #[test]
    fn scalar_agrees_with_repeated_add() {
        let a = dense(7);
        assert_eq!(scalar(3, &a), add(&add(&a, &a), &a));
    }

    #[test]
    fn reduction_x128_is_minus_c1_x_minus_c0() {
        let mut x = [0u64; DEG];
        x[1] = 1;
        let mut acc = one();
        for _ in 0..DEG {
            acc = mul(&acc, &x);
        }
        let mut expect = [0u64; DEG];
        expect[0] = FP - MOD_C0 as u64;
        expect[1] = FP - MOD_C1 as u64;
        assert_eq!(acc, expect);
    }
}
