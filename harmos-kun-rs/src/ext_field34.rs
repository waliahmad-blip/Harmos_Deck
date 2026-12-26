//! Degree-34 extension field over the Harmos field FP = 3*2^30 + 1.
//! Byte-exact mirror of harmos-backend/src/harmos/lib/kun/ext_field34.py.
//! f(x) = x^34 + x + 106 (Frobenius-certified); reduction x^34 = -(x + 106).

pub const FP: u64 = 3221225473;
pub const DEG: usize = 34;
pub const MOD_C0: i128 = 106;
pub const MOD_C1: i128 = 1;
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

#[cfg(test)]
mod tests {
    use super::*;

    const A: [u64; 34] = [7, 11, 17, 25, 35, 47, 61, 77, 95, 115, 137, 161, 187, 215, 245, 277, 311, 347, 385, 425, 467, 511, 557, 605, 655, 707, 761, 817, 875, 935, 997, 1061, 1127, 1195];

    const B: [u64; 34] = [11, 16, 21, 26, 31, 36, 41, 46, 51, 56, 61, 66, 71, 76, 81, 86, 91, 96, 101, 106, 111, 116, 121, 126, 131, 136, 141, 146, 151, 156, 161, 166, 171, 176];

    const KAT_AB: [u64; 34] = [3132926702, 3124650106, 3117257361, 3110028428, 3103006373, 3096235342, 3089760561, 3083628336, 3077886053, 3072582178, 3067766257, 3063488916, 3059801861, 3056757878, 3054410833, 3052815672, 3052028421, 3052106186, 3053107153, 3055090588, 3058116837, 3062247326, 3067544561, 3074072128, 3081894693, 3091078002, 3101688881, 3113795236, 3127466053, 3142771398, 3159782417, 3178571336, 3199211461, 551705];

    const KAT_X34: [u64; 34] = [3221225367, 3221225472, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];


    #[test]
    fn one_is_identity_and_zero_absorbs() {
        assert_eq!(mul(&ONE, &A), A);
        assert_eq!(mul(&ZERO, &A), ZERO);
        assert_eq!(add(&A, &neg(&A)), ZERO);
    }

    #[test]
    fn reduction_x34_is_minus_x_minus_106() {
        let mut x = [0u64; DEG];
        x[1] = 1;
        let mut acc = ONE;
        for _ in 0..34 {
            acc = mul(&acc, &x);
        }
        let mut expect = [0u64; DEG];
        expect[0] = FP - 106;
        expect[1] = FP - 1;
        assert_eq!(acc, expect);
        assert_eq!(acc, KAT_X34);
    }

    #[test]
    fn mul_kat_matches_python() {
        assert_eq!(mul(&A, &B), KAT_AB);
    }
}
