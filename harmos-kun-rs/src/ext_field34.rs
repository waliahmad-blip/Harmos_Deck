//! Degree-34 extension field over the Harmos field FP = 3*2^30 + 1.
//! Byte-exact mirror of harmos-backend/src/harmos/lib/kun/ext_field34.py.
//! f(x) = x^34 + x + 2 (Frobenius-certified); reduction x^34 = -(x + 2).

pub const FP: u64 = 3221225473;
pub const DEG: usize = 34;
pub type Elem = [u64; DEG];

pub const ZERO: Elem = [0u64; DEG];
pub const ONE: Elem = [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                       0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];

pub fn add(a: &Elem, b: &Elem) -> Elem {
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        o[i] = (a[i] + b[i]) % FP;
    }
    o
}

pub fn sub(a: &Elem, b: &Elem) -> Elem {
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        o[i] = (a[i] + FP - b[i]) % FP;
    }
    o
}

pub fn neg(a: &Elem) -> Elem {
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        o[i] = (FP - a[i]) % FP;
    }
    o
}

pub fn scalar(c: u64, a: &Elem) -> Elem {
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        o[i] = (((c % FP) as u128 * a[i] as u128) % FP as u128) as u64;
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
            r[k - DEG] -= 2 * c;
            r[k - DEG + 1] -= c;
        }
    }
    let mut o = [0u64; DEG];
    for i in 0..DEG {
        o[i] = r[i].rem_euclid(FP as i128) as u64;
    }
    o
}

#[cfg(test)]
mod tests {
    use super::*;

    const A: [u64; 34] = [7, 11, 17, 25, 35, 47, 61, 77, 95, 115, 137, 161, 187, 215, 245, 277, 311, 347, 385, 425, 467, 511, 557, 605, 655, 707, 761, 817, 875, 935, 997, 1061, 1127, 1195];

    const B: [u64; 34] = [11, 16, 21, 26, 31, 36, 41, 46, 51, 56, 61, 66, 71, 76, 81, 86, 91, 96, 101, 106, 111, 116, 121, 126, 131, 136, 141, 146, 151, 156, 161, 166, 171, 176];

    const KAT_AB: [u64; 34] = [3219559534, 3218586234, 3218378121, 3218174388, 3217976293, 3217785134, 3217602249, 3217429016, 3217266853, 3217117218, 3216981609, 3216861564, 3216758661, 3216674518, 3216610793, 3216569184, 3216551429, 3216559306, 3216594633, 3216659268, 3216755109, 3216884094, 3217048201, 3217249448, 3217489893, 3217771634, 3218096809, 3218467596, 3218886213, 3219354918, 3219876009, 3220451824, 3221084741, 551705];

    const KAT_X34: [u64; 34] = [3221225471, 3221225472, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];


    #[test]
    fn one_is_identity_and_zero_absorbs() {
        assert_eq!(mul(&ONE, &A), A);
        assert_eq!(mul(&ZERO, &A), ZERO);
        assert_eq!(add(&A, &neg(&A)), ZERO);
    }

    #[test]
    fn reduction_x34_is_minus_x_minus_2() {
        let mut x = [0u64; DEG];
        x[1] = 1;
        let mut acc = ONE;
        for _ in 0..34 {
            acc = mul(&acc, &x);
        }
        let mut expect = [0u64; DEG];
        expect[0] = FP - 2;
        expect[1] = FP - 1;
        assert_eq!(acc, expect);
        assert_eq!(acc, KAT_X34);
    }

    #[test]
    fn mul_kat_matches_python() {
        assert_eq!(mul(&A, &B), KAT_AB);
    }
}
