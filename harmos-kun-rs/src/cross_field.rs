//! KUN — cross-field differential (test 14): Thabit's provenance rule.
//!
//! KoalaBear (2^31 − 2^24 + 1) and Mersenne31 (2^31 − 1), one division-free
//! golden kernel. Below SAFE_BOUND the fields must agree bit-for-bit; above
//! it, each result must equal the exact value mod its own prime. The exact
//! anchor uses i128 (products of 31-bit squares fit comfortably).
//! See docs/CROSS_FIELD.md.

pub const KOALABEAR_P: u64 = (1u64 << 31) - (1u64 << 24) + 1; // 2130706433, prime
pub const MERSENNE31_P: u64 = (1u64 << 31) - 1;               // 2147483647
pub const SAFE_BOUND: u64 = if KOALABEAR_P < MERSENNE31_P {
    KOALABEAR_P
} else {
    MERSENNE31_P
};

fn check_field(p: u64) -> Result<(), String> {
    if p != KOALABEAR_P && p != MERSENNE31_P {
        return Err(format!("unknown field modulus {p}"));
    }
    Ok(())
}

pub fn f_add(a: u64, b: u64, p: u64) -> Result<u64, String> {
    check_field(p)?;
    Ok(((a as u128 + b as u128) % p as u128) as u64)
}

pub fn f_mul(a: u64, b: u64, p: u64) -> Result<u64, String> {
    check_field(p)?;
    Ok(((a as u128 * b as u128) % p as u128) as u64)
}

pub fn f_pow(mut base: u64, mut exp: u64, p: u64) -> Result<u64, String> {
    check_field(p)?;
    let mut acc = 1u64;
    while exp > 0 {
        if exp & 1 == 1 {
            acc = f_mul(acc, base, p)?;
        }
        base = f_mul(base, base, p)?;
        exp >>= 1;
    }
    Ok(acc)
}

pub fn f_inv(a: u64, p: u64) -> Result<u64, String> {
    check_field(p)?;
    f_pow(a, p - 2, p)
}

pub fn golden_kernel_exact(weights: &[i64], xs: &[i64]) -> Result<i128, String> {
    if weights.len() != xs.len() {
        return Err(format!(
            "weights length {} != xs length {}",
            weights.len(),
            xs.len()
        ));
    }
    if weights.is_empty() {
        return Err(String::from("kernel needs at least one term"));
    }
    let mut total: i128 = 0;
    for (w, x) in weights.iter().zip(xs.iter()) {
        total += (*w as i128) * (*x as i128) * (*x as i128);
    }
    Ok(total)
}

pub fn golden_kernel_field(
    weights: &[i64],
    xs: &[i64],
    p: u64,
) -> Result<u64, String> {
    check_field(p)?;
    if weights.len() != xs.len() {
        return Err(format!(
            "weights length {} != xs length {}",
            weights.len(),
            xs.len()
        ));
    }
    if weights.is_empty() {
        return Err(String::from("kernel needs at least one term"));
    }
    let pp = p as u128;
    let mut acc: u128 = 0;
    for (w, x) in weights.iter().zip(xs.iter()) {
        let wr = ((*w as i128).rem_euclid(p as i128)) as u128;
        let xr = ((*x as i128).rem_euclid(p as i128)) as u128;
        let sq = (xr * xr) % pp;
        let term = (wr * sq) % pp;
        acc = (acc + term) % pp;
    }
    Ok(acc as u64)
}

#[derive(Debug, Clone, PartialEq)]
pub struct CrossFieldResult {
    pub exact: i128,
    pub koalabear: u64,
    pub mersenne31: u64,
    pub in_safe_range: bool,
    pub agree: bool,
    pub provenance_ok: bool,
}

pub fn cross_field_check(weights: &[i64], xs: &[i64]) -> Result<CrossFieldResult, String> {
    let exact = golden_kernel_exact(weights, xs)?;
    let kb = golden_kernel_field(weights, xs, KOALABEAR_P)?;
    let m31 = golden_kernel_field(weights, xs, MERSENNE31_P)?;

    // Agreement theorem scope: exact value in [0, min(p1, p2)) — see Python twin.
    let in_range = exact >= 0 && (exact as u128) < SAFE_BOUND as u128;

    let agree = kb == m31;
    let provenance_ok = (kb as i128) == exact.rem_euclid(KOALABEAR_P as i128)
        && (m31 as i128) == exact.rem_euclid(MERSENNE31_P as i128);

    if in_range && !agree {
        return Err(format!(
            "cross-field disagreement below SAFE_BOUND: koalabear={kb} \
             mersenne31={m31} exact={exact} — a hidden normalization or \
             field-dependent constant"
        ));
    }

    Ok(CrossFieldResult {
        exact,
        koalabear: kb,
        mersenne31: m31,
        in_safe_range: in_range,
        agree,
        provenance_ok,
    })
}

pub fn golden_vector() -> Result<CrossFieldResult, String> {
    cross_field_check(
        &[1, 2, 3, 4, 5, 6, 7, 8],
        &[2, 3, 5, 7, 11, 13, 17, 19],
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn field_constants() {
        assert_eq!(KOALABEAR_P, 2130706433);
        assert_eq!(MERSENNE31_P, 2147483647);
        assert_eq!(SAFE_BOUND, KOALABEAR_P);
    }

    #[test]
    fn add_mul_roundtrip_both_fields() {
        for p in [KOALABEAR_P, MERSENNE31_P] {
            let a = 123456789u64;
            let b = 987654321u64;
            let prod = f_mul(a, b, p).unwrap();
            let back = f_mul(prod, f_inv(b, p).unwrap(), p).unwrap();
            assert_eq!(back, a, "field {p}");
        }
    }

    #[test]
    fn golden_vector_agrees() {
        let r = golden_vector().unwrap();
        assert!(r.in_safe_range);
        assert!(r.agree);
        assert!(r.provenance_ok);
        assert_eq!(r.koalabear, r.mersenne31);
        assert_eq!(r.exact, 6823); // 1*4+2*9+3*25+4*49+5*121+6*169+7*289+8*361
    }

    #[test]
    fn small_inputs_always_agree() {
        for w in 1..=5i64 {
            for x in 1..=5i64 {
                let r = cross_field_check(&[w], &[x]).unwrap();
                assert!(r.agree);
                assert!(r.provenance_ok);
            }
        }
    }

    #[test]
    fn large_inputs_diverge_but_provenance_holds() {
        // 30000^2 * 30000 = 2.7e13 — far above both primes
        let r = cross_field_check(&[30000], &[30000]).unwrap();
        assert!(!r.in_safe_range);
        // below the bound they'd agree; here they legitimately reduce
        let exact = r.exact;
        assert_eq!(r.koalabear as i128, exact.rem_euclid(KOALABEAR_P as i128));
        assert_eq!(r.mersenne31 as i128, exact.rem_euclid(MERSENNE31_P as i128));
        assert!(r.provenance_ok);
    }

    #[test]
    fn length_mismatch_rejected() {
        assert!(golden_kernel_exact(&[1, 2], &[1]).is_err());
        assert!(golden_kernel_field(&[1, 2], &[1], KOALABEAR_P).is_err());
    }

    #[test]
    fn empty_kernel_rejected() {
        assert!(golden_kernel_exact(&[], &[]).is_err());
    }

    #[test]
    fn unknown_field_rejected() {
        assert!(f_add(1, 2, 97).is_err());
        assert!(f_mul(1, 2, 97).is_err());
    }

    #[test]
    fn negative_weights_reduce_differently_but_provenance_holds() {
        // Negative exact values are outside the agreement theorem's scope:
        // (-48 mod p1) != (-48 mod p2) in general. Provenance still holds.
        let r = cross_field_check(&[-3], &[4]).unwrap();
        assert!(!r.in_safe_range);
        assert!(!r.agree);
        assert_eq!(r.exact, -48);
        assert!(r.provenance_ok);
    }
}
