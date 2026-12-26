//! Degree-128 extension field over FP = 3*2^30 + 1 (profile KUN-2000).
//! f(x) = x^128 + 1630978588*x + 241093507 (irreducible, SymPy-certified 2026-12-27).
pub const FP: u64 = 3221225473;
pub const DEG: usize = 128;
pub const MOD_C0: i128 = 241093507;
pub const MOD_C1: i128 = 1630978588;
pub type Elem = [u64; DEG];

pub fn mul(a: &Elem, b: &Elem) -> Elem {
    let mut r = [0i128; 2 * DEG - 1];
    for i in 0..DEG {
        if a[i] == 0 { continue; }
        for j in 0..DEG { r[i + j] += (a[i] as i128) * (b[j] as i128); }
    }
    for k in (DEG..(2 * DEG - 1)).rev() {
        let c = r[k].rem_euclid(FP as i128);
        if c != 0 {
            r[k - DEG] -= MOD_C0 * c;
            r[k - DEG + 1] -= MOD_C1 * c;
        }
    }
    let mut o = [0u64; DEG];
    for i in 0..DEG { o[i] = r[i].rem_euclid(FP as i128) as u64; }
    o
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn one_times_one_is_one() {
        let mut one = [0u64; DEG]; one[0] = 1;
        assert_eq!(mul(&one, &one), one);
    }
}
